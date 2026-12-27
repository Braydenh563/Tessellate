"""Two more readers of the notes with no model: "what did I write about
<topic> this week" (a dated list) and "outline <note>" (its headings).

Every clause is a note's own sentence, a title, a date or a count worked out
here, or a template phrase (the composer's rule). The window words ("this
week", "last month", "in october") are read by `ai/recognise.py` through
`ai/when.py`; nothing here compiles a date word.
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime

from tessellate.ai import question_noise, realise, study
from tessellate.core import cjk
from tessellate.ai import when as when_words
from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_frame
from tessellate.ai.composer_study import Ctx, Reply, pick, topic_notes

MAX_LISTED = 8
MAX_OUTLINE = 40

_LEAD = r"(?:(?:please|pls|can you|could you|hey|ok|okay|so|and|tell me|show me|remind me)[, ]+)*"
_WROTE = re.compile(
    rf"^{_LEAD}(?:what|which notes?|anything|everything|all)\s+(?:(?:did|have|had|do)\s+(?:i|we)\s+)?"
    r"(?:write|wrote|written|say|said|mention|mentioned|note|noted|jot|jotted|save|saved|capture|captured|add|added|make|made|record|recorded|put down|type|typed)"
    r"(?:\s+down)?\s+(?:about|on|for|regarding|around|re)\s+(?P<t>.+?)\W*$", re.I)
_WROTE_ANY = re.compile(
    rf"^{_LEAD}(?:what|which notes?|anything)\s+(?:(?:did|have|had|do)\s+(?:i|we)\s+)?"
    r"(?:write|wrote|written|say|said|mention|mentioned|note|noted|jot|jotted|save|saved|capture|captured|add|added|make|made|record|recorded|put down|type|typed)"
    r"(?:\s+down)?\s+(?P<t>(?:in|on|during|over|from|since|for|this|last)\b.*?)\W*$", re.I)
_NOTES_ON = re.compile(
    rf"^{_LEAD}(?:show|list|find|get|give)?\s*(?:me\s+)?(?:all\s+)?(?:my\s+)?(?:the\s+)?notes?\s+(?:i\s+(?:wrote|made|saved|took|jotted)\s+)?(?:about|on|for|regarding)\s+(?P<t>.+?)\W*$", re.I)
#: "diary entries from last week", "what are my uni notes from last week": the noun is the topic (L-chat-326).
_TOPIC_NOTES = re.compile(
    rf"^{_LEAD}(?:(?:what|which)\s+(?:are|were)\s+|show\s+|list\s+|find\s+|get\s+|give\s+)?(?:me\s+)?(?:all\s+)?(?:my\s+|the\s+)?"
    #: Nor is it the ask's own verb ("show notes from October" names no topic).
    r"(?P<t>(?!(?:how\s+many|number\s+of|count\s+of|archived|pinned|show|list|find|get|give)\s+(?:notes|entries))[a-z][\w-]*(?:\s+[a-z][\w-]*)?\s+(?:notes|entries)\s+(?:from|in|during|over|since|on)\b.*?)\W*$", re.I)
_OUTLINE = re.compile(
    rf"^{_LEAD}(?:(?:give|show|make|write|draw|build)\s+(?:me\s+)?(?:an?\s+|the\s+)?)?(?:outline|structure|table of contents|contents|headings|skeleton|sections|toc)"
    r"(?:\s+(?:of|for|from|in|to))?\s*(?P<t>.*?)\W*$|"
    rf"^{_LEAD}(?:outline|structure)\s+(?P<u>.+?)\W*$|"
    rf"^{_LEAD}what\s+(?:sections|headings|parts)\s+(?:does|do|are in|are there in)\s+(?P<v>.+?)(?:\s+have|\s+hold|\s+contain)?\W*$", re.I)

PHRASES = {
    "recent_head": (
        "You wrote about {topic} in {n} note{s} {span}:",
        "{n} note{s} {span} mention{v} {topic}:",
        "{Span}, {topic} comes up in {n} note{s}:",
        "Here is what you saved on {topic} {span}, {n} in all:",
    ),
    #: No topic: every note of the window ("what did I write this week").
    "recent_any_head": (
        "You wrote {n} note{s} in {span}:",
        "{n} note{s} in {span}, newest first:",
        "Here are your {n} note{s} in {span}:",
    ),
    "recent_none": (
        "You did not write anything about {topic} {span}.",
        "No note {span} mentions {topic}.",
        "Nothing {span} touches {topic}.",
    ),
    "recent_last": (
        "The latest note on it is {link}, from {day}.",
        "The last time you wrote about it was {day}, in {link}.",
        "Your most recent note on it is {link} ({day}).",
    ),
    #: After a note written before the window and edited in it (L-chat-310).
    "recent_changed": (" (first written {day})",),
    "recent_changed_head": ("Written earlier and changed {span}:",),
    "recent_only_changed": ("Nothing new {span}; you changed {count} written earlier:",),
    "recent_more": (
        "And {n} more.",
        "{n} more {are} not shown.",
    ),
    "outline_head": (
        "{link} has {n} section{s}:",
        "The outline of {link}, {n} heading{s}:",
        "Here is how {link} is laid out, {n} heading{s}:",
        "{link} runs through {n} heading{s}:",
    ),
    "outline_none": (
        "{link} has no headings to outline. It opens with: “{first}”",
        "There are no headings in {link}, so there is no outline. Its first line: “{first}”",
    ),
    "outline_more": (
        "And {n} more headings.",
        "{n} more headings follow.",
    ),
    "outline_tail": (
        "About {words} words in all.",
        "{words} words in all.",
    ),
}


def _plural(n: int) -> str:
    return "" if n == 1 else "s"


def _link(note: dict) -> str:
    return f"[**{study.title_of(str(note.get('content') or '')) or 'Untitled'}**](#/notes/{note['id']})"


def _day(made: object) -> str:
    return realise.say_day(made, short=True) if isinstance(made, datetime) else "an earlier day"


# --- what did I write about X this week ----------------------------------------------------

#: Words said between or after a window said twice ("this week, I mean this
#: week"): they join or stress it and name no subject.
_FILLER = re.compile(r"(?:^|[\s,;])(?:and|or|i mean|i said|as in|you know|that is|only|just|again|also|too)\W*$", re.I)
#: "during the week of 2 November about the gym": the subject's own "about"
#: is not part of it, or the line said "anything about about the gym".
_LEADING_FILLER = re.compile(r"^\W*(?:and|or|i mean|i said|as in|you know|that is|only|just|again|also|too|about|regarding|concerning)\b\W*", re.I)


def _without_phrases(text: str, spans: list[tuple[int, int]]) -> str:
    for s, e in sorted(spans, reverse=True):
        text = text[:s] + " " + text[e:]
    text = " ".join(text.split()).strip(" ,.?")
    text = re.sub(r"\b(?:from|during|in|over|within|for|since|on|of|at)\s*$", "", text, flags=re.I).strip(" ,.?")
    while True:
        trimmed = _LEADING_FILLER.sub("", _FILLER.sub("", text)).strip(" ,.?")
        if trimmed == text:
            return text
        text = trimmed


def _window(text: str, today: date) -> tuple[date, date, str, str] | None:
    """(first day, last day, how it was said, the text without it). A window
    said again over the same days ("this week ... this week") is the same
    window, taken out once with the rest."""
    low = text.lower()
    found = when_words.find(low)
    for index, (s, e, phrase) in enumerate(found):
        span = when_words.span(phrase, today, "past")
        if span:
            same = [(a, b) for a, b, said in found[index:] if when_words.span(said, today, "past") == span]
            rest = _without_phrases(text, same)
            return span[0], span[1], phrase, "" if when_words.only_window_leftover(rest) else rest
    return None


def _wanted(topic: str) -> list[str]:
    return study.content_stems(re.sub(r"\b(?:my|the|notes?|entry|entries|about|on|of|for|in|from|and|a|an|all|everything|please|stuff|anything)\b", " ", topic, flags=re.I))


def _sentence_with(content: str, wanted: list[str]) -> str:
    sentences = study.sentences(study.clean(content))
    return next((s for s in sentences if all(w in s.lower() for w in wanted)), "") or next((s for s in sentences if any(w in s.lower() for w in wanted)), "")


def _made(note: dict) -> datetime | None:
    made = note.get("created_at")
    if isinstance(made, str) and made:
        #: A document row carries its day as ISO text (`chat_pool._document_row`).
        try:
            made = datetime.fromisoformat(made)
        except ValueError:
            return None
    return made.replace(tzinfo=None) if isinstance(made, datetime) and made.tzinfo else made if isinstance(made, datetime) else None


def _changed(note: dict, start: date, end: date) -> date | None:
    """The day a note written before the window was edited in it (L-chat-310), else None."""
    made, edited = _made(note), note.get("edited_at")
    if not isinstance(edited, datetime) or made is None or made.date() >= start:
        return None
    day = edited.replace(tzinfo=None).date()
    return day if start <= day <= end else None


def _is_document(note: dict) -> bool:
    return note.get("kind") == "document"


def _matching(ctx: Ctx, wanted: list[str], start: date, end: date) -> list[dict]:
    out = []
    #: Archived notes are out of a list by date, as of a count, unless asked
    #: for (then only those).
    archived = question_noise.asks_archived(ctx.asked or ctx.question)
    #: A list by date with no subject holds the documents made in it beside the notes (L-chat-315).
    documents = ctx.documents_made(start, end) if callable(ctx.documents_made) and not wanted else []
    for note in [*ctx.notes, *documents]:
        made = _made(note)
        inside = made is not None and start <= made.date() <= end
        if not (inside or _changed(note, start, end)) or bool(note.get("archived")) != archived:
            continue
        if all(w in _haystack(note) for w in wanted):
            out.append(note)
    return out


def _haystack(note: dict) -> str:
    """What a topic is looked for in: the body (its first line is the title) and the note's tags and category (L-chat-326)."""
    tags = note.get("tags") or []
    tags = [tags] if isinstance(tags, str) else [str(getattr(t, "name", t)) for t in tags]
    return " ".join([str(note.get("content") or ""), *tags, str(note.get("category") or "")]).lower()


#: A note that is one "Label: value" line and no heading ("Blockers: none."):
#: the label is what it says, not its name.
_LABEL_NOTE = re.compile(r"[A-Za-z][\w -]{0,30}: [^:\n]{1,40}")


def _is_label_note(content: str) -> bool:
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    return len(lines) == 1 and not lines[0].startswith("#") and bool(_LABEL_NOTE.fullmatch(lines[0]))


_BOXES = re.compile(r"\s*-\s*\[[ xX]\]\s*")


def _unboxed(line: str) -> str:
    """A checklist read out as items: "- [ ] email Raj - [x] pay tax" says "email Raj; pay tax" (L-chat-189)."""
    return _BOXES.sub("; ", line).lstrip("; ") if _BOXES.search(line) else line


def _special_item(note: dict, content: str, start: date | None, end: date | None) -> str:
    """The line of a document, a note edited in the window, or a label note; "" for an ordinary note."""
    if _is_document(note):
        #: Named and linked as a document (L-chat-309), never as a note.
        return f"- {_day(_made(note))}, document [{study.title_of(content) or 'Untitled'}](#/docs/{int(note['id'])})"
    changed = _changed(note, start, end) if start and end else None
    if changed:
        made = _made(note)
        #: Written earlier, edited in the window: the day it changed leads, the day it was written follows.
        return f"- {_day(datetime.combine(changed, datetime.min.time()))}, [{composer_frame.link_text(note)}](#/notes/{note['id']})" + (
            PHRASES["recent_changed"][0].format(day=_day(made)) if made else "")
    if _is_label_note(content):
        #: Named the way every title-less note is (`composer_frame.name_of`),
        #: never "Untitled" and never its line said twice (audit 1031 C31).
        return f"- {_day(_made(note))}, [{composer_frame.name_of(note)}](#/notes/{note['id']})"
    return ""


_PLAIN_ITEM = re.compile(r"^[-*+]\s+(?!\[[ xX]\])")


def _prose(content: str) -> str:
    """The body's section headings and plain list marks off, each line its own sentence: a
    listing says "Launch moves to 15 January", never "## Decisions - Launch" (L-chat-624)."""
    head, _, body = content.strip().partition("\n")
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if not any(ln.startswith("#") or _PLAIN_ITEM.match(ln) for ln in lines):
        return content
    said = [_PLAIN_ITEM.sub("", ln) for ln in lines if not ln.startswith("#")]
    return "\n".join([head, *(ln if ln[-1:] in ".!?" else f"{ln}." for ln in said)])


def _item(note: dict, wanted: list[str], start: date | None = None, end: date | None = None) -> str:
    content = str(note.get("content") or "")
    if special := _special_item(note, content, start, end):
        return special
    line = _unboxed(re.sub(r"^#{1,6}\s+", "", _sentence_with(_prose(content), wanted) or ""))
    title = composer_frame.link_text(note)
    #: The sentence read from a headed note starts with the heading ("Scope
    #: Blockers: none."): the link already says it.
    if title and line.lower().startswith(title.lower() + " "):
        line = line[len(title):].strip()
    said = title.strip("“”").rstrip("…").strip().lower()
    body = f": {line}" if line and line.strip().rstrip(".").lower() != said and not (title.endswith("…”") and line.lower().startswith(said)) else ""
    return f"- {_day(_made(note))}, [{title}](#/notes/{note['id']}){body}"


#: The chip under "3 more are not shown" asks the same question with this on its end (L-chat-368).
_SHOW_ALL = " (show all)"


def _recent_text(ctx: Ctx) -> str:
    #: A window follow-on ("what about last month") is read as the question it restates, not as the typed words (L-chat-251).
    text = " ".join(((ctx.question if ctx.follow_kind == "window" else ctx.asked or ctx.question) or "").split())
    return text.removesuffix(_SHOW_ALL)


def _read_recent(ctx: Ctx) -> tuple[list[str], date, date, str, str] | None:
    text = _recent_text(ctx)
    found = _WROTE.match(text) or _NOTES_ON.match(text) or _TOPIC_NOTES.match(text)
    any_topic = None if found else _WROTE_ANY.match(text)
    window = _window((found or any_topic).group("t"), ctx.now.date()) if (found or any_topic) and len(text) <= 160 else None
    if window is None:
        return None
    start, end, said, topic = window
    wanted = _wanted(topic)
    if any_topic and not wanted:
        #: "what did I make last week" is the activity recap's (every kind,
        #: owner-1026b K20); "what did I write last week" stays the notes'.
        #: Read off the loaded module, not imported: `activity` reaches the
        #: composer's front door (`composer_extra`), which imports this file,
        #: so an import here is the cycle `tests/test_no_import_cycles.py`
        #: counts. The chat route has loaded `activity` before any question
        #: reaches the composer.
        activity = sys.modules.get("tessellate.ai.activity")
        if activity is not None and activity.read(text, ctx.now.date()) is not None:
            return None
        return [], start, end, said.strip(), "anything"  # no topic: every note and document of the window
    return (wanted, start, end, said.strip(), topic.strip() or "that") if wanted else None


def _nothing(ctx: Ctx, wanted: list[str], span: str, shown: str) -> Reply:
    seed = ctx.seed
    span = compose.span_phrase(span)
    lines = [compose.sentence_case(compose.frame("recent_none", ctx.mood, topic=shown, span=span))]
    before = next((n for n in ctx.notes if _made(n) and all(w in str(n.get("content") or "").lower() for w in wanted)), None)
    if before is not None:
        lines.append(pick(seed, "nt-last", PHRASES["recent_last"]).format(link=_link(before), day=_day(_made(before))))
    return Reply(" ".join(lines))


def _recent_head(ctx: Ctx, hits: list, wanted: list[str], span: str, shown: str, start: date, end: date) -> tuple[str, list, list]:
    """(the head line, the notes written in the window, the older notes edited in it)."""
    #: A note written before the window and edited in it is listed apart, under its own line: the count says
    #: what was written, never "you wrote" an older note (L-chat-310).
    changed = sorted((note for note in hits if _changed(note, start, end)), key=lambda note: _changed(note, start, end), reverse=True)
    made = [note for note in hits if not _changed(note, start, end)]
    docs = sum(1 for note in made if _is_document(note))
    #: "three notes and one document": each named as what it is (INBOX 1739), the documents only when there are any.
    count = " and ".join(realise.counted(k, what) for k, what in ((len(made) - docs, "note"), (docs, "document")) if k)
    if made:
        head = compose.sentence_case(compose.frame("recent", ctx.mood, count=count, span=span, topic=shown) if wanted
                                     else compose.frame("recent_any", ctx.mood, count=count, span=span))
    else:
        head = compose.sentence_case(PHRASES["recent_only_changed"][0].format(span=span, count=realise.counted(len(changed), "note")))
    return head, made, changed


def _is_a_change(ctx: Ctx) -> bool:
    """"Archive my notes from January" has a stretch of days and asks for no list: it is the act layer's."""
    from tessellate.ai import act_registry

    act = act_registry.typed_reader(ctx.asked or ctx.question or "", ctx.now)
    return bool(act) and act["intent"] in act_registry.CONFIRM_INTENTS


def recent(ctx: Ctx) -> Reply | None:
    read = _read_recent(ctx)
    if read is None or _is_a_change(ctx):
        return None
    wanted, start, end, span, shown = read
    span = compose.span_phrase(span)
    hits = _matching(ctx, wanted, start, end)
    if not hits:
        # No topic and an empty window: composer.empty_window says where the notes are.
        return _nothing(ctx, wanted, span, shown) if wanted else None
    hits.sort(key=lambda note: _made(note) or datetime.min, reverse=True)
    head, made, changed = _recent_head(ctx, hits, wanted, span, shown, start, end)
    everything = (ctx.asked or ctx.question or "").endswith(_SHOW_ALL)
    cap = len(hits) if everything else MAX_LISTED
    shown_made = made[:cap]
    shown_changed = changed[:max(0, cap - len(shown_made))]
    lines = [head, ""] + [_item(note, wanted, start, end) for note in shown_made]
    if shown_changed:
        lines += (["", compose.sentence_case(PHRASES["recent_changed_head"][0].format(span=span))] if made else []) + [_item(note, wanted, start, end) for note in shown_changed]
    left = len(hits) - len(shown_made) - len(shown_changed)
    cites = [_cite(note, wanted, start, end) for note in [*made, *changed]]
    if left > 0:
        lines += ["", compose.sentence_case(pick(ctx.seed, "nt-more", PHRASES["recent_more"]).format(n=realise.count_word(left), are="is" if left == 1 else "are"))]
        #: The rest is a chip, not a dead end: the same question with every note listed.
        return Reply("\n".join(lines), asks=[f"{_recent_text(ctx)}{_SHOW_ALL}"], cites=cites)
    return Reply("\n".join(lines), cites=cites)


def _cite(note: dict, wanted: list[str], start: date, end: date) -> dict:
    """A grounding row for a listed note: its list line as plain words (L-chat-372)."""
    said = re.sub(r"\[([^\]]*)\]\(#/notes/\d+\)", r"\1", _item(note, wanted, start, end)).removeprefix("- ")
    #: The label names the source card of a note the search did not return (one behind "3 more").
    label = composer_frame.link_text(note).replace("**", "").strip("“”")
    return {"note_id": note["id"], "sentence": said.replace("**", ""), "label": label}


# --- outline ------------------------------------------------------------------------------

def _heading_lines(content: str) -> list[tuple[int, str, int]]:
    """(level, title, words) for each heading, in order."""
    return [(sec.level, sec.title, len(sec.text.split())) for sec in study.sections(content) if sec.level]


def _outline_note(ctx: Ctx) -> dict | None:
    text = " ".join((ctx.asked or ctx.question or "").split())
    found = _OUTLINE.match(text) if len(text) <= 120 else None
    if not found:
        return None
    notes = topic_notes(found.group("t") or found.group("u") or found.group("v") or "", ctx, limit=1)
    return notes[0] if notes else None


def _outline_lines(ctx: Ctx, note: dict, heads: list[tuple[int, str, int]]) -> list[str]:
    seed = ctx.seed
    base = min(level for level, _t, _w in heads)
    lines = [pick(seed, "ol-head", PHRASES["outline_head"]).format(link=_link(note), n=len(heads), s=_plural(len(heads))), ""]
    for level, title, words in heads[:MAX_OUTLINE]:
        lines.append(f"{'  ' * (level - base)}- {title}" + (f" ({words} words)" if words else ""))
    if len(heads) > MAX_OUTLINE:
        lines += ["", pick(seed, "ol-more", PHRASES["outline_more"]).format(n=len(heads) - MAX_OUTLINE)]
    return lines


def outline(ctx: Ctx) -> Reply | None:
    note = _outline_note(ctx)
    if note is None:
        return None
    content = str(note.get("content") or "")
    heads = _heading_lines(content)
    if len(heads) == 1 and heads[0][1] == study.title_of(content):
        heads = []  # the title alone is not an outline
    if not heads:
        first = study.sentences(study.clean(content))[:1]
        return Reply(pick(ctx.seed, "ol-none", PHRASES["outline_none"]).format(link=_link(note), first=(first[0] if first else study.title_of(content))))
    lines = _outline_lines(ctx, note, heads)
    lines += ["", pick(ctx.seed, "ol-tail", PHRASES["outline_tail"]).format(words=cjk.word_count(study.clean(content)))]
    return Reply("\n".join(lines), asks=[f"Quiz me on {study.title_of(content)}"])


def answer(ctx: Ctx) -> Reply | None:
    return recent(ctx) or outline(ctx)
