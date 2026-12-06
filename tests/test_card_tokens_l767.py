"""L767 (owner 2026-11-12): Library cards and the Notes card view share one fill, border and corner."""

import re

from tests._css_paths import css_text

SHARED = ("var(--card)", "var(--glass-border)", "var(--radius-lg)")


def test_both_cards_read_the_same_three_variables():
    css = css_text()
    lib = re.search(r"\n\.library-card \{\n(?:[^}\n]*\n)*?  padding: var\(--space-6\);(.*?)\n\}", css, re.S).group(1)
    notes = css[css.index(":where(#entry-list):not(.is-rows) li:not(:has(textarea)) {") :]
    notes = notes[: notes.index("}")]
    for variable in SHARED:
        assert variable in lib, variable
        assert variable in notes, variable
