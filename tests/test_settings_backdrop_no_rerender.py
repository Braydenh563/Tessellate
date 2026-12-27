"""Source text: the guard lives in browser script and renderDashboard cost is a measurement, so this keeps the guard from being removed. Closing Settings onto the tab it was opened over does not switch tabs (L-ui-modernisation-208).

The backdrop click walked history back to the Dashboard entry and re-ran `renderDashboard` (580 ms at 4x).
Measured now, desktop: Settings opened over the Dashboard, backdrop click, 0 renderDashboard calls and the
modal closed. The guard lives in `openHistoryEntry`; this keeps it from being removed.
"""

import re

from tests._app_js import app_js_text

SOURCE = app_js_text()


def test_a_close_onto_the_tab_underneath_skips_switch_tab():
    body = SOURCE[SOURCE.index("async function openHistoryEntry") :]
    # The guard covers every overlay now (Settings, the manual, Statistics), Settings first among them.
    assert re.search(r'const overOverlay = from\?\.tab === "settings" \|\|', body), "Settings is not an overlay the guard knows"
    guard = re.search(r'if \(overOverlay && entry\.tab === prefs\.get\("activeTab"(?:, null)?\)\) return;', body)
    assert guard, "the settings-to-underlying-tab guard is gone"
    assert guard.start() < body.index("await switchTab(entry.tab)"), "the guard must run before the tab switch"
    assert body.index("closeSettingsModal()") < guard.start(), "the modal closes before the guard returns"
