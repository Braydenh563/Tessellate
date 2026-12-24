"""Source text: the cards, the rings and the held write are browser wiring; the pictures themselves are read from disk.

The small pictures on the scene cards are files, there for every place (the owner, 2026-12-24: "use cheaper thumbnails
or static images"), and what is slow to come says that it is loading."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

import pytest

from tests._app_js import script_file_text

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "frontend/img/scenes"
LIST = (ROOT / "frontend/js/screensaver-list.js").read_text(encoding="utf-8")
SCENES = json.loads(LIST.split("window.screensaverScenes = ", 1)[1].rstrip().rstrip(";"))
PLACES = [one["id"] for one in SCENES if one["group"] != "saver"]
HOURS = ("dawn", "day", "dusk", "night")


@pytest.mark.parametrize("scene", PLACES)
def test_every_place_has_its_picture_at_every_hour(scene: str) -> None:
    for hour in HOURS:
        data = (CARDS / f"{scene}-{hour}.webp").read_bytes()
        assert data[:4] == b"RIFF" and data[8:12] == b"WEBP", f"{scene} {hour}: run scripts/render_scene_cards.js {scene}"
        at = data.index(b"VP8 ") + 14
        assert struct.unpack("<HH", data[at:at + 4]) == (320, 180)
        assert 1000 < len(data) < 20_000


def test_no_picture_is_left_of_a_place_that_went() -> None:
    assert {path.stem.rsplit("-", 1)[0] for path in CARDS.glob("*.webp")} == set(PLACES)


def test_a_card_is_drawn_only_when_its_picture_is_missing() -> None:
    settings = script_file_text("screensaver-settings.js")
    pictures = settings.split("async function pictures()", 1)[1].split("async function preview", 1)[0]
    assert pictures.index('screensaverDo("card"') < pictures.index("if (!filed)") < pictures.index("screensaverScene.picture")
    hours = re.search(r"const HOURS = \{([^}]*)\}", settings).group(1)
    assert set(re.findall(r'"(\w+)"', hours)) <= set(HOURS)
    preview = script_file_text("bg-art-scenes.js").split("const preview = async", 1)[1]
    assert preview.index('screensaverDo("card"') < preview.index('screensaverDo("fetch"')


def test_a_look_is_saved_soon_and_a_tab_walk_is_held() -> None:
    save = script_file_text("ai-tools.js").split("function saveUiState(", 1)[1].split("async function", 1)[0]
    assert "if (LOOK_KEYS.includes(key)) saveUiState.soon = true;" in save
    assert "saveUiState.soon = false;" in save


def test_a_slow_background_and_a_slow_screensaver_say_so() -> None:
    assert 'new CustomEvent("bg-art-loading"' in script_file_text("bg-art.js")
    assert 'addEventListener("bg-art-loading"' in script_file_text("settings-appearance.js")
    control = script_file_text("screensaver-control.js")
    assert "loading(layer, rec.scene);" in control and "said?.drop();" in control
