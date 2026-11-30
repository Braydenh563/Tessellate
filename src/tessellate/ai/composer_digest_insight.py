"""Insights volunteered after an answer (split out of composer_digest, L-world-class-914)."""

from __future__ import annotations

import re
from datetime import date
from tessellate.ai import composer_tables, realise
from tessellate.ai.composer_digest_sentences import (
    PHRASES, _KNOWN, _Out,
)
from tessellate.ai.composer_digest_lines import (
    _subject, _topic,
)
from tessellate.ai.composer_digest_offers import (  # noqa: F401  (re-exported: callers and tests read them here)
    _PLACE,
    _REVIEWED,
    _REVIEW_VERB,
    _TO_TRY,
    _count_offer,
    _fact_offer,
    _kind_offer,
    _left,
    _lift_table,
    _likes_offer,
    _more,
    _note_offer,
    _opinion_offer,
    _overview_offer,
    _reviewed_word,
    _still_open,
)
from tessellate.ai.composer_digest_chips import (  # noqa: F401  (re-exported: callers and tests read them here)
    _AFTER_PLACE,
    _AFTER_WORDS,
    _CHIP_WORD,
    _CODE_WORD,
    _DAY_OF_MONTH,
    _FRAME_CUT,
    _ITALIC_MARK,
    _NEEDS_THE,
    _NEXT_ABOUT,
    _NOT_AN_END,
    _OWN_NEXT,
    _OWN_VERB,
    _PERSON_NOUNS,
    _PLACES,
    _SENTENCE_START,
    _SET_ASIDE,
    _TAIL_VERB,
    _VERB_TO,
    _ask_key,
    _asked,
    _capital,
    _chip_frame,
    _chip_hits,
    _chip_owner,
    _chip_subject,
    _clean_out,
    _fresh_chips,
    _lead_figure,
    _next_asks,
    _one_word_result,
    _plain_marks,
    _plain_result,
    _polish_out,
    _result,
    _rows_as_polished,
    _topic_chips,
    polish,
)



#: Volunteered insight (CHAT_PLAN decision 73): "off", "one" line, or "all"
#: as found. What it may say: a pattern, a plan gone quiet, a change of mind,
#: from `ai/insights`' measured rules, each over these notes only.
INSIGHT_LEVELS = ("off", "one", "all")


#: How much of an insight must rest on the notes the answer is about, before
#: any dismissal; each "Not right" raises it, so a person who keeps
#: dismissing hears fewer, and only the closest.
INSIGHT_BAR = 0.5


INSIGHT_STEP = 0.1


def insight_bar(learned) -> float:  # noqa: ANN001
    dismissed = len(getattr(learned, "dismissed", ()) or ())
    return min(1.0, INSIGHT_BAR + INSIGHT_STEP * dismissed)


def _restates(item, said: str) -> bool:  # noqa: ANN001
    """Whether an insight quotes a note the answer has already told: "Since 9
    August, no later note picks up this plan: need to lock-in for my
    assignments" after the line that said it says one note twice (INBOX 1665 f)."""
    payload = str((getattr(item, "slots", None) or {}).get("plan") or str(getattr(item, "text", "")).split(". ")[0].rpartition(": ")[2]).lower()
    words = set(re.findall(r"[a-z]{4,}", payload))
    return len(words) >= 3 and sum(w in said for w in words) / len(words) >= 0.6


def _old_news(item, members, said: str) -> bool:  # noqa: ANN001
    """Whether the opening already said what `item` says: "you have written
    about uni 4 times" after "You have four notes about uni" says nothing
    new, and a "N times" that is not the opening's count would be a second,
    disagreeing count of the same subject (C6). A hobby forming is the one
    exception to the first: the count is old news, the hobby is not."""
    if _restates(item, said):
        return True
    if item.rule not in ("recurrence", "streak"):
        return False
    if item.slots.get("hedge") == composer_tables.INSIGHT_HEDGES["hobby"]:
        return False
    count = int(item.slots.get("count") or 0)
    #: Its own count too: "ten notes" then "10 times" said one count twice (1461).
    said_counts = {realise.count_word(len(members)), realise.count_word(count)}
    if any(re.search(rf"\b{c}\b", said, re.I) for c in said_counts):
        return True
    return item.rule == "recurrence" and _opening_count(said) not in (None, count)


def _scored_insights(found: list, ids: set, members, said: str, learned) -> list:  # noqa: ANN001
    """The insights worth saying as (relevance, item), best first: not
    dismissed, not what the person ruled out, not news the opening gave, and
    resting enough on the answer's own notes."""
    from tessellate.ai import insights

    dismissed = getattr(learned, "dismissed", frozenset()) or frozenset()
    known = _KNOWN.get()
    scored = []
    for item in found:
        if insights.key(item) in dismissed or not item.note_ids:
            continue
        #: The person's word on a sentence beats an inference that quotes it.
        #: (The plan a drift rests on is the line's own words, which the
        #: insight's text only paraphrases.)
        if known and (known.quoted_in(item.text) or known.quoted_in(str(item.slots.get("plan") or ""))):
            continue
        if _old_news(item, members, said):
            continue
        relevance = len(set(item.note_ids) & ids) / len(item.note_ids)
        if relevance >= insight_bar(learned):
            scored.append((relevance, item))
    scored.sort(key=lambda pair: -pair[0])
    return scored


def _opening_count(said: str) -> int | None:
    """The count the answer's opening gave, in any of its wordings ("You have
    three notes about uni", "Your notes on uni: three notes", "you've
    written three notes"), or None when it gave none (audit 1031 C25: a
    retry's frame must not let a second, different count in)."""
    words = "|".join(realise.count_word(n) for n in range(21))
    found = re.search(rf"\b(\d+|{words}) notes?\b", said, re.I)
    if not found:
        return None
    word = found.group(1).lower()
    return int(word) if word.isdigit() else next((n for n in range(21) if realise.count_word(n) == word), None)


def _say_insight(out: _Out, item, row: dict, members, said: str) -> None:  # noqa: ANN001
    """One insight said where it belongs: woven into the line that tells its
    plan, as the hedge after the count, or as a closing line."""
    if item.rule == "drift" and _weave_drift(out, str(item.slots.get("plan") or "")):
        #: Said once, in the line that already tells the plan (the owner,
        #: 2026-10-11); the row under the answer only asks if it is right.
        row["in_answer"] = True
    elif item.rule == "recurrence" and realise.count_word(len(members)) in said:
        #: The count is the opening's; what is new is the hedge.
        hedge = str(item.slots.get("hedge") or "")
        if hedge != composer_tables.INSIGHT_HEDGES["recurs"]:
            out.closing.insert(0, hedge[:1].upper() + hedge[1:] + ".")
        row["in_answer"] = True
    else:
        out.closing.insert(0, item.text)
    out.insights.append(row)


def _volunteer(out: _Out, asked: str, members, notes: list[dict], today: date, level: str, learned) -> None:  # noqa: ANN001, ARG001
    """At most one measured insight (all, at "all") the answer has not
    already said, scored by how much of it rests on the answer's notes."""
    if level not in INSIGHT_LEVELS or level == "off":
        return
    from tessellate.ai import insights

    ids = {v.note.get("source_id", v.id) for v in members}
    #: The route's notes carry their day as `written` words; the rules read
    #: an ISO `created_at` (the composer's `_insights_for` does the same).
    own = [{**v.note, "id": v.note.get("source_id", v.id), "created_at": v.written.isoformat()} if v.written else v.note for v in members]
    topic = _topic(asked, members)
    found = [*insights.for_subject(topic, own, today, asked), *insights.drift(own, today), *insights.contrast(own, today)]
    said = " ".join([*out.lines, *out.more]).lower()
    for _, item in _scored_insights(found, ids, members, said, learned)[: 1 if level == "one" else 3]:
        row = insights.as_row(item, learned)
        if not row["confirmed"]:
            _say_insight(out, item, row, members, said)
            continue
        #: The person's word, said as theirs, once (and first when it is
        #: about the subject asked, `_confirmed_first`).
        if row["text"] not in out.lines:
            out.closing.insert(0, row["text"])
        out.insights.append(row)


def _confirmed_first(out: _Out, asked: str, members, learned) -> None:  # noqa: ANN001
    """A subject the person confirmed an insight on opens with their word,
    as a fact (decision 60, as `composer._confirmed_lead` does)."""
    confirmed = getattr(learned, "subjects", None)
    if not callable(confirmed):
        return
    from tessellate.ai import insights

    about = {insights._stems(_topic(asked, members)), *(insights._stems(t) for t in _subject(asked))}
    for subject, line in confirmed().items():
        if subject in about:
            out.lines.insert(0, line)
            return


def _weave_drift(out: _Out, plan: str) -> bool:
    """A plan no later note picks up, said as a clause of the line that
    tells the plan. False when no line tells it."""
    words = re.findall(r"[a-z0-9]+", re.sub(r"^(?:i'?m |i am )?going to ", "", plan.lower()))
    if len(words) < 3:
        return False
    tail = r"\W+".join(words[-4:])
    for i, line in enumerate(out.lines):
        if i and re.search(tail, line.lower()) and not line.startswith("**"):
            out.lines[i] = line.rstrip(".") + ", " + PHRASES["drift_woven"] + "."
            #: The line's mark goes at its end, so its row says all of it.
            for row in out.rows:
                if row.get("sentence") and line.rstrip(".").endswith(row["sentence"]):
                    row["sentence"] = out.lines[i].rstrip(".")
            return True
    return False
