"""Your own palette from one colour, and the colours of a picture (L-ui-modernisation-8501).

own-palette.js is pure up to its row's wiring, so node runs the shipped file and tests/_colour_model.py measures
what it makes: whatever colour is picked, the words read."""

from __future__ import annotations

import json
import random
import shutil
import subprocess

import pytest
from tests._colour_model import floor, measure, tokens
from tests._repo_files import ROOT

KINDS = ["monochromatic", "analogous", "complementary", "triadic"]
SOURCE = ROOT / "frontend" / "js" / "own-palette.js"


def run(body: str):
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = f"globalThis.LOOK={{}};eval(require('fs').readFileSync({json.dumps(str(SOURCE))},'utf8'));{body}"
    done = subprocess.run(["node"], input=script, capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_any_colour_makes_a_palette_that_reads():
    rng = random.Random(8501)
    seeds = [f"#{rng.randrange(1 << 24):06x}" for _ in range(300)]
    seeds += ["#000000", "#ffffff", "#808080", "#111111", "#eeeeee", "#ffff00", "#ffee58", "#0000ff", "#ff0000", "#00ff00"]
    made = run(f"console.log(JSON.stringify({json.dumps(seeds)}.map((s)=>{json.dumps(KINDS)}.map((k)=>LOOK.own.palette(s,k)))))")
    base = {mode: tokens("own", mode) for mode in ("light", "dark")}
    low = []
    for seed, kinds in zip(seeds, made):
        for kind, palette in zip(KINDS, kinds):
            for mode in ("light", "dark"):
                for pair, value in measure(base[mode] | palette[mode], mode).items():
                    #: The state colours are the app's own, held where a palette ships its ground.
                    if value < floor(pair) - 0.005:
                        low.append((seed, kind, mode, pair, round(value, 2)))
    assert not low, f"{len(low)} short, e.g. {low[:8]}"


def test_the_rules_are_worn_only_by_your_own_palette_and_only_for_a_proven_spec():
    good, bad = run(
        "console.log(JSON.stringify([LOOK.own.css('#35627c/analogous'),"
        "['#35627c','#35627c/x','#35627C/analogous','red/triadic','#35627c/analogous}body{x:y',null].map(LOOK.own.css)]))"
    )
    assert bad == [""] * 6
    assert good.count(':root[data-palette="own"]') == 4 and "url(" not in good
    assert tokens("own", "dark", extra=good)["--page"] != tokens("own", "light", extra=good)["--page"]


def _pixels(*blocks):
    return [c for rgb, n in blocks for _ in range(n) for c in (*rgb, 255)]


def test_a_picture_gives_its_colours_by_area_and_chroma():
    data = _pixels(((128, 128, 128), 600), ((200, 40, 40), 250), ((30, 90, 200), 120), ((40, 150, 60), 30))
    out = run(f"console.log(JSON.stringify(LOOK.own.picture({data})))")
    names = [c["name"].split()[-1] for c in out["colours"]]
    assert not out["grey"] and names[:2] == ["red", "blue"] and 3 <= len(names) <= 5, out
    assert all(len(c["hex"]) == 7 for c in out["colours"])


def test_a_grey_picture_says_so_and_offers_its_grey():
    data = _pixels(((90, 90, 90), 300), ((200, 200, 201), 500))
    out = run(f"console.log(JSON.stringify([LOOK.own.picture({data}),LOOK.own.picture([0,0,0,0])]))")
    grey, empty = out
    assert grey["grey"] and len(grey["colours"]) == 1 and "grey" in grey["colours"][0]["name"]
    assert empty == {"colours": [], "grey": True}
