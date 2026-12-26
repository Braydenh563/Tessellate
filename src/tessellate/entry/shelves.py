"""Categories proposed for the unfiled pile, by rules, with no AI.

Filing without a model learns from the notes already filed (`ai/lexical_filing`),
so a new notebook has nothing to learn from: every note stays in Uncategorised
and the review says "file it by hand", once per note. This reads the whole pile
at once and offers the categories it would make, each with its notes. The person
renames, unticks and applies; one Undo puts everything back. After that the
ordinary filer has examples and files new notes itself.

Five passes, each explained on the note it places:

0. a tag the person gave it that another note carries too (audit 2026-12-22):
   their own word for the subject is better evidence than any reading of ours;
1. a category the note's space already has, when the note shares words with
   that category's own notes (not `lexical_filing.decide`: seconds per
   thousand notes, and its topic reading let a small category take strangers);
2. a subject from the taxonomy pack (`ai/taxonomy.strong_topics`), grouped under
   a plain name, plus family words;
3. a two-word phrase three notes share ("booking flow"), for projects the pack
   has no subject for;
4. one telling word shared with notes already grouped, and with no other group.

A note on a sensitive subject is listed but never ticked (WORLD_CLASS 23,
decision 6). Applying is one transaction and teaches no correction.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from sqlalchemy import select

from tessellate.ai import filing_errands, filing_noise, lexical_filing, taxonomy
from tessellate.core import events, text_memo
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
    "Travel": "Travel", "Transport": "Car & transport", "Vehicle Maintenance": "Car & transport",
    "Literature": "Books", "Writing": "Writing",
    "Home": "Home", "Errands": "Errands", "Shopping": "Shopping",
    "Events": "Events", "Entertainment": "Films & TV",
    "Education": "Study", "Learning": "Study",
    "Design": "Design", "Gardening": "Garden",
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
#: A pair holding one of these names no category: "owe Jordan" is something to
#: do and "garden number" a detail, neither a shelf.
_NO_NAME = frozenset("""
owe owes owed owing pay pays paid lend lends lent borrow borrows borrowed buy buys bought sell sells sold
send sends sent bring brings brought pick picks picked drop drops dropped ring rings rang rung text texted
email emailed message messaged meet meets met see saw seen tell tells told speak speaks spoke read find
finds found look looked check checked remember remembered remind reminded fix fixed use used like liked
love loved know knows knew come comes came go goes went gone put ran run gave wrote write
number numbers amount total info details stuff name names
""".split())
#: The pack reads "basil" as cooking; a job done to it says garden.
_GARDEN_JOB = re.compile(r"\b(?:water|plant|repot|prune|sow|weed|harvest) (?:the|out|up)\b|\b(?:seedlings?|raised beds?|compost)\b", re.I)
#: "200C" or "gas mark 6" beside one weak cooking word is a recipe.
_OVEN = re.compile(r"\b\d{3}\s?°?[CF]\b|\bgas mark \d", re.I)


#: What one note's text comes to, kept by the text (audit 1222, b2 and c2): every open read the whole
#: pile again from nothing, 10.8 s at 3,000 notes, most of it `clean` run on a note once per phrase it holds.
_KEPT = 4096


def _label(topic: str) -> str:
    return _NAMES.get(topic) or _PARENTS.get(taxonomy.parent_of(topic) or "") or topic


@text_memo.lru(_KEPT)
def _needs_tick(text: str) -> bool:
    """Whether a person should tick this note themselves. A weak health, money
    or law word is enough ("my doctor says"); family needs a strong reading,
    or every note naming Mum would wait."""
    hits = taxonomy.in_context(text, taxonomy.topic_hits(text))
    sensitive = taxonomy.sensitive_topics()
    strong = sensitive.intersection(taxonomy.strong_topics(text, hits))
    return bool(strong or (sensitive - {"Relationships"}).intersection(hits))


_clean = text_memo.lru(_KEPT)(lexical_filing.clean)


@text_memo.lru(32768)
def _tokens_of(word: str) -> tuple[str, ...]:
    """`lexical_filing.tokens` for one word: a notebook has a few thousand, said over and over."""
    return tuple(lexical_filing.tokens(word))


@text_memo.lru(_KEPT)
def _words(text: str) -> frozenset[str]:
    return frozenset(w for w in lexical_filing.tokens(_clean(text)) if len(w) >= 3 and w not in _PLAIN and not w.isdigit())


def _telling(word: str) -> bool:
    return len(word) >= 3 and word not in _PLAIN and bool(_tokens_of(word))


@text_memo.lru(_KEPT)
def _phrases(text: str) -> frozenset[str]:
    """Two telling words side by side, lower case, within one sentence."""
    found = set()
    for sentence in re.split(r"[.!?:;,\n()\[\]]+", _clean(text)):
        run = [w.lower() for w in _WORD.findall(sentence)]
        for left, right in zip(run, run[1:]):
            if _NO_NAME.isdisjoint((left, right)) and _telling(left) and _telling(right):
                found.add(f"{left} {right}")
    return frozenset(found)


class _Group:
    def __init__(self, name: str) -> None:
        self.name = name
        self.existing = False
        self.notes: dict[int, str] = {}  # note id -> why it is here


def _categories(session) -> dict[str, dict[str, str]]:  # noqa: ANN001
    """space -> {casefolded name: name}: a category belongs to one space."""
    held: dict[str, dict[str, str]] = defaultdict(dict)
    for name, space in session.execute(select(Category.name, Category.workspace_id)):
        if name != manager.UNCATEGORISED:
            held[space][name.casefold()] = name
    return held


def _split(session) -> tuple[list, list]:  # noqa: ANN001
    """(unfiled, filed) live notes, newest first: (entry, text) and (entry, category)."""
    entries = sorted(tidy._live_entries(session), key=lambda e: (e.created_at, e.id), reverse=True)
    names = manager.bulk_category_names(session, entries)
    pile, filed = [], []
    for entry in entries:
        name = names.get(entry.category_id, manager.UNCATEGORISED)
        if name == manager.UNCATEGORISED:
            pile.append(entry)
        else:
            filed.append((entry, name))
    return pile, filed


def _group(groups: dict[str, _Group], name: str) -> _Group:
    key = name.casefold()
    if key not in groups:
        groups[key] = _Group(name)
    return groups[key]


#: Words a note must share with a category's own notes to be proposed for it.
_SHARED_WORDS = 2
#: From this many notes, a category's word must be in two of them.
_SETTLED = 10
#: A word more notes than this say, and this share of all, tells nothing.
_COMMON_NOTES, _COMMON_SHARE = 8, 0.05


class _Vocabulary:
    """Each category's own words, counted once for the whole pile."""

    def __init__(self, filed: list, pile_words: list[frozenset[str]]) -> None:
        self.said: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
        self.size: Counter = Counter()
        self.spread: dict[str, Counter] = defaultdict(Counter)  # filed notes saying a word
        seen: Counter = Counter()
        for words in pile_words:
            seen.update(words)
        for entry, name in filed[: lexical_filing.MAX_EXAMPLES]:
            words = _words(manager_text.readable_content(entry) or "")
            self.said[entry.workspace_id][name.casefold()].update(words)
            self.size[entry.workspace_id, name.casefold()] += 1
            self.spread[entry.workspace_id].update(words)
            seen.update(words)
        total = len(pile_words) + min(len(filed), lexical_filing.MAX_EXAMPLES)
        limit = max(_COMMON_NOTES, total * _COMMON_SHARE)
        self.common = {word for word, count in seen.items() if count > limit}

    def shared(self, space: str, key: str, words: frozenset[str]) -> list[str]:
        """The note's words that are this category's and mostly only its."""
        own = self.said[space][key]
        need = 2 if self.size[space, key] >= _SETTLED else 1
        return sorted(
            (w for w in words - self.common if own[w] >= need and own[w] * 2 > self.spread[space][w]),
            key=lambda w: (-own[w], w),
        )

    def home(self, space: str, words: frozenset[str], held: dict[str, str]):  # noqa: ANN201
        """(category, why) for the one category a note's words belong to."""
        found = []
        for key in self.said.get(space, {}):
            shared = self.shared(space, key, words)
            if len(shared) >= _SHARED_WORDS and key in held:
                found.append((len(shared), sum(self.said[space][key][w] for w in shared), key, shared))
        found.sort(reverse=True)
        if not found or (len(found) > 1 and found[0][:2] == found[1][:2]):
            return None
        _count, _weight, key, shared = found[0]
        return held[key], f"Says {_quoted(shared)}, like your {held[key]} notes"


@text_memo.lru(_KEPT)
def _subject(text: str):  # noqa: ANN202
    """(name, topic, why) from what the note is for, the pack's subjects, a garden job or a family word."""
    found = filing_errands.reading(text.strip())
    if found:
        kind, phrase = found
        topic = {"gift": "Shopping", "errand": "Shopping", "person": "Relationships"}[kind]
        return filing_errands.NEW[kind], topic, f"Mentions “{phrase.lower()}”"
    text = filing_noise.without_senses(text)
    topics = [t for t in taxonomy.strong_topics(text) if t not in taxonomy.functional_categories()]
    topic = topics[0] if topics else None
    if _GARDEN_JOB.search(text) and topic in (None, "Cooking", "Nutrition", "Home", "Gardening"):
        return "Garden", "Gardening", f"Mentions “{_GARDEN_JOB.search(text).group(0).lower()}”"
    if topic is None and _OVEN.search(text) and "Cooking" in taxonomy.topic_hits(text):
        topic = "Cooking"
    if topic:
        said = taxonomy.topic_hits(text).get(topic) or []
        return _label(topic), topic, f"Mentions {_quoted(said)}" if said else f"Reads as {topic.lower()}"
    family = _FAMILY.search(text)
    if family:
        return "Family & friends", "Relationships", f"Mentions “{family.group(0).lower()}”"
    return None


def _own_name(held: dict[str, str], label: str, topic: str) -> str:
    """The person's category for a subject, under their name for it: "Fitness"
    takes "Health & fitness" notes, so no twin is proposed beside it."""
    for wanted in (label, topic, *label.split(" & ")):
        if wanted.casefold() in held:
            return held[wanted.casefold()]
    return label


#: Tags that say what a note is for or how it stands, never its subject: no shelf is made of them.
_NO_SHELF = frozenset("""
todo to-do todos task tasks important urgent later soon now done draft drafts new old misc other stuff temp test
inbox someday maybe favourite favourites favorite favorites pinned read unread note notes reminder reminders
""".split())


def _tag_shelves(filed) -> dict[tuple[str, str], str]:  # noqa: ANN001
    """(space, tag) -> the category most of the filed notes with that tag are in, from two of them."""
    where: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for entry, name in filed:
        for tag in manager.entry_tags(entry):
            where[entry.workspace_id, tag.casefold()][name] += 1
    homes = {key: names.most_common(1)[0] for key, names in where.items()}
    return {key: name for key, (name, count) in homes.items() if count >= MIN_GROUP and count * 2 > where[key].total()}


def _tag_name(space: str, tag: str, homes: dict, held: dict[str, str]) -> str:
    """The shelf a tag means: a category of that name, where its filed notes are, a plain name for its subject, or itself."""
    if tag.casefold() in held:
        return held[tag.casefold()]
    if (space, tag.casefold()) in homes:
        return homes[space, tag.casefold()]
    topic = next(iter(taxonomy.name_topics(tag)), None)
    return _own_name(held, _label(topic), topic) if topic else tag[:1].upper() + tag[1:]


def _by_tag(pile, filed, groups: dict[str, _Group], categories) -> dict[int, str]:  # noqa: ANN001
    """Pass 0: note id -> group key. Of a note's tags the one most of the pile carries is its shelf, the others its detail."""
    placed: dict[int, str] = {}
    homes = _tag_shelves(filed)
    tags = {e.id: [t for t in manager.entry_tags(e) if t.casefold() not in _NO_SHELF] for e, _text in pile}
    carried = Counter((e.workspace_id, tag.casefold()) for e, _text in pile for tag in tags[e.id])
    for entry, _text in pile:
        space, held = entry.workspace_id, categories.get(entry.workspace_id, {})
        said = [t for t in tags[entry.id] if carried[space, t.casefold()] >= MIN_GROUP or t.casefold() in held or (space, t.casefold()) in homes]
        if not said:
            continue
        tag = max(said, key=lambda t: carried[space, t.casefold()])
        name = _tag_name(space, tag, homes, held)
        group = _group(groups, name)
        group.existing = group.existing or name.casefold() in held
        group.notes[entry.id] = f"You tagged it #{tag}"
        placed[entry.id] = name.casefold()
    return placed


def _by_subject(pile, filed, groups: dict[str, _Group], categories, placed: dict[int, str]) -> None:  # noqa: ANN001, PLR0913
    """Passes 1 and 2, for the notes no tag placed."""
    words = [_words(text) for _entry, text in pile]
    vocabulary = _Vocabulary(filed, words) if filed else None
    for (entry, text), said in zip(pile, words):
        if entry.id in placed:
            continue
        held = categories.get(entry.workspace_id, {})
        found = vocabulary.home(entry.workspace_id, said, held) if vocabulary else None
        if found is None:
            subject = _subject(text)
            if subject is None:
                continue
            found = _own_name(held, subject[0], subject[1]), subject[2]
        name, why = found
        group = _group(groups, name)
        group.existing = group.existing or name.casefold() in held
        group.notes[entry.id] = why
        placed[entry.id] = name.casefold()


def _quoted(words: list[str]) -> str:
    return " and ".join(f"“{w}”" for w in list(dict.fromkeys(words))[:2])


def _as_written(phrase: str, texts: list[str]) -> str:
    """The phrase with the capitals its notes give it: "Jordan Ellis", "booking
    flow". A word that opens a sentence is capital whatever it is, so that place
    counts only for capitals further in ("NHS", "iPad")."""
    seen: list[Counter] = [Counter() for _ in phrase.split()]
    pattern = re.compile(r"\b" + r"[^A-Za-z.!?:;,\n]+".join(map(re.escape, phrase.split())) + r"\b", re.I)
    for text in texts:
        text = _clean(text)
        for match in pattern.finditer(text):
            before = text[: match.start()].rstrip(" \t\"'“‘(")
            opens = not before or before[-1] in ".!?\n"
            for at, word in enumerate(_WORD.findall(match.group(0))):
                if at or not opens or word[1:] != word[1:].lower():
                    seen[at][word] += 1
    return " ".join(c.most_common(1)[0][0] if c else w for w, c in zip(phrase.split(), seen))


def _shared_phrases(pile) -> list[tuple[str, list[int]]]:  # noqa: ANN001
    """The phrases enough notes share, most notes first, each with its notes."""
    where: dict[str, list[int]] = defaultdict(list)
    for entry, text in pile:
        for phrase in _phrases(text):
            where[phrase].append(entry.id)
    return sorted(((p, ids) for p, ids in where.items() if len(ids) >= MIN_PHRASE_NOTES), key=lambda kv: (-len(kv[1]), kv[0]))


def _by_phrase(pile, groups: dict[str, _Group], placed: dict[int, str]) -> None:
    """Pass 3. A phrase whose notes mostly sit in one group already adds the
    rest to it; a phrase of its own makes a group. A note alone in its subject
    is still free here: a project is more telling than one stray subject
    ("Booking flow usability test" is not Design)."""
    alone = _alone(groups)
    texts = {entry.id: text for entry, text in pile}
    for phrase, ids in _shared_phrases(pile):
        free = [i for i in ids if i not in placed or i in alone]
        home = _phrase_home(placed, alone, ids)
        if not free or (home is None and len(free) < MIN_PHRASE_NOTES):
            continue
        #: Only for a phrase that places a note: reading how thousands of others are written was most of the wait.
        written = _as_written(phrase, [texts[i] for i in ids])
        key = home or _phrase_group(groups, written)
        for note_id in free:
            why = f"Says “{written}”, like {len(ids) - 1} other{'s' if len(ids) > 2 else ''}"
            _move(groups, placed, note_id, key, why)
            alone.discard(note_id)


def _phrase_group(groups: dict[str, _Group], written: str) -> str:
    """The key of a phrase's own group, made under the phrase as its notes write it."""
    return _group(groups, written[:1].upper() + written[1:] if written.split()[0].islower() else written).name.casefold()


def _phrase_home(placed: dict[int, str], alone: set[int], ids: list[int]) -> str | None:
    """The group most of a phrase's notes are in, which its free notes join."""
    homes = Counter(placed[i] for i in ids if i in placed and i not in alone)
    if homes and homes.most_common(1)[0][1] * 2 >= len(ids):
        return homes.most_common(1)[0][0]
    return None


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
    groups[key].notes[note_id] = why
    placed[note_id] = key


def _opener(text: str) -> str:
    """The note's first telling word: "Ran" in "Ran 4k", "Bread" in "Bread attempt two"."""
    for word in _WORD.findall(_clean(text)[:60]):
        found = _tokens_of(word)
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
        lower.update(w for w in _WORD.findall(text) if w.islower())
        for word in _words(text):
            where[word].append(entry.id)
    said_lower = {token for word in lower for token in _tokens_of(word)}
    for word, ids in sorted(where.items(), key=lambda kv: (len(kv[1]), kv[0])):
        if MIN_WORD_NOTES <= len(ids) <= MAX_WORD_NOTES:
            _join_word(word, ids, groups, placed, openers, titles, word in said_lower)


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
    if not solid and len(free) > len(anchors):
        return None  # one stray subject does not name a series ("App idea: a shopping list" is not Errands for the others)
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
    unfiled, filed = _split(session)
    pile = [(e, manager_text.readable_content(e) or "") for e in unfiled[:MAX_NOTES]]
    categories = _categories(session)
    groups: dict[str, _Group] = {}
    placed = _by_tag(pile, filed, groups, categories)
    _by_subject(pile, filed, groups, categories, placed)
    _by_phrase(pile, groups, placed)
    _by_word(pile, groups, placed)
    out = _listed(pile, groups, categories)
    grouped = sum(len(g["notes"]) for g in out)
    return {"groups": out, "unfiled": len(unfiled), "grouped": grouped, "left": len(unfiled) - grouped}


def _listed(pile, groups: dict[str, _Group], categories) -> list[dict]:  # noqa: ANN001
    """The groups worth showing. One is "existing" only when every one of its
    notes' spaces has that category."""
    titles = {entry.id: tidy._title(entry) for entry, _text in pile}
    texts = {entry.id: text for entry, text in pile}
    spaces = {entry.id: entry.workspace_id for entry, _text in pile}
    order = {entry.id: at for at, (entry, _text) in enumerate(pile)}
    for key, group in groups.items():
        group.existing = bool(group.notes) and all(key in categories.get(spaces[i], {}) for i in group.notes)
    kept = [g for g in groups.values() if len(g.notes) >= (1 if g.existing else MIN_GROUP)]
    kept.sort(key=lambda g: (-len(g.notes), g.name.casefold()))
    return [
        {
            "name": g.name,
            "existing": g.existing,
            "notes": [
                {"id": i, "title": titles[i], "why": g.notes[i], "sensitive": _needs_tick(texts[i])}
                for i in sorted(g.notes, key=order.__getitem__)
            ],
        }
        for g in kept[:MAX_GROUPS]
    ]


def _move_note(session, entry: Entry, category_id, detail: str) -> None:  # noqa: ANN001
    """Set a note's category with a History event. Not `update_entry`: that
    commits per note and records a correction the filer would learn from."""
    before = entry.category_id
    entry.category_id = category_id
    manager.log_action(
        session, "filed", "entry", entry.id, detail,
        payload={"before": {"category_id": before}, "after": {"category_id": category_id}},
    )


def _file_group(session, group: dict, had: set[int], moved: list, made: list) -> None:  # noqa: ANN001
    """One group's still-unfiled notes, filed under its name."""
    name = " ".join(str(group.get("name") or "").split())[:80]
    if not name or name.casefold() == manager.UNCATEGORISED.casefold():
        return
    for note_id in group.get("ids") or []:
        entry = session.get(Entry, note_id)
        if entry is None or entry.is_deleted or entry.is_private or entry.is_board or entry.is_draft:
            continue
        if manager.category_name_for(session, entry) != manager.UNCATEGORISED:
            continue
        #: The note's own space's category of that name.
        category = manager.get_or_create_category(session, name, workspace_id=manager.entry_space(entry))
        if category.id not in had and category.id not in made:
            made.append(category.id)
        moved.append({
            "id": entry.id, "from": entry.category_id, "to": category.id, "user_filed": bool(entry.user_filed),
            "filing_state": entry.filing_state, "filing_proposal": entry.filing_proposal,
        })
        #: "done" also stops a filing job still queued for this note.
        entry.user_filed, entry.filing_state, entry.filing_proposal = True, "done", ""
        _move_note(session, entry, category.id, f"filed under {category.name}")


def apply(session, groups: list[dict]) -> dict:  # noqa: ANN001
    """File each group's notes under its name, making the category when it is
    new. Only notes still unfiled move. One transaction and one Undo, which
    also removes the categories this run made if nothing else is in them."""
    had = set(session.scalars(select(Category.id)))
    moved: list[dict] = []
    made: list[int] = []
    with events.acting_as(tidy.ACTOR):
        for group in groups:
            _file_group(session, group, had, moved, made)
        if not moved:
            session.rollback()
            return {"applied": 0, "made": 0, "undo_id": None, "message": "Nothing to change."}
        notes = f"{len(moved)} note{'' if len(moved) == 1 else 's'}"
        message = f"Filed {notes}"
        if made:
            message = f"Made {len(made)} categor{'y' if len(made) == 1 else 'ies'} and filed {notes}"
        row = manager.log_action(
            session, tidy.LOG_ACTION, tidy.LOG_ENTITY, None, message,
            payload={"review": "shelves", "count": len(moved), "undo": {"shelved": moved, "made": made}, "undone": False},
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


def undo_shelved(session, undo: dict) -> int:  # noqa: ANN001
    """The undo step for `apply`: a note still where it was put goes back as it
    was (one moved since stays), then the categories made go if empty."""
    restored = 0
    for item in undo.get("shelved", []):
        entry = session.get(Entry, item["id"])
        if entry is None or entry.category_id != item["to"]:
            continue
        for field in ("user_filed", "filing_state", "filing_proposal"):
            setattr(entry, field, item[field])
        _move_note(session, entry, item["from"], "moved back")
        restored += 1
    session.commit()
    for category_id in undo.get("made", []):
        in_use = session.scalar(select(Entry.id).where(Entry.category_id == category_id).limit(1))
        if in_use is None and session.get(Category, category_id) is not None:
            manager_categories.delete_category(session, category_id)
    return restored


#: Registered here, not listed in tidy.py, which this module imports.
tidy._UNDO_STEPS += (undo_shelved,)
