"""Source text: every caller has to use the one rule, and a page with its own version still works; the rule itself is run.

A page arrives as one piece (the owner, 2026-12-22: the dashboard "shows panel at a time starting with the top"). The rule is `pageArrives` (navigation-tabs.js). These run it in node on a clock the test turns by hand: what is on
screen at each step is read from the classes, the way the stylesheet reads them. The pixels are
`scratchpad/ui-sweeps/pagearrive.js`'s, which drives every page and fails when one arrives in pieces.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import JS_DIR, frontend_text

TABS = (JS_DIR / "navigation-tabs.js").read_text(encoding="utf-8")

#: A page is an element with classes, a parent and lists; time moves only through `tick`.
STAGE = """
let now = 0, jobs = [], log = [];
const performance = { now: () => now };
const setTimeout = (run, ms = 0, ...args) => { const job = { at: now + ms, run: () => run(...args) }; jobs.push(job); return job; };
const clearTimeout = (job) => { jobs = jobs.filter((j) => j !== job); };
const window = {};
const afterFrames = (run, frames) => setTimeout(run, 16 * frames);
const lazyScript = async () => {};
const settle = () => new Promise((done) => setImmediate(done));
async function tick(ms) {
  await settle();
  const end = now + ms;
  for (;;) {
    const next = jobs.filter((j) => j.at <= end).sort((a, b) => a.at - b.at)[0];
    if (!next) break;
    jobs = jobs.filter((j) => j !== next);
    now = next.at;
    next.run();
    await settle();
  }
  now = end;
}
class El {
  constructor(id, parent = null, hidden = true) {
    Object.assign(this, { id, parent, dataset: {}, isConnected: true, skeletons: 0, set: new Set(hidden ? ["hidden"] : []) });
    this.style = { setProperty: (k, v) => { this.style[k] = v; } };
    const set = this.set;
    this.classList = { add: (c) => set.add(c), remove: (c) => set.delete(c), contains: (c) => set.has(c),
      replace: (a, b) => set.delete(a) && set.add(b) };
  }
  contains(el) { for (; el; el = el.parent) if (el === this) return true; return false; }
  get parentElement() { return this.parent || { closest: () => null, matches: () => false }; }
  matches(sel) { return sel === ".modal-overlay" && !!this.overlay; }
  closest(sel) {
    if (sel === ".page-in") { for (let el = this; el; el = el.parent) if (el.set.has("page-in")) return el; return null; }
    if (sel === ".hidden") { for (let el = this; el; el = el.parent) if (el.set.has("hidden")) return el; return null; }
    return this;
  }
  querySelector() { return this.skeletons ? {} : null; }
  getBoundingClientRect() { return { top: 0, left: 0, width: 100, height: 100, bottom: 100 }; }
}
//: Which page a person sees: one laid out unseen (`page-arriving`) is not it, one held (`page-staying`) is.
const seen = (...pages) => pages.filter((p) => !p.set.has("hidden") && !p.set.has("page-arriving")).map((p) => p.id + (p.outline ? " outline" : "")).join("+");
window.tabPlaceholder = (page, on) => { page.outline = on; };
//: A tab press: the page being left is hidden and the new one shown in the same task, as `revealTab` does.
function press(to, from, work, opts) {
  const a = pageArrives(to, from, opts);
  from?.set.add("hidden");
  to.set.delete("hidden");
  a?.ready(work);
  return a;
}
const later = (ms, value) => new Promise((done) => setTimeout(() => done(value), ms));
"""


def _run(body: str):
    consts = "\n".join(re.findall(r"^const PAGE_\w+ = .*;$", TABS, re.M))
    rule = TABS[TABS.index("function pageArrives(") : TABS.index("\n}\n", TABS.index("function pageArrives(")) + 3]
    hooks = "\n".join(re.findall(r"^pageArrives\.(?:live|waiting|after|over|late|veil|beside|box) = .*;$", TABS, re.M))
    for name in ("pageArrives.fade = ", "pageArrives.stay = ", "pageArrives.hold = ", "pageArrives.soon = "):
        hooks += "\n" + TABS[TABS.index(name) : TABS.index("\n};\n", TABS.index(name)) + 4]
    script = STAGE + consts + "\n" + hooks + "\n" + rule + "(async () => {" + body + "})();"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


PAGES = 'const home = new El("home", null, false), notes = new El("notes"), chat = new El("chat");'


def test_a_quick_page_replaces_the_one_before_it_whole_and_in_one_step():
    out = _run(PAGES + """
        press(notes, home, later(120)); await settle();
        const at = [seen(home, notes)];
        await tick(100); at.push(seen(home, notes));
        await tick(80); at.push(seen(home, notes));
        console.log(JSON.stringify({ at, fades: notes.set.has("page-in"), outlined: "outline" in notes && notes.outline }));""")
    assert out == {"at": ["home", "home", "notes"], "fades": True, "outlined": False}


def test_a_page_that_is_not_drawn_in_time_shows_its_outline_once_and_then_itself():
    out = _run(PAGES + """
        press(notes, home, later(900)); const at = [];
        for (const ms of [250, 100, 500, 100]) { await tick(ms); at.push(seen(home, notes)); }
        console.log(JSON.stringify(at));""")
    assert out == ["home", "notes outline", "notes outline", "notes"]


def test_a_very_late_panel_does_not_hold_the_rest_past_the_late_limit():
    out = _run(PAGES + """
        press(notes, home, later(60_000));
        await tick(PAGE_LATE_MS - 20); const before = seen(home, notes);
        await tick(40); console.log(JSON.stringify([before, seen(home, notes), pageArrives.live.size]));""")
    assert out == ["notes outline", "notes", 0]


def test_a_page_that_is_one_thing_keeps_its_outline_until_that_is_there():
    """The graph with no map is an empty box: it was shown at the late limit, then its map."""
    out = _run(PAGES + """
        const a = press(notes, home, later(20)); a.wait(later(2_400), true);
        await tick(PAGE_LATE_MS + 100); const at = [seen(home, notes)];
        await tick(1_000); at.push(seen(home, notes));
        press(chat, notes, later(20)).wait(later(60_000), true);
        await tick(5 * PAGE_LATE_MS); at.push(seen(notes, chat));
        console.log(JSON.stringify(at));""")
    assert out == ["notes outline", "notes", "chat"]


def test_a_window_and_the_dim_behind_it_come_together():
    out = _run("""
        const dim = new El("dim"), card = new El("card", dim, false); dim.overlay = true;
        const a = pageArrives(card); dim.set.delete("hidden"); a.ready(later(100));
        await tick(50); const at = [dim.set.has("page-arriving")];
        await tick(200); at.push(dim.set.has("page-arriving"));
        console.log(JSON.stringify(at));""")
    assert out == [True, False]


def test_a_section_of_a_window_arrives_alone_and_the_window_stays_up():
    """Every section's arrival put the whole Settings window out of sight for it (2026-12-22)."""
    out = _run("""
        const dim = new El("dim", null, false), card = new El("card", dim, false); dim.overlay = true;
        const general = new El("general", card, false), skills = new El("skills", card);
        press(skills, general, later(100)); await settle();
        const at = [dim.set.has("page-arriving"), seen(general, skills)];
        await tick(200); at.push(seen(general, skills));
        console.log(JSON.stringify(at));""")
    assert out == [False, "general", "skills"]


def test_a_page_held_while_it_is_left_stays_where_it_was():
    """A Settings section has a margin: taken out of the flow it went down 9.6px, and out past the window's edge."""
    css = (JS_DIR.parent / "css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "margin: 0;" in css.split("\n.page-staying:not(#_#_) {", 1)[1].split("}", 1)[0]
    phone = (JS_DIR.parent / "css/settings-controls-lazy.css").read_text(encoding="utf-8")
    assert "#settings-modal .settings-section:not(.page-staying):has(> .dock > .dock-identity > h3.jump-echo:only-child)" in phone
    assert "if (!pageArrives.holds(h))" in frontend_text("js/settings-sections.js")
    assert 'from.closest(".tab-page, .modal-content")' in TABS.split("pageArrives.stay = ", 1)[1].split("\n};", 1)[0]


def test_a_settings_section_comes_with_what_it_reads():
    """Skills showed its form, then its list came in over it and put the form 1,738px down."""
    show = frontend_text("js/settings.js").split("function showSettingsSection(", 1)[1].split("\n}\n", 1)[0]
    assert show.index("pageArrives.part(") < show.index("showSettingsSection.toTop(name)") and "arrival?.ready(fillSettingsSection(name));" in show
    fill = frontend_text("js/settings-sections.js").split("function fillSettingsSection(", 1)[1]
    for drawn in ("renderExtras", "renderHealthBlock", "renderAccount", "renderTasks"):
        assert f"comes({drawn}())" in fill, drawn
    #: The sections that are one draw are a table, and all of it comes with the pane.
    table = frontend_text("js/settings-sections.js").split("const SECTION_DRAWS = {", 1)[1].split("};", 1)[0]
    assert "comes(SECTION_DRAWS[name]());" in fill
    assert "skills: () => renderSkillSettings()," in table and "templates: () => renderTemplateSettings()," in table


def test_a_failed_read_is_said_where_it_was_for_and_never_as_none_yet():
    """A 500 read as "Your notebook is empty", "No skills of your own yet", and contacts with no way to ask again."""
    load = frontend_text("js/notes-list-load.js").split("async function loadEntries(", 1)[1].split("\n}\n", 1)[0]
    assert 'SURFACES.fill("empty-message", (el) => loadEntries.failed && surfaceFailed(el, "your notes", loadEntries))' in load
    assert "loadSkills.saidFailed(container" in frontend_text("js/library-skills-docs.js")
    assert "loadSkills.saidFailed(list" in frontend_text("js/settings-controls-about.js")
    assert 'surfaceFailed(failed, "your contacts", renderContacts)' in frontend_text("js/contacts.js")
    assert 'what: "your files"' in frontend_text("js/library-docs-images.js")


def test_the_unlock_button_says_it_is_opening_from_the_press():
    form = frontend_text("js/settings-wiring.js").split("async function submitLockForm(", 1)[1].split("\n}\n", 1)[0]
    assert form.index('setBusy(held, true, "Opening…")') < form.index("lockOpened(await lockRequest(")


OUTLINE = (JS_DIR / "page-outline.js").read_text(encoding="utf-8")


def _boxes(tree: str):
    code = OUTLINE[OUTLINE.index("  const BOXES_MOST") : OUTLINE.index("  const boxesAt")]
    code += OUTLINE[OUTLINE.index("  function boxesIn(") : OUTLINE.index("  function rememberBoxes(")]
    script = """const innerHeight = 900;
        const getComputedStyle = (el) => ({ visibility: "visible", opacity: "1", boxShadow: "none", borderTopWidth: "0px", backgroundColor: el.fill ? "rgb(1, 1, 1)" : "rgba(0, 0, 0, 0)" });
        const el = (fill, left, top, width, height, children = []) => ({ fill, children, matches: () => false, getBoundingClientRect: () => ({ left, top, width, height }) });
        """ + code + f"const page = {tree}; console.log(JSON.stringify(boxesIn(page, {{ left: 8, top: 50 }})));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_an_outline_is_the_pages_own_boxes_the_outermost_first():
    """Reminders' calendar used the count up before the list beside it, and Images' twelve tiles stood for one empty card."""
    got = _boxes("""el(0, 0, 0, 1440, 900, [
        el(0, 8, 50, 300, 800, [el(1, 8, 50, 300, 400, Array.from({ length: 40 }, (_, i) => el(1, 10 + i, 60, 60, 60)))]),
        el(1, 320, 50, 1100, 200, [el(1, 330, 60, 80, 30)]), el(1, 0, 2800, 900, 900), el(1, 5, 5, 20, 20)])""")
    assert got[:2] == [[312, 0, 1100, 200], [0, 0, 300, 400]], "both cards, whatever is in them; a short card is not looked into"
    #: Three windows down (2,750): one screen of it left a page scrolled while it came bare (owner 2026-12-23).
    assert len(got) == 42 and [310, 10, 80, 30] not in got


def test_tab_waits_at_the_door_of_a_page_that_is_still_coming():
    """Up to 111 controls nobody could see took the focus (Reminders, 550 ms in)."""
    door = OUTLINE.split('document.addEventListener("keydown"', 1)[1].split("}, true);", 1)[0]
    assert 'event.key !== "Tab" || !pageArrives.live.size' in door and "page.focus({ preventScroll: true })" in door


def test_the_settings_window_waits_for_its_switches_and_the_timeline_for_its_days():
    fill = frontend_text("js/settings-sections.js")
    assert "if (read) comes(read);" in fill and "comes(SECTION_DRAWS[name]());" in fill
    assert "general: () => renderPrefs.regions()," in frontend_text("js/settings-sections.js")
    assert "[renderTimelineRecall(), renderTimelineDayStrip({ fresh: true })].forEach((work) => arrival.wait(work));" in frontend_text("js/timeline.js")


def test_a_page_being_left_does_not_fade_in_again_and_a_phones_page_does_not_rise():
    """Measured at 390: the page left washed out for a frame, and the floating action, fixed inside the page, jumped 116px."""
    css = frontend_text("css/07-whiteboard-misc.css")
    assert ".tab-page:not(.hidden, .tab-loading, .page-staying) {" in css
    phone = css[css.index(".page-in {\n    animation-name: section-in;") - 200 :][:260]
    assert "@media (max-width: 599.98px)" in phone and "translate: none;" in phone


def test_an_empty_list_that_says_so_gets_no_skeletons_over_its_words():
    """Bookmarks, come back to with none saved: four skeletons pushed the empty state 119px down and back (shift 0.031)."""
    body = frontend_text("js/notes-list-view.js").split("function showSkeletons(", 1)[1]
    assert body.index(':scope > .empty-state:not(.hidden)') < body.index("pageArrives.over(container)")


def test_a_page_waits_for_the_list_still_showing_its_skeletons():
    out = _run(PAGES + """
        const list = new El("list", notes, false); list.skeletons = 3;
        const a = press(notes, home, later(20)); a.lists.add(list);
        await tick(150); const waiting = seen(home, notes);
        list.skeletons = 0; await tick(100); // no word from the loader: it is looked at again
        console.log(JSON.stringify([waiting, seen(home, notes)]));""")
    assert out == ["home", "notes"]


def test_a_page_already_drawn_is_shown_at_once():
    out = _run(PAGES + """
        press(notes, home, later(50)); await tick(400);
        press(home, notes, later(50)); await tick(400);
        const back = press(notes, home, later(5_000));
        console.log(JSON.stringify([back, seen(home, notes)]));""")
    assert out == [None, "notes"]


def test_a_second_press_takes_over_and_the_first_page_is_never_seen_half_drawn():
    out = _run(PAGES + """
        press(notes, home, later(200)); await tick(50);
        press(chat, notes, later(100)); await settle(); const at = [seen(home, notes, chat)];
        await tick(60); at.push(seen(home, notes, chat));
        await tick(100); at.push(seen(home, notes, chat));
        await tick(2_000); at.push(seen(home, notes, chat));
        console.log(JSON.stringify(at));""")
    assert out == ["home", "home", "chat", "chat"]


def test_the_curtain_is_the_same_rule_and_lifts_once():
    out = _run(PAGES + """
        let lifts = 0; home.set.delete("hidden");
        press(home, null, later(700), { hold: PAGE_LATE_MS, shown: () => { lifts += 1; } });
        await tick(600); const covered = [lifts, home.set.has("page-arriving")];
        await tick(200); await tick(4_000);
        console.log(JSON.stringify([covered, lifts, seen(home), !!home.outline]));""")
    assert out == [[0, True], 1, "home", False]


def test_work_for_later_waits_until_no_page_is_arriving():
    out = _run(PAGES + """
        let warmed = 0; window.requestIdleCallback = (run) => run();
        press(notes, home, later(100)); pageArrives.after(() => { warmed += 1; });
        await tick(60); const during = warmed; await tick(200);
        console.log(JSON.stringify([during, warmed]));""")
    assert out == [0, 1]


def test_every_way_onto_a_page_goes_through_the_rule():
    assert "const arrival = pageArrives($(`tab-${name}`)" in frontend_text("js/navigation-tabs.js")
    assert "pageArrives(page, null, { hold: PAGE_LATE_MS, shown: lift })" in frontend_text("js/shell-reminders.js")
    assert "pageArrives($(\"settings-modal\")" in frontend_text("js/settings.js")
    for name in ("library-selectbars.js", "navigation-tabs.js"):
        assert "pageArrives.part(" in frontend_text(f"js/{name}"), name


def test_no_page_has_an_arrival_of_its_own():
    """The two constants and the outline are the rule's: a page that reads them is a page with its own version."""
    allowed = {"navigation-tabs.js", "page-outline.js", "shell-reminders.js", "dashboard-widgets.js"}
    for path in sorted(JS_DIR.glob("*.js")):
        if path.name in allowed:
            continue
        code = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("//"))
        for word in ("PAGE_HOLD_MS", "PAGE_LATE_MS", "page-arriving", "page-staying", "tabPlaceholder("):
            assert word not in code, f"{path.name}: {word}"


def test_the_recipe_is_written_once_and_names_the_rule():
    from tests._design import design_text

    rows = [line for line in design_text().splitlines() if line.startswith("| A page arrives")]
    assert len(rows) == 1
    for needle in ("pageArrives(to, from)", "PAGE_HOLD_MS` (300)", "PAGE_LATE_MS` (1500)", "tests/test_page_arrival_1222.py", "pagearrive.js"):
        assert needle in rows[0], needle
    assert "const PAGE_HOLD_MS = 300;" in TABS and "const PAGE_LATE_MS = 1500;" in TABS


def test_a_picture_in_view_comes_with_its_page_and_never_past_the_hold():
    """Measured: a board's stored picture landed in its card 150ms after the boards had arrived."""
    # And under its outline: on a slow server the cards came, then each one's picture (L-general-4807).
    assert "!pageArrives.pictures?.(to, a.held ? a.until : a.until + 3 * PAGE_HOLD_MS)" in frontend_text("js/navigation-tabs.js")
    # In the file loaded after boot for every page: a picker's file was not in yet, and `?.` waited for nothing.
    assert 'lazyScript("/js/page-outline.js");' in frontend_text("js/shell-reminders.js")
    asked = frontend_text("js/page-outline.js").split("pageArrives.pictures = ", 1)[1].split(";", 1)[0]
    assert "performance.now() < until" in asked and "!img.complete" in asked


def test_contents_come_back_to_unchanged_is_not_built_again():
    source = frontend_text("js/library-contents-more.js")
    body = source.split("async function renderContents() {", 1)[1]
    assert body.index("renderContents.same(") < body.index("outline.replaceChildren()")


def test_a_page_drawn_before_comes_back_with_the_same_fade():
    """Measured: only the first visit faded; a parked page has no `@starting-style`, so every one after it cut in."""
    code = frontend_text("js/navigation-tabs.js")
    assert "if (again) return pageArrives.fade(from && to), null;" in code
    assert code.count('classList.add("page-in")') == 1
    assert 'if (landing?.classList.contains("hidden")) pageArrives.fade(landing);' in frontend_text("js/whiteboard.js")


def test_a_space_switch_draws_the_page_on_screen_and_makes_the_others_arrive_again():
    """The Timeline on screen kept the old space's 94 rows, and the Dashboard filled itself a widget at a time on return."""
    active = frontend_text("js/settings-wiring.js").split("async function refreshActiveTab(", 1)[1].split("\n}\n", 1)[0]
    assert 'if (name === "timeline") return openTimelineTab();' in active
    swap = frontend_text("js/space-swap.js").split("async function spaceFlip(id, from, heard, seen) {", 1)[1].split("\n}\n", 1)[0]
    assert "return spaceHeld((seen) => spaceFlip(id, from, heard, seen));" in frontend_text("js/space-swap.js"), "the old page until the new"
    assert 'querySelectorAll("[data-arrived]")) delete page.dataset.arrived;' in swap
    assert "return new Promise((seen) => done(flip(seen)));" in frontend_text("js/space-swap.js"), "held until the page is shown, not only read"
    assert "pageArrives($(`tab-${active}`), null, { shown: seen })" in swap, "the page on screen arrives as any other"


def test_no_page_outranks_the_rule_that_takes_it_out_of_the_flow_as_it_is_left():
    """`#tab-dashboard { position: relative }` beat `.page-staying`: the page left stayed in the column, and
    the graph was measured 192 px tall of its 801 and laid out for that strip."""
    loud = []
    for path in sorted((Path(__file__).resolve().parents[1] / "frontend" / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for selectors, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
            if not re.search(r"(?<![-\w])position:\s*(relative|absolute|sticky|static)", body):
                continue
            for one in re.split(r",(?![^(]*\))", selectors):
                last = re.split(r"[\s>+~]+(?![^(]*\))", one.strip())[-1]
                if re.match(r"(#tab-(?!bar\b)[a-z]+|#[a-z-]+-section)\b", last) and ".page-staying" not in last:
                    loud.append(f"{path.name}: {one.strip()}")
    assert loud == []


def test_the_page_arriving_is_laid_out_as_it_will_be_seen():
    """Clipped, a `content-visibility` card stayed at its guessed size until the page was up, then went to its own
    (Skills 88 to 225px); a page placed by its own id stayed in the flow and halved the one arriving."""
    css = frontend_text("css/07-whiteboard-misc.css")
    arriving = css.split("\n.page-arriving:not(#_#_) {", 1)[1].split("}", 1)[0]
    assert "opacity: 0;" in arriving and "transition: none;" in arriving and "clip-path" not in arriving
    assert "position: fixed;" in css.split("\n.page-staying:not(#_#_) {", 1)[1].split("}", 1)[0]
    assert "transition: none;" in css.split("\n.tab-page:is(.page-in, .tab-loading) {", 1)[1].split("}", 1)[0]


def test_the_notes_column_folds_and_count_come_with_the_page():
    """The list was drawn 1,518px wide, then 1,088 at 461 ms: the column was asked for before there was a note to open it on."""
    load = frontend_text("js/notes-list-load.js")
    schedule = load.split("function scheduleNotesRail(", 1)[1].split("\n}\n", 1)[0]
    assert "coming.wait(renderNotesRail.arrive())" in schedule and "notesRailId == null && pageArrives.over(" in schedule
    arrive = load.split("renderNotesRail.arrive = ", 1)[1].split("\n};", 1)[0]
    assert arrive.index('dataset.stale === "") await') < arrive.index("notesRailId == null")
    warm = load.split("renderNotesRail.warm = ", 1)[1].split("\n", 1)[0]
    assert '["notesRail", "connections", "categories"] : ["categories"]' in warm
    assert "renderNotesRail.warm()" in arrive
    assert 'prefs.set("tidyCount", count.textContent)' in frontend_text("js/tidy.js")
    assert 'prefs.get("tidyCount", null)' in frontend_text("js/wiring.js")


def test_what_a_page_only_moves_for_is_waited_for_while_the_one_left_is_up():
    """A card's counts and offers landed 200 ms after the page and wrapped a phone's facts to a second line."""
    out = _run(PAGES + """
        const a = press(notes, home, later(10)), b = [];
        pageArrives.soon(notes, later(120)); await tick(80); b.push(seen(home, notes));
        await tick(100); b.push(seen(home, notes));
        press(chat, notes, later(10)); pageArrives.soon(chat, later(5_000));
        await tick(100); b.push(seen(notes, chat)); await tick(200); b.push(seen(notes, chat));
        console.log(JSON.stringify(b));""")
    assert out == ["home", "notes", "notes", "chat"]
    cards = frontend_text("js/note-cards-late.js")
    for read in ("filingChoiceChips.read()", "answerFilingOffer.rest.read()"):
        assert f'pageArrives.soon($("entry-list"), {read})' in cards, read
    assert "pageArrives.soon(list, apiJson(source.path(" in frontend_text("js/notes-list-load.js")


def test_what_stands_beside_a_section_being_left_is_held_and_goes_with_it():
    """The Notes column: drawn again while Browse was held, it stayed 422px wide beside Questions."""
    out = _run(PAGES + """
        const rail = new El("rail", null, false), shown = () => rail.set.has("page-staying");
        const a = press(notes, home, later(100)); pageArrives.beside(home, rail); pageArrives.beside(chat, chat);
        const at = [shown()]; await tick(200); at.push(shown(), chat.set.has("page-staying"));
        press(notes, home, later(10)); pageArrives.beside(home, rail); at.push(shown());
        console.log(JSON.stringify(at));""")
    assert out == [True, False, False, False], "no hold, no beside: back again it goes at once"
    assert "pageArrives.beside($(\"browse\"), rail);" in frontend_text("notes-list-load.js")


def test_capture_arrives_with_its_pickers_and_a_strip_in_sight_stays_put():
    """Its document picker and filing options made a second row at 390 (44px down), and every press slid the phone's
    strip up to 254px under the finger; the view switch moved 72px when the strip's tools mounted."""
    lazy = TABS.split("function showLazyNotesSection(", 1)[1].split("\n}\n", 1)[0]
    assert 'if (name === "capture") drawn = loadCaptureDocuments();' in lazy
    assert "return options.drawn;" in frontend_text("capture-ask-more.js")
    assert "event.drawn = render();" in frontend_text("capture-ask.js")
    move = lazy[lazy.index("const strip = tab.parentNode") : lazy.index("  });", lazy.index("const strip"))]
    script = """
const at = (offsetLeft, scrollLeft) => { const parentNode = { scrollLeft, clientWidth: 366 }, tab = { parentNode, offsetLeft, offsetWidth: 90 };
""" + move + """
return parentNode.scrollLeft; };
console.log(JSON.stringify([at(10, 0), at(276, 0), at(300, 0), at(100, 200)]));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout) == [0, 0, 260, 60], done.stderr
    css = (JS_DIR.parent / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert "#note-toolbar.is-collapsed:not(:has(.doc-toolbar-tools)) > #entry-view-seg {" in css


def test_files_with_nothing_filed_has_no_preview_outline():
    """The outline pushed "No files yet" 333px down, and it went back up when the preview's code was in."""
    css = (JS_DIR.parent / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".library-file-rows ~ .file-pane-coming:not(:has(~ .empty-state:not(.hidden))) {" in css


def test_the_tools_pane_is_filled_from_what_is_held_before_it_is_asked_for() -> None:
    #: The markup's own values read as three changed settings: "Reset 3 changes" came and went in the title, 142px.
    panes = (JS_DIR / "settings-controls-panes.js").read_text(encoding="utf-8")
    body = panes[panes.index("async function renderToolSettings()") :][:1400]
    assert body.index("if (prefsCache) renderToolChoices(prefsCache);") < body.index("await Promise.all")


def test_the_capture_save_row_is_whole_in_the_first_sheet() -> None:
    #: In the lazy sheet it landed after the page: the row grew 12px and on a phone jumped 83.
    sheet = {p.name: p.read_text(encoding="utf-8") for p in (JS_DIR.parent / "css").glob("*.css")}
    assert re.search(r"#capture \.capture-commit-row \{\s*position: sticky;", sheet["07-whiteboard-misc.css"])
    assert "#capture .capture-commit-row {" not in sheet["library-lazy.css"]


def test_an_empty_list_beside_its_page_is_never_drawn_at_a_guessed_height() -> None:
    """`content-visibility` gave Contacts' empty state a row's height until it was seen: 120px, then 223, its icon 52px up
    (tabmotion.js, Library sub-tabs, 1920, a return visit)."""
    css = frontend_text("css/library-lazy.css")
    rule = css.split(".beside-list > ul > li:not(", 1)[1].split("}", 1)[0]
    assert ".empty-state" in rule.split(")", 1)[0] and "content-visibility: auto" in rule


def test_a_phones_open_capture_strip_is_one_row_from_its_first_frame() -> None:
    """Saved open, the strip wrapped to 196px until its tools came (350 ms on, measured at 390), then was 52: the tools
    row and all under the note went up 144px."""
    css = frontend_text("css/05-sidebars-themes.css")
    rule = css.split("#note-toolbar:not(.is-collapsed, :has(> .doc-toolbar-tools)) {", 1)
    assert "flex-wrap: nowrap" in rule[1].split("}", 1)[0]
    assert rule[0].rindex("max-width") > rule[0].rindex("\n}\n"), "a phone's rule: a wide strip wraps to what it keeps"


def test_a_space_switch_with_motion_off_has_no_fade_of_its_own() -> None:
    """The browser's cross-fade stands on the root, where the blanket's `*` never reached: 180 ms of two half-drawn pages, up
    to 50 ms of them nearly blank (pagearrive.js REDUCED=1, L-general-4761)."""
    still = re.sub(r"/\*.*?\*/", "", frontend_text("css/motion-still.css"), flags=re.S)
    rule = re.search(r'((?::root\[data-motion="reduced"\]::view-transition-(?:group|old|new)\(\*\),?\s*){3})\{([^}]*)\}', still)
    assert rule and "animation: none;" in rule[2]


def test_a_space_switch_fades_the_new_page_in_over_the_old_one() -> None:
    """Both pictures fading at once were each at half for a moment: 17 to 50 ms with under 8% of a thin page's detail to be
    seen in four runs of five (pagearrive.js, Library, back to the first space), none in five since."""
    css = re.sub(r"/\*.*?\*/", "", frontend_text("css/07-whiteboard-misc.css"), flags=re.S)
    old = css.split("::view-transition-old(root) {", 1)[1].split("}", 1)[0]
    new = css.split("::view-transition-new(root) {", 1)[1].split("}", 1)[0]
    assert "animation: none;" in old and "animation: section-in var(--ui-base) var(--ease-out);" in new
