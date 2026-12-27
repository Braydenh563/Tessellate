"""Source text: the recolour on a tab switch is measured in a browser (Graph #d3460f, back to #2f5bd3 on Notes); this pins the wiring (L-ui-modernisation-508)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def _t(rel):
    return (ROOT / rel).read_text(encoding="utf-8")

def test_the_open_tab_accent_wins_and_is_contrast_safe():
    js = _t("js/settings.js")
    assert 'prefs.json("accent-tabs", {})' in js
    assert "[own, prefs.get(\"accent-custom\", null)].find((v) => v && hexRgb(v))" in js  # a tab's own first, and only a real colour

def test_a_tab_switch_reapplies_it_and_a_reset_clears_it():
    assert 'if (prefs.has("accent-tabs")) applyEffectiveAccent();' in _t("js/navigation-tabs.js")
    assert '"accent-tabs"' in _t("js/settings-appearance.js") and '"accent-tabs"' in _t("js/ai-tools.js")

def test_the_control_and_its_guide_line_exist():
    assert 'id="accent-tabs"' in _t("surfaces/settings.html")
    assert "Accent per tab" in (Path(__file__).resolve().parents[1] / "src/tessellate/ai/help_topics_more.py").read_text(encoding="utf-8")
