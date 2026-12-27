"""A meeting note: one shape, written and read here (INBOX 644).

**A template, not a silo.** A meeting is an ordinary note whose property block
says `type: Meeting` (GRAPH_PLAN KG4's built-in type) and whose body has four
headed sections. Search, filing, links, the graph, the properties table and
the notes filter (`type:meeting`) all work on it because it is a note; nothing
here stores anything a note does not already hold. What this module adds is
the one place that knows the shape: the writer every "New meeting" uses, and
the readers the meeting page and the reminder button need.

The audit that led here (docs/roadmap/archive/agent-remaining/meetings-644.md) found
four meeting shapes that disagreed: a four-line Capture template, a document
template, the note type, and the recorder's plain transcript. They are one
shape now, this one:

    ---
    type: Meeting
    date: 2026-10-07 14:00
    attendees: [Sam, Priya]
    ---
    # Weekly sync

    ## Agenda
    ## Notes
    ## Decisions
    ## Action items, then the task line `- [ ] Send the deck @Sam by Friday`

**An action item is a task line** (`- [ ]`), which the editor already draws
as a checkbox and the Dashboard's Outstanding widget already lists. Its owner
is an `@Name` in the line and its due is the plain words a reminder already
reads ("by Friday", "tomorrow at 3pm"): no new syntax to learn, and a line
typed without either is still an action item.

The date is the writer's wall clock with no zone, the convention
`EntryDate` keeps for the same reason: a meeting at two is at two wherever
the laptop is when the timeline is opened.
"""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, Field

from tessellate.core import clock, config, deps, task_line
from tessellate.entry import meetings_cues, timewords
from tessellate.entry import properties as note_properties
from tessellate.entry.schemas import EntryCreate
from tessellate.entry.task_lines import said, strip_cite

MEETING_TYPE = "Meeting"
#: The tag the Library's Meetings chip and the Notes sidebar's Meetings row
#: have always counted (the recorder wrote it first); every meeting carries it
#: so a meeting made any way is found by both.
MEETING_TAG = "meeting"

AGENDA = "Agenda"
NOTES = "Notes"
DECISIONS = "Decisions"
ACTIONS = "Action items"
SECTIONS = (AGENDA, NOTES, DECISIONS, ACTIONS)

#: Older spellings of the same section, read as it: the document template's
#: "Actions", the Capture template's "To do", what people type.
_SECTION_ALIASES = {
    ACTIONS.lower(): ACTIONS,
    "actions": ACTIONS,
    "action points": ACTIONS,
    "to do": ACTIONS,
    "todo": ACTIONS,
    "to-do": ACTIONS,
    "next steps": ACTIONS,
    DECISIONS.lower(): DECISIONS,
    "decided": DECISIONS,
    AGENDA.lower(): AGENDA,
    NOTES.lower(): NOTES,
    "discussion": NOTES,
    "transcript": NOTES,
}

#: The gap and the closing hashes come off in `heading_words`, so no run is read two ways.
_HEADING = re.compile(r"^(#{1,6})[ \t](.+)$")
#: A markdown task: `- [ ]`, `* [x]`, `1. [ ]`, the shape the editor writes
#: and the Dashboard's Outstanding widget reads (`dashboard.js`).
#: Only the marker is a regex; the words after it are read by hand
#: (`_rest`), so no pattern ends in a space run that a long line of
#: tabs and no-break spaces can backtrack through (CodeQL polynomial regex).
_TASK_HEAD = re.compile(rf"{task_line.BULLET}[ \t]+\[([ xX])\](?=[ \t]|$)")
_BULLET_HEAD = re.compile(r"(?:[-*+]|\d{1,3}[.)])[ \t]+")


def _rest(head: re.Pattern, line: str) -> str | None:
    """The words after a list marker, or None when `line` is not one: they
    start at a non-space and run to the end of the line (a final newline
    is left off, as `$` would)."""
    line = line.lstrip(" \t")  # the indent by hand: a leading `[ \t]*` backtracked (CodeQL)
    found = head.match(line)
    if not found:
        return None
    rest = line[found.end() :].lstrip(" \t")
    body = rest.removesuffix("\n")
    if "\n" in body or (body and body[0].isspace()):
        return None
    return body


def _task_words(line: str) -> str | None:
    return _rest(_TASK_HEAD, line)


def _bullet_words(line: str) -> str | None:
    return _rest(_BULLET_HEAD, line)


#: The owner: the first `@Name` in the line. A word, as a mention is
#: everywhere else in the app; "Sam Lee" is written `@Sam`.
_OWNER = re.compile(r"(?<![\w@])@([A-Za-z][\w.'-]{0,39})")

#: How long a typed title or attendee name may be: a line of a list, not a
#: paragraph.
MAX_TITLE = 200
MAX_ATTENDEE = 60
MAX_ATTENDEES = 40


def _clean(text: str, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]

#: A part of the bracket after a point's words; anything else in it makes the bracket part of the words.
_TOOK = re.compile(r"took (\d{1,4})")
MAX_POINT = 300


def one_line(text: str, limit: int = MAX_POINT) -> str:
    return " ".join(str(text or "").split())[:limit]


def _bracket(text: str, typed: bool) -> dict | None:
    """The facts of a closing "(...)" and the words before it, or None where the bracket is part of the words."""
    opened = text.rfind("(") if text.endswith(")") else -1
    if opened <= 0 or text[opened - 1] != " ":
        return None
    parts = [part.strip() for part in text[opened + 1 : -1].split(",")]
    found: dict = {}
    for part in parts:
        minutes, took = timewords.minutes(part), _TOOK.fullmatch(part)
        if minutes is not None or (typed and len(parts) == 1 and part.isdigit() and len(part) <= 3):
            found["minutes"] = int(part) if minutes is None else minutes
        elif took:
            found.update(took=int(took[1]), done=True)
        elif part == "done":
            found["done"] = True
        else:
            return None
    return {**found, "text": text[:opened].rstrip()}


def read_point(words: str, typed: bool = False) -> dict:
    """`{"text", "minutes", "done", "took"}` from a point's words. `typed` also reads what a person types at the
    end of a line ("Cabinet 10 min", "Cabinet 10m", "Cabinet (10)"); a stored line needs its unit."""
    text = one_line(words)
    point = {"text": text, "minutes": None, "done": False, "took": None}
    closed = text.endswith(")")
    found = _bracket(text, typed) if closed else timewords.closing_minutes(text) if typed else None
    return {**point, **found} if found else point


def write_point(point: dict) -> str:
    """The words of an agenda line, with its bracket."""
    facts = []
    if point.get("minutes") is not None:
        facts.append(f"{point['minutes']} min")
    if point.get("took") is not None:
        facts.append(f"took {point['took']}")
    elif point.get("done"):
        facts.append("done")
    return one_line(point["text"]) + (f" ({', '.join(facts)})" if facts else "")


def compose(
    title: str,
    when: str = "",
    attendees: list[str] | None = None,
    agenda: list[str] | None = None,
    notes: str = "",
) -> str:
    """The text of a new meeting note. `when` is `YYYY-MM-DD HH:MM` (or a
    date alone, or "") in the writer's own clock; the rest is what the New
    meeting page asked for, any of it empty."""
    name = _clean(title, MAX_TITLE) or MEETING_TYPE
    people = []
    for person in attendees or []:
        cleaned = _clean(person, MAX_ATTENDEE).lstrip("@")
        if cleaned and cleaned.lower() not in {p.lower() for p in people}:
            people.append(cleaned)
    points = [write_point(read_point(item, typed=True)) for item in agenda or [] if _clean(item, 300)]
    parts = {AGENDA: "\n".join(f"{n}. {point}" for n, point in enumerate(points, 1)), NOTES: str(notes or "").strip()}
    #: Headings only, no empty bullets: a row with nothing in it showed on the card as a task nobody had written.
    body = f"# {name}\n" + "".join(f"\n## {s}\n" + (f"\n{parts[s]}\n" if parts.get(s) else "") for s in SECTIONS)
    props: dict[str, object] = {"type": MEETING_TYPE, "date": _clean(when, 20), "attendees": people[:MAX_ATTENDEES]}
    return note_properties.write(body, props)


class MeetingCreate(BaseModel):
    title: str = Field(default="", max_length=MAX_TITLE)
    #: `YYYY-MM-DDTHH:MM` from a datetime field, or a date, or nothing: the
    #: writer's own clock, written into the note as they read it.
    when: str = Field(default="", max_length=20, pattern=r"^$|^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?$")
    attendees: list[str] = Field(default_factory=list, max_length=MAX_ATTENDEES)
    agenda: list[str] = Field(default_factory=list, max_length=50)
    notes: str = Field(default="", max_length=200_000)
    #: A category picked by hand; none lets filing decide, as Capture does.
    category: str | None = Field(default=None, max_length=120)


def as_note(body: MeetingCreate) -> EntryCreate:
    """A new meeting note in the one shape, tagged `meeting` and typed Meeting."""
    when = body.when.replace("T", " ")
    #: No title is named by its date, the writer's or today's (L-world-class-948): several plain "Meeting"s could
    #: not be told apart, and the recorder already names a take "Recording <date>".
    title = body.title.strip() or f"{MEETING_TYPE} {when or f'{config.user_now(deps.get_config()):%Y-%m-%d %H:%M}'}"
    content = compose(title, when, body.attendees, body.agenda, body.notes)
    return EntryCreate(
        content=content,
        tags=[MEETING_TAG],
        #: Not `note_type`: that writes the type's other fields empty into
        #: the block ("project –" on every card), and the Properties sheet
        #: offers a type's fields as rows whether or not they are written.
        category=body.category or None,
        defer_filing=not body.category,
    )


def is_meeting(content: str, tags: list[str] | None = None) -> bool:
    """A note is a meeting when its type says so or it carries the tag."""
    if any(str(tag).lower() == MEETING_TAG for tag in tags or []):
        return True
    found, _ = note_properties.split(content or "")
    kind = note_properties.note_type(found)
    return bool(kind) and kind.strip().lower() == MEETING_TYPE.lower()


def blank_preview(content: str) -> str:
    """A card's line for a meeting with nothing written, in place of its empty headings; "" for any other note."""
    if not is_meeting(content):
        return ""
    start, lines = _body_offset(content)
    for line in lines[start:]:
        said = _labelled(line)
        if said and said[0].lower() in _ATTENDEE_LABELS:
            continue
        if line.strip() and not _HEADING.match(line) and not _is_placeholder(line.rstrip()):
            return ""
    people = attendees(content)
    return "No notes yet" + (f" · with {', '.join(people)}" if people else "")


def _section_of(heading_text: str) -> str | None:
    return _SECTION_ALIASES.get(heading_text.strip().rstrip(":").lower())


def _body_offset(content: str) -> tuple[int, list[str]]:
    """The line index the body starts on, and every line of the text."""
    lines = str(content or "").split("\n")
    end = note_properties.block_end(content or "")
    if not end:
        return 0, lines
    return str(content)[:end].count("\n"), lines


def talked_about(content: str) -> range:
    """The line numbers of a meeting's agenda: points to talk about, not what anyone said they would do or a day
    waiting for a reminder. The next meeting's agenda carries the last one's open jobs, and each was read a second
    time, as a promise and as "no reminder yet" (L-general-12003)."""
    span = _sections(content).get(AGENDA) if is_meeting(content) else None
    return range(*span) if span else range(0)


def heading_words(after: str) -> str:
    """A heading's words, from what follows its hashes and first blank: less the blanks and the closing hashes (up to
    sixty), never down to nothing."""
    words = after.lstrip(" \t")
    if not words:
        return after[-1]
    words = words.rstrip(" \t")
    closing = min(len(words) - len(words.rstrip("#")), 60, len(words) - 1)
    return words[: len(words) - closing].rstrip(" \t")


def _sections(content: str) -> dict[str, tuple[int, int]]:
    """`{section: (first line after its heading, line its next heading is on)}`,
    in whole-text line numbers. The first heading of a name wins."""
    start, lines = _body_offset(content)
    found: dict[str, tuple[int, int]] = {}
    open_name: str | None = None
    open_at = open_level = 0
    for index in range(start, len(lines)):
        match = _HEADING.match(lines[index])
        if not match:
            continue
        level, name = len(match.group(1)), _section_of(heading_words(match.group(2)))
        #: A deeper heading is part of its section (a point's `### Cabinet` under Notes, where any name is one).
        if open_name is not None and level > open_level and (name is None or open_name == NOTES):
            continue
        if open_name is not None and open_name not in found:
            found[open_name] = (open_at, index)
        open_name, open_level = name, level
        open_at = index + 1
    if open_name is not None and open_name not in found:
        found[open_name] = (open_at, len(lines))
    return found


def action_items(content: str) -> list[dict]:
    """Every task line of the note, in order. A meeting's action items are
    its checkboxes wherever they were written (OneNote's To Do tags are
    anywhere on the page too); one with no words is a placeholder and
    skipped. `line` is the whole-text line number, which is what the
    reminder button names, so two items with the same words stay apart."""
    start, lines = _body_offset(content)
    items = []
    for index in range(start, len(lines)):
        words = _task_words(lines[index])
        if words is None:
            continue
        raw = words.strip()
        task = strip_cite(raw)
        if not task:
            continue
        owner = _OWNER.search(task)
        items.append(
            {
                "line": index,
                "text": task,
                "done": _TASK_HEAD.match(lines[index].lstrip(" \t")).group(1) in "xX",
                "owner": owner.group(1) if owner else None,
                "cited": task != raw,
            }
        )
    return items or _inline(lines, start, ACTIONS)


#: "Decisions: ship Friday; hire Sam." and "Actions: Mia sends the deck." on one
#: line, the way people type a meeting with no headings (G14 h: the sheet was
#: empty for a note Ask read fine).
_LABELLED = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?([A-Za-z][A-Za-z ]{2,18}?)[ \t]*:")


def _labelled(line: str) -> tuple[str, str] | None:
    found = _LABELLED.match(line)
    value = line[found.end() :].strip() if found else ""
    return (found[1].strip(), value) if value else None


def _split_inline(value: str) -> list[str]:
    parts = re.split(r";|\.(?=\s+[A-Z])|(?<=\s)and\s+(?=[A-Z])|,\s*(?:and\s+)?", value)
    return [p for p in (part.strip(" \t.") for part in parts) if p]


def _inline(lines: list[str], start: int, section: str) -> list:
    """The items of a section written as one "Label: a; b" line, as the
    section's list: strings for Decisions, task dicts for Action items."""
    out: list = []
    for index in range(start, len(lines)):
        found = _labelled(lines[index])
        if not found or _section_of(found[0]) != section:
            continue
        texts = _split_inline(found[1]) if section == DECISIONS else [found[1].strip(" .")]
        out.extend({"line": index, "text": text, "done": False, "owner": None, "cited": False} if section == ACTIONS else text for text in texts)
    return out


def section_items(content: str, section: str) -> list[str]:
    """The non-empty bullet lines of one section, without their markers."""
    span = _sections(content).get(section)
    if not span:
        start, lines = _body_offset(content)
        return _inline(lines, start, section) if section == DECISIONS else []
    lines = str(content or "").split("\n")
    out = []
    for line in lines[span[0] : span[1]]:
        text = _bullet_words(line)
        if text is not None:
            task = _task_words(line)
            if task is not None:
                text = task
            text = text.strip()
            if text:
                out.append(text)
    return out


def section_text(content: str, section: str) -> str:
    span = _sections(content).get(section)
    if not span:
        return ""
    return "\n".join(str(content or "").split("\n")[span[0] : span[1]]).strip()


_EMPTY_BULLET = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]*")


def _is_placeholder(line: str) -> bool:
    """`- `, `1. ` or `- [ ] ` with nothing after: the empty row a new
    meeting starts each list with, replaced by the first real line."""
    task = _task_words(line)
    if task is not None:
        return not task.strip()
    return bool(_EMPTY_BULLET.fullmatch(line))


_NUMBERED = re.compile(r"^(\d{1,3})([.)])[ \t]+\S")


def _numbered_on(kept: list[str], additions: list[str]) -> list[str]:
    """Plain bullets as the next numbers of the numbered list they are added to; anything else as it is."""
    last = next((found for line in reversed(kept) if (found := _NUMBERED.match(line))), None)
    if not last or not all(line.startswith("- ") and not task_line.TASK.match(line) for line in additions):
        return additions
    return [f"{int(last[1]) + at}{last[2]} {line[2:]}" for at, line in enumerate(additions, 1)]


def append_to_section(content: str, section: str, new_lines: list[str]) -> str:
    """The text with `new_lines` added at the end of `section`'s list (an
    empty placeholder row taken out), or the section added at the end when
    the note has none. Never rewrites a line the person wrote; the block and
    every other line are copied as they were."""
    additions = [str(line).rstrip() for line in new_lines if str(line).strip()]
    if not additions:
        return content
    text = str(content or "")
    lines = text.split("\n")
    span = _sections(text).get(section)
    if span is None:
        return f"{text.rstrip()}\n\n## {section}\n\n" + "\n".join(additions) + "\n"
    first, stop = span
    #: Under Notes, before the first point's own block: a transcript is the meeting's, not the last point's.
    if section == NOTES:
        stop = next((i for i in range(first, stop) if lines[i].startswith("### ")), stop)
    kept = [line for line in lines[first:stop] if not _is_placeholder(line)]
    while kept and not kept[-1].strip():
        kept.pop()
    if not kept:
        #: The blank line under the heading, as the shape writes it.
        kept = [""]
    if section == AGENDA:
        additions = _numbered_on(kept, additions)
    #: A blank line after, for the next heading's gap or the text's last
    #: newline.
    return "\n".join([*lines[:first], *kept, *additions, "", *lines[stop:]])


def meeting_date(content: str) -> str:
    found, _ = note_properties.split(content or "")
    values = found.get("date") or []
    return values[0] if values else ""


def meeting_day(content: str) -> str:
    """The date, where it reads as one: "next Tuesday" is words, not a day to show."""
    said = meeting_date(content)
    return said if starts(said) else ""


#: The property Finish writes: when the meeting was over, on the writer's own clock.
FINISHED = "finished"


def finished_at(content: str) -> str:
    """When Finish was pressed, "2026-10-07 14:40", or "" for a meeting still to finish."""
    said = (note_properties.split(content or "")[0].get(FINISHED) or [""])[0]
    return said if starts(said) else ""


def finish(content: str, when: str) -> str:
    found, _ = note_properties.split(content or "")
    return note_properties.write(content, {**found, FINISHED: when})


_ATTENDEE_LABELS = ("attendees", "present", "in attendance", "who was there")


def starts(at: str) -> datetime | None:
    """A meeting's date as written, as a time."""
    try:
        return datetime.fromisoformat(at.strip().replace(" ", "T")).replace(tzinfo=None)
    except ValueError:
        return None


def attendees(content: str) -> list[str]:
    found, _ = note_properties.split(content or "")
    listed = [v for v in found.get("attendees") or [] if v]
    if listed:
        return listed
    #: "Attendees: Mia, Priya, Jon." as a line of the body.
    start, lines = _body_offset(content)
    for index in range(start, len(lines)):
        said = _labelled(lines[index])
        if said and said[0].lower() in _ATTENDEE_LABELS:
            return [n.strip() for n in re.split(r",|\band\b|;", said[1].strip(" .")) if n.strip()]
    return []


def reminder_text(item: dict) -> str:
    """What the reminder an action item becomes says: the task, its owner
    kept as written so "@Sam" still says whose it is."""
    return _clean(said(item["text"]), 300)


# --- decisions and actions read with no model (WORLD_CLASS 28.5 row 2) ------
#
# Summarise used to answer 503 with no model, so "Find the decisions and
# action items" was a dead control on every machine without one. These rules
# read what a minute-taker reads: a sentence saying decided or agreed is a
# decision, and one marked Action or To-do, or a person committing to a task,
# is an action item. The day and the name are read by `ai/recognise.py`
# (the one reader of dates); nothing here parses a date word. The model,
# when there is one, rewrites the same list in its own words
# (`routes_meetings.summarise_meeting`).

_ACTION_MARK = re.compile(
    r"^(?:action(?:[ \t]+item)?|todo|to[ -]do|next[ \t]+step|follow[ -]up)[ \t]*[:\-][ \t]*", re.I
)
_DECISION_WORDS = re.compile(
    r"\b(?:decided|decision|agreed|agree that|we will|we'll|we are going to|we're going to|"
    r"resolved|approved|settled on|going with|the plan is)\b",
    re.I,
)
#: A person taking a task on: "Sam will", "Priya to book", "Alex needs to".
#: A bare "Alex updates" counts only under an Action or To-do mark.
_COMMIT = r"(?:will|'ll|to|needs to|need to|is going to|has to|must|should|agreed to|offered to)\b"
_SUBJECT = re.compile(r"^@?([A-Z][a-z]+)(?:[ \t]+[A-Z][a-z]+)?[ \t]+" + _COMMIT)
_MARKED_SUBJECT = re.compile(r"^@?([A-Z][a-z]+)\b")
_NOT_A_NAME = frozenset(
    "We I You They He She It This That There Everyone Everybody Someone Nobody The A An "
    "Let Lets Okay Ok So And But Then Next First Also Thanks".split()
)
#: A decision word with a "not" straight in front of it ("haven't decided",
#: "nobody agreed", "has not yet been agreed"), or a word that says it is open.
#: A negative further away ("nobody objected, so we decided") leaves it be.
_UNDECIDED = re.compile(
    r"(?:\b(?:not|never|nobody|no[ \t]one|neither)|n't)[ \t]+(?:(?:yet|really|actually|fully|been|have|had|be)[ \t]+)*"
    r"(?:decided|agreed|resolved|approved|settled)\b|\b(?:undecided|unresolved|unsettled)\b",
    re.I,
)
#: A person declining a task: "Sam will not", "Priya needn't", "Alex does not need to".
_NOT_COMMITTING = re.compile(r"^@?[A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+)?[ \t]+(?:will[ \t]+not|won't|does[ \t]+not|doesn't|needn't|is[ \t]+not|isn't)\b")
_WORD = re.compile(r"[a-z][a-z'-]+")
_FILLER = frozenset(
    "the and for with will to by of on in at a an is be our we that this it from as "
    "can should must needs need going has have was were".split()
)
MAX_FOUND = 30


def _split_sentences(text: str) -> list[str]:
    """Pieces between sentence breaks: spaces after `.`, `!` or `?` before a
    capital, a quote or `@`, and any run of newlines. A loop, not a regex,
    so a long run of tabs is read once (CodeQL polynomial regex)."""
    out, start, i, n = [], 0, 0, len(text)
    while i < n:
        if text[i] == "\n":
            j = i
            while j < n and text[j] == "\n":
                j += 1
            out.append(text[start:i])
            start = i = j
            continue
        if text[i] in ".!?" and i + 1 < n and text[i + 1] in " \t":
            j = i + 1
            while j < n and text[j] in " \t":
                j += 1
            if j < n and (text[j] in '"“@' or "A" <= text[j] <= "Z"):
                out.append(text[start : i + 1])
                start = j
            i = j
            continue
        i += 1
    out.append(text[start:])
    return out


def _sentences(source: str) -> list[str]:
    out = []
    for raw in _split_sentences(str(source or "")):
        #: A checkbox is an action item already, wherever it was written
        #: (`action_items`); offered again it would be a second checkbox.
        if _task_words(raw) is not None:
            continue
        bare = raw.strip()
        words = _bullet_words(bare)
        line = (bare if words is None else words).strip()
        if len(line) >= 8:
            out.append(line)
    return out


def _owner_of(line: str, marked: bool, spans: list, names: set[str]) -> str | None:
    """The person a line gives a task to: a mention, an attendee named in
    it, or the name the sentence starts with when it commits to something."""
    mention = _OWNER.search(line)
    if mention:
        return mention.group(1)
    subject = (_MARKED_SUBJECT if marked else _SUBJECT).match(line)
    if subject and subject.group(1) not in _NOT_A_NAME:
        return subject.group(1)
    for span in spans:
        if span.kind == "person" and span.rank == 0:
            return str(span.value).split(" ")[0]
    for word in re.findall(r"\b[A-Z][a-z]+\b", line):
        if word.lower() in names:
            return word
    return None


def _as_owned(text: str, owner: str | None) -> str:
    """The owner as the `@Name` every action item is read by, written where
    the name already stands so the line is not "Sam will ... @Sam"."""
    if not owner or f"@{owner}".lower() in text.lower():
        return text
    named = re.compile(rf"(?<![\w@]){re.escape(owner)}\b")
    if named.search(text):
        return named.sub(f"@{owner}", text, count=1)
    return f"{text} @{owner}"


def named_first(text: str, people: list[str]) -> str:
    """"Ines sends the invoice", of somebody who was there, is Ines's to do: the name it starts with is written as the
    `@Name` an action's owner is read by."""
    for name in sorted({n for person in people for n in (person.strip().lstrip("@"), person.strip().lstrip("@").split(" ")[0]) if n}, key=len, reverse=True):
        if re.match(rf"{re.escape(name)} (?:to|will|can|should|must|has to|needs to|\w{{2,}}s)\b", text, re.I):
            return f"@{text}"
    return text


def _is_decision(text: str) -> bool:
    said = _DECISION_WORDS.search(text) or meetings_cues.DECIDED.search(text)
    return bool(said and not (_UNDECIDED.search(text) or meetings_cues.UNDECIDED.search(text)))


def _named_commit(text: str, names: set[str]) -> bool:
    """An attendee taking a task on in another language ("Marta va a enviar"): the
    name must be one of the meeting's, because a modal alone is a common word."""
    said = meetings_cues.SUBJECT.match(text)
    return bool(said and said.group(1).lower() in names)


#: A transcript's own line ("[0:14] Priya: I will send it"): its "I" is that person.
_SPOKEN = re.compile(r"^[ \t]*(?:\[[\d:]+\][ \t]*)?([A-Z][\w'-]{1,39}):[ \t]+([^ \t\n].*|[ \t]$)", re.M)
_I_WILL = re.compile(r"(?:I will|I'll|I\u2019ll|I am going to|I'm going to) ")


def _read_line(line: str, now, names: set[str]) -> tuple[str, dict] | None:  # noqa: ANN001
    from tessellate.ai.recognise import recognise

    marked = bool(_ACTION_MARK.match(line) or meetings_cues.MARK.match(line))
    text = meetings_cues.MARK.sub("", _ACTION_MARK.sub("", line)).rstrip(" .")
    #: A question asks, and a declined task is nobody's: neither is minuted.
    if not marked and (line.rstrip().endswith("?") or _NOT_COMMITTING.match(text.lstrip("@"))):
        return None
    spans = recognise(text, now=now, tense="future")
    owner = _owner_of(text, marked, spans, names)
    if marked or (owner and (_SUBJECT.match(text.lstrip("@")) or _named_commit(text, names))):
        due = next((s for s in spans if s.kind in {"date", "datetime"} and s.rank == 0), None)
        item = {"text": _as_owned(text, owner), "quote": line, "owner": owner, "due": due.read_as if due else None}
        return "actions", {**item, "verbatim": True}
    if _is_decision(text):
        return "decisions", {"text": text, "quote": line, "verbatim": True}
    return None


def _read_said(line: str, said_by: dict[str, str], now, names: set[str]) -> tuple[str, tuple[str, dict] | None]:  # noqa: ANN001
    """`(the sentence without its speaker label, what it is)`; "I will" is the speaker's."""
    label = _SPOKEN.match(line)
    if label and label.group(1).lower() in names:
        line = label.group(2)
    who = said_by.get(line)
    mine = who and _I_WILL.match(line)
    read = _read_line(f"{who} will {line[mine.end():]}" if mine else line, now, names)
    if read and mine:
        read[1]["quote"] = line
    return line, read


def find_items(source: str, people: list[str] | None = None, now=None) -> dict:  # noqa: ANN001
    """`{"decisions", "actions", "dropped": 0}` read from the meeting's notes
    by rules alone, in the shape `ai/meeting_summary.parse_reply` returns,
    so the sheet, the citations and `as_lines` treat both alike. `quote` is
    the sentence as written; each item is in the notes word for word."""

    names = {str(p).lstrip("@").split(" ")[0].lower() for p in people or [] if p}
    found: dict[str, list[dict]] = {"decisions": [], "actions": []}
    seen: set[str] = set()
    said_by = {said: who for who, rest in _SPOKEN.findall(str(source or "")) if who.lower() in names for said in _sentences(rest)}
    for line in _sentences(source):
        line, read = _read_said(line, said_by, now or clock.wall(), names)
        key = line.lower()
        if read is None or key in seen:
            continue
        seen.add(key)
        found[read[0]].append(read[1])
    return {"decisions": found["decisions"][:MAX_FOUND], "actions": found["actions"][:MAX_FOUND], "dropped": 0}


def _content_words(text: str) -> set[str]:
    return {w for w in _WORD.findall(strip_cite(text).lower().replace("@", "")) if w not in _FILLER}


def already_written(content: str, section: str, text: str) -> bool:
    """True when the section already holds this item in other words: three
    in four of its words are in one line there. Run twice, Summarise does
    not offer "Sam will send the deck" under "Send the deck @Sam by Friday"."""
    words = _content_words(text)
    if not words:
        return True
    for line in section_items(content, section):
        have = _content_words(line)
        if len(words & have) >= 0.75 * len(words):
            return True
    return False


#: The line that sets a recording's words apart from the bullets typed while it ran.
TRANSCRIPT_LABEL = "**Transcript**"


def merge_transcript(content: str, lines: list[str]) -> list[str]:
    """The lines to add under Notes for a recording's transcript (L-general-710).

    Bullets typed during the recording stay where they are, first. The transcript follows under a
    label, and a transcript sentence a typed bullet already says (`already_written`: three in four
    of its words) is left out of it, so the same point is not in the note twice. The recording keeps
    its whole transcript. With no typed bullets the lines come back as they were."""
    if not section_items(content, NOTES):
        return list(lines)
    kept: list[str] = []
    for line in lines:
        said = [s for s in _sentences(line) if not already_written(content, NOTES, s)]
        if said:
            kept.append(" ".join(said))
    return [TRANSCRIPT_LABEL, *kept] if kept else []
