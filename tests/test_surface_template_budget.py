"""Source text: the rule is about the text of index.html, so the check reads that text.

The inert `text/x-surface` templates in index.html are bounded (L-general-159).

They are 80+ percent of the page's bytes and parsed as text on every load, yet the boot caps
(`BOOT_JS_CAP`, `BOOT_CSS_CAP`, `BOOT_ELEMENTS_CAP`) never saw them, so the Library template could grow
unseen. Caps are the sizes measured 2026-12-06; they only go down. Move markup into a fetched surface
(`data-src`, as Settings is) rather than raise one.
"""

from __future__ import annotations

import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_bytes().decode("utf-8")  # bytes: conftest rewrites read_text
TEMPLATES = {
    name: len(body.encode("utf-8"))
    for name, body in re.findall(r'<script[^>]*type="text/x-surface"[^>]*data-surface="([^"]+)"[^>]*>(.*?)</script>', HTML, re.S)
}
TOTAL_CAP = 744_814
LIBRARY_CAP = 299_381
PER_SURFACE_CAP = 100_625  # the largest after the Library, Notes


def test_template_bytes_in_total_stay_under_the_cap():
    assert sum(TEMPLATES.values()) <= TOTAL_CAP, sum(TEMPLATES.values())


def test_the_library_template_stays_under_its_cap():
    assert TEMPLATES["library"] <= LIBRARY_CAP, TEMPLATES["library"]


def test_no_other_surface_template_passes_notes():
    over = {n: b for n, b in TEMPLATES.items() if n != "library" and b > PER_SURFACE_CAP}
    assert not over, over
