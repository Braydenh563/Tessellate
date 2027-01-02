"""Source text: which sheets a lazy bundle lists and what selectors they hold are load-order and CSS facts; the restyle they cause is a trace number (findperf.js), not something pytest can drive.

Find anything's first open restyles its own box, not the whole page.

Measured (findperf.js, 4x CPU, five fresh boots): the first open through
`revealFeature("finder")` forced a 68 ms style recalc of 1,030 elements at
`input.focus()`. The box itself is 95 elements. The rest was every element on
the page, restyled because the `reveal` bundle brought reveal-lazy.css with it,
and that sheet's one rule, `::highlight(source-quote)`, has no class, id or tag
on its right: a sheet added with such a rule invalidates every element there
is. The rule is for a quoted passage marked in a note (`markNotePassage`), so
the sheet comes with that mark, not with every reveal.

The sheets the Find door loads (the `reveal` and `search` bundles) carry no
rule keyed on every element, and the passage mark asks for its own sheet.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import FRONTEND_DIR, app_js_text

DOOR = ("reveal", "search")


def _bundle(name: str) -> list[str]:
    """A `LAZY_MODULES` bundle's file list (the first `name: [` holding paths)."""
    for match in re.finditer(r"\n\s*" + name + r": \[([^\]]*)\]", app_js_text()):
        files = re.findall(r'"(/[^"]+)"', match.group(1))
        if files:
            return files
    return []


def _split_top(text: str, seps: str) -> list[str]:
    """Split on any character in `seps` outside parentheses."""
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += ch == "("
        depth -= ch == ")"
        if depth == 0 and ch in seps:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _universal_keys(css: str) -> list[str]:
    """Selectors that name no class, id, attribute or tag anywhere (args of :is, :where, :not and :has count),
    or name only the root: a sheet adding one restyles every element on the page when it lands."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found = []
    for prelude in re.findall(r"([^{};]+)\{", css):
        prelude = prelude.strip()
        if not prelude or prelude.startswith("@") or re.fullmatch(r"(?:[\d.%\s,]|from|to)+", prelude):
            continue
        for selector in _split_top(prelude, ","):
            bare = re.sub(r"::[\w-]+(\([^)]*\))?", "", selector)
            bare = re.sub(r":(is|where|not|has)\(", "(", bare)
            bare = re.sub(r":[\w-]+(\([^)]*\))?", "", bare)
            if not re.search(r"[.#\[a-zA-Z]", bare) or re.fullmatch(r"\s*html\s*", bare):
                found.append(selector)
    return found


def _lazy_sheets() -> list[str]:
    """Every sheet the app's code loads after boot (a `LAZY_MODULES` bundle or a `lazyScript` call), not index.html's own."""
    boot = set(re.findall(r'href="/css/([^"?]+)', (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")))
    return sorted(p for p in set(re.findall(r'"(/css/[^"]+\.css)"', app_js_text())) if p.rsplit("/", 1)[-1] not in boot)


def test_no_lazy_sheet_restyles_the_whole_page():
    """The one sheet allowed such a rule is the highlight tints', loaded by the first range it paints."""
    offenders = {}
    for path in _lazy_sheets():
        if path == "/css/reveal-lazy.css":
            continue
        keys = _universal_keys((FRONTEND_DIR / path.lstrip("/")).read_text(encoding="utf-8"))
        if keys:
            offenders[path] = keys
    assert len(_lazy_sheets()) > 40
    assert not offenders, f"a lazy sheet restyles every element on the page when it lands: {offenders}"


def test_reading_find_brings_its_own_sheet():
    #: library-links.js is a `libraryList` bundle file, outside app_js_text's boot and lazy pieces.
    source = (FRONTEND_DIR / "js" / "library-links.js").read_text(encoding="utf-8")
    body = source.split('globalThis.CSS.highlights.set("reading-find"', 1)[0][-400:]
    assert 'ensureModule("highlightTints")' in body
    assert "::highlight(reading-find)" in (FRONTEND_DIR / "css" / "reveal-lazy.css").read_text(encoding="utf-8")


def test_find_door_sheets_key_no_rule_on_every_element():
    offenders = {}
    for name in DOOR:
        for path in _bundle(name):
            if path.endswith(".css"):
                keys = _universal_keys((FRONTEND_DIR / path.lstrip("/")).read_text(encoding="utf-8"))
                if keys:
                    offenders[path] = keys
    assert _bundle("reveal") and _bundle("search")
    assert not offenders, (
        "a sheet the Find door loads restyles every element on the page when it lands "
        f"(the 1,030-element recalc at the first open): {offenders}"
    )


def test_passage_mark_brings_its_own_sheet():
    files = _bundle("highlightTints")
    assert files == ["/css/reveal-lazy.css"], files
    assert "::highlight(source-quote)" in (FRONTEND_DIR / "css" / "reveal-lazy.css").read_text(encoding="utf-8")
    body = app_js_text().split("async function markNotePassage", 1)[1].split("\nfunction ", 1)[0]
    assert 'ensureModule("highlightTints")' in body
    assert body.index('ensureModule("highlightTints")') < body.index('CSS.highlights.set("source-quote"')


def test_universal_key_check_sees_the_case():
    assert _universal_keys("::highlight(x) { color: red; }") == ["::highlight(x)"]
    assert _universal_keys("* { x: y } :root { x: y } :disabled { x: y }") == ["*", ":root", ":disabled"]
    assert _universal_keys(".a > * { x: y } :is(input, a):focus-visible { x: y } :root[data-x] .b { x: y }") == []
    assert _universal_keys("#s li:is(:hover, :focus-within) .c { x: y } @media (x) { .o { x: y } }") == []
    assert Path(FRONTEND_DIR).is_dir()


def test_a_quick_find_row_keeps_the_finger_floor():
    """Source text: a one-line command row measured 36.9px at 390 under touch
    (scratchpad/ui-sweeps/touch.js ONLY=palette); --target-min is 44px there."""
    css = (Path(__file__).resolve().parents[1] / "frontend/css/search-lazy.css").read_text()
    rules = re.findall(r"(?m)^\.finder-row \{([^}]*)\}", css)
    assert any("min-height: var(--target-min)" in body for body in rules)
