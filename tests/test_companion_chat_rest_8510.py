"""L-general-8510: at rest on Chat the companion covers no message, picture or button, and no edge cuts it.

The owner's picture: Atlas hanging at the top right of the chat, over the end of a sent message, its small picture and the
"..." menu, its hands and head cut by the top bar's edge. Measured with real boxes
(the sweep is in git history, companionchatrest.js) at 1366, 1740 and 390 wide; these hold the parts of it that need no browser.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import FRONTEND_DIR

WORLD = (FRONTEND_DIR / "js" / "avatars-world.js").read_text(encoding="utf-8")
CSS = (FRONTEND_DIR / "css" / "characters-lazy.css").read_text(encoding="utf-8")


def _boxes(els, pane=None):
    """`nameMarkBuddyChatBoxes` over made-up elements: `[left, top, right, bottom, in the pane]`."""
    start = WORLD.index("  const NMB_CHAT_WORDS =")
    body = WORLD[start : WORLD.index("  //: Every box it must stay clear of", start)]
    script = (
        f"const els = {json.dumps(els)}.map(([left, top, right, bottom, inside]) => ({{ left, top, right, bottom, closest: () => inside }}));\n"
        f"const pane = {json.dumps(pane or [300, 100, 1200, 700])};\n"
        "const document = { getElementById: () => ({ left: pane[0], top: pane[1], right: pane[2], bottom: pane[3] }), querySelectorAll: () => els };\n"
        "const nameMarkBuddyShown = (el) => el;\n" + body + "\nprocess.stdout.write(JSON.stringify(nameMarkBuddyChatBoxes()));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the page's own code")
def test_every_message_on_show_blocks_a_rest_not_only_the_latest():
    got = _boxes([[800, 150, 1100, 200, True], [320, 250, 900, 400, True], [1210, 150, 1500, 250, False]])
    assert [(b["top"], b["bottom"]) for b in got] == [(150, 200), (250, 400), (150, 250)]
    #: Wider than drawn at the sides: the hair and the ribbon sway out of the shape.
    assert got[0]["left"] < 800 and got[0]["right"] > 1100


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the page's own code")
def test_a_message_scrolled_out_of_its_pane_blocks_nothing():
    got = _boxes([[800, 20, 1100, 90, True], [800, 60, 1100, 140, True], [800, 690, 1100, 900, True]])
    assert [(b["top"], b["bottom"]) for b in got] == [(100, 140), (690, 700)]


def test_the_boxes_hold_the_picture_and_the_time_and_are_kept_with_the_controls():
    words = re.search(r'NMB_CHAT_WORDS = "([^"]+)"', WORLD).group(1)
    assert "#chat-messages .msg," in words and ".msg-meta" in words and ".chat-source-card" in words
    keep = WORLD[WORLD.index("function nameMarkBuddyControlBoxes") :]
    keep = keep[: keep.index("nmb.covers = { tab")]
    assert 'if (tab === "chat") boxes.push(...nameMarkBuddyChatBoxes());' in keep


def test_hanging_its_hands_are_under_the_bar_not_half_behind_it():
    code = "".join((FRONTEND_DIR / "js" / f"avatars-{part}.js").read_text(encoding="utf-8") for part in ("acts", "state"))
    grip = int(re.search(r"const NMB_GRIP = (-?\d+);", code).group(1))
    drop = int(re.search(r"const NMB_DROP = (\d+);", code).group(1))
    #: A hand is a circle of 4.4 whose middle is 5 below the box's top; the box's top is `grip` over the bar's edge.
    assert 5 - 4.4 - grip >= 0
    assert "cy: NMB_GRIP + 5 - NMB_DROP" in code and drop == 12
    assert '#nm-buddy[data-pose="hang"] .nm-buddy-face { transform-origin: 50% 0; }' in CSS


def test_a_peek_is_its_head_alone_not_its_ribbon_or_tail():
    rule = CSS[: CSS.index('#nm-buddy[data-legs="peek"] .nmb-hold { display: none; }')].rsplit("*/", 1)[1]
    for part in (".atl-band", ".nmp-coil", ".atl-lw-tail"):
        assert f'#nm-buddy[data-legs="peek"] {part},' in rule, part
