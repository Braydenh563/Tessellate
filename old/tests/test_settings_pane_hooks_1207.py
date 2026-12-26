"""Source text: which hook runs when a Settings pane is built needs the app's lazy surfaces; the registrations are read here.

Settings is one surface per pane (L675), built on first open. A hook on the "settings"
surface runs before any pane exists, so anything it looks up inside a pane is missing:
About showed no logo, and the Logs pane's diagnostics buttons and lag sampler toggle had
no listener (the owner, 2026-12-07; measured with DOMDebugger.getEventListeners: none).
"""
import re

from tests._app_js import all_js_text

#: Hooks on the outer surface that only touch the dialog or a pane's own host, by their first words.
ALLOWED = ("wireSettingsFolds)", "wireModelCards)", "() => syncModelGatedControls())", "() => {\n    SURFACES.wire(",
           "() => { for (const [name, entry] of SURF")


def test_pane_hooks_run_when_their_pane_is_built():
    text = all_js_text()
    for wired in (
        'onSurface("settings-logs", lagWireSettings)',
        'onSurface("settings-general", syncNotifBlocked)',
        'onSurface("settings-about", renderInstallRow)',
        '["settings-about", () => afterFrames(() => setTimeout(() => drawAboutEmblem(), 0))]',
        "onSettingsPanes(wireFoldHelps)",
        "onSettingsPanes(restoreSettingsFolds)",
    ):
        assert wired in text, wired


def test_no_new_hook_on_the_outer_settings_surface():
    text = all_js_text()
    hooks = [text[m.end():m.end() + 40] for m in re.finditer(r'onSurface\("settings", ', text)]
    assert hooks and all(h.startswith(ALLOWED) for h in hooks), hooks


def test_about_emblem_draws_after_the_open_paints_not_in_the_click():
    """L-general-550: its box check took the first layout inside the click (26-41ms at 4x)."""
    text = all_js_text()
    assert "afterFrames(() => setTimeout(() => drawAboutEmblem(), 0))" in text


def test_document_engine_warm_runs_one_step_per_idle_slot():
    """L-documents-239: the four steps were one 222ms idle slice at 4x."""
    text = all_js_text()
    start = text.index("function libraryWarmDocEngine")
    body = text[start:start + 2600]
    assert body.count("await idle(") >= 5 and "ensureModule(\"library\").then(() => window.warmDocumentEngine()" not in body
