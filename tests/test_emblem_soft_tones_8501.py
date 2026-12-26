"""Source text: node runs the shipped functions cut from phone-shell.js and theme-boot.js; the mark keeps the accent's strength on flat looks.

Turning favicon.svg's indigo by hue alone (HSL, saturation and lightness kept) made a neon mark on Moss, Heather and
Seaglass. Node runs the shipped functions."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
SOURCE = (JS / "phone-shell.js").read_text(encoding="utf-8")
BOOT = (JS / "theme-boot.js").read_text(encoding="utf-8")


def _palette(accent: str, palette: str) -> dict:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    body = SOURCE[SOURCE.index("const EMBLEM_COLOURS") : SOURCE.index("const emblemState")]
    look = BOOT[BOOT.index("const LOOK = {") : BOOT.index("\n};\n", BOOT.index("const LOOK = {")) + 4]
    page = "const document = { documentElement: { dataset: { palette: %s } } };" % json.dumps(palette)
    hex_rgb = "const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));"
    hue = json.dumps(accent)
    script = f"{page}\n{hex_rgb}\n{look}\n{body}\nprocess.stdout.write(JSON.stringify(LOOK.emblem({hue}) || emblemPalette({hue})));"
    done = subprocess.run(["node"], input=script, capture_output=True, text=True, timeout=60, check=True)
    return json.loads(done.stdout)


def test_the_soft_mark_takes_its_tones_from_the_accent_and_never_adds_chroma():
    colours = _palette("#55691c", "moss")
    tones = [*colours["stops"], colours["pearl"], colours["shadow"]]
    assert all(tone.startswith("oklch(from #55691c ") for tone in tones), tones
    #: The chroma is the accent's own or a share of it; nothing multiplies it up.
    for tone in tones:
        assert " c " in tone or "calc(c * 0.5)" in tone, tone


def test_the_older_looks_keep_the_mark_they_had():
    assert _palette("#4664f0", "utilitarian")["stops"] == ["#5b7cff", "#4f6df5", "#a927d8"]
    assert all(stop.startswith("hsl(") for stop in _palette("#55691c", "sage")["stops"])
