"""Source text: Settings is markup, so the your-data line and its two links are read from the page source (L-general-702). Settings, Privacy opens with one your-data line that links Export and the wipe."""

from __future__ import annotations

import re
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")


def test_the_privacy_pane_links_export_and_clear_and_both_targets_exist():
    line = re.search(r'<p[^>]*id="privacy-your-data".*?</p>', HTML, re.S)
    assert line, "the your-data line is gone"
    targets = re.findall(r'data-goto-section="data" data-goto-target="([^"]+)"', line.group(0))
    assert targets == ["export-json", "clear-box"]
    for target in targets:
        assert f'id="{target}"' in HTML, target
    assert "!" not in line.group(0) and "\u2014" not in line.group(0)
