"""Source text: the graph popup's Save must carry the hash its text was loaded from (deep audit 2026-12-06 graph #1).

L-graph-33: the popup sent `{content, tags}` with no `base_hash`, so a save
from another window in between was silently overwritten (driven: PUT 200, the
other window's line gone, no prompt). Every other note editor sends the hash
it opened on and asks through `editConflictPrompt` on a 409.
"""

from tests._app_js import with_pieces

GRAPH = with_pieces("graph.js")


def _fn(name: str, kind: str = "function") -> str:
    start = GRAPH.index(f"{kind} {name}(")
    return GRAPH[start : GRAPH.index("\n}\n", start) + 2]


def test_the_popup_remembers_the_hash_it_loaded():
    opened = _fn("openGraphPopup", "async function")
    assert "hash: entry.content_hash" in opened


def test_save_sends_the_hash_and_asks_on_a_conflict():
    save = _fn("saveGraphPopup", "async function")
    assert "base_hash: base" in save and "let base = was.hash" in save
    assert "isEditConflict(error)" in save and 'editConflictPrompt({ noun: "note"' in save
    # Take theirs puts the other window's text in the form; keep mine saves again over it.
    assert 'answer === "mine"' in save and "base = current.content_hash" in save
    assert 'answer === "theirs"' in save and '$("graph-popup-content").value = current.content' in save


def test_a_stale_hash_is_refused(client):
    made = client.post("/entries", json={"content": "popup opened on this"}).json()
    other = client.put(f"/entries/{made['id']}", json={"content": "saved in another window", "base_hash": made["content_hash"]})
    assert other.status_code == 200
    late = client.put(f"/entries/{made['id']}", json={"content": "typed in the popup", "base_hash": made["content_hash"]})
    assert late.status_code == 409 and late.json()["detail"]["code"] == "edit_conflict"
