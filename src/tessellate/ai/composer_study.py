"""Study help with no model: quiz me, flashcards, key terms, a short summary
(INBOX 1351: "just as good and extremely smart" without Ollama).

`answer(ctx)` reads a question and returns a `Reply` or None. Everything it
says about a note is that note's own words (`study.py`); the frames around
them ("Correct.", "Not quite. Your note says:") have several wordings, chosen
by the chat's seed so a retry reads differently and the same chat reads the
same.

A quiz keeps no state on the server. Each question is asked under a header
line, `**Quiz on <topic>** · question 2 of 6 · score 1 of 1`; the next turn
finds the last such header in the dialogue, rebuilds the same deck from the
same notes in the same order, grades the reply against the question asked,
and writes the next header. If the notes changed meanwhile and the question
is no longer in the deck, the quiz says so and starts over.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date

from tessellate.ai import composer_cards, composer_day_said, composer_frame, composer_overview, composer_rank, composer_twenty, factgraph, filed_name, realise, recognise, study
from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_quiz_set as quiz_set
from tessellate.ai.composer_decks import (
    _FLASH_LIST,
    over,
    _RETRY,
    _continue_quiz,
    _flashcards,
    _last_header,
    _retry_quiz,
    resumes,
    _save_quiz,
    settings,
    _start_quiz,
    saving,
    saving_deck,
    save_deck,
    deck_text_titled as deck_text_titled,
)
from tessellate.ai.composer_study_base import (
    _FILLER,
    Ctx,
    Reply,
    _body_matches,
    _link,
    _target,
    _titled_as,
    ABOUT_LEAD,
    category_notes,
    match,
    pick,
    topic_notes,
)
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

__all__ = ["deck_text_titled"]  # re-exported: routes_read reads it here


def _quiz_named(question: str):  # noqa: ANN202
    """"20 questions" is the game, "20 questions on cells" a quiz."""
    return None if composer_twenty.played(question) else match(quiz_set.style_of(question)[0])


def owns(question: str, history: list[dict]) -> bool:
    """Whether a Chat turn is the quiz flow's whatever answers it (CHAT_PLAN
    decision 82, L-chat-283): a quiz or flashcard ask, or a reply to a quiz
    question still running. Ahead of a count, a list and a note search: the
    owner's "quiz me" was once answered "Counted your notes"."""
    found = _quiz_named(question)
    if (found is not None and found[0] in ("quiz", "flash")) or composer_cards.owns(question, history):
        return True
    last = str((history or [{}])[-1].get("answer") or "") if history else ""
    if saving_deck(question, last) or (quiz_set.parse(question) is not None and (over(last) or _FLASH_LIST.search(last))):
        return True
    if "Quiz finished" in last:
        return bool(_RETRY.match(question.strip())) or saving(question, last)
    return _last_header(last) is not None or resumes(question, history or [])


#: The words a note of a line or two has at most.
_SHORT_NOTE = 30


def answer(ctx: Ctx) -> Reply | None:
    """A flashcard run's turn (composer_cards), else a study reader's."""
    got = composer_cards.answer(ctx, _flashcards)
    if isinstance(got, tuple):
        #: A deck run to the end moves its saved set on in the review queue (L-chat-3668).
        ended = re.match(rf"{composer_cards.DONE}: every one of the \d+ cards from \*\*(?P<t>.+?)\*\*", got[0])
        return Reply(got[0], asks=got[1], study={"kind": "deck", "name": ended["t"], "reviewed": True} if ended else None)
    return got or _answer(ctx)


def _answer(ctx: Ctx) -> Reply | None:
    question, brief, detail = _length_ask(ctx)
    if saving(question, ctx.last_answer):
        return _save_quiz(ctx)
    if got := settings(ctx, match):
        return got
    found, style = (None, "") if _retrying(ctx, question) else _styled(question)
    if found:
        kind, topic, count = found
        if kind.startswith("summary"):
            level = -1 if (brief or kind == "summary-brief") else 1 if (detail or ctx.follow_kind == "more") else 0
            return None if level == 0 and _told_whole(ctx, topic) else _summary(ctx, topic, level)
        if kind == "terms":
            return _terms(ctx, topic, more=ctx.follow_kind == "more")
        if kind == "flash":
            return replace(_flashcards(ctx, topic), study=None)  # kept only on "save them" (L-chat-758)
        return _start_quiz(ctx, topic, count, style)
    return _retry_quiz(ctx) if _retrying(ctx, question) else _continue_quiz(ctx)


def _told_whole(ctx: Ctx, topic: str) -> bool:
    """A subject held in notes of a line or two ("give me a summary of the allotment") is told as one piece by the digest: a
    list of them is the notes again, each cut in two by its own link (L-chat-8503). "My allotment notes" asks for the list."""
    if not composer_overview.topic(ctx.question) or re.search(r"\bnotes?\b", topic or "", re.I) or _bullets_asked(ctx.question):
        return False
    found = topic_notes(topic, ctx, limit=8)
    if len(found) == 1 and len(str(found[0].get("content") or "").split()) < 2:
        found += _body_matches(study.content_stems(topic), ctx, 8)  # a note that is only the name, and the notes that say things of it
    return len(found) > 1 and all(len(str(n.get("content") or "").split()) <= _SHORT_NOTE for n in found)


def _styled(question: str) -> tuple[tuple | None, str]:
    """What the ask matches and the quiz style it names; cards asked for with a style are a quiz (they have no choices)."""
    asked, style = quiz_set.style_of(question)
    found = match(asked)
    return (("quiz", *found[1:]) if found and style and found[0] == "flash" else found), style


def _length_ask(ctx: Ctx) -> tuple[str, bool, bool]:
    """The question less a length follow-on's "Briefly," or "in detail"."""
    question, brief = ctx.question, False
    if ctx.follow_kind == "length" and question.lower().startswith("briefly,"):
        question, brief = question[8:].strip(), True
    detail = ctx.follow_kind == "length" and question.rstrip("?. ").lower().endswith("in detail")
    if detail:
        question = re.sub(r"\s+in detail\W*$", "", question, flags=re.I)
    return question, brief, detail


def _retrying(ctx: Ctx, question: str) -> bool:
    """"Retry the ones I missed", said after a quiz's finish (L-chat-286)."""
    return "Quiz finished" in ctx.last_answer and bool(_RETRY.match(question.strip()))


# --- summary, terms, flashcards ---------------------------------------------------



_EMPHASIS = lazy_compile(r"\*\*(.+?)\*\*|(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)")


def _stopped(sentences: list[str]) -> str:
    """Sentences read as one run: each ends with a stop, so a label line
    ("Attendees: Sara, Tom, Priya") is not glued to the next one. The note's
    own emphasis marks are not shown as asterisks (audit 1031 C23)."""
    return _EMPHASIS.sub(lambda m: m.group(1) or m.group(2), " ".join(s if s.rstrip().endswith((".", "!", "?", ":", "…")) else s.rstrip() + "." for s in sentences))


def _list_said(note: dict) -> str:
    """A note that is only a list, summarised by its items and counts."""
    gist = study.list_gist(str(note.get("content") or ""))
    if gist is None:
        return ""
    kind, items, ticked = gist
    shown = realise.join_items(items[:6]) + ("" if len(items) <= 6 else f", and {len(items) - 6} more")
    count = f"{len(items)} item{'s' if len(items) != 1 else ''}"
    state = "" if kind == "list" else (", none ticked" if not ticked else ", all ticked" if ticked == len(items) else f", {ticked} ticked")
    return f"{_link(note)} is a {kind} of {count}{state}: {shown}."


def _dated(parts: list, note: dict, today: date | None) -> list:
    """A summary's sentences with the note's own relative days said as dates: "the 14th of next month" in a note of
    November is 14 December (audit b1, 2026-12-22)."""
    written = factgraph._anchor(note)  # noqa: SLF001
    if written is None:
        return parts
    token = composer_day_said._TODAY.set(today or written)  # noqa: SLF001
    try:
        return [(title, [composer_day_said._pin(said, written) for said in sents]) for title, sents in parts]  # noqa: SLF001
    finally:
        composer_day_said._TODAY.reset(token)  # noqa: SLF001


def _summary_text(ctx: Ctx, notes: list[dict], parts: list, level: int) -> str:
    note = notes[0]
    head = compose.head("study_summary", ctx.mood, link=_link(note)) if level <= 0 else f"{_link(note)} in more detail:"
    lines = [head, ""]
    for title, sents in parts:
        title = "" if title == composer_frame.note_title(note) else title
        lines.append("- " + (f"**{title}**: " if title else "") + _stopped(sents))
    if len(notes) > 1:
        lines += ["", "Other notes that match: " + "; ".join(_link(n) for n in notes[1:]) + "."]
    more = sum(len(s) for _t, s in study.summary(str(note.get("content") or ""), 1)) > sum(len(s) for _t, s in parts)
    if level < 1 and more:
        lines += ["", "Say “more” for the rest."]
    return "\n".join(lines)


def _several(ctx: Ctx, topic: str) -> Reply | None:
    """A subject several notes are about ("summarise harbor") is one summary of
    them, the defining note first, never the lead note alone (G11)."""
    found = topic_notes(topic, ctx, limit=6)
    if len(found) == 1 and _bullets_asked(ctx.question) > sum(len(sents) for _t, sents in study.summary(str(found[0].get("content") or ""), 1)):
        #: Three points were asked for and the note named for the subject holds one: the notes that say it hold the rest.
        found += [n for n in _body_matches(study.content_stems(topic), ctx, 6) if n is not found[0]]
    if len(found) < 2 or re.search(r"\bthis\b", topic or "", re.I):
        return None
    if not _bullets_asked(ctx.question) and any(composer_frame.note_title(n).lower() == (topic or "").strip().lower() for n in ctx.notes):
        return None
    return _summaries(ctx, found, _subject(topic))


def _summary(ctx: Ctx, topic: str, level: int) -> Reply | None:
    #: A category by name ("summarise my lecture notes" for the category
    #: "Lecture notes") is all of its notes, not the one whose title has the
    #: word; a note titled exactly as asked still wins.
    named = category_notes(topic, ctx, limit=8)
    if len(named) > 1 and not any(composer_frame.note_title(n).lower() == (topic or "").strip().lower() for n in ctx.notes):
        return _summaries(ctx, named, _subject(topic))
    if (many := _several(ctx, topic)) is not None:
        return many
    notes, reply = _target(ctx, topic, "Summarise", "summarise", strict=True)
    if not notes:
        return reply
    if (many := _plural(ctx, topic, notes)) is not None:
        return many
    parts = _dated(study.summary(str(notes[0].get("content") or ""), level), notes[0], ctx.now.date())
    if not parts:
        return Reply(_list_said(notes[0]) or _too_little(notes[0]))
    return Reply(_summary_text(ctx, notes, parts, level))


def _plural(ctx: Ctx, topic: str, notes: list[dict]) -> Reply | None:
    """"summarise my X notes": every note of the set, else None."""
    if not re.search(r"\bnotes\b", topic or "", re.I) or re.search(r"\bthis\b", topic or "", re.I):
        return None
    #: "summarise my social skills notes" names one note's subject: the notes tagged as it is are the set (L-chat-485).
    notes = notes if len(notes) > 1 else _kin(ctx, notes[0], _subject(topic))
    return _summaries(ctx, notes, _subject(topic)) if len(notes) > 1 else None


def _kin(ctx: Ctx, note: dict, subject: str) -> list[dict]:
    """`note` first, then the notes sharing a tag (its category when it has none) the subject names."""
    def marks(n: dict) -> set[str]:
        return {str(t).lower() for t in n.get("tags") or []} or {"@" + str(n.get("category") or "").lower()} - {"@"}

    #: Only a tag the subject says widens the set: "notes on Tom" is never every note in Personal (test_composer_subject_1029).
    words = set(re.findall(r"\w+", subject.lower()))
    own = {m for m in marks(note) if set(re.findall(r"\w+", m)) & words}
    return [note, *(n for n in ctx.notes if n is not note and n.get("id") != note.get("id") and own & marks(n))]


def _subject(topic: str) -> str:
    """The subject a summary was asked of, without "my", "the" or "notes"."""
    said = _FILLER.sub(" ", topic or "").strip(" ,")
    said = ABOUT_LEAD.sub("", said)
    return re.sub(r"^(?:my|the|all)\s+|\s+notes?$", "", said, flags=re.I).strip()


def _too_little(note: dict) -> str:
    """A note with no more than a line or two is said as it is: the sentence
    itself is the summary (G11: the answer was "too little in it")."""
    body = " ".join(str(note.get("content") or "").split())
    title = composer_frame.note_title(note)
    rest = body[len(title):].strip(" :-") if body.startswith(title) else body
    #: A title-less line longer than its name is said whole, never ": ."; a line that is all name is only a title (L-chat-485).
    #: A name cut short ("“Onboarding: Cut sign-up from nine fields…”") has not said it either.
    if not re.search(r"\w", rest) and (body != title or "…" in _link(note)) and not str(note.get("content") or "").lstrip().startswith("#"):
        rest = body
    if not rest:
        return f"{_link(note)} is only a title, so there is nothing more to summarise."
    return f"{_link(note)} is short, so here it is whole: {rest[:240]}"


_SUMMARY_CAP = 6


def _summary_line(note: dict, today: date | None = None) -> str:
    """One note's bullet in a several-notes summary."""
    #: One sentence a section drops a short note's second fact (the date
    #: beside the topic), so a note with a single section gets its first
    #: four sentences; a long one still gets a line per section.
    parts = study.summary(str(note.get("content") or ""), -1)
    if len(parts) < 2:
        parts = study.summary(str(note.get("content") or ""), 1)
    body = " ".join(_stopped(sents) for _t, sents in _dated(parts[:3], note, today) if sents)
    body = " ".join(re.split(SENTENCE_END + r"\s+", body)[:4]) if len(parts) < 2 else body
    body = composer_frame.name_rest(note, body) or _items_line(str(note.get("content") or ""))
    #: A one-line note's name is all of it: the line is the name, never "Only a title" (L-chat-485).
    return f"- {_link(note)}: {body}" if body else f"- {_link(note)}"


_LIST_LINE = lazy_compile(r"^[^\S\n]*(?:[-*+]|\d{1,3}[.)])\s+(\[[ xX]\]\s+)?(.+?)\s*$", re.M)


def _items_line(content: str) -> str:
    """A note that is only a list (a packing checklist) has no sentences for
    the summary; its items are its content, so they are said, never "only a
    title" (deep audit 1212 row 7)."""
    found = [(box, text) for box, text in _LIST_LINE.findall(content) if text.strip()]
    if not found:
        return ""
    names = [text.rstrip(".") for _box, text in found]
    shown = ", ".join(names[:4]) + (f" and {realise.count_word(len(names) - 4)} more" if len(names) > 4 else "")
    boxes = [box for box, _text in found if box]
    left = sum(1 for box in boxes if box.strip().lower() == "[ ]")
    tail = f", {realise.count_word(left)} still open" if boxes and left else ""
    return f"{realise.count_word(len(names)).capitalize()} items{tail}: {shown}."


_BULLETS = lazy_compile(r"\b(?:in|as|with|into)\s+(?:just\s+|only\s+)?(?P<n>\d{1,2}|one|two|three|four|five|six|seven|eight)\s+(?:short\s+)?(?:bullet(?:ed)?\s*(?:points?|items?|lines?)?|bullets?|points?)\b", re.I)
_COUNT_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight".split())}


def _bullets_asked(question: str) -> int:
    """"in 3 bullet points" is a parameter of the summary: how many bullets, 0 when none was asked."""
    m = _BULLETS.search(question or "")
    if not m:
        return 0
    n = m.group("n").lower()
    return int(n) if n.isdigit() else _COUNT_WORDS[n]


def _points(note: dict) -> list[str]:
    """A note's sentences, each a point linked to it; a note of one line is its own point."""
    content = str(note.get("content") or "").strip()
    if sents := [x for _t, group in study.summary(content, 1) for x in group]:
        return [f"{_link(note)}: {_stopped([x])}" for x in sents]
    return [f"[{_stopped([content.lstrip('# ')])}](#/notes/{note.get('id')})"] if content else []


def _bulleted(notes: list[dict], n: int, subject: str) -> Reply:
    """Exactly `n` bullets over `notes`: each note's first sentence, then its next, round and round, so one note
    never fills the list while another is left out."""
    pools = [_points(note) for note in notes]
    lines = [f"- {texts[depth]}" for depth in range(max(map(len, pools), default=0)) for texts in pools if depth < len(texts)][:n]
    about = f" of your {subject} notes" if subject else ""
    return Reply(f"The short version{about}, in {realise.count_word(len(lines))} point{'' if len(lines) == 1 else 's'}:\n\n" + "\n".join(lines))


def _summaries(ctx: Ctx, notes: list[dict], subject: str = "", *, head: str = "", cap: int = _SUMMARY_CAP) -> Reply:
    """Several notes asked for together ("summarise my COMP2001 notes"): each
    in a line or two, newest first, never the first one alone."""
    #: One ranking rule (L-chat-318): the note titled for the subject first, then the rest as they came;
    #: the cap cuts the tail of that order, never the oldest, defining note.
    if subject:
        notes = composer_rank.ranked(notes, subject)
    if (n := _bullets_asked(ctx.question)) and notes:
        return _bulleted(notes, n, subject)
    shown = notes[:cap]
    #: The head counts the list below it (L-chat-334): "7 notes match" over six paragraphs disagreed.
    if head:
        lines = [head, ""]
    elif len(notes) > len(shown):
        lines = [f"{len(notes)} notes match. The short version of the first {realise.count_word(len(shown))}:", ""]
    else:
        lines = [pick(ctx.seed, "multihead", (f"{len(notes)} notes match. The short version of each:", f"Here are your {len(notes)} matching notes, one short paragraph each:")), ""]
    lines += [_summary_line(note, ctx.now.date()) for note in shown]
    if len(notes) > len(shown):
        lines += ["", f"And {len(notes) - len(shown)} more matching."]
    #: The subject as the notes write it ("Harbor"), not as it was typed.
    for note in notes:
        found = re.search(rf"\b{re.escape(subject)}\b", composer_frame.note_title(note), re.I) if subject else None
        if found:
            subject = found.group(0)
            break
    asks = [f"What is the latest on {subject}?", f"What is still open in {subject}?"] if subject else []
    return Reply("\n".join(lines), asks=asks)


def _terms(ctx: Ctx, topic: str, *, more: bool = False) -> Reply | None:
    notes, reply = _target(ctx, topic, "Key terms in", "list the key terms of", strict=True)
    if not notes:
        return reply
    note = notes[0]
    found = study.key_terms(str(note.get("content") or ""), limit=24 if more else 10)
    if more:
        found = [t for t in found if f"**{t[0]}**" not in ctx.said][:14]
    if not found:
        return Reply(f"{_link(note)} has no bold words, definitions or section names I could take for terms." if not more
                     else "That was every term I could find.")
    head = compose.head("study_terms", ctx.mood, link=_link(note))
    lines = [head, ""] + [f"- **{t}**" + (f": {g}" if g else "") for t, g in found]
    if not more and len(study.key_terms(str(note.get("content") or ""), limit=24)) > len(found):
        lines += ["", "Say “more” for the rest."]
    return Reply("\n".join(lines), asks=[f"Quiz me on {composer_frame.note_title(note)}"])



_OPEN = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+|can you |could you )*(?P<verb>open|show me|show|go to|take me to|pull up|bring up|jump to|find and open)\s+(?:my |the |all my |all the )?(?P<t>.+?)\W*$", re.I)
#: "the Sara note", "my Dentist note": a note said by its title and nothing more.
_BARE_NOTE = lazy_compile(r"^(?:the|my)\s+(?P<t>[\w'’ -]{1,60}?)\s+note\W*$", re.I)
_OPEN_NOT = lazy_compile(r"^(?:a new|new|a|an|settings?|chat|the chat|help|guide|the guide|tab|statistics|calendar|timeline|graph|reminders?|tasks?|whiteboard|board|map|the app|search|library|inbox|today)\b|(?:recycle |rubbish )?(?:bin|trash)$|(?:the )?archive$|appearance$|(?:keyboard )?shortcuts$|[\w ]+ settings$", re.I)


#: "Show notes from October": the notes of a time, not a note called that
#: (audit 1030 Z28); the listing reader answers it.
_LISTING = lazy_compile(r"^(?:all |my |the )*(?:notes|entries)\b", re.I)


def _lists_a_time(topic: str) -> bool:
    return bool(_LISTING.match(topic)) and recognise.without_windows(topic) != topic



def _not_an_open(ctx: Ctx, found: re.Match) -> bool:
    """Whether the words are something other than "open these notes"."""
    #: "show me notes about X" is a listing Chat draws with previews (the
    #: tool's rows); only a verb that opens is answered the same in both.
    if not ctx.ask and found.group("verb").lower().startswith("show"):
        return True
    #: "pull up my uni notes", "show me all of my university notes": the notes
    #: on a subject, said whole (the overview), not links to pick from.
    if ctx.ask and found.group("verb").lower().split()[0] in ("show", "pull", "bring") and filed_name.shows_the_lot(ctx.asked or ctx.question or ""):
        return True
    topic = found.group("t")
    return bool(_OPEN_NOT.match(topic) or _lists_a_time(topic) or re.match(r"^(?:it|that|this)\b", topic, re.I))


def deck_saved(ctx: Ctx) -> Reply | None:
    """"Save them" after a deck, ahead of the readers that would take "them" as a follow-on (L-chat-758)."""
    return save_deck(ctx) if saving_deck(ctx.asked or ctx.question, ctx.last_answer) else None


def open_named(ctx: Ctx) -> Reply | None:
    """Ask cannot open things itself, but it can point: "open my lecture
    notes" is the links to the notes that name it. Chat answers the same
    (audit 1029 C20): "open the sourdough starter" was a digest of three loaf
    notes there, and the same words in Ask pointed at the starter."""
    said = " ".join((ctx.asked or ctx.question or "").split())
    found = _OPEN.match(said)
    if found is None and (bare := _BARE_NOTE.match(said)):
        #: "the Sara note" names the note titled Sara (round 1 D1): that note, not a five-note overview.
        titled = _titled_as(bare.group("t") + " note", ctx, True)
        if titled:
            return Reply(pick(ctx.seed, "openone", ("Here it is:", "Open it from here:", "This one:")) + f" {_link(titled[0])}")
    if not found or _not_an_open(ctx, found):
        return None
    notes = topic_notes(found.group("t"), ctx, limit=5, open_one=not found.group("verb").lower().startswith("show"))
    if not notes:
        return None
    #: Several in Chat: its open tool picks or asks, as the starter expects.
    if len(notes) > 1 and not ctx.ask:
        return None
    if len(notes) == 1:
        return Reply(pick(ctx.seed, "openone", ("Here it is:", "Open it from here:", "This one:")) + f" {_link(notes[0])}")
    return Reply(f"{len(notes)} notes match. Pick one:\n\n" + "\n".join(f"- {_link(n)}" for n in notes))

