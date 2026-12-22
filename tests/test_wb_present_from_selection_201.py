"""Source text: the browser run (frames 1, 2, 0, 0) is the behaviour check; this pins the wiring.

L-whiteboard-201: Present starts on the selected frame; Present from the start begins at the first."""

from tests._app_js import frontend_text

PRESENT = frontend_text("whiteboard-present.js")
FRAMES = frontend_text("whiteboard-frames.js")
COMMANDS = frontend_text("whiteboard-commands.js")
HTML = (__import__("pathlib").Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_text()


def test_start_reads_the_selection_before_clearing_it():
    body = PRESENT[PRESENT.index("function wbStartPresenting(") :]
    assert body.index("wbPresentStartIndex(steps)") < body.index("clearWbSelection()")
    assert "wbPresentShow(startAt)" in body
    assert 'from === "start" ? 0' in body


def test_selected_item_inside_a_frame_counts_as_that_frame():
    fn = FRAMES[FRAMES.index("function wbPresentStartIndex(") : FRAMES.index("function wbFrameContents(")]
    assert "wbFrameContents(f" in fn and "wbIsMap()" in fn


def test_menu_command_and_page_list_wire_from_start():
    #: One row, in the menu beside Present, run through the command table as every other row is (2026-12-22).
    assert 'data-wb-cmd="present-start"' in HTML and "Present from the start" in HTML
    assert 'run: () => wbStartPresenting({ from: "start" })' in COMMANDS
    assert 'id: "present-start"' in COMMANDS
