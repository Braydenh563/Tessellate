"""Source text: the three calls are in lazy browser bundles no Python test loads.

Three functions private to a wrapped documents file were called bare from another file (audit 2026-12-21):
HTML, Word and slides export threw "docColumnsApply is not defined", the table menu's Sum/Average/Count
threw, and reopening a resolved comment threw. Each is now reached through an exported neighbour (the
shared-scope cap leaves no room for new names)."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

#: (private name, home file, the exported path others call, files that call it)
REACHED = [
    ("docColumnsApply", "documents-columns.js", "docColumnsField.apply", ["documents-export.js", "documents-word.js"]),
    ("docTableSetCellEdits", "documents-tables.js", "docTableApplyEdits.setCellEdits", ["documents-tablemenu.js"]),
    ("docCommentSkipMask", "documents-comments.js", "docCommentStrip.skipMask", ["documents-threads.js"]),
]


def test_private_documents_functions_are_reached_through_exports():
    import re

    for name, home, path, callers in REACHED:
        text = (JS / home).read_text(encoding="utf-8")
        owner, prop = path.split(".")
        assert re.search(rf"\b{owner}\.{prop}\s*=\s*{name}\b|\b{prop}:\s*{name}\b", text), f"{home} does not hang {name} on {path}"
        for caller in callers:
            src = (JS / caller).read_text(encoding="utf-8")
            assert not re.search(rf"(?<![.\w$]){name}\b", src), f"{caller} calls the private {name} bare"
            assert path in src, f"{caller} does not call {path}"


def test_the_template_dialog_is_named():
    html = (JS.parent / "index.html").read_text(encoding="utf-8")
    assert 'id="doc-template-dialog"' in html
    assert 'aria-labelledby="doc-template-title"' in html and 'id="doc-template-title"' in html


def test_a_nul_character_is_refused_in_a_document(client):
    codes = [
        client.post("/documents", json={"title": "a\x00b"}).status_code,
        client.post("/documents", json={"title": "ok", "content": "x\x00y"}).status_code,
    ]
    made = client.post("/documents", json={"title": "ok", "content": "fine"}).json()
    url = f"/documents/{made['id']}"
    codes += [
        client.put(url, json={"content": "x\x00y"}).status_code,
        client.put(url, json={"title": "x\x00y"}).status_code,
        client.put(url, json={"content": "fine two"}).status_code,
    ]
    assert codes == [422, 422, 422, 422, 200]
