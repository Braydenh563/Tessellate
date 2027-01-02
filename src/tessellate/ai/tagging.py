"""Tag suggestions with no model: one engine for every path (INBOX 440, 781).

The owner: "I want the deterministic engine to be better for when suggesting
tags, both for popup suggestions, when using the 'tag and file with atlas',
and also when making a note". The three paths are the note card's kept
suggestions (`tag_suggestions.keep_suggestions`), Tag and file with Atlas
(`/entries/{id}/reevaluate`, and the batch act `starter_acts._tag_untagged`)
and Capture while typing (`/entries/suggest-tags`); each asks `suggest`.

What votes for a tag, all from the notebook (WORLD_CLASS 23, decisions 5 and 7):

* **the person's own vocabulary first**: only tags they already use are
  offered while they have any, each in its most used spelling;
* **its words in the note**, folded for plurals, endings and the common
  abbreviations ("stats" is #statistics, "running" is #run), counting more in
  the title and first line, where a note says what it is;
* **the nearest notes' tags** by shared rare words (TF-IDF), and the tags of
  the notes it links to;
* **less for a tag turned down often** across notes (`turned_down`), until
  the person offers it again from the tag manager.

Nothing is read from a quotation, an image's address or an OCR footer
(`clean`), and a tag is offered only where the note has a word for it
(`grounds`): the nearest notes alone gave every note near a lecture "study"
and "university" (the Study bug). Measured on `tests/fixtures/tagging/`
(`tests/test_tag_suggestions.py`).
"""

from __future__ import annotations

import itertools
import json
import logging
import re
from dataclasses import dataclass

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from tessellate.ai import filing_decision, filing_noise, lexical_filing, plain_words
from tessellate.ai.lexical_filing import clean, tokens
from tessellate.ai.tag_stem import stem

#: At most this many tags offered on a note (decision 5).
TAG_LIMIT = 3
#: How many nearest notes vote, and the least vote that offers a tag.
TAG_NEIGHBOURS = 6
TAG_MIN_VOTE = 0.25
#: A tag the note names outright; more when the title or first line does.
TAG_NAME_VOTE = 0.5
TAG_LEAD_VOTE = 0.8
#: Its words only as another form ("run" for #running, "stats" for
#: #statistics), or only the pack's phrases for what it names ("dear diary"
#: for #journal): too loose to offer alone, enough beside a neighbour's vote.
TAG_FOLDED_VOTE = 0.2
TAG_PHRASE_VOTE = 0.2
#: A tag the notebook has never used is offered only for a subject the note
#: names in this many different phrases ("gym" and "squat" are Fitness; "eggs"
#: alone is not Cooking).
NEW_TOPIC_PHRASES = 2
#: Topics too broad to be a tag beside a specific one.
GENERIC_TOPICS = frozenset({"Education", "Learning", "Study"})
#: The title and first line's words count this many times in the note.
LEAD_WEIGHT = 2.0
#: A tag on a note this one links to, or that links to it.
LINK_VOTE = 0.3
#: Turned down on this many notes, a tag's vote is multiplied by `DAMPED`.
TURNED_DOWN_OFTEN = 3
DAMPED = 0.3
#: Where "Offer again" keeps the count a tag was forgiven at.
PREF_OFFERED_AGAIN = "tags_offered_again"

def lead(content: str) -> str:
    """The title and first line of a cleaned note: where it says what it is."""
    lines = [line.strip().lstrip("#").strip() for line in content.splitlines() if line.strip()]
    if not lines:
        return ""
    if (content.lstrip().startswith("#") or len(lines[0]) < 60) and len(lines) > 1:
        return f"{lines[0]} {lines[1]}"
    return lines[0]


def stems(words: list[str]) -> set[str]:
    return {stem(word) for word in words}


def tag_words(tag: str) -> list[str]:
    return tokens(tag.replace("/", " ").replace("-", " "))


def tag_stems(tag: str) -> set[str]:
    return stems(tag_words(tag))


def _said(own: str, tag: str) -> list[str]:
    """The note's own spellings of the tag's words ("stats" for #statistics)."""
    wanted = tag_stems(tag)
    said: list[str] = []
    #: Each distinct word once, first seen first, and no more once two are found: a 450k-character note
    #: folded every one of its 60,000 words per tag, 0.5 s a save (L-general-2100).
    for word in dict.fromkeys(re.findall(r"[a-z0-9]+", own.lower())):
        if (folded := tokens(word)) and stem(folded[0]) in wanted:
            said.append(word)
            if len(said) == 2:
                break
    return said


#: A feeling said in the first person ("felt anxious all morning"): the lexicon
#: a journal line is made of, which the pack's purpose phrases ("dear diary")
#: miss. Small and literal; a word not here is simply not grounded (decision 5).
_FEELING = re.compile(
    r"\b(?:i\s+)?(?:felt|feel|feeling|am feeling|was feeling)\s+(?:so\s+|very\s+|really\s+|a bit\s+|quite\s+)?"
    r"(anxious|sad|happy|tired|calm|stressed|angry|lonely|grateful|excited|nervous|low|down|overwhelmed|proud|content|restless|"
    r"hopeful|anxiety|better|worse|numb|sick|relieved|guilty|bored|upset)\b",
    re.IGNORECASE,
)
#: Company said by name ("Coffee with Priya and Jordan"): what a #friends or
#: #social tag is backed by when the notebook has no such words in the note.
_COMPANY = re.compile(r"\bwith\s+([A-Z][a-z]{2,})(?:\s+and\s+([A-Z][a-z]{2,}))?")
_COMPANY_TAGS = {"friends", "friend", "social", "people"}
#: The pack files kin under one topic with friends; a note about Mum is not #friends.
_FRIENDS = frozenset(stem(word) for word in ("friend", "friends"))
_KIN = frozenset(
    "mum mom mother dad father parents parent sister brother aunt uncle nan nana grandma grandpa granny son daughter wife husband "
    "cousin niece nephew birthday anniversary family".split()
)
#: A word long enough to be read as a slip of a tag's word.
_SLIP_WORD = re.compile(r"[A-Za-z]{4,}")


def _lexicon_grounds(tag: str, content: str) -> list[str]:
    """What a mood or company lexicon says for a journal or social tag."""
    words = set(tag_words(tag))
    if words == {"journal"} and (m := _FEELING.search(content)):
        return [m.group(0).strip()]
    if words and words <= _COMPANY_TAGS and (m := _COMPANY.search(content)):
        return [m.group(0)]
    return []


def _purpose_grounds(tag: str, content: str, raw: str | None = None) -> list[str]:
    """A tag named for what a note is for ("journal") is backed by the pack's
    phrases for that purpose ("dear diary", "grateful for"), else by the
    mood and company lexicon above."""
    from tessellate.ai import taxonomy

    named = {name for name in taxonomy.functional_categories() if stems(tokens(name)) == tag_stems(tag)}
    found = list(dict.fromkeys(phrase for topic in named for phrase in taxonomy.purpose_hits(content).get(topic, ())))
    #: Names are read from the text as written: cleaning folds the capitals.
    return found or _lexicon_grounds(tag, raw if raw is not None else content)


def _topic_hits(own: str) -> dict[str, list[str]]:
    """The pack's topics the cleaned note names, a word in another sense left out; the plants of a garden job are
    not its cooking ("aphids on the peppers")."""
    from tessellate.ai import note_shape, taxonomy

    hits = taxonomy.topic_hits(filing_noise.without_senses(own))
    shape = note_shape.shape_of(own)
    return {topic: said for topic, said in hits.items() if topic != "Cooking"} if shape and shape[0] == "Gardening" else hits


def grounds(
    tag: str, content: str, hits: dict[str, list[str]] | None = None, note_stems: set[str] | None = None,
    own: str | None = None,
) -> list[str]:
    """What in `content` backs `tag`, or [] when nothing does (decision 5: a
    tag is never proposed on a note that contains none of its words). Every
    word of the tag, folded (`stem`); else the pack phrases of a topic or a
    purpose the tag names ("exam" for #study, Education). Never a word only
    its neighbours share: that vote was the Study bug."""
    from tessellate.ai import taxonomy

    #: `own`: the cleaned text, once per note when many tags are weighed.
    own = clean(content) if own is None else own
    words = tag_words(tag)
    note_stems = stems(tokens(own)) if note_stems is None else note_stems
    if words and all(stem(word) in note_stems for word in words):
        return _said(own, tag) or words
    named = taxonomy.name_topics(tag)
    if not named:
        return _purpose_grounds(tag, own, content)
    hits = _topic_hits(own) if hits is None else hits
    found = list(dict.fromkeys(phrase for topic in named for phrase in hits.get(topic, ())))
    if tag_stems(tag) & _FRIENDS:
        found = [phrase for phrase in found if phrase not in _KIN]
    return found or _lexicon_grounds(tag, content)


def reason(
    tag: str, content: str, hits: dict[str, list[str]] | None = None, note_stems: set[str] | None = None,
    own: str | None = None,
) -> str:
    """One line for a suggested tag's chip; "" when nothing grounds it.
    `note_stems` and `own` are `grounds`'s: a caller weighing several tags
    on one note cleans and stems the text once, not once a tag (L-world-class-20)."""
    found = grounds(tag, content, hits, note_stems, own)
    if not found:
        text = clean(content) if own is None else own
        #: A topic offered as a new tag is that topic by its own name ("vehicle-maintenance").
        topic = next((said for name, said in _topic_hits(text).items() if _topic_tag(name) == tag), [])
        said = _names_of(tag, text) or topic[:2]
        return f"It mentions {filing_decision._quote_list(said)}." if said else ""
    quoted = filing_decision._quote_list(found[:2])
    if stems(tokens(" ".join(found))) <= tag_stems(tag):
        return f"It says {quoted}."
    return f"It mentions {quoted}."


def _names_of(tag: str, own: str) -> list[str]:
    """The word of the note that only names what `tag` does ("Kyoto" for #japan): why `suggest`'s related pass offered it."""
    from tessellate.ai import related_terms

    wanted = tag_stems(tag)
    for found in _related_words(own):
        near = related_terms.related(found.group(0)) if found.start() in _opening(own) else related_terms.close(found.group(0))
        if any(stem(form) in wanted for word in near[:NEAREST_RELATED] for form in related_terms.forms(word)):
            return [found.group(0)]
    return []


def grounded(content: str, tags: list[str], limit: int = TAG_LIMIT) -> list[str]:
    """`tags` (a model's or the notebook's) kept only where the note has a
    word for them, in order, at most `limit`."""

    if not tags:
        return []
    own = clean(content)
    hits = _topic_hits(own)
    note_stems = stems(tokens(own))
    return [tag for tag in tags if grounds(tag, content, hits, note_stems, own)][:limit]


@dataclass
class _Ask:
    """One note's words, read once for every vote."""

    words: list[str]
    lead_stems: set[str]
    note_stems: set[str]
    content: str
    #: The pack's topics the note names ("squats" is Fitness).
    hits: dict[str, list[str]]


def _read(content: str) -> _Ask:
    own = clean(content)
    words = tokens(own)

    return _Ask(
        words=words, lead_stems=stems(tokens(lead(own))), note_stems=stems(words), content=own,
        hits=_topic_hits(own),
    )


def _query_bag(ask: _Ask) -> dict[str, float]:
    bag: dict[str, float] = {}
    for word in ask.words:
        bag[word] = bag.get(word, 0.0) + (LEAD_WEIGHT if stem(word) in ask.lead_stems else 1.0)
    return bag


def _key(tag: str) -> str:
    """One tag's folded key: "Assignment" and "assignments" are one tag."""
    return " ".join(sorted(tag_stems(tag))) or tag.casefold()


@dataclass
class _Vocab:
    """The person's tags: each by its key in its most used spelling, how many
    notes carry it, which tags it is used with, and the pack topics it names."""

    spelled: dict[str, str]
    uses: dict[str, int]
    together: dict[str, dict[str, int]]
    topics: dict[str, set[str]]

    def alternatives(self, one: str, other: str) -> bool:
        """Two tags for one topic that a note seldom carries together
        (#exam and #lecture), not a pair used as one (#gym and #legs)."""
        both = self.together.get(one, {}).get(other, 0)
        return one != other and both * 2 < min(self.uses.get(one, 0), self.uses.get(other, 0))


def _carried(docs: list) -> set[str]:
    """Every tag the notes carry, once. A tag is folded per distinct tag, never per note: 2,000 notes' tags were
    tokenised some 27,000 times a save, 0.2 s of its 0.3 (L-general-6366)."""
    return {tag for _id, doc in docs for tag in doc.tags}


def _vocabulary(docs: list) -> _Vocab:
    from tessellate.ai import taxonomy

    spellings: dict[str, dict[str, int]] = {}
    together: dict[str, dict[str, int]] = {}
    key_of = {tag: _key(tag) for tag in _carried(docs)}
    for _id, doc in docs:
        keys = {key_of[tag] for tag in doc.tags}
        for tag in doc.tags:
            spelled = spellings.setdefault(key_of[tag], {})
            spelled[tag] = spelled.get(tag, 0) + 1
        for key in keys:
            pairs = together.setdefault(key, {})
            for other in keys - {key}:
                pairs[other] = pairs.get(other, 0) + 1
    spelled = {key: max(names, key=lambda tag: (names[tag], tag.islower())) for key, names in spellings.items()}
    return _Vocab(
        spelled=spelled,
        uses={key: sum(names.values()) for key, names in spellings.items()},
        together=together,
        topics={key: set(taxonomy.name_topics(tag)) for key, tag in spelled.items()},
    )


def _neighbour_votes(corpus, ask: _Ask, docs: list) -> dict[str, float]:  # noqa: ANN001
    votes: dict[str, float] = {}
    for similarity, doc in corpus.nearest(_query_bag(ask), "words", docs)[:TAG_NEIGHBOURS]:
        for tag in doc.tags:
            votes[_key(tag)] = votes.get(_key(tag), 0.0) + similarity
    return votes


def _said_outright(ask: _Ask, tag: str) -> bool:
    wanted = tag_stems(tag)
    return bool(wanted) and wanted <= ask.note_stems


def _owns_topic(vocab: _Vocab, key: str, topic: str) -> bool:
    """No alternative of `key` names `topic`: a phrase of it ("seminar") can
    say this tag rather than another (#exam, #lecture and #assignment all
    name Education, so it backs none of them)."""
    return not any(topic in vocab.topics[other] and vocab.alternatives(key, other) for other in vocab.topics)


def _name_vote(ask: _Ask, vocab: _Vocab, key: str) -> float:
    tag = vocab.spelled[key]
    words = tag_words(tag)
    if not words:
        return 0.0
    if _said_outright(ask, tag):
        if not set(words) <= set(ask.words):
            return TAG_FOLDED_VOTE
        return TAG_LEAD_VOTE if stems(words) <= ask.lead_stems else TAG_NAME_VOTE
    named = vocab.topics[key]
    if any(ask.hits.get(topic) and _owns_topic(vocab, key, topic) for topic in named):
        return TAG_PHRASE_VOTE
    return TAG_PHRASE_VOTE if not named and _purpose_grounds(tag, ask.content) else 0.0


def _name_votes(ask: _Ask, vocab: _Vocab, votes: dict[str, float]) -> set[str]:
    """Add each tag's own vote; the keys that have one."""
    own: set[str] = set()
    for key in vocab.spelled:
        if vote := _name_vote(ask, vocab, key):
            votes[key] = votes.get(key, 0.0) + vote
            own.add(key)
    return own


def _rides_a_sibling(ask: _Ask, vocab: _Vocab, key: str, said: list[str]) -> bool:
    """A tag the note does not say, for a topic a tag it does say already
    holds, and the two seldom go together: "lecture" said, #exam and
    #assignment are not offered on its strength (the Study bug's sibling
    shape); "legs" said, #gym still is, the two being used as one."""
    return any(
        vocab.topics.get(key, set()) & vocab.topics.get(other, set()) and vocab.alternatives(key, other)
        for other in said
    )


def _link_votes(session: Session, corpus, entry_id: int | None, votes: dict[str, float]) -> None:  # noqa: ANN001
    if entry_id is None:
        return
    from tessellate.core.database import EntryLink

    rows = session.execute(
        select(EntryLink.source_entry_id, EntryLink.target_entry_id).where(
            or_(EntryLink.source_entry_id == entry_id, EntryLink.target_entry_id == entry_id)
        )
    ).all()
    for source, target in rows:
        doc = corpus.docs.get(target if source == entry_id else source)
        for tag in doc.tags if doc else ():
            votes[_key(tag)] = votes.get(_key(tag), 0.0) + LINK_VOTE


def turned_down(session: Session) -> dict[str, tuple[str, int]]:
    """Each tag turned down on notes, by its folded key: its spelling and on
    how many notes, less the count it had when the person offered it again."""
    counts: dict[str, tuple[str, int]] = {}
    rows = session.execute(
        text("SELECT discarded_tags FROM entries WHERE is_deleted = 0 AND discarded_tags NOT IN ('', '[]')")
    ).scalars()
    for raw in rows:
        try:
            tags = json.loads(raw or "[]")
        except (TypeError, ValueError):
            continue
        for tag in {str(tag) for tag in tags if tag} if isinstance(tags, list) else ():
            spelled, seen = counts.get(_key(tag), (tag, 0))
            counts[_key(tag)] = (spelled, seen + 1)
    forgiven = _offered_again()
    return {key: (tag, n - int(forgiven.get(key, 0))) for key, (tag, n) in counts.items() if n > int(forgiven.get(key, 0))}


def _offered_again() -> dict:
    try:
        from tessellate.core import deps

        value = deps.get_config().get_preference(PREF_OFFERED_AGAIN, {})
    except Exception:  # noqa: BLE001 - no config (a script, a test without app state): none forgiven
        logging.getLogger(__name__).debug("_offered_again: no config (a script, a test without app state): none forgiven", exc_info=True)
        return {}
    return value if isinstance(value, dict) else {}


def offer_again(session: Session, tag: str) -> None:
    """Undo the learning for `tag`: its turn-downs so far stop counting."""
    from tessellate.core import deps

    key = _key(tag)
    forgiven = dict(_offered_again())
    forgiven[key] = int(forgiven.get(key, 0)) + turned_down(session).get(key, (tag, 0))[1]
    deps.get_config().set_preference(PREF_OFFERED_AGAIN, forgiven)


def _damp(session: Session, votes: dict[str, float]) -> None:
    for key, (_tag, notes) in turned_down(session).items():
        if key in votes and notes >= TURNED_DOWN_OFTEN:
            votes[key] *= DAMPED


def _subsumed(key: str, taken: list[str], have_keys: set[str]) -> bool:
    """A tag already on the note in another spelling, or one whose words are
    all inside a tag taken or held ("ideas" beside "app idea")."""
    words = set(key.split())
    return key in have_keys or any(words <= set(other.split()) for other in [*taken, *have_keys])


def suggest(
    session: Session,
    content: str,
    have: list[str],
    exclude_entry_id: int | None = None,
    limit: int = TAG_LIMIT,
) -> list[str]:
    """Tags this note probably wants, from the notebook's own, best first,
    each one the note has a word for; [] when nothing is close enough.
    A word that only names what a tag names is read as that tag just when the
    note's own words offered nothing (L-general-432): read first, it would
    make "cycle" in a Krebs note #running and so crowd out what the note says."""
    #: Cleaned once for both passes: a save's cost is counted in what it tokenises (test_save_cost_flat).
    text = clean(content)
    if not tokens(text):
        return []
    return _offer(session, text, have, exclude_entry_id, limit, False) or _offer(session, text, have, exclude_entry_id, limit, True)


def _offer(session: Session, text: str, have: list[str], exclude_entry_id: int | None, limit: int, related: bool) -> list[str]:
    """One pass of `suggest` over the cleaned `text`; the `related` pass only when a related word changes its reading."""
    with lexical_filing._corpus_lock:
        corpus = lexical_filing._corpus_for(session)
        scope = lexical_filing._scope(session)
        docs = [(i, doc) for i, doc in corpus.docs.items() if doc.tags and i != exclude_entry_id and scope(doc)]
        if not docs:
            return []
        said = _slips_as_tags(text, docs, related=related)
        #: Unchanged by a related word, the related pass is the first one over again.
        if related and said == _slips_as_tags(text, docs):
            return []
        ask = _read(said)
        votes = _neighbour_votes(corpus, ask, docs)
        vocab = _vocabulary(docs)
        _link_votes(session, corpus, exclude_entry_id, votes)
    own = _name_votes(ask, vocab, votes)
    _damp(session, votes)
    ranked = sorted((key for key in votes if key in vocab.spelled and votes[key] >= TAG_MIN_VOTE), key=votes.get, reverse=True)
    return [vocab.spelled[key] for key in _choose(ask, vocab, ranked, own, have)[:limit]]


#: The words that open a note, where it says what it is ("Dear diary").
OPENING_WORDS = 3
#: A word names a tag's word only through the first few words it is related to (nearest first).
NEAREST_RELATED = 2


def _slip(word: str, known: set[str]) -> str | None:
    """A slip of a tag word; a longer word that merely begins with one ("Moodle" is not #mood, "card" not #car) is
    another word, unless it only doubles the last letter."""
    from tessellate.ai import meaning

    folded = meaning.fold_typo(word, known)
    return None if folded and word.startswith(folded) and word[len(folded):] not in ("", folded[-1]) else folded


def _opening(content: str) -> set[int]:
    """Where the note's first words start."""
    return {found.start() for found in itertools.islice(re.finditer(r"\w+", content), OPENING_WORDS)}


def _related_words(content: str) -> list[re.Match]:
    """The words of `content` that may name a tag they do not say: those that open it, a name and one of the family."""
    from tessellate.ai import related_terms

    opening = _opening(content)
    return [
        found for found in _SLIP_WORD.finditer(content)
        if (word := found.group(0).lower()) not in plain_words.EVERYDAY
        and (found.start() in opening or found.group(0)[0].isupper() or not _KIN.isdisjoint(related_terms.forms(word)))
    ]


def _slips_as_tags(content: str, docs: list, related: bool = False) -> str:
    """`content` with a slip of a tag's word read as that word: "Japn trip"
    is #japan's (L-general-182), by the same fold as a search word
    (`meaning.fold_typo`: never a word of the language or the person's own);
    and a word that only names what a tag's word names ("Kyoto trip" is
    #japan's, "Jogging" #running's) is read as that tag word
    (`related_terms`, L-general-187), when `related`. The words that open a note
    also read as the tag of the topic it is a term of ("Probability homework"
    is #statistics', L-general-432); a topic's term mid-line ("keep for the
    warranty") names only what it is about, never the note. Past the opening words only a name or
    one of the family is read so ("the flight to Hiroshima" is #japan's, "my cousins" #family's): "food" in a budget and "paper" in the recycling are not what
    those notes are about, and "Call the lender" is not a meeting (audit 2026-12-22)."""
    from tessellate.ai import related_terms

    words_of = [tag_words(tag) for tag in _carried(docs)]
    known = {word for words in words_of for word in words}
    #: A tag word in its bases too ("running" is held as "run"), so the lists' words meet it.
    by_form = {form: word for word in sorted(known) for form in related_terms.forms(word)}
    #: A related word is weaker than a said one, so it never completes a phrase tag ("thought" and "tools" are not #app idea).
    single = {words[0] for words in words_of if len(words) == 1}
    by_form = {form: word for form, word in by_form.items() if word in single}

    opening = _opening(content)
    named = {found.start() for found in _related_words(content)} if related else set()

    def related_tag_word(word: str, opens: bool) -> str | None:
        if word in known or any(form in known for form in related_terms.forms(word)):
            return None
        names = related_terms.related(word) if opens else related_terms.close(word)
        return next((by_form[f] for w in names[:NEAREST_RELATED] for f in related_terms.forms(w) if f in by_form), None)

    def read(found: re.Match) -> str:
        word = found.group(0)
        folded = _slip(word.lower(), known) or (related_tag_word(word.lower(), found.start() in opening) if found.start() in named else None)
        return word if not folded else (folded.capitalize() if word[0].isupper() else folded)

    return _SLIP_WORD.sub(read, content)


def _choose(ask: _Ask, vocab: _Vocab, ranked: list[str], own: set[str], have: list[str]) -> list[str]:
    """The ranked keys worth offering, in order. Not said outright, a tag
    needs a vote of its own (a folded word, a phrase only it names), not just
    its neighbours', and no sibling the note does say."""
    have_keys = {_key(tag) for tag in have}
    said = [key for key in [*ranked, *have_keys] if key in vocab.spelled and _said_outright(ask, vocab.spelled[key])]
    taken: list[str] = []
    for key in grounded_keys(ask.content, ranked, vocab.spelled):
        if not _said_outright(ask, vocab.spelled[key]) and (key not in own or _rides_a_sibling(ask, vocab, key, said)):
            continue
        if not _subsumed(key, taken, have_keys):
            taken.append(key)
    return taken


def grounded_keys(content: str, keys: list[str], vocabulary: dict[str, str]) -> list[str]:
    kept = set(grounded(content, [vocabulary[key] for key in keys], limit=len(keys)))
    return [key for key in keys if vocabulary[key] in kept]


def filled(session: Session, content: str, tags: list[str], have: list[str], limit: int = TAG_LIMIT) -> list[str]:
    """`tags` (the notebook's own, a model's) with any room left filled by
    subjects the notebook has never tagged (B80), then by the note's own
    rare words (`own_words`, L-general-604)."""
    room = limit - len(tags)
    if room <= 0:
        return tags
    out = [*tags, *new_topics(session, content, [*have, *tags])[:room]]
    room = limit - len(out)
    return [*out, *own_words(session, content, [*have, *out])[:min(room, OWN_WORDS_MAX)]] if room > 0 else out


#: At most this many tags come from the note's own words; the rest of the
#: room is the notebook's, whose tags the person already chose.
OWN_WORDS_MAX = 2
#: A word in more than this share of the notebook's notes is not what sets
#: this note apart ("today", "meeting").
OWN_WORD_SHARE = 0.05
#: Said twice in many a note and about none of them ("false positive ... false negative", "Plan: ...").
_NOT_A_TAG = frozenset("true false plan alert script square metre metres point case side kind".split())
_OWN_WORD = re.compile(r"[^\W\d_]{4,}")


def own_words(session: Session, content: str, taken: list[str]) -> list[str]:
    """Tags from the note's own rare words (L-general-604: a golf note was
    offered pack topics, never "golf"): a word the note says at least twice,
    that few of the notebook's notes say, most said first. Never a name (a
    word only ever capitalised), never a sensitive subject's word, never one
    `taken` already holds."""
    said = _said_twice(content)
    if not said:
        return []
    lowered = {match.lower() for match in re.findall(r"\b[a-z][\w'-]*", lexical_filing.clean(content))}
    skip = {_key(tag) for tag in taken} | stems([word for tag in taken for word in tag_words(tag)])
    barred = _sensitive_words(content) | _common_words(session, said)
    words = [
        word for word in said
        if word not in barred and word not in plain_words.EVERYDAY and word not in _NOT_A_TAG and _key(word) not in skip and not (stems([word]) & skip)
        and any(form.startswith(word[:4]) for form in lowered)
    ]
    text = lexical_filing.clean(content).lower()
    return [filing_noise.said_as(word, text) for word in sorted(words, key=lambda word: -said[word])]


def _said_twice(content: str) -> dict[str, int]:
    """The note's candidate words (`_OWN_WORD`) it says at least twice, with their counts."""
    said: dict[str, int] = {}
    for word in lexical_filing.note_words(content):
        if _OWN_WORD.fullmatch(word):
            said[word] = said.get(word, 0) + 1
    return {word: n for word, n in said.items() if n >= 2}


def _sensitive_words(content: str) -> set[str]:
    """The words of the sensitive subjects' phrases `content` says: never offered as its own tags."""
    from tessellate.ai import taxonomy

    sensitive = taxonomy.sensitive_topics()
    return {
        part for topic, phrases in _read(content).hits.items() if topic in sensitive
        for phrase in phrases for part in lexical_filing.tokens(phrase)
    }


def _common_words(session: Session, said: dict[str, int]) -> set[str]:
    """The words of `said` that too many of the notebook's tagged notes say to tell a note apart."""
    with lexical_filing._corpus_lock:
        corpus = lexical_filing._corpus_for(session)
        total = corpus.totals["tagged"] or 1
        return {word for word in said if corpus.frequency["tagged"].get(word, 0) > max(2, OWN_WORD_SHARE * total)}


def _named_topics(content: str) -> dict[str, int]:
    """The pack's topics `content` names in enough different phrases, with
    their phrase counts; a sensitive subject is left out, and so is a generic
    one (Education) when the note names a subject of its own."""
    from tessellate.ai import taxonomy

    sensitive = taxonomy.sensitive_topics()
    named = {
        topic: len(set(phrases)) for topic, phrases in _read(content).hits.items()
        if topic not in sensitive and not re.search(r"[&/]", topic) and len(set(phrases)) >= NEW_TOPIC_PHRASES
    }
    #: Every note in a student's notebook is "education": it is offered only
    #: when the note names no subject of its own (Mathematics, Biology).
    if any(topic not in GENERIC_TOPICS for topic in named):
        named = {topic: n for topic, n in named.items() if topic not in GENERIC_TOPICS}
    return named


def _topic_tag(topic: str) -> str:
    return topic.casefold().replace(" ", "-")


def new_topics(session: Session, content: str, taken: list[str]) -> list[str]:
    """Tags for the subjects `content` names (the pack's topics, in at least
    `NEW_TOPIC_PHRASES` different phrases, most phrases first) that the
    notebook has not used and `taken` does not hold: the new-tag suggestions
    with no model to coin one. A sensitive subject (an illness, a debt) is
    never offered as a tag the person did not choose."""
    named = _named_topics(content)
    if not named:
        return []
    with lexical_filing._corpus_lock:
        scope = lexical_filing._scope(session)
        used = {_key(tag) for doc in lexical_filing._corpus_for(session).docs.values() if scope(doc) for tag in doc.tags}
    skip = used | {_key(tag) for tag in taken}
    tags = [_topic_tag(topic) for topic in sorted(named, key=named.get, reverse=True)]
    return [tag for tag in tags if _key(tag) not in skip]


def merged(first: list[str], then: list[str], have: list[str], limit: int = TAG_LIMIT) -> list[str]:
    """A model's grounded tags, then the engine's, one spelling each, none
    the note has."""
    out: list[str] = []
    seen = {_key(tag) for tag in have}
    for tag in [*first, *then]:
        if _key(tag) not in seen:
            seen.add(_key(tag))
            out.append(tag)
    return out[:limit]


