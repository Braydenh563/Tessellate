"""Source text: the page code under test (script or stylesheet) runs only in a browser and there is no DOM here, so this asserts on its source.

The go ends its act without the ease (L-chat-1642): `nameMarkBuddyGo` has just written the limbs, travel and
lean, so the hand-over's `getAnimations` and `getComputedStyle` reads forced a restyle of the rig inside the shared
observer (3 of 77ms at 4x on a tab switch with a poof running)."""

import re

from tests._app_js import frontend_text


def test_the_go_raises_the_flag_around_the_act_it_ends():
    go = frontend_text("avatars-go.js")
    assert re.search(r"nmb\.goWrote = true;\s*try \{\s*nameMarkBuddyAct\(\"\"\);\s*\} finally \{\s*nmb\.goWrote = false;", go)
    body = go[go.index("function nameMarkBuddyGo("):]
    assert body.index("nameMarkBuddyTravel(buddy, \"\")") < body.index("nameMarkBuddyEndAct();"), "the flag must follow the go's writes"


def test_the_hand_over_makes_its_change_without_reading_while_the_flag_is_up():
    assert re.search(r"nmb\.written\(\) \|\| nmb\.goWrote\) \{\s*change\(\);\s*return;", frontend_text("avatars-work.js"))


def test_the_flag_is_declared_down():
    assert re.search(r"goWrote: false,", frontend_text("avatars-state.js"))
