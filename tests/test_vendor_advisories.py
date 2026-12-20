"""Source text: vendored libraries are files on disk, so their version stamps are read as text (L-general-678). vendored JS version stamps against a pinned advisory list, offline.

The Python half is `.github/workflows/dependency-audit.yml`. This is the vendored half: PROVENANCE.json names each
library's version, the `VERSION.txt` beside a library must say the same, and no version may sit below a fixed_in in
`tests/vendor_advisories.json`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "frontend" / "vendor"
VERSION = re.compile(r"\d+(?:\.\d+)+")
STAMPED = {"Mammoth": "mammoth", "MathLive": "mathlive", "Mermaid": "mermaid", "perfect-freehand": "perfect-freehand"}


def _libraries() -> dict[str, str]:
    out: dict[str, str] = {}
    for row in json.loads((VENDOR / "PROVENANCE.json").read_text(encoding="utf-8")):
        out.setdefault(row["library"], row["version"])
    return out


def _tuple(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in VERSION.search(text).group(0).split("."))  # type: ignore[union-attr]


def test_no_vendored_library_sits_below_a_pinned_fix() -> None:
    libraries = _libraries()
    advisories = json.loads((ROOT / "tests" / "vendor_advisories.json").read_text(encoding="utf-8"))
    for row in advisories["advisories"]:
        assert row["library"] in libraries, f"{row['id']} names a library that is not vendored"
        assert _tuple(libraries[row["library"]]) >= _tuple(row["fixed_in"]), f"{row['library']} is below {row['fixed_in']} ({row['id']})"


def test_a_version_stamp_beside_a_library_matches_its_provenance_row() -> None:
    libraries = _libraries()
    for library, folder in STAMPED.items():
        stamp = (VENDOR / folder / "VERSION.txt").read_text(encoding="utf-8")
        assert _tuple(stamp) == _tuple(libraries[library]), f"{folder}/VERSION.txt disagrees with PROVENANCE.json"
