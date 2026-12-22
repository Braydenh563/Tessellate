"""The note named exactly what was typed comes first, everywhere (L-general-127).

bm25 was normalised against the best row of the result set, so every note that
held the typed words once scored the same 0.5 and was listed by id. In a
notebook of "Titled note 1" to "Titled note 60", `/search?q=Titled note 1` put
the note with that title at 18 of 39; the palette (Enter opens the first hit)
opened "Titled note 191" and chat answered with "Titled note 51". One title
reading (`search/title_rank.py`) ranks exact title, then a title that starts
with the words, then the rest, for the search box, the palette, the finder and
chat's note retrieval, which all ask the same two functions.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

from tessellate.search import search_manager, title_rank


def _note(client, content: str) -> int:
    reply = client.post("/entries", json={"content": content})
    assert reply.status_code in (200, 201), reply.text
    return reply.json()["id"]


@pytest.fixture()
def notebook(client):
    """Sixty numbered notes, then notes that only mention the title, newest last."""
    ids = {n: _note(client, f"# Titled note {n}\n\nBody number {n}.") for n in range(1, 61)}
    for n in range(3):
        _note(client, f"Meeting {n}: we went over titled note 1 and titled note 1 again.")
    return ids


def _titles(client, q: str, **params) -> list[str]:
    reply = client.get("/search", params={"q": q, "kind": "note", "limit": 50, **params})
    assert reply.status_code == 200, reply.text
    return [hit["title"] for hit in reply.json()["hits"]]


def test_the_exact_title_is_the_first_hit(client, notebook):
    assert _titles(client, "Titled note 1")[0] == "Titled note 1"


def test_titles_that_start_with_the_words_follow_the_exact_one(client, notebook):
    got = _titles(client, "Titled note 1")
    starts = [i for i, title in enumerate(got) if title.lower().startswith("titled note 1")]
    others = [i for i, title in enumerate(got) if not title.lower().startswith("titled note 1")]
    assert starts and others
    assert max(starts) < min(others), got[:14]


def test_case_and_punctuation_do_not_hide_the_exact_title(client, notebook):
    assert _titles(client, "titled NOTE 7")[0] == "Titled note 7"


def test_the_palette_and_the_finder_read_the_same_order(client, notebook):
    """They are the one `/search` with a limit and a kind, so the exact title is first at every limit."""
    for limit in (3, 8, 50):
        assert _titles(client, "Titled note 12", limit=limit)[0] == "Titled note 12"


def test_chat_retrieval_puts_the_exact_title_first(session, notebook):
    found = search_manager.keyword_search(session, "Titled note 1", limit=10)
    assert title_rank.opening(found[0].content) == "Titled note 1"


def test_chat_ranking_reads_the_title_after_the_fusion(session, notebook):
    from tessellate.core.database import Entry

    named = session.query(Entry).filter(Entry.content.like("# Titled note 5\n%")).one()
    other = session.query(Entry).filter(Entry.content.like("# Titled note 50\n%")).one()
    ranked, _mode = search_manager._rank(  # noqa: SLF001
        [(other, 0.9), (named, 0.5)], [other, named], 5, "Titled note 5"
    )
    assert ranked[0].id == named.id


def test_a_filter_only_search_is_left_alone(client, notebook):
    reply = client.get("/search", params={"q": "kind:note", "limit": 5})
    assert reply.status_code == 200
    assert len(reply.json()["hits"]) == 5


def test_the_reading_itself():
    assert title_rank.tier("Titled note 1", "titled  NOTE 1!") == title_rank.EXACT
    assert title_rank.tier("Titled note 10", "titled note 1") == title_rank.PREFIX
    assert title_rank.tier("An old titled note 1", "titled note 1") == title_rank.NONE
    assert title_rank.tier("", "x") == title_rank.NONE
    assert title_rank.tier("x", "") == title_rank.NONE
    assert title_rank.lifted(-2.0, -4.0, title_rank.NONE) == -2.0
    assert title_rank.lifted(-2.0, -4.0, title_rank.EXACT) < title_rank.lifted(-2.0, -4.0, title_rank.PREFIX) < -2.0
    assert title_rank.lifted(0.0, 0.0, title_rank.EXACT) == 0.0


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_wiki_picker_puts_the_exact_title_before_titles_that_start_with_it():
    source = frontend_text("editor.js")
    match = re.search(r"^function editorLinkMatches\(needle\) \{.*?^\}", source, re.S | re.M)
    assert match
    entries = [{"id": 9 - i, "content": f"# Titled note {n}\n\nx", "is_private": False} for i, n in enumerate((10, 11, 1))]
    script = f"""
const allEntries = {json.dumps(entries)};
const editorDocumentCache = [];
const editorFileCache = [];
const editorMenuState = {{}};
const editorServed = () => null;
const stripFrontmatter = (content) => String(content || '');
const mapBoardRows = () => [];
const loadMapBoardIndex = () => {{}};
const noteNamePlain = (content, limit = 0) => {{ const name = String(content).split('\\n').find((l) => l.trim()).replace(/^#+\\s*/, '').trim(); return limit ? name.slice(0, limit) : name; }};
{match.group(0)}
process.stdout.write(JSON.stringify(editorLinkMatches('Titled note 1').filter((i) => i.group === 'Notes').map((i) => i.value)));
"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got[0] == "Titled note 1", got
