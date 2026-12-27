"""Source text: the page draws the list, so the shipped `flashEntry` runs in node over fakes up to its draw.

A tester, desktop: following a link cleared the search. It stays when the note opened is one of its results,
and when it is not, Back to the note left behind brings it back.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text


def _function(js: str, head: str) -> str:
    at = js.index(head)
    return js[at : js.index("\n}\n", at) + 3]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_followed_link_keeps_the_search_or_back_brings_it_back():
    opens = _function(app_js_text(), "async function flashEntry(")
    script = f"""
let noteSearch = "", lastOpenedEntryId, activeCategory, draftsOnly, favouritesOnly, notesCurrentPage;
const box = {{ value: "", dataset: {{}} }};
const $ = () => box;
const allEntries = [{{ id: 1, text: "milk" }}, {{ id: 2, text: "milk and eggs" }}, {{ id: 3, text: "trains" }}];
const matchesSearch = (e) => !noteSearch || e.text.includes(noteSearch);
const noteSemanticLoaded = () => false;
const tabHistory = {{ stack: [{{ tab: "notes", section: "browse" }}], index: 0 }};
const recordTabVisit = (tab, section, title, {{ refine }} = {{}}) => {{
  if (refine) tabHistory.stack[tabHistory.index].section = section;
  else tabHistory.stack[++tabHistory.index] = {{ tab, section }};
}};
const noteLabel = () => "", switchTab = () => {{}}, showNotesSection = () => {{}}, renderSidebar = () => {{}};
const resolveNotePage = () => 1, expandedRows = new Set(), noteEngine = {{}}, noteListScope = () => "";
const renderEntries = async () => false;
{opens}
flashEntry.inPlace = () => false; // the card is not drawn here
const type = (words) => {{ noteSearch = box.value = words; }};
(async () => {{
  const got = {{}};
  type("milk"); await flashEntry(2, {{ from: 1 }}); got.result = box.value;
  const behind = () => tabHistory.stack[tabHistory.index - 1];
  type(""); await flashEntry(1, {{ search: behind().search }}); got.backKept = box.value;
  type("milk"); await flashEntry(3, {{ from: 1 }}); got.other = box.value;
  const back = tabHistory.stack[tabHistory.index - 1];
  got.held = [back.section, back.search];
  await flashEntry(1, {{ search: back.search }}); got.back = [noteSearch, box.value];
  type("milk"); await flashEntry(2); got.elsewhere = box.value;
  console.log(JSON.stringify(got));
}})();
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout) == {
        "result": "milk",
        "backKept": "milk",
        "other": "",
        "held": ["note:1", "milk"],
        "back": ["milk", "milk"],
        "elsewhere": "",
    }


def test_the_history_walk_hands_the_search_back():
    assert 'flashEntry(Number(entry.section.slice("note:".length)), { search: entry.search });' in app_js_text()
