"""The document dock's Edit/Read pair stays one line (L-general-10304).

Source text: the wrap needs a 390px browser to show, and the rule is the fix.
"""

from __future__ import annotations

import re

from tests._css_paths import css_text


def test_the_view_pair_never_wraps_and_the_model_pill_gives_way():
    css = css_text()
    assert re.search(r"\.doc-dock \.seg \{[^}]*flex-wrap: nowrap;", css)
    assert re.search(r"#doc-ai-model-pill \{\s*min-width: 0;", css)
