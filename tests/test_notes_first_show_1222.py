"""The first visit to Notes draws the list once (audit 1222 c3, row 35).

Each page of a loading notebook that held a `[[link]]` asked for the board index, and each drew the whole list again
when it landed: four draws at 2,000 notes, though a draw changes only a link that names a board. Counted, never timed.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import with_pieces

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _draws(links: list[str], pages: int = 3, fails: int = 0) -> dict:
    chips = re.search(r"^function ensureMapChipsFor\(.*?^\}\n", with_pieces("notes-list-load.js"), re.M | re.S).group(0)
    chips += re.search(r"^ensureMapChipsFor\.landed = .*?^\};\n", with_pieces("notes-list-late.js"), re.M | re.S).group(0)
    script = f"""
let mapBoardIndexCache = null, _entriesLoadGeneration = 1, draws = 0, asked = 0, fails = {fails};
const shown = {json.dumps(links)}.map((wiki) => ({{ dataset: {{ wiki }} }}));
const $ = () => ({{ querySelectorAll: () => shown }});
const waiting = [];
const revealTab = {{ onFirst: (_, run) => waiting.push(run) }};
let walk = null; // one request at a time, as the real one
const loadMapBoardIndex = () => (walk ||= Promise.resolve().then(() => {{
  walk = null;
  asked += 1;
  if (fails-- <= 0) mapBoardIndexCache = new Map([["my map", 7]]);
}}));
const resolveWikiTarget = (name) => (mapBoardIndexCache?.has(name.toLowerCase()) ? {{ kind: "board" }} : {{ kind: "note" }});
const renderEntriesWhenShown = () => {{ draws += 1; }};
{chips}
const page = [{{ content: "see [[My map]]" }}];
for (let i = 0; i < {pages}; i++) ensureMapChipsFor(page, 1);
waiting.splice(0).forEach((run) => run());
setTimeout(() => {{
  ensureMapChipsFor(page, 1);
  waiting.splice(0).forEach((run) => run());
  setTimeout(() => process.stdout.write(JSON.stringify({{ draws, asked }})), 5);
}}, 5);
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_index_draws_the_list_once_however_many_pages_asked():
    assert _draws(["A note", "My map"]) == {"draws": 1, "asked": 1}


def test_links_that_name_no_board_draw_nothing():
    assert _draws(["A note", "Another"])["draws"] == 0


def test_an_index_that_failed_is_asked_again_by_the_next_page():
    assert _draws(["My map"], fails=1) == {"draws": 1, "asked": 2}
