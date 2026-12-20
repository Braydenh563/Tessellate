"""Source text: the pane and the loops are lazy templates and a page-side script, so their wiring is read from the files.
L-general-997: a Low power section (what runs on battery and on mains), and the ring and
orbit loops resting when idle on any power."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessellate.core import deps, power

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


@pytest.fixture(autouse=True)
def _fresh_power():
    power._state.clear()
    yield
    power._state.clear()


def test_everything_is_allowed_by_default_on_either_source(client):
    for item in power.ITEMS:
        assert power.allowed(item) is True
    power.report(True)
    for item in power.ITEMS:
        assert power.allowed(item) is True


def test_a_switch_off_for_battery_holds_only_on_battery(client):
    config = deps.get_config()
    config.set_preference("power_jobs_battery", False)
    assert power.allowed("jobs") is True
    power.report(True)
    assert power.allowed("jobs") is False
    assert power.allowed("art") is True
    power.report(False)
    assert power.allowed("jobs") is True
    config.set_preference("power_warmup_mains", False)
    assert power.allowed("warmup") is False


def test_the_state_route_and_the_settings_round_trip(client):
    posted = client.post("/power/state", json={"on_battery": True})
    assert posted.status_code == 200
    assert power.on_battery() is True
    put = client.put("/preferences", json={"power_art_battery": False})
    assert put.json()["power_art_battery"] is False
    prefs = client.get("/preferences").json()
    assert all(f"power_{item}_{src}" in prefs for item in power.ITEMS for src in power.SOURCES)
    assert power.allowed("art") is False


def test_the_last_state_survives_a_restart(client):
    power.report(True)
    power._state.clear()
    assert power.on_battery() is True


def test_warm_up_and_background_passes_stand_down(client, monkeypatch):
    from tessellate.ai import janitor

    deps.get_config().set_preference("power_warmup_battery", False)
    power.report(True)

    class Ollama:
        def is_running(self):
            raise AssertionError("asked the model server while warm-up is off")

    janitor.warm_filing_model(None, Ollama())


def test_the_pass_is_skipped_with_its_reason(client):
    from tessellate.ai import autonomous

    deps.get_config().set_preference("power_jobs_battery", False)
    power.report(True)
    assert autonomous.power_hold() == "Skipped: on battery and background jobs are switched off for battery in Settings, Low power."


def test_the_pane_and_the_loops_read_it():
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    rows = (JS / "settings-rows.js").read_text(encoding="utf-8")
    for item in power.ITEMS:
        for src in power.SOURCES:
            assert f'id="pref-power-{item}-{src}"' in html
            assert f'key: "power_{item}_{src}"' in rows
    life = (JS / "atlas-life.js").read_text(encoding="utf-8")
    progress = (JS / "chat-progress.js").read_text(encoding="utf-8")
    assert 'Power?.allows("animations")' in life
    for name in ("settings.js", "dash-art.js"):
        assert 'Power.allows("art")' in (JS / name).read_text(encoding="utf-8"), name
    assert "/power/state" in progress and "chargingchange" in progress and "sendBeacon" in progress
