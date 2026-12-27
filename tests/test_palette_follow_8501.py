"""Source text: the wiring into the first paint, the pickers and the reset is what a browser would have to show.

Colours that change with the time of day or the season (L-ui-modernisation-8501).

The clock half of theme-boot.js (between `FOLLOW BEGIN` and `FOLLOW END`) is run under node with a fixed date."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text
from tests._repo_files import ROOT

JS = ROOT / "frontend" / "js"
BOOT = (JS / "theme-boot.js").read_text(encoding="utf-8")
SETTINGS = (JS / "settings.js").read_text(encoding="utf-8")


def _run(body: str) -> object:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    late = (ROOT / "frontend/js/settings-appearance.js").read_text(encoding="utf-8")  # what comes next, which only that page says
    late = late[late.index("  function followNext(") :].split("\n  }\n", 1)[0] + "\n  }\n"
    pure = BOOT[BOOT.index("// FOLLOW BEGIN") : BOOT.index("// FOLLOW END")] + late
    done = subprocess.run(["node", "-e", pure + body], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _at(kind: str, stamp: str, south: bool = False) -> str:
    return _run(f"console.log(JSON.stringify(followPalette({kind!r}, new Date({stamp!r}), {json.dumps(south)})))")


@pytest.mark.parametrize(
    "hour,want",
    [("04:59", "night"), ("05:00", "morning"), ("09:59", "morning"), ("10:00", "day"), ("17:00", "evening"), ("20:59", "evening"), ("21:00", "night")],
)
def test_the_time_of_day_picks_a_palette_for_each_part(hour, want):
    parts = _run("console.log(JSON.stringify(Object.fromEntries(FOLLOWS.day.map(([, id, say]) => [say, id]))))")
    assert _at("day", f"2026-03-10T{hour}:00") == parts[want]


@pytest.mark.parametrize("day,north,south", [("03-01", "spring", "autumn"), ("06-01", "summer", "winter"), ("11-30", "autumn", "spring"),
                                             ("12-01", "winter", "summer"), ("02-28", "winter", "summer")])
def test_the_season_turns_on_the_first_of_the_month_and_south_is_half_a_year_on(day, north, south):
    parts = _run("console.log(JSON.stringify(Object.fromEntries(FOLLOWS.season.map(([, id, say]) => [say, id]))))")
    assert _at("season", f"2026-{day}T12:00:00") == parts[north]
    assert _at("season", f"2026-{day}T12:00:00", True) == parts[south]


def test_following_nothing_changes_nothing():
    assert _at("", "2026-03-10T12:00:00") == ""
    assert _at("moon", "2026-03-10T12:00:00") == ""


def test_the_next_change_is_said():
    got = _run("console.log(JSON.stringify(followNext('day', new Date('2026-03-10T22:00:00'), false)))")
    assert got["at"] == "05:00" and got["id"] == _at("day", "2026-03-11T05:00:00")
    got = _run("console.log(JSON.stringify(followNext('season', new Date('2026-12-27T12:00:00'), false)))")
    assert got["at"] == "1 March" and got["id"] == _at("season", "2027-03-01T12:00:00")


def test_every_palette_followed_exists():
    """The palettes themselves are contrast-checked in both modes by test_palette_contrast_8501."""
    ids = set(re.findall(r'^    id: "([a-z]+)",', SETTINGS.split("const PALETTES = [", 1)[1].split("\n];", 1)[0], re.M)) | {"default"}
    used = _run("console.log(JSON.stringify(Object.values(FOLLOWS).flat().map(([, id]) => id)))")
    assert set(used) <= ids, set(used) - ids
    assert len(set(used)) >= 7


def test_it_is_worn_from_the_first_paint_and_by_every_later_reading():
    assert 'followPalette(pref("palette-follow", "")' in BOOT and "followed() ||" in BOOT
    active = SETTINGS.split("function activePalette()", 1)[1].split("\n}", 1)[0]
    assert 'LOOK.follow(appearancePref("palette-follow"))' in active


def test_choosing_colours_by_hand_stops_the_following():
    apply = app_js_text().split("function applyPalette(id, remember", 1)[1].split("\n}", 1)[0]
    assert 'prefs.remove("palette-follow")' in apply
    assert 'prefs.remove("palette-follow")' in (JS / "settings-late.js").read_text(encoding="utf-8")


def test_the_key_is_part_of_a_look_and_reset_with_colour():
    assert '"palette-follow"' in (JS / "ai-tools.js").read_text(encoding="utf-8")
    assert '"palette-follow": oneOf(["day", "season"])' in (JS / "settings-looks.js").read_text(encoding="utf-8")
    assert '"palette-dark", "palette-follow"' in (JS / "settings-appearance.js").read_text(encoding="utf-8")
