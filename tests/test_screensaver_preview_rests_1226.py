"""The screensaver's preview rests when nobody sees it (the owner's log, 2026-12-25: 150 to 440 ms of every second)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_hidden_the_preview_and_its_group_hold_every_animation():
    js, css = frontend_text("js/screensaver-settings.js"), frontend_text("css/screensaver-lazy.css")
    assert 'group.classList.toggle("is-resting", !onScreen)' in js and 'box.classList.toggle("is-resting", !inView)' in js
    rule = css[css.index(":is(#screensaver-group, #screensaver-preview).is-resting *,") :]
    assert "animation-play-state: paused" in rule[: rule.index("}")]


def test_atlas_stands_on_the_bar_with_its_feet_showing():
    """"in that wander image the companion was wrong" (the owner, 2026-12-25): its feet were under the bar's edge."""
    css = frontend_text("css/atlas-lazy.css")
    rule = css[css.index('#nm-buddy[data-perch="bar"][data-pose="stand"] .atl-figure-box {') :]
    assert "translate: 0 -10px" in rule[: rule.index("}")]
