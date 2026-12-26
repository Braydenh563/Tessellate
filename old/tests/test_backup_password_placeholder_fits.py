"""Source text: a placeholder or label fits only as rendered in a browser (the sweeps); this pins the markup and CSS that give it.

The backup password's placeholder fits its field (qa1005-polish.js `placeholders`).

At 1440 the field is the 15rem floor (240px); Chromium keeps 28px of a password field for its own
decoration, so the text has 186px, and "Optional, 8 or more characters" needs 196 (10px cut off). At the
13.6px Settings field size the words run about 6.5px a character, so the placeholder stays under 27."""

import re
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_backup_password_placeholder_fits_the_floor_field():
    """Source text: the placeholder's length is the input; whether it fits the 44px floor field is measured by the qa1005-polish sweep."""
    field = re.search(r'<input id="export-backup-password"[^>]*?placeholder="([^"]*)"', HTML)
    assert field, "the backup password field lost its placeholder"
    assert len(field.group(1)) < 27, field.group(1)
    assert "8" in field.group(1), "the placeholder is where the 8-character minimum is said"
