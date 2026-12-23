"""L-general-4818: presses that read the layout of the page they had just changed (4x CPU, 1280x752 at 2x density).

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
const box = {{ id: "x", children: [], prepend(t) {{ this.children = [t, ...this.children.filter((c) => c !== t)]; }} }};
{stack}
toastStack(box, () => box.children.push("a")); toastStack(box, () => box.children.push("b"));
const during = [reads, settled]; frames.splice(0).forEach((f) => f());
process.stdout.write(JSON.stringify([during, reads, settled, box.children]));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [[0, 0], 1, 1, ["b", "a"]], done.stderr


def test_opening_a_note_to_edit_does_not_ask_the_layout_where_it_is() -> None:
    notes = _read("notes-list.js")
    opening = notes[notes.index("async function openNoteEditor(") :]
    assert "offsetParent" not in re.sub(r"//:.*", "", opening[: opening.index("\n}\n")])


def test_an_opening_board_reads_its_themes_colour_after_it_is_drawn() -> None:
    paint = _read("whiteboard-paint.js")
    apply = paint[paint.index("function wbApplyBackground(") :]
    assert re.search(r"else if \(picker\) afterFrames\(\(\) => \{[^\n]*wbThemeBoardHex\(\)", apply)
    assert apply[: apply.index("\n  }\n")].count("wbThemeBoardHex") == 1
