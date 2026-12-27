"""A press does its own work and nothing else's (L-general-12901): a light or dark press built the Settings window to look for a
list, the art was drawn again before the new colours were on screen, and high contrast faded every colour by itself.
Measured in the running app by tests/_press_own_work_live.js."""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return run_node(tmp_path_factory.mktemp("press-own"), "_press_own_work_live.js")


def test_light_and_dark_do_not_build_the_settings_window(seen: dict) -> None:
    assert seen["settingsBefore"] is False, "Settings was there already, so this shows nothing"
    assert seen["settingsAfter"] is False


def test_the_art_follows_the_frame_that_shows_the_new_colours(seen: dict) -> None:
    """Work in a frame's own callback runs before that frame is painted."""
    assert seen["artInFrame"] and not any(seen["artInFrame"]), seen


def test_high_contrast_changes_every_colour_in_one_step(seen: dict) -> None:
    assert seen["contrast"] == "on"
    assert seen["fading"] == 0, seen
