"""Source text: the plain figures (you, general) get the three presence spells with props of their own.

L-chat-915: tea, stars and knit are no longer Atlas-only. Each has a `.nmp-*` prop drawn on the plain figure, a rule that shows it only during
its act, and a still pose under reduced motion; the pick and the menu no longer cut them for a figure that is not Atlas."""

from __future__ import annotations

import re

import pytest

from tests._app_js import frontend_text
from tests._css_paths import sheets

JS = frontend_text("avatars.js")
HELD = frontend_text("avatars-draw-held.js")
CSS = sheets("characters-lazy.css")
PROPS = {"tea": "mug", "stars": "skyline", "knit": "knitting"}


@pytest.mark.parametrize("act,prop", sorted(PROPS.items()))
def test_each_spell_has_a_prop_drawn_and_shown_only_during_the_act(act: str, prop: str) -> None:
    assert f"nmp nmp-{prop}" in HELD
    assert re.search(rf"#nm-buddy\.nmb-act-{act} \.nmp-{prop}\b", CSS)


def test_the_three_acts_are_plain_so_a_plain_figure_may_pick_them() -> None:
    assert re.search(r'for \(const act of \["tea", "stars", "knit"\]\) NAME_MARK_BUDDY_ACTS\[act\]\.plain = true', JS)
    assert "spec.atlas && !spec.plain" in JS


def test_reduced_motion_stills_the_arms_and_the_sky() -> None:
    assert re.search(r'data-motion="reduced"\]:not\(\[data-buddy-motion="full"\]\)\) #nm-buddy :is\(\.nmp-bell, \.nmp-skyline\)', CSS)
    assert "nmb-act-tea, .nmb-act-knit" in CSS
