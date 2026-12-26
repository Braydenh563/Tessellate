"""Source text: which sheets block the first frame is a fact about index.html and how the JS appends stylesheets, and pytest has no browser to time it.

L-general-60: the first frame waits only for the boot splash's CSS.

FCP median was 400 ms with every sheet in <head> and 208 ms with none: the
2.5 MB of shell CSS blocked the splash. 00-tokens-shell.css styles the splash,
so it alone (with the icon font) stays in <head>; 01 to 10 (08 is gone) sit at the end of
<body>, where a sheet blocks only what follows it, and every boot script
follows them, so no script runs before the CSS it measures against.
"""

import re
from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
SHELL = [
    "01-forms-settings",
    "02-chat-graph",
    "motion-still",
    "03-dashboard-widgets",
    "04-chat-dock-appearance",
    "05-sidebars-themes",
    "06-timeline-dialogs",
    "07-whiteboard-misc",
    # 08-consistency was dissolved into the component sheets (UI plan 13b, decision 18): the
    # order of the rest is what this test holds, and 08 no longer exists to put in it.
    "09-editor",
    "10-responsive",
]
LINK = re.compile(r'<link rel="stylesheet" href="/(?:css|vendor)/([\w/.-]+?)(?:\.css|/style\.css)')


def _links(html):
    return LINK.findall(re.sub(r"<!--.*?-->", "", html, flags=re.S))


def test_head_blocks_only_on_the_splash_sheet():
    head = INDEX.split("</head>", 1)[0]
    assert _links(head) == ["phosphor", "00-tokens-shell"]


def test_shell_sheets_keep_their_order_just_above_the_boot_scripts():
    body = INDEX.split("<body>", 1)[1]
    first_script = body.index('<script src="/js/settings-body.js')
    assert _links(body[:first_script]) == SHELL
    assert _links(body[first_script:]) == []


def test_the_splash_is_styled_by_the_head_sheet():
    css = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert re.search(r"\.boot-splash\s*\{", css)


def test_lazy_sheets_land_after_the_shell_sheets():
    assert 'document[css ? "body" : "head"].appendChild(el)' in app_js_text()


def test_motion_sheet_media_is_set_once_it_exists():
    body_js = (ROOT / "frontend" / "js" / "settings-body.js").read_text(encoding="utf-8")
    assert body_js.rstrip().endswith('if (typeof MOTION === "object") MOTION.apply();')
