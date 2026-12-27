"""Source text: the rule is which paint a cue names, a code shape the suite cannot see without a browser.

L-general-8500: a mood's cue reads on both pages (3:1), so none of them is painted a colour that only one theme can show.

Every cue is an ink stroke or a filled shape with an ink outline, and `--ink` follows the theme. The sleepy z was the one
that used Atlas's own navy line bare.
"""
import re
from pathlib import Path

CSS = Path("frontend/css")
LAZY = (CSS / "atlas-lazy.css").read_text()
TOKENS = (CSS / "00-tokens-shell.css").read_text()
SKIN = (CSS / "05-sidebars-themes.css").read_text()

#: The darkest light page and the lightest dark page a figure sits on (the light and dark paper, rounded towards the ink).
PAGES = {"light": "#eef0f5", "dark": "#181b25"}


def _rgb(hex_):
    return [int(hex_[i : i + 2], 16) for i in (1, 3, 5)]


def _lum(rgb):
    c = [v / 255 for v in rgb]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _ink():
    light, dark = re.findall(r"^  --ink: (#[0-9a-f]{6});", TOKENS, re.M)[:2]
    return {"light": _rgb(light), "dark": _rgb(dark)}


def test_the_z_cue_reads_on_both_pages():
    rule = re.search(r"\.atl-cue \.atl-cue-z \{ stroke: color-mix\(in srgb, var\(--atl-line\) (\d+)%, var\(--ink\)\);", LAZY)
    assert rule, "the z is mixed with the page's ink"
    share = int(rule[1]) / 100
    navy = _rgb(re.search(r"--atl-line: (#[0-9a-f]{6});", SKIN)[1])
    for theme, page in PAGES.items():
        ink = _ink()[theme]
        painted = [share * n + (1 - share) * i for n, i in zip(navy, ink)]
        assert _ratio(painted, _rgb(page)) >= 3, (theme, _ratio(painted, _rgb(page)))


def test_every_other_cue_is_inked_or_outlined_in_ink():
    rules = re.findall(r"^\.nm-atlas \.atl-cue \.(atl-[a-z-]+)[^{]*\{([^}]*)\}", LAZY, re.M)
    assert rules
    for name, body in rules:
        if name == "atl-cue-blush":
            continue  # the cheeks' pink sits inside the head's own silhouette, not on the page
        if not re.search(r"(?<![-\w])(fill|stroke):", body):
            continue  # a width only
        assert "var(--ink)" in body, name
