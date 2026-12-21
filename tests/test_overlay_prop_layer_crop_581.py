"""L-general-581: the owner's log put the desk companion's slow ticks (31 to 75 ms) in `draw`. Measured on FakeWin32 at dpi
192 over 1,500 ticks: every tick over 16 ms was a prop act (the journal while sitting, 22 to 28 ms draw), and 20 ms of it
was building the prop layer: a LANCZOS resize of the whole 3x canvas (1056 x 1128) for a prop that covers about 27 x 23 px
of it. The layer now brings down only the drawn region (with room for the filter), so the same pixels cost a fraction."""

from __future__ import annotations

import pytest

pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from tessellate.core.overlay import props  # noqa: E402
from tessellate.core.overlay.sprites import SpriteSet  # noqa: E402


def _bigs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Image.Image, tuple[int, int], Image.Image]]:
    seen: list[tuple[Image.Image, tuple[int, int], Image.Image]] = []
    orig = props._down

    def kept(big: Image.Image, size: tuple[int, int]) -> Image.Image:
        out = orig(big, size)
        seen.append((big.copy(), size, out))
        return out

    monkeypatch.setattr(props, "_down", kept)
    return seen


@pytest.mark.parametrize("flip", [False, True])
def test_the_cropped_layer_is_the_whole_canvas_resize_pixel_for_pixel(monkeypatch: pytest.MonkeyPatch, flip: bool) -> None:
    s = SpriteSet("masculine")
    seen = _bigs(monkeypatch)
    for spec, act, _w in props.PROP_ACTS.values():
        frame = act.frame if isinstance(act.frame, str) else act.frame[0][1]
        base = s.frame(frame, 192, flip)
        for phase, size in ((0, 1), (1, 3), (2, props.TIPPED)):
            props.clear_layers()
            props.draw(base, (spec.prop, phase, size), flip)
    assert len(seen) >= 3 * len(props.PROP_ACTS)
    for big, size, out in seen:
        assert out.tobytes() == big.resize(size, Image.Resampling.LANCZOS).tobytes()


def test_the_journal_layer_resizes_only_its_drawn_region(monkeypatch: pytest.MonkeyPatch) -> None:
    base = SpriteSet("masculine").frame("sit", 192, False)
    areas: list[int] = []
    orig = Image.Image.resize

    def counted(self, size, *a, **kw):
        areas.append(self.size[0] * self.size[1])
        return orig(self, size, *a, **kw)

    monkeypatch.setattr(Image.Image, "resize", counted)
    props.clear_layers()
    props.draw(base, ("journal", 1, 1), False)
    lx, t, r, b = props._steady_box(base.box)
    m = int((b - t) * props.ROOM)
    canvas = (base.width + 2 * m) * (base.height + 2 * m) * props.S * props.S
    assert areas and max(areas) * 8 < canvas  # was the whole canvas: 1056 x 1128 at dpi 192


def test_an_empty_layer_is_still_the_canvas_size() -> None:
    out = props._down(Image.new("RGBA", (30, 60), (0, 0, 0, 0)), (10, 20))
    assert out.size == (10, 20) and out.getbbox() is None


def test_push_ups_facing_left_draw_their_drop_of_effort() -> None:
    """Found by the exactness sweep: the mat's sweat drop had its sides swapped facing left and Pillow raised ValueError."""
    spec, act, _w = props.PROP_ACTS["push_ups"]
    frame = act.frame if isinstance(act.frame, str) else act.frame[0][1]
    base = SpriteSet("masculine").frame(frame, 96, True)
    props.clear_layers()
    out = props.draw(base, (spec.prop, 1, 3), True)
    assert out.width > base.width
