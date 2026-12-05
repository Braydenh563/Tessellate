"""Every AvatarKit name a carved avatars file uses is one it took from the kit.

The companion's files share `window.AvatarKit` (K): each puts its names on K
and takes the ones it calls with `const { ... } = K;`. A name used and never
taken is a ReferenceError only when that line runs: `NMB_COVERS_MAX_MS` in
avatars-travel.js (`nameMarkBuddyAloft.rest`) threw on every bar or hang
perch, and the companionmenu sweep died on it (L-general-103, 2026-12-05).
Source text: the files are closures loaded lazily, so no browser test reaches
every line; this reads the names."""

import re
from pathlib import Path

from tessellate.api.asset_strip import strip_js_comments

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
FILES = sorted(p for p in JS.glob("avatars*.js"))
_EXPORT = re.compile(r"Object\.assign\(K, \{([^}]*)\}\)")
_TAKE = re.compile(r"const \{([^}]*)\} = K;")
_DECL = re.compile(r"\b(?:function\s*\*?|const|let|var|class)\s+([A-Za-z_$][\w$]*)")


def _names(block: str) -> set[str]:
    return {n.strip().split(":")[0].strip() for n in block.split(",") if n.strip()}


def _kit() -> set[str]:
    out: set[str] = set()
    for p in FILES:
        for m in _EXPORT.finditer(strip_js_comments(p.read_text(encoding="utf-8"))):
            out |= _names(m.group(1))
    return out


def _on_window() -> set[str]:
    """Names any script puts on `window`: those resolve without a take."""
    out: set[str] = set()
    for p in JS.glob("*.js"):
        src = strip_js_comments(p.read_text(encoding="utf-8"))
        for m in re.finditer(r"Object\.assign\(window, \{([^}]*)\}\)", src):
            out |= _names(m.group(1))
        out |= set(re.findall(r"window\.([A-Za-z_$][\w$]*) =", src))
    return out


def test_every_kit_name_used_is_taken_or_declared():
    kit = _kit() - _on_window()
    assert "NMB_COVERS_MAX_MS" in kit and len(kit) > 20
    missing = []
    for p in FILES:
        src = strip_js_comments(p.read_text(encoding="utf-8"))
        have = set()
        for m in _TAKE.finditer(src):
            have |= _names(m.group(1))
        have |= set(_DECL.findall(src))
        body = _EXPORT.sub("", _TAKE.sub("", src))
        body = re.sub(r"(['\"`])(?:\\.|(?!\1).)*\1", "''", body)
        used = {n for n in kit if re.search(rf"(?<![\w$.]){re.escape(n)}(?![\w$])", body)}
        missing += [f"{p.name}: {n}" for n in sorted(used - have) if not re.search(rf"K\.{re.escape(n)}\b", src)]
    assert not missing, missing
