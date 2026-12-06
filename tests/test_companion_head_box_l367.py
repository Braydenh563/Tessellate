"""The companion's head box is not re-read on a page the last act dirtied (L-ui-modernisation-367).

Profile (agent atlas-1206, 4x CPU): `nameMarkBuddyHeadAt`'s getBoundingClientRect
was 494 ms inclusive, the forced layout of a page the act had just dirtied.
"""

from tests._app_js import all_js_text


def test_head_box_is_never_read_in_the_event_path():
    # The hold on a dirtied page (250 ms) still read in the event once it lapsed; the read now happens only in the
    # layout hook, after the frame's layout, and the event answers from the held box.
    js = all_js_text()
    body = js[js.index("function nameMarkBuddyHeadAt(") :].split("\n  }\n", 1)[0]
    hook = body.index("nmb.afterLayout(function nameMarkBuddyHeadRead()")
    assert body.index("getBoundingClientRect()") > hook, "the box is read only inside the hook"
    assert "performance.now() - held.at >= 250" in body
    assert "if (held) return held.head;" in body
