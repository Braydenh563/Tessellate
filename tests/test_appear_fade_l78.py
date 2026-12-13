"""Source text: a size, clip or fade is measured only in a running browser (the sweeps); this pins the CSS rule that gives it.

L-general-78: what a toggle reveals fades in over --ui-fast (opacity only), as the motion sweep found it."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "10-responsive.css").read_text(encoding="utf-8")
FADED = [".dock-arrange", "#notes-rail", "#category-list", ".legend-toggle.legend-off", ".graph-pane", ".doc-back-label", ".doc-ai-label"]


def test_revealed_elements_fade_in_by_opacity_alone() -> None:
    """Source text: which selectors share the fade is a stylesheet fact; the motionflag sweep (scratchpad/ui-sweeps) measures the fade in a browser."""
    tail = CSS[CSS.index("L-general-78") :]
    block = tail[tail.index("*/") + 2 : tail.index("{")]
    assert "animation: ui-fade var(--ui-fast) var(--ease-out);" in tail[tail.index("{") :], "opacity-only fade"
    sels = [x.strip() for x in block.split(",")]
    for want in FADED:
        assert want in sels, f"{want} should fade in"


SETTINGS = [
    "#settings-modal .settings-reset-section", "#settings-modal .setting-hint-row", "#settings-modal .prefs-save-row",
    "#settings-modal details[open]::details-content", "#settings-modal .status:not(:empty)", "#learned-check-result",
    "#learned-run-note:not(:empty)", "#learned-list:not(:empty)", "#prefs-unsaved:not(.hidden)", "#template-cancel", ".task-log-lines", ".log-error-badge", ".dash-wordmark",
]


def test_what_a_press_in_settings_reveals_fades_in() -> None:
    """Source text: which selectors share the fade is a stylesheet fact; the appear sweep (scratchpad/ui-sweeps) measures the fade in a browser."""
    tail = CSS[CSS.index("Settings, the same fade (L-general-78") :]
    block = tail[tail.index("*/") + 2 : tail.index("{")]
    assert tail[tail.index("{") : tail.index("}")].strip() == "{\n  animation: ui-fade var(--ui-fast) var(--ease-out);"
    sels = [x.strip() for x in block.split(",")]
    assert sels == SETTINGS, sels
