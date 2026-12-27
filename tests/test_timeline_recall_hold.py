"""Source text: part of this reads the shipped CSS, markup or script, whose effect needs a browser this suite does not run; what was measured in the app is below.

LEDGER L479 and L-general-7301: the On this day row no longer pushes the list down.

The chips are asked for a second after the rows, so on a phone they arrived
into a hidden row and moved everything under it. The day's answer is
remembered; a later open that day holds the one-chip slot from the first frame.
Measured at 390 (scratchpad probe): the first open of a day still moves 44px,
a later open moves 0 (first row at 427 before and after the chips).
"""
from pathlib import Path
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent / "frontend"
JS = frontend_text("timeline.js")
CSS = (ROOT / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")


def test_the_recall_slot_is_held_from_the_remembered_answer_at_every_width():
    hold = JS[JS.index("timelineRecall.hold = () =>") :][:600]
    assert "matchMedia" not in hold  # the desktop's list jumped 48px too (L-general-7301)
    assert 'prefs.get("timeline-recall-day", "") === `${timelineRecall.today()}:1`' in hold
    assert 'row.classList.toggle("is-held", held);' in hold
    # Held before the placeholders are placed (the browser half is tests-e2e/specs/skeletons.spec.js).
    render_rows = JS[JS.index("async function renderTimeline()") :]
    assert render_rows.index("timelineRecall.hold();") < render_rows.index("showSkeletons(feed")
    render = JS[JS.index("async function renderTimelineRecall()") :][:4200]
    assert 'row.classList.remove("is-held");' in render
    assert 'prefs.set("timeline-recall-day", `${md}:${chips.length ? 1 : 0}`);' in render


def test_the_held_slot_is_one_chip_tall_with_its_ring_room():
    rule = CSS[CSS.index(".timeline-recall.is-held {") :][:200]
    assert "max(var(--control-h), var(--target-min)) + 2 * var(--ring-room)" in rule


def test_the_row_stands_clear_of_the_list_below_it():
    """The ring-room rule's `:is()` takes an id's weight, so only an id rule after it gives the row its gap (0px at 390 before)."""
    late = (ROOT / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    room = late.index(":where(.library-filters):is(.library-filters, #chat-suggest)")
    group = late.index("#timeline-recall, /*")
    assert room < group
    assert "margin-bottom: calc(var(--space-6) - var(--ring-room));" in late[group:][:300]
