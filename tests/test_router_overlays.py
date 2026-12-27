"""Browser Back with an overlay open (WORLD_CLASS_PLAN row 32, the audit of
2026-10-18): the palette, finder, Guide, shortcuts and quick note stayed open
while Back moved the tab history (5 of 5). Back now closes the top overlay and
puts the history back; Escape on Settings steps its entry off instead of
rewriting its address; the agent palette gives focus back to its opener.

The code is a lazy file because router.js is boot code at its gzip cap. These
are the shapes the suite can see; the behaviour is the browser sweep (7 of 7 at
1440 and at 390, Settings Escape, agent focus)."""

import re
from pathlib import Path
from tests._app_js import frontend_text
from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
ROUTER = unwrapped((JS / "router.js").read_text(encoding="utf-8"))
LAZY = (JS / "router-overlays.js").read_text(encoding="utf-8")
APP = (JS / "app.js").read_text(encoding="utf-8")


def test_the_popstate_listener_asks_the_lazy_hook_first():
    listener = ROUTER[ROUTER.index('window.addEventListener("popstate"') :]
    first = listener.splitlines()[1:4]
    assert any("routerBackHook(event)" in line for line in first), first
    assert "function routerBackHook(" in LAZY


def test_settle_lives_in_the_lazy_file_and_settings_loads_it():
    assert "function routerSettle" not in ROUTER
    assert "function routerSettle()" in LAZY
    assert 'ensureModule("quickNote").then(() => routerSettle())' in (JS / "settings.js").read_text(encoding="utf-8")
    # The bundle carries router-overlays.js; it may carry more (chat-ghost.js joined it, decision 69).
    # Which file comes first is not this test's matter (notes-list-late.js leads it now, for its own load order).
    lazy = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    row = next(m for m in re.findall(r"quickNote: \[([^\]]*)\]", APP + lazy) if ".js" in m)
    assert '"/js/router-overlays.js"' in row


def test_every_closer_the_hook_calls_is_a_global_function():
    names = re.findall(r'\["[\w-]+", "(close\w+)"\]', LAZY)
    assert len(names) >= 5  # the palette and Find anything are one box (L-general-8506)
    everything = "\n".join(p.read_text(encoding="utf-8") for p in JS.glob("*.js"))
    for name in names:
        #: A wrapped file (W29 carve) defines it inside and exports it on window.
        exported = re.search(rf"Object\.assign\(window, \{{[^}}]*\b{name}\b", everything)
        assert re.search(rf"^(?:async )?function {name}\(", everything, re.M) or exported, name


def test_the_agent_palette_records_its_opener():
    assert "cmdPaletteOverlay.opener = document.activeElement" in (JS / "palette.js").read_text(encoding="utf-8")
    assert "overlay.opener" in LAZY


def test_hidden_sheets_do_not_count_as_open():
    """At 390 eight hidden `.sheet-overlay` elements sit in the page."""
    assert ".sheet-overlay:not(.sheet-leaving):not(.hidden)" in LAZY


def test_settings_escape_never_steps_off_the_app():
    """CI e2e on d04186d: Settings opened from its address has the browser's
    blank page under it; Escape stepped back onto it. Each entry the router
    writes carries how many of its own sit under it, and Escape steps back only
    onto one of those."""
    router = unwrapped((JS / "router.js").read_text(encoding="utf-8"))
    assert "history.pushState({ navId: entry.navId, depth: depth + 1," in router
    assert "history.replaceState({ ...history.state, navId: entry.navId, depth }" in router
    settle = LAZY[LAZY.index("function routerSettle"):]
    #: Settings now steps off all its pane entries at once (L-world-class-356); the
    #: guard is the same, as many of the app's own entries under it as steps taken.
    assert "history.state?.depth >= steps && routerGo(-steps)" in settle.split("\n}\n")[0]


def test_every_modal_overlay_closes_on_back_through_its_own_close_button():
    """W12 (wb-1111): Back with the note history, connections, bin reader, skill run,
    board help, meeting, extract or OCR overlay open stepped the tab and left the
    overlay open on the other tab. Each is closed by the button its own X presses."""
    index = (JS.parent / "index.html").read_text(encoding="utf-8")
    table = re.search(r"const OVERLAY_CLOSE_BUTTONS = \{(.*?)\};", LAZY, re.S)
    assert table, "the table of overlay close buttons"
    pairs = re.findall(r'"([\w-]+)": "([\w-]+)"', table.group(1))
    assert len(pairs) >= 8
    for overlay, button in pairs:
        assert re.search(rf'id="{overlay}" class="[^"]*modal-overlay', index), overlay
        assert f'id="{button}"' in index, button
    #: The closer asks for the visible overlay, topmost last, and the button's own click closes it.
    hook = LAZY[LAZY.index("function routerCloseTopOverlay") :]
    assert "OVERLAY_CLOSE_BUTTONS" in hook and ".click()" in hook


def test_a_close_button_that_is_not_wired_still_leaves_the_overlay_hidden():
    hook = LAZY[LAZY.index("function routerCloseTopOverlay") :]
    assert 'if (!el.classList.contains("hidden")) el.classList.add("hidden");' in hook


def test_a_dialog_shown_as_a_phone_sheet_closes_by_its_own_x():
    """W12 at 390 (real browser, page.goBack and history.back): the dialogs
    `phoneSheetDialogs` and `ocrPhonePage` stamp `.sheet-overlay` on have no
    `.sheet-close`, so the sheet branch pressed nothing, returned true, and
    Back was spent on an overlay that stayed open (9 of 10 stayed). Every
    overlay that gets the class is in the table, and the sheet branch falls
    back to the table's button."""
    phone = frontend_text("phone-shell.js")
    sheets = re.search(r"const PHONE_SHEET_DIALOGS = \[(.*?)\];", phone, re.S)
    ids = re.findall(r'"([\w-]+)"', sheets.group(1)) + ["ocr-workspace"]
    table = re.search(r"const OVERLAY_CLOSE_BUTTONS = \{(.*?)\};", LAZY, re.S).group(1)
    for overlay in ids:
        assert f'"{overlay}":' in table, overlay
    hook = LAZY[LAZY.index("function routerCloseTopOverlay") :]
    sheet_branch = hook[hook.index("const sheets") : hook.index("const dialog")]
    assert "OVERLAY_CLOSE_BUTTONS[top.id]" in sheet_branch


def test_back_closes_a_sheet_over_settings_before_settings():
    """L-world-class-75, driven at 390 with phone emulation: a sheet, the
    shortcuts overlay or a dialog opened over Settings stayed open after Back
    while Settings closed under it (hash `#/library`, sheet still shown). The
    hook used to return false whenever Settings was open, so the step was
    spent on Settings. Settings is not a `.sheet-overlay` and is not in the
    closer table, so asking the overlays first never closes it by mistake."""
    hook = LAZY[LAZY.index("function routerBackHook") :]
    assert "settingsModalOpen" not in hook[: hook.index("routerCloseTopOverlay()")]
    assert "settings-modal" not in LAZY[LAZY.index("function routerCloseTopOverlay") : LAZY.index("function routerBackHook")]
