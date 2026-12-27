"""The chips that continue a conversation (fable-composer-1110 F5).

A chip is the next thing a person would ask, taken from what the answer showed (the turn's
frame: its notes, the person, the days, the list rows), never from the question's leftover
words, never the question just asked, and a button that acts only proposes: "Remind me the
day before" opens the usual Confirm card. Pure: the callers hand in the frame, the notes the
frame names and the chat's earlier questions. The model-off and model-on paths both call it.
"""

from __future__ import annotations

import re

from tessellate.core import first_line, note_marks
from tessellate.core.calendar_words import WEEKDAY_ANY
from tessellate.core.lazyre import lazy_compile
from tessellate.ai import composer_chat, composer_figures, composer_frame, realise, recognise_questions
from tessellate.core.sentence_end import SENTENCE_END

MAX_CHIPS = 4
#: The generic trio (`composer_talk.acts_for`): only on a first turn or after a stumped one.
GENERIC = frozenset({"what did i write this week?", "notebook statistics", "what can you do?"})
#: The answer to a reminder with no time says its own choices (`composer_replies.ASK_WHEN`).
#: Under a hello or thanks that has no answer before it to resume (L48).
STARTERS = ["What is due soon?", "What did I write yesterday?", "What are my open tasks?"]
TIME_CHIPS = ["Tomorrow at 9", "Friday afternoon", "In an hour"]
#: Every line of `composer_replies.ASK_WHEN`: one goes on to list the times, and one asks with no question mark.
_ASKS_TIME = re.compile(r"(?:\b(?:when|what time|at what time)\b[^?\n]*\b(?:remind|reminder|reminded)\b[^?\n]*\?(?:[^?\n]*\?)?|\bgive a time for the reminder\b[^?\n]*\.)\s*$", re.I)
_ABOUT = re.compile(r"^(?P<head>.*?\b(?:about|on|for|of)) (?P<subject>(?:the )?[^?]+?)\?$", re.I)
_NAMED = re.compile(r"^(?:When did I (?:last )?write about|What(?:'s| is) the latest on|What else have I saved about|What do I know about|What else do my notes say about|Tell me more about) ", re.I)
_ARTICLE = {"the", "a", "an", "my", "our"}
_SHAPE_STOP = frozenset("and of in on for with to a an the my our is".split())

#: (what the note says, the question it opens, a word that means the answer already said it)
_FACTS = [
    (r"\bwith (?:Dr|Mr|Mrs|Ms|[A-Z][a-z]+)\b", "Who is it with?", "with"),
    (r"\bask (?:about|him|her|them)\b", "What should I ask?", "ask"),
    (r"\b(?:in room|room [A-Z]?\d|at [A-Z][a-z]+ [A-Z])", "Where is it?", "room"),
    (r"\bbring\b", "What should I bring?", "bring"),
    (r"[$£€]\d|\bcost\b|\bprice\b", "How much does it cost?", "$"),
    (r"\b(?:worth|grade|covers)\b", "What does it cover?", "covers"),
]
_PERSON_FACTS = [
    ("birthday", "When is {p}'s birthday?"),
    (r"\blikes?\b|\bloves?\b|\bprefers?\b", "What does {p} like?"),
    (r"\bnumber\b|\bphone\b", "What is {p}'s number?"),
    (r"\bvisit|\bmoved\b|\bcoming\b", "What is {p} up to?"),
]


def norm(chip: str) -> str:
    """A question without its case, punctuation or "'s": "What's the latest on X?" and "What is the latest on X" are one."""
    text = re.sub(r"[^\w\s]", " ", str(chip).lower().replace("what's", "what is"))
    return " ".join(w for w in text.split() if w not in {"the", "a", "last"})


def _words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z][a-z-]+", text.lower().replace("'s", "").replace("’s", ""))}


_THING = re.compile(r"(?:\b(?:the|a|an|my|our|your|his|her|their)|['’]s) (?:[a-z]+ )?([a-z]{3,})", re.I)
_NAME = re.compile(r"(?<=[a-z,] )([A-Z][a-z]{2,})")


def vocabulary(notes: list[dict], frame: dict) -> set[str]:
    """The words the notes call things: title words, tags, the person, what they say after an article and their names; never the question's own words."""
    vocab = _words(str(frame.get("person") or ""))
    for note in notes:
        vocab |= _words(composer_frame.note_title(note))
        tags = note.get("tags") or []
        vocab |= _words(" ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags))
        body = str(note.get("content") or "")
        #: What the notes put after "the", "my" or "'s" is a thing; a capital mid-sentence is a name.
        vocab |= _words(" ".join(_THING.findall(body) + _NAME.findall(body)))
    return vocab


def _subject_parts(subject: str) -> tuple[str, list[str]]:
    words = subject.split()
    owner = words[0].lower() if words and words[0].lower() in _ARTICLE else ""
    return owner, (words[1:] if owner else words)


def _named_by_notes(core: list[str], vocab: set[str]) -> bool:
    content = [w for w in _words(" ".join(core)) if w not in _SHAPE_STOP]
    return 0 < len(core) <= 4 and bool(content) and all(w in vocab for w in content)


def clean(chip: str, vocab: set[str], titles: set[str]) -> str:
    """The chip with a grammatical subject, or "" when its subject is no thing the notes name
    ("the Kyoto", "finish piranesi", "the latest on badly", "feeling pretty tired today, slept badly")."""
    found = _ABOUT.match(chip) if isinstance(chip, str) and not chip.startswith("Open ") and _NAMED.match(chip) else None
    if not found:
        return chip
    subject = found.group("subject").strip()
    owner, core = _subject_parts(subject)
    if "," in subject or not _named_by_notes(core, vocab):
        return ""
    name = " ".join(core)
    #: A lone proper name takes no article: "the Kyoto" is "Kyoto".
    if owner == "the" and len(core) == 1 and core[0][:1].isupper() and name.lower() not in titles:
        owner = ""
    return chip.replace(subject, f"{owner} {name}".strip(), 1)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(SENTENCE_END + r"\s+|\n+", text) if s.strip()]


def _person_chips(person: str, body: str, said: str) -> list[str]:
    out = []
    for pattern, question in _PERSON_FACTS:
        if re.search(pattern, body, re.I) and not re.search(pattern, said, re.I):
            out.append(question.format(p=person))
    return out


def _fact_chips(body: str, said: str, asked: str) -> list[str]:
    out = []
    for pattern, question, spoken in _FACTS:
        if re.search(pattern, body) and spoken not in said.lower() and spoken not in asked.lower():
            out.append(question)
    return out


def _rows_chips(shown: list[dict], text: str) -> list[str]:
    """What a pair of budgets raises, and the other rows of a list (an Open for each, not the first only).
    "Which is higher?" only when two budgets list their lines or the answer holds two figures (L-chat-320)."""
    titles = [composer_frame.note_title(n) for n in shown]
    #: Pressed, it weighs the figures of the answer above; none there and it says it sees no two numbers (L-chat-756).
    budgets = len(shown) >= 2 and all(composer_figures.budget_lines(str(n.get("content") or "")) for n in shown[:2])
    out = ["Which is higher?"] if composer_chat.pressable(text) and (budgets or composer_chat.comparable(text)) else []
    named = composer_frame.title_line(shown[1].get("content") or "") if len(shown) >= 2 else ""
    return out + ([f"What does {realise.in_quotes(titles[1])} say?"] if named and titles[1] else [])


#: A summary ask ("what (else) do my notes say about uni", "tell me about uni"): its answer
#: spans notes, so a coming day in one of them is not what the person asked to be reminded of
#: (L-chat-37: "Remind me about Core Concepts the day before" under a summary of five notes).
_SUMMARY_ASK = re.compile(
    r"\bwhat (?:else )?(?:do|does|did) (?:my|the) (?:notes|entries) (?:say|tell me|have|mention|know|cover)\b"
    r"|\bwhat (?:else )?do i know (?:about|on)\b|\btell me about\b|\beverything (?:about|on)\b|\bsummari[sz]e\b",
    re.I,
)


#: A weekday and a time said in the present tense, or "every week": a routine, not a day (L-chat-752).
_WEEKLY = lazy_compile(rf"\b(?:every|each) (?:week|{WEEKDAY_ANY})\b|\b(?:i|we|you) (?!(?:will|plan|planned|am|are|have|had|was|were|went|played|did|got|saw|met|need|want|should|must|can|could|would|might|may)\b)[a-z]+(?: [a-z]+){{0,4}} (?:on )?{WEEKDAY_ANY}s? (?:at|in the) ", re.I)
_DATED = lazy_compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b|\b(?:next|this|last|tomorrow|yesterday)\b|\b\d{4}-\d\d-\d\d\b", re.I)


def is_routine(text: str) -> bool:
    """A weekday and a time said as a habit ("I play golf Saturday at 9am", "every week"): it has no coming day to remind of or to build a week on (L-chat-752, 756)."""
    return bool(_WEEKLY.search(text) and not _DATED.search(text))


_CLAUSE = re.compile(r"\b(?:is|was|are|were|woke|skipped)\b|\d", re.I)
#: A past-tense or mood opening ("Felt good today", "Went for a run") is a diary line, no thing to be reminded of (L-chat-756).
_DIARY = re.compile(r"^(?:felt|feel|feeling|went|had|got|did|saw|spent|bought|made|took|was|woke|slept|skipped|today|yesterday|i)\b|\b(?:today|yesterday)$|^\w+ed\b", re.I)


def _day_chips(frame: dict, title: str, today: str, said: str = "") -> list[str]:
    """A reminder for a coming day, naming what it is for; a day already past is not reminded of,
    and a summary ask is not offered one."""
    if _SUMMARY_ASK.search(str(frame.get("ask") or "")):
        return []
    #: One day only: "the day before" of two dates (flights out and back) is not one day (L-chat-327);
    #: today beside it (a note written today) is no second one.
    dates = {d for d in frame.get("dates") or [] if d != today}
    coming = len(dates) == 1 and next(iter(dates)) > today and not is_routine(said)
    #: A title that is a clause ("Maya's birthday is 9 March") or ends clipped is no name to remind about.
    if title and (_CLAUSE.search(title) or _DIARY.search(title) or title.endswith(("…", "..."))):
        return []
    return [f"Remind me about {title} the day before" if title else "Remind me the day before"] if coming else []



def _is_a_list(body: str) -> bool:
    """A note that is mostly list items (a checklist) is no single "it" to ask who or what it costs of
    (the owner, 2026-12-13: a checklist answer offered "Who is it with?" and "How much does it cost?")."""
    lines = [line for line in body.splitlines()[1:] if line.strip()]
    return len(lines) >= 3 and sum(bool(note_marks.LIST_MARK.match(line)) for line in lines) * 2 >= len(lines)


WEEK_CHIP = "What else is on that week?"


def week_chips(frame: dict, today: str, said: str = "") -> list[str]:
    """The agenda of a coming day's week; offered after the other chips, only where they leave room,
    and where the answer itself cites a date (a month, a weekday or a day number) to build the week on."""
    cited = not said or recognise_questions.cites_a_date(said)
    return [WEEK_CHIP] if cited and not is_routine(said) and any(d > today for d in (frame or {}).get("dates") or []) else []


def week_days(frame: dict, today):  # noqa: ANN001, ANN201
    """The Monday and Sunday WEEK_CHIP asks after (`composer_shift.week_of`), for the api's trial of it."""
    from tessellate.ai import composer_shift

    return composer_shift.week_of(frame, today)


def frame_chips(frame: dict, notes: list[dict], text: str, today: str = "") -> list[str]:
    """The next questions the turn's own frame opens, in the order a person would ask them: the
    person's other facts, the lead note's other facts, a coming day (a reminder), then the rows
    of a list and the question a pair of budgets raises."""
    by_id = {n.get("source_id", n.get("id")): n for n in notes}
    shown = [by_id[i] for i in (frame or {}).get("note_ids") or [] if i in by_id]
    if not shown:
        return []
    body, asked, person = str(shown[0].get("content") or ""), str(frame.get("ask") or ""), str(frame.get("person") or "")
    out = _person_chips(person, body, text) if person else []
    out += _fact_chips(body, text, asked) if (len(shown) == 1 or not person) and not _is_a_list(body) else []
    return out + _day_chips(frame, composer_frame.note_title(shown[0]) if composer_frame.title_line(body) else "", today, text) + _rows_chips(shown, text)


def asks_time(text: str) -> bool:
    """Whether the answer ends by asking when a reminder should fire."""
    return bool(_ASKS_TIME.search(str(text or "").strip()))


def _frame_notes(session, frame: dict) -> list[dict]:  # noqa: ANN001
    """The notes a frame names, as the chips read them (id and text), those still there."""
    from sqlalchemy import select

    from tessellate.core.database import Entry

    ids = [i for i in frame.get("note_ids") or [] if isinstance(i, int)]
    rows = {e.id: {"id": e.id, "content": e.content} for e in session.scalars(select(Entry).where(Entry.id.in_(ids or [0]), Entry.deleted_at.is_(None)))}
    return [rows[i] for i in ids if i in rows]


def resume_chips(session, history: list[dict] | None, today: str, question: str) -> list[str]:  # noqa: ANN001
    """The chips a small-talk reply ("thanks") ends with: the last answer's own, so the chat can
    pick up where it was. Read from the frame the turn before was sent with; none without one."""
    turns = [t for t in history or [] if isinstance(t, dict)]
    frame = next((t["frame"] for t in reversed(turns) if t.get("frame")), None)
    if not frame:
        return []
    asked = [question, *(str(t.get("question") or "") for t in turns)]
    chips = [*frame_chips(frame, _frame_notes(session, frame), str(turns[-1].get("answer") or ""), today), *week_chips(frame, today, str(turns[-1].get("answer") or ""))]
    return [c for c in chips if not spent(c, asked)][:MAX_CHIPS]


def lead(text: str) -> str:
    """The first line of an answer, as the repeat check reads it."""
    return first_line.of(text)


def kind(chip: str) -> str:
    """What sort of next ask a chip is ("open", "what else do my notes say"): one of each sort is offered (C42)."""
    return re.split(r"\s(?:about|on|in|with)\s|[“\"]", chip.lower().replace("what's", "what is"))[0].strip()


def spent(chip: str, asked: list[str]) -> bool:
    """Whether the chat already asked this (a chip pressed, or the question itself)."""
    key = norm(chip)
    return any(norm(q) == key for q in asked)
