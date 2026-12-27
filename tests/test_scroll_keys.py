"""The reading keys scroll the page that was just opened, and Settings
scrolls without redrawing two window-sized blurs (INBOX 426 u).

The owner: "keeps scroll jumping me between sections", "scrolling up and down
on the settings page is slow and laggy", "a lot of pages keep auto scrolling
or jumping". Measured (`scratchpad/ui-sweeps/keyscroll.js`): a Settings
section picked with the pointer left the focus on the nav, whose arrow keys
walk the sections, so three ArrowDowns from Appearance landed on Import &
export with the pane never moved; a tab picked with the pointer left the
focus on the tab strip, where ArrowDown and PageDown did nothing and Home and
End switched tabs. And with glass on, wheeling Settings drew 83 to 100ms
frames against 16.7 with its two blur passes gone
(`scratchpad/ui-sweeps/keyscroll.js` MODE=wheel).

These hold the shapes; the sweeps measure them.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"


def _css() -> str:
    return "".join(
        re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S)
        for p in sorted((FRONTEND / "css").glob("*.css"))
    )


def test_a_pointer_picked_settings_section_hands_the_keys_to_the_pane() -> None:
    settings = (FRONTEND / "js" / "settings.js").read_text(encoding="utf-8")
    tools = (FRONTEND / "js" / "settings-pane-tools.js").read_text(encoding="utf-8")  # the focus helpers moved out of settings.js
    heading = settings.index("if (!settingsNavWalking && event.detail === 0)")
    wiring = tools[tools.index("function focusSettingsPane") :][:900] + settings[settings.rindex("for (const button", 0, heading) : settings.index("\n}\n", heading)]
    assert "focus({ preventScroll: true })" in wiring
    #: INBOX 444: Enter or Space lands on the section's heading (named to a
    #: screen reader); with no heading it falls back to the pane. INBOX 467
    #: (the owner, later): a pointer click keeps the focus in the list so the
    #: arrows walk the sections, and Page Up/Down read the pane from there.
    assert "if (!settingsNavWalking && event.detail === 0) focusSettingsHeading(name);" in wiring
    assert 'event.key === "PageDown" || event.key === "PageUp"' in settings
    assert "if (!head) return focusSettingsPane();" in wiring
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert '<div class="modal-content" tabindex="-1">' in html


def test_a_pointer_picked_tab_hands_the_keys_to_its_page() -> None:
    app = app_js_text()
    assert "if (event.detail > 0) focusTabPage(button);" in app
    body = app[app.index("function focusTabPage"):]
    body = body[: body.index("\n}\n")]
    # Only when the switch left the focus on the button: a tab that focuses
    # its own field on arrival keeps it.
    assert "if (document.activeElement !== button) return;" in body
    assert "focus({ preventScroll: true })" in body


def test_settings_draws_no_blur_behind_its_scrolling_pane() -> None:
    css = _css()
    blocks = re.findall(r"#settings-modal\.modal-overlay\s*\{([^}]*)\}", css)
    assert any(re.search(r"(?<!-)backdrop-filter:\s*none", b) for b in blocks), "the overlay"
    #: The card blurs only under glass on (L-ui-modernisation-461, 462: a fixed 12px blur behind the slider's
    #: ground); glass off and Performance mode strip it (the glass-off list below).
    assert 'data-glass="off"] #settings-modal,' in css
    glass_on = re.search(r"data-glass=\"off\"\]\)[^{]*#settings-modal:not\(\.peeking\) > \.modal-card::before,[^{]*\{[^}]*backdrop-filter: var\(--glass-filter-float\)", css)
    assert glass_on, "the card's blur is the glass-on rule alone"
    card = re.search(r"#settings-modal > \.modal-card\s*\{([^}]*)\}", css).group(1)
    assert "var(--modal-bg-opaque)" in card
