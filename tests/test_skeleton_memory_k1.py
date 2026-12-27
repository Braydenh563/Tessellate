"""K1: a skeleton stands for what the last render drew in its container.

The boxes the on-screen rows and cards had are kept per list and way of being
drawn in `skeleton-seen`, and the next placeholders stand in them. It was a
count and a mean height until 2026-12-26 (owner, 2026-12-25: "skeleton loaders
are wrong and out of date"): a grid came back as bars, so the boxes are kept
whole. The browser half is tests-e2e/specs/skeletons.spec.js.
"""

from __future__ import annotations

from tests._skeleton_dom import needs_node, run

pytestmark = needs_node


def test_the_next_placeholders_stand_in_the_boxes_the_rows_had():
    out = run(
        """
const list = onPage([]);
showSkeletons(list, 3);
const first = drawn(list).length;
//: Two cards side by side and one under them; the last is below the fold and is not kept.
arrive(list, [node([100, 200, 290, 150]), node([400, 200, 290, 150]), node([100, 360, 290, 150]), node([400, 900, 290, 150])]);
list.children = [];
showSkeletons(list, 3);
const boxes = drawn(list).map((s) => [s.position, s.left, s.top, s.width, s.height]);
const held = [list.style.position, list.style.minWidth, list.style.minHeight];
clearSkeletons(list);
console.log(JSON.stringify({ first, boxes, held, after: [list.style.position, list.style.minHeight, drawn(list).length] }));
"""
    )
    assert out["first"] == 3
    assert out["boxes"] == [
        ["absolute", "0px", "0px", "290px", "150px"],
        ["absolute", "300px", "0px", "290px", "150px"],
        ["absolute", "0px", "160px", "290px", "150px"],
    ]
    #: Placed boxes take no room: the list holds it while they stand, and lets go with them.
    assert out["held"] == ["relative", "min(590px, 100vw)", "310px"]
    assert out["after"] == ["", "", 0]


def test_a_wrapper_is_read_as_its_heading_and_cards_and_a_card_as_itself():
    out = run(
        """
const list = onPage([]);
//: A day: an unpainted wrapper with a heading and two rows.
const day = node([100, 200, 600, 140], { painted: false, kids: [node([100, 240, 600, 40]), node([100, 290, 600, 40])] });
//: A short wrapper round one painted thing (a picture over its name) is the tile.
const tile = node([100, 350, 300, 100], { painted: false, kids: [node([100, 350, 300, 60])] });
skeletonRemember(onPage([day, tile]));
list.children = [];
showSkeletons(list, 3);
console.log(JSON.stringify(drawn(list).map((s) => [s.top, s.height])));
"""
    )
    assert out == [["0px", "40px"], ["40px", "40px"], ["90px", "40px"], ["150px", "100px"]]


def test_they_stand_lower_by_what_has_not_arrived_above_the_list():
    out = run(
        """
//: The list's rows stood 40px under chips that arrive with them.
const list = onPage([], [100, 240, 600, 400]);
arrive(Object.assign(list, { ariaBusy: "true" }), [node([100, 240, 600, 50])]);
list.children = [];
list.size = [100, 200, 600, 0];
reads = 0;
showSkeletons(list, 3);
const inPress = reads;
for (const job of jobs.splice(0)) job.write(job.read());
console.log(JSON.stringify({ inPress, moved: drawn(list).map((s) => s.translate) }));
"""
    )
    assert out == {"inPress": 0, "moved": ["0 40px"]}


def test_a_line_said_once_is_not_remembered_above_the_list():
    """L-general-10720: the notifications notice, remembered, left the next placeholders 55px under the rows."""
    out = run(
        """
const list = onPage([], [100, 247, 600, 400]);
const said = node([100, 200, 600, 39], { cls: "passing" });
page.appendChild(said);
page.children.reverse();
arrive(Object.assign(list, { ariaBusy: "true" }), [node([100, 247, 600, 50])]);
list.children = [];
list.size = [100, 200, 600, 0];
page.children = [list];
showSkeletons(list, 3);
for (const job of jobs.splice(0)) job.write(job.read());
console.log(JSON.stringify(drawn(list).map((s) => s.translate || null)));
"""
    )
    assert out == [None]


def test_a_heading_that_settles_late_is_measured_again():
    out = run(
        """
const list = onPage([], [100, 240, 600, 400]);
arrive(Object.assign(list, { ariaBusy: "true" }), [node([100, 240, 600, 50])]);
list.children = [];
list.size = [100, 232, 600, 0];
showSkeletons(list, 3);
const at = () => { for (const job of jobs.splice(0)) job.write(job.read()); return drawn(list)[0].translate; };
const early = at();
list.size = [100, 240, 600, 0];
timers.forEach(([f, ms]) => ms === showSkeletons.settled && f());
console.log(JSON.stringify([early, at()]));
"""
    )
    assert out == ["0 8px", ""]


def test_an_opening_dialog_does_not_move_what_is_above_the_list():
    """A dialog still scaling in reads every rectangle short; the lead is read off the layout."""
    out = run(
        """
const list = onPage([], [100, 200, 600, 400]);
list.getBoundingClientRect = () => new DOMRect(110, 190, 540, 360);
console.log(JSON.stringify(skeletonPlace.lead(list)));
"""
    )
    assert out == 100


def test_a_hidden_list_is_measured_when_it_is_first_on_screen():
    out = run(
        """
const list = onPage([node([100, 200, 600, 50])], [100, 200, 600, 0]);
skeletonRemember(list);
const early = Object.keys(store).length;
list.size = [100, 200, 600, 50];
for (const [, job] of sizes) job.write(job.read());
timers.splice(0).forEach(([f]) => f());
console.log(JSON.stringify({ early, watching: sizes.length, kept: Object.keys(store["skeleton-seen"]).length }));
"""
    )
    assert out == {"early": 0, "watching": 0, "kept": 1}


def test_it_records_once_the_rows_have_settled_not_in_the_swap():
    out = run(
        """
const list = onPage([]);
showSkeletons(list, 3);
reads = 0;
clearSkeletons(list);
console.log(JSON.stringify({ reads, waits: timers.filter(([, ms]) => ms === 1000).length }));
"""
    )
    #: Nothing read in the task that draws the rows (INBOX 1111), and no frame loop (test_frontend_wake_sources).
    assert out == {"reads": 0, "waits": 1}


def test_rows_drawn_over_the_placeholders_still_give_the_room_back():
    """The documents and the contacts draw first and clear after: no placeholder was left to ask, and the list kept its
    placeholders' width and height for good."""
    out = run(
        """
const list = onPage([]);
showSkeletons(list, 3);
arrive(list, [node([100, 200, 600, 150])]);
list.children = [];
showSkeletons(list, 3);
const held = list.style.minHeight;
list.children = [node([100, 200, 600, 60])];
clearSkeletons(list);
console.log(JSON.stringify({ held, after: [list.style.position, list.style.minWidth, list.style.minHeight] }));
"""
    )
    assert out["held"].endswith("px") and out["after"] == ["", "", ""], out


def test_the_memory_keeps_the_lists_drawn_last():
    out = run(
        """
const list = onPage([]);
for (let i = 0; i < 100; i++) store["skeleton-seen"] = { ...store["skeleton-seen"], [`old-${i}`]: [1, [], 0] };
showSkeletons(list, 3);
arrive(list, [node([100, 200, 600, 150])]);
const kept = Object.keys(store["skeleton-seen"]);
console.log(JSON.stringify({ n: kept.length, first: kept[0], mine: kept.at(-1) === skeletonPlace.at(list), most: SKELETONS_KEPT }));
"""
    )
    assert out["n"] == out["most"] and out["mine"] and out["first"] == "old-21", out
