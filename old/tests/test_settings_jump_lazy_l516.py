"""Source text: which script tags and media queries load the Settings jump list is frontend wiring pytest cannot run, so the test holds it.

L-general-516: phone-settings-jump.js loaded at every boot; its select is shown below 820 px only, so it is a lazy bundle.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def test_the_jump_list_is_not_a_boot_script_and_loads_where_its_select_shows():
    assert "phone-settings-jump.js" not in (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'phoneSettingsJump: ["/js/phone-settings-jump.js"]' in (ROOT / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    shell = (ROOT / "js" / "phone-shell.js").read_text(encoding="utf-8")
    assert 'matchMedia("(max-width: 819.98px)")' in shell and 'ensureModule("phoneSettingsJump")' in shell
    css = (ROOT / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "@media (max-width: 819.98px) {\n  /* Beside the search field" in css, "the select's own breakpoint moved: move the loader's"


def test_boot_callers_reach_the_echo_through_window():
    #: settings.js alone since the sidebar's section index, the other caller, was removed (2026-12-22).
    text = (ROOT / "js" / "settings.js").read_text(encoding="utf-8")
    assert "window.echoSettingsPaneTitle?.(jump)" in text and "\n      echoSettingsPaneTitle(jump)" not in text
