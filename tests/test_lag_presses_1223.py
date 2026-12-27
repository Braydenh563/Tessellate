"""Source text: a forced layout has no result to assert, only its place in the press.

L-general-4818: presses that read the layout of the page they had just changed (4x CPU, 1280x752 at 2x density).

Each read settled the whole page inside the press, and the frame laid it out again: Capture 317 ms, the documents'
Outline 78 ms, a sidebar's fold 86 ms, the Guide 127 to 148 ms.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_a_sidebar_reads_its_width_before_it_folds() -> None:
    body = _read("sidebar-resize.js")
    fold = body.index('const folded = aside.classList.toggle("sidebar-collapsed");')
    press = body[body.rindex("addEventListener", 0, fold) : body.index("});", body.index("applySidebarWidth(aside, width", fold))]
    assert press.count("sidebarWidth(aside.id)") == 1
    assert press.index("const width = sidebarWidth(aside.id);") < press.index('toggle("sidebar-collapsed")')


def test_the_outline_is_marked_in_the_next_frame() -> None:
    body = _read("documents-ai-edit.js")
    shown = body[body.index("function showDocSidebarSection(") : body.index("function initDocSidebarTabs(")]
    assert "afterFrames(markDocOutline, 1);" in shown
    assert shown.count("markDocOutline") == 1


def test_the_guide_takes_the_caret_a_frame_after_it_opens() -> None:
    body = _read("help-chat.js")
    opening = body[body.index("function openHelpChat() {") :]
    opening = opening[: opening.index("\n}\n")]
    focus = opening.index('$("help-chat-input")?.focus()')
    assert opening.rindex("afterFrames(", 0, focus) > opening.index("renderHelpChatMenu();")


def test_a_window_that_opens_tells_the_companion_to_wait() -> None:
    """Its reaction read the half-built window: 60 to 90 ms of style in the first second of Settings."""
    settings = _read("settings.js")
    opening = settings[settings.index("async function openSettingsModal(") :]
    shown = opening.index('$("settings-modal").classList.remove("hidden");')
    marks = opening[:shown].split("await ensureModule")
    assert "window.uiSettlingUntil = performance.now() + 400;" in marks[-1], "marked again after the first open's files"
    sheet = _read("phone-shell.js")
    sheet = sheet[sheet.index("function openSheet(") :]
    assert sheet.index("window.uiSettlingUntil = performance.now() + 400;") < sheet.index("document.body.appendChild(overlay);")


def test_a_notice_is_placed_in_the_frame_that_shows_it_once_for_a_press() -> None:
    """Its place was read in the press that raised it: 80 to 90 ms of a note's Duplicate at 4x (L-general-3212)."""
    status = _read("status.js")
    stack = status[status.index("function toastStack(") : status.index("function dismissToast(")]
    script = f"""let reads = 0, settled = 0, frames = []; const afterFrames = (f) => frames.push(f);
const toastAtTop = () => {{ reads += 1; return true; }}, toastLayout = () => (settled += 1), toastYield = () => {{}}, toastLift = () => {{}}, toastClear = () => {{}};
const getComputedStyle = () => ({{ getPropertyValue: () => "", fontSize: "16px" }}), document = {{}}, uiTiming = () => ({{ duration: 0 }}), toastReduced = () => false;
const card = (name) => ({{ name, getClientRects: () => ((reads += 1), [1]), getBoundingClientRect: () => ((reads += 1), {{ top: 5 }}) }});
const box = {{ id: "x", children: [], prepend(t) {{ this.children = [t, ...this.children.filter((c) => c !== t)]; }} }};
{stack}
toastStack(box, () => box.children.push(card("a"))); toastStack(box, () => box.children.push(card("b")));
const during = [reads, settled]; frames.splice(0).forEach((f) => f()); const placed = [box.children[0].toastTop, settled];
reads = 0; toastStack(box, () => box.children.push(card("c"))); const second = reads; frames.splice(0).forEach((f) => f());
process.stdout.write(JSON.stringify([during, placed, second, box.children.map((t) => t.name)]));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [[0, 0], [5, 1], 0, ["c", "b", "a"]], done.stderr


def test_opening_a_note_to_edit_does_not_ask_the_layout_where_it_is() -> None:
    notes = _read("notes-list.js")
    opening = notes[notes.index("async function openNoteEditor(") :]
    assert "offsetParent" not in re.sub(r"//:.*", "", opening[: opening.index("\n}\n")])


def test_an_opening_board_reads_its_themes_colour_after_it_is_drawn() -> None:
    paint = _read("whiteboard-paint.js")
    apply = paint[paint.index("function wbApplyBackground(") :]
    assert re.search(r"else if \(picker\) afterFrames\(\(\) => \{[^\n]*wbThemeBoardHex\(\)", apply)
    assert apply[: apply.index("\n  }\n")].count("wbThemeBoardHex") == 1


def test_library_contents_asks_what_moved_not_for_every_note_again() -> None:
    """Every visit and every pause in its filter read the whole notebook, a page at a time (L-general-4806)."""
    more = _read("library-contents-more.js")
    notes = more[more.index("renderContents.notes = async") : more.index("renderContents.same = ")]
    script = f"""const asked = [], renderContents = {{}}; let entriesComplete = true, tooMany = false;
let noteChanges = {{ since: "a", busy: false }};
const followNoteChanges = async () => {{ asked.push("moved"); if (tooMany) entriesComplete = false; }};
const loadEntries = async () => {{ asked.push("all"); entriesComplete = true; }};
{notes}
(async () => {{
  const run = async (set) => {{ asked.length = 0; set(); await renderContents.notes(); return asked.join(); }};
  process.stdout.write(JSON.stringify([await run(() => {{}}), await run(() => (tooMany = true)), await run(() => (entriesComplete = false)),
    await run(() => (noteChanges = {{ since: "" }})), await run(() => (noteChanges = {{ since: "a", busy: true }}))]));
}})();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == ["moved", "moved,all", "all", "all", "all"], done.stderr
    assert "    renderContents.notes(),\n" in more


def test_a_long_chat_draws_its_last_twenty_turns_and_the_rest_on_a_press() -> None:
    """40 turns took half a second more than 8 to appear at 4x (L-general-3101). The older ones stay in the page, so a
    count of messages holds; a jump to one draws down from it."""
    chat = _read("chat-list.js")
    earlier = chat[chat.index("openConversation.earlier = {") : chat.index("async function openConversation(id")]
    script = f"""const openConversation = {{}}, Node = {{ DOCUMENT_POSITION_FOLLOWING: 4 }}, document = {{ activeElement: null, createElement: () => row("chat-earlier") }};
const smallButton = (label, title) => title, pane = {{ kids: [], scrollHeight: 0, scrollTop: 0,
  prepend(el) {{ this.kids.unshift(el); }}, querySelector(s) {{ return s.includes("chat-earlier") ? this.kids.find((k) => k.className === "chat-earlier") : null; }},
  querySelectorAll(s) {{ return this.kids.filter((k) => (!s.includes(".msg") || k.role) && (!s.includes(".user") || k.role === "user") && (!s.includes("[data-earlier]") || "earlier" in k.dataset)); }} }};
const row = (className, role) => ({{ className, role, dataset: {{}}, append(t) {{ this.title = t; }}, matches() {{ return role === "user"; }},
  remove() {{ pane.kids = pane.kids.filter((k) => k !== this); }}, get previousElementSibling() {{ return pane.kids[pane.kids.indexOf(this) - 1]; }},
  compareDocumentPosition(o) {{ return pane.kids.indexOf(o) > pane.kids.indexOf(this) ? 4 : 2; }} }});
const $ = () => pane;
{earlier}
const e = openConversation.earlier, fill = (turns) => {{ pane.kids = []; for (let i = 0; i < turns; i++) pane.kids.push(row("msg", "user"), row("msg", "assistant")); }};
const drawn = () => [pane.kids.filter((k) => k.role && !("earlier" in k.dataset)).length, pane.kids.find((k) => k.title)?.title.match(/\\d+/)?.[0] ?? null];
const out = []; fill(22); e.fold(pane); out.push(drawn()); fill(50); e.fold(pane); out.push(drawn()); e.show(); out.push(drawn());
e.show(pane.kids.filter((k) => k.role)[13]); out.push(drawn()); e.show(); out.push(drawn()); e.show(); out.push(drawn());
process.stdout.write(JSON.stringify(out));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [[44, None], [40, "30"], [80, "10"], [87, "7"], [100, None], [100, None]], done.stderr
    css = (JS.parent / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert re.search(r"#chat-messages > \[data-earlier\] \{\s*display: none;", css)
    for name in ("search-kinds.js", "chat-turn.js", "answer-kit.js"):
        assert "openConversation.earlier.show(" in _read(name), name


def test_a_buttons_own_press_does_not_have_the_companion_settle_the_page() -> None:
    """Its `scale` transition stamped "something moves", and `getAnimations()` laid the page out after every press."""
    follow, travel = _read("avatars-follow.js"), _read("avatars-travel.js")
    names = follow[follow.index("  const NMB_PLACES = ") : follow.index("  function nameMarkBuddyPanelMoving(")]
    script = f"""class Node {{ constructor(...inside) {{ this.inside = inside; }} contains(o) {{ return o === this || this.inside.includes(o); }} }}
{names}
const panel = new Node(), page = new Node(panel), button = new Node();
const moves = (target, propertyName, animationName) => !nameMarkBuddyMovesNothing({{ target, propertyName, animationName }}, panel);
const out = [moves(button, "scale"), moves(page, "scale"), moves(page, "color"), moves(button, "height"), moves(button, undefined, "ui-grow")];
nameMarkBuddyAnimProps({{ animationName: "ui-grow", effect: {{ getKeyframes: () => [{{ offset: 0, transform: "scale(0.9)" }}, {{ offset: 1, opacity: "1" }}] }} }});
out.push(moves(button, undefined, "ui-grow"), moves(page, undefined, "ui-grow"));
process.stdout.write(JSON.stringify(out));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [False, True, False, True, True, False, True], done.stderr
    assert travel.index("if (nameMarkBuddyMovesNothing(event, el)) return;") < travel.index("nmbFollow.animAt = performance.now()")


def test_folding_a_sidebar_reads_the_text_size_once_and_before_the_fold() -> None:
    """Read again for the fitted width, after the fold's own writes, it laid the folded page out inside the press.

    Once a task until 2026-12-26; now once for each text size and zoom, for every file that asks (`prefs.rootPx`)."""
    source, prefs = _read("sidebar-resize.js"), _read("prefs.js")
    scale = re.search(r"  const textScale = \(\) => .*?;\n", source).group(0)
    root = prefs[prefs.index("prefs.rootPx = () => {") : prefs.index("\n};\n", prefs.index("prefs.rootPx = () => {")) + 4]
    script = f"""let reads = 0, size = "24px", zoom = "1";
const prefs = {{}};
const document = {{ documentElement: {{ dataset: {{}}, style: {{ getPropertyValue: () => zoom }} }} }};
const getComputedStyle = () => {{ reads += 1; return {{ fontSize: size }}; }};
{root}{scale}
const got = [textScale(), textScale(), textScale(), reads];
setTimeout(() => {{ size = "32px"; zoom = "1.33"; got.push(textScale(), textScale(), reads); process.stdout.write(JSON.stringify(got)); }});"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [1.5, 1.5, 1.5, 1, 2, 2, 2], done.stderr
    readers = [p.name for p in JS.glob("*.js") if "documentElement).fontSize" in p.read_text(encoding="utf-8")]
    assert readers == [], "the root's size is asked of prefs.rootPx"
    press = source[source.index('collapseBtn.addEventListener("click"') :]
    assert press.index("sidebarWidth(aside.id)") < press.index('classList.toggle("sidebar-collapsed")')


def test_a_board_press_moves_the_focus_and_places_the_hint_a_frame_on() -> None:
    """In the press each laid the board out again: 40 to 47 ms for every tool, 54 the Format panel, 55 Layers, at 4x."""
    library, fmt, hints = _read("whiteboard-library.js"), _read("whiteboard-format.js"), _read("whiteboard-hints.js")
    opened = library[library.index("wbCloseSidebar.button(true);") : library.index("wbCloseSidebar.hold(focus, want)")]
    assert "if (focus) document" not in opened, "every panel focuses through focusSoon"
    assert opened.count("focusSoon(") == 3 and "still() && find()?.focus(" in opened
    assert opened.rindex("focusSoon(") < opened.rindex("afterFrames("), "the close button only where nothing took the focus"
    assert "wbFormatIsOpen() && [from, document.body].includes(document.activeElement) && wbFmtFocusIn(panel)" in fmt
    show = hints[hints.index("  function showToolHint(line) {") : hints.index("  function placeToolHint() {")]
    drop = hints[hints.index("  function dropToolHints() {") : hints.index('  onSurface("board"', hints.index("  function dropToolHints() {"))]
    script = f"""const frames = [], classes = new Set(["hidden"]), placed = [];
const el = {{ classList: {{ add: (c) => classes.add(c), remove: (c) => classes.delete(c) }} }};
const document = {{ getElementById: () => el }}, clearTimeout = () => {{}}, setTimeout = () => 1;
const afterFrames = (fn) => frames.push(fn), placeToolHint = () => placed.push(el.textContent);
let hintTimer = 0;
{show}
{drop}
showToolHint("Frame"); showToolHint("Eraser");
const inPress = placed.length;
frames.splice(0).forEach((f) => f());
const shown = !classes.has("hidden");
showToolHint("Text"); dropToolHints(); frames.splice(0).forEach((f) => f());
process.stdout.write(JSON.stringify([inPress, placed, shown, classes.has("hidden")]));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [0, ["Eraser"], True, True], done.stderr


def test_the_boards_notes_tab_draws_a_panel_of_rows_not_the_notebook() -> None:
    """513 rows at once held the press 217 ms at 4x."""
    source = _read("whiteboard-boards.js")
    body = source[source.index("  function renderWbLibrary() {") :].split("\n  }\n", 1)[0]
    assert "renderIncrementally(list, allEntries, (entry) => {" in body and "}, { initial: 24 });" in body


def test_a_documents_find_bar_and_writing_panel_measure_before_they_write() -> None:
    find, prose = _read("documents-find-panel.js"), _read("documents-findings.js")
    mount = find[find.index("      mount: () => {") :].split("      },", 1)[0]
    #: The field's height and the room above the text are both read in the editor's own measuring.
    assert mount.index("requestMeasure(") < mount.index("docFindRows") < mount.index("clear();")
    assert mount.count("docFindRows") == mount.count("clear();") == 1
    dock = prose[prose.index("  function applyDocProseDock() {") :].split("\n  }\n", 1)[0]
    assert dock.index("docProseApplyWidth(") < dock.index("panes.append(handle, panel)")
    assert dock.rindex("docProseApplyWidth(") < dock.index("bar.after(panel)")


def test_opening_the_read_view_does_not_lay_out_the_text_it_is_about_to_replace() -> None:
    """The pane still holds the text it showed last: asking its scroll place, uncovered and not yet emptied, laid all of
    it out (about 200ms of a 497ms press at 4x CPU, 60 parts), and the view sets the place itself after the draw."""
    keep = _read("read-tasks.js").split("  function keep(host, id, shown = true) {", 1)[1].split("\n  }\n", 1)[0]
    assert "const top = shown ? host.scrollTop : null;" in keep
    assert "top !== null && host.scrollTop !== top" in keep
    view = _read("documents-surface.js").split("  function setDocView(", 1)[1]
    asked = view.index('const shown = !$("doc-preview").classList.contains("hidden")')
    assert asked < view.index('$("doc-preview").classList.toggle("hidden"') < view.index("renderDocPreview({ shown })")
    assert "keep(preview, currentDoc?.id, shown)" in _read("documents-preview.js")


def test_a_link_into_settings_lands_when_its_section_is_drawn_not_when_the_models_answer() -> None:
    """The landing waited for `/models/suggested`: with that answer held 1.5 s the page moved 1.5 s after it was shown,
    under a press already begun (the Mac run's Forget PIN: the pointer went down on it and up on the field above)."""
    settings = _read("settings.js")
    opening = settings[settings.index("async function openSettingsModal(") : settings.index("openSettingsModal.models = async")]
    landing = opening[opening.index("const models = openSettingsModal.models();") :]
    assert "await openSettingsModal.models()" not in opening
    waits = landing.index("await openSettingsModal.drawnFor(section, models);")
    assert '(section === "models" ? models : openSettingsModal.drawn);' in settings
    assert waits < landing.index("settingLandOn(scrollToId)") < landing.index("await models;")
    assert "flashRevealed(target)" in opening[opening.index("function settingLandOn(") :]
    sections = _read("settings-sections.js").split("function openSettingsSection(name) {", 1)[1].split("\n  }\n", 1)[0]
    assert "openSettingsModal.drawn = ready ? early.work : Promise.all(sectionAhead.works);" in sections
