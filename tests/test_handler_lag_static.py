"""Source text: the long-task fixes are shapes in the JS source (a yield, a split mark) whose timing a headless Chromium sweep measures; pytest has no browser.

Static shapes behind the boot long-task and handler-lag fixes (L-world-class-354, 355).

Measured in headless Chromium at 4x CPU by scratchpad/ui-sweeps/bootlongtasks.js and
handlerlag.js; these checks hold the shape so a later edit cannot quietly bring the cost back.
"""
import re
from tests._app_js import with_pieces, MOVED_OUT
from pathlib import Path
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def read(name):
    return with_pieces(name) if name in MOVED_OUT else (JS / name).read_text(encoding="utf-8")


def test_usage_ledger_wires_inside_onsurface():
    # A top-level $("id") for an id in an unbuilt surface builds the whole surface at boot (151-186 ms at 4x).
    src = read("usage-ledger.js")
    head = src.split('onSurface("settings"', 1)[0]
    assert not re.search(r"^\s*\$\(", head, re.M), "top-level $() before onSurface(settings)"


def test_meaning_text_is_memoized():
    src = read("meaning.js")
    assert re.search(r"meaningTexts\s*=\s*new Map\(\)", src)
    assert "meaningTexts.get(" in src and "meaningTexts.set(" in src


def test_settings_find_caches_row_text_and_warms_idle():
    src = read("settings-find.js")
    assert "row.said ??=" in src
    #: Focus on the search box starts the warm; delegated (`focusin`) because the
    #: Settings body can be parsed after this file loads.
    assert "function settingRowsWarm" in src and '"focusin"' in src and '"settings-search"' in src


def test_filter_settings_defers_pane_build():
    # Building the matched pane on the key that changes the first match was 100-190 ms of that key.
    src = read("settings.js")
    body = src.split("function filterSettings", 1)[1].split("\nfunction ", 1)[0]
    assert "settingsMatchSoon(query, first" in body, "the key only asks for it"
    assert "showSettingsSection(" not in body.split("settingsMatchSoon(query, first", 1)[0]
    soon = src.split("function settingsMatchSoon", 1)[1].split("\nfunction ", 1)[0]
    assert "showSettingsSection(" not in soon.split("setTimeout(function showFirstSettingsMatch", 1)[0], "built in the timer, not before it"


def test_label_optics_waits_for_the_first_frame():
    # Its probe's getBoundingClientRect was the document's first full layout, forced inside
    # settings.js's eval (75 of 99 ms at 4x CPU); after the first frame that layout is done.
    src = read("settings.js")
    body = src.split("function measureLabelOptics(", 1)[1].split("\n}\n", 1)[0]
    assert "if (!labelOptics.booted || labelOptics.due) return;" in body
    assert not re.search(r"^measureLabelOptics\(\);", src, re.M), "a bare boot call forces layout mid-parse"
    assert "afterFrames(() => setTimeout(function labelOpticsFirst()" in src


def test_first_clock_paint_is_its_own_task():
    # The page's first Intl call is about 50 ms of ICU set-up at 4x CPU; in shell-reminders.js's
    # eval it made one 94 ms task of the two.
    src = read("shell-reminders.js")
    assert not re.search(r"^(startClockTicker|tickClocks)\(\);", src, re.M)
    assert "setTimeout(function firstClockPaint()" in src


def test_the_first_intl_call_is_made_in_a_worker():
    # The ICU set-up (73 to 281 ms at 4x CPU, whichever formatter is first) is the process's, so a
    # worker that formats first leaves the page's first call at 0.2 to 1.5 ms (2026-11-21). The
    # clocks paint when it answers, or on the timer when there is no worker.
    src = read("shell-reminders.js")
    start = src[src.index("new Worker(`/js/intl-warm.js") :][:400]
    assert 'lazyAssetStamp("/js/intl-warm.js")' in start
    assert "warm.onmessage = warm.onerror = () => {" in start and "startClockTicker();" in start
    warm = read("intl-warm.js")
    assert "toLocaleString()" in warm and "toLocaleDateString" in warm and "postMessage(" in warm


def test_atlas_looks_build_on_first_read():
    # Both looks built at eval were 52 of atlas.js's 86 ms eval at 4x CPU.
    src = read("atlas.js")
    build = src.split("function atlasBuild() {", 1)[1].split("\n}\n", 1)[0]
    assert "Object.values(ATLAS_LOOKS)" not in build
    assert "function* atlasBuildLook(spec)" in src
    assert "Object.defineProperty(ATLAS_LOOKS, name" in src
    assert "function atlasWarmLook()" in src


def test_dashboard_render_yields_between_its_parts():
    # Greeting, menus and the widget grid in one task were 74 ms of a 119 ms boot microtask at 4x.
    src = frontend_text("dashboard.js")
    body = src.split("async function renderDashboard(", 1)[1].split("\n}\n", 1)[0]
    assert body.count("await dashYield();") >= 2
    assert body.index("renderDashboardGreeting();") < body.index("await dashYield();") < body.index("grid.replaceChildren();")
    tail = body.split("grid.replaceChildren();", 1)[1].split("for (const name of layout.order)", 1)[0]
    assert "await " not in tail, "the grid is rebuilt in one go, so two renders cannot interleave cards"


def test_default_swatch_is_read_after_the_frame():
    # The lift-and-read settled the style of the pane the press had just shown (90 of 250 ms at 4x).
    src = read("settings.js")
    body = src.split("function renderAppearance() {", 1)[1].split("renderCustomThemes();", 1)[0]
    assert "afterFrames(() => setTimeout(() => (button.style.background = themeDefaultAccent()" in body
    assert body.count("themeDefaultAccent()") == 1


def test_library_warm_waits_for_calm_in_an_idle_slot():
    # graph.js's eval, started just before a press, landed inside Settings -> Data's first show. Since
    # L-general-154 nothing is evaluated in idle: the graph bundle starts on its tab's hover or focus.
    src = read("lazy-entries.js")
    assert "warmLibraryAfterInput" not in src
    assert 'warmOnFirst(type, "#tab-btn-graph, #tab-graph", "graph")' in src


def test_settings_search_warms_rows_and_vocab_before_the_first_key():
    # The first key scanned the pane, built the vocab and the meaning memo (133-141 ms at 4x; L-world-class-359).
    src = read("settings-find.js")
    assert "function settingRowsWarmSoon(" in src
    assert "settingVocab(rows)" in src and "meaningMissing([]" in src
    assert "renderHelpTopics()" in src
    assert 'settingRowsWarmSoon(0)' in src
    settings = read("settings.js")
    assert "settingRowsScan?.panes.delete(pane)) window.settingRowsScan?.warmSoon?.()" in settings
    assert "warmSoon?.(1500)" in settings


def test_pane_title_echo_writes_only_on_change():
    # Removing and re-adding the class on every key dirtied the pane for the search index.
    body = read("settings-sections.js").split("function echoSettingsPaneTitle", 1)[1][:900]
    assert 'want && want.classList.toggle("jump-echo", true)' in body  # want can be false, and false?.x is not nullish


def test_chat_model_panel_does_not_build_a_surface():
    # `$` builds an unbuilt surface; a scroll while Settings showed built Chat inside a key (60-77 ms; L-world-class-360).
    body = read("ai-tools.js").split("function placeChatModelPanel", 1)[1][:500]
    assert 'document.getElementById("chat-model-panel")' in body
    assert '$("chat-model-panel")' not in body


def test_settings_body_parses_in_pieces():
    # One 56 ms parse task at 4x; 22 pieces of about 1 ms each (L-world-class-361).
    # The mark is in the script, not an attribute on the tag: the test lints read the tag as `<template id=.. data-surface="settings">`.
    assert 'splitMark(entry)' in read("settings-body.js") and "data-split-at" not in (JS.parent / "index.html").read_text(encoding="utf-8")
    src = read("settings-body.js")
    assert "parseNext(entry, budget)" in src and "parseNext(next[1], 8)" in src


def test_first_face_is_two_tasks():
    # Drawn, then cut and measured: 86 ms as one task, about 43 each (L-world-class-362).
    assert 'nameMark(seed, +holders[0]?.dataset.userMark || 18, "draw")' in read("chat-agent.js")
    src = read("avatars.js")
    assert "nameMarkGenerated(seed, size, drawOnly = false)" in src
    assert "nameMarkGenerated(seed, 56, true)" in src


def test_dashboard_menus_yield_one_task_each():
    # The post-yield piece was 56-82 ms at 4x: the four menus ran back to back (L-world-class-363).
    src = frontend_text("dashboard.js")
    menus = "renderQuickLinks(); await dashYield(); renderDashMore(); await dashYield(); wireDashDensity(); await dashYield(); renderFirstStepsLazy(); await dashYield();"
    assert menus in " ".join(src.split())


def test_dashboard_grid_yields_between_widgets_and_a_newer_render_wins():
    # After the four menus, the widget loop was still one task: 85 ms median at 4x (L-world-class-363).
    src = frontend_text("dashboard.js")
    body = src.split("async function renderDashboard(", 1)[1].split("\n}\n", 1)[0]
    assert "const gen = (renderDashboard.gen = (renderDashboard.gen || 0) + 1);" in body
    loop = body.split("for (const name of layout.order) {", 1)[1].split("grid.appendChild(card);", 1)[0]
    flat = " ".join(loop.split())
    #: 276f4377f (L-general-520) added a second stop after the yield: a dashboard left hidden mid-draw asks for no more widgets.
    assert "if (performance.now() - sliceStart > DASH_SLICE_MS) { await dashYield(); if (gen !== renderDashboard.gen) return; if (renderDashboard.away()) return void (renderDashboard.drawn = null); sliceStart = performance.now(); }" in flat
    # The check comes before anything is appended, so a stale render adds no card to the newer grid.
    assert flat.index("await dashYield();") < flat.index("document.createElement")


def test_a_search_key_drops_no_pane_text():
    # The results list and the count sit outside every pane, but any childList change in the modal threw
    # away all 22 panes' text, so each key read them all again (L-world-class-359).
    src = read("settings.js")
    obs = src.split("settingsTextObserver = new MutationObserver((records) => {", 1)[1].split("settingsTextObserver.observe(", 1)[0]
    assert "settingsTextCacheStale = true" not in src
    assert "else if (pane) settingsTextCache.delete(pane);" in obs
    flat = " ".join(obs.split())
    # A change above the panes (a pane added or swapped by the idle parse) still empties the cache.
    assert 'else if (rec.type === "childList" && at?.querySelector(".settings-section")) settingsTextCache = new WeakMap();' in flat


def test_settings_row_warm_reads_a_pane_in_slices():
    # Appearance (1,260 elements) read whole was 118 ms at 4x, landing on the arrow key after its first visit
    # (L-world-class-621): the read stops at a deadline, the vocabulary is the next slice, and a changed pane starts over.
    find = read("settings-find.js")
    assert "settingRowsScan.pane = function (pane, until = 0, name = " in find  # a page not built yet brings its own name
    assert "if (until && performance.now() > until) return null;" in find
    assert "settingRowsScan.pane(pane, performance.now() + 6)" in find
    assert "settingRowsWarm.words" in find
    assert "settingRowsScan?.partial.delete(pane)" in read("settings.js")


def test_select_observer_skips_the_shell_it_made():
    # Each wrapped select added a shell and its option rows; the document observer re-queried every one (L-world-class-621).
    body = read("sheets-selects.js").split("function watchForSelects()", 1)[1][:1600]
    assert 'node.closest(".select-shell")' in body


def test_settings_panes_are_built_lazily_and_only_the_shown_one_is_visible():
    # The pane-switch budget (scratchpad/ui-sweeps/handlerlag.js, SETTINGS_BAR) rests on these: a pane is built on its
    # first visit (surfaceBuild), and a switch only flips `hidden` on the panes, so no pane but the shown one is styled.
    body = read("settings.js").split("function showSettingsSection(name, settle = false)", 1)[1].split("\n}\n", 1)[0]
    assert "surfaceBuild(`settings-${name}`)" in body
    assert '$(`settings-${section}`).classList.toggle("hidden", section !== name)' in body
    assert 'for (const name of SETTINGS_SECTIONS) surfaceBuild' not in body


def test_handler_lag_sweep_holds_the_settings_pane_budget():
    sweep = (JS.parent.parent / "scratchpad" / "ui-sweeps" / "handlerlag.js").read_text(encoding="utf-8")
    assert "SETTINGS_BAR || 250" in sweep
    assert "note('settings keys', sec, ev, loaf, SETTINGS_BAR)" in sweep


def test_atlas_look_warms_in_slices():
    # atlasWarmLook built a whole look in one task: 55 to 66 ms at 4x CPU (L-world-class-622 follow-on).
    # The build is a generator that yields between its parts; the warm task runs one part per timeout and the
    # getter finishes whatever is left, so a drawing that reads a look early still gets the whole of it.
    src = read("atlas.js")
    build = src.split("function* atlasBuildLook(spec) {", 1)[1].split("\n}\n", 1)[0]
    assert build.count("yield;") >= 5
    warm = src.split("setTimeout(function atlasWarmLook()", 1)[1].split("\n  }, 0);", 1)[0]
    assert "atlasBuild.drain(spec, true)" in warm and "setTimeout(" in warm
    assert "atlasBuild.drain(spec)" in src.split("Object.defineProperty(ATLAS_LOOKS, name", 1)[1].split("setTimeout(function atlasWarmLook", 1)[0]
    assert "atlasBuild.gens.clear()" in src.split("function atlasBuild() {", 1)[1].split("\n}\n", 1)[0]


def test_settings_search_builds_the_unbuilt_panes_before_the_first_key():
    # filterSettings builds all twenty-two panes on the first query: 400 ms of that key at 4x, even after a pause
    # on the box (L-world-class-355). The warm builds one a slot, before it scans.
    body = read("settings-find.js").split("function settingRowsWarm()", 1)[1].split("\n  function ", 1)[0]
    build = body.index("SETTINGS_SECTIONS.some((name) => surfaceBuild(`settings-${name}`))")
    # The scan takes a deadline since L-world-class-621 (a slice per idle slot); the order asserted is the same.
    assert build < body.index("settingRowsScan.pane(pane, ")
    assert "settingIdle(settingRowsWarm);\n      return;" in body[build:]


def test_first_settings_match_paints_before_history_selects_and_job_runs():
    # L-ui-modernisation-455: recordTabVisit, enhanceAllSelects and refreshJobRuns were 27, 29 and part of
    # the 55-141 ms showFirstSettingsMatch timer at 4x CPU; they run two frames on, for the pane still shown.
    tools = read("settings-pane-tools.js")
    assert "showSettingsSection(first, true)" in tools
    body = read("settings.js").split("function showSettingsSection(name, settle", 1)[1].split("\n}\n", 1)[0]
    assert 'if (!settle) recordTabVisit("settings", name);' in body
    assert "if (!settle) enhanceAllSelects(" not in body and "  enhanceAllSelects($(`settings-${name}`));" in body.split("afterFrames(() => {", 1)[0]
    later = body.split("afterFrames(() => {", 1)[1]
    assert "currentSettingsSection !== name" in later and "recordTabVisit(" in later and "enhanceAllSelects(" not in later
    assert "function showSettingsSectionEndingPreview(name, settle)" in read("settings-controls-maintenance.js")


def test_the_open_subject_never_builds_a_surface_to_ask_if_it_shows():
    # Lane LG (the owner's 0.8.0 log, chat send): `$()` falls back to building the surface that
    # holds an id, so asking whether the Library's board view showed built it on every chat send
    # (surfaceBuild 51 ms of a 157 ms Enter at 4x). A page that was never built is not on screen.
    src = read("chat-agent-late.js")
    body = src[src.index("function agentOpenSubject("):].split("\n}\n", 1)[0]
    assert not re.search(r"(?<![\w.])\$\(", body), "agentOpenSubject asks $() and builds an unbuilt surface"


def test_the_cards_of_appearance_are_built_once():
    """Source text: how long a press holds the page is timing, so the shape is pinned.

    L-general-6454: every press rebuilt the 13 themes, 23 swatches and 13 palettes (11.4 ms at 1x, 1.7 after), and the
    card that was pressed lost the focus with it.
    """
    src = read("settings-appearance.js")
    for draw, once in (
        ("renderThemePresets()", "of holder.childElementCount ? [] : Object.entries(THEME_PRESETS)) {"),
        ("renderPaletteGrid()", ".childElementCount) buildPaletteGrid(grid);"),
    ):
        body = src.split(f"function {draw} {{", 1)[1].split("\n  }\n", 1)[0]
        assert "replaceChildren" not in body and once in body, draw
    swatches = src.split("function renderAppearance() {", 1)[1].split("renderCustomThemes();", 1)[0]
    assert "replaceChildren" not in swatches and "if (!holder.childElementCount) {" in swatches
    #: A card is a switch, so what it does is asked when it is pressed, not when it was built.
    assert 'chooseTheme(name === activeThemePreset() ? "" : name)' in src


def test_the_timeline_s_day_goes_to_its_top_only_after_a_scroll():
    """Source text: a forced layout is only seen in a trace. L-general-6451: `scrollTop = 0` right after the feed was drawn
    laid the whole page out in the handler, 74 + 31 ms at 4x, for a panel that was at its top already."""
    text = read("timeline-aside.js")
    assert text.count("aside.el.scrollTop = 0") == 1 and "if (state.moved) aside.el.scrollTop = 0;" in text
    assert 'aside.el.addEventListener("scroll", () => (state.moved = aside.el.scrollTop > 0), { passive: true });' in text
