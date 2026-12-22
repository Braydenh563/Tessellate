"""Source text: the shipped functions are cut from their files to run in node, no browser runs here.

A new document gets its own address when it is made, and a dropped one leaves the history (bug hunt 2026-12-22).

New, then typing, saved a second document while the address still named the one open before, so a reload opened that
one and Back skipped a page. Runs the shipped functions in node."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

HARNESS = """
const docSyncFormatShow = () => {};
const els = {};
const $ = (id) => (els[id] ??= { value: "", classList: { add() {} } });
const visits = [], tabHistory = { stack: [{ tab: "documents", section: "doc:3" }, { tab: "documents", section: "doc:9" }] };
const recordTabVisit = (...args) => visits.push(args);
const prefs = { get: () => tab };
const document = { dispatchEvent() {} };
class CustomEvent {}
let tab = "documents", currentDoc = null, creatingDocument = null, docs = [], text = "";
const docsMadeThisSession = new Set(), docFileTypes = [], docTypeState = { pending: null };
const docNextName = () => "Untitled document 1", docText = () => text, docIsUntouched = () => true;
const ensureModule = async () => {}, renderDocList = () => {};
const apiJson = async (url, options) => (options.method === "POST" ? { id: 9, title: "Untitled document 1" } : null);
FUNCTIONS
(async () => {
  await ensureDocumentExists();
  const made = [...visits];
  await docDropIfUntouched(3);
  const steps = tabHistory.stack.map((s) => s.section);
  currentDoc = null; tab = "notes"; visits.length = 0;
  await ensureDocumentExists();
  console.log(JSON.stringify({ made, steps, elsewhere: visits }));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_made_document_is_a_step_with_its_own_address():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    source = (JS_DIR / "documents-templates.js").read_text(encoding="utf-8")
    found = [
        source[(at := source.index(head)) : source.index("\n  }\n", at) + 5]
        for head in (
            "  async function docDropIfUntouched(",
            "  async function ensureDocumentExists(",
        )
    ]
    ran = subprocess.run(
        ["node", "-e", HARNESS.replace("FUNCTIONS", "\n".join(found))],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert ran.returncode == 0, ran.stderr
    out = json.loads(ran.stdout)
    assert out["made"] == [["documents", "doc:9", "Untitled document 1"]]
    assert out["steps"] == ["doc:3", None], "a dropped document is not a place to go back to"
    assert out["elsewhere"] == [], (
        "made after the person left the page: the address stays where they are"
    )
