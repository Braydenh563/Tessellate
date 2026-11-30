"""Write frontend/vendor/PROVENANCE.json: every vendored file with its sha256 and
size, grouped by the library that docs/THIRD_PARTY.md credits (version, upstream
URL, licence, notice file). `tests/test_vendor_provenance.py` recomputes the
hashes, so a vendored file edited or added without re-running this fails there.

    python scripts/vendor_provenance.py
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "frontend" / "vendor"
OUT = VENDOR / "PROVENANCE.json"
SECTION = "## Browser (`frontend/vendor/`)"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def libraries() -> list[dict]:
    text = (ROOT / "docs" / "THIRD_PARTY.md").read_text(encoding="utf-8")
    block = text.split(SECTION, 1)[1].split("\n## ", 1)[0]
    libs = []
    for line in block.splitlines():
        if not line.startswith("| ") or line.startswith("| ---") or line.startswith("| Library"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        name, files, version, licence, source = cells[:5]
        roots = re.findall(r"`([^`]+)`", files)
        notice = re.findall(r"`([^`]*(?:LICENSE|LICENCE)[^`]*)`", licence)
        libs.append(
            {
                "library": name,
                "roots": [r.rstrip("/") for r in roots if (VENDOR / r.rstrip("/")).exists()],
                "version": version,
                "upstream": source,
                "licence": re.sub(r"\s*\(`[^`]*`\)", "", licence).strip(),
                "notice": notice,
            }
        )
    return libs


def build() -> dict:
    owner: dict[str, dict] = {}
    for lib in libraries():
        for root in [*lib["roots"], *lib["notice"]]:
            owner[root] = lib
    files = {}
    for path in sorted(p for p in VENDOR.rglob("*") if p.is_file() and p != OUT):
        rel = path.relative_to(VENDOR).as_posix()
        top = rel.split("/", 1)[0]
        lib = owner.get(top) or owner.get(rel)
        files[rel] = {
            "library": lib["library"] if lib else None,
            "sha256": sha256(path),
            "size": path.stat().st_size,
        }
    libs = [{k: v for k, v in lib.items() if k != "roots"} for lib in libraries()]
    return {"libraries": libs, "files": files}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
