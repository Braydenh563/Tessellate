"""Source text: the art's loop sleeps between the frames it draws (L-general-633).

The loop asked for an animation frame on every display refresh, 60 a second,
to draw 15 to 30. It now sleeps until just before the next frame it will
draw. Measured in the running app (scratchpad/ui-sweeps/bgartcost.js, PAUSE=1,
a machine drawing 15 frames a second): 15 art frame requests a second, one for
each frame drawn, where every display refresh took one, and none while paused.
"""
from pathlib import Path

BG = Path(__file__).resolve().parents[1] / "frontend" / "js" / "bg-art.js"


def _tick() -> str:
    text = BG.read_text(encoding="utf-8")
    start = text.index("function tick(now)")
    return text[start:text.index("\n    }", start)]


def test_the_loop_sleeps_until_the_next_frame_it_will_draw():
    tick = _tick()
    assert "wait = setTimeout(again, sleep)" in tick
    assert "requestAnimationFrame" not in tick, "the tick asks for a frame only through `again`"
    # The sleep ends no earlier than the gate opens, so the frame it takes is drawn.
    assert "now - last >= interval - 12" in tick and "performance.now() - 12" in tick


def test_stopping_the_loop_cancels_the_sleep():
    text = BG.read_text(encoding="utf-8")
    start = text.index("noLoop() {")
    assert "clearTimeout(wait)" in text[start:start + 300]


def test_a_stopped_loop_does_not_wake_from_its_sleep():
    text = BG.read_text(encoding="utf-8")
    assert "const again = () => { if (looping) raf = requestAnimationFrame(tick); };" in text
