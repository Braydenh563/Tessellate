"""A search the server did not answer says so: Notes and the Library both read as "nothing matches" (2026-12-23)."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_refused_note_search_is_marked_and_the_list_is_told():
    source = frontend_text("notes-list.js")
    start = source.index("const noteEngine = {")
    engine = source[start : source.index("\n};\n", start) + 4]
    got = _run(
        "const renderEntries = { again() {} };\n"
        + engine
        + """
const slot = { q: "", ids: null, pending: "" };
const said = [];
const done = () => said.push(slot.failed);
(async () => {
  noteEngine.ask(slot, "kelp", async () => { throw new Error("500"); }, undefined, done);
  await new Promise((r) => setTimeout(r));
  noteEngine.ask(slot, "kelp soup", async () => ({ ids: new Set([1]) }), undefined, done);
  await new Promise((r) => setTimeout(r));
  console.log(JSON.stringify(said));
})();
"""
    )
    assert got == [True, False]


def test_the_library_tells_a_failed_search_from_an_empty_one():
    source = frontend_text("library-render.js")
    failed = source[source.index("renderLibrary.failed = ") :].split("\n", 1)[0]
    start = source.index("renderLibrary.nothing = ")
    nothing = source[start : source.index("\n};\n", start) + 4]
    got = _run(
        "const renderLibrary = {}, refreshLibraryServerSearch = {}, $ = () => ({ value: 'kelp ' });\n"
        + failed
        + "\n"
        + nothing
        + """
const empty = renderLibrary.nothing("kelp", false, true);
refreshLibraryServerSearch.failed = "kelp";
console.log(JSON.stringify([empty, renderLibrary.nothing("kelp", false, true)]));
"""
    )
    assert got == ["Nothing matches “kelp”", "The search did not finish"]


def test_a_list_setting_is_never_saved_over_settings_that_were_not_read():
    source = frontend_text("settings-panes.js")
    start = source.index("loadPreferences.known = ")
    known = source[start : source.index("\n};\n", start) + 4]
    got = _run(
        "let prefsCache = null; let reads = 0; const loadPreferences = async () => { reads++; };\n"
        + known
        + """
const said = [{ saved_finds: [] }, { model_context_windows: {} }, { display_name: "x" }, { goal: null }].map((body) => {
  try { loadPreferences.known(JSON.stringify(body)); return "sent"; } catch (error) { return "refused"; }
});
prefsCache = { saved_finds: [], dashboard_layout: null };
loadPreferences.known(JSON.stringify({ saved_finds: [] }));
console.log(JSON.stringify([said, reads]));
"""
    )
    assert got == [["refused", "refused", "sent", "sent"], 2]


def test_categories_already_known_stay_when_the_list_cannot_be_read():
    source = frontend_text("notes-list-view.js")
    start = source.index("async function loadCategories() {")
    body = source[start : source.index("\n}\n", start) + 3]
    got = _run(
        """
let categoryMeta = new Map([["Garden", { name: "Garden", count: 3 }]]), fails = true;
const categoryAutoDot = { count: 1 }, renderSidebar = () => {}, document = { querySelectorAll: () => [], dispatchEvent() {} };
const apiJson = async () => { if (fails) throw new Error("500"); return [{ id: 1, name: "Boats" }]; };
"""
        + body
        + """
(async () => {
  await loadCategories();
  const first = [[...categoryMeta.keys()], loadCategories.failed];
  fails = false;
  await loadCategories();
  console.log(JSON.stringify([first, [[...categoryMeta.keys()], loadCategories.failed]]));
})();
"""
    )
    assert got == [[["Garden"], True], [["Boats"], False]]


def test_the_apps_with_a_link_are_not_said_to_be_none_when_unread():
    source = frontend_text("settings-controls-data.js")
    start = source.index("function mcpRows(")
    got = _run(
        "const document = { createElement: () => ({}) }, voiceLine = (key, what) => `Couldn't ${what}`;\n"
        + source[start : source.index("\n}\n", start) + 3]
        + "const said = (rows) => mcpRows(rows, (r) => r.name, 'read them').map((r) => r.textContent || r);\n"
        + "console.log(JSON.stringify([said(undefined), said([]), said([{ name: 'Editor' }])]));"
    )
    assert got == [["Couldn't read them"], [], ["Editor"]]


def test_the_library_search_finds_a_person(client):
    made = client.post("/contacts", json={"name": "Marek Nowak", "description": "boat builder"}).json()
    client.post("/contacts", json={"name": "Ana Lima"})

    def people(query):
        items = client.get("/library", params={"q": query}).json()["items"]
        return [(item["id"], item["title"]) for item in items if item["kind"] == "contact"]

    assert people("marek") == people("boat") == [(made["id"], "Marek Nowak")]
    assert people("") == []
