"""Source text: one viewer at a time and the warm on hover live in browser scripts; measured in Chromium (three presses left one viewer, the X closed it). The owner, 2026-12-13: a picture in a note took a while to open the first time, repeat presses each opened a
viewer over the last (the scrim darker each time) and the X closed only the top one. One viewer at a time, and
the viewer's files are fetched while the pointer is on its way to a picture."""
from tests._app_js import frontend_text


def test_a_new_viewer_replaces_the_open_one():
    js = frontend_text("js/lightbox-view.js")
    #: The guard moved into LightboxParts.claim, which openLightbox calls first (its size seed).
    claim = js[js.index("LightboxParts.claim = ") :][:300]
    assert "LightboxParts.open?.overlay?.isConnected" in claim and "LightboxParts.open.close?.(true)" in claim
    assert claim.index("close?.(true)") < claim.index("LightboxParts.open = lb")
    body = js[js.index("function openLightbox(") :][:200]
    assert "const lb = LightboxParts.claim({});" in body


def test_the_viewer_is_warmed_from_a_picture():
    js = frontend_text("js/lazy-entries.js")
    line = next(row for row in js.splitlines() if '"lightbox");' in row and "warmOnFirst" in row)
    for sel in (".attachment-thumb", ".entry-inline-image", ".dash-list-thumb"):
        assert sel in line
