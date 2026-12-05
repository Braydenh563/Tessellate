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

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from itertools import zip_longest

from tessellate.ai import composer_cards, composer_tables
from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_frame, filed_name, note_rank, realise, recognise, study
from tessellate.core.lazyre import lazy_compile

QUIZ_LENGTH = 6
MAX_QUIZ = 12
CARDS_SHOWN = 4

# --- the shapes a turn arrives in -----------------------------------------------------

_LEAD = r"(?:(?:please|pls|plz|can you|could you|can we|would you|lets|let's|let us|i want you to|i want to|i'd like you to|i'd like to|i would like to|go on|ok|okay|hey)[, ]+)*"
_FROM = r"(?:on|about|from|over|of|for|in|covering|using|out of|around)"
_THIS = lazy_compile(r"^(?:this|that|the|my|current|open|opened|latest|newest|last)?\s*(?:note|one|page|lecture|doc|document|file)?s?$|^(?:it|this note|that note|this one|the open note|here)$", re.I)

_QUIZ = (
    re.compile(rf"^{_LEAD}(?:quiz|test|question|drill|grill|examine|check)\s+(?:me|us)\b\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(rf"^{_LEAD}(?:(?:do|start|have|give me|run|begin|make me|set me|ask me|get me|create|generate|write)\s+)?(?:a|an|another|some|one more|(?P<n>\d{{1,2}}))?\s*(?:quick\s+|short\s+|little\s+|practice\s+|mini\s+)?(?:quiz(?:zes)?|practice questions?|practice test|test questions?|exam questions?|revision questions?|questions)\s*(?:{_FROM}\s+(?P<t>.*))?$", re.I),
    re.compile(rf"^{_LEAD}(?:test my knowledge|check my knowledge|check what i know|see what i know)\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(r"^(?:help me |let's |lets |i need to |i have to |i want to |time to |i should )(?:revise|study|cram|practi[sc]e|review for)\s+(?P<t>.+)$", re.I),
    re.compile(rf"^{_LEAD}(?:can i|could i|may i) (?:get|have|do) (?:a|an) (?:quick |short )?quiz\s*(?:{_FROM}\s+(?P<t>.*))?$", re.I),
)
_FLASH = (
    re.compile(rf"^{_LEAD}(?:make|create|generate|build|write|prepare|produce|give me|get me|do|draw up|put together|turn)\s+(?:me\s+)?(?:(?:some|a set of|a deck of|a few|\d+|my|the)\s+)?(?:flash\s?-?cards?|study cards?|revision cards?|cue cards?|index cards?)\b\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(rf"^{_LEAD}(?:turn|convert|make|change)\s+(?P<t>.+?)\s+(?:in)?to\s+(?:flash\s?-?cards?|study cards?|a quiz)$", re.I),
    re.compile(r"^flash\s?-?cards?\s*(?:" + _FROM + r"\s+)?(?P<t>.*)$", re.I),
)
_TERMS = (
    re.compile(
        rf"^{_LEAD}(?:what (?:are|is|were)|what['’]?s|list|show|give me|tell me|find|name|extract|pull out|get|display|read me)\s+(?:me\s+)?(?:all\s+)?(?:of\s+)?(?:the\s+)?(?:\d+\s+)?"
        rf"(?:key|main|important|core|central|essential|major|new|technical|useful)?\s*(?:terms|vocab(?:ulary)?|keywords?|key words|concepts|terminology|definitions)\b\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(rf"^{_LEAD}(?:glossary|vocab(?:ulary)?|key terms|keywords?)\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
)
_SUMMARY = lazy_compile(
    rf"^{_LEAD}(?P<brief>briefly\s+|quickly\s+)?(?:summari[sz]e|sum up|boil down|condense|recap|run through|run me through|go over|give me (?:a |an |the )?(?:quick |short |brief |rough )?(?:summary|recap|overview|rundown|run-?down|tl;?dr|gist)(?:\s+{_FROM})?|tl;?dr(?:\s+{_FROM})?|"
    rf"what (?:did|have|do|was|were) (?:we|i|you) (?:cover|covered|learn|learnt|learned|study|studied|go over|discuss)(?:\s+(?:in|on|during|at|about))?|what(?:['’]?s| is| was) (?:covered|inside)(?:\s+(?:in|on))?|"
    rf"what(?:['’]?s| is) the (?:gist|summary|point|main idea)\s+{_FROM})\s*(?P<t>.*)$", re.I)

_WHOLE_NOTEBOOK = lazy_compile(r"^(?:all |every |each )?(?:of )?(?:my |the )?(?:notes|notebook|everything|stuff)$", re.I)
_ASKED_ON = lazy_compile(r"\b(?:in|using)\s+(?:\d+|a few|some)\s+(?:bullet points?|bullets|sentences|lines|points)\.?$", re.I)
_FILLER = lazy_compile(r"\b(?:please|pls|thanks|thank you|for me|now)\b|[?.!]+$", re.I)


@dataclass
class Ctx:
    """Everything a study answer reads: the question, the notebook's notes
    (newest first, each `{id, content, created_at}`), the dialogue, the
    clock and the chat's seed."""

    question: str
    notes: list[dict]
    now: datetime
    history: list[dict] = field(default_factory=list)
    seed: str = ""
    open_ids: list[int] = field(default_factory=list)
    follow_kind: str = ""
    said: str = ""
    asked: str = ""
    reminders: list[dict] = field(default_factory=list)
    goals: list[dict] = field(default_factory=list)
    ask: bool = False
    prefer_numbers: bool = True
    voice: str = "natural"

    @property
    def mood(self) -> compose.Mood:
        """The turn's mood for the composition layer: the person's words,
        the voice, the chat's seed and what the last replies said."""
        said = [str(h.get("answer") or "") for h in self.history[-4:]]
        return compose.mood_of(self.asked or self.question, voice=self.voice, seed=self.seed, said=said)

    @property
    def last_answer(self) -> str:
        return str(self.history[-1].get("answer") or "") if self.history else ""


@dataclass
class Reply:
    text: str
    offer: dict | None = None
    asks: list[str] = field(default_factory=list)
    #: What the Library keeps of this turn (L-chat-285): a quiz or deck with
    #: its cards, or a finished quiz's score; `api/study_sets` writes it.
    study: dict | None = None


def pick(seed: str, key: str, options: tuple | list) -> str:
    return options[int.from_bytes(hashlib.sha1(f"{seed}|{key}".encode()).digest()[:4], "big") % len(options)]


# --- finding the note ---------------------------------------------------------------

_TOPIC_NOISE = lazy_compile(r"\b(?:my|the|notes?|about|on|of|for|in|from|and|a|an|all|everything|please|stuff|material|topic|chapter notes)\b", re.I)


def _body_matches(wanted: list[str], ctx: Ctx, limit: int) -> list[dict]:
    scored: list[tuple[int, int, dict]] = []
    for i, n in enumerate(ctx.notes):
        low = str(n.get("content") or "").lower()
        #: A cheap substring pass, then whole stems: "Tom" is a name, never
        #: the start of "tomatoes" (audit 1029 C16).
        if all(w in low for w in wanted) and set(wanted) <= set(study.content_stems(low)):
            scored.append((-sum(low.count(w) for w in wanted), i, n))
    scored.sort(key=lambda row: row[:2])
    return [row[2] for row in scored[:limit]]


def _titled_as(topic: str, ctx: Ctx, open_one: bool) -> list[dict]:
    """The one note whose title is the topic, as typed or (for "open the chess
    note") with the noise words off; empty when none is."""
    exact = [n for n in ctx.notes if composer_frame.note_title(n).lower() == topic.lower()]
    if exact:
        return exact[:1]
    #: "open the chess note" names the note titled "Chess": one note, not a menu.
    said = " ".join(_TOPIC_NOISE.sub(" ", topic).split()).lower()
    #: "show me the Dentist note" says the same (round 1 D1): "note" in the singular names one.
    one = open_one or bool(re.search(r"\bnote$", topic, re.I))
    return [n for n in ctx.notes if one and said and composer_frame.note_title(n).lower() == said][:1]


def _ranked_by_title_then_body(topic: str, wanted: list[str], ctx: Ctx, limit: int) -> list[dict]:
    titled = [n for n in ctx.notes if set(wanted) <= set(study.content_stems(composer_frame.note_title(n)))]
    #: The same ranker as Chat's lists (audit 1029 C19, C20): the note titled
    #: as the topic, then the one that defines it, then the rest.
    if titled:
        #: A note that defines the topic is about it whatever its title says.
        defining = [n for n in _body_matches(wanted, ctx, 50) if n not in titled and note_rank.key(n, note_rank.subject(topic), note_rank.stems_of(topic))[0] == 1]
        return note_rank.lead(titled + defining, topic)[:limit]
    return note_rank.lead(_body_matches(wanted, ctx, 50), topic)[:limit]


def topic_notes(topic: str, ctx: Ctx, limit: int = 3, *, open_one: bool = False) -> list[dict]:
    """The notes a topic names: those whose title holds every word of it,
    else those whose text does, best first. An empty topic, or "this note", is
    the note that is open. Empty when nothing fits."""
    topic = _FILLER.sub(" ", topic or "").strip(" ,")
    if not topic or _THIS.match(topic):
        return [n for n in ctx.notes if n.get("id") in ctx.open_ids][:limit]
    wanted = study.content_stems(_TOPIC_NOISE.sub(" ", topic))
    if not wanted:
        return []
    exact = _titled_as(topic, ctx, open_one)
    if exact:
        return exact
    found = _ranked_by_title_then_body(topic, wanted, ctx, limit)
    if found or len(wanted) != 1:
        return found
    #: A concept word ("sport") that no title or text holds is the notes titled or saying one of its members
    #: ("Swimming log"; `composer_tables.CONCEPTS`, L-chat-66).
    for member in composer_tables.CONCEPTS.get(topic.strip().lower().removesuffix(" notes").removeprefix("my "), ()):
        if found := _ranked_by_title_then_body(member, study.content_stems(member), ctx, limit):
            return found
    return []


def category_notes(topic: str, ctx: Ctx, limit: int = 6) -> list[dict]:
    """The notes filed under the category a topic names ("flashcards from
    Uni"); empty when the topic is no category of the notebook."""
    wanted = _FILLER.sub(" ", topic or "").strip(" ,").lower()
    wanted = re.sub(r"^(?:my|the|all)\s+|\s+notes?$", "", wanted).strip()
    if not wanted:
        return []
    #: "my lecture notes" is the category "Lecture notes" as well as "Lecture".
    names = {wanted, f"{wanted} notes"}
    #: A tag names notes as a category does ("list my running notes" says
    #: three tagged #running, so "summarise my running notes" is the same three).
    tagged = {t.lower() for t in names} | set(composer_tables.CONCEPTS.get(wanted, ()))

    def filed(n: dict) -> bool:
        #: "my social notes" is the category "Social connections": a category
        #: that opens on the words asked is that category (audit 1031 C23).
        category = str(n.get("category") or "").lower()
        return category in names or category.startswith(wanted + " ")

    return [n for n in ctx.notes if filed(n) or tagged & {str(t).lower() for t in n.get("tags") or []}][:limit]


def _link(note: dict) -> str:
    return f"[**{composer_frame.note_title(note) or 'Untitled'}**](#/notes/{note['id']})"


def _newest_with_cards(ctx: Ctx, count: int = 3, need: int = 3) -> list[dict]:
    out = []
    for n in ctx.notes[:60]:
        if len(study.cards(str(n.get("content") or ""))) >= need:
            out.append(n)
            if len(out) >= count:
                break
    return out


def _which_note(ctx: Ctx, what: str, verb: str) -> Reply:
    near = _newest_with_cards(ctx) or ctx.notes[:3]
    names = [composer_frame.note_title(n) for n in near if composer_frame.note_title(n)]
    if not names:
        return Reply(compose.say("study_nonotes", ctx.mood))
    text = compose.say("study_which", ctx.mood, what=what)
    return Reply(text + "\n\nA few that have enough to work with: " + "; ".join(f"“{n}”" for n in names) + ".", asks=[f"{verb} {n}" for n in names])


def _bare(ctx: Ctx, topic: str) -> bool:
    """A quiz or deck asked for with no topic and no open note: "quiz me",
    "make flashcards" (L-chat-283). "This note" with a note open is not bare."""
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    return (not cleaned or bool(_THIS.match(cleaned))) and not any(n.get("id") in ctx.open_ids for n in ctx.notes)


def _sources_of(notes: list[dict]) -> tuple[list[str], list[str]]:
    """The categories (first seen first) and tags (up to two) a few notes carry."""
    categories = list(dict.fromkeys(c for n in notes if (c := str(n.get("category") or "").strip())))
    return categories, sorted({str(t) for n in notes for t in n.get("tags") or []})[:2]


def _which_source(ctx: Ctx, what: str, verb: str) -> Reply:
    """Ask which topic, category, tag or note a quiz or deck should come from
    (the owner, 2026-12-05: never pick one unasked), with a chip per likely
    source: the newest notes with material, then the category most of them share."""
    near = _newest_with_cards(ctx)
    names = [composer_frame.note_title(n) for n in near if composer_frame.note_title(n)]
    if not names:
        return Reply(compose.say("study_nonotes", ctx.mood))
    categories, tags = _sources_of(near)
    lines = [compose.say("study_which_source", ctx.mood, what=what), "", "Notes with enough to work with: " + "; ".join(f"“{n}”" for n in names) + "."]
    if categories:
        lines.append("Categories: " + ", ".join(categories[:3]) + ".")
    if tags:
        lines.append("Tags: " + ", ".join(f"#{t}" for t in tags) + ".")
    asks = [f"{verb} {n}" for n in names[:2]] + [f"{verb} my {c} notes" for c in categories[:1]] + [f"{verb} #{t}" for t in tags[:1]]
    return Reply("\n".join(lines), asks=asks)


def _nothing_named(ctx: Ctx, topic: str, verb: str) -> Reply:
    near = _newest_with_cards(ctx)
    names = [composer_frame.note_title(n) for n in near if composer_frame.note_title(n)]
    text = compose.frame("study_nothing_named", ctx.mood, topic=topic.strip(" .?"))
    if names:
        text += " These have material to work with: " + "; ".join(f"“{n}”" for n in names) + "."
    return Reply(text, asks=[f"{verb} {n}" for n in names])


def _split_n(topic: str) -> tuple[str, int | None]:
    found = re.search(r"\b(?:with|using|of|and give me)?\s*(\d{1,2})\s+(?:questions?|cards?|flash\s?cards?)\b", topic or "", re.I)
    if not found:
        return topic, None
    return (topic[: found.start()] + topic[found.end():]).strip(" ,"), int(found.group(1))


# --- the entry --------------------------------------------------------------------

def match(question: str) -> tuple[str, str, int | None] | None:
    """(kind, topic, count) when a question is a study request, else None."""
    text = " ".join((question or "").split())
    if not text or len(text) > 240:
        return None
    for kind, patterns in (("flash", _FLASH), ("terms", _TERMS), ("quiz", _QUIZ)):
        for pattern in patterns:
            found = pattern.match(text)
            if found:
                topic = (found.groupdict().get("t") or "").strip()
                topic, n = _split_n(topic)
                count = n or (int(found.group("n")) if "n" in found.groupdict() and found.group("n") else None)
                return kind, topic, count
    found = _SUMMARY.match(text)
    if found:
        topic = _ASKED_ON.sub("", (found.group("t") or "").strip()).strip()
        return ("summary-brief" if found.group("brief") else "summary"), topic, None
    return None


def _in_chat(ctx: Ctx, kind: str) -> Reply:
    """The Ask box points a quiz or deck to Chat, where it runs a question at
    a time (CHAT_PLAN decision 82); the button sends the same words there."""
    label = "Make them in Chat" if kind == "flash" else "Quiz me in Chat"
    what = "Flashcards" if kind == "flash" else "Quizzes"
    text = f"{what} run in Chat now, where you answer one question at a time."
    asked = " ".join((ctx.asked or ctx.question or "").split())
    return Reply(f"{text}\n\n{label}", offer={"kind": "open", "surface": f"chat:{asked}", "label": label})


def owns(question: str, history: list[dict]) -> bool:
    """Whether a Chat turn is the quiz flow's whatever answers it (CHAT_PLAN
    decision 82, L-chat-283): a quiz or flashcard ask, or a reply to a quiz
    question still running. Ahead of a count, a list and a note search: the
    owner's "quiz me" was once answered "Counted your notes"."""
    found = match(question)
    if (found is not None and found[0] in ("quiz", "flash")) or composer_cards.owns(question, history):
        return True
    last = str((history or [{}])[-1].get("answer") or "") if history else ""
    if "Quiz finished" in last:
        return bool(_RETRY.match(question.strip()))
    return _last_header(last) is not None


def answer(ctx: Ctx) -> Reply | None:
    """A flashcard run's turn (composer_cards), else a study reader's."""
    got = composer_cards.answer(ctx, _flashcards)
    if isinstance(got, tuple):
        return Reply(got[0], asks=got[1])
    return got or _answer(ctx)


def _answer(ctx: Ctx) -> Reply | None:
    question, brief, detail = _length_ask(ctx)
    found = None if _retrying(ctx, question) else match(question)
    if found:
        kind, topic, count = found
        if kind.startswith("summary"):
            level = -1 if (brief or kind == "summary-brief") else 1 if (detail or ctx.follow_kind == "more") else 0
            return _summary(ctx, topic, level)
        if kind == "terms":
            return _terms(ctx, topic, more=ctx.follow_kind == "more")
        if ctx.ask and kind in ("quiz", "flash"):
            return _in_chat(ctx, kind)
        if kind == "flash":
            return _flashcards(ctx, topic)
        return _start_quiz(ctx, topic, count)
    return _retry_quiz(ctx) if _retrying(ctx, question) else _continue_quiz(ctx)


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

def _target(ctx: Ctx, topic: str, verb: str, what: str, *, strict: bool) -> tuple[list[dict] | None, Reply | None]:
    """The notes a request names, or the reply that asks which. `strict`
    (a summary or terms request): a topic that names no note is not ours."""
    notes = topic_notes(topic, ctx)
    if notes:
        return notes, None
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    if strict and _WHOLE_NOTEBOOK.match(cleaned):
        #: "an overview of my notes" is the notebook's, which the digest reads.
        return None, None
    if not cleaned or _THIS.match(cleaned):
        return None, _which_note(ctx, what, verb)
    if strict:
        return None, None
    return None, _nothing_named(ctx, topic, verb)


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
    if len(found) < 2 or re.search(r"\bthis\b", topic or "", re.I):
        return None
    if any(composer_frame.note_title(n).lower() == (topic or "").strip().lower() for n in ctx.notes):
        return None
    return _summaries(ctx, found, _subject(topic))


def _summary(ctx: Ctx, topic: str, level: int) -> Reply | None:
    #: A category by name ("summarise my lecture notes" for the category
    #: "Lecture notes") is all of its notes, not the one whose title has the
    #: word; a note titled exactly as asked still wins.
    named = category_notes(topic, ctx, limit=8)
    if len(named) > 1 and not any(composer_frame.note_title(n).lower() == (topic or "").strip().lower() for n in ctx.notes):
        return _summaries(ctx, named)
    if (many := _several(ctx, topic)) is not None:
        return many
    notes, reply = _target(ctx, topic, "Summarise", "summarise", strict=True)
    if not notes:
        return reply
    if re.search(r"\bnotes\b", topic or "", re.I) and len(notes) > 1 and not re.search(r"\bthis\b", topic or "", re.I):
        return _summaries(ctx, notes)
    parts = study.summary(str(notes[0].get("content") or ""), level)
    if not parts:
        return Reply(_list_said(notes[0]) or _too_little(notes[0]))
    return Reply(_summary_text(ctx, notes, parts, level))


def _subject(topic: str) -> str:
    """The subject a summary was asked of, without "my", "the" or "notes"."""
    said = _FILLER.sub(" ", topic or "").strip(" ,")
    return re.sub(r"^(?:my|the|all)\s+|\s+notes?$", "", said, flags=re.I).strip()


def _too_little(note: dict) -> str:
    """A note with no more than a line or two is said as it is: the sentence
    itself is the summary (G11: the answer was "too little in it")."""
    body = " ".join(str(note.get("content") or "").split())
    title = composer_frame.note_title(note)
    rest = body[len(title):].strip(" :-") if body.startswith(title) else body
    if not rest:
        return f"{_link(note)} is only a title, so there is nothing more to summarise."
    return f"{_link(note)} is short, so here it is whole: {rest[:240]}"


def _summaries(ctx: Ctx, notes: list[dict], subject: str = "") -> Reply:
    """Several notes asked for together ("summarise my COMP2001 notes"): each
    in a line or two, newest first, never the first one alone."""
    lines = [pick(ctx.seed, "multihead", (f"{len(notes)} notes match. The short version of each:", f"Here are your {len(notes)} matching notes, one short paragraph each:")), ""]
    for note in notes[:6]:
        #: One sentence a section drops a short note's second fact (the date
        #: beside the topic), so a note with a single section gets its first
        #: four sentences; a long one still gets a line per section.
        parts = study.summary(str(note.get("content") or ""), -1)
        if len(parts) < 2:
            parts = study.summary(str(note.get("content") or ""), 1)
        body = " ".join(_stopped(sents) for _t, sents in parts[:3] if sents)
        body = " ".join(re.split(r"(?<=[.!?])\s+", body)[:4]) if len(parts) < 2 else body
        title = composer_frame.note_title(note)
        if title and body.startswith(title):
            body = body[len(title):].lstrip(" .:-,;")
            body = body[:1].upper() + body[1:]
        body = body or "Only a title, nothing more to say."
        lines += [f"- {_link(note)}: {body}"]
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


def _kept(kind: str, name: str, retake: str, deck: list[study.Card]) -> dict:
    """The Library's record of a quiz or deck made this turn (L-chat-285)."""
    return {"kind": kind, "name": name, "retake": retake.strip(), "cards": [(c.q, c.a) for c in deck]}


def deck_text(note: dict, deck: list[study.Card]) -> str:
    return deck_text_titled(composer_frame.note_title(note), deck)


def deck_text_titled(title: str, deck: list[study.Card]) -> str:
    out = [f"# Flashcards: {title}", ""]
    for card in deck:
        out += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    return "\n".join(out).rstrip() + "\n"


def _pooled_deck(topic: str, group: list[dict]) -> list[study.Card]:
    """A few of the best cards from each note of a category, interleaved so
    no one note fills the deck."""
    decks = []
    for note in group:
        cards = [c for c in study.cards(str(note.get("content") or "")) if c.kind != "pair"] or study.cards(str(note.get("content") or ""))
        decks.append(study.ordered(cards, composer_frame.note_title(note), limit=6))
    out: list[study.Card] = []
    for row in zip_longest(*decks):
        out += [c for c in row if c is not None]
    return out[:24]


def _category_flashcards(ctx: Ctx, topic: str, group: list[dict]) -> Reply | None:
    deck = _pooled_deck(topic, group)
    if len(deck) < 2:
        return None
    name = str(group[0].get("category") or topic)
    label = "Save these as a note"
    shown = deck[:CARDS_SHOWN]
    sources = "; ".join(_link(n) for n in group[:4])
    lines = [pick(ctx.seed, "catflash", (
        f"I made {len(deck)} flashcards from your {name} notes ({len(group)} of them). The first {len(shown)}:",
        f"{len(deck)} cards across {len(group)} {name} notes, each in its note's own words. A few to start:",
        f"Here are {len(deck)} flashcards from {name}, a few from every note. The first {len(shown)}:",
    )), ""]
    for card in shown:
        lines += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    lines += [f"From: {sources}.", "", label]
    return Reply("\n".join(lines), offer={"kind": "note", "label": label, "text": deck_text_titled(name, deck), "items": []},
                 asks=[f"Study flashcards from {topic}", f"Quiz me on {composer_frame.note_title(group[0])}"],
                 study=_kept("deck", f"{name} notes", f"Study flashcards from {topic}", deck))


def _flashcards(ctx: Ctx, topic: str) -> Reply:
    if _bare(ctx, topic):
        return _which_source(ctx, "make flashcards from", "Make flashcards from")
    group = category_notes(topic, ctx)
    if len(group) >= 2:
        pooled = _category_flashcards(ctx, topic, group)
        if pooled:
            return pooled
    notes, reply = _target(ctx, topic, "Make flashcards from", "make flashcards from", strict=False)
    if not notes:
        return reply or _which_note(ctx, "make flashcards from", "Make flashcards from")
    note = notes[0]
    deck = [c for c in study.cards(str(note.get("content") or "")) if c.kind != "pair"] or study.cards(str(note.get("content") or ""))
    if not deck:
        return Reply(f"{_link(note)} has no definitions, lists or bold terms I can turn into cards. "
                     "Add a few lines like “Term: what it means” and ask again.")
    deck = study.ordered(deck, composer_frame.note_title(note), limit=24)
    label = "Save these as a note"
    shown = deck[:CARDS_SHOWN]
    lines = [pick(ctx.seed, "flashhead", (
        f"I made {len(deck)} flashcards from {_link(note)}. The first {len(shown)}:",
        f"{len(deck)} flashcards from {_link(note)}, straight from its own words. The first {len(shown)}:",
        f"Here are {len(deck)} cards from {_link(note)}. A few to start:",
    )), ""]
    for card in shown:
        lines += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    lines += ["Save them as a note and I can quiz you from them any time.", "", label]
    return Reply("\n".join(lines), offer={"kind": "note", "label": label, "text": deck_text(note, deck), "items": []},
                 asks=[f"Study flashcards from {topic}", f"Quiz me on {composer_frame.note_title(note)}"],
                 study=_kept("deck", composer_frame.note_title(note), f"Study flashcards from {topic}", deck))


flashcards = _flashcards  #: the deck a cards run in Chat steps through (composer_cards, L-chat-287)


# --- the quiz ----------------------------------------------------------------------

_HEADER = lazy_compile(r"\*\*Quiz on (?P<topic>.+?)\*\* · question (?P<n>\d+) of (?P<total>\d+)(?: · score (?P<score>\d+) of (?P<done>\d+))?(?: · retry (?P<retry>\d+(?:, \d+)*))?(?: · round (?P<round>\d+))?")


def _header(topic: str, n: int, total: int, score: int, done: int, rounds: int, retry: list[int] | None = None) -> str:
    """The quiz's state line; `retry` names the missed questions a retry asks, by their place in the round's deck."""
    return (f"**Quiz on {topic}** · question {n} of {total}" + (f" · score {score} of {done}" if done else "")
            + (f" · retry {', '.join(map(str, retry))}" if retry else "") + (f" · round {rounds}" if rounds > 1 else ""))


def _group_source(topic: str, ctx: Ctx) -> tuple[str, list[dict]] | None:
    """(name, notes) for a quiz over several notes (L-chat-284): a category or
    tag ("my Uni notes", "#exam"), or notes named together ("lecture 5 and
    lecture 6"). The name goes in the quiz header and reads back to the same
    notes on the next turn. None for one note's quiz."""
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    if not cleaned or _titled_as(cleaned, ctx, False):
        return None
    return _filed_group(cleaned.lstrip("#"), ctx) or _named_group(cleaned, ctx)


def _filed_group(tag: str, ctx: Ctx) -> tuple[str, list[dict]] | None:
    """A category's or tag's notes, named "<Category> notes" or "<tag> notes"."""
    group = category_notes(tag, ctx)
    if len(group) < 2:
        return None
    wanted = re.sub(r"^(?:my|the|all)\s+|\s+notes?$", "", tag.lower()).strip()
    named = next((str(n.get("category")) for n in group if str(n.get("category") or "").lower().startswith(wanted)), "")
    return f"{named or wanted} notes", group


def _named_group(cleaned: str, ctx: Ctx) -> tuple[str, list[dict]] | None:
    """Notes named together: "lecture 5 and lecture 6", "a, b and c"."""
    parts = [p for p in re.split(r"\s*(?:,|\band\b|&)\s*", cleaned) if p]
    if len(parts) < 2:
        return None
    notes = list({n["id"]: n for p in parts for n in topic_notes(p, ctx, limit=1)}.values())
    return (" and ".join(composer_frame.note_title(n) for n in notes), notes) if len(notes) >= 2 else None


def _quiz_set(ctx: Ctx, topic: str) -> tuple[str, list[dict]] | None:
    """(name, notes) a quiz's topic reads as: a group, or one note."""
    if group := _group_source(topic, ctx):
        return group
    group = [] if topic_notes(topic, ctx, limit=1) else category_notes(topic.lstrip("#"), ctx)
    notes = [max(group, key=lambda n: len(study.cards(str(n.get("content") or ""))))] if group else topic_notes(topic, ctx, limit=1)
    return (composer_frame.note_title(notes[0]), notes) if notes else None


def _set_cards(name: str, notes: list[dict], total: int, rounds: int) -> list[study.Card]:
    key = name if rounds <= 1 else f"{name}#{rounds}"
    if len(notes) > 1:
        return study.ordered(_pooled_deck(name, notes), key, limit=total)
    return study.ordered(study.cards(str(notes[0].get("content") or "")), key, limit=total)


def _where(name: str, notes: list[dict]) -> str:
    """How a reply names a quiz's source: the note's link, or the group by
    name with its first notes linked."""
    if len(notes) == 1:
        return _link(notes[0])
    return f"**{name}** ({', '.join(_link(n) for n in notes[:3])}{', and more' if len(notes) > 3 else ''})"


def _deck(topic: str, ctx: Ctx, total: int, rounds: int = 1, retry: list[int] | None = None) -> tuple[dict | None, list[study.Card]]:
    """The quiz's note and deck: the round's first `total` cards, or for a
    retry the cards at its places in the round's whole deck (a stable order,
    so a place names the same card on every turn)."""
    found = _quiz_set(ctx, topic)
    if not found:
        return None, []
    if not retry:
        return found[1][0], _set_cards(topic, found[1], total, rounds)
    whole = _set_cards(topic, found[1], MAX_QUIZ, rounds)
    return found[1][0], [whole[i - 1] for i in retry if 0 < i <= len(whole)]


def _quiz_note(ctx: Ctx, topic: str) -> tuple[tuple[str, list[dict]] | None, Reply | None]:
    if _bare(ctx, topic):
        return None, _which_source(ctx, "quiz you on", "Quiz me on")
    found = _quiz_set(ctx, topic)
    if found:
        return found, None
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    if not cleaned or _THIS.match(cleaned):
        notes = _newest_with_cards(ctx, count=1, need=3)
        if not notes:
            return None, _which_note(ctx, "quiz you on", "Quiz me on")
        return (composer_frame.note_title(notes[0]), notes), None
    return None, _nothing_named(ctx, topic, "Quiz me on")


def _start_quiz(ctx: Ctx, topic: str, count: int | None) -> Reply:
    found, reply = _quiz_note(ctx, topic)
    if found is None:
        return reply
    name, notes = found
    total = max(1, min(MAX_QUIZ, count or QUIZ_LENGTH))
    rounds = 1 + sum(1 for t in ctx.history if f"**Quiz on {name}**" in str(t.get("answer") or "") and "question 1 of" in str(t.get("answer") or ""))
    deck = _set_cards(name, notes, total, rounds)
    where = _where(name, notes)
    if len(deck) < 2:
        return Reply(f"{where} has too little I can ask about: I look for definitions (“X is Y”, “Term: meaning”), bold terms, lists under headings and Q: / A: pairs. "
                     "Add a few and ask again.")
    opener = pick(ctx.seed, f"quizopen{rounds}", (
        f"Quiz on {where}, {len(deck)} questions, from your own notes.",
        f"Let's go: {len(deck)} questions from {where}.",
        f"{len(deck)} questions on {where}. Answer in your own words.",
        f"Ready? {len(deck)} questions drawn from {where}.",
        f"Here come {len(deck)} questions on {where}, all from what you wrote.",
        f"Round {rounds} on {where}: {len(deck)} questions." if rounds > 1 else f"First round on {where}: {len(deck)} questions.",
    ))
    tip = "_Answer in your own words. Say “hint”, “skip” or “stop” at any time._"
    return Reply(f"{opener}\n\n{_header(name, 1, len(deck), 0, 0, rounds)}\n\n{deck[0].q}\n\n{tip}", asks=QUIZ_CHIPS,
                 study=_kept("quiz", name, f"Quiz me on {topic}", deck))


_STOP = lazy_compile(r"^(?:stop|quit|end|exit|finish|enough|done|cancel|that'?s enough|i'?m done|no more|stop the quiz|end quiz|end the quiz|that will do)\W*$", re.I)
_SKIP = lazy_compile(r"^(?:skip|pass|next|i (?:don'?t|do not) know|idk|no idea|dunno|don'?t know|not sure|give up|show me|show answer|answer|what is it|what'?s the answer|tell me|reveal)\W*$", re.I)
_HINT = lazy_compile(r"^(?:hint|a hint|clue|a clue|give me a hint|help|help me|i need a hint|any hints?)\W*$", re.I)
_AGAIN = lazy_compile(r"^(?:repeat|again|say that again|what was the question|what was that|repeat the question|pardon)\W*$", re.I)


def _last_header(answer: str) -> re.Match | None:
    found = None
    for found in _HEADER.finditer(answer or ""):
        pass
    return found


def _asked_question(answer: str, header: re.Match) -> str:
    rest = answer[header.end():].lstrip("\n")
    return rest.split("\n\n", 1)[0].strip()


def _quiz_place(ctx: Ctx, header: re.Match) -> tuple | None:
    """(topic, n, total, score, done, rounds, note, deck, card) for the question the last answer asked, or None when the notes changed."""
    topic, n, total = header.group("topic"), int(header.group("n")), int(header.group("total"))
    score, done, rounds = int(header.group("score") or 0), int(header.group("done") or 0), int(header.group("round") or 1)
    retry = _retry_of(header)
    note, deck = _deck(topic, ctx, total, rounds, retry)
    asked = _asked_question(ctx.last_answer, header)
    index = next((i for i, c in enumerate(deck) if c.q == asked), None)
    if note is None or index is None:
        return None
    return topic, n, total, score, done, (rounds, retry), note, deck, deck[index]


def _retry_of(header: re.Match) -> list[int] | None:
    return [int(x) for x in header.group("retry").split(", ")] if header.group("retry") else None


def _quiz_command(ctx: Ctx, reply: str, place: tuple) -> Reply | None:
    topic, n, total, score, done, (rounds, retry), note, deck, card = place
    head = _header(topic, n, total, score, done, rounds, retry)
    if _AGAIN.match(reply):
        return Reply(f"{head}\n\n{card.q}")
    if _HINT.match(reply):
        return Reply(f"Hint: {study.hint(card)}\n\n{head}\n\n{card.q}")
    if _STOP.match(reply):
        return _finish(ctx, topic, (rounds, retry), score, done, stopped=True)
    return None


_REQUESTISH = lazy_compile(
    r"^(?:ok(?:ay)?[, ]+|so[, ]+|and[, ]+|please[, ]+|thanks?(?: you)?[, ]+)*(?:what|how|why|when|where|who|which|tell|show|open|list|find|search|remind|add|create|make|write|give|can|could|would|will|please|"
    r"thanks?|thank|hello|hi|hey|summari[sz]e|plan|quiz|flash|outline|compare|delete|set|turn|start|go|do you|are you|is there|i want|i need|i'd like|let'?s)\b", re.I)


def _off_topic(reply: str, card: study.Card) -> bool:
    """A message that is a request or a greeting and shares no word with the
    question or its answer: not an attempt, so it ends the quiz."""
    if not _REQUESTISH.match(reply) or _SKIP.match(reply) or _HINT.match(reply) or _STOP.match(reply) or _AGAIN.match(reply):
        return False
    said = reply.split(None, 1)[1] if " " in reply else ""  # the opening verb ("list") is the request, not the answer
    return not set(study.content_stems(said)) & set(study.content_stems(f"{card.q} {card.a}"))


QUIZ_CHIPS = ["Hint", "Skip", "Stop the quiz"]


def _grade(ctx: Ctx, reply: str, card: study.Card) -> tuple[str, str]:
    """The verdict on an answer (or a skip) and the composed line saying it."""
    verdict = "skip" if _SKIP.match(reply) else study.grade(reply, card)
    return verdict, compose.frame(f"quiz_{verdict}", ctx.mood, **({"a": card.a} if verdict != "right" else {}))


def _continue_quiz(ctx: Ctx) -> Reply | None:
    header = _last_header(ctx.last_answer)
    reply = " ".join((ctx.asked or ctx.question).split())
    if header is None or not ctx.history or not reply:
        return None
    if reply.endswith("?") and len(reply.split()) >= 4 and not _AGAIN.match(reply):
        return None
    place = _quiz_place(ctx, header)
    if place is not None and _off_topic(reply, place[-1]):
        return None  # not an answer: the quiz ends and the older readers take the message
    if place is None:
        return Reply(pick(ctx.seed, "changed", (
            "Your notes changed since that question, so I have lost my place. Ask me to quiz you again and I will start fresh.",
            "I can no longer find that question in your notes, they have changed. Say “quiz me” to start over.",
        )))
    command = _quiz_command(ctx, reply, place)
    if command:
        return command
    topic, n, total, score, done, (rounds, retry), note, deck, card = place
    verdict, feedback = _grade(ctx, reply, card)
    score += 1 if verdict in ("right", "close") else 0
    done += 1
    if n >= len(deck):
        return _finish(ctx, topic, (rounds, retry), score, done, lead=feedback)
    return Reply(f"{feedback}\n\n{_header(topic, n + 1, total, score, done, rounds, retry)}\n\n{deck[n].q}", asks=QUIZ_CHIPS)


def _finish(ctx: Ctx, topic: str, run: tuple, score: int, answered: int, *, lead: str = "", stopped: bool = False) -> Reply:
    """The score line; a quiz with misses offers to retry them (L-chat-286).
    `run` is (round, retry places); a retry's score is not the quiz's, so the
    Library keeps the first run's."""
    note = (_quiz_set(ctx, topic) or ("", [{}]))[1][0]
    missed = _missed(ctx, topic, run[0], [*ctx.history, {"question": ctx.asked or ctx.question, "answer": ""}])
    pct = round(100 * score / answered) if answered else 0
    verdict = ("Strong." if pct >= 85 else "Solid." if pct >= 60 else "Worth another go.") if answered else ""
    lines = [lead, ""] if lead else []
    if stopped and not answered:
        lines.append("Stopped before any answer, so no score.")
    else:
        lines.append(f"Quiz finished on {_link(note) if composer_frame.note_title(note) == topic else '**' + topic + '**'}: you got {score} of {answered} ({pct} percent). {verdict}".strip())
    again = [f"Retry the {len(missed)} I missed"] if missed else []
    return Reply("\n".join(lines), asks=[*again, f"Quiz me on {topic}", f"Make flashcards from {topic}"],
                 study={"kind": "quiz", "name": topic, "score": score, "answered": answered} if answered and not run[1] else None)


def _run_replies(history: list[dict]) -> list[tuple[str, str]]:
    """(question asked, the reply to it) for the latest quiz run in the
    dialogue, from its "question 1 of" on: each reply is the next turn's."""
    heads = [(i, _last_header(str(t.get("answer") or ""))) for i, t in enumerate(history)]
    starts = [i for i, h in heads if h is not None and h.group("n") == "1"]
    if not starts:
        return []
    out = []
    for i, head in heads[starts[-1]:]:
        if head is not None and i + 1 < len(history):
            out.append((_asked_question(str(history[i]["answer"]), head), " ".join(str(history[i + 1].get("question") or "").split())))
    return out


def _missed(ctx: Ctx, topic: str, rounds: int, history: list[dict]) -> list[int]:
    """The places, in the round's whole deck, of the questions the latest run
    missed: graded again from the dialogue, so nothing new is stored."""
    found = _quiz_set(ctx, topic)
    whole = _set_cards(topic, found[1], MAX_QUIZ, rounds) if found else []
    place = {c.q: i + 1 for i, c in enumerate(whole)}
    right: dict[str, bool] = {}
    for asked, reply in _run_replies(history):
        if _STOP.match(reply):
            break
        if asked in place and not (_AGAIN.match(reply) or _HINT.match(reply)):
            right[asked] = not _SKIP.match(reply) and study.grade(reply, whole[place[asked] - 1]) in ("right", "close")
    return sorted(place[q] for q, ok in right.items() if not ok)


_RETRY = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+)*(?:retry|redo|try again|go over|quiz me (?:again )?on|ask me)\b.*\b(?:missed|wrong)\b", re.I)


def _retry_quiz(ctx: Ctx) -> Reply:
    """"Retry the ones I missed" after a quiz's finish: those questions again,
    in the order the quiz asked them."""
    head = next((h for t in reversed(ctx.history) if (h := _last_header(str(t.get("answer") or ""))) is not None), None)
    if head is None:
        return Reply("There is no quiz in this chat to retry. Say “quiz me on” a topic to start one.")
    topic, rounds = head.group("topic"), int(head.group("round") or 1)
    missed = _missed(ctx, topic, rounds, ctx.history)
    note, deck = _deck(topic, ctx, MAX_QUIZ, rounds, missed)
    if not missed or not deck:
        return Reply(f"You missed none in that quiz on **{topic}**, so there is nothing to retry.", asks=[f"Quiz me on {topic}"])
    opener = pick(ctx.seed, "quizretry", (
        f"The {len(deck)} you missed on **{topic}**, once more.",
        f"Back to the {len(deck)} that got away on **{topic}**.",
        f"Another go at the {len(deck)} you missed on **{topic}**.",
    ))
    return Reply(f"{opener}\n\n{_header(topic, 1, len(deck), 0, 0, rounds, missed)}\n\n{deck[0].q}", asks=QUIZ_CHIPS)


_OPEN = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+|can you |could you )*(?P<verb>open|show me|show|go to|take me to|pull up|bring up|jump to|find and open)\s+(?:my |the |all my |all the )?(?P<t>.+?)\W*$", re.I)
#: "the Sara note", "my Dentist note": a note said by its title and nothing more.
_BARE_NOTE = lazy_compile(r"^(?:the|my)\s+(?P<t>[\w'’ -]{1,60}?)\s+note\W*$", re.I)
_OPEN_NOT = lazy_compile(r"^(?:a new|new|a|an|settings?|chat|the chat|help|guide|the guide|tab|statistics|calendar|timeline|graph|reminders?|tasks?|whiteboard|board|map|the app|search|library|inbox|today)\b", re.I)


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
