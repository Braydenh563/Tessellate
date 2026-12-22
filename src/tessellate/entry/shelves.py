"""Categories proposed for the unfiled pile, by rules, with no AI.

Filing without a model learns from the notes already filed (`ai/lexical_filing`),
so a new notebook has nothing to learn from: every note stays in Uncategorised
and the review says "file it by hand", once per note. This reads the whole pile
at once and offers the categories it would make, each with its notes. The person
renames, unticks and applies; one Undo puts everything back. After that the
ordinary filer has examples and files new notes itself.

Four passes, each explained on the note it places:

1. a category the notebook already has, when the filer's words point to it;
2. a subject from the taxonomy pack (`ai/taxonomy.strong_topics`), grouped under
   a plain name, plus family words;
3. a two-word phrase three notes share ("booking flow"), for projects the pack
   has no subject for;
4. one telling word shared with notes already grouped, and with no other group.

A note on a sensitive subject is listed but never ticked (WORLD_CLASS 23,
decision 6).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from sqlalchemy import select

from tessellate.ai import lexical_filing, taxonomy
from tessellate.core import events
from tessellate.core.database import Category, Entry
from tessellate.entry import manager, manager_categories, manager_text, tidy

#: The newest unfiled notes read; past this a second run takes the rest.
MAX_NOTES = 1500
#: A group smaller than this is left out: one note is not a category.
MIN_GROUP = 2
#: A shared two-word phrase makes its own group from this many notes.
MIN_PHRASE_NOTES = 3
#: A shared word joins notes to a group only when this few notes say it: a word
#: half the pile says tells nothing.
MIN_WORD_NOTES, MAX_WORD_NOTES = 2, 8
MAX_GROUPS = 12

#: Plain names for the pack's subjects, so a first category reads as a word a
#: person would have typed. A subject not named here keeps its own, or its
#: parent's from `_PARENTS`.
_NAMES = {
    "Health": "Health & fitness", "Fitness": "Health & fitness", "Mental Health": "Health & fitness",
    "Nutrition": "Health & fitness", "Sleep": "Health & fitness", "Mindfulness": "Health & fitness",
    "Cooking": "Food & cooking",
    "Business": "Work", "Career": "Work", "Marketing": "Work", "Product Management": "Work",
    "Finance": "Money", "Investing": "Money", "Tax & Administration": "Money", "Household Budgeting": "Money",
    "Relationships": "Family & friends",
    "Travel": "Travel", "Transport": "Car & transport",
    "Literature": "Books", "Writing": "Writing",
    "Home": "Home", "Errands": "Errands", "Shopping": "Shopping",
    "Events": "Events", "Entertainment": "Films & TV",
    "Education": "Study", "Learning": "Study",
    "Design": "Design",
}
_PARENTS = {
    "Health & Wellbeing": "Health & fitness", "Health & Support": "Health & fitness",
    "Food": "Food & cooking", "Work": "Work", "Workplaces": "Work", "Jobs": "Work",
    "Money": "Money", "Families & Care": "Family & friends", "Housing": "Home",
    "Technology": "Tech", "Events": "Events", "Destinations": "Travel",
}
#: Words that put a note with family though the pack counts them as weak.
_FAMILY = re.compile(r"\b(?:mum|mom|mother|dad|father|nan|gran|grandma|grandpa|grandad|sister|brother)(?:'s)?\b", re.I)
#: Words every notebook says, which join nothing.
_PLAIN = frozenset("""
today tomorrow yesterday tonight week weekend month year day time morning evening night afternoon
next last first second third one two three four five better good bad new old big small much more
need needs want wants make makes made get gets got take takes took give gives keep keeps try tries
ask asks call back done still again really thing things way lot bit start end finish finished
idea note notes list sort plan plans think thought feeling felt say says said
monday tuesday wednesday thursday friday saturday sunday january february march april may june july
august september october november december
""".split())
_WORD = re.compile(r"[A-Za-z][A-Za-z']+")


def _label(topic: str) -> str:
    return _NAMES.get(topic) or _PARENTS.get(taxonomy.parent_of(topic) or "") or topic


def _sensitive(topic: str) -> bool:
    return topic in taxonomy.sensitive_topics()


def _words(text: str) -> set[str]:
    return {w for w in lexical_filing.tokens(lexical_filing.clean(text)) if len(w) >= 3 and w not in _PLAIN and not w.isdigit()}


def _phrases(text: str) -> set[str]:
    """Two telling words side by side, lower case, within one sentence."""
    found = set()
    for sentence in re.split(r"[.!?:;,\n()\[\]]+", lexical_filing.clean(text)):
        run = [w.lower() for w in _WORD.findall(sentence)]
        for left, right in zip(run, run[1:]):
            if all(len(w) >= 3 and w not in _PLAIN and lexical_filing.tokens(w) for w in (left, right)):
                found.add(f"{left} {right}")
    return found


class _Group:
    def __init__(self, name: str) -> None:
        self.name = name
        self.existing = False
        self.sensitive: set[int] = set()  # note ids left for the person to tick
        self.notes: dict[int, str] = {}  # note id -> why it is here


def _unfiled(session) -> list[tuple[Entry, str]]:  # noqa: ANN001
    entries = tidy._live_entries(session)
    names = manager.bulk_category_names(session, entries)
    pile = [e for e in entries if names.get(e.category_id, manager.UNCATEGORISED) == manager.UNCATEGORISED]
    pile.sort(key=lambda e: (e.created_at, e.id), reverse=True)
    return [(e, manager_text.readable_content(e) or "") for e in pile[:MAX_NOTES]]


def _group(groups: dict[str, _Group], name: str) -> _Group:
    key = name.casefold()
    if key not in groups:
        groups[key] = _Group(name)
    return groups[key]


#: What a note needs before it is proposed for a category already there.
_EXISTING_EVIDENCE = 2


def _existing(session, entry, text: str, held: dict[str, str]):  # noqa: ANN001, ANN202
    """(category, why, sensitive) from the notes already filed, or None."""
    if not held:
        return None
    decision = lexical_filing.decide(session, text, exclude_entry_id=entry.id)
    best = decision.filed or (decision.ranked[0] if decision.held and decision.ranked else None)
    #: Two reasons, not one: a single shared word ("instead", "test") is how a
    #: freshly made category collects strangers in bulk.
    if best is None or best.evidence < _EXISTING_EVIDENCE or best.name.casefold() not in held:
        return None
    return held[best.name.casefold()], best.why, decision.held


def _subject(text: str):  # noqa: ANN202
    """(name, why, sensitive) from the pack's subjects or a family word, or None."""
    topics = [t for t in taxonomy.strong_topics(text) if t not in taxonomy.functional_categories()]
    if topics:
        topic = topics[0]
        said = taxonomy.topic_hits(text).get(topic) or []
        why = f"Mentions {_quoted(said)}" if said else f"Reads as {topic.lower()}"
        return _label(topic), why, _sensitive(topic)
    family = _FAMILY.search(text)
    if family:
        return "Family & friends", f"Mentions “{family.group(0).lower()}”", False
    return None


def _by_subject(session, pile, groups: dict[str, _Group], held: dict[str, str]) -> dict[int, str]:  # noqa: ANN001
    """Passes 1 and 2: note id -> group key."""
    placed: dict[int, str] = {}
    for entry, text in pile:
        found = _existing(session, entry, text, held) or _subject(text)
        if found is None:
            continue
        name, why, sensitive = found
        #: A category the person already has under that name takes the notes.
        name = held.get(name.casefold(), name)
        group = _group(groups, name)
        group.existing = name.casefold() in held
        if sensitive:
            group.sensitive.add(entry.id)
        group.notes[entry.id] = why
        placed[entry.id] = name.casefold()
    return placed


def _quoted(words: list[str]) -> str:
    return " and ".join(f"“{w}”" for w in list(dict.fromkeys(words))[:2])


def _by_phrase(pile, groups: dict[str, _Group], placed: dict[int, str]) -> None:
    """Pass 3. A phrase whose notes mostly sit in one group already adds the
    rest to it; a phrase of its own makes a group. A note alone in its subject
    is still free here: a project is more telling than one stray subject
    ("Booking flow usability test" is not Design)."""
    alone = _alone(groups)
    where: dict[str, list[int]] = defaultdict(list)
    for entry, text in pile:
        for phrase in _phrases(text):
            where[phrase].append(entry.id)
    for phrase, ids in sorted(where.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(ids) < MIN_PHRASE_NOTES:
            continue
        free = [i for i in ids if i not in placed or i in alone]
        key = _phrase_home(groups, placed, alone, phrase, ids, free)
        if key is None:
            continue
        for note_id in free:
            why = f"Says “{phrase}”, like {len(ids) - 1} other{'s' if len(ids) > 2 else ''}"
            _move(groups, placed, note_id, key, why)
            alone.discard(note_id)


def _phrase_home(groups, placed, alone, phrase: str, ids: list[int], free: list[int]) -> str | None:  # noqa: ANN001, PLR0913
    """The group a phrase's free notes join: the one most of its notes are in,
    else a new one when enough of them are free."""
    homes = Counter(placed[i] for i in ids if i in placed and i not in alone)
    if homes and homes.most_common(1)[0][1] * 2 >= len(ids):
        return homes.most_common(1)[0][0]
    if len(free) < MIN_PHRASE_NOTES:
        return None
    _group(groups, phrase.capitalize())
    return phrase.casefold()


def _alone(groups: dict[str, _Group]) -> set[int]:
    """The notes whose group is theirs only: a subject one note has is no
    category yet, so a phrase or a word may still place that note elsewhere."""
    return {
        note_id
        for group in groups.values()
        if not group.existing and len(group.notes) < MIN_GROUP
        for note_id in group.notes
    }


def _move(groups: dict[str, _Group], placed: dict[int, str], note_id: int, key: str, why: str) -> None:
    before = placed.get(note_id)
    if before is not None:
        groups[before].notes.pop(note_id, None)
        if note_id in groups[before].sensitive:
            groups[before].sensitive.discard(note_id)
            groups[key].sensitive.add(note_id)
    groups[key].notes[note_id] = why
    placed[note_id] = key


def _opener(text: str) -> str:
    """The note's first telling word: "Ran" in "Ran 4k", "Bread" in "Bread attempt two"."""
    for word in _WORD.findall(lexical_filing.clean(text)[:60]):
        found = lexical_filing.tokens(word)
        if found:
            return found[0] if len(found[0]) >= 3 and found[0] not in _PLAIN else ""
    return ""


def _by_word(pile, groups: dict[str, _Group], placed: dict[int, str]) -> None:
    """Pass 4. One telling word, and only on strong evidence: two notes of one
    group say it already, or it opens both this note and a grouped one (a
    series: "Ran 3k", "Ran 5k"). A word two groups share joins nothing, and a
    word always capitalised is a name: a person mentioned at work and at supper
    belongs to neither."""
    openers = {entry.id: _opener(text) for entry, text in pile}
    titles = {entry.id: tidy._title(entry) for entry, _text in pile}
    lower: set[str] = set()
    where: dict[str, list[int]] = defaultdict(list)
    for entry, text in pile:
        lower.update(t for w in _WORD.findall(text) if w.islower() for t in lexical_filing.tokens(w))
        for word in _words(text):
            where[word].append(entry.id)
    for word, ids in sorted(where.items(), key=lambda kv: (len(kv[1]), kv[0])):
        if MIN_WORD_NOTES <= len(ids) <= MAX_WORD_NOTES:
            _join_word(word, ids, groups, placed, openers, titles, word in lower)


def _word_home(ids: list[int], groups, placed):  # noqa: ANN001, ANN202
    """(group, the notes already in it that say the word, those free to join),
    or None when no single group claims it."""
    alone = _alone(groups)
    #: A group of one is a home only when no real group claims the word.
    solid = [i for i in ids if i in placed and i not in alone]
    anchors = solid or [i for i in ids if i in placed]
    homes = {placed[i] for i in anchors}
    if len(homes) != 1:
        return None
    free = [i for i in ids if i not in placed or (solid and i in alone)]
    return homes.pop(), anchors, free


def _join_word(word, ids, groups, placed, openers, titles, common: bool) -> None:  # noqa: ANN001, PLR0913
    """Bring `word`'s ungrouped notes into the one group that already says it."""
    home = _word_home(ids, groups, placed)
    if home is None:
        return
    key, anchors, free = home
    opening = [i for i in anchors if openers[i] == word]
    for note_id in free:
        #: A series, or a word two of the group's notes already say.
        series = opening and openers[note_id] == word
        if series or (common and len(anchors) >= 2):
            anchor = opening[0] if series else anchors[0]
            _move(groups, placed, note_id, key, f"Says “{word}”, like “{titles[anchor]}”")


def suggest(session) -> dict:  # noqa: ANN001
    """The groups the unfiled notes fall into, largest first. Changes nothing."""
    pile = _unfiled(session)
    held = {
        name.casefold(): name
        for name in session.scalars(select(Category.name))
        if name != manager.UNCATEGORISED
    }
    groups: dict[str, _Group] = {}
    placed = _by_subject(session, pile, groups, held)
    _by_phrase(pile, groups, placed)
    _by_word(pile, groups, placed)

    titles = {entry.id: tidy._title(entry) for entry, _text in pile}
    order = {entry.id: at for at, (entry, _text) in enumerate(pile)}
    kept = [g for g in groups.values() if len(g.notes) >= (1 if g.existing else MIN_GROUP)]
    kept.sort(key=lambda g: (-len(g.notes), g.name.casefold()))
    out = [
        {
            "name": g.name,
            "existing": g.existing,
            "notes": [
                {"id": i, "title": titles[i], "why": g.notes[i], "sensitive": i in g.sensitive}
                for i in sorted(g.notes, key=order.__getitem__)
            ],
        }
        for g in kept[:MAX_GROUPS]
    ]
    grouped = sum(len(g["notes"]) for g in out)
    return {"groups": out, "unfiled": len(pile), "grouped": grouped, "left": len(pile) - grouped}


def _file_group(session, group: dict, names: dict[str, str], moved: list, made: list) -> None:  # noqa: ANN001
    """One group's still-unfiled notes, filed under its name."""
    name = " ".join(str(group.get("name") or "").split())[:80]
    if not name or name.casefold() == manager.UNCATEGORISED.casefold():
        return
    name = names.get(name.casefold(), name)
    for note_id in group.get("ids") or []:
        entry = session.get(Entry, note_id)
        if entry is None or entry.is_deleted or entry.is_private or entry.is_board:
            continue
        before = manager.category_name_for(session, entry)
        if before != manager.UNCATEGORISED:
            continue
        moved.append({"id": entry.id, "category": before, "user_filed": bool(entry.user_filed)})
        manager.update_entry(session, entry, category_name=name)
        if name.casefold() not in names:
            names[name.casefold()] = name
            made.append(name)


def apply(session, groups: list[dict]) -> dict:  # noqa: ANN001
    """File each group's notes under its name, making the category when it is
    new. Only notes still unfiled move. One Tidy run, so one Undo, which also
    removes the categories this run made if nothing else is in them."""
    names = {name.casefold(): name for name in session.scalars(select(Category.name))}
    moved: list[dict] = []
    made: list[str] = []
    with events.acting_as(tidy.ACTOR):
        for group in groups:
            _file_group(session, group, names, moved, made)
    if not moved:
        session.rollback()
        return {"applied": 0, "made": 0, "undo_id": None, "message": "Nothing to change."}
    notes = f"{len(moved)} note{'' if len(moved) == 1 else 's'}"
    message = f"Filed {notes}"
    if made:
        message = f"Made {len(made)} categor{'y' if len(made) == 1 else 'ies'} and filed {notes}"
    row = manager.log_action(
        session, tidy.LOG_ACTION, tidy.LOG_ENTITY, None, message,
        payload={"review": "shelves", "count": len(moved), "undo": {"moved": moved, "made": made}, "undone": False},
    )
    session.commit()
    tidy.link_facts.forget()
    return {
        "applied": len(moved),
        "made": len(made),
        "undo_id": row.id if row is not None else None,
        "message": message,
        "entry_ids": sorted(item["id"] for item in moved),
    }


def undo_made(session, undo: dict) -> int:  # noqa: ANN001
    """An undo step for `tidy.undo`, run after the notes are moved back: the
    categories a run made go once empty. Returns 0, as it restores no note."""
    for name in undo.get("made", []):
        category = session.scalar(select(Category).where(Category.name == name))
        if category is None:
            continue
        in_use = session.scalar(select(Entry.id).where(Entry.category_id == category.id).limit(1))
        if in_use is None:
            manager_categories.delete_category(session, category.id)
    return 0


#: Registered here, not listed in tidy.py, which this module imports.
tidy._UNDO_STEPS += (undo_made,)
