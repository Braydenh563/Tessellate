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


def test_the_root_token_blocks_are_in_the_tokens_layer():
    text = re.sub(r"/\*.*?\*/", "", TOKENS, flags=re.S)
    wrapped = len(re.findall(r"@layer tokens \{\n:root", text))
    assert wrapped >= 18, wrapped
    #: A bare token-only `:root` block outside the layer would win over the layered ones.
    bare = re.findall(r"\n(:root[^{]*)\{\s*(--[^;}]*;\s*)+\}", re.sub(r"@layer tokens \{.*?\n\}", "", text, flags=re.S))
    assert not bare, bare
