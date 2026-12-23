"""DOCUMENTS_PLAN 24 row 9 (Brief 76): replace in every document, one undo step.

`POST /documents/contents` writes many documents' text in one transaction:
the replace sends the results, its undo the originals. Driven in the app by
`scratchpad/ui-sweeps/docreplace76.js` (fifty documents, one Ctrl+Z).
"""

from __future__ import annotations
from tests._js_scope import unwrapped

from tessellate.api.edit_conflicts import content_hash
from tests._app_js import documents_text, with_pieces, shared_js


def _make(client, title, content):
    return client.post("/documents", json={"title": title, "content": content}).json()


def test_fifty_documents_are_written_and_written_back_whole(client):
    docs = [_make(client, f"Doc {n}", f"colour {n} and colour") for n in range(50)]
    replaced = [{"id": d["id"], "content": d["content"].replace("colour", "color")} for d in docs]
    first = client.post("/documents/contents", json={"documents": replaced})
    assert first.status_code == 200 and len(first.json()["updated"]) == 50
    did = docs[7]["id"]
    seven = client.get(f"/documents/{did}").json()
    assert seven["content"] == "color 7 and color"
    history = client.get(f"/documents/{did}/revisions").json()
    assert len(history) == 1, "the version it replaced is kept"
    back = client.post("/documents/contents", json={"documents": [{"id": d["id"], "content": d["content"]} for d in docs]})
    assert len(back.json()["updated"]) == 50
    after = [client.get(f"/documents/{d['id']}").json()["content"] for d in docs]
    assert after == [d["content"] for d in docs]


def test_an_unknown_id_writes_nothing(client):
    doc = _make(client, "Kept", "same words")
    refused = client.post(
        "/documents/contents",
        json={"documents": [{"id": doc["id"], "content": "changed"}, {"id": 999999, "content": "x"}]},
    )
    assert refused.status_code == 404
    kept = client.get(f"/documents/{doc['id']}").json()
    assert kept["content"] == "same words"


def test_an_unchanged_document_is_not_history(client):
    doc = _make(client, "Same", "unchanged")
    same = client.post("/documents/contents", json={"documents": [{"id": doc["id"], "content": "unchanged"}]})
    assert same.json()["updated"] == []
    twice = client.post("/documents/contents", json={"documents": [{"id": doc["id"], "content": "a"}, {"id": doc["id"], "content": "b"}]})
    assert twice.status_code == 422


def test_the_dialog_replaces_through_one_request_and_one_undo_step():
    from tests._app_js import INDEX_HTML, JS_DIR

    js = unwrapped((JS_DIR / "documents-replace.js").read_text(encoding="utf-8"))
    start = js.index("async function runDocReplace(")
    body = js[start: js.index("\n}\n", start)]
    assert "offerUndo(" in body and "docWriteContents(before, hashes)" in body
    assert '"/documents/contents"' in js
    from tests._app_js import documents_text

    #: The palette's row stays with the other rows in documents.js.
    assert 'id: "replace-documents"' in documents_text() and "openDocReplace()" in documents_text()
    html = INDEX_HTML.read_text(encoding="utf-8")
    for control in ("doc-replace-find", "doc-replace-with", "doc-replace-regex", "doc-replace-case", "doc-replace-run"):
        assert f'id="{control}"' in html, control


def test_every_documents_text_is_read_in_one_request(client):
    """OPEN row 1055: the scan read `/documents` (one page) and then each
    document by its own request, so past the first page it missed documents
    and at fifty it cost fifty-one requests."""
    docs = [_make(client, f"Doc {n}", f"text {n}") for n in range(3)]
    archived = _make(client, "Shelved", "text shelved")
    client.put(f"/documents/{archived['id']}/archive")
    got = client.get("/documents/contents")
    assert got.status_code == 200
    rows = {row["id"]: row for row in got.json()}
    assert set(rows) == {d["id"] for d in docs}
    assert rows[docs[1]["id"]] == {"id": docs[1]["id"], "title": "Doc 1", "file_type": "md", "content": "text 1", "content_hash": content_hash("text 1")}


def test_the_scan_is_one_request_and_the_dock_menu_has_the_row():
    from tests._app_js import INDEX_HTML, JS_DIR

    js = unwrapped((JS_DIR / "documents-replace.js").read_text(encoding="utf-8"))
    start = js.index("async function docReplaceScan(")
    body = js[start: js.index("\n}\n", start)]
    assert 'apiJson("/documents/contents")' in body and "/documents/${" not in body
    html = INDEX_HTML.read_text(encoding="utf-8")
    menu = html[html.index('id="doc-dock-menu"'): html.index("</details>", html.index('id="doc-dock-menu"'))]
    assert 'id="doc-replace-everywhere"' in menu
    from tests._app_js import documents_text

    assert '$("doc-replace-everywhere")' in documents_text()


def test_an_undo_over_a_later_edit_writes_nothing(client):
    """Audit 1028 D11: the undo wrote the old text back with no hash check,
    wiping any edit made to one of those documents since. Each item carries
    the hash of the text it was worked out from; one stale item refuses the
    whole batch, the way the batch lands whole."""
    a, b = _make(client, "A", "colour a"), _make(client, "B", "colour b")
    scan = {row["id"]: row for row in client.get("/documents/contents").json()}
    replaced = [{"id": d["id"], "content": d["content"].replace("colour", "color"), "base_hash": scan[d["id"]]["content_hash"]} for d in (a, b)]
    hashes = client.post("/documents/contents", json={"documents": replaced}).json()["hashes"]
    edited = client.get(f"/documents/{b['id']}").json()
    client.put(f"/documents/{b['id']}", json={"content": "color b, and a later line", "base_hash": edited["content_hash"]})
    undo = [{"id": d["id"], "content": d["content"], "base_hash": hashes[str(d["id"])]} for d in (a, b)]
    refused = client.post("/documents/contents", json={"documents": undo})
    assert refused.status_code == 409, refused.text
    assert "1 of these documents changed" in refused.json()["detail"]
    assert client.get(f"/documents/{a['id']}").json()["content"] == "color a"
    assert client.get(f"/documents/{b['id']}").json()["content"] == "color b, and a later line"
    #: The hashes the write returned are what the undo needs when nothing moved.
    fresh = {row["id"]: row["content_hash"] for row in client.get("/documents/contents").json()}
    assert fresh[a["id"]] == hashes[str(a["id"])]


def test_an_archived_document_is_not_written_and_media_is_processed(client, monkeypatch):
    """Audit 1028 D13: the batch write skipped the committed-media hook a
    save runs, and wrote into an archived document."""
    from tessellate.api import routes_documents

    seen = []
    monkeypatch.setattr(routes_documents, "_process_committed_media", lambda _s, content: seen.append(content))
    shelved = _make(client, "Shelved", "old words")
    client.put(f"/documents/{shelved['id']}/archive")
    refused = client.post("/documents/contents", json={"documents": [{"id": shelved["id"], "content": "new words"}]})
    assert refused.status_code == 409
    assert client.get(f"/documents/{shelved['id']}").json()["content"] == "old words"
    live = _make(client, "Live", "no picture")
    seen.clear()  # creating a document runs the hook too
    client.post("/documents/contents", json={"documents": [{"id": live["id"], "content": "![](/media/a.png)"}]})
    assert seen == ["![](/media/a.png)"]


def test_whole_word_rows_can_be_left_out_and_show_their_match():
    """D29 (audit 1028): whole word by letters in any script, a box per
    document to leave it out, and the first match in context."""
    import json
    import shutil
    import subprocess

    import pytest

    from tests._app_js import INDEX_HTML, JS_DIR

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    assert 'id="doc-replace-word"' in INDEX_HTML.read_text(encoding="utf-8")
    js = unwrapped((JS_DIR / "documents-replace.js").read_text(encoding="utf-8"))

    def fn(name):
        start = js.index(f"function {name}(")
        return js[start: js.index("\n}\n", start) + 3]

    run = js[js.index("async function runDocReplace("):]
    assert "docReplace.skipped?.has(m.id)" in run[: run.index("\n}\n")]
    script = fn("docReplacePattern") + fn("docReplaceSnippet") + """
const boxes = { "doc-replace-find": { value: "cafe" }, "doc-replace-case": { checked: false },
  "doc-replace-regex": { checked: false }, "doc-replace-word": { checked: true } };
const $ = (id) => boxes[id];
const p = docReplacePattern();
const text = "cafes and café, then Cafe again and cafe.";
const plain = (boxes["doc-replace-word"].checked = false, docReplacePattern());
process.stdout.write(JSON.stringify([text.match(p).length, text.match(plain).length, docReplaceSnippet("x".repeat(50) + " the cafe here", p)]));
"""
    got = json.loads(subprocess.run([node, "-e", shared_js() + script], capture_output=True, text=True, check=True).stdout)
    assert got[:2] == [2, 3], "whole word drops 'cafes' and keeps the two standalone words"
    assert got[2] == "…" + "x" * 25 + " the cafe here", "30 characters each side of the match"


def test_typing_in_the_find_field_does_not_download_every_document_again():
    """Audit 1028 D12: the scan ran on every pause. It now reads once per
    opening, filters the held texts after that, and drops them when
    the dialog closes."""
    from tests._app_js import JS_DIR

    js = unwrapped((JS_DIR / "documents-replace.js").read_text(encoding="utf-8"))
    scan = js[js.index("async function docReplaceScan("): js.index("function docReplaceDisarm")]
    assert "if (!docReplace.pool)" in scan
    opener = js[js.index("async function docReplaceOpen("): js.index("async function docReplaceScan(")]
    assert "docReplace.pool = null;" in opener
    assert 'addEventListener("close", () => { docReplace.pool = null; })' in js
    assert "setTimeout(renderDocReplace, 250)" in js


def test_the_find_panel_reaches_the_every_document_find_and_replace():
    """Audit 1028 D33: one entry point. The find panel carries its words, its
    replacement and its three options to the every-document find and replace,
    which used to start empty from the document menu."""
    import json
    import shutil
    import subprocess

    import pytest

    from tests._app_js import JS_DIR

    docs = documents_text()
    code = with_pieces("documents-code.js")
    replace = unwrapped((JS_DIR / "documents-replace.js").read_text(encoding="utf-8"))
    assert "Find in all documents" in docs and "docFindInDocuments(asked().search)" in docs
    assert "openDocReplace({ find: q.search, replace: q.replace, caseSensitive: q.caseSensitive, regexp: q.regexp, wholeWord: q.wholeWord })" in docs
    assert "return docReplaceOpen(carry);" in docs
    opener = replace[replace.index("async function docReplaceOpen(") : replace.index("async function docReplaceScan(")]
    for field in ("doc-replace-with", "doc-replace-case", "doc-replace-regex", "doc-replace-word"):
        assert f'$("{field}")' in opener, field
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    start = code.index("function docFindInDocuments(")
    fn = code[start : code.index("\n}\n", start) + 3]
    script = fn + """
let seen = [];
var openFinder = (q, o) => seen.push([q, o.kind]);
var docCmView = { state: { selection: { main: { empty: true, head: 0 } } } };
var docWordAt = () => ({ name: "caret" });
docFindInDocuments("typed words");
docFindInDocuments("");
docFindInDocuments({ type: "click" });
process.stdout.write(JSON.stringify(seen));
"""
    got = json.loads(subprocess.run([node, "-e", shared_js() + script], capture_output=True, text=True, check=True).stdout)
    assert got == [["typed words", "document"], ["caret", "document"], ["caret", "document"]]


def test_a_regular_expression_reads_as_it_does_in_the_find_panel():
    """Audit 1028 D33, its second part: the find panel's regexp is multiline and unicode
    (`^## ` finds every heading, `\\p{L}` reads), and the every-document dialog it
    carries the pattern to built `g`/`gi` only, so `^## ` matched the first line
    of a document and `\\p{L}` was an error. A plain find stays plain."""
    import json
    import shutil
    import subprocess

    import pytest

    from tests._app_js import JS_DIR

    if not shutil.which("node"):  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    js = unwrapped((JS_DIR / "documents-replace.js").read_text(encoding="utf-8"))
    fn = js[js.index("function docReplacePattern(") : js.index("//: `carry` is the find panel's query")]
    script = fn + """
const box = { "doc-replace-find": { value: "" }, "doc-replace-regex": { checked: false }, "doc-replace-case": { checked: false }, "doc-replace-word": { checked: false } };
const $ = (id) => box[id];
function ask(find, regex, caseOn = false) {
  box["doc-replace-find"].value = find;
  box["doc-replace-regex"].checked = regex;
  box["doc-replace-case"].checked = caseOn;
  return docReplacePattern();
}
const text = "# One\\n## Two\\ntext\\n## Three";
const out = {
  heads: (text.match(ask("^## ", true)) || []).length,
  letters: ask("\\\\p{L}+", true).error || (text.match(ask("\\\\p{L}+", true)) || []).length,
  oldEscape: ask("a\\\\-b", true).error || "ok",
  plainCaret: text.match(ask("^## ", false)) === null,
  flagsRegex: ask("x", true, true).flags,
  flagsPlain: ask("x", false).flags,
};
process.stdout.write(JSON.stringify(out));
"""
    got = json.loads(subprocess.run(["node", "-e", shared_js() + script], capture_output=True, text=True, check=True).stdout)
    assert got["heads"] == 2, "^ anchors a line, as in the find panel"
    assert got["letters"] == 4, "a unicode property escape reads"
    assert got["oldEscape"] == "ok", "a pattern that read before still reads"
    assert got["plainCaret"], "a plain find is not a pattern"
    assert got["flagsRegex"] == "gmu"
    assert got["flagsPlain"] == "gi"
