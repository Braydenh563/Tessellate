"""Source text: how much a press restyles is measured in a browser; what a test here can hold is the three causes staying out.

The first press on the Chat tab restyles Chat, not the app (L-general-8150).

At 4x CPU the press was one task of 177 to 196 ms, and 384 elements were styled in it for a page of 83: 226 because the
back-to-top button was pulled out from among the body's children into Chat, which never shows it; 213 because the page
being left was held in place by custom properties its children inherit; 160 for the face in the persona button.
"""

import re

from tests._app_js import app_js_text
from tests._css_paths import css_text


def _function(js: str, opening: str, closing: str = "\n}") -> str:
    start = js.index(opening)
    return js[start : js.index(closing, start)]


def test_the_back_to_top_button_is_not_moved_into_a_page_that_never_shows_it():
    js = app_js_text()
    assert 'NO_SCROLL_TOP_TABS = new Set(["graph", "chat"])' in js
    moves = re.findall(r"^.*(?:append|appendChild|prepend)\(.*$", js, re.MULTILINE)
    assert not [line for line in moves if "scroll-top" in line and "chat" in line]
    assert "chatTabNode" not in js
    assert ".chat-dock .scroll-top" not in css_text(), "its place in the chat box goes with the move"


def test_what_holds_a_page_in_place_is_not_handed_down_to_everything_on_it():
    js, css = app_js_text(), css_text()
    sides = re.search(r"for \(const side of \[([^\]]*)\]\) page\.style\.setProperty\(`--stay-", js).group(1)
    names = {f"--stay-{side}" for side in re.findall(r'"(\w+)"', sides)} | set(re.findall(r'setProperty\("(--stay-[\w-]+)"', js))
    assert len(names) == 5
    for name in names:
        assert re.search(rf"@property {name} \{{[^}}]*inherits: false;", css), name


def test_the_page_left_is_measured_before_the_press_writes():
    press = _function(app_js_text(), "async function switchTab(name)")
    assert press.index("pageArrives($(`tab-${name}`)") < press.index("recordTabVisit(name")


def test_the_persona_buttons_face_waits_for_chats_first_page():
    pill = _function(app_js_text(), "personaOptions.pill = function", "\n};")
    assert 'revealTab.onFirst("chat", () => pageArrives.after(face))' in pill
    assert 'if (revealTab.firsts.get("chat") === true) fillPersonaMark(' in pill, "a button built again on a page seen before has it at once"
