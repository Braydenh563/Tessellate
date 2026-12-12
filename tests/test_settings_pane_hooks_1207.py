"""Source text: which hook runs when a Settings pane is built needs the app's lazy surfaces; the registrations are read here.

Settings is one surface per pane (L675), built on first open. A hook on the "settings"
surface runs before any pane exists, so anything it looks up inside a pane is missing:
About showed no logo, and the Logs pane's diagnostics buttons and lag sampler toggle had
no listener (the owner, 2026-12-07; measured with DOMDebugger.getEventListeners: none).
"""
import re

from tests._app_js import all_js_text

#: Hooks on the outer surface that only touch the dialog or a pane's own host, by their first words.
ALLOWED = ("wireSettingsFolds)", "wireModelCards)", "renderInstallRow)", "() => syncModelGatedControls())", "() => {\n    SURFACES.wire(",
           "() => { for (const [name, entry] of SURF")


def test_pane_hooks_run_when_their_pane_is_built():
    text = all_js_text()
    for wired in (
        'onSurface("settings-logs", lagWireSettings)',
        'onSurface("settings-general", syncNotifBlocked)',
        '["settings-about", () => window.drawAboutEmblem?.()]',
        "onSettingsPanes(wireFoldHelps)",
        "onSettingsPanes(restoreSettingsFolds)",
    ):
        assert wired in text, wired


def test_no_new_hook_on_the_outer_settings_surface():
    text = all_js_text()
    hooks = [text[m.end():m.end() + 40] for m in re.finditer(r'onSurface\("settings", ', text)]
    assert hooks and all(h.startswith(ALLOWED) for h in hooks), hooks
