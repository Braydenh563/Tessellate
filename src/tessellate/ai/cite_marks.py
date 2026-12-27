"""The model's `[Sn]` sentence marks, taken out of the answer and kept as
grounding (L-chat-59; CHAT_PLAN "the handoff protocol" step 3).

`composer.brief` writes each sentence it chose after an id, `[S1]`, `[S2]`,
and the prompt asks the model to write the id after a sentence of its own
that uses one. The person never sees an id: `MarkScrubber` takes them out of
the stream, holding back a delta's tail that could still become one (as
`fence.AnswerScrubber` does for fence markers), and remembers the words just
before each, so `rows` can name the answer sentence that cited it once the
answer is whole.

The other way an answer points at a note is by name (`named`, L-chat-8504): its
title or its first words, as a link that opens it, never its date alone.
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

from tessellate.ai.grounding import split_sentences
from tessellate.core import note_marks
from tessellate.core.calendar_words import day_said
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

if TYPE_CHECKING:
    from tessellate.ai.composer_read import NoteView, Sentence

#: A mark as the model writes it, with the one space before it. A 1.5B model
#: also writes `(S1)`, taken only for an id the brief gave, and echoes the
#: prompt's bare `[S]`, which is taken out and names nothing.
_MARK = lazy_compile(r"[ \t]?(?:\[S(\d{0,3})\]|\(S(\d{1,3})\))")
#: What may still turn into a mark at the end of a delta.
_PARTIAL = lazy_compile(r"[ \t]?[\[(](?:S\d{0,3})?$")
#: A mark the answer ended inside (a reply cut at its token limit, "Work [S"):
#: it can never close, so the end of the stream takes it out.
_UNCLOSED = lazy_compile(r"[ \t]?[\[(]S\d{0,3}")
#: A model's own "[1]" or "[1, 2]" after a word: the app puts its own numbers in, and one it made up names
#: nothing. Not a link's text, an index in code (`rows[1]`) or a line that is the list of sources itself.
_NUMBERS = lazy_compile(r"(?<=\S)[ \t]+(?:\[\d{1,2}(?:, ?\d{1,2})*\])+(?![\[(:\w-])|(?:(?<=[,;])|" + SENTENCE_END + r")(?:\[\d{1,2}(?:, ?\d{1,2})*\])+(?![\[(:\w-])")
_CODE = lazy_compile(r"(```.*?(?:```|\Z)|`[^`\n]*`)", re.S)
#: The answer's words before a mark, kept to find its sentence afterwards.
TAIL_CHARS = 48


class MarkScrubber:
    """Takes `[Sn]` marks out of a streamed answer and records each one."""

    def __init__(self, marks: dict[str, dict], noted: frozenset[int] = frozenset()) -> None:
        self.marks = marks
        #: The note numbers the prompt used: "(Note 6, 15)" is held back while it streams and taken out whole.
        self.noted = noted
        self._open = ""
        self.said = ""
        self.cites: list[tuple[str, str]] = []
        self._held = ""

    def feed(self, delta: str) -> str:
        return self._closed(self._unmarked(delta))

    def _closed(self, text: str) -> str:
        if not self.noted or not (text or self._open):
            return text
        text, self._open = self._open + text, ""
        if opened := _NOTE_OPEN.search(text):
            text, self._open = text[: opened.start()], text[opened.start() :]
        return _NOTE_BRACKETED.sub(lambda m: _unless_known(m, self.noted, ""), text)

    def _unmarked(self, delta: str) -> str:
        if not self.marks:
            return delta or ""
        text = self._held + (delta or "")
        self._held = ""
        out: list[str] = []
        last = 0
        for m in _MARK.finditer(text):
            mark = f"S{m.group(1) or m.group(2) or ''}"
            if m.group(2) and mark not in self.marks:
                continue
            out.append(text[last : m.start()])
            self.said += text[last : m.start()]
            if mark in self.marks:
                self.cites.append((self.said[-TAIL_CHARS:].strip(), mark))
            last = m.end()
        rest = text[last:]
        partial = _PARTIAL.search(rest)
        if partial:
            self._held = rest[partial.start() :]
            rest = rest[: partial.start()]
        out.append(rest)
        self.said += rest
        return "".join(out)

    def flush(self) -> str:
        held, self._held = self._held, ""
        if _UNCLOSED.fullmatch(held):
            held = ""
        self.said += held
        out = self._closed(held) + self._open
        self._open = ""
        return out


#: The prompt numbers the notes, and a small model says the number ("(Note 6, 15)", "[Note 3]", "as in notes 6 and 15"):
#: a number the person has never seen (INBOX 1997, L-chat-3655). A lower-case "note 5" needs a word before it that
#: points ("see", "in", "from"), so "Lecture note 5" and a list of "Note 5: ..." headings stay.
_LIST = r"(?:#|no\.? ?)?\d{1,3}(?:(?: ?, ?(?:and |& ?)?| ?& ?| and | or | to |-)(?:notes? )?#?\d{1,3})*"
_NOTE_BRACKETED = lazy_compile(
    r"[ \t]*[(\[](?:(?:see|from|in|per|source|sources|ref|based on|according to)[: ]+)?(?:your |the )?notes?:? ?(?:ids? ?)?" + _LIST + r"[)\]]", re.I
)
#: What may still become one at the end of a delta.
_NOTE_OPEN = lazy_compile(r"(?<![ \t])[ \t]*[(\[](?:(?:see|from|in|per|sources?)[: ]*)?(?:(?:your |the )?n(?:o(?:t(?:es?)?)?)?[\s:#\d,&andor-]{0,24})?$|(?<![ \t])[ \t]+$", re.I)
#: "According to note 6, the boiler…": the whole phrase goes, and the sentence starts at its next word. Only up to a comma:
#: "From note 1 to note 3 you go up" and "Based on notes 1 and 2 months of data" point at nothing the prompt numbered.
_NOTE_LEAD = lazy_compile(r"(^|[.!?:]\s+|\n)(?:as (?:(?:stated|mentioned|noted|written|said|shown) )?in|according to|based on|as per|per|from|in) (?:your |the )?notes? " + _LIST + r", *(\w)", re.I)
_NOTE_SURE_LEAD = lazy_compile(r"(^|[.!?:]\s+|\n)(?:as (?:stated|mentioned|noted|written|said|shown) in|according to|as per) (?:your |the )?notes? " + _LIST + r" +(\w)", re.I)
#: The same phrase at a clause's end.
_ENDS = r"(?=[ \t]*(?:$|[\n.,;:!?)\"\u201d'\u2019*_]))(?![:.]\d)"
_NOTE_TAIL = lazy_compile(r",? (?:as (?:(?:stated|mentioned|noted|written|said|shown) )?in|according to|based on|as per|per) (?:your |the )?notes? " + _LIST + r"\b" + _ENDS, re.I)
_NOTE_ASIDE = lazy_compile(r", (?:see|from|in) (?:your |the )?notes? " + _LIST + r"\b" + _ENDS, re.I)
#: The same words in bold or italics ("**Note 10** says"), and as a label before the note's own ("- Note 10: new shoes").
_NOTE_MARKED = lazy_compile(r"(?P<m>\*{1,3}|_{1,2})(?P<in>(?:your |the )?notes? " + _LIST + r":?)(?P=m)", re.I)
_NOTE_LABEL = lazy_compile(r"(?m)^(?P<lead>[ \t]*(?:[-*+] |\d+[.)] )?)notes? " + _LIST + r"(?::|[ \t]+[-\u2013\u2014])[ \t]+(?=\S)", re.I)
#: The number as a thing a sentence speaks of, read with the word before it (`_POINTS`): a verb of saying after it, the
#: phrase's end, or, where a reader's verb came before ("Let me read note 9 fully"), any word that is not what is counted.
_SAYS = r"(?= (?:says?|said|mentions?|states?|shows?|lists?|describes?|covers?|contains?|includes?|tells?|explains?|notes?|also|both|is (?:about|where|your|the one))\b)"
_NOTE_SPOKEN = lazy_compile(r"(?P<before>(?!(?:your|the) notes? )[\w'\u2019-]+[ \t]+)?\b(?P<the>your |the )?(?P<word>notes?) " + _LIST + r"\b(?:(?P<says>" + _SAYS + r")|(?P<ends>" + _ENDS + r")|(?= [a-z]))", re.I)
_COUNTED = lazy_compile(r" (?:\w+s|per|percent|people|children|second|minute|hour|day|week|month|year|time|thing|am|pm|min|sec|hr|kg|km|cm|mm|ml|more|or so|out of|of)\b", re.I)
_READS = frozenset("read reads reading open opens opened opening check checks checked checking fetch fetched see look viewed".split())
#: What may stand before a note the answer points at. Any other word names another sort of note ("Bank notes 2 and 3",
#: "Lecture note 9", "Play notes 1, 2 and 3").
_POINTS = _READS | frozenset("and or but in from of on at to by with that this as while so also both only then because if since where what your the using per".split())
#: An answer about these speaks of their notes; its unbracketed numbers are left alone.
_OTHER_NOTES = lazy_compile(r"\b(?:scales?|chords?|octaves?|melod(?:y|ies)|semitones?|fretboard|treble|arpeggios?|quavers?|crotchets?|banknotes?|bank notes?)\b", re.I)


def _unless_known(m, noted: frozenset[int], said: str) -> str:  # noqa: ANN001
    """`said` where every number matched is one the prompt used for a note; the words as they were otherwise."""
    return said if all(int(n) in noted for n in re.findall(r"\d+", m.group(0))) else m.group(0)


def _spoken(m, noted: frozenset[int]) -> str:  # noqa: ANN001
    """"Note 6 says" as "Your note says", where the words round it show it is a note of the person's."""
    before = m.group("before") or ""
    word = before.strip().lower()
    if word and word not in _POINTS:
        return m.group(0)
    if m.group("says") is None and m.group("ends") is None and (word not in _READS or _COUNTED.match(m.string, m.end())):
        return m.group(0)
    said = "your notes" if m.group("word").lower() == "notes" else "your note"
    named = m.group(0)[len(before):]
    return _unless_known(m, noted, before + (said[0].upper() + said[1:] if named[0].isupper() else said))


def without_note_numbers(text: str, noted: frozenset[int]) -> str:
    """`text` without the numbers the prompt gave its notes (`noted`), where a phrase certainly cites one; any other
    "note 3" is the answer's own words and stays."""
    if not noted:
        return text
    text = _NOTE_BRACKETED.sub(lambda m: _unless_known(m, noted, ""), _NOTE_MARKED.sub(lambda m: _unless_known(m, noted, m.group("in")), text))
    if _OTHER_NOTES.search(text):
        return text
    text = _NOTE_LABEL.sub(lambda m: _unless_known(m, noted, m.group("lead")), text)
    for lead in (_NOTE_LEAD, _NOTE_SURE_LEAD):
        text = lead.sub(lambda m: _unless_known(m, noted, m.group(1) + m.group(2).upper()), text)
    for tail in (_NOTE_TAIL, _NOTE_ASIDE):
        text = tail.sub(lambda m: _unless_known(m, noted, ""), text)
    return _NOTE_SPOKEN.sub(lambda m: _spoken(m, noted), text)


def without_numbers(answer: str, noted: frozenset[int] = frozenset()) -> str:
    """The answer without the model's own bracket and note numbers, code left alone (audit 2026-12-22 b1 ai)."""
    return "".join(part if i % 2 else without_note_numbers(_NUMBERS.sub("", part), noted) for i, part in enumerate(_CODE.split(answer or "")))


def noted_in(notes: list[dict]) -> frozenset[int]:
    """The numbers a prompt over `notes` shows for them: their places in the list, and the ids tools name them by."""
    return frozenset(range(1, len(notes) + 1)) | {n["id"] for n in notes if isinstance(n.get("id"), int)}


def rows(answer: str, scrubber: MarkScrubber | None) -> list[dict]:
    """One grounding row per answer sentence that cited a mark: the sentence
    and the note of the brief sentence it named."""
    if scrubber is None or not scrubber.cites:
        return []
    sentences = split_sentences(answer)
    out: list[dict] = []
    for tail, mark in scrubber.cites:
        #: The words since the last sentence end, so a short cited sentence is
        #: not looked for with the end of the one before it.
        key = re.split(SENTENCE_END + r"\s+", tail)[-1][-24:].strip()
        sentence = next((s for s in sentences if key and key in s), None)
        if sentence is None:
            continue
        row = {"sentence": sentence, "note_id": scrubber.marks[mark]["note_id"], "cited": mark}
        if not any(r["sentence"] == sentence and r["note_id"] == row["note_id"] for r in out):
            out.append(row)
    return out


def pack(notes: list[dict], views: dict, by_note: dict, whole: float) -> tuple[list[dict], dict, int, int, int]:
    """`composer.brief`'s notes as the model reads them, each chosen sentence
    after its `[Sn]` id (CHAT_PLAN handoff step 3), with the ids, how many
    notes were shortened, and the characters before and after. A note the cut
    would barely shorten (`whole` of its length) goes whole."""
    out: list[dict] = []
    shortened = before = after = 0
    marks: dict[str, dict] = {}
    for i, note in enumerate(notes):
        content = str(note.get("content") or "")
        before += len(content)
        view = views.get(i)
        text = _brief_text(view, content, by_note) if view else None
        if text is None or len(text) >= whole * len(content.strip()):
            out.append(note)
            after += len(content)
            continue
        had = len(marks)
        text = _brief_text(view, content, by_note, marks)
        out.append({**note, "content": text, "briefed": True, **({"marked": True} if len(marks) > had else {})})
        after += len(text)
        shortened += 1
    if len({mark["note_id"] for mark in marks.values()}) < 2:
        #: One note's sentences need no ids: every sentence of the answer can
        #: only be grounded in that note, and the ids and the line asking for
        #: them cost the brief its measured saving on short notes.
        out, marks = _unmarked(out, notes, views, by_note), {}
    return out, marks, shortened, before, after


def _raw(content: str, s: Sentence) -> str:
    """The sentence as the note has it: the offsets, not the cleaned text, so a
    model reads (and the grounding pass later matches) the person's words."""
    return " ".join(content[s.start : s.end].split())


def _unmarked(out: list[dict], notes: list[dict], views: dict, by_note: dict) -> list[dict]:
    """The brief's notes again, without `[Sn]` ids."""
    plain = []
    for i, note in enumerate(out):
        if note.get("marked"):
            note = {k: v for k, v in note.items() if k != "marked"}
            note["content"] = _brief_text(views[i], str(notes[i].get("content") or ""), by_note)
        plain.append(note)
    return plain


def _brief_text(view: NoteView, content: str, by_note: dict[int, list[Sentence]], marks: dict | None = None) -> str:
    """One note's part of the brief: its name, then the sentences kept.

    With `marks`, each sentence the composer chose (not the first-sentence
    stand-in of a note it chose none from) is written after its `[Sn]` id,
    and the id's note and span are added to `marks`."""
    if view.id in by_note:
        picked = sorted(by_note[view.id], key=lambda s: s.order)
    else:
        picked = view.sentences[:1]
    parts: list[str] = []
    #: An untitled note is named by its first words; when its first sentence
    #: is kept, the name would only say those words twice.
    opens_with_name = bool(picked) and picked[0].order == 0 and _raw(content, picked[0]).startswith(view.title.rstrip("…"))
    if view.title and not opens_with_name:
        parts.append(view.title)
    last = -1
    chosen = marks is not None and view.id in by_note
    for s in picked:
        if parts and s.order != last + 1:
            parts.append("…")
        if chosen:
            mark = f"S{len(marks) + 1}"
            marks[mark] = {"note_id": view.id, "start": s.start, "end": s.end}
            parts.append(f"[{mark}] {_raw(content, s)}")
        else:
            parts.append(_raw(content, s))
        last = s.order
    if last < len(view.sentences) - 1:
        parts.append("…")
    return " ".join(parts)


def with_cited(answer: str, grounding: list[dict], scrubber, allowed: set[int]) -> list[dict]:  # noqa: ANN001
    """The rows the model's own `[Sn]` marks name, beside the similarity rows,
    in answer order; a mark is the model's word for which sentence it used,
    so it counts even where the words drifted."""
    have = {(row["sentence"], row["note_id"]): row for row in grounding}
    cited: list[dict] = []
    for row in rows(answer, scrubber):
        if row["note_id"] not in allowed:
            continue
        same = have.get((row["sentence"], row["note_id"]))
        if same is not None:
            #: The similarity pass found it too; the row still says the model cited it.
            same["cited"] = row["cited"]
        else:
            cited.append(row)
    if not cited:
        return grounding
    return sorted([*grounding, *cited], key=lambda row: answer.find(row["sentence"]))


# --- a note named in an answer's own words -----------------------------------------------------------------------------


def _name(note: dict) -> str:
    from tessellate.ai import composer_frame  # read when a name is said: the composer is heavy to load

    return composer_frame.link_text(note)


def named(note: dict, written: date | None = None, today: date | None = None) -> str:
    """"your [Harlow](#/notes/3) note of 11 December", or by its first words when it has no title:
    "your note [“Dentist said to floss more and…”](#/notes/4) of 20 December"."""
    name = _name(note)
    noun = {"document": "document", "board": "board", "map": "mind map"}.get(str(note.get("kind") or "note"), "note")
    after = name.startswith("“") or re.match(r"(?:the|a|an|my|your)\b", name, re.I) or re.search(rf"\b{noun}s?$", name, re.I) or len(name.split()) > 4
    said = f"your {noun} {note_marks.linked(note, name)}" if after else f"your {note_marks.linked(note, name)} {noun}"
    return f"{said} of {day_said(written, today or written)}" if written else said


def said_flat(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def is_its_name(note: dict, words: str) -> bool:
    """Whether `words` and the name a title-less note goes by are the same words, so naming it beside them says them twice."""
    content, name, said = str(note.get("content") or "").lstrip(), said_flat(_name(note)), said_flat(words)
    if content.startswith("#") or not name or not said:
        return False
    return name in said or f" {' '.join(said.split()[:3])} " in f" {name} "


def quoted(note: dict, words: str, written: date | None = None, today: date | None = None) -> str:
    """A note's own words as the link that opens it: "[“Paid the phone bill”](#/notes/5), on 29 October"."""
    from tessellate.ai import realise

    said = note_marks.linked(note, realise.in_quotes(words.strip().rstrip(".")))
    return f"{said}, on {day_said(written, today or written)}" if written else said


def says(note: dict, words: str, written: date | None = None, today: date | None = None, verb: str = "says") -> str:
    """What a note says, by its name: "your [Harlow](#/notes/3) note of 11 December says 2 February", or its own words
    as the link when they are its name."""
    if not is_its_name(note, words):
        return f"{named(note, written, today)} {verb} {words}"
    shown = words.strip("“”") if len(said_flat(words)) >= len(said_flat(_name(note))) else _name(note).strip("“”")
    return quoted(note, shown, written, today)


def opened(text: str, notes: list[dict]) -> str:
    """`text` with the first "your Harlow note" of each of `notes` made a link that opens it: whichever writer named
    it. A name two notes share opens neither, and one already a link is left."""
    from tessellate.ai import composer_frame

    names: dict[str, list[dict]] = {}
    for note in notes:
        if title := composer_frame.link_text(note).strip("“”"):
            names.setdefault(title.casefold(), []).append(note)
    for name, held in names.items():
        if len(held) > 1 or f"]({note_marks.address(held[0])})" in text or name not in text.casefold():
            continue
        spoken = re.compile(rf"\b((?:your|the) )({re.escape(name)})(?= note\b)", re.I)
        text = spoken.sub(lambda m, note=held[0]: m[1] + note_marks.linked(note, m[2]), text, count=1)
    return text


def plain(line: str) -> str:
    """`line` as the page shows it, each link its text: what an answer's row is matched by."""
    return re.sub(r"\[([^\]\n]{1,400})\]\(#/[^)\s]{1,80}\)", r"\1", line)
