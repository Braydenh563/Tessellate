"""Source text: a boot-time layout size is a timing trace, too noisy to assert;
the cause is one call. startApp must not build a lazy surface in the first layout.

`$()` builds the surface that owns an id; `startApp` only peeks at the
draft box, so a `$("entry-content")` there built the Notes page (729
elements) and Chat with it, the boot's biggest layout (L-world-class-1030).
"""
import re

from tests._app_js import app_js_text


def test_start_app_peeks_without_building_the_notes_page():
    body = re.search(r"function startApp\(\) \{(.*?)\n\}", app_js_text(), re.S).group(1)
    head = body[: body.index("held = \"\"")]
    assert '$("entry-content")' not in head
    assert 'document.getElementById("entry-content")' in head
