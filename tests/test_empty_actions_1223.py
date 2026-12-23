"""Source text: an empty state's actions and a tight dock's icons are placed by one recipe each, so a new page cannot miss it.

The owner, 2026-12-23, of Tasks' two buttons at the left under a centred sentence: "should those buttons be centered?"
"""

import re

from tests._css_paths import css_text


def _rule(css: str, selector: str) -> str:
    found = re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", css)
    assert found, f"no rule for {selector}"
    return found.group(1)


def test_an_empty_states_actions_are_centred_whatever_row_holds_them():
    css = css_text()
    assert re.search(r"\.empty-state > \.row,\n\.empty-state > \.empty-actions \{\s*justify-content: center;", css)


def test_the_icon_clusters_pull_follows_the_rows_own_gap():
    """A dock that wrote `gap` itself kept the pull made for the wide one: 0px between two icons at 390."""
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    assert "margin-left: calc(var(--space-1) - var(--dock-gap))" in css
    tight = [
        rule.group(1).strip()
        for rule in re.finditer(r"([^{};]*\.dock-actions)\s*\{([^{}]*)\}", css)
        if re.search(r"(?:^|[\s;])(?:column-)?gap:", rule.group(2)) and "var(--dock-gap)" not in rule.group(2)
    ]
    assert not tight, f"set --dock-gap, not gap: {tight}"


def test_a_model_rows_lines_are_whole_lines_in_a_wide_settings():
    """The 72ch measure on the paragraph's box let it share the name's line past about 1,000px of row."""
    rule = _rule(css_text(), ".extras-row > p")
    assert "max-inline-size: none" in rule and "100% - 72ch" in rule
