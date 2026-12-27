"""An answer about a subject as one short piece, grouped by theme (L-chat-8503).

"Tell me about Priya" over five notes was "You have five notes about Priya." and then "You wrote “...”" four times, or
"In late December, you wrote “...”. After that, you wrote “...”" for notes of one morning. The facts are what was asked
for, so they are said plainly in the notes' own words: the note that says what the subject is first, whatever shares a
theme with it beside it, then the rest. Facts that open on the same name are one sentence. This orders and joins; it
says nothing the notes do not, and each part is cited to its note.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from tessellate.ai import composer, composer_digest_cues, composer_holding, composer_story, composer_tidy, realise
from tessellate.ai.composer_digest_members import kind_of, linked
from tessellate.core.lazyre import lazy_compile

#: The app's words around a note's: this many in an answer read as the notes read out one by one.
_READ_OUT = lazy_compile(r"\b(?:you (?:wrote|said|mentioned|noted(?: down)?)(?: “| that\b)|note (?:also |still )?(?:says “|has\b))|^- “|\byou started your note\b", re.I)
#: Two of them, and more than one sentence in `SHARE`.
RUN, SHARE = 2, 3
_STOP = lazy_compile(r"[.!?]”?(?=\s|$)")
#: The words a piece holds before the rest is a press away, the facts one theme does, the notes one is told from, the
#: sentences told of a note named for the subject, and the items of a list named for it.
WORDS, TOGETHER, NOTES, OPENS, ITEMS = 80, 4, 24, 3, 6
#: Two facts are joined into one sentence only while it stays easy to read.
_JOINED_WORDS = 26
#: What a name does or is, so "The kiln takes nine hours" and "The kiln shelf holds twelve mugs" are never one sentence.
#: A verb that is not here is only not joined.
_DOES = frozenset(
    "is was has had can will leads prefers likes loves hates lives works needs wants takes keeps makes knows teaches runs owns plays speaks says said thinks costs "
    "opens closes starts ends comes goes moves grows holds sits stands brings sells meets collects drinks eats reads writes sings studies manages moved started stopped "
    "worked lived bought sold gave told asked promised owes borrowed lent called wrote left joined became grew made took kept went came found lost broke".split()
)
_PRONOUN = lazy_compile(r"(?:he|she|they|it|his|her|their|its)\b", re.I)
_LEANS = lazy_compile(r"\b(?:it|them|this|that|those|these)\b", re.I)
#: A theme is a thing the notes share: a word this common says nothing of what they are about.
_NO_THEME = frozenset("need want like said say get got take took make made new old good year month week day time today her his him she they them their you your with from about one two three four five six seven eight nine ten".split())


@dataclass
class _Part:
    """One sentence of a note, said to its writer."""

    view: object
    source: object
    text: str
    #: How it stands: a "fact", the writer's own "act", "kept" in the note's words, or a "todo".
    kind: str = "fact"
    themes: frozenset[str] = field(default_factory=frozenset)


def reads_out(lines: list[str]) -> bool:
    """Whether an answer mostly reads the notes out: a third of its sentences is a story that quotes a line here and there
    (the owner's "courses & study" overview, tests/test_composer_overview_1743.py)."""
    read = sum(len(_READ_OUT.findall(line)) for line in lines)
    return read >= RUN and SHARE * read > sum(max(1, len(_STOP.findall(line))) for line in lines)


def _bare(view) -> bool:  # noqa: ANN001
    """A note of one word: its name, and nothing said of it."""
    return len(str(view.note.get("content") or "").split()) < 2


_OPENS = lazy_compile(r"(?:(?P<owns>her|his)|she|he)\b(?= [a-z])", re.I)


def alone(view, said: str) -> str:  # noqa: ANN001
    """"She likes dark chocolate" said on its own is "Priya likes dark chocolate", when the sentence before it in the note
    opens on her name; any other line as it was."""
    opens = _OPENS.match(said)
    at = next((i for i, s in enumerate(view.sentences) if s.text.strip().rstrip(".") == said.strip().rstrip(".")), 0) if opens else 0
    person = re.match(r"(?P<name>[A-Z][a-z]+)(?:['’]s\b| (?P<does>[a-z]+))", view.sentences[at - 1].text.strip()) if at else None
    if not person or person["does"] and person["does"] not in _DOES:
        return said
    return person["name"] + ("'s" if opens["owns"] else "") + said[opens.end():]


def _told(text: str) -> tuple:
    """What a sentence tells, its articles and case aside."""
    return tuple(w for w in re.findall(r"\w+", text.lower()) if w not in {"the", "a", "an", "my", "your"})


def _is_order(text: str) -> bool:
    """"Call the vet" is what the writer means to do; "Book club meets on Tuesdays" is a fact about the club."""
    words = text.lower().split()
    return bool(composer_digest_cues.IMPERATIVE_LEAD.match(text)) and not (len(words) > 2 and words[2] in _DOES)


def _part(view, source, name: str, say: Callable[[object, object], str]) -> _Part:  # noqa: ANN001
    if view.kind == "reminder":
        return _Part(view, source, say(view, source).rstrip("."), "act")
    quote = composer_tidy.unlinked(source.text).strip().rstrip(".")
    if _is_order(source.text):
        return _Part(view, source, f"“{quote}”", "todo")
    if composer_story._said_raw(source.text, quote):  # noqa: SLF001
        return _Part(view, source, f"“{quote}”", "kept")
    said = say(view, source).strip().rstrip(".")
    if view.titled and not _titled(view, subject_words(name)) and (source.kind != "prose" or re.match(rf"{re.escape(name)}\s*:", said, re.I)):
        return _Part(view, source, f"your {view.title} note has {said}")  # "Sara: a jazz record" is nothing without its list
    if view.titled and not _titled(view, subject_words(name)) and len(said.split()) <= 4 and not _DOES & set(said.lower().split()):
        return _Part(view, source, f"{view.title}: {said}")  # "PM on Harbor" is nothing without who
    return _Part(view, source, said, "act" if re.match(r"you\b", said, re.I) else "fact")


def _titled(view, subject: set[str]) -> bool:  # noqa: ANN001
    return bool(view.titled) and subject <= set(composer._words(view.title))  # noqa: SLF001


def _called(view, first) -> str:  # noqa: ANN001
    """The few words a titled note opens on before its first sentence ("My manager."), which the reader keeps no sentence of."""
    lead = re.sub(r"^#[^\n]*\n+", "", str(view.note.get("content") or "")[:first.start]).strip().rstrip(".")
    return re.sub(r"^my\b", "your", lead, flags=re.I) if re.fullmatch(r"[A-Za-z][\w'’ -]*", lead) and len(lead.split()) <= 4 else ""


def _named_for(view, prose: list, name: str, subject: set[str], say) -> list[_Part]:  # noqa: ANN001
    """What a note named for the subject opens on."""
    parts = [_part(view, s, name, say) for s in prose[:OPENS]]
    if called := _called(view, prose[0]):
        parts[0].text, parts[0].kind = f"{view.title}: {called}. {parts[0].text[:1].upper()}{parts[0].text[1:]}", "fact"
        return parts
    rest = re.sub(r"\s+notes?$", "", view.title.strip(), flags=re.I)
    first, raw = parts[0], parts[0].source.text
    longer = len(composer._words(rest)) > len(subject)  # noqa: SLF001
    if first.kind == ("fact" if longer else "act") and ":" not in first.text and not subject & set(prose[0].words) and not re.match(r"i\b", raw, re.I):
        #: "42 testers so far" is of the Harbor beta feedback; "Met at the conference" in the Tom note is Tom.
        first.text, first.kind = f"{rest}: {first.text if longer else raw[:1].lower() + raw[1:].rstrip('.')}", "fact"
    return parts


def _its_list(view) -> list[_Part]:  # noqa: ANN001
    """A list named for the subject as one sentence: "Packing for Tokyo: passport, rail pass and adapter". A ticked task is
    over, so only what is left of a to-do list is told."""
    tasks = [s for s in view.sentences if s.kind == "task"]
    items = [s for s in view.sentences if s.kind in ("item", "task") and not s.done]
    if not items:
        return []
    content = str(view.note.get("content") or "")
    #: As typed: the reader gives each a capital. A table's row is read without its bars ("Marek £7,200").
    said = [s.text if s.cells else content[s.start:s.end].strip().rstrip(".") or s.text for s in items]
    if len(said) > ITEMS + 1:
        said = [*said[:ITEMS], f"{realise.count_word(len(said) - ITEMS)} more"]
    whole = replace(items[0], text="; ".join(s.text for s in items), end=items[-1].end)
    return [_Part(view, whole, f"{view.title}{', still to do' if tasks else ''}: {realise.listed(said)}")]


def _filed_under(view, prose: list, name: str, subject: set[str]) -> list:  # noqa: ANN001
    """The one sentence told of a note whose prose never names the subject: the list line that does, or its opening when it
    is only filed there. "PaaS runs your code" is nothing about running."""
    listed = [s for s in view.sentences if s.kind != "prose" and subject & set(s.words)]
    return [s for s in listed if re.search(rf"\b{re.escape(name)}\b", s.text, re.I)][:1] if listed else prose[:1]


def _around(prose: list, at: int, subject: set[str]) -> list:
    """The sentence at `at` with the one it leans on and the one that leans on it: "Priya signs it off" is nothing without
    the sentence that says what."""
    if not at and subject & set(composer._words((re.match(r"[^:.]{2,40}(?=:\s)", prose[0].text) or [""])[0])):  # noqa: SLF001
        return prose[:OPENS]  # "Japan trip: Tokyo 4 nights. Flights booked for 10 March." is all of the trip
    before = prose[at - 1:at] if at and _LEANS.search(prose[at].text) else []
    after = [s for s in prose[at + 1:at + 2] if _PRONOUN.match(s.text) or _LEANS.search(s.text) or subject & set(s.words)]
    return [*before, prose[at], *after]


def _parts(view, name: str, subject: set[str], say) -> list[_Part]:  # noqa: ANN001
    """What a note says of the subject: all a note named for it opens on, else the sentence that names it and one after it
    that goes on about the same thing."""
    prose = [s for s in view.sentences if s.kind == "prose" and len(s.text.split()) > 1]
    if _titled(view, subject):
        return _named_for(view, prose, name, subject, say) if prose else _its_list(view)
    at = next((i for i, s in enumerate(prose) if subject & set(s.words)), None)
    if at is None:
        return [_part(view, s, name, say) for s in _filed_under(view, prose, name, subject)]
    return [_part(view, s, name, say) for s in _around(prose, at, subject)]


def _themes(parts: list[_Part], subject: set[str]) -> None:
    """Give each part the things it shares with another note's."""
    said = [frozenset(w for w in p.source.words if len(w) > 2 and w not in subject and w not in _NO_THEME) for p in parts]
    notes = Counter(w for note in {id(p.view) for p in parts} for w in set().union(*(s for s, p in zip(said, parts, strict=True) if id(p.view) == note)))
    for part, words in zip(parts, said, strict=True):
        part.themes = frozenset(w for w in words if notes[w] > 1)


def _grouped(notes: list[list[_Part]]) -> list[list[_Part]]:
    """The notes as paragraphs: the note that says what the subject is, those that share a theme together, then the ones
    that share none, facts before acts."""
    groups: list[list[_Part]] = []
    alone: list[list[_Part]] = []
    left = list(notes)
    while left:
        group = left.pop(0)
        for other in list(left):
            if len(group) < TOGETHER and frozenset().union(*(p.themes for p in group)) & frozenset().union(*(p.themes for p in other)):
                group = [*group, *other]
                left.remove(other)
        #: What is to do about a thing comes after what is known of it.
        first = {id(p.view): p.kind for p in reversed(group)}
        group.sort(key=lambda p: first[id(p.view)] == "todo")
        (groups if any(p.view is not group[0].view for p in group) else alone).append(group)
    about = notes[0][0].view
    alone.sort(key=lambda g: (g[0].view is not about, ("fact", "act", "kept", "todo").index(g[0].kind)))
    flat = [p for g in alone for p in g]
    rest = [flat[i:i + TOGETHER] for i in range(0, len(flat), TOGETHER)]
    lead = 1 if rest and rest[0][0].view is about else 0
    return [*rest[:lead], *groups, *rest[lead:]]


def _opens_on(text: str, name: str) -> str:
    """What `text` says of `name` when it opens on it with a verb of its own ("Priya leads X" gives "leads X")."""
    m = re.match(rf"(?:the |my |your )?{re.escape(name)}\s+(?P<does>[a-z]+)\b", text, re.I) if name else None
    return text[m.start("does"):] if m and m["does"] in _DOES else ""


def _sentences(group: list[_Part], name: str) -> list[tuple[str, list[tuple[_Part, str]]]]:
    """The group's sentences, each with its parts and the words of it each part is cited by."""
    out: list[tuple[str, list[tuple[_Part, str]]]] = []
    run: list[tuple[_Part, str]] = []

    def close() -> None:
        if run:
            first = run[0][1]
            said = realise.listed([w for _p, w in run]) if len(run) > 1 else first
            out.append((f"to do: {said}" if run[0][0].kind == "todo" else said, list(run)))
            run.clear()

    for part in group:
        if part.kind == "todo" or run and run[0][0].kind == "todo":
            if not run or run[0][0].kind != part.kind:
                close()
            if part.kind == "todo":
                run.append((part, part.text))
                continue
        rest = _opens_on(part.text, name) if part.kind == "fact" else ""
        simple = rest and not re.search(r"[,;:“]| and ", rest)
        if run and simple and sum(len(w.split()) for _p, w in run) + len(rest.split()) <= _JOINED_WORDS:
            run.append((part, rest))
            continue
        close()
        run.append((part, part.text))
        if not simple:
            close()
    close()
    return out


def _said_once(notes: list[list[_Part]]) -> tuple[list[list[_Part]], dict[int, list[_Part]]]:
    """The notes with what two of them say told by the first, and the repeats by the part that tells them, cited to both."""
    once: dict[tuple, _Part] = {}
    repeats: dict[int, list[_Part]] = {}
    for part in (p for note in notes for p in note):
        first = once.setdefault(_told(part.text), part)
        if first is not part:
            repeats.setdefault(id(first), []).append(part)
    return [kept for note in notes if (kept := [p for p in note if once[_told(p.text)] is p])], repeats


def _paragraph(group: list[_Part], name: str, repeats: dict[int, list[_Part]]) -> tuple[list[str], list[dict]]:
    """A theme's sentences as they are read, and the row each part is cited by."""
    text: list[str] = []
    rows: list[dict] = []
    for sentence, parts in _sentences(group, name):
        sentence = sentence if parts[0][0].kind == "kept" else sentence[:1].upper() + sentence[1:]
        text.append(sentence + ("" if sentence.endswith(("!", "?")) else "."))
        for part, words in parts:
            cited = sentence if len(parts) == 1 or words == parts[0][1] and sentence.startswith(words) else words
            rows += [composer_story._row(composer_story.Unit(p.view, p.text, p.source), cited) for p in (part, *repeats.get(id(part), ()))]  # noqa: SLF001
    return text, rows


#: What is told by its words. A board or map holds labels, which say nothing in a sentence: it is named.
_TOLD = ("note", "reminder", "document")


def _told_of(members: list, name: str, subject: set[str], say) -> list[list[_Part]]:  # noqa: ANN001
    """What each note and document says of the subject; a reminder is one more thing to know, said after them."""
    told = sorted((v for v in members if kind_of(v) in _TOLD and not _bare(v)), key=lambda v: kind_of(v) == "reminder")
    return [found for v in told if (found := _parts(v, name, subject, say))]


def _named(members: list) -> tuple[list[str], list[dict]]:
    """The documents, boards and files by name and by what they are, so each can be opened: "There is also the board X and
    the document Y.": the line a board with nothing on it says so in (`chat_items`)."""
    others = [v for v in members if kind_of(v) not in ("note", "reminder")]
    if not others:
        return [], []
    called = [(v, v.title or "Untitled") for v in others]
    items = realise.join_items([f"the {composer_holding.NOUN.get(kind_of(v), kind_of(v))} {linked(v, title)}" for v, title in called])
    rows = [{"sentence": title, "note_id": v.note.get("source_id", v.id), "source": title, "score": 1.0, "digest": True, "kind": kind_of(v)}
            for v, title in called]
    return [f"There is also {items}."], rows


def piece(members: list, name: str, say) -> tuple[list[str], list[str], list[dict]] | None:  # noqa: ANN001
    """`(paragraphs, the ones a press away, the grounding rows)`, or None when the notes say too little for one."""
    subject = subject_words(name)
    notes = _told_of(members, name, subject, say) if any(kind_of(v) == "note" for v in members) else []
    if len(notes) < 2:
        return None
    notes, repeats = _said_once(notes)
    _themes([p for note in notes for p in note], subject)
    shown: list[str] = []
    more: list[str] = []
    rows: list[dict] = []
    for group in _grouped(notes):
        text, cited = _paragraph(group, name, repeats)
        rows += cited
        if not shown or len(" ".join([*shown, *text]).split()) <= WORDS:
            shown.append(" ".join(text))
            continue
        for sentence in text:  # "Show four more" counts facts, and "She likes chocolate" stays with who she is
            if _PRONOUN.match(sentence) and sentence is not text[0]:
                more[-1] += f" {sentence}"
            else:
                more.append(sentence)
    named, cited = _named(members)
    #: One sentence behind a button is no saving.
    shown, more = ([*shown, *more], []) if len(more) == 1 else (shown, more)
    return [*shown, *named], more, [*rows, *cited]


def subject_words(topic: str) -> set[str]:
    return set(composer._words(topic))  # noqa: SLF001
