"""Note gists: the numbered, headed and scheduled sections a one-note answer is boiled down to (split out of composer_digest_lines, L-world-class-914)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import NamedTuple

from tessellate.ai import (
    composer,
    composer_brief,
    composer_casing,
    composer_jokes,
    composer_read,
    realise,
)
from tessellate.ai.composer_digest_sentences import (
    _NAMES,
    _PREFIX,
    _SUBJECT_STEMS,
    _TIME_LABEL,
    _WORK,
    PHRASES,
    Fact,
    _fragment,
    _note_called,
    _your_note,
)
from tessellate.ai.composer_digest_tense import (  # noqa: F401  (re-exported: callers and tests read them here)
    _FINITE,
    _pick,
)
from tessellate.ai.composer_digest_words import _verb_led
from tessellate.ai.composer_jokes import context_note as _context_note
from tessellate.core.lazyre import lazy_compile


class _Split(NamedTuple):
    label: str
    body: str
    #: The label is the sentence's own (a heading or a time), not inferred.
    own: bool
    #: A "Heading: ..." was matched, even one too long to be a label.
    headed: bool
    #: The label is a heading, which a note's first sentence hands the note.
    titled: bool = False


#: "It's in four phases: the Opener, ..." is a sentence leading into its
#: list, not a heading: never "Your It's in four phases note" (INBOX 1420).
#: "Changed my mind: we use Postgres" is a clause too, never a "**Changed my mind:**" label (L-chat-485).
_CLAUSE_HEAD = lazy_compile(r"(?:it|this|that|there|they|we|i|he|she|you)(?:'s|'re|'m|’s| is| are| was| were| has| have| had)\b|changed (?:my|our) mind\b", re.I)


def _split_label(text: str) -> _Split:
    """A sentence's own heading ("Study plan: ...") and the rest. "Watched
    Dune Part Two: 7 out of 10" names what was done, not a heading: the
    sentence stays whole ("you watched Dune Part Two")."""
    head = _PREFIX.match(text)
    if head and (_WORK.match(head.group(1)) or _CLAUSE_HEAD.match(head.group(1))):
        head = None
    if head and len(head.group(1).split()) <= 5:
        return _Split(head.group(1).strip(), head.group(2), True, True, True)
    timed = _TIME_LABEL.match(text)
    if timed:
        return _Split(timed.group(1)[:1].upper() + timed.group(1)[1:], timed.group(2), True, bool(head))
    return _Split("", text, False, bool(head))


#: A note's shorthand opening on a past verb ("trimmed your first bowl"), which
#: a date in front needs a subject for.
_VERB_FIRST = lazy_compile(r"^(?!(?:\w*eed|\w{0,3}ed)\b)[a-z]{3,}ed\b")


def _own_subject(body: str) -> str:
    return "you " + body if _VERB_FIRST.match(body) else body


#: **A note in an overview is its gist** (INBOX 1301 D5, the owner: "the
#: responses for how they are written, how they sound, how they are
#: formatted ... are very poor"). A long guide was said as every sentence,
#: list item and quoted example it holds, glued with ";" ("not cheesy:;",
#: "Follow- Up Questions:;", '"..."; "..."'), then its "Phase 1: ..." lines as
#: notes of their own. A note is now at most two sentences: what it is, then
#: its shape (its sections) or what is left to do on it, or a second line.
#: Quoted examples are the note's material, never the person's facts.
_QUOTED = re.compile(r'^["\u201c\u2018\']')


_NUMBERED = lazy_compile(r"^(.*?\S)\s+(\d{1,2})$")


#: A body that opens on an instruction ("Count to two before answering"):
#: the person's advice to themselves, said as theirs.
_ADVICE = lazy_compile(
    r"^(?:invite|count|find|listen|stop|start|try|keep|remember to|focus|message|suggest|take|say|be|don't|do not|use|make|"
    r"give|practise|practice|slow down|breathe|smile|wait|ask|call|email|text|book|buy|order|check|pay|send|bring|look up|"
    r"go|get|sort|plan|write|read|watch|finish)\b",
    re.I,
)


GIST_ITEMS = 3


def _part_name(text: str) -> str:
    """"The Opener (Ice Breakers)" as "the Opener": a section's name in a list."""
    name = re.sub(r"\s*\([^)]*\)", "", text).strip().rstrip(".:")
    return re.sub(r"^The\b", "the", name)


def _parts_said(names: list[str], kind: str) -> str:
    count = realise.count_word(len(names))
    said = realise.join_items(names) if len(names) <= 6 else f"{names[0]} to {names[-1]}"
    if kind:
        return PHRASES["in_parts"].format(count=count, kind=realise.plural_of(kind.lower()), names=said)
    return PHRASES["has_parts"].format(count=count, names=said)


def _numbered_sections(own: list[Fact]) -> tuple[list[Fact], str]:
    """"Phase 1: The Opener", "Phase 2: ...": the heads and the shape, when
    two or more numbers of one kind head the note's sentences. "Psych
    lecture 1: ..." said twice is one lecture's note, not a note in sections."""
    numbered = [(f, m) for f in own if f.heading and f.label and (m := _NUMBERED.match(f.label))]
    kinds = Counter(m.group(1).lower() for m in {m.group(0).lower(): m for _, m in numbered}.values())
    if not kinds or kinds.most_common(1)[0][1] < 2:
        return [], ""
    kind = kinds.most_common(1)[0][0]
    heads = [f for f, m in numbered if m.group(1).lower() == kind]
    return heads, _parts_said([_part_name(f.body) for f in heads], kind)


def _heading_sections(view: composer.NoteView) -> str:
    """The shape of a note in markdown sections, two or more, or ""."""
    content = str(view.note.get("content") or "")
    _, start = composer_read._title(content)
    heads = [h for line in content[start:].splitlines() if (h := composer_read._heading_text(line)) is not None]
    if len(heads) < 2:
        return ""
    labelled = [_split_label(h) for h in heads]
    named = [_NUMBERED.match(x.label) for x in labelled if x.own]
    if len(named) == len(heads) and all(named) and len({m.group(1).lower() for m in named}) == 1:
        return _parts_said([_part_name(x.body) for x in labelled], named[0].group(1))
    return _parts_said([_part_name(h) for h in heads], "")


def _sections(view: composer.NoteView, own: list[Fact]) -> tuple[list[Fact], str]:
    """A note's sections, as the facts that name them and its shape said
    ("it's in four phases: the Opener, ..."), or ([], "") when it has none."""
    heads, shape = _numbered_sections(own)
    return (heads, shape) if shape else ([], _heading_sections(view))


def _sub_head(body: str) -> bool:
    """"Follow- Up Questions:", "Ideas:": a list's own heading, not a fact."""
    return body.rstrip().endswith(":") and len(body.split()) <= 4


def _named_as(view: composer.NoteView, body: str) -> str:
    """"A step by step way to ..." under the title "Complete Social Skills
    Guide" is what the note is: "you saved your Complete Social Skills
    Guide, a step by step way to ..."."""
    title = (view.title or "").strip()
    if not view.titled or not title or len(title.split()) > 6 or re.match(r"(?:the|a|an|my|your)\b", title, re.I):
        return body
    if not re.match(r"(?:a|an)\s", body, re.I):
        return body
    if _FINITE.search(body):
        #: "A sourdough starter is flour and water ...": a sentence, not what
        #: the note is; the note is named, then its words (C2).
        return f"{_note_called(title)} says {_fragment(body, _NAMES.get())}"
    return f"you saved your {title}, {body[0].lower() + body[1:]}"


def _list_item(text: str) -> str:
    """An item of a list keeps the capitals of a title ("A Pattern Language"); an errand loses its first ("call Sam")."""
    return text if composer_casing.title_cased(text) and not _VERB_FIRST.match(text[:1].lower() + text[1:]) else _fragment(text, _NAMES.get())


def _listed(facts: list[Fact]) -> str:
    #: "and one more" names nothing; a single item left over is said (R3-13).
    shown = facts[:GIST_ITEMS + 1] if len(facts) == GIST_ITEMS + 1 else facts[:GIST_ITEMS]
    items = [_list_item(_plain_item(f.body)) for f in shown]
    if len(facts) > len(shown):
        items.append(f"{realise.count_word(len(facts) - len(shown))} more")
    #: Items with their own "and" or comma, run together, read as one (the owner, 2026-12-13): semicolons part them.
    if len(items) > 1 and any("," in i or " and " in i for i in items):
        return "; ".join(items[:-1]) + "; and " + items[-1]
    return realise.join_items(items)


def _plain_item(body: str) -> str:
    """An item by its first clause, a bracketed aside left out: "Drag a PDF onto the window; the import toast
    says it was filed" is "Drag a PDF onto the window" (the owner, 2026-12-13). The person's words, fewer."""
    first = re.sub(r"\s*\([^()]*\)", "", body).split(";")[0].strip().rstrip(".")
    return first or body.rstrip(".")


@dataclass
class _Sorted:
    """A note's facts by what they are, for its gist."""

    plain: list[Fact] = field(default_factory=list)
    tasks: list[Fact] = field(default_factory=list)
    items: list[Fact] = field(default_factory=list)
    labelled: int = 0


def _sorted(own: list[Fact], heads: list[Fact]) -> _Sorted:
    out = _Sorted()
    for f in own:
        if f in heads or _QUOTED.match(f.body) or _sub_head(f.body):
            continue
        if f.sentence.kind == "task":
            if not f.sentence.done:
                out.tasks.append(f)
        elif f.sentence.kind == "item":
            out.items.append(f)
        elif f.label:
            out.labelled += 1
        else:
            out.plain.append(f)
    _subject_sentence_first(out, own)
    return out


def _subject_sentence_first(out: _Sorted, own: list[Fact]) -> None:
    """A note that holds the subject in one sentence is told by that sentence, not by its first ("Skipped meditation", R9-2)."""
    stems = _SUBJECT_STEMS.get()
    held = [f for f in out.plain if any(composer._holds(st, set(f.sentence.words)) for st in stems)]
    if held and not any(composer._holds(st, own[0].view.title_words | own[0].view.filed_words) for st in stems if own):
        out.plain = held + [f for f in out.plain if f not in held]


def _on_subject(view: composer.NoteView, text: str) -> bool:
    """Whether `text`, an item of `view`, is about what the question asked:
    its note is named for the subject, or it says a word of it. With no
    subject (an overview of a category) everything is."""
    stems = _SUBJECT_STEMS.get()
    #: A note filed under the subject ("Social connections") is on it whole.
    if not stems or any(composer._holds(st, view.title_words | view.filed_words) for st in stems):
        return True
    return bool(stems & {composer._stem(w) for w in re.findall(r"[A-Za-z]{3,}", text)})


def _first_said(view: composer.NoteView, body: str, guide: bool) -> str:
    """The first sentence: what the note is, or the person's own plan."""
    named = _named_as(view, body)
    if named is body and not guide and _ADVICE.match(named) and _verb_led(named):
        #: A verb after "to" is lower case, whatever else in the notes opens on the same word ("The Book of Disquiet").
        return f"{_pick('meant', view.id)} {named[:1].lower()}{named[1:]}"
    return named


def _second_said(view: composer.NoteView, chosen: list[Fact], said: dict[int, str], keep: set[int], guide: bool) -> None:
    """The second sentence against the first: advice to themselves after
    "you ..." ("you interrupt when you're nervous" then "Count to two")
    rides on it; a leading "We" after "you met Daniel" is "You"."""
    a, b = id(chosen[0]), id(chosen[1])
    if not guide and _ADVICE.match(said[b]) and _verb_led(said[b]) and re.match(r"you\b", said[a]):
        said[a] += f", and {_pick('told_self', view.id)} {_fragment(said[b], _NAMES.get())}"
        keep.discard(b)
    elif re.match(r"we\s", said[b], re.I):
        said[b] = "you" + said[b][2:]
    elif _VERB_FIRST.match(said[b][:1].lower() + said[b][1:]):
        #: "Finished your final assignment" after "you put down that uni is
        #: done" has no one doing it (INBOX 1665 g).
        said[b] = _own_subject(said[b][:1].lower() + said[b][1:])


def _list_gist(view: composer.NoteView, items: list[Fact]) -> list[Fact]:
    name = _your_note(view)
    name = name[:1].upper() + name[1:]
    if len(items) == 1:
        #: One item is no list: said as the line it is.
        return items
    if all(f.body.rstrip().endswith("?") for f in items):
        #: "a list: how did that go?, what happened next? And ..." (1420).
        asked = [Fact(f.view, f.sentence, f.label, f.body.rstrip().rstrip("?")) for f in items]
        return [Fact(view, items[0].sentence, "", PHRASES["a_list_asked"].format(name=name, count=realise.count_word(len(items)), items=_listed(asked)))]
    if _context_note(view) or composer_jokes.whole_sentences([f.body for f in items]):
        #: Quoted as written, never run into "and what do you call a fake noodle" (L-chat-19).
        quoted = composer_jokes.quoted_listed([f.body for f in items], GIST_ITEMS)
        return [Fact(view, items[0].sentence, "", PHRASES["a_list"].format(name=name, count=realise.count_word(len(items)), items=quoted))]
    return [Fact(view, items[0].sentence, "", PHRASES["a_list"].format(name=name, count=realise.count_word(len(items)), items=_listed(items)))]


def _gist_tail(view: composer.NoteView, own: list[Fact], heads: list[Fact], shape: str, sort: _Sorted, chosen: list[Fact], material: bool) -> list[Fact]:
    """The note's closing sentence: its shape, its open tasks, or its list."""
    if not own:
        return []
    if shape:
        return [Fact(view, (heads or sort.tasks or sort.items or own)[0].sentence, "", shape)]
    tasks = [f for f in sort.tasks if _on_subject(view, f.body)]
    if tasks:
        key = "still_list" if all(_verb_led(f.body) for f in tasks) else "still_open"
        said = PHRASES[key].format(items=_listed(tasks), name=_your_note(view))
        return [Fact(view, tasks[0].sentence, "", said, tasks[0].action)]
    if sort.items and not chosen and not sort.labelled and not material:
        return _list_gist(view, sort.items)
    return []


def _gist_kept(own: list[Fact], heads: list[Fact], said: dict[int, str], keep: set[int]) -> list[Fact]:
    """The facts said, in the note's order, each in its new words."""
    return [
        Fact(f.view, f.sentence, f.label, said.get(id(f), f.body), f.action, f.heading)
        for f in own
        if id(f) in keep or (f.label and f.sentence.kind == "prose" and f not in heads and not _QUOTED.match(f.body))
    ]


def _title_said(view: composer.NoteView, body: str) -> str:
    """A note's title said as what was saved (INBOX 1310: "by 27 July,
    **Gym Routine Overview**. Go to the gym" dropped it in as a fragment)."""
    title = (view.title or "").strip()
    if view.titled and body == title and not re.match(r"(?:the|a|an|my|your)\b", title, re.I):
        return f"you saved your {title}"
    return body


_TRAINING = lazy_compile(r"^(?:push|pull|legs?|upper|lower|chest|back|arms?|shoulders|cardio|core|full body)\b", re.I)


_REST = lazy_compile(r"^rest(?: days?)?$", re.I)


_DAY_LINE = lazy_compile(r"^\s*(?:[-*]\s*)?([A-Za-z][\w ]{0,20}?)\s*:\s*(\S.*)$")


def _split_days(content: str) -> tuple[dict[str, list[str]], bool]:
    """A note's training days in the order written, each day's items once,
    and whether it has rest days. Read from the lines, not the sentences: a
    two-word line ("Rest Day", "Pull: deadlifts") is no sentence."""
    items: dict[str, list[str]] = {}
    rest = False
    for line in content.splitlines():
        line = line.strip().rstrip(".")
        day = _DAY_LINE.match(line)
        if day and _TRAINING.match(day.group(1)):
            held = items.setdefault(day.group(1).strip(), [])
            held += [p.strip() for p in re.split(r",(?!\d)\s*(?:and\s+)?|\s+and\s+", day.group(2)) if p.strip() and p.strip() not in held]
        rest = rest or bool(_REST.match(line))
    return items, rest


def _split_shape(view: composer.NoteView, own: list[Fact], days: list[str], rest: bool) -> tuple[str, Fact | None]:
    title = (view.title or "").strip()
    head = next((f for f in own if f.body.strip() == title), None)
    shape = f"a {', '.join(days)} split" + (" with rest days" if rest else "")
    #: A first line the note's own name (INBOX 1515's one title reader) is
    #: not among the body's facts, so the name does not need its fact.
    if title and not re.match(r"(?:the|a|an|my|your)\b", title, re.I) and (head or view.titled):
        return f"you saved your {title}, {shape}", head
    return f"you saved {shape}", head


def _schedule(view: composer.NoteView, own: list[Fact]) -> list[Fact]:
    """A training split said as its shape, each day once (INBOX 1310: "has
    Pull, Push, Legs, Rest Day, Pull, Push and Rest Day"): "you saved your
    Gym Routine Overview, a Pull, Push, Legs split with rest days. Pull days
    have rows and pull-ups; ...". [] for a note that is not one."""
    held = [f for f in own if f.label and _TRAINING.match(f.label)]
    items, rest = _split_days(str(view.note.get("content") or ""))
    if not held or len(items) < 2 or sum(map(len, items.values())) < 3:
        return []
    first, head = _split_shape(view, own, list(items), rest)
    detail = "; ".join(f"{'leg' if d.lower() == 'legs' else d.lower()} days have {realise.join_items(items[d])}" for d in items)
    return [Fact(view, (head or held[0]).sentence, "", first), Fact(view, held[0].sentence, "", detail[:1].upper() + detail[1:])]


def _chosen_facts(chosen: list[Fact]) -> tuple[list[Fact], bool]:
    """A long note is told by its gist: its first sentence, briefly (INBOX 1665 c).
    A picture's caption is another thing the note holds, not a second sentence."""
    long_note = sum(len(f.body.split()) for f in chosen) > composer_brief.BRIEF_WORDS
    if len(chosen) == 2 and long_note and all(getattr(f.sentence, "kind", "prose") == "prose" for f in chosen):
        chosen = chosen[:1]
    return chosen, long_note


def _gist(view: composer.NoteView, own: list[Fact]) -> list[Fact]:
    """One note's facts cut to its gist (see `_QUOTED`), in the note's order:
    labelled facts (its own headings, a to-do, a picture) as they were; the
    rest at most two sentences, its sections or its open tasks the second."""
    planned = _schedule(view, own)
    if planned:
        return planned
    heads, shape = _sections(view, own)
    material = any(_QUOTED.match(f.body) for f in own)
    sort = _sorted(own, heads)
    guide = bool(shape) or material
    chosen, long_note = _chosen_facts(sort.plain[: 1 if (shape or sort.tasks) else 2])
    keep = {id(f) for f in chosen}
    said = {id(f): composer_brief.brief(_title_said(view, f.body.rstrip(":").strip()), squeeze=long_note) for f in chosen}
    if chosen and not sort.labelled:
        said[id(chosen[0])] = _first_said(view, said[id(chosen[0])], guide)
    if len(chosen) == 2:
        _second_said(view, chosen, said, keep, guide)
    return _gist_kept(own, heads, said, keep) + _gist_tail(view, own, heads, shape, sort, chosen, material)


#: The fewest words that say something of a note without a verb.
_FILES_IT = 5
#: A word that can be a sentence's verb ("Marta paints", "Sam resigned"): when in doubt the sentence counts.
_COULD_SAY = lazy_compile(r"\b(?:am|have|had|\w+(?:ed|s|re))\b", re.I)


def says_more_than_its_subject(held: list[Fact]) -> bool:
    """Whether the sentences that hold the subject say something: "Portugal rail site" and "Portugal day two maybe"
    after "Book the Alfa Pendular from Lisbon to Porto" only file their notes (audit b1, 2026-12-22)."""
    return any(f.label or f.sentence.kind != "prose" or len(f.sentence.text.split()) >= _FILES_IT or _verb_led(f.sentence.text) or _COULD_SAY.search(f.sentence.text) for f in held)


def _gists(members: list, facts: list[Fact]) -> list[Fact]:  # noqa: ANN001
    by_note: dict[int, list[Fact]] = {}
    for f in facts:
        by_note.setdefault(f.view.id, []).append(f)
    out: list[Fact] = []
    for view in members:
        out += _gist(view, by_note.get(view.id, []))
    return out


#: An overview, a likes ask, or "what is on my shopping list" (L-chat-658): the list itself is asked for.
_ITS_ITEMS = lazy_compile(r"^\W*what(?:'s| is| are)? (?:on|in) (?:my|the|our) ", re.I)


def asks_its_items(kind: str, question: str) -> bool:
    return kind in ("overview", "likes") or bool(_ITS_ITEMS.match(question or ""))


def a_list(view, facts: list[Fact]) -> list[Fact]:  # noqa: ANN001
    """A note that is a list, said as its count and first items in plain words, never quoted whole with an
    "Also:" run under it (the owner, 2026-12-13: a checklist "was a little hard to read")."""
    items = [f for f in facts if f.view is view and f.sentence.kind in ("item", "task")]
    prose = [s for s in view.sentences if s.kind not in ("item", "task", "title", "heading")]
    return _list_gist(view, items) if len(items) >= 4 and len(prose) <= 1 else []


def of_the_subject(held: list[Fact], subject: set[str]) -> list[Fact]:
    """The facts that mention the subject; the others where those say no more than its name, or there are none."""
    said = [f for f in held if any(composer._holds(st, set(f.sentence.words)) for st in subject)]
    if not said or says_more_than_its_subject(said):
        return said or held
    return [f for f in held if f not in said] or held
