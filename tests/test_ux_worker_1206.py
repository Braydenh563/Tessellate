"""Source text: UX audit rows 2026-12-06 (L-ui-modernisation-369 to 383), held in frontend text pytest cannot run."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))


def js(name):
    return (JS / name).read_text(encoding="utf-8")


def test_373_escape_before_the_palette_loads_closes_it():
    assert "window.closePalette ||=" in js("settings-wiring.js")
    assert "early?.cancelled" in js("app-palette.js")


def test_374_escape_dismisses_the_ai_status_popup_while_focused():
    assert 'classList.add("dismissed")' in js("wiring.js")
    assert ".ai-status-wrap.dismissed .ai-status-popup" in CSS
