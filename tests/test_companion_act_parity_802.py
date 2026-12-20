"""Source text: the act tables are data in two languages, so the join is read from the source, not run.

L-general-802: the in-app act table (frontend/js/avatars-acts.js) and the desk's (overlay behaviour.py and its
prop and extras tables) are two tables joined only by `companion-catalogue.json`. This reads all three: every in-app act
has a catalogue row; each row's desk names exist; run lengths agree with the row's range; the sleepy mood boosts acts the
catalogue boosts; the sleep timers are stated. Differences that are intended sit in the allowlists below, each with its reason.
Source text of the JS (no browser); the desk side is imported."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from tessellate.core.overlay import behaviour as bh  # noqa: E402
from tessellate.core.overlay import catalogue, engine_consts, extras, props  # noqa: E402

JS = (Path(__file__).resolve().parents[1] / "frontend/js/avatars-acts.js").read_text()


def _table(name: str) -> str:
    i = JS.index(f"const {name} = {{")
    return JS[i : JS.index("\n  };", i)]


APP_ACTS = {m[1]: int(m[2]) / 1000 for m in re.finditer(r"^\s{4}(\w+): \{ ms: (\d+),", _table("NAME_MARK_BUDDY_ACTS"), re.M)}
APP_SLEEPY = {m[1]: float(m[2]) for m in re.finditer(r"(\w+): ([\d.]+)", re.search(r"sleepy: \{([^}]*)\}", _table("NAME_MARK_BUDDY_MOODS"))[1])}


def _desk_seconds() -> dict[str, tuple[float, float]]:
    out = {k: a.seconds for k, a in bh.ACTIVITIES.items()}
    out.update({k: v[1].seconds for k, v in props.PROP_ACTS.items()})
    out.update({k: v[1].seconds for k, v in props.SPELL_ACTS.items()})
    out.update({k: v[0].seconds for k, v in props.PLAIN_ACTS.items()})
    out.update({k: a.seconds for k, a in extras.REACT_ACTS.items()})
    return out


def _rows() -> dict[str, list[dict]]:
    by_app: dict[str, list[dict]] = {}
    for e in catalogue.entries():
        for n in (e.get("app") or {}).get("names", []):
            table, _, name = n.partition(":")
            if table == "acts":
                by_app.setdefault(name, []).append(e)
    return by_app


# The in-app run is a short expression of the act (a blink is a lid, a hide is a flinch), not the desk's longer one.
APP_LENGTH_ALLOWED = {
    "blink": "in-app blink is one lid (0.7 s); the desk's slow_blink is the held kind",
    "wave": "in-app wave is a hand lift (2.6 s); the desk's wave_idle ends sooner",
    "scratch": "in-app scratch runs its full loop (3.2 s); the desk's stops at 2.6",
    "shift": "in-app weight shift is the quick one (1.8 s); the desk's settles longer",
    "hide": "in-app hide holds behind a panel edge (3.6 s); the desk's cover_eyes is a gesture",
}
def test_app_table_parsed():
    assert len(APP_ACTS) >= 40 and "nap" in APP_ACTS and set(APP_SLEEPY) >= {"yawn", "nap", "sloth"}


def test_every_app_act_has_a_catalogue_row_and_every_desk_name_exists():
    rows, desk = _rows(), _desk_seconds()
    assert [a for a in APP_ACTS if a not in rows] == []
    missing = [(a, n.partition(":")[2]) for a, es in rows.items() for e in es for n in (e.get("desk") or {}).get("names", [])
               if n.startswith("acts:") and n.partition(":")[2] not in desk]
    assert missing == []


def test_app_run_lengths_inside_the_catalogue_range():
    rows = _rows()
    bad = {}
    for a, secs in APP_ACTS.items():
        for e in rows.get(a, []):
            lo, hi = e["seconds"]
            built = [n for n in (e.get("desk") or {}).get("names", []) if n.startswith("acts:")]
            if built and not lo - 1e-9 <= secs <= hi + 1e-9:
                bad[a] = secs
    assert set(bad) == set(APP_LENGTH_ALLOWED), bad


def test_desk_run_lengths_inside_the_catalogue_range():
    rows, desk = _rows(), _desk_seconds()
    bad = set()
    for a, es in rows.items():
        for e in es:
            lo, hi = e["seconds"]
            for n in (e.get("desk") or {}).get("names", []):
                name = n.partition(":")[2]
                if n.startswith("acts:") and name in desk and not (lo - 1e-9 <= desk[name][0] and desk[name][1] <= hi + 1e-9):
                    bad.add(a)
    assert bad == set(), bad


def test_sleepy_mood_boosts_only_acts_the_catalogue_boosts():
    # Direction, not size: the in-app multipliers (3) and the row's (1.6 to 2.5) differ by design, the app's own table is
    # coarser. Every act the app boosts when sleepy is boosted on the desk's row too, and `hop` is damped, never boosted.
    boosted_row = {n.partition(":")[2] for e in catalogue.entries() if e.get("kind") == "idle_act" and (e.get("mood") or {}).get("sleepy", 1) > 1
                   for n in (e.get("app") or {}).get("names", []) if n.startswith("acts:")}
    assert {a for a, w in APP_SLEEPY.items() if w > 1} <= boosted_row
    assert APP_SLEEPY["hop"] < 1


def test_sleep_timers_are_stated():
    # In-app: drowsy at 3 minutes, asleep at 8 (idle, no input). Desk: SLEEP_AFTER 60 s picks the sleep act for a roamer
    # that has rested little, so it sleeps first by design (it has no keyboard to be away from). Moved on purpose, not by drift.
    drowsy, asleep = int(re.search(r"NMB_DROWSY_MS = (\d+) \* 60 \* 1000", JS)[1]), int(re.search(r"NMB_SLEEP_MS = (\d+) \* 60 \* 1000", JS)[1])
    assert (drowsy, asleep) == (3, 8)
    assert engine_consts.SLEEP_AFTER == 60.0
