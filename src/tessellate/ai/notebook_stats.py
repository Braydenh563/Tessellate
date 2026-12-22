"""Questions about the *shape* of the notebook, answered from SQL.

Asked for directly: *"enhance the semantic search so it can pick up stuff like
if I ask 'what are my most common tags', or maybe 'categories with the most
notes'."*

**Retrieval cannot answer these, and that is not a tuning problem.** Semantic
search finds the notes most *like* a question. "What are my most common tags"
is not like any note, it is a question about the collection, and the honest
answer is a count, not a passage. Before this, such a question went through
retrieval, came back with five arbitrary notes, and the model was told to
answer using only those: so it either declined or invented a ranking from a
five-note sample. Both are worse than saying nothing.

So these are answered by counting, which is what a database is for. Three
properties fall out of that and they are the point:

- **It is exact.** "You have 47 notes" is a fact, not a model's impression.
- **It is instant.** No inference, so it works with the model stopped.
- **It cannot hallucinate.** The numbers come from rows.

The model still gets to *phrase* the answer when it is running (see
`routes_chat`), but the facts are computed here and passed to it, so what it
can do is write a sentence around numbers it did not choose.

Deliberately a heuristic matcher rather than a model call, for exactly the
reason `intent.py` gives about its own classifier: it runs on every message, so
it has to be instant and predictable, and anything it is not sure about falls
through to ordinary retrieval, the worst case is the behaviour that was there
before.
"""

from __future__ import annotations

import contextvars
import copy
import difflib
import re
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session, aliased

from tessellate.ai import composer_frame, note_recency, plain_words, spelling, stats_ranked
from tessellate.ai.recognise_questions import stats_is_subject
from tessellate.ai.stat_answer import StatAnswer, _plural, _tags_of, _visible  # noqa: F401
from tessellate.core.database import Category, Entry, EntryLink, EntryRevision, Reminder, utcnow, writes
from tessellate.core.read_scope import scope
from tessellate.entry import manager
from tessellate.entry import private_board
from tessellate.repo import study as study_repo

#: How many rows a "top N" answer lists. Ten is a glance; fifty is a report
#: nobody reads in a chat bubble, and the next question ("show me all of
#: them") has the Library for an answer.
TOP_N = 10


# --- the questions -----------------------------------------------------------
#
# Each pattern is anchored on the *thing being asked about* rather than on a
# whole sentence shape, because people phrase these a dozen ways ("my most
# common tags", "which tags do I use most", "top tags") and a sentence-shaped
# regex catches one of them.

_TAG_WORDS = r"tags?"
_CATEGORY_WORDS = r"categor(?:y|ies)|folders?|spaces?"
_MOST = r"most|top|common|commonest|frequent|popular|biggest|largest|main"
_LEAST = r"fewest|least|smallest|fewer|emptiest|lowest"
_COUNT = r"how many|how much|number of|count (?:of|my|the)|total"


#: **Every word the matchers below actually look for.**
#:
#: Reported: *"the stats semantic search needs to be improved and also it
#: doesnt account for spelling mistakes."* It did not, and could not: every
#: matcher is a regex over literal words, so "catagories", "docuemnts" and
#: "orphens" matched nothing at all and the question fell through to ordinary
#: retrieval: which, as this module's own docstring explains, is exactly the
#: case retrieval answers badly. A typo therefore produced the *worst*
#: available answer rather than a slightly worse one.
#:
#: Written out rather than scraped from the patterns above. Scraping a regex
#: for its literals means parsing regex syntax, and the list would silently
#: lose a word the day someone writes one inside a group this parser does not
#: understand: the "a policy silently refusing the work" shape. A test asserts
#: the two stay in step instead.
_VOCABULARY = (
    "tag tags category categories folder folders space spaces "
    "most top common commonest frequent popular biggest largest main "
    "many much number count total "
    "note notes notebook document documents "
    "untagged tagged missing without "
    "linked links link connected connect unlinked orphan orphans orphaned "
    "busiest active time date day week weeks month months year recent "
    "longest shortest biggest words written writing wordcount "
    "stale forgotten untouched abandoned "
    "together alongside pairs pair "
    "statistics stats"
).split()

#: Words shorter than this are left alone. "tp" is not a typo for "top" in any
#: useful sense: it is as close to "to", "up" and "tag", and correcting it
#: guesses at the user's meaning rather than fixing their spelling.
_SPELLING_MIN_LENGTH = 4

#: How alike a word has to be before it is treated as a misspelling.
#: `difflib`'s ratio, so 0.8 is roughly "one edit in five characters", 
#: "catagories"/"categories" and "docuemnts"/"documents" pass, while "notepad"
#: and "notebook" (0.67) do not, which is the pair that matters: correcting a
#: real word into a different real word is worse than not correcting it.
_SPELLING_CUTOFF = 0.8


def _transposition_of(word: str, known: set[str]) -> str | None:
    """The vocabulary word this is one swapped pair of letters away from.

    Handled separately because `difflib` underrates exactly this typo, which is
    the most common one there is: "tgas"/"tags" scores 0.750 and "notse"/
    "notes" 0.800, both at or under the cutoff, while "task"/"tags", which
    must *not* be corrected ("how many tasks do I have" is a different
    question), also scores 0.750. So the cutoff cannot be lowered to catch
    transpositions without also catching that, and this closes the gap exactly
    rather than approximately.
    """
    for i in range(len(word) - 1):
        swapped = word[:i] + word[i + 1] + word[i] + word[i + 2:]
        if swapped in known:
            return swapped
    return None


def _despell(text: str) -> str:
    """The message with near-misses of the vocabulary corrected.

    Runs on every message this module sees, which is why it is `difflib` over a
    fixed 60-word list rather than a spell-checker: it is bounded, it needs
    nothing installed, and a word that is already in the vocabulary is returned
    untouched without any comparison at all.

    Only the *matcher's* copy of the message is corrected, the user's question
    is never rewritten anywhere they can see it, so a wrong correction costs at
    most a fallthrough to retrieval, which is what would have happened anyway.
    """
    known = set(_VOCABULARY)

    def fix(match: re.Match) -> str:
        word = match.group(0)
        #: A word the dictionary lists is meant: "estates" is 0.83 close to
        #: "stats" and turned a history question into a note count.
        if len(word) < _SPELLING_MIN_LENGTH or word in known or spelling.is_word(word, strict=True):
            return word
        swap = _transposition_of(word, known)
        if swap:
            return swap
        close = difflib.get_close_matches(word, _VOCABULARY, n=1, cutoff=_SPELLING_CUTOFF)
        return close[0] if close else word

    # `\w+` rather than splitting on spaces: "categories," and "tags?" have to
    # be corrected without their punctuation travelling into the comparison.
    return re.sub(r"[a-z]+", fix, text)


def _asks(text: str, *patterns: str) -> bool:
    return all(re.search(pattern, text) for pattern in patterns)


def looks_like_a_question_about_the_notebook(message: str) -> bool:
    """Cheap pre-filter: is this worth running the matchers over at all?"""
    text = _despell((message or "").lower())
    #: "how many words is test-checklist" measures that item, not the notebook (L-chat-744).
    if _WORDS_OF_A_NAME.match(text):
        return False
    return bool(
        re.search(_TAG_WORDS, text)
        or re.search(_CATEGORY_WORDS, text)
        or re.search(r"\bnotes?\b|\bdocuments?\b|notebook|\b(?:white)?boards?\b|\b(?:mind ?)?maps?\b", text)
        #: The topics added alongside the spelling pass. Without these the
        #: pre-filter rejected "how many words have I written" before any
        #: matcher saw it: a question the module now answers exactly, refused
        #: by the gate in front of it. That is this repo's "a policy silently
        #: refusing the work" shape, and it was caught by the test for the new
        #: matcher rather than by reading the code.
        or re.search(r"\bwords?\b|word ?count|writ(?:ten|ing)|\bwr(?:ite|ote)\b", text)
        or re.search(r"stale|forgotten|untouched|abandoned", text)
        or re.search(r"\b(?:compare|versus|vs\.?)\b.*\b(?:this|last|previous)\s+(?:week|month|year)\b", text)
        or re.search(r"^what (?:are|were) (?:my |the )?(?:main |biggest |top |common |recurring )?(?:themes|topics|subjects|areas)\b", text)
        or stats_is_subject(text)
        or re.search(r"\bmost (?:common |frequent |popular )?(?:topics|subjects|themes)\b|\b(?:top|commonest) (?:topics|subjects|themes)\b", text)
        #: The ask the composer itself offers ("which was my busiest month") names no note (L-chat-337).
        or re.search(r"\b(?:busiest|most active)\s+(?:month|week|year)\b|\bwhich\s+(?:month|week|year)\b.*\b(?:most|busiest)\b", text)
        or re.search(r"\b(?:how many|number of|count of|total) links\b", text)
        or re.search(r"\b(?:pinned|archived|checklists?|reminders?|unticked|unchecked|tasks?)\b", text)
    )


def by_order(message: str, session: Session) -> StatAnswer | None:
    """"The first note I wrote", "my 5th note": read off the creation column
    (INBOX 1345 b), on the raw words since the spelling pass rewrites "first"."""
    from tessellate.ai import note_order

    placed = note_order.read(message or "")
    return None if placed is None else StatAnswer("note-order", note_order.say(session, placed)[0])


def answer_chat(message: str, session: Session, as_of: date | None = None, now: datetime | None = None) -> StatAnswer | None:
    """What the Chat counts: an ordinal question first, then the shape of the notebook.
    With `as_of` (time travel) only the overview is answered, as that day's notebook (R3-32)."""
    if as_of is not None:
        return _coverage_as_of(message, session, as_of)
    return by_order(message, session) or answer(message, session, now)


def _coverage_as_of(message: str, session: Session, day: date) -> StatAnswer | None:
    """"What is in my notebook" as it stood at the end of `day`: the count and span of the notes written by then."""
    text = _despell((message or "").strip().lower())
    if not _COVERAGE.match(text.rstrip("?!. ")) or note_recency.is_recency_ask(text):
        return None
    made = sorted(value for value in session.scalars(_visible(select(Entry.created_at)).where(Entry.created_at <= datetime.combine(day, time.max))).all() if value)
    when = f"{day.day} {day:%B %Y}"
    if not made:
        return StatAnswer("coverage-as-of", f"You had no notes on {when}.")
    return StatAnswer("coverage-as-of", f"On {when} you had {_plural(len(made), 'note')}{_span_words(made)}.", [{"label": "notes", "count": len(made)}])


#: The clock one answer reads (`answer(now=...)`), so a window like "this week" is the caller's day, not the real one.
_NOW: contextvars.ContextVar = contextvars.ContextVar("stats_now", default=None)


def _now() -> datetime:
    given = _NOW.get()
    return utcnow() if given is None else (given if given.tzinfo else given.astimezone()).astimezone(timezone.utc)


def answer(message: str, session: Session, now: datetime | None = None) -> StatAnswer | None:
    """The computed answer to this question, or None to fall through to search."""
    token = _NOW.set(now)
    try:
        return _answer(message, session)
    finally:
        _NOW.reset(token)


_WORDS_OF_A_NAME = re.compile(r"^(?:(?:please|can you|could you|hey|ok|so)[, ]+)*(?:how many words (?:is|are in|in|does)|what(?:'s| is) the word count of)\s+(?!(?:my|the|all|every|each|this|that|these|those|total|our)\b|notes?\b|documents?\b)\S")


def _answer(message: str, session: Session) -> StatAnswer | None:
    #: Spelling is fixed once, here, and every matcher below sees the corrected
    #: text: including `_recent_count`, which reads the string itself.
    text = _despell((message or "").strip().lower())
    if not text or not looks_like_a_question_about_the_notebook(text):
        return None

    from tessellate.ai import notebook_compare

    if compared := notebook_compare.answer(text, session, _now(), sys.modules[__name__]):
        return compared
    for ask, reader in _FIRST_RULES:
        if ask(text):
            return reader(session)
    counted = _counted(text, message, session) if re.search(_COUNT, text) else None
    if counted is not None:
        return counted
    for ask, reader in _COUNT_RULES:
        if ask(text):
            return reader(session)
    totalled = _total_or_window_count(text, session)
    if totalled is not None:
        return totalled
    if (spanned := _subjects_in_span(text, session)) is not None:
        return spanned
    for ask, reader in _LATER_RULES:
        if ask(text):
            return reader(session)
    return _whole_notebook(text, session)


def _total_or_window_count(text: str, session: Session) -> StatAnswer | None:
    """The notebook's note count, or the count over a window, when no subject
    follows the count; None otherwise."""
    #: "How many notes are about Harbor" counts the notes on a subject, which
    #: retrieval finds and the composer counts ("At least four of your notes
    #: mention Harbor"); answering it "You have 77 notes" dropped the subject
    #: (engine probe P5).
    #: A count over a window ("how many notes did I write this week") is the
    #: window's count, never the notebook's total: the window is read by
    #: `ai/recognise.py` (CHAT_PLAN decision 46), so "in March" and "since
    #: Friday" count too.
    window = _window(text) if re.search(_COUNT, text) else None
    #: "notes I wrote on Tuesday" ends on its window, not a subject: the "on" is
    #: the day's, so the window is taken out before looking (L-world-class-937).
    bare = re.sub(re.escape(window[2].lower()) + r"\W*$", "", text) if window else text
    if window is not None and not _SUBJECT_AFTER.search(bare):
        return _recent_words(session, window) if _WORDS_ASKED.search(text) else _recent_count(session, window)
    if _asks(text, _COUNT, r"\bnotes?\b") and not _SUBJECT_AFTER.search(text):
        return _note_count(session)
    return None


def _counted(text: str, message: str, session: Session) -> StatAnswer | None:
    """A count of notes narrowed by a filter or named by a category or tag, or
    of boards and maps, reminders and open items; None for the rest."""
    from tessellate.ai import notebook_kind_counts, notebook_tasks, recognise

    #: "how many private notes", "how many notes in the bin": the kind is the question, not the total (L-general-469).
    if kind := notebook_kind_counts.answer(text, session):
        return StatAnswer(*kind)
    #: "how many notes have the word Lisbon" counts the notes that hold it; it
    #: said the notebook's total, with the subject dropped (round 1 D4).
    if holding := _held_word(text, message):
        return _mention_of(holding, session)
    tasks = None if _SUBJECT_AFTER.search(text) else notebook_tasks.answer(text, session, _now(), _visible, recognise.ahead_window(text))
    if tasks is not None:
        return StatAnswer(*tasks[:2], tasks[2])
    if re.search(r"\bnotes?\b|\b(?:pinned|archived|checklists?)\b", text):
        return _narrowed_count(text, message, session) or _named_count(text, session) or _mention_count(text, session)
    if re.search(r"\b(?:white)?boards?\b|\b(?:mind ?)?maps?\b", text):
        return _board_count(session, text)
    return None


def _narrowed_count(text: str, message: str, session: Session) -> StatAnswer | None:
    """A count narrowed by link state, tag or category (and a window with
    them), `ai/notebook_filters.py`; None when nothing narrows it."""
    from tessellate.ai import notebook_filters

    names = list(session.scalars(select(Category.name)))
    narrowed = notebook_filters.read(text, message or "", names, _window(text), lambda value: _window(value) is not None)
    said = notebook_filters.count(session, narrowed, _visible)
    return None if said is None else StatAnswer("filtered-count", said[0], said[1])


def _whole_notebook(text: str, session: Session) -> StatAnswer | None:
    """Questions about the notebook as a whole. "What do my notes cover so far",
    "what's in my notebook", "an overview of my notes": never a search for the
    word "cover" (owner, 2026-10-17). "Stats" and "statistics" only for the
    figures: "summary" and "overview" of a subject ask for the notes' content
    ("a summary of the trip"), which the composer answers."""
    #: "What have I written lately" asks for the newest notes (INBOX 441, 1590), not the topics covered.
    if _COVERAGE.match(text.rstrip("?!. ")) and not note_recency.is_recency_ask(text):
        return _coverage(session)
    if stats_is_subject(text) and not _a_note_is_named(text, session):
        return _general_stats(session)
    return None


def _a_note_is_named(text: str, session: Session) -> bool:
    """The bare word is a live note's title ("statistics" over a note headed Statistics): the note, not the
    figures, is what was asked for (L-chat-2233). "Show my stats" names no note, so it stays the overview."""
    word = text.strip().rstrip("?!. ").lower()
    if not re.fullmatch(r"stat(?:istic)?s", word):
        return False
    for (content,) in session.execute(_visible(select(Entry.content))).all():
        first = next((ln for ln in str(content or "").splitlines() if ln.strip()), "")
        if first.lstrip("# ").strip().lower() == word:
            return True
    return False


#: A count of notes narrowed to a subject: "notes about X", "notes that
#: mention X", "notes tagged X", "notes on X".
_SUBJECT_AFTER = re.compile(r"\bnotes?\b.*\b(?:about|mention(?:s|ing)?|tagged|on)\s+\S")

#: Words that say nothing about what a note is about, left out of the most
#: written-about words: function words and the ones every note shares.
_PLAIN = plain_words.PLAIN


def _no_repeats(notes: int) -> str:
    """No word is shared yet: "more than one of your 1 note" is not a sentence."""
    if notes == 1:
        return "You have only one note, so no word comes up in more than one yet."
    return f"No word comes up in more than one of your {_plural(notes, 'note')} yet."


def _tag_subjects(rows: list) -> StatAnswer | None:
    tags = Counter(tag for raw, _content in rows for tag in set(_tags_of(raw)))
    if len(tags) < 2:
        return None
    top = tags.most_common(5)
    listed = ", ".join(f"{tag} ({_plural(n, 'note')})" for tag, n in top)
    return StatAnswer("subjects", f"By your tags, you write most about {listed}.", [{"label": t, "count": n} for t, n in top])


def _word_subjects(rows: list) -> StatAnswer:
    words: Counter[str] = Counter()
    for _raw, content in rows:
        words.update({w for w in re.findall(r"[a-z][a-z'-]{2,}", str(content or "").lower()) if w not in _PLAIN})
    top = [(w, n) for w, n in words.most_common(5) if n >= 2]
    if not top:
        return StatAnswer("subjects", _no_repeats(len(rows)))
    listed = ", ".join(f"“{w}” ({_plural(n, 'note')})" for w, n in top)
    return StatAnswer("subjects", f"The words the most notes use are {listed}.", [{"label": w, "count": n} for w, n in top])


def _top_subjects(session: Session, window: tuple[datetime, datetime, str] | None = None) -> StatAnswer:
    """What the notebook is most about, by what it is filed under first (its
    tags, then its categories) and, with neither, by the words the most notes
    use (engine probe P7: "what did I write most about" listed the newest
    notes). Every figure is a count of notes; a span asked ("this month") is
    the notes written in it, said first (L-chat-485)."""
    query = select(Entry.tags, Entry.content)
    if window is not None:
        query = query.where(Entry.created_at >= window[0], Entry.created_at <= window[1])
    rows = session.execute(_visible(query)).all()
    if not rows:
        return StatAnswer("subjects", f"You wrote no notes {window[2]}." if window else "There are no notes to read yet.")
    got = _tag_subjects(rows) or _word_subjects(rows)
    if window is None:
        return got
    return StatAnswer("subjects", f"{window[2][:1].upper()}{window[2][1:]}, {got.text[:1].lower()}{got.text[1:]}", got.facts)


def _subjects_in_span(text: str, session: Session) -> StatAnswer | None:
    """"What did I write about most this month" keeps its month (L-chat-485)."""
    span = _window(text) if _asks(text, *_MOST_ABOUT) else None
    return _top_subjects(session, span) if span else None


def _top_tags(session: Session) -> StatAnswer:
    rows = session.scalars(_visible(select(Entry.tags))).all()
    counts = Counter(tag for raw in rows for tag in _tags_of(raw))
    if not counts:
        return StatAnswer("tags", "You have not tagged any notes yet.")
    top = counts.most_common(TOP_N)
    lead = [tag for tag, n in top if n == top[0][1]]
    return StatAnswer(
        "tags",
        f"Your most-used tags: {stats_ranked.leads(lead, top[0][1], len(rows), 'tag')} That is across {_plural(len(counts), 'distinct tag')}.",
        stats_ranked.ranked(session, "tag", top, len(rows)),
    )


def _top_categories(session: Session) -> StatAnswer:
    rows = session.execute(
        _visible(
            select(Category.name, func.count(Entry.id))
            .join(Category, Category.id == Entry.category_id)
            .group_by(Category.name)
        ).order_by(func.count(Entry.id).desc()).limit(TOP_N)
    ).all()
    if not rows:
        return StatAnswer("categories", "None of your notes are filed in a category yet.")
    total = stats_ranked.total_notes(session)
    lead = [name for name, n in rows if n == rows[0][1]]
    return StatAnswer("categories", stats_ranked.leads(lead, rows[0][1], total, "category"), stats_ranked.ranked(session, "category", list(rows), total))


def _bottom_categories(session: Session) -> StatAnswer:
    """The category (or the tied ones) holding the fewest notes: the other end of `_top_categories` (L-chat-744)."""
    rows = session.execute(
        _visible(select(Category.name, func.count(Entry.id)).join(Category, Category.id == Entry.category_id).group_by(Category.name))
    ).all()
    if not rows:
        return StatAnswer("categories", "None of your notes are filed in a category yet.")
    low = min(n for _, n in rows)
    names = sorted(name for name, n in rows if n == low)
    where = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return StatAnswer(
        "categories",
        f"The fewest notes, {low}, {'sits' if len(names) == 1 else 'sit'} in {where}.",
        [{"label": name, "count": n} for name, n in sorted(rows, key=lambda r: (r[1], r[0]))[:TOP_N]],
    )


def _link_count(session: Session) -> StatAnswer:
    """How many links join the counted notes (a link to a binned or private note is not counted)."""
    near, far = aliased(Entry), aliased(Entry)
    query = select(func.count(EntryLink.id)).join(near, near.id == EntryLink.source_entry_id).join(far, far.id == EntryLink.target_entry_id)
    for end in (near, far):
        query = query.where(end.deleted_at.is_(None), end.is_private.is_(False), end.is_board.is_(False))
    total = session.scalar(query) or 0
    return StatAnswer("link-count", f"You have {_plural(total, 'link')} between your notes.", [{"label": "links", "count": total}])


def _untagged(session: Session) -> StatAnswer:
    rows = session.scalars(_visible(select(Entry.tags))).all()
    without = sum(1 for raw in rows if not _tags_of(raw))
    facts = [{"label": "untagged", "count": without}, {"label": "total", "count": len(rows)}]
    if not rows:
        return StatAnswer("untagged", "You have no notes yet.", facts)
    if not without:
        return StatAnswer("untagged", "Every note has a tag.", facts)
    return StatAnswer(
        "untagged",
        f"{_plural(without, 'note')} out of {len(rows)} {'has' if without == 1 else 'have'} no tags."
        " Filing those would make them much easier to find.",
        facts,
    )


def _tag_count(session: Session) -> StatAnswer:
    rows = session.scalars(_visible(select(Entry.tags))).all()
    distinct = {tag for raw in rows for tag in _tags_of(raw)}
    return StatAnswer(
        "tag-count",
        f"You are using {_plural(len(distinct), 'distinct tag')}." if distinct else "You are not using any tags yet.",
        [{"label": "tags", "count": len(distinct)}],
    )


def _category_count(session: Session) -> StatAnswer:
    total = session.scalar(select(func.count(Category.id))) or 0
    return StatAnswer(
        "category-count",
        f"You have {_plural(total, 'category')}.".replace("categorys", "categories"),
        [{"label": "categories", "count": total}],
    )


def _notes_per_category(session: Session) -> StatAnswer:
    rows = session.execute(
        _visible(
            select(Category.name, func.count(Entry.id))
            .join(Category, Category.id == Entry.category_id)
            .group_by(Category.name)
        ).order_by(func.count(Entry.id).desc(), Category.name)
    ).all()
    if not rows:
        return StatAnswer("categories", "None of your notes are filed in a category yet.")
    total = stats_ranked.total_notes(session)
    return StatAnswer("categories", f"Notes per category: {stats_ranked.each(list(rows))}.",
                      stats_ranked.ranked(session, "category", list(rows), total))


def _at(window: tuple | None) -> str:
    """The window of a count, as its recount reads it: "@2026-11-01T00:00:00..2026-11-30T23:59:59"."""
    return f"@{window[0].isoformat()}..{window[1].isoformat()}" if window else ""


#: "How many notes mention Harbor" counts the word, wherever it is written; the tag of that name is on fewer (audit 1222).
_MENTIONS = re.compile(r"\b(?:mention\w*|contain\w*|refer(?:s|ring)? to|talk(?:s|ing)? about|say|says|saying)\b")


def _named_count(text: str, session: Session) -> StatAnswer | None:
    """"How many travel notes" / "how many notes are in Work": the count for
    one category or tag the question names, or None when it names neither.
    A window in the question ("gym notes this month") counts only the notes
    written in it."""
    if _MENTIONS.search(text):
        return None
    window = _window(text)
    in_window = (lambda q: q.where(Entry.created_at >= window[0], Entry.created_at <= window[1])) if window else (lambda q: q)
    said = f" {window[2]}" if window else ""
    names = session.execute(
        _visible(in_window(select(Category.name, func.count(Entry.id)).join(Category, Category.id == Entry.category_id).group_by(Category.name)))
    ).all()
    for name, n in sorted(names, key=lambda r: -len(r[0])):
        if re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", text):
            return StatAnswer("category-count", f"You have {_plural(n, 'note')} in {name}{said}.", [{"label": name, "count": n, "source": f"category:{name}{_at(window)}"}])
    counts = Counter(tag.lower() for raw in session.scalars(_visible(in_window(select(Entry.tags)))).all() for tag in _tags_of(raw))
    for tag, n in sorted(counts.items(), key=lambda r: -len(r[0])):
        if re.search(rf"(?<!\w){re.escape(tag)}(?!\w)", text):
            return StatAnswer("tag-count", f"{_plural(n, 'note')} {'is' if n == 1 else 'are'} tagged {tag}{said}.", [{"label": tag, "count": n, "source": f"tag:{tag}{_at(window)}"}])
    return None


#: "how many work notes", "number of zebra notes": the word before "notes".
#: The text is read with single spaces, so nothing here runs over a run of them.
_WORD_NOTES = re.compile(r"\b(?:how many|number of|count|total)(?: of)?(?: (?:my|the|all|our|your))? ([a-z][a-z'-]{1,29}) notes?\b")
#: Words before "notes" that say which kind or how many, not what they say.
_KIND_WORDS = frozenset(
    """new newest old oldest recent latest last first total all my the your our any every some few many more most other another
    long longest short shortest big small empty blank private public deleted binned untitled titled tagged untagged linked unlinked
    pinned unpinned archived live active open closed done total saved written whole entire single separate different distinct
    unique individual personal""".split()
)


def _mention_count(text: str, session: Session) -> StatAnswer | None:
    """"How many work notes" when no tag or folder is called work: the notes
    whose title or text has the word, and the answer says so, so it is never
    read as the notebook's total. None when the word is a kind (new, long),
    a day or window, or the question names a subject after the notes."""
    found = _WORD_NOTES.search(" ".join(text.split()))
    word = found.group(1) if found else ""
    if not word or word in _KIND_WORDS or _SUBJECT_AFTER.search(text) or _window(word) is not None:
        return None
    return _mention_of(word, session)


#: "notes have the word Lisbon", "notes contain Lisbon", "notes with the phrase X".
_HOLDING = re.compile(
    r"\bnotes?\b(?: (?:do |did )?(?:i|we|you)(?: (?:write|make|take|add|save))?)? (?:have|has|contains?|holds?|with|including|containing|mention(?:s|ed|ing)?|refers? to|talks? about)(?:(?: (?:the|a))? (?:words?|terms?|phrases?)| (?!(?:the|a|an|any|no|tags?|categor\w+|links?|images?|checklists?|tasks?|titles?)\b)) ?([a-z0-9][\w'-]{1,29})$"
)
#: "How many notes mention oat milk": a name of a few words, never two joined by "and" nor a place or time after it.
_MENTIONING = re.compile(r"\bnotes?\b (?:mention(?:s|ed|ing)?|contains?) (?:(?:the|a|an|my) )?([a-z0-9][\w'-]*(?: (?!(?:and|or|in|on|from|since|before|after|about|but|with|this|last)\b)[\w'-]+){1,3})$")
#: "Sara comes up in how many notes", "in how many notes does Sara appear": the same count as "how many notes mention Sara" (R3-35).
_COMES_UP = re.compile(r"^(?:([a-z0-9][\w'-]{1,29}) (?:comes|come|shows|appears|turns) up in how many notes|in how many notes (?:does|do) ([a-z0-9][\w'-]{1,29}) (?:come up|appear|show up|get mentioned))$")


#: What a note can hold that the app counts on its own ("how many notes have
#: reminders" is the reminders, not the word): never a word to find.
_HELD_KINDS = frozenset(
    """reminders photos pictures images attachments files documents boards maps comments subtasks checklists tasks todos links backlinks
    tags categories folders titles dates deadlines events highlights drawings audio recordings voice videos""".split()
)
#: A day or a stretch of time after "have": a window, not a word.
_HELD_TIMES = frozenset("today yesterday tomorrow tonight now week weekend month year morning afternoon evening".split())


def _quoted_word(text: str, message: str) -> str:
    """A quoted word in an ask about notes; "" when there is none."""
    #: 'how many notes did I write with "test"' said the total: the quotes hid the word (the owner, 2026-12-13).
    quoted = re.search(r'["\u201c]([^"\u201d]{1,60})["\u201d]', message or "")
    return quoted.group(1).strip() if quoted and re.search(r"\bnotes?\b", text) else ""


def _counted_word(word: str) -> bool:
    """True when `word` is a day, a window or a kind the app counts, not a word to look for."""
    low = word.lower()
    return low in _KIND_WORDS or low in _HELD_TIMES or low.rstrip("s") in _HELD_KINDS or low in _HELD_KINDS or _window(word) is not None


def _held_word(text: str, message: str) -> str:
    """The word "how many notes have the word Lisbon?" asks for, as the person
    typed it; "" when the ask is a day, a window or a kind the app counts."""
    quoted = _quoted_word(text, message)
    if quoted:
        return quoted
    flat = " ".join(text.split()).rstrip(" ?.!")
    found = _HOLDING.search(flat) or _MENTIONING.search(flat) or _COMES_UP.match(flat)
    word = (found.group(1) or found.group(2) if found and found.re is _COMES_UP else found.group(1)) if found else ""
    if not word or _counted_word(word):
        return ""
    #: The text was lowercased and spell-fixed to match; the word is said back as typed.
    typed = re.search(rf"(?<!\w){re.escape(word)}(?!\w)", message or "", re.I)
    return typed.group(0) if typed else word


def _mention_of(word: str, session: Session) -> StatAnswer:
    """How many notes hold `word`, said as that and never as the total; a name every note writes with a capital is said with it ("Tokyo")."""
    said = re.compile(rf"(?<!\w){re.escape(word)}(?:s|es)?(?!\w)", re.I)
    held = [m for body in session.scalars(_visible(select(Entry.content))) if (m := said.search(body or ""))]
    written = {m.group(0)[: len(word)] for m in held}
    n, word = len(held), min(written) if written and not any(w.islower() for w in written) else word
    said_n = f"{_plural(n, 'note')} mention{'s' if n == 1 else ''} {word}." if n else f"None of your notes mention {word}."
    return StatAnswer("mention-count", said_n, [{"label": word, "count": n}])


def _note_count(session: Session) -> StatAnswer:
    total = session.scalar(_visible(select(func.count(Entry.id)))) or 0
    return StatAnswer(
        "note-count",
        f"You have {_plural(total, 'note')}.",
        [{"label": "notes", "count": total}],
    )


def _board_count(session: Session, text: str) -> StatAnswer:
    """How many boards, or mind maps, the notebook holds (a map is a board
    whose settings say so)."""
    maps = bool(re.search(r"\bmaps?\b", text))
    rows = session.scalars(
        select(private_board.SETTINGS_COLUMN).where(
            Entry.is_board.is_(True), Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.archived_at.is_(None)
        )
    ).all()
    total = sum(1 for raw in rows if ('"type": "map"' in (raw or "") or '"type":"map"' in (raw or "")) == maps)
    word = "mind map" if maps else "board"
    return StatAnswer("board-count", f"You have {_plural(total, word)}.", [{"label": word + "s", "count": total}])


def _document_count(session: Session) -> StatAnswer:
    total = study_repo.plain_document_count(session)
    return StatAnswer(
        "document-count",
        f"You have {_plural(total, 'document')}.",
        [{"label": "documents", "count": total}],
    )


def _most_linked(session: Session) -> StatAnswer:
    """The notes at the centre of the graph.

    Counts both directions: a note everything points *at* is as central as one
    that points at everything, and a "best connected" answer that counted only
    outgoing links would rank the note you happened to write last.
    """
    counts: Counter[int] = Counter()
    for source, target in session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id)).all():
        counts[source] += 1
        counts[target] += 1
    if not counts:
        return StatAnswer("linked", "None of your notes are linked to each other yet.")
    top_ids = [entry_id for entry_id, _ in counts.most_common(TOP_N)]
    rows = session.scalars(_visible(select(Entry).where(Entry.id.in_(top_ids)))).all()
    by_id = {row.id: row for row in rows}
    facts = []
    for entry_id in top_ids:
        row = by_id.get(entry_id)
        if row is None:
            continue  # binned or private since the link was made
        facts.append(
            {
                "label": (row.content or "").strip().split("\n")[0][:60],
                "count": counts[entry_id],
                "id": row.id,
            }
        )
    if not facts:
        return StatAnswer("linked", "None of your visible notes are linked to each other yet.")
    listed = "; ".join(f"“{fact['label']}” ({fact['count']} links)" for fact in facts[:5])
    return StatAnswer("linked", f"Your most connected notes are {listed}.", facts)


def _orphans(session: Session) -> StatAnswer:
    linked: set[int] = set()
    for source, target in session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id)).all():
        linked.add(source)
        linked.add(target)
    ids = session.scalars(_visible(select(Entry.id))).all()
    alone = [entry_id for entry_id in ids if entry_id not in linked]
    facts = [{"label": "unlinked", "count": len(alone)}, {"label": "total", "count": len(ids)}]
    if not ids:
        return StatAnswer("orphans", "You have no notes yet.", facts)
    if not alone:
        return StatAnswer("orphans", "Every note is linked to another.", facts)
    return StatAnswer(
        "orphans",
        f"{_plural(len(alone), 'note')} out of {len(ids)} {'is' if len(alone) == 1 else 'are'} not linked to anything else.",
        facts,
    )


#: Written out rather than computed from the locale: this string is spoken back
#: to the user, and `%A` would follow the *server's* locale rather than theirs.
_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _busiest(session: Session) -> StatAnswer:
    rows = session.scalars(_visible(select(Entry.created_at))).all()
    if not rows:
        return StatAnswer("busiest", "There are no notes to look at yet.")
    days = Counter(_WEEKDAYS[value.weekday()] for value in rows if value)
    hours = Counter(value.hour for value in rows if value)
    day, day_n = days.most_common(1)[0]
    hour, _ = hours.most_common(1)[0]
    window = f"{hour:02d}:00–{(hour + 1) % 24:02d}:00"
    return StatAnswer(
        "busiest",
        f"You write most on {day}s ({_plural(day_n, 'note')}), and most often around {window}.",
        [{"label": name, "count": n} for name, n in days.most_common()],
    )


#: A month said in a question (lower-cased for reading) is written back with its capital.
_MONTH_WORD = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b")


def _window_words(words: str, grain: str, first: date, last: date | None = None) -> str:
    """How a counted window is said back: "in March 2026", "in the first week
    of October", "last summer", "on Friday", "from 24 to 30 September"."""
    low = words.lower()
    if low.startswith(("before ", "until ", "till ", "after ")):
        return words
    if grain == "day" and last not in (None, first):
        return _MONTH_WORD.sub(lambda m: m.group(0).capitalize(), words if low.startswith(("from ", "between ", "since ")) else "from " + words)
    if grain == "month" and (low.startswith(("in ", "during ")) or _MONTH_WORD.match(low)):
        return first.strftime("in %B %Y")
    if grain in ("season", "week", "half") and not low.startswith(("in ", "during ", "since ", "this ", "last ", "next ", "over ", "throughout ", "through ", "from ", "for ")):
        the = "" if low.startswith("the ") or (grain == "season" and re.search(r"\d{4}", low)) else "the "
        return "in " + the + words
    if not low.startswith(("in ", "since ", "on ", "this ", "last ", "today", "yesterday")):
        return ("in the " if low.startswith(("past ", "previous ")) else "on ") + words
    return words


def _window(text: str) -> tuple[datetime, datetime, str] | None:
    """(start, end, words) of the first day or span of days the question
    names, on the UTC calendar the notes are stamped with; None for none."""
    from tessellate.ai import recognise

    now = _now()
    for found in recognise.recognise(text, now=now, tense="past"):
        if found.rank or found.kind not in ("date", "range"):
            continue
        first, last, grain = found.value if found.kind == "range" else (found.value, found.value, "day")
        if not isinstance(first, date):
            continue
        words = _window_words(found.text.strip(), grain, first, last)
        start = datetime.combine(first, time(0), now.tzinfo)
        end = min(datetime.combine(last, time(23, 59, 59), now.tzinfo), now)
        return (start, end, words) if start < end else None
    return None


def _recent_count(session: Session, window: tuple[datetime, datetime, str]) -> StatAnswer:
    start, end, words = window
    total = (
        session.scalar(
            _visible(select(func.count(Entry.id)).where(Entry.created_at >= start, Entry.created_at <= end))
        )
        or 0
    )
    #: A window that ended before today is over, so it is "You wrote", not "You
    #: have written" (audit 1031 Z8: "You have written no notes last week").
    over = end.date() < _now().date()
    return StatAnswer(
        "recent-count",
        f"You {'wrote' if over else 'have written'} {_plural(total, 'note')} {words}.",
        [{"label": words, "count": total, "source": f"created{_at(window)}"}],
    )


#: "how many words did I write this week" asks for words; "notes with the word" does not.
_WORDS_ASKED = re.compile(r"\bhow many words\b|\bword ?count\b|\bwords (?:did|have) (?:i|we)\b")


def _recent_words(session: Session, window: tuple[datetime, datetime, str]) -> StatAnswer:
    """Words in the notes made in the window: the figure the Statistics table's row shows."""
    start, end, words = window
    texts = session.scalars(
        _visible(select(Entry.content).where(Entry.created_at >= start, Entry.created_at <= end))
    ).all()
    total = sum(_words(text) for text in texts)
    over = end.date() < _now().date()
    return StatAnswer(
        "recent-words",
        f"You {'wrote' if over else 'have written'} {total:,} word{'' if total == 1 else 's'} in {_plural(len(texts), 'note')} {words}.",
        [{"label": words, "count": total}, {"label": "notes", "count": len(texts), "source": f"created{_at(window)}"}],
    )


#: A note shorter than this is a fragment, a link, a phone number, a one-word
#: reminder: and listing the "longest" notes is only interesting against
#: things somebody actually wrote. Not a filter on the count, only on the list.
_LONGEST_MIN_CHARS = 40

#: How long a note has to go untouched to count as stale. Ninety days is one
#: quarter: long enough that a note you simply have not needed this month is
#: not on the list, short enough to still be actionable.
_STALE_DAYS = 90


def _word_count(session: Session) -> StatAnswer:
    """How much you have actually written.

    Counted in Python rather than in SQL because SQLite has no word-count
    function and the alternatives, `length(x) - length(replace(x, ' ', ''))`
    - count *spaces*, so they are off by one on every note and badly wrong on
    any note with double spacing or a list. A notebook is thousands of rows,
    not millions; this is a millisecond.
    """
    rows = session.scalars(_visible(select(Entry.content))).all()
    words = sum(composer_frame.note_words(row) for row in rows)
    if not rows:
        return StatAnswer("word-count", "There are no notes to count yet.")
    average = round(words / len(rows))
    return StatAnswer(
        "word-count",
        f"You have written about {words:,} words across {_plural(len(rows), 'note')}, "
        f"roughly {average} words a note.",
        [{"label": "words", "count": words}, {"label": "notes", "count": len(rows)}],
    )


def _has_title(content: str) -> bool:
    """A note has a title when its first line is a heading, or when the composer names the note by
    that line and it stands alone: all the note has ("Suica", G14 d), or over a new sentence or a list ("Standup notes",
    "Todo"), not over its own sentence carried on ("Suica" over "buy it at the airport"). Never a one-line sentence ("Just
    missed the bus": the composer names that one by its quoted first words, `composer_frame.name_of`)."""
    lines = [ln for ln in str(content or "").splitlines() if ln.strip()]
    if lines and lines[0].lstrip().startswith("#"):
        return True
    #: A first line the composer names the note by ("Standup notes" over its body, "Todo" over a list) is
    #: its title as much as a heading is (L-chat-481: both were listed as having none).
    alone = len(lines) == 1 or re.match(r"\s*(?:[-*#]|\d+[.)]|[A-Z])", lines[1]) is not None
    return bool(lines) and alone and not composer_frame.name_of({"content": content}).startswith("\u201c")


def _untitled(session: Session) -> StatAnswer:
    """The notes with no heading: they are named by their first words, which
    is the one thing a person might want to fix (audit 1030 Z36)."""
    rows = session.execute(_visible(select(Entry.id, Entry.content)).order_by(Entry.created_at.desc())).all()
    bare = [(note_id, content) for note_id, content in rows if not _has_title(content)]
    if not bare:
        return StatAnswer("untitled", "Every note has a title.")
    facts = [{"label": composer_frame.plain_snippet(content), "count": composer_frame.note_words(content), "id": note_id} for note_id, content in bare[:TOP_N]]
    return StatAnswer("untitled", f"{_plural(len(bare), 'note')} out of {len(rows)} {'has' if len(bare) == 1 else 'have'} no title. The newest {'is' if len(facts) == 1 else 'are'} listed below.", facts)


def _title_only(content: str) -> bool:
    """A heading and nothing under it, or nothing at all."""
    lines = [ln for ln in str(content or "").splitlines() if ln.strip()]
    return len(lines) <= 1 and (not lines or lines[0].lstrip().startswith("#"))


def _empty(session: Session) -> StatAnswer:
    """The notes with a title and no body (F13 e: "what notes are empty")."""
    rows = session.execute(_visible(select(Entry.id, Entry.content)).order_by(Entry.created_at.desc())).all()
    bare = [(note_id, content) for note_id, content in rows if _title_only(content)]
    if not bare:
        return StatAnswer("empty", "No note is empty; each has something written under its title.")
    facts = [{"label": composer_frame.plain_snippet(content) or "Untitled", "count": 0, "id": note_id} for note_id, content in bare[:TOP_N]]
    return StatAnswer("empty", f"{_plural(len(bare), 'note')} out of {len(rows)} {'has' if len(bare) == 1 else 'have'} a title and nothing under it. The newest {'is' if len(facts) == 1 else 'are'} listed below.", facts)


def _same_text(content: str) -> str:
    return " ".join(re.sub(r"[#*_>\-\[\]]", " ", str(content or "").lower()).split())


def _duplicates(session: Session) -> StatAnswer:
    """Notes whose whole text is the same once case, spacing and marks are
    set aside: said by the notes, not by a guess about near matches."""
    rows = session.execute(_visible(select(Entry.id, Entry.content)).order_by(Entry.created_at.desc())).all()
    groups: dict[str, list[tuple[int, str]]] = {}
    for note_id, content in rows:
        if key := _same_text(content):
            groups.setdefault(key, []).append((note_id, content))
    twins = [g for g in groups.values() if len(g) > 1]
    if not twins:
        return StatAnswer("duplicates", "I found no two notes with the same text.")
    facts = [{"label": composer_frame.plain_snippet(g[0][1]), "count": len(g), "id": g[0][0]} for g in twins[:TOP_N]]
    return StatAnswer("duplicates", f"{_plural(len(twins), 'note')} {'is' if len(twins) == 1 else 'are'} written out more than once; the copies are counted below.", facts)


def _longest_notes(session: Session) -> StatAnswer:
    """The notes with the most in them.

    Useful for the reason nobody expects: the longest notes are usually the
    ones that should have been split, and this is the only view in the app that
    surfaces them. The SQL narrows to the longest by characters, so the whole
    notebook does not have to come back; the ranking and the number said are
    words, and each note is named by its title (round 1 D5: a list labelled in
    words but ordered by characters, named by a glued title and body).
    """
    rows = session.execute(
        _visible(select(Entry.id, Entry.content))
        .where(func.length(Entry.content) >= _LONGEST_MIN_CHARS)
        .order_by(func.length(Entry.content).desc())
        .limit(TOP_N * 5)
    ).all()
    if not rows:
        return StatAnswer("longest-notes", "There are no notes long enough to rank yet.")
    counted = sorted(((composer_frame.note_words(content), note_id, content) for note_id, content in rows), key=lambda r: -r[0])
    facts = [
        {"label": composer_frame.note_title(content, size=60) or composer_frame.plain_snippet(content), "count": words, "id": note_id}
        for words, note_id, content in counted[:TOP_N]
    ]
    lead = facts[0]
    return StatAnswer(
        "longest-notes",
        f"Your longest note is “{lead['label']}”, about {lead['count']} words. "
        f"The top {len(facts)} are listed below.",
        facts,
    )


def _shortest_notes(session: Session) -> StatAnswer:
    """The notes with the least in them, the mirror of the longest (round 2 E21).

    "What is my shortest note" used to fall through to "Your notes don't mention
    shortest". Empty notes are left out (nothing to name), and the SQL narrows
    to the shortest by characters before the words are counted.
    """
    rows = session.execute(
        _visible(select(Entry.id, Entry.content))
        .where(func.length(func.trim(Entry.content)) > 0)
        .order_by(func.length(Entry.content).asc())
        .limit(TOP_N * 5)
    ).all()
    if not rows:
        return StatAnswer("shortest-notes", "There are no notes to rank yet.")
    counted = sorted(((composer_frame.note_words(content), note_id, content) for note_id, content in rows), key=lambda r: r[0])
    facts = [
        {"label": composer_frame.note_title(content, size=60) or composer_frame.plain_snippet(content), "count": words, "id": note_id}
        for words, note_id, content in counted[:TOP_N]
    ]
    lead = facts[0]
    unit = "word" if lead["count"] == 1 else "words"
    #: A note that is only its title has no words beyond it: said so, not "about 0 words" (G14 c).
    size = "has only a title" if not lead["count"] else f"is about {lead['count']} {unit}"
    return StatAnswer(
        "shortest-notes",
        f"Your shortest note is “{lead['label']}”; it {size}. "
        f"The {len(facts)} shortest are listed below.",
        facts,
    )


def _stale_notes(session: Session) -> StatAnswer:
    """What you have not touched in a season.

    `updated_at` rather than `created_at`: a note written a year ago and edited
    last week is not forgotten, and the question being asked is about attention,
    not age.
    """
    since = _now() - timedelta(days=_STALE_DAYS)
    rows = session.execute(
        _visible(select(Entry.id, Entry.content, Entry.updated_at))
        .where(Entry.updated_at < since)
        .order_by(Entry.updated_at.asc())
        .limit(TOP_N)
    ).all()
    total = (
        session.scalar(_visible(select(func.count(Entry.id)).where(Entry.updated_at < since)))
        or 0
    )
    if not total:
        return StatAnswer(
            "stale-notes",
            f"Nothing has gone untouched for {_STALE_DAYS} days: every note has been "
            "opened or edited more recently than that.",
        )
    facts = [
        {
            "label": composer_frame.note_title(content, size=60) or composer_frame.plain_snippet(content),
            "id": note_id,
            "when": touched.isoformat() if touched else "",
        }
        for note_id, content, touched in rows
    ]
    return StatAnswer(
        "stale-notes",
        f"{_plural(total, 'note')} {'has' if total == 1 else 'have'} gone more than "
        f"{_STALE_DAYS} days without an edit. The {len(facts)} oldest are listed below.",
        facts,
    )


def _tag_pairs(session: Session) -> StatAnswer:
    """Which tags keep turning up together.

    The one question in this module that is genuinely about *structure* rather
    than about counting one column: a pair of tags that co-occur constantly is
    either one idea filed under two names, or a real seam in the notebook. Both
    are worth seeing, and neither is visible from a list of tag counts.

    Pairs are ordered within themselves so `(a, b)` and `(b, a)` are one pair: 
    without that, every co-occurrence would be counted twice and the ranking
    would still be right but the numbers would all be doubled, which is the
    kind of wrong that nobody notices.
    """
    rows = session.scalars(_visible(select(Entry.tags))).all()
    pairs: Counter[tuple[str, str]] = Counter()
    for raw in rows:
        tags = sorted(set(_tags_of(raw)))
        for i, first in enumerate(tags):
            for second in tags[i + 1:]:
                pairs[(first, second)] += 1
    #: A pair seen once is a coincidence, not a pattern.
    common = [(pair, n) for pair, n in pairs.most_common(TOP_N) if n > 1]
    if not common:
        return StatAnswer(
            "tag-pairs",
            "No two tags turn up together often enough to be worth calling a pattern yet.",
        )
    (top_a, top_b), top_n = common[0]
    return StatAnswer(
        "tag-pairs",
        f"#{top_a} and #{top_b} appear together most often, on {_plural(top_n, 'note')}. "
        f"The top {len(common)} pairings are listed below.",
        [{"label": f"#{a} + #{b}", "count": n} for (a, b), n in common],
    )


_SOFAR = r"(?: (?:so far|overall|in total|all together|at the moment|right now|lately|these days))?"
#: Anchored whole-message patterns: "what do my notes say about golf" has a
#: subject and is a search.
_COVERAGE = re.compile(
    rf"^(?:what|which)(?: things| topics| subjects| areas)? (?:do|does|are) (?:my |the )?(?:notes?|notebook|entries) (?:cover|contain|hold|include|have in them){_SOFAR}$"
    rf"|^what(?:'s| is| are) (?:in|inside) (?:my |the )?(?:notes?|notebook){_SOFAR}$"
    rf"|^what (?:have i|did i|do i) (?:been )?(?:writing|written|write|wrote|noting|noted|saving|saved|note|save)(?: (?:about|on))?{_SOFAR}$"
    rf"|^what (?:topics|subjects|themes|things|areas) (?:do i|have i|did i) (?:write|writing|written|wrote|note|noted|cover|covered|keep notes)(?: (?:about|on))?{_SOFAR}$"
    rf"|^(?:give me |show me |can i get |i want )?(?:an? )?(?:overview|summary|rundown|run down|breakdown|tour) of (?:my |the )?(?:notes|notebook|everything){_SOFAR}$"
    #: The notebook itself is the subject, not a word to search for (audit
    #: 1030 Z17: "summarise my notebook" said no note mentions "notebook").
    rf"|^(?:summari[sz]e|describe|sum up) (?:my |the )?(?:whole |entire )?(?:notes|notebook|everything){_SOFAR}$"
    rf"|^what(?:'s| is) (?:my |the )?(?:notes|notebook) about{_SOFAR}$"
    rf"|^what (?:are|were) (?:my |the )?(?:main |biggest |top |common |recurring )?(?:themes|topics|subjects|areas){_SOFAR}$"
)


def _common_words(session: Session) -> list[tuple[str, int]]:
    """The words the most notes use, for a notebook with nothing filed or tagged."""
    counted: Counter[str] = Counter()
    for content in session.scalars(_visible(select(Entry.content))).all():
        counted.update({w for w in re.findall(r"[a-z][a-z'-]{2,}", str(content or "").lower()) if w not in _PLAIN})
    return [(w, n) for w, n in counted.most_common(6) if n >= 2]


def _coverage_parts(session: Session) -> tuple[list, list, list]:
    """(areas, tags, words) the notebook is made of: the categories with notes,
    the tags that come up most and, only when neither exists, the common words."""
    areas = session.execute(
        _visible(select(Category.name, func.count(Entry.id)).join(Category, Category.id == Entry.category_id).group_by(Category.name))
        .order_by(func.count(Entry.id).desc())
    ).all()
    areas = [(name, n) for name, n in areas if name and name != "Uncategorised"][:6]
    tags = Counter(tag for raw in session.scalars(_visible(select(Entry.tags))).all() for tag in set(_tags_of(raw)))
    top_tags = tags.most_common(6)
    return areas, top_tags, ([] if areas or top_tags else _common_words(session))


def _coverage(session: Session) -> StatAnswer:
    """What the notebook holds, in a few sentences: how many notes over what
    span, the areas they are filed in and the tags that come up most."""
    note_total = session.scalar(_visible(select(func.count(Entry.id)))) or 0
    if not note_total:
        return StatAnswer("coverage", "There are no notes to read yet.")
    made = sorted(value for value in session.scalars(_visible(select(Entry.created_at))).all() if value)
    areas, top_tags, words = _coverage_parts(session)
    sentences = [f"You have {_plural(note_total, 'note')}{_span_words(made)}."]
    if words:
        sentences.append("The words that come up most are " + ", ".join(f"\u201c{w}\u201d ({n})" for w, n in words) + ".")
    if areas:
        sentences.append("They are filed under " + ", ".join(f"{name} ({n})" for name, n in areas) + ".")
    if top_tags:
        sentences.append("The tags that come up most are " + ", ".join(f"{tag} ({n})" for tag, n in top_tags) + ".")
    #: The other kinds it holds, named (L-chat-384): boards, mind maps, documents, files, images, recordings.
    from tessellate.ai import composer_kinds

    if besides := composer_kinds.besides_notes(session):
        sentences.append(besides)
    offer = {"kind": "open", "label": "Open Statistics for the full picture?", "surface": "statistics"}
    return StatAnswer(
        "coverage",
        "\n\n".join([" ".join(sentences), offer["label"]]),
        [{"label": name, "count": n} for name, n in areas]
        + [{"label": f"#{tag}", "count": n} for tag, n in top_tags]
        + [{"label": w, "count": n} for w, n in words],
        offer,
    )


def categories_in_use(session: Session) -> int:
    """How many categories hold a note (an empty one is not counted)."""
    return session.scalar(manager.note_filter(select(func.count(func.distinct(Entry.category_id))).select_from(Entry))) or 0


def _general_stats(session: Session) -> StatAnswer:
    """"Notebook stats" (INBOX 801, decision 70's gold Q3): the count and
    span in one opening sentence, the most filed category and the busiest
    month under bold labels, the rest in one line, and Statistics offered."""
    #: The notes and the categories they sit in are the Statistics card's own figures
    #: (`manager.count_notes`, every category): the overview and the card said 41 and
    #: 40 notes, 11 and 16 categories of one notebook (INBOX 1729); an empty category is now said.
    note_total = manager.count_notes(session)
    cat_total = categories_in_use(session)
    cat_all = session.scalar(select(func.count(Category.id))) or 0
    #: Documents are not entries, so not filtered as entries are (the same
    #: count `_document_count` gives).
    doc_total = study_repo.plain_document_count(session)
    rows = session.scalars(_visible(select(Entry.tags))).all()
    distinct_tags = len({tag for raw in rows for tag in _tags_of(raw)})
    made = sorted(value for value in session.scalars(_visible(select(Entry.created_at))).all() if value)
    top = session.execute(
        _visible(select(Category.name, func.count(Entry.id)).join(Category, Category.id == Entry.category_id).group_by(Category.name))
        .order_by(func.count(Entry.id).desc()).limit(1)
    ).first()
    #: The card counts every category, the empty ones too: said so, not left to disagree.
    in_cats = (f" in {cat_total} of your {cat_all} categories" if cat_all > cat_total else f" in {_plural(cat_total, 'category')}") if cat_total else ""
    lines = [f"You have {_plural(note_total, 'note')}{in_cats}{_span_words(made)}."]
    labelled = []
    if top:
        labelled.append(f"Most of your notes are filed under {top[0]}, with {top[1]}.")
    months = Counter((value.year, value.month) for value in made)
    if len(months) > 1:
        (year, month), n = months.most_common(1)[0]
        labelled.append(f"Your busiest month was {_MONTHS[month - 1]}{'' if year == made[-1].year else f' {year}'}, with {_plural(n, 'note')}.")
    labelled.append(f"You also have {_plural(doc_total, 'document')} and {_plural(distinct_tags, 'distinct tag')}.")
    offer = {"kind": "open", "label": "Open Statistics for the full picture?", "surface": "statistics"}
    return StatAnswer(
        "overview",
        #: One paragraph per labelled line: the Ask box's markdown joins a
        #: single newline into one run-on paragraph (measured, records.js).
        "\n\n".join([lines[0], *labelled, offer["label"]]),
        [
            {"label": "notes", "count": note_total},
            {"label": "documents", "count": doc_total},
            {"label": "categories", "count": cat_all},
            {"label": "tags", "count": distinct_tags},
        ],
        offer,
    )


_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _span_words(made: list[datetime]) -> str:
    """", 17 July to 9 October"; the year said when the span crosses one."""
    if not made:
        return ""
    first, last = made[0], made[-1]
    if first.date() == last.date():
        return f", all from {first.day} {_MONTHS[first.month - 1]}"
    year = first.year != last.year
    said = [f"{d.day} {_MONTHS[d.month - 1]}{f' {d.year}' if year else ''}" for d in (first, last)]
    return f", {said[0]} to {said[1]}"


# --- the Statistics page (UI_MODERNISATION statistics rows 1 and 2) ----------
#
# The page asks once (`GET /statistics`) and draws what comes back: every
# figure on it is a count made here, from rows, with no model. Bounded: twelve
# months of growth, two weeks of review, the usage ledger's top rows.

GROWTH_MONTHS = 12
USAGE_ROWS = 200


def _words(text: str | None) -> int:
    return composer_frame.note_words(text)


def _month_keys(now: datetime, months: int = GROWTH_MONTHS) -> list[str]:
    year, month = now.year, now.month
    keys = []
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return keys[::-1]


#: The growth chart's range: the last 3 months, the last year, or since the
#: first note (capped, so a decade of notes is still one chart).
GROWTH_RANGES = ("3", "12", "all")
GROWTH_ALL_MAX = 240


def _growth_keys(now: datetime, growth: str, made: Counter) -> list[str]:
    if growth != "all":
        return _month_keys(now, int(growth))
    first = min(made, default=None)
    if first is None:
        return _month_keys(now, 3)
    year, month = int(first[:4]), int(first[5:])
    span = (now.year - year) * 12 + now.month - month + 1
    return _month_keys(now, max(3, min(GROWTH_ALL_MAX, span)))


def _left_out(session: Session) -> dict:
    """Notes the page counts but does not read: the words, tags, links and
    growth below skip a private note (a figure that moves when a note is made
    private leaks it) and an archived one (audit 1029 X13: 7 of 8 notes read,
    said nowhere). The page says so in one line."""
    counted = manager.note_filter(select(func.count()).select_from(Entry))
    private = session.scalar(counted.where(Entry.is_private.is_(True))) or 0
    archived = session.scalar(counted.where(Entry.is_private.is_(False), Entry.archived_at.is_not(None))) or 0
    return {"private": private, "archived": archived}


#: **One pass over the live notes, kept until a note moves** (perf3 1031). The
#: words, the distinct tags and the month each note was made in cost 100 to
#: 150 ms per 2,000 notes (every note read and counted), and the Statistics
#: page asked again on every open. Held per (database, space, zone) against a
#: fingerprint of the live notes read by one aggregate query: how many, the
#: sum of their ids, the newest `updated_at` (which any write to a note moves)
#: and the total length of the text and tags. A note made, edited, binned,
#: archived or made private changes at least one of them.
_PASS_CACHE: dict[tuple, tuple[tuple, int, int, Counter]] = {}
_PASS_CACHE_MAX = 8


def _notes_fingerprint(session: Session) -> tuple:
    # `writes(Entry)`: two edits in one clock tick share every column below.
    return (writes(Entry), *session.execute(
            _visible(
                select(
                    func.count(Entry.id),
                    func.coalesce(func.sum(Entry.id), 0),
                    func.max(Entry.updated_at),
                    func.coalesce(func.sum(func.length(Entry.content)), 0),
                    func.coalesce(func.sum(func.length(Entry.tags)), 0),
                )
            )
        ).one()
    )


def _note_pass(session: Session, zone) -> tuple[int, int, Counter]:  # noqa: ANN001
    """(words, distinct tags, notes made per "YYYY-MM") over the live notes."""
    key = (scope(session), str(zone))
    seen = _notes_fingerprint(session)
    held = _PASS_CACHE.get(key)
    if held and held[0] == seen:
        return held[1], held[2], held[3]
    tags: set[str] = set()
    words = 0
    made: Counter = Counter()
    for content, raw, created in session.execute(_visible(select(Entry.content, Entry.tags, Entry.created_at))):
        words += _words(content)
        tags.update(_tags_of(raw))
        if created is not None:
            made[(created.astimezone(zone) if created.tzinfo else created).strftime("%Y-%m")] += 1
    if len(_PASS_CACHE) >= _PASS_CACHE_MAX and key not in _PASS_CACHE:
        _PASS_CACHE.pop(next(iter(_PASS_CACHE)))
    _PASS_CACHE[key] = (seen, words, len(tags), made)
    return words, len(tags), made


def _notebook_block(session: Session, now: datetime, growth_range: str = "12") -> dict:
    """Notes, words, tags and growth from one pass over the live notes; the
    other counts are one aggregate query each."""
    words, tag_count, made = _note_pass(session, now.tzinfo)
    keys = _growth_keys(now, growth_range, made)
    growth = {key: made.get(key, 0) for key in keys}
    #: A link counts only between two counted notes: a link to a binned or
    #: private one would say that hidden note is joined to something.
    near, far = aliased(Entry), aliased(Entry)
    visible_link = (
        select(EntryLink.id, near.id.label("near"), far.id.label("far"))
        .join(near, near.id == EntryLink.source_entry_id)
        .join(far, far.id == EntryLink.target_entry_id)
    )
    for end in (near, far):
        visible_link = visible_link.where(
            end.deleted_at.is_(None), end.is_private.is_(False), end.is_board.is_(False)
        )
    #: A note is linked when it is an end of a counted link. The ends are read
    #: once and the notes are tested against that set: the per-note
    #: `EXISTS (... id IN (subquery))` this replaced re-ran the join for every
    #: note (1,889 ms of the 2,000-note page's 2.2 s; 6 to 9 s at 5,000).
    ends = visible_link.subquery()
    linked = Entry.id.in_(select(ends.c.near).union(select(ends.c.far)))
    return {
        "notes": manager.count_notes(session),
        "left_out": _left_out(session),
        "words": words,
        "tags": tag_count,
        "categories": session.scalar(select(func.count(Category.id))) or 0,
        "documents": study_repo.plain_document_count(session),
        "links": session.scalar(select(func.count()).select_from(ends)) or 0,
        "orphans": session.scalar(_visible(select(func.count(Entry.id)).where(~linked))) or 0,
        "growth": [{"label": key, "value": growth[key]} for key in keys],
        "growth_range": growth_range,
    }


def _reminder_block(session: Session, now: datetime) -> dict:
    """Made, done, late and open, in one aggregate query (binned reminders
    are out of every select, `_hide_binned`)."""
    moment = now.astimezone(utcnow().tzinfo)
    open_ = Reminder.done.is_(False)
    made, done, late = session.execute(
        select(
            func.count(Reminder.id),
            func.coalesce(func.sum(case((Reminder.done.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(case((and_(open_, Reminder.due_at < moment), 1), else_=0)), 0),
        )
    ).one()
    return {"made": made, "done": int(done), "late": int(late), "open": made - int(done)}


def week_start(now: datetime, first_day: int = 0) -> datetime:
    """00:00 of the first day of `now`'s week, on `now`'s own clock.
    `first_day` is Python's weekday number: 0 Monday, 5 Saturday, 6 Sunday."""
    day = now.date() - timedelta(days=(now.weekday() - first_day) % 7)
    return datetime.combine(day, time(0), now.tzinfo)


def _words_added_by_edits(session: Session, a: datetime, b: datetime) -> int:
    """Words added to notes made before `a` by edits made in `[a, b)` (ledger 1525).

    No per-edit delta is stored, but `EntryRevision` keeps each text an edit
    replaced, so an edit's gain is the words of what came after it (the next
    revision, or the note as it stands) less the words of what it replaced.
    Only gains count: a trim is not "words written". A revision the app folded
    into a recent one (rapid saves) is one edit here, so this is a floor.
    """
    ids = [
        row[0]
        for row in session.execute(
            _visible(select(Entry.id))
            .join(EntryRevision, EntryRevision.entry_id == Entry.id)
            .where(Entry.created_at < a, EntryRevision.created_at >= a, EntryRevision.created_at < b)
            .distinct()
        )
    ]
    if not ids:
        return 0
    current = dict(session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(ids))).all())
    chain: dict[int, list[tuple[datetime, str]]] = {}
    for entry_id, made, content in session.execute(
        select(EntryRevision.entry_id, EntryRevision.created_at, EntryRevision.content)
        .where(EntryRevision.entry_id.in_(ids))
        .order_by(EntryRevision.entry_id, EntryRevision.id)
    ):
        chain.setdefault(entry_id, []).append((made, content))
    added = 0
    for entry_id, revisions in chain.items():
        for index, (made, before) in enumerate(revisions):
            if not (a <= made < b):
                continue
            after = revisions[index + 1][1] if index + 1 < len(revisions) else current.get(entry_id)
            added += max(0, _words(after) - _words(before))
    return added


def _week_counts(session: Session, start: datetime, end: datetime) -> dict:
    a, b = start.astimezone(utcnow().tzinfo), end.astimezone(utcnow().tzinfo)
    texts = session.scalars(
        _visible(select(Entry.content)).where(Entry.created_at >= a, Entry.created_at < b)
    ).all()
    done = session.scalar(
        select(func.count(Reminder.id)).where(Reminder.done_at >= a, Reminder.done_at < b)
    ) or 0
    return {
        "start": start.date().isoformat(),
        "end": (end - timedelta(seconds=1)).date().isoformat(),
        "notes": len(texts),
        "words": sum(_words(text) for text in texts),
        "edited_words": _words_added_by_edits(session, a, b),
        "reminders_done": done,
    }


def _week_daily(session: Session, start: datetime, end: datetime) -> dict:
    """Notes, words and reminders done for each of the fourteen days from
    `start` (last week's first day) to `end`, for the sparkline under each
    week row. Days still to come count zero. One query for the notes, one
    for the ticks."""
    zone = start.tzinfo
    days = (end - start).days
    a, b = start.astimezone(utcnow().tzinfo), end.astimezone(utcnow().tzinfo)
    notes, words, done = [0] * days, [0] * days, [0] * days

    def slot(stamp: datetime) -> int:
        local = stamp.astimezone(zone) if stamp.tzinfo else stamp
        return (local.date() - start.date()).days

    for content, created in session.execute(
        _visible(select(Entry.content, Entry.created_at)).where(Entry.created_at >= a, Entry.created_at < b)
    ):
        if 0 <= (i := slot(created)) < days:
            notes[i] += 1
            words[i] += _words(content)
    for (ticked,) in session.execute(select(Reminder.done_at).where(Reminder.done_at >= a, Reminder.done_at < b)):
        if 0 <= (i := slot(ticked)) < days:
            done[i] += 1
    return {"start": start.date().isoformat(), "notes": notes, "words": words, "reminders_done": done}


def week_review(session: Session, now: datetime, first_day: int = 0) -> dict:
    """This week so far against the whole of last week (Screen Time's shape):
    notes made, words written in them, reminders ticked off. "Done" is when
    the tick was made (`Reminder.done_at`); one ticked before that column
    existed has no week, so it is in neither. Kept until a note, an edit or a reminder is written, or the day
    turns (L-general-2440: under load each Statistics call counted three weeks' texts again)."""
    written = (writes(Entry), writes(EntryRevision), writes(Reminder))
    key = (scope(session), written, now.date(), str(now.utcoffset()), first_day)
    found = _WEEK_MEMO.get("found")
    if _WEEK_MEMO.get("key") != key or found is None:
        found = _week_review(session, now, first_day)
        _WEEK_MEMO.update(key=key, found=found)
    return copy.deepcopy(found)


_WEEK_MEMO: dict = {}


def _week_review(session: Session, now: datetime, first_day: int) -> dict:
    this = week_start(now, first_day)
    last = this - timedelta(days=7)
    return {
        "this": _week_counts(session, this, now + timedelta(seconds=1)),
        "last": _week_counts(session, last, this),
        "daily": _week_daily(session, last, this + timedelta(days=7)),
    }


def page(session: Session, now: datetime, usage_summary: dict, first_day: int = 0, growth: str = "12") -> dict:
    """Everything the Statistics page draws, in one answer."""
    features = list(usage_summary.get("features") or [])[:USAGE_ROWS]
    return {
        "as_of": now.isoformat(),
        "notebook": _notebook_block(session, now, growth),
        "reminders": _reminder_block(session, now),
        "week": week_review(session, now, first_day),
        "usage": {
            "features": features,
            "unused_days": usage_summary.get("unused_days"),
            "uses": sum(int(f.get("count") or 0) for f in features),
        },
    }


#: Questions about the collection, first match wins, each (does it ask, what
#: answers). Below the readers they name, so each is named directly. Three tables because a named count and a windowed count sit
#: between them, in this order.
_FIRST_RULES = (
    #: "how many words in my longest note" asks that note's length, not the notebook's size (D4).
    (lambda t: _asks(t, r"\bhow many words\b", r"\b(?:longest|biggest|largest)\b", r"\bnotes?\b"), _longest_notes),
    (lambda t: _asks(t, r"\bhow many words\b", r"\b(?:shortest|smallest)\b", r"\bnotes?\b"), _shortest_notes),
    (lambda t: _asks(t, _TAG_WORDS, _MOST), _top_tags),
    (lambda t: _asks(t, _COUNT, r"\blinks\b") and not _names_a_thing(t) and not re.search(r"\b(?:per|each|every|by|in|from|to|on|no|without|zero|orphan\w*)\b", t), _link_count),
    (lambda t: _asks(t, _CATEGORY_WORDS, rf"\b(?:{_LEAST})\b") and not re.search(r"\b(?:most|biggest|largest)\b", t), _bottom_categories),
    (lambda t: _asks(t, _CATEGORY_WORDS, _MOST), _top_categories),
    (lambda t: _asks(t, r"untagged|no tags|without (?:a )?tags?|missing tags?"), _untagged),
    (lambda t: _asks(t, r"untitled|title-?less|(?:no|without|missing|lack\w*) (?:a )?titles?"), _untitled),
    (lambda t: _asks(t, r"\b(?:empty|blank|title-?only)\b", r"\bnotes?\b") and not re.search(r"\b(?:categor|folder|space|tag)", t), _empty),
    (lambda t: _asks(t, r"duplicat|same text|written twice|copies of"), _duplicates),
    (
        lambda t: _asks(t, _COUNT, r"\bnotes?\b")
        and re.search(r"\b(?:per|by|in each|in every|for each|for every|across)\s+(?:categor(?:y|ies)|folders?|spaces?)", t),
        _notes_per_category,
    ),
)
_COUNT_RULES = (
    (lambda t: _asks(t, _COUNT, _TAG_WORDS), _tag_count),
    (lambda t: _asks(t, _COUNT, _CATEGORY_WORDS), _category_count),
)
#: "When is the history essay due and how many words" is about one essay,
#: not the notebook (audit 1028 E15): the notebook's word count answered it.
#: A "the" or "my" before anything but the notebook or a span of time names a
#: thing, and the question goes on to the notes.
_A_THING = re.compile(r"\b(?:the|my|this|that) (?!notes?\b|notebook\b|words?\b|whole\b|entire\b|(?:past |last |previous )?(?:day|week|month|year)s?\b)[a-z]")


def _names_a_thing(text: str) -> bool:
    return bool(_A_THING.search(text))


#: Added with the spelling pass, because "improve" was the other half of the
#: same request: each is a question about the collection, not about any note
#: in it, which retrieval answers badly.
_MOST_ABOUT = (r"\b(?:write|wrote|written|writing)\b", r"\bmost\b", r"\babout\b")
_LATER_RULES = (
    (lambda t: _asks(t, _COUNT, r"\bdocuments?\b"), _document_count),
    (lambda t: _asks(t, r"\bmost linked|linked (?:to )?the most|best connected|most connect"), _most_linked),
    (lambda t: _asks(t, r"orphan|unlinked|not linked|no links"), _orphans),
    (lambda t: _asks(t, r"when do i|busiest|most active|what time|which day") and not re.search(r"\breminders?\b", t), _busiest),  # "what time is my rent reminder" is that reminder's
    (lambda t: _asks(t, *_MOST_ABOUT), _top_subjects),
    #: "what are the main themes in my notes" asks the same, not for the word "themes" (L-chat-485).
    #: Only when the notes are named: a bare "what are my main themes" is the notebook's overview (z17).
    (lambda t: _asks(t, r"\b(?:main|common|recurring|biggest|key) (?:themes|topics|subjects)\b", r"\bnotes\b"), _top_subjects),
    #: "most common topics" with no notes named is the same question (L-chat-716); "main themes" alone stays the overview (z17).
    (lambda t: _asks(t, r"\b(?:most|top|commonest) (?:common |frequent |popular )?(?:topics|subjects|themes)\b|\bmost (?:common|frequent|popular) (?:topics|subjects|themes)\b"), _top_subjects),
    (lambda t: _asks(t, r"\bwords?\b|word count|wordcount", r"\bhow many|\btotal|\bwritten|\bcount") and not _names_a_thing(t), _word_count),
    (lambda t: _asks(t, r"longest|biggest|largest", r"\bnotes?\b"), _longest_notes),
    (lambda t: _asks(t, r"shortest|smallest", r"\bnotes?\b"), _shortest_notes),
    (lambda t: _asks(t, r"stale|forgotten|untouched|abandoned|haven.?t (?:looked|touched|opened|read)"), _stale_notes),
    (lambda t: _asks(t, _TAG_WORDS, r"together|alongside|\bpairs?\b|combination|co-?occur"), _tag_pairs),
)
