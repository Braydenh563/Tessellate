"""Ripple visibility from scratchpad/ui-sweeps/ripples.js pngs: per theme, the ground's luminance, the brightest-ring
pixel's, and the WCAG ratio and the largest channel step between them (the best of the snapshots)."""
import glob, sys
from PIL import Image

def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def lum(p):
    return 0.2126 * lin(p[0]) + 0.7152 * lin(p[1]) + 0.0722 * lin(p[2])

out = sys.argv[1]
for th in ("light", "dark"):
    best = None
    for f in sorted(glob.glob(f"{out}/{th}-*.png")):
        im = Image.open(f).convert("RGB")
        px = list(im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata())
        ground = sorted(px, key=lum)[len(px) // 2]
        ranked = sorted(px, key=lambda p: abs(lum(p) - lum(ground)))
        far = ranked[int(len(ranked) * 0.9995)]  # the 99.95th percentile pixel: a ring's core, not a stray glyph
        hi, lo = max(lum(far), lum(ground)), min(lum(far), lum(ground))
        ratio = (hi + 0.05) / (lo + 0.05)
        step = max(abs(far[i] - ground[i]) for i in range(3))
        ring = [p for p in px if max(abs(p[i] - ground[i]) for i in range(3)) > 2]
        steps = sorted(max(abs(p[i] - ground[i]) for i in range(3)) for p in ring)
        typ = steps[len(steps) // 2] if steps else 0
        cover = len(ring) / len(px)
        best = best if best and best[0] >= ratio else (ratio, step, ground, far, typ, cover)
        continue
        if best is None or ratio > best[0]:
            best = (ratio, step, ground, far)
    if best:
        print(f"{th}: peak ratio {best[0]:.2f} step {best[1]} | typical step {best[4]} of 255, ring pixels {best[5]*100:.2f}% | ground {best[2]} peak {best[3]}")
