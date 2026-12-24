"""Source text: each list function is cut out of its script and run in node, the Documents one up to its drawing half, which needs a page.

A Library list draws the answer to what is in its box now (hunt 2026-12-22).

Three searches in the Library painted whichever answer came last. Measured in
the browser with the first request held for 1.5 s: Contacts read "ada" over
Grace Hopper (the answer to "gr"), Documents read "zzqq" over every document
holding an "e", and the All view with Search by meaning on read "zzqq" over
the three notes found for "water".
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HELD = """
const box = { value: "" }, waiting = {};
const held = (key, answer) => new Promise((done) => { waiting[key] = () => done(answer); });
const nounCount = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const settle = async () => { for (let i = 0; i < 20; i++) await null; };
"""


def _function(source: str, head: str, end: str = "\n}\n") -> str:
    start = source.index(head)
    return source[start : source.index(end, start) + len(end)]


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_contacts():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = (JS_DIR / "contacts.js").read_text(encoding="utf-8")
    got = _node(
        HELD
        + """
const list = { rows: [], replaceChildren(...rows) { this.rows = rows; } };
const $ = (id) => (id === "contacts-search" ? box : list);
const contactPages = (q) => held(q, { contacts: [q], total: 1 });
const contactListRow = (row) => row, contactsEmpty = (kind) => kind, contactsWebStale = () => {};
const contactFilters = (rows) => rows, contactItems = (rows) => ({ nodes: rows, order: rows }), nounCount = () => "";
const prefs = { get: (_key, fallback) => fallback };
"""
        + _function(source, "  async function renderContacts() {", "\n  }\n")
        + """
(async () => {
  box.value = "gr"; renderContacts();
  box.value = "ada"; renderContacts();
  waiting.ada(); await settle(); waiting.gr(); await settle();
  console.log(JSON.stringify(list.rows));
})();
"""
    )
    assert got == ["ada"]


def test_the_meaning_search():
    source = frontend_text("library.js")
    got = _node(
        HELD
        + """
let librarySemanticIds = null, librarySemanticQuery = "";
const $ = (id) => (id === "library-search" ? box : { checked: true });
const clipFor = (kind, words) => words;
const apiJson = (url) => { const q = /q=(\\w+)/.exec(url)[1]; return held(q, { hits: [{ id: q }] }); };
"""
        + _function(source, "async function refreshLibrarySemantic() {")
        + """
(async () => {
  box.value = "water"; refreshLibrarySemantic();
  box.value = "stone"; refreshLibrarySemantic();
  waiting.stone(); await settle(); waiting.water(); await settle();
  console.log(JSON.stringify([librarySemanticQuery, [...librarySemanticIds]]));
})();
"""
    )
    assert got == ["stone", ["stone"]]


def test_documents():
    source = frontend_text("library.js")
    body = _function(source, "async function renderLibraryDocuments() {")
    cut = body.index("  surfaceRecovered(empty);")
    got = _node(
        HELD
        + """
let libraryDocsProperty = "", libraryDocsPageSize = "all", drawn = [], cleared = 0;
const DOCUMENTS_PAGE_SIZE = 200, window = globalThis;
const el = { nextElementSibling: null, replaceChildren() {} };
const document = { getElementById: (id) => (id === "library-docs-search" ? box : el) };
const showSkeletons = () => {}, clearSkeletons = () => { cleared += 1; }, renderLibraryView = () => {}, surfaceFailed = () => {};
const loadDocTypeTable = async () => {}, lazyScript = async () => {}, libraryDocsNewMount = () => {}, libraryDocSort = () => "newest";
const apiPagedList = (url) => { const q = /q=(\\w+)/.exec(url)[1]; return held(q, [q]); };
window.libraryDocsScroll = { page: 50, cursor: null, total: 0, gen: 0, all: false };
"""
        + _function(source, "libraryDocsScroll.read = async ", "\n};\n")
        + body[:cut]
        + """  drawn.push(...docs);
}
(async () => {
  box.value = "e"; renderLibraryDocuments(); await settle();
  box.value = "zz"; renderLibraryDocuments(); await settle();
  waiting.zz(); await settle(); waiting.e(); await settle();
  console.log(JSON.stringify([drawn, cleared]));
})();
"""
    )
    assert got == [["zz"], 1]
