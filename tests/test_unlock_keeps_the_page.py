"""Source text: a lock and unlock needs a browser; the real function runs in node.

Unlocking used to land on a different page from the one locked (audit b2):
`#/library/documents` came back as `#/library/all` and `#/notes/tasks` as
`#/notes`. `routerRestore` only ever read the address the page was *opened*
with, so an unlock either ignored the current one or jumped back to the
opening one. The real function is run in node here."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import app_js_text

ROUTER = Path(__file__).resolve().parent.parent / "frontend" / "js" / "router.js"

HARNESS = """
const opened = [];
global.window = { addEventListener() {} };
global.location = { hash: BOOT, pathname: "/", search: "" };
global.history = { state: null, replaceState() {}, pushState() {} };
global.tabHistory = { stack: [], index: -1 };
global.openHistoryEntry = async (entry) => opened.push(entry);
global.ensureModule = async () => {};
global.document = { body: { dataset: { tab: "dashboard" } } };
require(ROUTER);
if (PRESSED) document.body.dataset.tab = PRESSED;
(async () => {
  await window.routerRestore();          // the boot
  location.hash = NOW;                   // moved about, then locked and unlocked
  await window.routerRestore();
  process.stdout.write(JSON.stringify(opened));
})();
"""


def _opened(boot: str, now: str, pressed: str = "") -> list:
    script = f"const BOOT={json.dumps(boot)}, PRESSED={json.dumps(pressed)}, NOW={json.dumps(now)}, ROUTER={json.dumps(str(ROUTER))};" + HARNESS
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_unlock_opens_the_address_held_at_the_lock():
    assert _opened("", "#/library/documents") == [{"tab": "library", "section": "library-view-docs"}]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_unlock_does_not_jump_back_to_the_opening_address():
    assert _opened("#/reminders", "#/notes/tasks") == [
        {"tab": "reminders", "section": None},
        {"tab": "notes", "section": "tasks"},
    ]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_tab_pressed_before_the_boot_is_done_is_not_covered_by_the_opening_address():
    # CI, 2026-12-25: reloaded in the Library on a slow start, Notes pressed, and the Library opened over it. A later
    # unlock still opens the address held then.
    assert _opened("#/library/bin", "#/notes/tasks", pressed="notes") == [{"tab": "notes", "section": "tasks"}]


RESET = """
const reset = [];
global.prefs = { remove: (key) => reset.push("key " + key) };
global.NAVIGATION_KEYS = ["notesSection"];
global.tabHistory = { navigating: false };
const visit = (what) => reset.push(tabHistory.navigating ? what : what + " (recorded)");
global.showNotesSection = (name) => visit("notes " + name);
global.document = {
  body: { dataset: { tab: HERE } },
  querySelector: () => ({ classList: { contains: () => false }, click: () => visit("library all") }),
  getElementById: () => ({ dataset: { ready: "1" } }),
};
eval(SOURCE);
resetNavigationToDefaults();
if (tabHistory.navigating) reset.push("history left walking");
process.stdout.write(JSON.stringify(reset));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    ("here", "expected"),
    [
        ("dashboard", ["key notesSection", "library all", "notes browse"]),
        ("library", ["key notesSection", "notes browse"]),
        ("notes", ["library all"]),
    ],
)
def test_the_front_page_reset_leaves_the_tab_on_screen_alone(here, expected):
    js = app_js_text()
    start = js.index("function resetNavigationToDefaults() {")
    source = js[start : js.index("\n}\n", start) + 3]
    script = f"const HERE={json.dumps(here)}, SOURCE={json.dumps(source)};" + RESET
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == expected
