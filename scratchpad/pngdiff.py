"""Pixel delta between two same-size PNGs: changed-pixel percent and max channel delta.

Usage: python3 scratchpad/pngdiff.py A.png B.png [tolerance]
A pixel counts as changed when any channel differs by more than tolerance (default 8 of 255).
"""
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
from pngpixel import read_png  # noqa: E402


def diff(a, b, tol=8):
    wa, ha, ra = read_png(a)
    wb, hb, rb = read_png(b)
    assert (wa, ha) == (wb, hb), f"sizes differ {wa}x{ha} vs {wb}x{hb}"
    changed = maxd = 0
    for ya, yb in zip(ra, rb):
        for pa, pb in zip(ya, yb):
            d = max(abs(x - y) for x, y in zip(pa, pb))
            maxd = max(maxd, d)
            changed += d > tol
    return 100.0 * changed / (wa * ha), maxd


if __name__ == "__main__":
    pct, maxd = diff(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 8)
    print(f"changed {pct:.3f}% max channel delta {maxd}")
