"""L-general-3343: a page reloaded at a picture's own address drew the Dashboard under it (on a phone, the list
without it), and the boot wrote `#/dashboard` over the address, so the second reload lost the picture. The list that
holds the item goes under it now and the address stays the item's. Runs the page's own code in node with stubs;
measured in the running app at 1440 and 390 for a picture, a PDF and an item that is gone."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import script_file_text

PEEK = script_file_text("citation-peek.js")
RESTORE = PEEK[PEEK.index("  const linkPeekRestore = ") : PEEK.index("  //: On the peek's own name")]


def _restore(kind: str, item: dict | None, opened: str = "undefined", pressed: str = "dashboard") -> list:
    script = f"""const log = [], history = {{ state: {{ navId: 4 }}, replaceState: (state, _title, url) => log.push(["address", url, state.navId]) }};
const document = {{ body: {{ dataset: {{ tab: "dashboard" }} }} }};
const kindLibraryItem = async () => {{ document.body.dataset.tab = {json.dumps(pressed)}; return {json.dumps(item)}; }};
const routeEntry = (hash) => hash, openHistoryEntry = async (hash) => log.push(["list", hash]);
const linkPeekOpen = async (address) => {{ log.push(["open", address]); return {opened}; }};
{RESTORE}
linkPeekRestore({json.dumps(kind)}, "7").then(() => process.stdout.write(JSON.stringify(log)));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(("kind", "item", "where"), [
    ("image", {"kind": "image"}, "images"),
    ("image", {"kind": "file"}, "files"),  # an uploaded PDF
    ("file", {"kind": "image"}, "images"),  # a note's own picture
    ("file", {"kind": "file"}, "files"),
    ("recording", {"kind": "recording"}, "recordings"),
])
def test_the_list_that_holds_the_item_is_under_it_and_the_address_stays_its_own(kind, item, where):
    address = f"#/library/{kind}/7"
    assert _restore(kind, item) == [["list", f"#/library/{where}"], ["open", address], ["address", address, 4]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_item_that_is_gone_leaves_the_lists_address():
    assert _restore("image", None, "false") == [["list", "#/library/images"], ["open", "#/library/image/7"]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_tab_pressed_while_the_item_is_looked_up_stays():
    assert _restore("image", {"kind": "image"}, pressed="notes") == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_reminder_or_a_goal_opens_at_its_own_list_as_before():
    assert _restore("reminder", None) == [["open", "#/library/reminder/7"]]


def test_a_file_that_is_gone_is_said_whichever_way_it_was_asked_for():
    #: An upload said so; an attachment, a recording and a board opened their list with no word.
    assert PEEK.count("itemGone(word)") == 2 and 'return itemGone("image");' in PEEK
