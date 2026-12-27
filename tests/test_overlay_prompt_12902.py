"""L-general-12902: the desktop companion drew a picture in 20 to 104 ms and showed a frame every 49 ms at the middle on the
owner's machine; alone in the process the same pictures take 4. The rest was waiting for the interpreter, which Pillow and
Windows give up at every call: 60 times a picture, each time behind whatever else the app was doing.

Measured here at 2560 by 1504, scale 2, the middle of 60 pictures: beside one busy thread 72 ms, then 9; beside four 263, then 42."""

from __future__ import annotations

import sys
import threading

import pytest

pytest.importorskip("PIL")

from PIL import Image, ImageChops  # noqa: E402

from tessellate.core import gcpace  # noqa: E402
from tessellate.core.overlay import behaviour as bh  # noqa: E402
from tessellate.core.overlay import host as host_mod  # noqa: E402
from tessellate.core.overlay import sprites, x11  # noqa: E402
from tessellate.core.overlay import win32 as k  # noqa: E402
from tests._overlay_fake import FakeWin32  # noqa: E402
from tests._wait import wait_for  # noqa: E402
from tests._x11_fake import FakeX  # noqa: E402

PROMPT = pytest.approx(gcpace.PROMPT_SECONDS, rel=0.5)


@pytest.fixture(autouse=True)
def usual_turns():
    kept = sys.getswitchinterval()
    sys.setswitchinterval(0.002)
    yield pytest.approx(0.002)
    sys.setswitchinterval(kept)


def test_the_turns_are_put_back_by_the_last_to_finish(usual_turns) -> None:
    first, second = gcpace.prompt(), gcpace.prompt()
    first.__enter__()
    second.__enter__()
    first.__exit__(None, None, None)
    assert sys.getswitchinterval() == PROMPT, "the other window's frame is still being made"
    second.__exit__(None, None, None)
    assert sys.getswitchinterval() == usual_turns
    with pytest.raises(ValueError), gcpace.prompt():
        raise ValueError
    assert sys.getswitchinterval() == usual_turns


@pytest.mark.parametrize("system", ["windows", "x11"])
def test_a_window_works_in_prompt_turns_and_waits_in_the_usual_ones(system, usual_turns) -> None:
    during: list[float] = []

    def on_event(kind: str, _x: int, _y: int) -> int | None:
        if kind == "tick":
            during.append(sys.getswitchinterval())
        return None

    if system == "windows":
        fake = FakeWin32()
        host = host_mod.OverlayHost(fake, on_event=on_event)
    else:
        host = x11.X11Host(FakeX(), on_event=on_event)
    assert host.start(60.0)
    try:
        if system == "windows":
            fake.messages.put((host.hwnd, k.WM_TIMER, 0, 0))
        else:
            host.wake(1)
        assert wait_for(lambda: during)
        assert during[0] == PROMPT
        assert wait_for(lambda: sys.getswitchinterval() == usual_turns), "it kept the interpreter's short turns while idle"
    finally:
        host.stop()


@pytest.mark.parametrize("look", ["masculine", "feminine"])
def test_a_flowing_picture_is_drawn_in_few_pieces_and_looks_the_same(look, monkeypatch) -> None:
    """Each piece is one more wait. A row is left out only where a straight line stands in for it."""
    pieces: list[int] = []
    real = Image.Image.transform

    def spy(self, size, method, data=None, *args, **kwargs):
        pieces.append(len(data) if method == Image.Transform.MESH else 1)
        return real(self, size, method, data, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "transform", spy)
    spr, flow = sprites.SpriteSet(look), bh.Flow()
    for at in (10.0, 11.3, 14.9):
        view, pose = flow.view(at), (1.0, 1.0, 0.03, 0.0)
        pieces.clear()
        few = spr.posed("stand", 192, False, pose, view)
        assert sum(pieces) <= 48, pieces  # 60 to 70 with every row
        base, image = spr.frame("stand", 192), spr._pose_image("stand", 192, False)
        with monkeypatch.context() as every_row:
            every_row.setattr(sprites, "BEND_SLACK", -1.0)
            pieces.clear()
            all_rows = spr._flowed(base, image, *pose, view)
        assert sum(pieces) >= 60, pieces
        a, b = (Image.frombytes("RGBA", (f.width, f.height), f.bgra) for f in (few, all_rows))
        off = [v for band in ImageChops.difference(a, b).split() for v in band.tobytes() if v > 8]
        assert len(off) < a.width * a.height * 4 * 0.001 and max(off, default=0) < 32, (len(off), max(off, default=0))


def test_a_row_is_kept_where_the_line_bends() -> None:
    rows = [0, 10, 20, 30, 40]
    assert sprites._bends(rows, [[0.0], [1.0], [2.0], [3.0], [4.0]]) == [0, 4]
    assert sprites._bends(rows, [[0.0], [0.0], [0.0], [5.0], [10.0]]) == [0, 2, 4]
    assert sprites._bends(rows, [[0.0], [3.0], [0.0], [3.0], [0.0]]) == [0, 1, 2, 3, 4]
    assert sprites._bends([0, 10], [[0.0], [9.0]]) == [0, 1]


def test_a_busy_app_does_not_hold_up_a_picture(usual_turns) -> None:
    """Beside one thread that never pauses: the prompt turns against the usual ones, on the same pictures."""
    import time

    spr, flow = sprites.SpriteSet("masculine"), bh.Flow()
    spr.posed("stand", 192, False, bh.NEUTRAL, flow.view(1.0))
    done = threading.Event()

    def busy() -> None:
        while not done.is_set():
            sum(range(500))

    def middle(start: float) -> float:
        took = []
        for i in range(9):
            began = time.perf_counter()
            spr.posed("stand", 192, False, bh.NEUTRAL, flow.view(start + i * 0.31))
            took.append(time.perf_counter() - began)
        return sorted(took)[4]

    worker = threading.Thread(target=busy, daemon=True)
    worker.start()
    #: Turns of 20 ms here, ten of the app's: the two are told apart on a loaded machine too. The fixture puts them back.
    sys.setswitchinterval(0.02)
    try:
        usual = middle(20.0)
        with gcpace.prompt():
            prompt = middle(40.0)
    finally:
        done.set()
        worker.join(10)
    assert prompt < usual / 2, f"{prompt * 1000:.0f} ms against {usual * 1000:.0f}"
