"""The offers an answer ends with (split out of composer_digest, L-world-class-914)."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_lists, realise
from tessellate.ai.composer_digest_lines import (
    _GOING,
    _context_note,
    _topic,
)
from tessellate.ai.composer_digest_measures import _measures
from tessellate.ai.composer_digest_sentences import (
    _NAMES,
    _REVIEWED_WORDS,
    _STILL_TO,
    PHRASES,
    Fact,
    _day,
    _Out,
)
from tessellate.core.lazyre import lazy_compile

_PLACE = lazy_compile(r"\b(?:the )?(driving range|range|gym|pool|court|course|track|studio|climbing wall|park)\b", re.I)


_REVIEWED = lazy_compile(rf"\b({_REVIEWED_WORDS})s?\b", re.I)


def _note_offer(label: str, text: str) -> dict:
    return {"kind": "note", "label": label, "text": text}


def _likes_offer(text: str) -> dict | None:
    places = sorted({m.group(1).lower() for m in _PLACE.finditer(text)}, key=len, reverse=True)
    if not places:
        return None
    where = "the " + places[0]
    return {"kind": "reminder", "label": PHRASES["go_again"].format(place=where), "text": f"Go to {where}"}


#: What to do with each kind of thing reviewed: a book is read, not watched.
_REVIEW_VERB = {"book": "read", "album": "listen to", "game": "play"}


def _reviewed_word(question: str, members, text: str = "") -> str:  # noqa: ANN001
    """What the opinion is about ("film", "book"), from the question, the
    tags and the notes' words; "" when none names it. A review was called a
    "film review" whatever it was (audit 1029 C5: a book), so the word is
    never assumed."""
    tags = " ".join(str(t) for v in members for t in (v.note.get("tags") or []))
    own = " ".join(s.text for v in members for s in v.sentences)
    found = _REVIEWED.search(f"{question} {tags} {text or own}")
    return {"movie": "film"}.get(found.group(1).lower(), found.group(1).lower()) if found else ""


def _opinion_offer(question: str, members, text: str) -> dict | None:  # noqa: ANN001
    noun_word = _reviewed_word(question, members, text)
    if not noun_word:
        return None
    verb = _REVIEW_VERB.get(noun_word, "watch")
    return _note_offer(PHRASES["start_list"].format(noun=noun_word, verb=verb), f"{noun_word.capitalize()}s to {verb} next\n\n- [ ] ")


def _count_offer(question: str, text: str) -> dict | None:
    #: Asked about spending, not about a price: "how much do the flights cost"
    #: is no cue to track spending (audit 1031 C20).
    if re.search(r"\$\s?\d", text) and re.search(r"\b(spen[dt]|spending|budget)", question, re.I):
        return {"kind": "reminder", "label": PHRASES["log_weekly"], "text": "Log your spending every Sunday"}
    return None


#: A question that asks for things still to try, want or do: only there is
#: the first listed item a thing to be reminded of ("words I have learned" is not).
_TO_TRY = lazy_compile(r"\b(?:want|wanna|should|plan(?:ning)?|hope|hoping|wish|meaning|going) to\b|\b(?:to try|to do|to see|to visit|to watch|to read|ideas?|bucket|wish ?list|next)\b", re.I)


def _fact_offer(out: _Out, question: str = "") -> dict | None:
    if not _TO_TRY.search(question):
        return None
    listed = re.search(r"^\w+, from [^:]+: (.+)\.$", out.lines[0]) if out.lines else None
    if not listed:
        return None
    first = re.split(r",(?!\d)\s*| and ", listed.group(1))[0].strip()
    if not first[:1].islower() or first.split()[0].lower() in _NAMES.get():
        #: "Remind you to try Sara?": a name is not a thing to try (C3).
        return None
    return {"kind": "reminder", "label": PHRASES["try_one"].format(item=first), "text": f"Try {first}"}


def _overview_offer(kind: str, question: str, members, facts: list[Fact], today: date) -> dict | None:  # noqa: ANN001
    """What an overview suggests: gathering jokes or quotes into one note, a
    table to track a lift, or the pick a comparison landed on."""
    if kind == "overview" and members and all(_context_note(v) for v in members) and len(members) >= 2:
        topic = _topic(question, members)
        return _note_offer(PHRASES["gather"], f"{topic[:1].upper() + topic[1:]}\n\n" + "\n\n".join(f.body for f in facts))
    table = _lift_table(members, today) if kind == "overview" and _GOING.search(question) else None
    if table:
        return _note_offer(PHRASES["track_table"].format(what=table[0]), table[1])
    landed = next((f for f in facts if f.label == "Where you landed"), None)
    side = re.search(r"towards (?:the )?(.+)$", landed.body) if landed else None
    if side:
        return _note_offer(PHRASES["pick_note"].format(side=side.group(1).strip()), f"My pick: the {side.group(1).strip()}")
    return None


def _kind_offer(kind: str, question: str, members, facts: list[Fact], today: date, out: _Out) -> dict | None:  # noqa: ANN001
    """The one acting offer when the notes name no to-do of their own (B12):
    what the kind of question suggests doing with the answer, each one a
    thing the app does in one press (a reminder or a note)."""
    text = " ".join(s.text for v in members for s in v.sentences)
    if kind == "opinion":
        return _opinion_offer(question, members, text)
    offer = {"likes": lambda: _likes_offer(text), "count": lambda: _count_offer(question, text), "fact": lambda: _fact_offer(out, question)}.get(kind)
    return (offer() if offer else None) or _overview_offer(kind, question, members, facts, today)


def _lift_table(members, today: date) -> tuple[str, str] | None:
    """Each dated note's measures as one table row ("Track your lifts in a
    table?"): the columns are the measures any note gives."""
    rows, columns = [], []
    for v in members:
        found = {}
        for s in v.sentences:
            for word, _value, figure, unit in _measures(s.text):
                found.setdefault(word, f"{figure} {unit}")
        if found and v.written:
            rows.append((v.written, found))
            columns += [c for c in found if c not in columns]
    if len(rows) < 2:
        return None
    what = "lifts" if any(r[1].endswith("kg") for _, f in rows for r in [tuple(f.items())[0]]) else "numbers"
    head = "| Day | " + " | ".join(c.capitalize() for c in columns) + " |"
    rule = "| --- |" + " --- |" * len(columns)
    body = ["| " + _day(d, today) + " | " + " | ".join(f.get(c, "") for c in columns) + " |" for d, f in rows]
    return what, "\n".join([what.capitalize(), "", head, rule, *body])


def _opened_small(text: str) -> str:
    """The text as it reads mid-sentence: its first word in lower case, a name after it as written ("for Lisbon")."""
    return text.lower() if text.isupper() else text[:1].lower() + text[1:]


def _still_open(views, listed) -> list[str]:  # noqa: ANN001
    """The other open items that notes besides the list name."""
    open_bits = []
    for w in views:
        for t in w.sentences:
            still = _STILL_TO.search(t.text)
            if still and w is not listed:
                topic = next((str(x) for x in (w.note.get("tags") or []) if str(x).lower() not in still.group(1).lower()), "")
                #: "the Camping the tent" doubled the article.
                what = re.sub(r"^(the|a|an) ", "", _opened_small(still.group(1)), flags=re.I) if topic else _opened_small(still.group(1))
                open_bits.append(f"the {topic[:1].upper() + topic[1:] + ' ' if topic else ''}{what}")
    return open_bits


def _left(out: _Out, question: str, members, views, names: set[str], today: date) -> bool:  # noqa: ANN001
    """"What do I need to buy": the open list first, then the other things
    the notes leave open."""
    lists = composer_lists.open_lists(question, views)
    if not lists:
        return False
    v, s, head = lists[-1]
    #: "..., and Piranesi": the list's own "and" is not part of its last item (W7 B7).
    items = [re.sub(r"^and\s+", "", i.strip().rstrip("."), flags=re.I) for i in head.group(2).split(",") if i.strip()]
    what = re.sub(r"^(?:want|need|have|plan)s? to ", "to ", _opened_small(head.group(1).strip()))
    #: A note with a name of its own is named by it, not by the day it was written.
    source = f"your {v.title} note" if v.titled and v.title and v.title.lower() != what.lower() else f"your list of {_day(v.written, today)}"
    #: Decision 71: what is left is a checklist, the opening then a box an
    #: item, so the list reads down rather than along one sentence.
    opening = f"{realise.count_word(len(items)).capitalize()} {what}, from {source}"
    out.lines.append(opening + ":\n" + "\n".join(f"- [ ] {item}" for item in items))
    out.rows.append({"sentence": opening, "note_id": v.note.get("source_id", v.id), "source": s.text,
                     "start": s.start, "end": s.end, "score": 1.0, "digest": True})
    open_bits = _still_open(views, v)
    if open_bits:
        left = open_bits[:2]
        out.lines.append(f"{realise.join_items(left)[:1].upper()}{realise.join_items(left)[1:]} {'is' if len(left) == 1 else 'are'} also still open.")
    out.offer = {"kind": "checklist", "label": PHRASES["checklist"], "text": head.group(1).strip(), "items": items}
    return True


def _more(out: _Out) -> dict | None:
    """What the page folds: the More lines by their labels (the bold words
    each opens with), and the button's words."""
    if not out.more:
        return None
    labels = [m.group(1) for line in out.more if (m := re.match(r"\*\*(.+?):\*\*", line))]
    #: A line said as prose has no label (the owner, 2026-10-11): the page
    #: finds every folded line by the words it opens with.
    starts = [" ".join(re.sub(r"\*\*", "", line).removeprefix("- ").split()[:5]) for line in out.more]
    return {"labels": labels, "starts": starts, "label": PHRASES["more_show"].format(count=realise.count_word(len(out.more))), "lines": list(out.more)}
