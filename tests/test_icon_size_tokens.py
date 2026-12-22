"""Source text: one icon size scale app-wide (L-ui-modernisation-1381).

The owner (2026-12-21) asked for icons designed the way they professionally
should be. Icons were sized by hand: 1.15em here, 0.75em and 0.85em carets,
2.4, 2.6 and 2.8rem empty-state glyphs. Every rule that sizes an icon (a
`.ph`, an `*-icon` or a caret) now takes an `--icon-*` token or a type token,
so the next icon cannot drift. The scale is four literals rather than four
tokens because the token count only falls (tests/test_style_scale.py).
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._design import design_text

ROOT = Path(__file__).resolve().parents[1]
CSS = sorted((ROOT / "frontend" / "css").glob("*.css"))
#: A caret, an icon beside text (Phosphor's optical size; `.ph` itself lands on an even pixel), a larger one, an empty state's.
ICON_SCALE = ("0.85em", "1.15em", "round(1.15em, 2px)", "1.25em", "2.6rem")

ICON_SELECTOR = re.compile(r"\.ph\b|-icon\b|caret\b|\[class\*=\"ph-\"\]")
ALLOWED = re.compile(r"var\(--text-|^1em$|^inherit$")


def _rules(text: str):
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text):
        yield text[: m.start(2)].count("\n") + 1, m.group(1).strip(), m.group(2)


def _without_not(selector: str) -> str:
    # `:not(.icon-only)` names what the rule skips, not what it sizes; it may nest `:is(...)`.
    out, depth, i = [], 0, 0
    while i < len(selector):
        if depth == 0 and selector.startswith(":not(", i):
            depth, i = 1, i + 5
            continue
        ch = selector[i]
        if depth:
            depth += {"(": 1, ")": -1}.get(ch, 0)
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def test_every_icon_size_is_a_token() -> None:
    loose = []
    for path in CSS:
        for line, selector, body in _rules(path.read_text(encoding="utf-8")):
            if not ICON_SELECTOR.search(_without_not(selector)):
                continue
            for value in re.findall(r"(?<![-\w])font-size:\s*([^;]+);", body):
                if value.strip() not in ICON_SCALE and not ALLOWED.search(value.strip()):
                    loose.append(f"{path.name}:{line} {selector.splitlines()[-1][:60]} {value.strip()}")
    assert not loose, f"an icon sized by hand; use one of {ICON_SCALE} or a --text-* token:\n  " + "\n  ".join(loose)


def test_the_scale_is_written_down() -> None:
    design = design_text()
    assert "**Icon sizes are one scale**" in design and "tests/test_icon_size_tokens.py" in design
    for value in ICON_SCALE:
        assert value in design.split("**Icon sizes are one scale**")[1][:600], value
