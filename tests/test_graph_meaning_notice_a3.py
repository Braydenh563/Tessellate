"""Audit a3/c3: the Map of meaning's "Placed by shared words" line was centred as if the legend were
400px wide, so a 740px legend hid its first half. It stands above whatever is really under it."""

from tests.test_graph_label_clarity import CANVAS, _function, _run


def _base(boxes: str) -> int:
    return _run(_function(CANVAS, "gcNoticeBase") + f"console.log(JSON.stringify(gcNoticeBase({{w: 1000, h: 600}}, 400, {boxes})));")


def test_the_notice_sits_at_the_bottom_when_nothing_is_under_it() -> None:
    assert _base("[{left: 0, right: 250, top: 560, bottom: 590}]") == 590


def test_it_rises_above_a_legend_and_then_above_what_is_stacked_on_it() -> None:
    assert _base("[{left: 20, right: 760, top: 560, bottom: 590}]") == 554
    assert _base("[{left: 20, right: 760, top: 560, bottom: 590}, {left: 500, right: 990, top: 520, bottom: 558}]") == 514
