"""A saved search, a saved filter and a ```query block follow a renamed tag, category, space or group (L-general-3329,
2026-12-22): each kept the old word, and found nothing from then on."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tessellate.entry.saved_words import renamed_query
from tests._app_js import JS_DIR

NODE = shutil.which("node")


def _ok(response) -> dict:
    assert response.status_code in (200, 201), response.text
    return response.json()


def _save(client, finds: list[str], filters: list[str] = ()) -> None:
    def rows(queries):  # noqa: ANN001, ANN202
        return [{"name": f"S{i}", "query": q} for i, q in enumerate(queries)]

    _ok(client.put("/preferences", json={"saved_finds": rows(finds), "saved_searches": rows(filters)}))


def _saved(client) -> tuple[list[str], list[str]]:
    prefs = _ok(client.get("/preferences"))
    return [r["query"] for r in prefs["saved_finds"]], [r["query"] for r in prefs["saved_searches"]]


def _note(client, **more) -> int:
    return _ok(client.post("/entries", json={"content": "The bed by the gate", **more}))["id"]


def _document(client, words: str) -> int:
    return _ok(client.post("/documents", json={"title": "Sheet", "content": words}))["id"]


def _text(client, document: int) -> str:
    return _ok(client.get(f"/documents/{document}"))["content"]


@pytest.mark.parametrize(("query", "kind", "now"), [
    ("tag:garden beans", "tag", "tag:plot beans"),
    ("-tag:Garden #garden/beds", "tag", "-tag:plot #plot/beds"),
    ('tag:"garden" tags:#garden', "tag", "tag:plot tags:#plot"),
    ("garden tag:gardens title:garden xtag:garden", "tag", "garden tag:gardens title:garden xtag:garden"),
    ("cat:garden category:garden -cat:garden", "category", "cat:plot category:plot -cat:plot"),
    ("in:garden space:garden", "space", "in:plot space:plot"),
    ("in:garden", "category", "in:garden"),
    ("group:garden tag:garden", "group", "group:plot tag:garden"),
])
def test_what_a_query_says_after_a_rename(query, kind, now):
    assert renamed_query(query, kind, {"garden": "plot"}) == now


def test_a_name_of_two_words_is_quoted_both_ways():
    assert renamed_query("cat:garden", "category", {"garden": "Back garden"}) == 'cat:"Back garden"'
    assert renamed_query('cat:"Back garden" x', "category", {"Back garden": "plot"}) == "cat:plot x"
    assert renamed_query("#garden", "tag", {"garden": "back garden"}) == 'tag:"back garden"'


BLOCK = "tag:garden\n\n```query\nsearch: tag:garden beans\nlimit: 5\n```\n\n```query\nsaved: tag:garden\n```\n"


def test_a_tag_rename_a_merge_and_their_undo(client):
    _note(client, tags=["garden"])
    _note(client, tags=["plot"])
    _save(client, ["tag:garden", "tag:other"], ["#garden is:pinned"])
    document = _document(client, BLOCK)
    done = _ok(client.post("/tags/merge", json={"names": ["garden"], "into": "plot"}))
    assert _saved(client) == (["tag:plot", "tag:other"], ["#plot is:pinned"])
    assert _text(client, document) == BLOCK.replace("search: tag:garden", "search: tag:plot")
    again = _ok(client.post("/tags/queries/restore", json=done["queries"]))
    assert _saved(client) == (["tag:garden", "tag:other"], ["#garden is:pinned"])
    assert _text(client, document) == BLOCK
    _ok(client.post("/tags/queries/restore", json=again))  # Redo
    assert _saved(client)[0][0] == "tag:plot"
    _ok(client.post("/tags/rename", json={"old": "plot", "new": "beds"}))
    assert _saved(client)[0][0] == "tag:beds"


def test_an_undo_leaves_a_search_changed_since(client):
    _note(client, tags=["garden"])
    _save(client, ["tag:garden"])
    done = _ok(client.post("/tags/rename", json={"old": "garden", "new": "plot"}))
    _save(client, ["tag:plot is:pinned"])
    assert _ok(client.post("/tags/queries/restore", json=done["queries"])) == {"saved": [], "documents": []}
    assert _saved(client)[0] == ["tag:plot is:pinned"]


@pytest.mark.parametrize("how", ["rename", "merge", "delete"])
def test_a_category_by_each_way_it_loses_its_name(client, how):
    _note(client, category="Garden")
    _note(client, category="Plot")
    _save(client, ["cat:garden"], ["in:Garden"])
    ids = {c["name"]: c["id"] for c in _ok(client.get("/categories"))}
    garden, plot = ids["Garden"], ids["Plot"]
    if how == "rename":
        done = _ok(client.put(f"/categories/{garden}", json={"name": "Plot"}))
    elif how == "merge":
        done = _ok(client.post(f"/categories/{garden}/merge", json={"into": plot}))
    else:
        done = _ok(client.delete(f"/categories/{garden}?into={plot}"))
    assert _saved(client) == (["cat:Plot"], ["in:Plot"])
    assert len(done["queries"]["saved"]) == 2


def test_a_space_and_a_group(client):
    space = _ok(client.post("/spaces", json={"name": "Uni"}))["id"]
    group = _ok(client.post("/groups", json={"name": "Trip"}))["id"]
    _save(client, ["in:uni group:trip"])
    _ok(client.put(f"/spaces/{space}", json={"name": "College"}))
    _ok(client.patch(f"/groups/{group}", json={"name": "Trip plan"}))
    assert _saved(client)[0] == ['in:College group:"Trip plan"']


def test_the_assistants_rename_and_the_way_back(client, session):
    from tessellate.ai import tools  # noqa: PLC0415

    _note(client, tags=["garden"])
    _save(client, ["tag:garden"])
    done = tools.execute_tool(session, "rename_tag", {"old": "garden", "new": "plot"})
    assert _saved(client)[0] == ["tag:plot"]
    tools.execute_tool(session, done["undo"]["tool"], done["undo"]["arguments"])
    assert _saved(client)[0] == ["tag:garden"]


def _undone(session, answer: dict) -> None:  # noqa: ANN001
    from tessellate.ai import tools  # noqa: PLC0415

    step = answer["undo"]
    for one in step["steps"] if step["tool"] == "batch" else [step]:
        assert "error" not in tools.execute_tool(session, one["tool"], one["arguments"])


@pytest.mark.parametrize("held", [True, False])
def test_undoing_the_assistants_category_merge_puts_the_searches_back(client, session, held):
    """L-general-5407: the notes went back and the searches stayed on the category merged into."""
    from tessellate.ai import tools  # noqa: PLC0415

    for name in ("wrok", "Work"):
        _ok(client.post("/categories", json={"name": name}))
    if held:
        _note(client, category="wrok")
    _save(client, ["cat:wrok beans", "cat:Work"])
    document = _document(client, "```query\ncat:wrok\n```\n")
    done = tools.execute_tool(session, "merge_categories", {"from": "wrok", "into": "Work"})
    assert _saved(client)[0] == ["cat:Work beans", "cat:Work"] and "cat:Work" in _text(client, document)
    _undone(session, done)
    session.expire_all()
    assert _saved(client)[0] == ["cat:wrok beans", "cat:Work"] and "cat:wrok" in _text(client, document)


def test_undoing_the_assistants_tag_rename_leaves_a_search_that_always_said_the_new_name(client, session):
    from tessellate.ai import tools  # noqa: PLC0415

    _note(client, tags=["garden"]), _note(client, tags=["plot"])
    _save(client, ["tag:garden", "tag:plot"])
    done = tools.execute_tool(session, "rename_tag", {"old": "garden", "new": "plot"})
    assert _saved(client)[0] == ["tag:plot", "tag:plot"]
    _undone(session, done)
    assert _saved(client)[0] == ["tag:garden", "tag:plot"]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_message_says_what_followed():
    script = "const window = {}; const nounCount = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;\n" + (
        JS_DIR / "saved-words.js").read_text(encoding="utf-8") + """
    const line = (saved, documents) => window.savedWords.line({ saved: Array(saved).fill({}), documents: Array(documents).fill({}) });
    console.log(JSON.stringify([line(0, 0), line(1, 0), line(2, 0), line(0, 1), line(2, 3), window.savedWords.line(null)]));
    """
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [
        "", " 1 saved search follows.", " 2 saved searches follow.", " The searches in 1 document follow.",
        " 2 saved searches and the searches in 3 documents follow.", "",
    ]
