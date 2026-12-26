"""Questions about the shape of the notebook, answered by counting.

Asked for directly: *"enhance the semantic search so it can pick up stuff like
if I ask 'what are my most common tags', or maybe 'categories with the most
notes'."*

Retrieval cannot answer these and that is not a tuning problem: semantic search
finds the notes most *like* a question, and "what are my most common tags" is
not like any note. Before this, such a question retrieved five arbitrary notes
and the model was told to answer from those alone, so it either declined or
invented a ranking from a five-note sample.

These tests are exact on purpose. The whole argument for computing rather than
retrieving is that the answer is a fact, so a test that accepted "roughly the
right tags" would be testing the thing this replaced.
"""

from __future__ import annotations

import json
from pathlib import Path

from tessellate.ai import notebook_stats, stat_answer
from tessellate.core import deps
from tessellate.core.database import Category, Entry, EntryLink
import pytest
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)


def _note(session, content, tags=(), category=None):
    entry = Entry(content=content, tags=json.dumps(list(tags)))
    if category is not None:
        entry.category_id = category
    session.add(entry)
    session.flush()
    return entry


def _session():
    return deps.get_db().session()


def test_most_common_tags_are_ranked(client):
    with _session() as session:
        _note(session, "a", ["work", "urgent"])
        _note(session, "b", ["work"])
        _note(session, "c", ["work", "idea"])
        _note(session, "d", ["idea"])
        session.commit()
        result = notebook_stats.answer("what are my most common tags", session)
    assert result is not None
    assert result.kind == "tags"
    assert [fact["label"] for fact in result.facts][:2] == ["work", "idea"]
    assert result.facts[0]["count"] == 3
    assert result.text.startswith("Your most-used tags: work leads with 3 of 4 notes."), result.text
    assert result.facts[0]["share"] == 0.75 and result.facts[0]["ids"], result.facts[0]


def test_the_question_can_be_phrased_several_ways(client):
    with _session() as session:
        _note(session, "a", ["work"])
        session.commit()
        for phrasing in (
            "what are my most common tags",
            "which tags do I use most",
            "top tags",
            "my most popular tags?",
        ):
            assert notebook_stats.answer(phrasing, session) is not None, phrasing


def test_categories_with_the_most_notes(client):
    with _session() as session:
        big = Category(name="Work")
        small = Category(name="Cooking")
        session.add_all([big, small])
        session.flush()
        _note(session, "a", category=big.id)
        _note(session, "b", category=big.id)
        _note(session, "c", category=small.id)
        session.commit()
        result = notebook_stats.answer("which categories have the most notes", session)
    assert result is not None
    assert result.text == "Work leads with 2 of 3 notes.", result.text
    assert {k: result.facts[0][k] for k in ("label", "count", "share")} == {"label": "Work", "count": 2, "share": 0.667}
    assert len(result.facts[0]["ids"]) == 2 and result.facts[0]["newest"]


def test_binned_and_private_notes_are_nobody_s_statistics(client):
    """A count that changes when a note is made private leaks what is in it."""
    with _session() as session:
        _note(session, "counted", ["shown"])
        hidden = _note(session, "private", ["secret"])
        hidden.is_private = True
        binned = _note(session, "binned", ["gone"])
        binned.deleted_at = notebook_stats.utcnow()
        session.commit()
        result = notebook_stats.answer("how many notes do I have", session)
        tags = notebook_stats.answer("my most common tags", session)
    assert result.facts[0]["count"] == 1
    assert [fact["label"] for fact in tags.facts] == ["shown"]


def test_untagged_notes_are_countable(client):
    with _session() as session:
        _note(session, "tagged", ["x"])
        _note(session, "bare")
        _note(session, "also bare")
        session.commit()
        result = notebook_stats.answer("how many notes have no tags", session)
    assert result.facts[0] == {"label": "untagged", "count": 2}


def test_most_connected_notes_count_both_directions(client):
    """A note everything points at is as central as one that points at everything."""
    with _session() as session:
        hub = _note(session, "the hub")
        a = _note(session, "a")
        b = _note(session, "b")
        session.add_all(
            [
                EntryLink(source_entry_id=a.id, target_entry_id=hub.id),
                EntryLink(source_entry_id=b.id, target_entry_id=hub.id),
            ]
        )
        session.commit()
        result = notebook_stats.answer("which are my most linked notes", session)
    assert result.facts[0]["label"] == "the hub"
    assert result.facts[0]["count"] == 2


def test_an_empty_notebook_answers_plainly(client):
    with _session() as session:
        result = notebook_stats.answer("what are my most common tags", session)
    assert result is not None
    assert "not tagged any notes" in result.text


def test_an_ordinary_question_falls_through_to_search(client):
    """Anything not recognised must behave exactly as it did before."""
    with _session() as session:
        for question in (
            "what did I write about pasta",
            "summarise my week",
            "hello",
            "what does the note about tags say",
        ):
            assert notebook_stats.answer(question, session) is None, question


def test_a_singular_count_reads_as_english(client):
    with _session() as session:
        _note(session, "only one")
        session.commit()
        assert "1 note." in notebook_stats.answer("how many notes do I have", session).text


def test_categories_pluralise_correctly(client):
    with _session() as session:
        session.add(Category(name="Only"))
        session.commit()
        text = notebook_stats.answer("how many categories do I have", session).text
    assert "1 category." in text


def test_the_chat_route_answers_with_the_count_and_no_model(client):
    """End to end, and with nothing running: the point of computing these.

    A local model may be stopped, slow to load, or absent entirely. A question
    about the notebook's own shape has an exact answer that needs none of it,
    and this is the test that says so.
    """
    with _session() as session:
        _note(session, "a", ["work", "urgent"])
        _note(session, "b", ["work"])
        session.commit()
    reply = client.post("/chat", json={"question": "what are my most common tags"})
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert "You have 2 tags, most used first" in body["ai_response"] and body["ai_response"].index("work") < body["ai_response"].index("urgent"), body["ai_response"]
    assert body["answered_by"] is None, (
        "no model wrote this sentence, so none may be named under it"
    )


def test_an_ordinary_question_still_goes_through_search(client):
    """The fall-through must be the behaviour that was there before."""
    with _session() as session:
        _note(session, "the pasta recipe uses fresh basil", ["cooking"])
        session.commit()
    body = client.post("/chat", json={"question": "what did I write about pasta"}).json()
    assert "work (" not in body["ai_response"]


# --- spelling, and the questions added with it -------------------------------
#
# Reported: "the stats semantic search needs to be improved and also it doesnt
# account for spelling mistakes." Every matcher in this module is a regex over
# literal words, so a typo did not degrade the answer, it produced the *worst*
# available one, falling through to the retrieval path this module exists
# because retrieval answers badly.


def test_a_misspelt_question_still_gets_the_computed_answer(session) -> None:
    _note(session, "one", tags=["work"])
    _note(session, "two", tags=["work"])
    session.commit()
    for asked in (
        "what are my most common tags",
        "what are my most common tgas",
        "my most comon tags",
        "which catagories have the most notes",
    ):
        assert notebook_stats.answer(asked, session) is not None, asked


def test_it_does_not_correct_a_real_word_into_a_different_one(session) -> None:
    """The failure mode worth guarding: "notepad" is 0.67 similar to
    "notebook", and turning one into the other would answer a question the
    user did not ask. A missed correction costs a fallthrough; a wrong one
    costs a wrong answer."""
    assert notebook_stats._despell("open my notepad") == "open my notepad"
    assert notebook_stats._despell("count the docuemnts") == "count the documents"


def test_short_words_are_left_alone(session) -> None:
    # "tp" is as close to "to", "up" and "top"; correcting it guesses at
    # meaning rather than fixing spelling.
    assert notebook_stats._despell("tp tag") == "tp tag"


def test_every_vocabulary_word_is_one_the_matchers_look_for() -> None:
    """`_VOCABULARY` is written out by hand, so it can drift from the patterns.

    Scraping the regexes for their literals would mean parsing regex syntax and
    would quietly lose a word written inside a group the scraper did not
    understand. This checks the cheap direction instead: every vocabulary word
    appears somewhere in this module's source, so a word added to the list
    without a matcher, or left behind when a matcher is rewritten, shows up
    here rather than as a silently useless correction target.
    """
    import re

    source = Path(notebook_stats.__file__).read_text(encoding="utf-8")
    # The declaration itself does not count as a use.
    body = source.split("_VOCABULARY = (", 1)[1].split(").split()", 1)[1]
    # Every raw-string regex literal in the rest of the module. A word is
    # "looked for" if one of them matches it, `folders?` covers both "folder"
    # and "folders", and `most|top|common|commonest|…` covers five of the list
    # in one pattern, so a plain substring check would report those as unused.
    patterns = re.findall(r'r"([^"]+)"', body)
    missing = [
        word
        for word in notebook_stats._VOCABULARY
        if not any(re.fullmatch(f"(?:{p})", word) or re.search(p, word) for p in patterns)
    ]
    assert not missing, f"in _VOCABULARY but nothing looks for it: {missing}"


def test_word_count_counts_words_not_spaces(session) -> None:
    _note(session, "one  two   three")
    _note(session, "four")
    session.commit()
    answer = notebook_stats.answer("how many words have I written", session)
    assert answer is not None
    assert answer.kind == "word-count"
    # Four, not seven: the run of spaces must not each count as a word, which
    # is exactly what the SQL `length - length(replace(...))` trick would do.
    assert {fact["label"]: fact["count"] for fact in answer.facts}["words"] == 4


def test_longest_notes_ranks_and_skips_fragments(session) -> None:
    _note(session, "short")
    _note(session, "a much longer note " * 6)
    _note(session, "the very longest note in the whole notebook " * 8)
    session.commit()
    answer = notebook_stats.answer("what are my longest notes", session)
    assert answer is not None
    assert answer.kind == "longest-notes"
    counts = [fact["count"] for fact in answer.facts]
    assert counts == sorted(counts, reverse=True)
    # "short" is under the fragment floor, so it is not in the ranking.
    assert all("short" != fact["label"] for fact in answer.facts)


def test_tag_pairs_counts_each_pair_once(session) -> None:
    for _ in range(3):
        _note(session, "note", tags=["a", "b"])
    session.commit()
    answer = notebook_stats.answer("which tags go together", session)
    assert answer is not None
    assert answer.kind == "tag-pairs"
    # Three notes carry the pair; ordering the pair within itself is what stops
    # (a,b) and (b,a) both being counted, which would report six.
    assert answer.facts[0]["count"] == 3
    assert answer.facts[0]["label"] == "#a + #b"


def test_a_pair_seen_once_is_not_a_pattern(session) -> None:
    _note(session, "note", tags=["a", "b"])
    session.commit()
    answer = notebook_stats.answer("which tags appear together", session)
    assert answer is not None
    assert answer.facts == []


def test_stats_gives_the_four_counts_in_one_line(client):
    with _session() as session:
        _note(session, "a", ["work", "urgent"])
        _note(session, "b", ["work"])
        session.commit()
        result = notebook_stats.answer("show me my stats", session)
        assert result is not None and result.kind == "overview"
        #: Decision 70's gold Q3: count and span first, bold labels, one offer.
        assert result.text.startswith("You have 2 notes, all from ")
        assert not [ln for ln in result.text.splitlines() if ln.startswith("**")], result.text
        assert "You also have no documents and 2 distinct tags." in result.text
        assert result.text.endswith("Open Statistics for the full picture?")
        assert result.offer == {"kind": "open", "label": "Open Statistics for the full picture?", "surface": "statistics"}


def test_a_summary_of_the_notes_is_not_a_stats_question(client):
    """"Summary" asks for the notes' content, which the composer answers."""
    with _session() as session:
        assert notebook_stats.answer("give me a summary of the trip", session) is None


def test_a_count_over_a_window_counts_the_window(client):
    """"How many notes did I write this week" was answered with the notebook's
    total (the plain count ran first); the window is now read by
    `ai/recognise.py` and counted (CHAT_PLAN F1)."""
    from datetime import timedelta

    from tessellate.core.database import utcnow

    with _session() as session:
        _note(session, "new one")
        old = _note(session, "old one")
        old.created_at = utcnow() - timedelta(days=400)
        session.commit()
        result = notebook_stats.answer("how many notes did I write today", session)
        assert result.kind == "recent-count" and result.text == "You have written 1 note today."
        assert notebook_stats.answer("how many notes do I have", session).text.startswith("You have 2 notes")


def test_a_real_word_is_not_spelt_into_the_statistics_word(client):
    """"when did the estates general meet" was read as a question about the
    notebook's stats ("estates" is 0.83 close to "stats"), so a history
    question got a note count (dog3-1026 row 10)."""
    with _session() as session:
        _note(session, "Estates General met on 5 May 1789")
        for ask in ("when did the estates general meet", "what is the estates general?", "who wrote my notes on states"):
            result = notebook_stats.answer(ask, session)
            assert result is None, ask
        assert notebook_stats.answer("show my notes statisics", session) is not None


def test_the_closing_line_quotes_a_note_with_its_first_letter_capital():
    from tessellate.ai import composer_tone

    for seed in ("a", "b", "c", "d", "e", "f"):
        line = composer_tone.closing(recent=["robespierre led the committee"], seed=seed)
        assert "robespierre" not in line and "Robespierre led the committee" in line, line


def test_a_recent_count_reads_the_injected_clock_not_the_real_one(client):
    """"how many notes did I write this week" counted from `utcnow()`: a fixed clock gave a window on the real
    calendar (the UAX probe's fixed-clock finding)."""
    from datetime import datetime, timedelta, timezone

    fixed = datetime(2026, 10, 31, 11, 30, tzinfo=timezone.utc)  # a Saturday
    with _session() as session:
        made = _note(session, "written on the fixed Thursday")
        made.created_at = fixed - timedelta(days=2)
        session.commit()
        said = notebook_stats.answer("how many notes did I write this week", session, now=fixed)
        assert said is not None and said.text == "You have written 1 note this week.", said and said.text
        assert notebook_stats.answer_chat("how many notes did I write last week", session, now=fixed).text.startswith("You wrote no notes")


def test_a16_a_count_answer_carries_a_measure_that_names_where_it_came_from(client):
    from datetime import datetime

    session = _session()
    _note(session, "one", tags=["gym"])
    _note(session, "two", tags=["gym"])
    session.commit()
    said = notebook_stats.answer("how many notes are tagged gym", session, now=datetime(2026, 11, 14, 12, 0))
    assert said is not None
    measure = said.measures()[0]
    assert isinstance(measure, stat_answer.Measure)
    #: L-chat-93 moved the intent: `derived_from` is the recountable query (it was the fact's label, "notes").
    assert (measure.kind, measure.value) == (said.kind, 2) and measure.derived_from.startswith("filter:") and '"tag": "gym"' in measure.derived_from, said.facts


def test_a16_every_stated_count_recounts_from_its_derived_from_query(client):
    """L-chat-93: `derived_from` is a query the eval runs again, not the fact's label."""
    from datetime import datetime

    from tessellate.ai import notebook_recount

    session = _session()
    _note(session, "alpha beta", tags=["gym"])
    _note(session, "beta gamma", tags=["gym", "food"])
    _note(session, "delta")
    session.commit()
    now = datetime(2026, 11, 14, 12, 0)
    asked = {
        "how many notes do I have": "notes", "how many notes are tagged gym": "filter:", "how many gym notes": "tag:gym",
        "beta comes up in how many notes": "mention:beta", "how many untagged notes": "untagged", "how many words have I written": "words",
        "how many tags do I have": "tags", "how many notes did I write today": "created@", "how many notes are unlinked": "filter:",
    }
    seen = {}
    for question, prefix in asked.items():
        said = notebook_stats.answer(question, session, now=now)
        assert said is not None and said.measures(), question
        for measure in said.measures():
            seen[question] = measure
            assert not measure.derived_from.startswith("label:") or measure.derived_from == "label:total", (question, measure)
            assert notebook_recount.recount(session, measure) == measure.value, (question, measure)
        assert said.measures()[0].derived_from.startswith(prefix), (question, said.measures())
    assert seen["how many gym notes"].value == 2
    #: A wrong value is caught: the eval recount is not a copy of the stated number.
    wrong = stat_answer.Measure("tag-count", 99, "tag:gym")
    assert notebook_recount.recount(session, wrong) == 2


def test_most_common_topics_is_the_subjects_reader_716(client):
    """L-chat-716: the bare phrasings answered 'I did not catch what it was after'."""
    with _session() as session:
        _note(session, "a", ["work"])
        session.commit()
        for phrasing in ("most common topics", "what are my most common topics", "my top topics", "what are the most frequent subjects"):
            got = notebook_stats.answer(phrasing, session)
            assert got is not None and got.kind == "subjects", phrasing
