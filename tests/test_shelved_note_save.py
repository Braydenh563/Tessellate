"""Source text: the form runs only in a browser, so this holds the server's
sentence to the pattern the form reads it by (a note binned in another window
while its form is open offers to restore it and save).
"""

import re

from tessellate.repo.content import BINNED
from tests._app_js import app_js_text


def test_the_binned_refusal_is_offered_a_way_back():
    js = app_js_text()
    found = re.search(r"BINNED_REFUSAL = /(.+?)/;", js)
    assert found, "the edit form no longer names the refusal it can undo"
    assert re.search(found.group(1), BINNED.format(noun="note"))
    assert '"Restore and save"' in js


def test_every_binned_refusal_toast_leads_to_the_bin():
    js = app_js_text()
    found = re.search(r"/( is in the bin[^/]+)/\.test\(message\)\) return toastAction\(message, GO_TO_BIN", js)
    assert found
    for noun in ("note", "board", "document", "file"):
        assert re.search(found.group(1), BINNED.format(noun=noun))
