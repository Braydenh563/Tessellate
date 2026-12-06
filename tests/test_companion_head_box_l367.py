"""The companion's head box is not re-read on a page the last act dirtied (L-ui-modernisation-367).

Profile (agent atlas-1206, 4x CPU): `nameMarkBuddyHeadAt`'s getBoundingClientRect
was 494 ms inclusive, the forced layout of a page the act had just dirtied.
"""

from tests._app_js import all_js_text


def test_head_box_is_held_while_the_page_is_dirty():
    js = all_js_text()
    body = js[js.index("function nameMarkBuddyHeadAt(") :].split("\n  }\n", 1)[0]
    assert "now - held.at < 250 && nmb.pageAt > held.at" in body
    assert body.index("return held.head") < body.index("getBoundingClientRect()")
