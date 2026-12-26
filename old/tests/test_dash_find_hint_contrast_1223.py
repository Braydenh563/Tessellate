"""L-general-5400: the Ctrl+P hint in the dashboard's search box read 4.35 to 1
in the light theme (muted on the box's inset). Measured after: 6 to 1."""

from __future__ import annotations

import re

from tests._css_paths import css_glob_text


def test_the_hint_takes_the_boxs_ink_which_is_stronger_than_muted():
    css = css_glob_text()
    box = re.search(r"\.dock > \* > button\.ghost\.dash-find \{[^}]*\}", css).group(0)
    assert "color: color-mix(in srgb, var(--muted) 80%, var(--ink));" in box
    assert "color: inherit;" in re.search(r"\n\.dash-find-keys \{[^}]*\}", css).group(0)
