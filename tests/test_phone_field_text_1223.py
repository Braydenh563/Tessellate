"""On a phone, typed text grows with 200% text and stays at 16px at least (L-ui-modernisation-3041)."""

import re

from tests._css_paths import css_glob_text


def test_phone_fields_are_not_a_flat_16px():
    rule = re.search(r"textarea,\s*input,\s*select\s*\{([^}]*)\}", css_glob_text())
    assert rule and re.search(r"font-size:\s*max\(16px,\s*var\(--text-body\)\)", rule.group(1))
