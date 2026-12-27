"""Source text: the placement reads a laid-out board mid-move, which only a browser has (measured there).

L-whiteboard-9601: at 390, after Make them branches, the topic's strip floated
over a new branch until the map was tapped. A move or a pan holds one measure for
the bar, and held, the phone's strip skipped its place on the tool bar's line.
"""

from tests._app_js import frontend_text


def test_a_held_measure_still_stands_the_phone_strip_on_the_tool_bars_line():
    bar = frontend_text("whiteboard-bar.js")
    helper = bar[bar.index("function wbMapStripClearOfHandle(") :].split("const blocks = [];", 1)[0]
    #: The phone's return comes before the desktop's "held, leave it".
    assert helper.index("return held ? (held.pin ||= line()) : line();") < helper.index("if (held) return [left, y];")
