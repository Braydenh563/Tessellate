"""Source text: the documents lock is a text file, read here for its soupsieve pin. Dependabot,
2026-12-13: soupsieve before 4.0 has three denial-of-service advisories (GHSA-mmhr-3c5m-f64f,
GHSA-6655-6qjp-jx7x, GHSA-7g44-g9rc-x53w). The fixed releases need Python 3.11.5 or later, so the
lock pins 4.1.5 there and nothing below it: on 3.11.0 to 3.11.4 Beautiful Soup runs without
soupsieve (it imports it only for `select()`), rather than with a vulnerable one."""

from __future__ import annotations

import re
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "requirements" / "extras" / "documents.txt"


def test_the_documents_lock_pins_no_vulnerable_soupsieve() -> None:
    pins = re.findall(r"^soupsieve==([\d.]+)", LOCK.read_text(encoding="utf-8"), re.M)
    assert pins == ["4.1.5"], pins
