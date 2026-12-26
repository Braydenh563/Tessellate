"""Source text: the code run here is cut out of its file by name, so a rename has to fail loudly.

What a page asked for ahead of being opened is thrown away by the first write: a file made in the seconds after the
Library first opened was missing from its list and from the open tabs, because the list drawn was the one read before it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

TABS = (JS_DIR / "navigation-tabs.js").read_text(encoding="utf-8")
WARM = (JS_DIR / "documents-warm.js").read_text(encoding="utf-8")

STAGE = """
const DOCUMENTS_PAGE_SIZE = 30, window = {}, prefs = { get: () => null, json: (_, d) => d };
const _apiCache = new Map(), asked = [];
let made = 1;
const answer = (body) => ({ ok: true, clone() { return this; }, json: async () => body });
let api = Object.assign(async (path, options = {}) => {
  asked.push(`${options.method || "GET"} ${path}`);
  if (options.method) { _apiCache.clear(); made += 1; return answer({}); }
  return answer(path.startsWith("/documents?") ? Array.from({ length: made }, (_, i) => ({ id: i + 1 })) : {});
}, { epoch: 1 });
const apiPagedList = async (path, size) => (await api(`${path}?limit=${size}&offset=0`)).json();
const apiJson = async (path, options) => (await api(path, options)).json();
const fetchDashGraph = async () => ({}), $ = () => null, document = { getElementById: () => null, querySelector: () => null };
const list = `/documents?limit=${DOCUMENTS_PAGE_SIZE}&offset=0`;
const lists = () => asked.filter((a) => a === `GET ${list}`).length;
const settle = () => new Promise((done) => setTimeout(done, 5));
"""


def _first_read() -> str:
    start = TABS.index("function tabFirstRead(name)")
    return TABS[start : TABS.index("async function switchTab(name)")]


def _run(body: str) -> dict:
    script = STAGE + _first_read() + "(async () => {" + body + "})();"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@needs_node
def test_a_write_throws_away_the_list_read_before_it():
    said = _run(
        """tabFirstRead("documents"); await settle();
        await api("/documents", { method: "POST" });
        const kept = tabFirstRead.take("documents");
        console.log(JSON.stringify({ kept: kept === undefined }));"""
    )
    assert said["kept"]


@needs_node
def test_a_first_read_is_handed_over_once():
    said = _run(
        """tabFirstRead("documents");
        const first = await tabFirstRead.take("documents", () => "again");
        console.log(JSON.stringify({ first: first.length, second: await tabFirstRead.take("documents", () => "again") }));"""
    )
    assert said == {"first": 1, "second": "again"}


@needs_node
def test_the_warm_chain_asks_for_the_list_once_and_forgets_it_at_a_write():
    said = _run(
        f"""tabFirstRead("documents");
        {WARM}
        await settle();
        const first = lists();
        await api("/documents", {{ method: "POST" }});
        const after = await (await api(list)).json();
        console.log(JSON.stringify({{ first, after: after.length }}));"""
    )
    assert said == {"first": 1, "after": 2}


def test_a_loading_board_view_is_not_repositioned():
    """The canvas view has no height of its own: made `relative` while it loads, it held the board's toolbars at the top
    of the page until its fade ended (y 9 instead of 808)."""
    css = frontend_text("css/07-whiteboard-misc.css")
    rule = re.search(r"(?:(?<=[{}])|\A)[^{}]*\.tab-loading, \.tab-revealing\)([^{]*)\{\s*position: relative", css)
    assert rule and ":not(#wb-canvas-view)" in rule.group(1)


def test_the_boards_old_tab_name_opens_the_librarys_boards():
    """Ctrl+Shift+B, "Open the whiteboard", asked for a tab that is now a page of the Library, and blanked the page."""
    body = TABS[TABS.index("async function switchTab(name)") :][:600]
    assert re.search(r'if \(name === "whiteboard"\) return switchTab\("library"\).*library-view-whiteboard', body)
