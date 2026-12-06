"""Source text: the landmark and clip rules are read as text because axe needs a browser (L-ui-modernisation-376): one h1 stays in the accessibility tree and the skip links sit in a landmark."""

import re
from pathlib import Path

FRONT = Path(__file__).resolve().parents[1] / "frontend"


def test_skip_links_sit_in_a_named_landmark():
    html = (FRONT / "index.html").read_text(encoding="utf-8")
    nav = re.search(r'<nav class="skip-links" aria-label="Skip links">(.*?)</nav>', html, flags=re.S)
    assert nav and 'id="skip-link"' in nav.group(1) and 'id="skip-to-list"' in nav.group(1)


def test_the_wordmark_h1_is_clipped_never_display_none():
    for name in ("00-tokens-shell.css", "07-whiteboard-misc.css", "10-responsive.css"):
        css = re.sub(r"/\*.*?\*/", "", (FRONT / "css" / name).read_text(encoding="utf-8"), flags=re.S)
        for body in re.findall(r"header#top-bar (?:> )?h1 \{([^}]*)\}", css):
            assert "display: none" not in body, name
