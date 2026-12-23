"""L-general-4818: presses that read the layout of the page they had just changed (4x CPU, 1280x752 at 2x density).

Each read settled the whole page inside the press, and the frame laid it out again: Capture 317 ms, the documents'
Outline 78 ms, a sidebar's fold 86 ms, the Guide 127 to 148 ms.
"""

from __future__ import annotations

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
