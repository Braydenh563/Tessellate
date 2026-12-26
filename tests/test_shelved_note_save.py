"""Source text: the form runs only in a browser, so this holds the two server
sentences to the pattern the form reads them by (a note binned or archived in
another window while its form is open offers to bring it back and save).
"""

import re

from tessellate.repo.content import ARCHIVED, BINNED
from tests._app_js import app_js_text


def test_both_refusals_are_offered_a_way_back():
    js = app_js_text()
    found = re.search(r"SHELVED_REFUSAL = /(.+?)/;", js)
    assert found, "the edit form no longer names the refusals it can undo"
    pattern = re.compile(found.group(1))
    assert pattern.search(BINNED.format(noun="note")).group(1) == "in the bin"
    assert pattern.search(ARCHIVED.format(noun="note")).group(1) == "archived"
    assert "Restore and save" in js and "Unarchive and save" in js
