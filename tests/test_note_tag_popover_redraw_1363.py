"""Source text: a list redraw that detaches the "+ Tag" chip closes its popover (L-ui-modernisation-1363)."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_the_tag_popover_watches_its_opener_and_closes_when_it_is_replaced():
    """A source check: IntersectionObserver callbacks need a real layout engine; the detached-chip close was measured in a browser sweep (L-ui-modernisation-1363)."""
    js = app_js_text()
    assert "new IntersectionObserver(() => anchor.isConnected || closeNoteTagPopover({ restoreFocus: true })).observe(anchor);" in js
