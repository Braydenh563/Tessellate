"""Source text: the files are closures loaded lazily, so no browser test reaches
every line; this reads the names.

Every AvatarKit name a carved avatars file uses is one it took from the kit.

The companion's files share `window.AvatarKit` (K): each puts its names on K
and takes the ones it calls with `const { ... } = K;`. A name used and never
taken is a ReferenceError only when that line runs: `NMB_COVERS_MAX_MS` in
avatars-travel.js (`nameMarkBuddyAloft.rest`) threw on every bar or hang
perch, and the companionmenu sweep died on it (L-general-103, 2026-12-05).
"""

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
        body = re.sub(r"(['\"`])(?:\\.|(?!\1)[^\\\n])*\1", "''", body)
        used = {n for n in kit if re.search(rf"(?<![\w$.]){re.escape(n)}(?![\w$])", body)}
        missing += [f"{p.name}: {n}" for n in sorted(used - have) if not re.search(rf"K\.{re.escape(n)}\b", src)]
    assert not missing, missing


def test_no_file_writes_into_an_nmb_hook_at_load():
    """`nmb.measure.obstacles = ...` at avatars-world.js's foot ran before
    avatars-shape.js (later in the characters bundle) made `nmb.measure`, so
    the TypeError stopped the foot and `nameMarkBuddyTab` never reached
    `window`: the companion's menu threw on every open (companionmenu sweep,
    70 failures, 2026-12-05). A load-time write merges into the hook instead."""
    bad = []
    for p in FILES:
        for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            if re.match(r"^  nmb\.\w+\.\w+ = ", line):
                bad.append(f"{p.name}:{n}")
    assert not bad, bad


def test_the_companion_face_takes_the_pointer_back():
    """`#nm-buddy` is `pointer-events: none`; a merge dropped the face's own
    base rule, so the face inherited none and the companion could not be
    clicked, dragged or right-clicked in float and hang poses (companionmenu
    sweep FAIL 36 and 37, 2026-12-05)."""
    css = (JS.parent / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    m = re.search(r"\n#nm-buddy \.nm-buddy-face \{([^}]*)\}", css)
    assert m and "pointer-events: auto" in m.group(1)


def test_the_companion_takes_no_pointer_over_a_tour_or_a_tab_it_is_still_settling_on():
    """With the face's pointer back, a resting companion answered every tap over
    a control it sat on: the tour's cover check dropped the ringed step ("4 cards
    walked of 5") and its hit test named `nm-buddy` at "Save it"; and after a tab
    switch at 390 the hang covered Ask, Capture and Agent mode for 1.2 to 4 s
    (deepflows SHARD 6: note, private, link, picker, find). Measured: the
    companion at 314,714 (64x92) over More actions 312,712 and New note 267,729."""
    css = (JS.parent / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    # The doubled id outranks every one-id rule that turns hits back on, without `!important` (test_style_scale).
    m = re.search(r"\n:root\[data-touring\] #nm-buddy#nm-buddy,([^{]*)\{([^}]*)\}", css)
    assert m and m.group(2).strip() == "pointer-events: none;"
    for sel in ("#nm-buddy#nm-buddy[data-nmb-hush] .nm-buddy-face::after", ":root[data-touring] #nm-buddy#nm-buddy .nm-buddy-face::after"):
        assert sel in m.group(0)
    tour = (JS / "tour.js").read_text(encoding="utf-8")
    assert tour.count('toggleAttribute("data-touring"') == 2  # on in openTour, off in tourClose
    views = strip_js_comments((JS / "avatars-views.js").read_text(encoding="utf-8"))
    assert 'setAttribute("data-nmb-hush"' in views and 'removeAttribute("data-nmb-hush")' in views
    assert "if (!nmb.pinned) nameMarkBuddyHush(buddy);" in views
