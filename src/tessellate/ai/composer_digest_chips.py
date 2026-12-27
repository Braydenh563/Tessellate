"""Result rows and the follow-up chips (split out of composer_digest, L-world-class-914)."""

from __future__ import annotations

from collections import Counter

import re
from collections.abc import Iterable
from tessellate.core.lazyre import lazy_compile
from tessellate.ai import composer, composer_dialogue, composer_threads, question_noise, realise
from tessellate.ai import cite_marks, composer_oneword
from tessellate.ai import composer_account, composer_clean, composer_label_once, composer_said_twice, composer_tidy
from tessellate.ai import composer_chip_subject, composer_jokes
from tessellate.search import query as query_understanding
from tessellate.ai.composer_clause import trailing_clause
from tessellate.ai.composer_digest_sentences import (
    PHRASES, Fact, _ASKED_AS, _NAMES, _Out, _REMINDABLE, _VIEWS, _spans, _unlinked,
)
from tessellate.ai.composer_digest_words import _dictionary
from tessellate.ai.composer_digest_lines import (
    _CJK_ENDS, _CJK_STOP, _topic,
)
from tessellate.ai.composer_digest_tense import _DAY_NAME, _WEEKDAYS, _WEEKDAY_WORDS
from tessellate.ai.composer_digest_offers import (  # noqa: F401  (re-exported: callers and tests read them here)
    _more,
)



def _lead_figure(line: str) -> str | None:
    """The figure a count opens with ("$84", "90 kg", "12"), as the
    recogniser reads it, for the page to draw large (`digestShape`): the
    page finds it by its text and never reads a figure itself."""
    lead = re.sub(r"\*\*", "", line)
    found = next((s for s in _spans(lead, None) if s.kind in ("money", "quantity", "number", "duration")), None)
    return found.text if found and found.start <= len("You've spent ") else None


_DAY_OF_MONTH = lazy_compile(r"\b(?:(\d{1,2}(?:st|nd|rd|th)?) (may|march)|(may|march) (\d{1,2})(?:st|nd|rd|th)?)\b(?!:\d)", re.I)


_SET_ASIDE = lazy_compile(
    r"“[^”]*”|\"[^\"\n]*\"|`[^`]*`|\[[^\]]*\]\([^)]*\)|https?://\S+|\S+@\S+|"
    r"[\w-]+\.(?:txt|md|pdf|docx?|pptx?|xlsx?|csv|json|png|jpe?g|gif|zip|py|js|html?)\b|^>.*$",
    re.M,
)


#: A sentence opens at a line start or after a full stop; "e.g." and "5 p.m."
#: do not end one.
_SENTENCE_START = lazy_compile(r"(?:^|(?<=[.!?] ))(\*\*)?([a-z][a-z']*)(?!\w)", re.M)


_NOT_AN_END = lazy_compile(r"(?:\b(?:e\.g|i\.e|etc|vs|approx|dr|mr|mrs|ms|st|no|cf)|\b[ap]\.m)\. $", re.I)


_VERB_TO = r"(?:go|goes|going|went|gone|head|heads|heading|headed|walk|walks|walking|walked|drive|drives|driving|drove|run|runs|running|ran|come|comes|coming|came|nip|nipped|pop|popped|back)"


#: Places said with "the". Not school, work, bed, church, hospital, uni,
#: college or town, which are said bare.
_PLACES = (
    "gym|shop|shops|supermarket|store|bank|library|pharmacy|chemist|chemists|dentist|doctor|cinema|beach|park|airport|station|"
    "market|mall|barber|barbers|hairdresser|hairdressers|salon|bakery|butcher|butchers|pool|post office|optician|opticians|vet|office"
)


#: What may follow the place: the phrase must end there, so "gym class" and
#: "bank holiday" (a noun on it) are left alone.
_AFTER_WORDS = (
    "and", "or", "but", "then", "on", "at", "in", "after", "before", "every", "today", "tonight", "tomorrow",
    "yesterday", "this", "next", "last", "again", "for", "with", "so", "when", "if", "as", "by", "from", "until",
    "once", "twice", "daily", "weekly", "early", "late", "now", "soon", "later", "instead", "still", "too", "to",
)


_AFTER_PLACE = rf"(?=\s*(?:$|[.,;:!?)]|(?i:{'|'.join(_AFTER_WORDS)}|{_WEEKDAYS})\b))"


_NEEDS_THE = lazy_compile(rf"\b((?i:{_VERB_TO}(?: back)?)) to ({_PLACES}){_AFTER_PLACE}")


def _capital(m: re.Match) -> str:
    word = m.group(2)
    if _NOT_AN_END.search(m.string[max(0, m.start() - 12):m.start()]):
        return m.group(0)
    known = _dictionary()
    if word in ("a", "i") or word in _WEEKDAY_WORDS or (known and len(word) > 1 and word in known):
        return f"{m.group(1) or ''}{word[0].upper()}{word[1:]}"
    return m.group(0)


def polish(text: str, keep: Iterable[str] = ()) -> str:
    """`text`, composed by the app, with its lead capitals, day and month
    names and "to gym" (to the gym) fixed. `keep` holds sentences that are the
    person's own words (a joke, a quote), left exactly as they are."""
    held: list[str] = []
    text = _unlinked(text)

    def hold(m: re.Match) -> str:
        held.append(m.group(0))
        return f"{len(held) - 1}"

    for phrase in sorted({k.strip() for k in keep if k and k.strip()}, key=len, reverse=True):
        text = re.sub(re.escape(phrase), hold, text, flags=re.I)
    text = _SET_ASIDE.sub(hold, text)
    text = _NEEDS_THE.sub(r"\1 to the \2", text)
    text = _DAY_NAME.sub(lambda m: m.group(0).capitalize(), text)
    text = _DAY_OF_MONTH.sub(lambda m: m.group(0).title() if m.group(1) or m.group(3) else m.group(0), text)
    text = _SENTENCE_START.sub(_capital, text)
    #: A held quote can hold a kept phrase ("“Why don't skeletons fight? ...”"): restored until none is left.
    for _ in range(len(held) + 1):
        if "" not in text:
            break
        text = re.sub("(\\d+)", lambda m: held[int(m.group(1))], text)
    return realise.mend_stops(text)


#: A note's own emphasis marks (`*Bring wine*`, a one-word `cash` code span)
#: show as plain words in a quote: the answer's own bold stays (round 2, research row 11).
_ITALIC_MARK = lazy_compile(r"(?<![*\w])\*(?![\s*])([^*\n]+?)(?<![\s*])\*(?![*\w])")


_CODE_WORD = lazy_compile(r"`(\w+)`")


def _plain_marks(line: str) -> str:
    return _CODE_WORD.sub(r"\1", _ITALIC_MARK.sub(r"\1", line))


#: Cue labels that said nothing in the audit ("How it went: study group met", "Prices: last week, you spent"); the
#: others ("What you want", "Where you landed") stay, the gold answers use them (L-chat-332).
_EMPTY_LABELS = frozenset({"how it went", "prices", "your schedule"})


def _polish_out(out: _Out, kind: str) -> None:
    """The composed lines, said with the grammar pass. A web answer is the
    pages' own words under a one-line lead, so it is not touched."""
    if kind == "web":
        return
    keep = composer_jokes.kept(_VIEWS.get())
    composer_said_twice.once([out.lines, out.more], out.rows)
    #: A quote is the note's own words, whatever frame said it (INBOX 1515).
    #: Its links are said by their names, so a quote mended from it never brings "[[" back.
    pool = [composer_tidy.unlinked(t) for v in _VIEWS.get() for t in (str(v.note.get("content") or ""), *map(str, (v.note.get("link_reasons") or {}).values()))]
    for lines in (out.lines, out.more, out.closing, out.next):
        lines[:] = [_plain_marks(composer_threads.own_words(polish(line, keep), pool)) for line in lines]
    _clean_out(out)
    composer_label_once.once([out.lines, out.more], _EMPTY_LABELS)
    if out.offer and out.offer.get("label"):
        out.offer = {**out.offer, "label": polish(str(out.offer["label"]), keep)}
    _rows_as_polished(out, lambda t: _plain_marks(composer_threads.own_words(polish(t, keep), pool)))


def _clean_out(out: _Out) -> None:
    """What an answer never says (`composer_clean`, INBOX 1705): a line with an unfit quote goes."""
    for lines in (out.lines, out.more, out.closing):
        lines[:] = [kept for kept in map(composer_clean.line, lines) if kept]


def _rows_as_polished(out: _Out, said_as=_plain_marks) -> None:
    """A row is the sentence as the answer now reads it ("tuesday" became "Tuesday",
    "to gym" "to the gym"), else the card finds no words (INBOX 1665 f, 1767 c)."""
    whole = "\n".join([*out.lines, *out.more, *out.closing, *out.next])
    for row in out.rows:
        said = said_as(str(row.get("sentence") or ""))
        found = re.search(re.escape(said), whole, re.IGNORECASE) if said and said not in whole else None
        row["sentence"] = found.group(0) if found else said
        row["sentence"] += "" if row.get("anchor") else trailing_clause(whole, row["sentence"])


#: Shapes whose chips are their own (a web answer, a "more" turn).
_OWN_NEXT = frozenset({"web", "more"})


#: The verb a question leaves on its subject ("sara like jazz", "tokyo trip cost"): no name to ask about.
#: The question's own verb in a topic: no chip is built from it (D19, R3-36).
_OWN_VERB = lazy_compile(r"\b(?:am|is|are|was|were|do|does|did|have|has|had|i)\b", re.I)


_TAIL_VERB = lazy_compile(r"\b(?:likes?|loves?|wants?|needs?|costs?|owes?)\b", re.I)


def _topic_chips(kind: str, topic: str) -> list[str]:
    """The chips about `topic`; none when it carries the question's own verb ("book am I
    reading") and so is no name to ask about (R3-36, D19)."""
    if _OWN_VERB.search(topic) or _TAIL_VERB.search(topic):
        return []
    return [q.format(t=topic) for q in _NEXT_ABOUT.get(kind, _NEXT_ABOUT["fact"])]


def _untold(said: list[str], topic: str, views: list, cited: set) -> list[str]:
    """The chips without "What else" once the answer drew on every note that names `topic`: there is nothing else
    (L-chat-8503). One note cited for one line may well hold more."""
    named = set(composer._words(topic))  # noqa: SLF001
    about = {v.id for v in views if len(str(v.note.get("content") or "").split()) > 1 and named <= set(composer._words(str(v.note.get("content") or "")))}  # noqa: SLF001
    return [q for q in said if not re.match(r"what else\b", q, re.I)] if len(cited) > 1 and about <= cited else said


def _next_asks(kind: str, question: str, rows: list[dict]) -> list[str]:
    """Two or three questions to ask next, built the way a composed answer
    builds them (`composer._next_questions`): a thread through the notes
    found, a note found and not quoted, the latest on the subject (INBOX
    1466: a digest handed none, so under it only "Why this answer" showed)."""
    if kind in _OWN_NEXT:
        return []
    cited = {r.get("note_id") for r in rows}
    views = list(_VIEWS.get())
    picks = composer._next_questions(question, kind, composer.subject_terms(question), views, cited)
    said = ["".join(part[1] for part in p) for p in picks]
    members = [v for v in views if v.id in cited]
    topic = _topic(question, members) if members else ""
    if topic and topic != "this" and len(topic) <= 40 and not question_noise.filler_subject(topic) and query_understanding.is_chip_subject(topic):
        topic = composer_chip_subject.clean(_chip_subject(topic, question), views, question)
        said += _topic_chips(kind, topic) if topic else []
    return _fresh_chips(_untold(said, topic, views, cited), question)[:3]


def _asked(offer: dict) -> dict:
    """The offer with its prose: the sentence reads "Shall I remind you to X?" while the button
    keeps its pinned label "Remind you to X?" (Q4)."""
    label = str(offer["label"])
    return {**offer, "line": "Shall I remind you " + label[len("Remind you "):]} if label.startswith("Remind you ") else offer


def _fresh_chips(said: list[str], question: str) -> list[str]:
    """The chips not the question just asked, a name in its capitals ("about
    Tom", never "about tom": the who path lower-cases the name it asked
    about), one of each kind: "the latest on social connections" and "the
    latest on conversation" are one ask said twice (audit 1031 C42)."""
    seen = {_ask_key(question)}
    frames: set[str] = set()
    out = []
    names = _NAMES.get()
    views = list(_VIEWS.get())
    for q in said:
        q = composer_chip_subject.fix_chip(q, views, question)
        q = re.sub(r"\b[a-z]+\b", lambda m: m.group(0).capitalize() if m.group(0) in names else m.group(0), q)
        if q and _ask_key(q) not in seen and _chip_frame(q) not in frames:
            seen.add(_ask_key(q))
            frames.add(_chip_frame(q))
            out.append(q)
    return out


_FRAME_CUT = lazy_compile(r"\s(?:about|on|in|with)\s|[“\"]")


def _chip_frame(chip: str) -> str:
    """A chip's words before its subject: its kind of ask."""
    return _FRAME_CUT.split(re.sub(r"\bwhat's\b", "what is", chip.lower()))[0].strip()


#: Nouns for a person, said with "my" in a chip when the question gave
#: none ("uni friend" is "my uni friend").
_PERSON_NOUNS = frozenset(
    "friend mate mum mom dad brother sister partner boss teacher tutor girlfriend boyfriend wife husband flatmate "
    "roommate housemate cousin aunt uncle son daughter colleague coworker mentor therapist coach grandma grandpa nan".split())


_CHIP_WORD = lazy_compile(r"[\w'&-]+")


def _chip_hits(wanted: list[str], lower: list[str]) -> list[int]:
    """Where in the question the topic's words were typed; none unless each one was."""

    def means(term: str, word: str) -> bool:
        return word == term or composer._stem(word) == composer._stem(term) or term in composer.subject_terms(word)  # noqa: SLF001

    hits = [i for i, w in enumerate(lower) if any(means(t, w) for t in wanted)]
    if not hits or not all(any(means(t, lower[i]) for i in hits) for t in wanted):
        return []
    return hits


def _chip_owner(lower: list[str], first: int, last: int) -> str:
    """The "my" or "the" a chip's subject carries, from the word before it."""
    before = lower[first - 1] if first else ""
    owner = {"my": "my", "your": "my", "our": "our", "the": "the"}.get(before, "")
    return "my" if not owner and lower[last] in _PERSON_NOUNS else owner


def _chip_subject(topic: str, question: str) -> str:
    """The subject a chip asks about, in the person's own words (INBOX 1483:
    "What's the latest on university friend?" for "my uni friend"): the
    words they typed for it, with their "my" or "the", never the search's
    expansion ("university" for "uni") or the verb they did ("miss bus" for
    "did I miss the bus" is "the bus"). A chip is the person speaking, so
    their "my" stays "my"."""
    asked = _CHIP_WORD.findall(question)
    lower = [w.lower() for w in asked]
    hits = _chip_hits(topic.lower().split(), lower)
    if not hits:
        return topic
    #: "did I miss the bus": what they did is not what it is about.
    while len(hits) > 1 and lower[hits[0] - 1 : hits[0]] == ["i"]:
        hits = hits[1:]
    first, last = hits[0], hits[-1]
    if last - first > 4:
        return topic
    cased = {w.lower(): w for w in topic.split()}
    span = " ".join(cased.get(w.lower(), w) for w in asked[first : last + 1])
    return f"{_chip_owner(lower, first, last)} {span}".strip()


#: Questions about the subject asked, by the answer's shape: what an answer
#: of that shape leaves to ask (INBOX 1466).
_NEXT_ABOUT = {
    "overview": ("What's the latest on {t}?", "When did I last write about {t}?"),
    "when": ("What else have I saved about {t}?", "What's the latest on {t}?"),
    "fact": ("What else have I saved about {t}?", "When did I last write about {t}?"),
}


def _ask_key(question: str) -> str:
    return composer_dialogue.ask_key(question)


def _plain_result(text: str, note_id: int | None) -> dict:
    """A one-line reply, cited to the note it read an age from (none when no note says one)."""
    out = _Out()
    out.lines.append(text)
    if note_id is not None:
        text = cite_marks.plain(text)
        out.rows.append({"sentence": text, "note_id": note_id, "source": text, "start": 0, "end": len(text), "score": 1.0, "digest": True, "kind": "note"})
    return _result(out, "fact", "")


def _one_word_result(note: dict) -> dict:
    """The answer for a note that is one word, cited to that note (round 2 E11)."""
    out = _Out()
    out.lines.append(composer_oneword.say(note))
    text = out.lines[0]
    word = " ".join(str(note.get("content") or "").split())
    out.rows.append({
        "sentence": text, "note_id": note.get("source_id", note.get("id")), "source": word, "start": 0, "end": len(word),
        "score": 1.0, "digest": True, "kind": "note",
    })
    return _result(out, "fact", "")


def _result(out: _Out, kind: str, question: str) -> dict:
    if not out.next:
        out.next = _next_asks(kind, question, out.rows)
    _polish_out(out, kind)
    #: One paragraph a line: a single newline inside a paragraph is a space
    #: to every markdown reader, so the labelled lines ran together.
    paragraphs = composer_clean.paragraphs(list(out.lines) + out.more + out.closing[: 2 + len(out.insights)])
    #: A reminder is offered to a question about a date or a task, never to "how much is the budget".
    if out.offer and out.offer.get("kind") == "reminder" and _ASKED_AS.get() is not None and not _REMINDABLE.search(_ASKED_AS.get() or ""):
        out.offer = None
    if out.offer:
        out.offer = _asked(out.offer)
        paragraphs.append(out.offer.get("line") or out.offer["label"])
    #: A full-width stop or closing bracket already ends the quoted sentence,
    #: so no ASCII stop follows it ("（笑）." read as a stray dot, INBOX 1524);
    #: after a bare CJK character the stop is the full-width one.
    text = _CJK_STOP.sub(lambda m: m.group(1) + ("" if m.group(1) in _CJK_ENDS else "。"), composer_account.joined(paragraphs))
    n = len(out.rows)
    return {
        "text": text,
        "grounding": out.rows,
        #: `digest` and `offer` ride on the support too: it is what the Ask
        #: box hands its grounding renderer, which then draws one mark a line
        #: and no chips or count under the answer.
        "support": {"supported": n, "sentences": n, "unsupported": [], "digest": True, "offer": out.offer, "shape": kind, "more": _more(out), "threads": list(out.threads),
                    "figure": _lead_figure(out.lines[0]) if kind == "count" and out.lines else None},
        "shape": f"digest:{kind}",
        "parts": [("template", text)],
        "next": list(out.next),
        "next_parts": [[("template", n)] for n in out.next],
        "insights": list(out.insights),
        "broad": kind == "overview",
        **({"held": True} if getattr(out, "held", False) else {}),
        "digest": True,
        "offer": out.offer,
    }


def _subject_tags(asked: str, members: list) -> Counter:
    """The members' tags that name the subject ("cloud" for cloud computing): "uni" on a psych note files other
    subjects beside it, and "tell me more" about psych is all the psych there is, never the data structures lab (B8)."""
    named = set(re.findall(r"[a-z0-9]+", asked.lower()))
    return Counter(str(t).lower() for v in members for t in v.note.get("tags") or [] if str(t).lower() in named)


def filed_beside(asked: str, members: list, views: list) -> dict | None:
    """"What else" after every note on the subject was said: the notes filed beside them (the same
    tag) are what else, "Serverless" under cloud, never "that's all" while they go unsaid (L-chat-637)."""
    from tessellate.ai.composer_digest_lines import _row
    from tessellate.ai.composer_digest_members import _count

    said = {v.id for v in members}
    for tag, _n in _subject_tags(asked, members).most_common(1):
        rest = [v for v in views if v.id not in said and v.sentences and tag in {str(t).lower() for t in v.note.get("tags") or []}][:4]
        if not rest:
            return None
        out = _Out()
        out.lines.append(PHRASES["filed_more"].format(topic=_topic(asked, members), count=_count(len(rest)).split()[0], tag=tag))
        for v in rest:
            line = "You wrote " + " and ".join("“" + x.text.strip().rstrip(".") + "”" for x in v.sentences[:2]) + "."  # each sentence in its own pair (L-chat-1662)
            out.lines.append(line)
            out.rows.append(_row(line.rstrip("."), Fact(v, v.sentences[0], "", "")))
        return _result(out, "more", asked)
    return None
