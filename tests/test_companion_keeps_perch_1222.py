"""Source text: the companion's own functions are cut out and run in node, as each needs a whole page round it.

A place it landed on is a place it may keep (L-general-3762, companionscroll in CI), and a new page's words are asked
about (L-general-3763). Measured before: 2 of 7 throws at 390x844 left their landing, a drop near a card's right-hand end
sat 16 px past it on nothing, and hanging from the top bar it lay over 2509 px2 of the notes rail after a tab change."""

from __future__ import annotations

import json
import subprocess

import pytest

from tests._app_js import frontend_text
from tests.test_companion_landing_1683k import needs_node

PLACE, SPOTS, RIDE, VIEWS = (frontend_text(f"avatars-{n}.js") for n in ("place", "spots", "ride", "views"))
HEAD = "const NMB_W = 64, NMB_H = 92, NMB_SEAT = 72, NMB_FEET = 88, NMB_GRIP = 5, innerWidth = 1440, innerHeight = 900;"
HITS = (
    "const nameMarkBuddyHits = (x, y, pose, boxes) => boxes.some((b) => b.right > x && b.left < x + NMB_W && b.bottom > y && b.top < y + NMB_H);"
)


def _fn(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n}\n", start) + 2]


def _run(*parts: str) -> object:
    done = subprocess.run(["node", "-e", "\n".join(parts)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def _box(left: float, top: float, right: float, bottom: float) -> dict:
    return {"left": left, "top": top, "right": right, "bottom": bottom}


def _still(control: dict, toast: bool = False, **state: object) -> bool:
    """Its beat's question, with one control on the page, asked as drawn (`underFigure`) and as kept (`obstacles`)."""
    nmb = {"x": 650, "y": 329, "pose": "sit", "legs": "", "perch": "yours", "scale": 1, "spot": {"pose": "sit", "legs": "tuck"}, **state}
    return _run(
        HEAD,
        HITS,
        f"const c = {json.dumps(control)}; const NAME_MARK_BUDDY_NEVER_COVER = 'x';",
        f"const hit = {{ closest: () => ({{ closest: () => null, matches: () => {json.dumps(toast)}, getBoundingClientRect: () => c }}) }};",
        f"const nmb = {{ ...{json.dumps(nmb)}, underFigure: (x, y) => (x >= c.left && x < c.right && y >= c.top && y < c.bottom ? hit : null) }};",
        "const box = { left: nmb.x, top: nmb.y, width: NMB_W, height: NMB_H };",
        "const document = { getElementById: () => ({ dataset: { legs: nmb.legs }, querySelector: () => ({ getBoundingClientRect: () => box }) }) };",
        "const nameMarkBuddyIndexReset = () => {}, nameMarkBuddySupported = () => true;",
        _fn(SPOTS, "nameMarkBuddyYoursObstacles"),
        _fn(PLACE, "nameMarkBuddyFaceControls"),
        _fn(PLACE, "nameMarkBuddyStillGood"),
        "console.log(JSON.stringify(nameMarkBuddyStillGood([c])));",
    )


@needs_node
def test_a_landing_before_a_wide_field_is_kept_and_one_over_a_button_is_not() -> None:
    wide, button = _box(300, 340, 1000, 390), _box(640, 340, 720, 390)
    assert _still(wide) is True
    assert _still(button) is False
    assert _still(wide, toast=True) is False, "a toast come up under it is stepped aside from at any width"
    assert _still(wide, perch="card") is False, "a place it chose itself still keeps clear of a field"


@needs_node
@pytest.mark.parametrize("y", [20, -30])
def test_on_a_card_half_under_the_bar_the_bar_is_not_covered(y: int) -> None:
    tab = _box(640, 6, 720, 46)
    assert _still(tab, y=y, ride={"lo": 52}) is True
    assert _still(tab, y=y) is False, "standing in the window itself it is over that tab"


@needs_node
def test_a_drop_steps_aside_along_the_card_not_off_its_end() -> None:
    """Let go high over a card near its right-hand end, a button in the way: it lands on the card, or not on this one."""
    edge = "{ type: 'top', kind: 'card', left: 290, right: 1094, top: 338, bottom: 442, y: 338 }"
    spot = _run(
        HEAD,
        HITS,
        "const nmb = { scale: 1 }; const nameMarkBuddyTab = () => 'notes', nameMarkBuddyLedges = () => ({});",
        f"const nameMarkBuddyObstacles = () => [{json.dumps(_box(1040, 270, 1070, 330))}], nameMarkBuddyEdges = () => [{edge}];",
        "const nameMarkBuddyStances = (e, x) => [{ pose: 'sit', legs: '', x, y: e.y - NMB_SEAT }], nameMarkBuddyChoose = () => null;",
        _fn(SPOTS, "nameMarkBuddyYoursObstacles"),
        _fn(SPOTS, "nameMarkBuddyStepAside"),
        _fn(RIDE, "nameMarkBuddyDrop"),
        "console.log(JSON.stringify(nameMarkBuddyDrop(1030, 140)));",
    )
    assert spot["falls"] is True and 290 <= spot["x"] <= 1094 - 64, spot


def test_carried_to_another_page_its_look_asks_about_the_words_there() -> None:
    """`wordsAt` is the scroll the words were last asked at; a new page is as good as a scroll."""
    arrive = VIEWS[VIEWS.index('if ((nmb.perch === "bar" || nmb.perch === "hang") && !nmb.away) {') :]
    arrive = arrive[: arrive.index("return;")]
    assert arrive.index("nmb.wordsAt = -1;") < arrive.index("setTimeout(queueNameMarkBuddyCheck, 300)")
    assert "nmb.wordsAt === nmbFollow.scrollAt" in _fn(PLACE, "nameMarkBuddyWordsMove")
