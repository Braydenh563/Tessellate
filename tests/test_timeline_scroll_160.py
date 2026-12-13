"""Source text: the feed's paging is wiring in a browser script (a sentinel observer); pytest has no page to scroll.

L-general-160: the feed asks for its next page from a sentinel, not by reading the scroll box each frame."""
from pathlib import Path

from tests._app_js import frontend_text


def test_next_page_comes_from_a_sentinel_not_a_scroll_read():
    init = frontend_text("timeline-scrubber.js").split('onSurface("timeline"', 1)[1].split("The popover is wired once", 1)[0]
    assert "IntersectionObserver" in init and 'rootMargin: "0px 0px 600px 0px"' in init
    assert "scrollHeight" not in init and '"scroll"' not in init
    page = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text()
    assert 'id="timeline-more"' in page
