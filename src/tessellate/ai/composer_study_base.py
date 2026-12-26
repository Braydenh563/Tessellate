"""The shapes a study turn arrives in and the notes it reads (split from
composer_study, L624): the router patterns, `match`, the `Ctx` and `Reply` a
reader takes and returns, and the topic and note lookups every reader shares.
Quiz and deck runs are in `composer_decks`, summaries and `answer` in
`composer_study`; callers import from composer_study, which re-exports these.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime

from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_frame, composer_known, composer_maths, composer_tables, note_rank, question_noise, study
from tessellate.core.lazyre import lazy_compile

QUIZ_LENGTH = 6
MAX_QUIZ = 12
CARDS_SHOWN = 4
# --- the shapes a turn arrives in -----------------------------------------------------

_LEAD = r"(?:(?:please|pls|plz|can you|could you|can we|would you|would you mind|do you mind|could you please|lets|let's|let us|i want you to|i want to|i'd like you to|i'd like to|i would like to|go on|ok|okay|hey)[, ]+)*"
_FROM = r"(?:based on|based around|on|about|from|over|of|for|in|covering|using|out of|around)"
_THIS = lazy_compile(r"^(?:this|that|the|my|current|open|opened|latest|newest|last)?\s*(?:note|one|page|lecture|doc|document|file)?s?$|^(?:it|this note|that note|this one|the open note|here)$", re.I)

_QUIZ = (
    re.compile(rf"^{_LEAD}(?:quiz|test|question|drill|grill|examine|check)\s+(?:me|us)\b\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(rf"^{_LEAD}(?:(?:do|start|have|give me|run|begin|make me|make|set me|ask me|get me|create|generate|write)\s+)?(?:a|an|another|some|one more|(?P<n>\d{{1,2}}))?\s*(?:quick\s+|short\s+|little\s+|practice\s+|mini\s+)?(?:quiz(?:zes)?|practice questions?|practice test|test questions?|exam questions?|revision questions?|questions)\s*(?:{_FROM}\s+(?P<t>.*))?$", re.I),
    re.compile(rf"^{_LEAD}(?:i (?:want|need|'d like|would like) to be|get|have me)\s+(?:quizzed|tested|questioned|examined|drilled)\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(rf"^{_LEAD}(?:test my knowledge|check my knowledge|check what i know|see what i know)\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
    re.compile(r"^(?:help me |let's |lets |i need to |i have to |i want to |time to |i should )(?:revise|study|cram|practi[sc]e|review for)\s+(?P<t>.+)$", re.I),
    re.compile(rf"^{_LEAD}(?:can i|could i|may i) (?:get|have|do) (?:a|an) (?:quick |short )?quiz\s*(?:{_FROM}\s+(?P<t>.*))?$", re.I),
)
_FLASH = (
    re.compile(rf"^{_LEAD}(?:make|making|create|creating|generate|generating|build|building|write|writing|prepare|preparing|produce|give me|get me|do|draw up|put together|turn)\s+(?:me\s+)?(?:(?:some|a set of|a deck of|a few|\d+|my|the)\s+)?(?:flash\s?-?cards?|study cards?|revision cards?|cue cards?|index cards?)\b\s*(?:{_FROM}\s+)?(?P<t>.*)$", re.I),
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
#: "a mix of my notes", "everything", "all my notes": a quiz over the newest
#: notes with enough to ask about (`askable`), named "your notes" (L-chat-301).
MIX = lazy_compile(r"^(?:a\s+)?(?:mix(?:ed)?|random|anything|everything|all(?:\s+of\s+them)?|(?:all\s+(?:of\s+)?)?(?:my|your|the)\s+notes|all\s+notes|the\s+lot)"
                   r"(?:\s+(?:of|from)\s+(?:(?:all\s+(?:of\s+)?)?(?:my|your|these|them|the)(?:\s+notes)?|everything))?$", re.I)
_ASKED_ON = lazy_compile(r"\b(?:in|using)\s+(?:\d+|one|two|three|four|five|six|seven|eight|a few|some)\s+(?:bullet points?|bullets|sentences|lines|points)\.?$", re.I)
_FILLER = lazy_compile(r"\b(?:please|pls|thanks|thank you|for me|now)\b|(?<![?.!])[?.!]+$", re.I)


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
    #: The documents made on the days asked about, `(first, last) -> rows`
    #: shaped as notes (`kind: "document"`), read only by a list by date
    #: (L-chat-315); None where the caller has no notebook.
    documents_made: object = None
    #: The live documents of one file type, `file_type -> [{id, title}]`, newest
    #: edit first: a kind noun ("my diagrams") reads its store (L-chat-339).
    documents_of: object = None
    #: `() -> [{id, title, content}]`: the live markdown documents, read only to measure one named ("how many words is X").
    documents_read: object = None
    #: `() -> notes` holding an unticked box past the cut pool, read only by "what is left" (L-general-526).
    older_open: object = None
    #: `() -> [OpenItem]`: unticked document lines and goal steps, listed beside the notes' (`open_work`, L-chat-745).
    open_more: object = None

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
    #: its cards, or a finished quiz's score; `entry/study_sets` writes it.
    study: dict | None = None
    #: The notes it found, `{"note_id", "sentence"}` a row, the ones behind "3 more" too: the turn's
    #: grounding, so the answer carries "Cites N notes" like every other cited answer (L-chat-372).
    cites: list[dict] = field(default_factory=list)
    form: tuple | None = None  # what a form is made of, its kind first; `forms.build` draws the card (L-chat-2239)
    empty: bool = False  # "nothing open": a caller that wants the notes searched instead drops it (L-chat-1894)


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


#: "everything about running" and "my notes on running" are "my running notes"; "my notes in Hobbies" names the category.
ABOUT_LEAD = re.compile(
    r"^(?:(?:everything|anything|all(?: the)? (?:stuff|notes|things)|the lot|all)(?:\s+in)?|(?:(?:my|the|all)\s+)*notes)(?:(?<=\sin)|\s+(?:about|on|for|from|regarding|related to|to do with))\s+", re.I)


def category_notes(topic: str, ctx: Ctx, limit: int = 6) -> list[dict]:
    """The notes filed under the category a topic names ("flashcards from
    Uni"); empty when the topic is no category of the notebook."""
    wanted = _FILLER.sub(" ", topic or "").strip(" ,").lower()
    #: "everything about money" names the notes about money, which are first the category and tag of that name.
    wanted = ABOUT_LEAD.sub("", wanted)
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
    #: One name for a note on every surface (L-chat-333): its heading, else six words and an ellipsis, never its whole text.
    return f"[**{_link_name(note) if (note.get('content') or '').strip() else 'Untitled'}**](#/notes/{note['id']})"


def _link_name(note: dict) -> str:
    """A first sentence that stops before the note's end is its name, as the lists say it ("Marcus Lee,
    chair of the garden committee", w7 1110 B3); a note that is all one run is cut short (L-chat-333)."""
    content = " ".join(str(note.get("content") or "").split())
    title = composer_frame.note_title(note)
    stops = bool(title) and content.startswith(title) and content[len(title):len(title) + 2] in {". ", "! ", "? "}
    return title if stops and not title.endswith("…") else composer_frame.link_text(note)


def _newest_with_cards(ctx: Ctx, count: int = 3, need: int = 3) -> list[dict]:
    out = []
    for n in ctx.notes[:60]:
        if len(study.cards(str(n.get("content") or ""), facts=True)) >= need:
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


def askable(ctx: Ctx, count: int = 4) -> list[dict]:
    """The newest notes with enough to quiz on: three questions each, else two
    (a quiz's least). A mixed quiz and every pick of sources read these."""
    return _newest_with_cards(ctx, count, 3) or _newest_with_cards(ctx, count, 2)


def _bare(ctx: Ctx, topic: str) -> bool:
    """A quiz or deck asked for with no topic: "quiz me", "make flashcards"
    (L-chat-283). The page sends the note opened last even with Chat in front,
    so only "this note" reads the open note; "quiz me" alone never does: it
    quizzed a 23-word note the owner had opened earlier (L-chat-301)."""
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    return not cleaned or (bool(_THIS.match(cleaned)) and not any(n.get("id") in ctx.open_ids for n in ctx.notes))


def _sources_of(notes: list[dict]) -> tuple[list[str], list[str]]:
    """The categories (first seen first) and tags (up to two) a few notes carry."""
    categories = list(dict.fromkeys(c for n in notes if (c := str(n.get("category") or "").strip())))
    return categories, sorted({str(t) for n in notes for t in n.get("tags") or []})[:2]


#: The line a study reply ends with when a bare yes has something to start
#: (L-chat-301): `yes_taken` reads it back as the words the yes stands for.
YES_MIX = "Say yes to start a mixed quiz from these notes."
_YES_LINE = lazy_compile(r"^Say yes (?:to start (?P<mix>a mixed quiz from these notes)|to start with “(?P<one>.+)”|for flashcards from “(?P<deck>.+)”"
                         r"|to retry the \d+ you missed|for another round on “(?P<again>.+)”)\.$")


def yes_taken(line: str) -> str | None:
    """What a bare yes says after a study reply whose last line offers it."""
    found = _YES_LINE.match(line.strip(" *_"))
    if found is None:
        return None
    if found.group("mix"):
        return "quiz me on a mix of my notes"
    if one := found.group("one") or found.group("again"):
        return f"quiz me on {one}"
    return f"make flashcards from {found.group('deck')}" if found.group("deck") else "retry the ones I missed"


def _nothing_askable(ctx: Ctx, what: str, lead: str = "") -> Reply:
    """No note has enough to ask about: one plain sentence and one action. How
    a note becomes askable is the Guide's (studyhelp), never this line's."""
    if not ctx.notes:
        return Reply(compose.say("study_nonotes", ctx.mood))
    said = f"{lead}, and no other note has enough in it yet." if lead else f"None of your notes has enough in it to {what} yet."
    return Reply(said, asks=["How do I quiz myself?"])


def _choices(ctx: Ctx, head: str, what: str, verb: str, near: list[dict], *, thin: bool = False) -> Reply:
    """`head`, then the notes with enough to work with (a chip each), a
    category or tag, and the yes line: a mixed quiz over them, or the first."""
    names = [composer_frame.note_title(n) for n in near if composer_frame.note_title(n)][:3]
    if not names:
        return _nothing_askable(ctx, what, head.removesuffix(" yet.") if thin else "")
    categories, tags = _sources_of(near)
    quiz = verb.startswith("Quiz")
    mix = quiz and len(names) > 1
    yes = YES_MIX if mix else f"Say yes to start with “{names[0]}”." if quiz else f"Say yes for flashcards from “{names[0]}”."
    #: A chip per kind of source (L-chat-284), the mix first: four at most.
    asks = [f"{verb} a mix of my notes"] * mix + [f"{verb} {n}" for n in names[: 1 if mix else 2]]
    asks += [f"{verb} my {c} notes" for c in categories[:1]] + [f"{verb} #{t}" for t in tags[:1]]
    return Reply("\n".join([head, "", *_source_lines(names, categories, tags), "", yes]), asks=asks)


def _source_lines(names: list[str], categories: list[str], tags: list[str]) -> list[str]:
    lines = ["Notes with enough to work with: " + "; ".join(f"“{n}”" for n in names) + "."]
    if categories:
        lines.append("Categories: " + ", ".join(categories[:3]) + ".")
    if tags:
        lines.append("Tags: " + ", ".join(f"#{t}" for t in tags) + ".")
    return lines


def _which_source(ctx: Ctx, what: str, verb: str) -> Reply:
    """Ask which topic, category, tag or note a quiz or deck should come from
    (the owner, 2026-12-05: never pick one unasked), with a chip per likely
    source and a yes that starts the likeliest (L-chat-301)."""
    return _choices(ctx, compose.say("study_which_source", ctx.mood, what=what), what, verb, askable(ctx, 3))


def too_thin(ctx: Ctx, where: str, notes: list[dict], what: str, verb: str) -> Reply:
    """A source with too little to ask about names the notes that have enough
    (L-chat-301); the old reply listed the parser's formats instead."""
    ids = {n.get("id") for n in notes}
    near = [n for n in askable(ctx, 6) if n.get("id") not in ids][:3]
    return _choices(ctx, f"{where} is too short to {what} yet.", what, verb, near, thin=True)


_FOR_EXAM = re.compile(r"^for (?:my |an? |the |our )?(?P<on>.+?) (?:exam|test|final|finals|midterm|quiz)s?\b.*$", re.I)


#: "quiz me on the capitals of Europe? One question at a time": how to ask, not what about.
_ONE_BY_ONE = re.compile(r"[\s,.?!]*\b(?:just |only |with )?(?:ask (?:me )?)?one (?:question )?(?:at a time|by one)\b[\s.?!]*(?:please)?", re.I)


def _nothing_named(ctx: Ctx, topic: str, verb: str) -> Reply:
    near = _newest_with_cards(ctx)
    names = [composer_frame.note_title(n) for n in near if composer_frame.note_title(n)]
    if _ONE_BY_ONE.search(ctx.question) and (one := composer_maths.practice(topic, 1, ctx.seed)) is not None:
        question, answer = one.split("\n\n", 1)
        return Reply(f"{question.removeprefix('1. ')}\n\nHave a guess before you look.\n\n{answer.replace('**Answers, for when you have tried:**', '**Answer:**').replace('1. ', '')}", asks=[f"Quiz me on {topic}, one at a time"])
    exam = _FOR_EXAM.match(topic.strip(" .?"))
    text = compose.frame("study_nothing_named", ctx.mood, topic=exam["on"] if exam else topic.strip(" .?"))
    if (asked := composer_maths.practice(_split_n(topic)[0], _split_n(topic)[1] or 0, ctx.seed)) is not None:
        return Reply(f"There is no note about “{exam['on'] if exam else topic.strip(' .?')}” here, so these come from what is built into the app.\n\n{asked}", asks=[f"Explain {exam['on'] if exam else topic.strip(' .?')}"])
    if exam:  # no notes to quiz from is no reason to leave them without a way to study
        return Reply(f"{text}\n\n{composer_known.find('advice', 'how to study for an exam')['answer']}", asks=[f"Explain {exam['on']}", f"{verb} {names[0]}"][: 1 + bool(names)])
    if names:
        text += " These have material to work with: " + "; ".join(f"“{n}”" for n in names) + "."
    return Reply(text, asks=[f"{verb} {n}" for n in names])


def _split_n(topic: str) -> tuple[str, int | None]:
    found = re.search(r"\b(?:with|using|of|and give me)?\s*(\d{1,2})\s+(?:questions?|cards?|flash\s?cards?)\b", topic or "", re.I)
    if not found:
        return topic, None
    return (topic[: found.start()] + topic[found.end():]).strip(" ,"), int(found.group(1))


# --- the entry --------------------------------------------------------------------

_STUDY_WORDS = ("quiz", "flashcards", "flashcard")


def match(question: str) -> tuple[str, str, int | None] | None:
    """(kind, topic, count) when a question is a study request, else None. A misspelt asking word
    ("qiuz me", "flashcrds for") is put right in the first words only, so a note's name stays as typed."""
    found = _match(question)
    if found is not None:
        return found
    text = " ".join((question or "").split())
    words = text.split(" ")
    #: The speller does not know a transposed "qiuz": the study words are near-matched, and the shape must still fit.
    words[:1] = difflib.get_close_matches(words[0].lower(), _STUDY_WORDS, 1, 0.75) or words[:1]
    fixed = " ".join([question_noise.repair(" ".join(words[:3])), *words[3:]])
    return _match(fixed) if fixed != text else None


def _match(question: str) -> tuple[str, str, int | None] | None:
    text = " ".join((question or "").split())
    if not text or len(text) > 240:
        return None
    for kind, patterns in (("flash", _FLASH), ("terms", _TERMS), ("quiz", _QUIZ)):
        for pattern in patterns:
            found = pattern.match(text)
            if found:
                topic = (found.groupdict().get("t") or "").strip()
                topic, n = _split_n(_ONE_BY_ONE.sub("", topic))
                count = n or (int(found.group("n")) if "n" in found.groupdict() and found.group("n") else None)
                return kind, topic, count
    found = _SUMMARY.match(text)
    if found:
        topic = _ASKED_ON.sub("", (found.group("t") or "").strip()).strip()
        return ("summary-brief" if found.group("brief") else "summary"), topic, None
    return None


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
