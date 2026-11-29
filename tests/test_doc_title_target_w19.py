"""The document title field meets the phone's target floor (W19, sweep-1028b: 85x32 at 390
beside a 44px Edit / Read well). Measured 44 after, at 390, 700 and 819, with no sideways scroll."""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "10-responsive.css").read_text(encoding="utf-8")


def test_the_title_takes_the_target_floor_below_820():
    # The block that holds the identity rule is the 819.98px one (its first rule moved when the
    # capture strip's well joined the document dock's, so it is found by the rule, not by its neighbour).
    rule = CSS.index("#tab-documents .doc-dock-identity {")
    at = CSS.rindex("@media", 0, rule)
    assert CSS.startswith("@media (max-width: 819.98px) {", at)
    block = CSS[at : CSS.index("\n}\n", at)]
    assert re.search(r"#tab-documents \.doc-dock-identity\s*\{\s*--identity-h:\s*var\(--target-min\);", block)
