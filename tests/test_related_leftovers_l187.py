"""Source text: the finder and the chat-pool call sites are read as text, because the finder runs only in a browser (driven by hand with Playwright, see CHANGELOG) and chat_pool needs a model.

L-general-187 to 191: the leftovers of the related-words and own-vocabulary work.

187 tag suggest and category filing read related words; 188 the page's meaning
fold keeps the server's two rules (asked of `GET /read/fold-check`); 189 a
search that finds nothing says "maybe you mean" with the nearest title; 190
Chat's note find reads related words; 191 the pairs no shipped list holds
(`ai/related_pairs.py`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.ai import lexical_filing, meaning, related_terms, tagging
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


@pytest.fixture()
def pinned(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


# --- 191 -------------------------------------------------------------------
@pytest.mark.parametrize(
    ("word", "near"),
    [("arrows", "roadmap"), ("dawn", "sunrise"), ("sunrise", "dawn"), ("shrine", "temple"), ("registering", "sign up"), ("kyoto", "japan")],
)
def test_the_hand_kept_pairs_are_related(word, near):
    assert near in related_terms.related(word)


def test_the_pairs_are_lower_case_words_with_no_repeat_group():
    from tessellate.ai import related_pairs

    for group in related_pairs.GROUPS:
        assert all(w == w.lower().strip() and w for w in group), group
        assert len(set(group)) == len(group), group
    assert len(related_pairs.GROUPS) <= 30, "a small hand-kept table, not a thesaurus"


@pytest.mark.parametrize(
    ("note", "query"),
    [
        ("Product roadmap for launch week", "arrows for the launch"),
        ("Temple visit at sunrise, bring coins", "shrine at dawn"),
        ("Sign up flow: new users land on the form", "new users registering"),
    ],
)
def test_the_three_missed_meaning_queries_find_their_note(session, pinned, note, query):
    from tessellate.search import engine

    made = manager.create_entry(session, note, tags=[])
    manager.create_entry(session, "Banana bread with walnuts", tags=[])
    session.commit()
    assert [hit.ref_id for hit in engine.search(session, query, ctx=None)][:1] == [made.id]


# --- 187 -------------------------------------------------------------------
@pytest.fixture()
def tagged(session, pinned):
    for content, tags in [
        ("Running log: five km along the river", ["running"]),
        ("Running shoes wear out at six hundred km", ["running"]),
        ("Japan trip: Tokyo first, then the temples", ["japan"]),
        ("Japan itinerary, day by day", ["japan"]),
        ("Statistics lecture: variance and the mean", ["statistics"]),
        ("Statistics exercise sheet three", ["statistics"]),
        ("Sourdough starter feeding schedule", ["baking"]),
    ]:
        manager.create_entry(session, content, tags=tags)
    session.commit()


@pytest.mark.parametrize(
    ("content", "tag"),
    [("Kyoto trip next spring, book the ryokan", "japan"), ("Jogging before work on Tuesday", "running")],
)
def test_tag_suggest_reads_a_related_word_as_the_tag_it_names(session, tagged, content, tag):
    assert tag in tagging.suggest(session, content, have=[])


def test_tag_suggest_reads_a_topics_term_that_opens_a_note_as_its_tag(session, tagged):
    """L-general-432: "Probability" is Statistics' term, and the note opens with it; "warranty" mid-line is not."""
    assert "statistics" in tagging.suggest(session, "Probability homework", have=[])


def test_a_related_word_is_read_only_when_nothing_else_is_offered(session, tagged):
    """"seminar" is a word for #lecture, but a note that already says #statistics keeps only its own."""
    manager.create_entry(session, "Lecture one", tags=["lecture"])
    session.commit()
    assert tagging.suggest(session, "Statistics seminar", have=[]) == ["statistics"]


def test_tag_suggest_does_not_offer_a_tag_for_an_unrelated_note(session, tagged):
    assert tagging.suggest(session, "Pick up the dry cleaning", have=[]) == []


def test_tag_suggest_does_not_read_a_topic_word_as_a_tag(session, tagged):
    """"warranty" belongs to the Shopping topic; it is not a word for #shopping (the eval's floor)."""
    manager.create_entry(session, "Shopping list: rice, eggs", tags=["shopping"])
    session.commit()
    assert "shopping" not in tagging.suggest(session, "Headphones, keep for the warranty", have=[])


@pytest.fixture()
def categories(session, pinned):
    for name, notes in {
        "Running": ["Hill reps on Tuesday", "Tempo session along the canal"],
        "Cooking": ["Lentil soup with cumin", "Sourdough starter needs feeding"],
    }.items():
        for note in notes:
            manager.create_entry(session, note, category_name=name)
    session.commit()


def test_filing_folds_a_typo_to_a_category_name(session, categories):
    decision = lexical_filing.decide(session, "Runing on Tuesday morning")
    assert decision.ranked and decision.ranked[0].name == "Running"


def test_filing_reads_a_word_for_the_category_name(session, categories):
    """L-general-431: a note about Jogging files under Running."""
    decision = lexical_filing.decide(session, "Jogging before work on Tuesday")
    assert decision.ranked and decision.ranked[0].name == "Running"
    assert decision.ranked[0].named


def test_filing_does_not_read_a_name_word_amid_another_topics_words(session, categories):
    """"holiday" names Travel, but a standing order for a fund is Money's (the held-out note)."""
    manager.create_entry(session, "Holiday booked", category_name="Travel")
    manager.create_entry(session, "Trip to Rome", category_name="Travel")
    session.commit()
    decision = lexical_filing.decide(session, "Set up a standing order for the holiday fund")
    assert not any(c.name == "Travel" and c.named for c in decision.ranked)


def test_filing_leaves_an_unrelated_note_unplaced(session, categories):
    decision = lexical_filing.decide(session, "Pick up the dry cleaning")
    assert not decision.ranked or decision.ranked[0].score < 0.3


# --- 188 -------------------------------------------------------------------
def test_fold_allowed_refuses_an_english_word_and_the_persons_own(session, pinned):
    from tessellate.ai import own_words

    own_words.remember({"signup"})
    try:
        assert not meaning.fold_allowed("rest", "reset")
        assert not meaning.fold_allowed("signup", "sign")
        assert meaning.fold_allowed("setings", "settings")
    finally:
        own_words.clear()


def test_the_fold_check_route_answers_refusals(client, session, pinned):
    manager.create_entry(session, "Signup sheet for the club", tags=[])
    session.commit()
    body = client.get("/read/fold-check", params={"pairs": "rest|reset,signup|sign,setings|settings"}).json()
    assert sorted(map(tuple, body["refused"])) == [("rest", "reset"), ("signup", "sign")]


def test_the_page_keeps_a_fold_the_server_refused():
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    script = f"""
const vm = require("vm");
const table = {{ groups: [["reset", "restart"]], filler: [] }};
const asked = [];
const ctx = {{
  apiJson: (path, opts) => {{
    if (path.startsWith("/read/fold-check")) {{ const pairs = decodeURIComponent(path.split("pairs=")[1]).split(",").map((p) => p.split("|")); asked.push(...pairs); return Promise.resolve({{ refused: pairs }}); }}
    return Promise.resolve(table);
  }},
  document: {{ dispatchEvent() {{ ctx.ready = (ctx.ready || 0) + 1; }} }}, Event, console,
}};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(require("fs").readFileSync({json.dumps(str(JS / "meaning.js"))}, "utf8"), ctx);
(async () => {{
  vm.runInContext("meaningAsk()", ctx);
  await new Promise((r) => setTimeout(r, 20));
  const first = vm.runInContext('meaningAlts("rest")', ctx);
  await new Promise((r) => setTimeout(r, 20));
  const second = vm.runInContext('meaningAlts("rest")', ctx);
  process.stdout.write(JSON.stringify({{ first, second, asked, ready: ctx.ready }}));
}})();
"""
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["asked"] == [["rest", "reset"]]
    assert got["second"] == [["rest"]], got
    assert got["ready"] >= 2, "the boxes read the query again when the verdict lands"


# --- 189 -------------------------------------------------------------------
@pytest.fixture()
def titled(session, pinned):
    manager.create_entry(session, "# Sourdough starter schedule\nFeed it twice a day.", tags=[])
    manager.create_entry(session, "# Tax return 2025\nForms are in the blue folder.", tags=[])
    session.commit()


def test_a_search_that_finds_nothing_names_the_nearest_title(client, titled):
    # Asked with "sour dough" until 2026-12-27: that is inside the title, so the search now finds the note itself.
    body = client.get("/search", params={"q": "sower dough"}).json()
    assert body["hits"] == []
    assert body["nearest"]["title"] == "Sourdough starter schedule"
    inside = client.get("/search", params={"q": "sour dough"}).json()
    assert inside["hits"][0]["title"] == "Sourdough starter schedule"


def test_a_search_with_hits_names_no_nearest_title(client, titled):
    assert client.get("/search", params={"q": "sourdough"}).json().get("nearest") is None


def test_a_query_near_no_title_names_none(client, titled):
    body = client.get("/search", params={"q": "zebra violin"}).json()
    assert body["hits"] == [] and body.get("nearest") is None


def test_the_finder_offers_the_nearest_title():
    js = (JS / "search.js").read_text(encoding="utf-8")
    assert "finderState.nearest" in js and "Maybe you mean" in js


# --- 190 -------------------------------------------------------------------
def test_the_chat_find_reads_related_words(session, pinned):
    from tessellate.search import search_manager

    note = manager.create_entry(session, "Running log: five km along the river", tags=[])
    manager.create_entry(session, "Banana bread with walnuts", tags=[])
    session.commit()
    assert search_manager.keyword_search(session, "jogging") == []
    assert [e.id for e in search_manager.keyword_search(session, "jogging", related=True)] == [note.id]


def test_the_chat_find_call_sites_ask_for_related_words():
    from tessellate.api import chat_pool
    from tessellate.search import search_manager

    assert "limit=POOL_COUNT_LIMIT, related=True" in Path(chat_pool.__file__).read_text(encoding="utf-8")
    # f4df75d6: a subject that is a category's whole name is not widened by the thesaurus.
    assert "limit=FUSION_DEPTH, related=_category_named_whole(session, subject) is None" in Path(search_manager.__file__).read_text(encoding="utf-8")
