"""L445: an unbroken string in a note row's gist wraps instead of widening the row.

Reads source text because the wrap is a CSS rule that only a browser layout resolves.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/01-forms-settings.css").read_text()


def test_entry_gist_wraps_anywhere():
    m = re.search(r"\n\.entry-gist \{([^}]*)\}", CSS)
    assert m and "overflow-wrap: anywhere" in m.group(1)
