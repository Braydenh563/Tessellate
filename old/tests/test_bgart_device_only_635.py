"""Source text: the switch's hint is HTML copy, and the rule is that it says the choice is per device (L-general-635)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_background_switch_says_it_is_for_this_device_only():
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert "Appears behind every tab, on this device only." in html
    assert 'bgArt: onOff' in (ROOT / "frontend" / "js" / "settings-looks.js").read_text(encoding="utf-8")
