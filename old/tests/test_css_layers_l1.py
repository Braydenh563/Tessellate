"""L-ui-modernisation-1, first seam: the cascade layers are declared first in
the first stylesheet, and the pure custom-property `:root` blocks of
00-tokens-shell.css sit in `@layer tokens`.

Measured before landing (scratchpad cs-dump.js, 36,000 elements across the
boot, Library, Notes, Chat, Graph, Timeline, Reminders, Dashboard and the
palette, 53 computed properties each, light and dark): wrapping all of 00 in
the layer changed 2,445 elements (shell rules with high specificity lost to
later unlayered rules); wrapping only the 18 token-only blocks changed none
beyond the 44 to 70 that moved between two runs of the unchanged build
(animation frames, toast and popup geometry). So the rest of the shell stays
unlayered until its rules are sorted by job (LEDGER)."""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR

TOKENS = (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8")


def test_the_layer_order_is_declared_first():
    assert TOKENS.startswith("@layer tokens, base, components, surfaces, overrides;\n")
    for path in CSS_DIR.glob("*.css"):
        if path.name != "00-tokens-shell.css":
            assert "@layer tokens, base" not in path.read_text(encoding="utf-8"), path.name


def _root_token_blocks(text: str):
    """Each `:root...` rule whose body is only custom properties, with the
    @layer names it sits in (a brace walk: a regex cannot tell a closing
    `}` of a rule from the close of its layer)."""
    stack: list[str] = []
    for m in re.finditer(r"([^{};]*)\{|\}", text):
        if m.group(0) == "}":
            if stack:
                stack.pop()
            continue
        sel = m.group(1).strip()
        layer = re.fullmatch(r"@layer\s+([\w.-]+)", sel)
        if layer:
            stack.append(layer.group(1))
            continue
        body = text[m.end():text.index("}", m.end())]
        if sel.startswith(":root") and re.fullmatch(r"\s*(--[^;}]*;\s*)+", body):
            yield sel, list(stack)
        stack.append("")


def test_the_root_token_blocks_are_in_the_tokens_layer():
    text = re.sub(r"/\*.*?\*/", "", TOKENS, flags=re.S)
    blocks = list(_root_token_blocks(text))
    #: 18 token-only blocks were moved into the layer when it landed; none since left it.
    assert len([b for b in blocks if b[1][:1] == ["tokens"]]) >= 18, blocks
    #: A bare top-level token-only `:root` block would win over the layered ones (one
    #: inside an @media is an override meant to win, as the narrow-width gutters are).
    bare = [sel for sel, layers in blocks if not layers]
    assert not bare, bare


def test_no_layer_block_opens_inside_a_layer_of_the_same_name():
    """`@layer tokens {` inside `@layer tokens {` is the sub-layer
    `tokens.tokens`, which loses to the outer layer whatever the specificity:
    the in-app dark palette (`:root[data-mode="dark"]`) sat in one and every
    dark token stayed light on a light-scheme OS (`--warn` #8a5003 on the dark
    card, 2.39:1; shell audit 2026-12-06, L-ui-modernisation-339)."""
    for path in CSS_DIR.glob("*.css"):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        stack: list[str] = []
        for m in re.finditer(r"@layer\s+([\w.-]+)\s*\{|\{|\}", text):
            if m.group(0) == "}":
                if stack:
                    stack.pop()
                continue
            name = m.group(1) or ""
            assert not (name and name in stack), f"{path.name}: @layer {name} nested in itself at offset {m.start()}"
            stack.append(name)
