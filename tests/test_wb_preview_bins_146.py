"""A large board's thumbnail keeps the board's silhouette (L-whiteboard-146).

The sampler took every Nth item. On a 300-item grid (20 columns by 15 rows) every 7th item
is 40 blocks on four diagonal strands: 20 distinct x and 14 distinct y, which is not a grid.
The sampler now keeps one item per cell of a coarse grid laid over the board, so a grid stays
a grid, an outlier stays in the picture, and a board at or under the cap is untouched.
"""

from tessellate.api.wb_preview import PREVIEW_POINTS, _preview_items, _preview_sample


def _grid(cols: int, rows: int) -> list[tuple[float, float]]:
    return [(c * 260.0, r * 160.0) for r in range(rows) for c in range(cols)]


def test_a_grid_stays_a_grid() -> None:
    points = [(i["x"], i["y"]) for i in _preview_items([(x, y, "card", "", None, 100.0, 60.0, None) for x, y in _grid(20, 15)])]
    xs = sorted({x for x, _ in points})
    ys = sorted({y for _, y in points})
    assert len(points) <= PREVIEW_POINTS
    #: Every kept column holds every kept row: rows and columns, not strands.
    assert len(points) == len(xs) * len(ys), (len(points), len(xs), len(ys))
    assert len(xs) >= 6 and len(ys) >= 4
    #: The far column and row are whole items inside the picture, so their corners stop short of its edge.
    assert xs[0] == 0.0 and 0.95 < xs[-1] < 1.0 and ys[0] == 0.0 and 0.9 < ys[-1] < 1.0


def test_a_board_at_the_cap_keeps_every_item_in_order() -> None:
    rows = _grid(8, 5)
    assert len(rows) == PREVIEW_POINTS and _preview_sample(rows) == list(range(PREVIEW_POINTS))


def test_outliers_stay_in_the_picture() -> None:
    cluster = [(1000.0 + i % 10, 1000.0 + i // 10) for i in range(200)]
    corners = [(0.0, 0.0), (5000.0, 0.0), (0.0, 3000.0), (5000.0, 3000.0)]
    rows = cluster[:100] + corners + cluster[100:]
    kept = _preview_sample(rows)
    assert len(kept) <= PREVIEW_POINTS and kept == sorted(kept)
    assert {100, 101, 102, 103} <= set(kept)


def test_a_sparse_board_spends_its_whole_budget() -> None:
    #: Two far clusters fill two cells of the first grid; a finer grid keeps more of each.
    rows = [(i % 10 * 30.0, i // 10 * 30.0) for i in range(100)] + [(9000.0 + i % 10 * 30.0, 6000.0 + i // 10 * 30.0) for i in range(100)]
    kept = _preview_sample(rows)
    assert 20 <= len(kept) <= PREVIEW_POINTS
    assert any(i < 100 for i in kept) and any(i >= 100 for i in kept)


def test_labels_stay_with_their_own_positions_on_a_large_board() -> None:
    grid = _grid(20, 15)
    rows = [(x, y, "card", f"{x:.0f},{y:.0f}", None, 100.0, 60.0, None) for x, y in grid]
    items = _preview_items(rows)
    assert 0 < len(items) <= PREVIEW_POINTS
    at = [tuple(float(v) for v in item["label"].split(",")) for item in items]
    lo_x, hi_x = min(x for x, _ in at), max(x for x, _ in at)
    lo_y, hi_y = min(y for _, y in at), max(y for _, y in at)
    for item, (x, y) in zip(items, at, strict=True):
        assert item["x"] == round((x - lo_x) / (hi_x + 100 - lo_x), 4) and item["y"] == round((y - lo_y) / (hi_y + 60 - lo_y), 4)
