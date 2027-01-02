"""Source text: the reads and the outline are driven in node here and in the browser by ui-sweeps/pagearrive.js; the call sites have no seam.

The first page's reads leave together, and its outline is the page it had last time.

The owner, 2026-12-22, on about 48 notes: "it stays like this a couple seconds then progressively loads after that". On a
server answering in 300 to 1,500 ms the dashboard's reads were asked for one after another and it came in six pieces.
"""

from __future__ import annotations

import re

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

AHEAD = (JS_DIR / "page-ahead.js").read_text(encoding="utf-8")
STUBS = """
const store = {}; const sent = []; const loaded = []; let whole = [];
const prefs = { json: (key, or) => structuredClone(store[key] ?? or), setJSON: (key, value) => { store[key] = structuredClone(value); } };
const api = { epoch: 0 };
var window = globalThis;
var fail = null;
var apiJson = (path, options) => { sent.push(path); return fail === path ? Promise.reject(new Error("no")) : Promise.resolve({ path, n: sent.length }); };
const LAZY_MODULES = { hero: ["/js/hero.js"] }; const lazyModuleLoads = new Map(); const lazyFileLoads = new Map();
const ensureModule = (name) => { loaded.push(name); lazyModuleLoads.set(name, 1); LAZY_MODULES[name].forEach((f) => lazyFileLoads.set(f, 1)); };
const lazyScript = (file) => { loaded.push(file); lazyFileLoads.set(file, 1); };
const lazyAssetStamp = () => ""; const fetched = [];
const document = { addEventListener() {}, createElement: () => ({}), head: { append: (el) => { loaded.push(el.href); fetched.push([el.rel, el.as, lazyFileLoads.has(el.href)]); } } };
const whenScriptsLoaded = () => Promise.resolve();
const pageArrives = { after: (run) => whole.push(run) };
const open = async (page) => { sent.length = loaded.length = 0; lazyModuleLoads.clear(); lazyFileLoads.clear(); pageAhead("dashboard"); await 0; await 0;
  const early = [[...sent], [...loaded]]; await page(); whole.splice(0).forEach((run) => run()); return early; };
"""

#: The dashboard's own file, which loads after this one does (2026-12-22: the file read a name of it at load, and threw).
LATER = '\nconst greetingBlock = (hour) => (block); let block = "morning"; let draw = 7; const dashLineDraw = () => draw;'


def _run(body: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = STUBS + AHEAD + LATER + "\n(async () => {" + body + "})();"
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_what_a_page_wanted_twice_running_is_asked_for_at_the_start_and_only_once():
    first, second, third, total = _run("""
        const page = async () => { await apiJson("/stats"); await apiJson("/sky", { timeoutMs: 5 }); ensureModule("hero"); lazyScript("/js/alone.js"); };
        const early = [await open(page), await open(page), await open(page)];
        console.log(JSON.stringify([...early, sent]));""")
    assert first == second == [[], []]
    assert third == [["/stats", "/sky"], ["hero", "/js/alone.js"]]
    assert total == ["/stats", "/sky"], "the page took the answers on their way and asked for neither again"


def test_a_file_on_its_own_is_fetched_and_left_for_the_page_to_run():
    """Run at the start, read-acts.js came before the bundle it reads from (two reloads in four on a phone): its page had
    no folds. Fetched only, it is not marked loaded, so the page's own `lazyScript` runs it in its place."""
    got = _run("""
        const page = async () => { lazyScript("/js/alone.js"); };
        for (let i = 0; i < 4; i += 1) await open(page);
        console.log(JSON.stringify(fetched));""")
    assert got == [["preload", "script", False]] * 2


def test_a_read_that_changes_every_time_is_never_guessed_and_the_days_own_two_are():
    early = _run("""
        let minute = 0;
        const page = async () => { minute += 1; await apiJson(`/read?now=${minute}`); await apiJson(`/greeting?block=${block}&rotate=0`); await apiJson(`/line?seed=${draw}`); };
        await open(page); await open(page); block = "evening"; draw = 9;
        console.log(JSON.stringify(await open(page)));""")
    assert early[0] == ["/greeting?block=evening&rotate=0", "/line?seed=9"]


def test_a_write_or_another_space_or_a_failure_asks_again():
    out = _run("""
        const page = async () => { await apiJson("/a").catch(() => {}); };
        await open(page); await open(page);
        const counts = [];
        await open(async () => { await apiJson("/b", { method: "POST" }); await page(); counts.push(sent.filter((p) => p === "/a").length); });
        await open(async () => { api.epoch += 1; await page(); counts.push(sent.filter((p) => p === "/a").length); });
        fail = "/a"; await open(async () => { await new Promise((r) => setTimeout(r)); fail = null; const got = await apiJson("/a"); counts.push(got.path); });
        console.log(JSON.stringify(counts));""")
    assert out == [2, 2, "/a"]


def test_a_read_shared_by_two_callers_is_one_read():
    assert _run("""
        const page = async () => { await apiJson("/goals", { cacheMs: 4000 }); await apiJson("/goals", { cacheMs: 4000 }); };
        await open(page); await open(page); await open(page);
        console.log(JSON.stringify(sent.length));""") == 1


def test_outside_an_arrival_nothing_is_kept():
    assert _run("""
        const page = async () => { await apiJson("/a"); };
        await open(page); await open(page); await open(page); sent.length = 0; await apiJson("/a"); await apiJson("/a");
        console.log(JSON.stringify(sent.length));""") == 2


def test_the_start_waits_for_the_whole_page_and_what_can_wait_comes_after_it():
    shell = frontend_text("js/shell-reminders.js").split("function curtainShell(", 1)[1].split("\nfunction ", 1)[0]
    assert "arrival.sole = true;" in shell, "a slow server shows the outline, never an empty hero and then a panel at a time"
    lift = shell.split("const lift = () => {", 1)[1].split("\n  };", 1)[0]
    assert "loadCharactersIdle" not in lift, "the companion's bundles come after the page, not with its outline"
    #: What waits is `pageArrives.idle`'s (page-ahead.js) since L-general-13000: the faces first, and asked nowhere else in the start.
    assert shell.index("window.pageAhead?.(") < shell.index("pageArrives.after(pageArrives.idle)")
    assert "loadCharactersIdle()" not in shell
    assert "pageArrives.idle = () => (loadCharactersIdle()," in frontend_text("page-ahead.js")
    late = frontend_text("js/dashboard-activity.js").split("startAppBeforeRecover.apply", 1)[1].split("app-started", 1)[0]
    assert late.index("pageArrives.after(") < late.index("streamAgentLogs()") < late.index("/recordings/recover")
    assert "pageArrives.after(() => renderDayDigest(box, quietBox, true));" in frontend_text("js/dash-day.js")


def test_a_digest_drawn_again_is_given_both_its_boxes():
    """The later try passed `true` where the quiet box goes, so the day's quiet lines threw instead of being drawn."""
    calls = re.findall(r"renderDayDigest\(([^()]*)\)", frontend_text("js/dash-day.js"))
    assert len(calls) == 4 and all(re.match(r"\w+, quietBox\b", call) for call in calls), calls


def test_the_dashboards_outline_is_its_own_last_shape_under_its_real_head():
    outline = (JS_DIR / "page-outline.js").read_text(encoding="utf-8")
    spec = outline.split("    dashboard: {", 1)[1].split("\n      } },", 1)[0]
    assert 'live: [".dash-head", "#dash-submessage", "#dash-glance"]' in spec
    #: Its boxes are remembered as every page's are since the ux audit of 2026-12-22 (`boxesIn`, no list of its own).
    assert "renderDashboardGreeting.known()" in spec and "boxesIn(page, " in outline
    known = frontend_text("js/dashboard.js").split("renderDashboardGreeting.known = () => {", 1)[1].split("\n};", 1)[0]
    assert "api" not in known, "it is drawn from what is here"
    #: Taken when the page is whole, never as it is being drawn; put back to its own height when the outline goes.
    assert "pageArrives.after(() => rememberBoxes(page));" in outline
    assert 'style.minHeight = "";' in outline.split("tab-revealing", 2)[-1]


def test_the_hero_line_and_the_widgets_end_together():
    code = frontend_text("js/dashboard-widgets.js")
    assert "window.dashShown = Promise.race([Promise.allSettled([settled, window.dashHeroDrawn, dashLine.steps]), late]);" in code
