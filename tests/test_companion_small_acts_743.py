"""Three small idle acts exist on both sides: a shudder that settles, a rub of the eyes, a nod-off with a start awake.

L-general-743 (compalive-1109's precedent): each is a row of the in-app table (Atlas plays it) and a desk `Activity`, both pointed at by one catalogue entry,
1 to 5 seconds long, low in weight, and the desk's keyed pose starts and ends at rest while moving in between."""

from __future__ import annotations

import re

import pytest

from tessellate.core.overlay import behaviour as bh, catalogue

from tests._app_js import frontend_text

AVATARS = frontend_text("avatars.js")
ACTS = {"shudder": "shudder", "rubeyes": "rub_eyes", "nodoff": "nod_off"}


@pytest.mark.parametrize(("app", "desk"), sorted(ACTS.items()))
def test_the_act_is_on_both_sides_short_and_light(app: str, desk: str) -> None:
    row = re.search(rf"^  {app}: \{{ ms: (\d+), w: ([\d.]+), cool: (\d+), .*atlas: true, desk: true \}},$", AVATARS, re.M)
    assert row, app
    assert 1000 <= int(row.group(1)) <= 5000 and float(row.group(2)) <= 0.5 and int(row.group(3)) >= 240000
    act = bh.ACTIVITIES[desk]
    assert 1.0 <= act.seconds[0] <= act.seconds[1] <= 5.0
    entry = catalogue.by_desk_name()[desk]
    assert entry["app"]["names"] == [f"acts:{app}"] and entry["w"] <= 0.5
    assert entry["mood"].get("sleepy", 1) >= 1 and entry["seconds"][0] * 1000 <= int(row.group(1)) <= entry["seconds"][1] * 1000 + 1


@pytest.mark.parametrize("desk", sorted(ACTS.values()))
def test_the_desks_pose_starts_and_ends_at_rest_and_moves_between(desk: str) -> None:
    keys = bh.ACTIVITIES[desk].keys
    assert keys[0] == (0, 1, 1, 0) and keys[-1] == (1, 1, 1, 0)
    assert max(abs(k[3]) for k in keys) >= 0.02 and min(k[2] for k in keys) < 1
