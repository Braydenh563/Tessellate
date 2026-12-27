"""The local usage ledger and simple mode (WORLD_CLASS_PLAN H9, row 27).

The ledger counts feature names on this computer only; its gate is "a
feature unused for ninety days is listed, and the palette's top five are the
five most used". Simple mode hides what a new person does not need and
leaves every hidden place reachable from the palette.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest

from tessellate.core import clock, deps, usage

ROOT = Path(__file__).resolve().parents[1]


def test_counts_are_kept_and_most_used_come_first(client):
    for _ in range(3):
        client.post("/usage", json={"features": ["tab:notes", "cmd:new-note"]})
    client.post("/usage", json={"features": ["tab:chat"]})
    body = client.post("/usage/summary", json={"known": []}).json()
    assert [f["name"] for f in body["features"]][:3] == ["cmd:new-note", "tab:notes", "tab:chat"]
    assert body["features"][0]["count"] == 3


def test_a_feature_unused_for_ninety_days_is_listed(app_state):
    data = deps.get_config().data_dir
    old = clock.today() - timedelta(days=120)
    usage.record(data, ["tab:graph"], today=old)
    usage.record(data, ["tab:notes"])
    body = usage.summary(data, known=["tab:graph", "tab:notes", "tab:timeline"])
    assert body["unused"] == ["tab:graph", "tab:timeline"]


def test_nothing_typed_can_ride_in_a_name(client):
    sent = client.post("/usage", json={"features": ["tab:notes", "my password is hunter2", "x" * 80, "Cmd:Upper"]}).json()
    assert sent["counted"] == 1
    names = [f["name"] for f in client.post("/usage/summary", json={"known": []}).json()["features"]]
    assert names == ["tab:notes"]


def test_clear_forgets_every_count(client):
    client.post("/usage", json={"features": ["tab:notes"]})
    cleared = client.delete("/usage").json()
    assert cleared == {"cleared": True}
    summary = client.post("/usage/summary", json={"known": []}).json()
    assert summary["features"] == []


def test_the_ledger_is_never_sent_anywhere():
    """The page posts only to this app's own `/usage`; nothing else names it."""
    js = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend" / "js").glob("*.js"))
    assert re.findall(r"(?:fetch|api)\(\"(/usage[^\"]*)\"", js) == ["/usage"]
    assert "usage.json" not in (ROOT / "src" / "tessellate" / "core" / "privacy_http.py").read_text(encoding="utf-8")


def test_simple_mode_hides_three_tabs_and_keeps_four():
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert ':root[data-simple="on"] #tab-bar button[role="tab"][data-extra]' in css
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    bar = re.findall(r'<button role="tab" id="tab-btn-\w+" data-tab="(\w+)"([^>]*)', html)
    assert {name for name, rest in bar if "data-extra" in rest} == {"graph", "timeline", "reminders"}
    assert [name for name, rest in bar if "data-extra" not in rest] == ["dashboard", "notes", "library", "chat"]
    boot = (ROOT / "frontend" / "js" / "theme-boot.js").read_text(encoding="utf-8")
    assert 'localStorage.getItem("simpleMode") === "1"' in boot


def test_capture_from_anywhere_opens_the_running_app(monkeypatch):
    """`memorymap --capture` opens capture.html on the running copy, and says
    so plainly when nothing is running."""
    import tessellate.__main__ as entry
    from tessellate.core import instance_lock

    class Lock:
        port = 8123
        token = "t"

    #: A copy too old to hand out tickets: the plain address (tests/test_launch_proof.py has the ticketed one).
    monkeypatch.setattr(instance_lock, "request_tickets", lambda _lock: [])

    opened = []
    monkeypatch.setattr(entry, "_existing_instance", lambda: ("live", Lock()))
    monkeypatch.setattr("webbrowser.open", lambda url, new=0: opened.append(url))
    assert entry._capture() == 0
    assert opened == ["http://127.0.0.1:8123/capture.html"]
    monkeypatch.setattr(entry, "_existing_instance", lambda: ("none", None))
    assert entry._capture() == 1


def test_the_capture_page_saves_through_the_quick_note_and_names_its_command(client):
    from tessellate import __version__

    html = (ROOT / "frontend" / "capture.html").read_text(encoding="utf-8")
    assert set(re.findall(r'\?v=([^"]+)"', html)) == {__version__}
    assert "<script>" not in html and '<script src="/js/capture.js?v=' in html
    js = (ROOT / "frontend" / "js" / "capture.js").read_text(encoding="utf-8")
    env = (ROOT / "frontend" / "js" / "capture-env.js").read_text(encoding="utf-8")
    assert "createNoteSafely({" in js and '"X-Auth-Token"' in env  # the Quick note's own save, signed in
    command = client.get("/capture/command").json()["command"]
    assert command.endswith("--capture")


def test_restore_puts_cleared_counts_back_and_summary_names_its_start(client):
    client.post("/usage", json={"features": ["tab:notes", "tab:notes"]})
    before = client.post("/usage/summary", json={"known": []}).json()
    assert before["since"] == clock.today().isoformat()
    client.delete("/usage")
    emptied = client.post("/usage/summary", json={"known": []}).json()
    assert emptied["features"] == []
    sent = client.post("/usage/restore", json={"features": [*before["features"], {"name": "bad name!", "count": 5}]}).json()
    assert sent["restored"] == 1
    after = client.post("/usage/summary", json={"known": []}).json()
    assert [(f["name"], f["count"]) for f in after["features"]] == [("tab:notes", 2)]


def test_the_unused_line_claims_ninety_days_only_for_a_notebook_that_old():
    """The unused line claims ninety days only for a notebook that old: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = (ROOT / "frontend" / "js" / "usage-ledger.js").read_text(encoding="utf-8")
    assert "summary.since" in text and '"Not used yet"' in text
    assert '"/usage/restore"' in text and 'offerUndo("Clear usage counts"' in text


def _source(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def _labels(commands: list[dict]) -> list[str]:
    """Run the real `usageLabels` against a palette of `commands`."""
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    script = (
        "const vm = require('vm'); const fs = require('fs');"
        f"const commands = {json.dumps(commands)};"
        "const ctx = { onSurface() {}, lazyScript: async () => {},"
        " document: { querySelector: () => null, addEventListener() {} }, tabBarOrder: { names: () => ['notes'] },"
        " paletteCommands: () => commands }; ctx.window = ctx; vm.createContext(ctx);"
        "const nav = fs.readFileSync('frontend/js/navigation-late.js', 'utf8');"
        "const from = nav.indexOf('function usageFeatureName');"
        "vm.runInContext(nav.slice(from, nav.indexOf('\\n  }\\n', from) + 5), ctx);"
        "vm.runInContext(fs.readFileSync('frontend/js/usage-ledger.js', 'utf8'), ctx);"
        "ctx.usageLabels().then((labels) => console.log(JSON.stringify(Object.keys(labels))));"
    )
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_go_to_row_for_a_counted_tab_is_not_a_second_feature():
    """"Go to Notes" showed as unused while the Notes tab was used daily."""
    names = _labels(
        [
            {"label": "ph:note-pencil Go to Notes", "tab": "notes"},
            {"label": "ph:file-text Go to Documents", "tab": "documents"},
            {"label": "ph:magnifying-glass-plus Zoom in"},
        ]
    )
    assert "tab:notes" in names and "cmd:go-to-notes" not in names
    #: Documents is no counted tab, so its row is the only way it is counted.
    assert "cmd:go-to-documents" in names and "cmd:zoom-in" in names


def test_what_you_use_draws_tiles_that_open_and_chips_not_run_on_lines():
    """Read as source text: the drawing needs a real browser (measured there)."""
    ledger = _source("usage-ledger.js")
    assert "statsCard.tiles(" in ledger and "statsCard.chips(" in ledger
    assert "closeSettingsModal()" in ledger and "statsCard.openFeature(" in ledger
    assert '.join(" · ")' not in ledger and '.join(", ")' not in ledger
    stats = _source("statistics.js")
    for helper in ("tiles: statsTiles", "chips: statsChips", "openFeature: statsOpenFeature"):
        assert helper in stats
    assert "Show all (" in stats and "Show fewer" in stats


def test_health_and_hardware_readings_are_tiles():
    """Read as source text: the drawing needs a real browser (measured there)."""
    health = _source("settings-health.js")
    assert health.count("statsCard.tiles(") == 3
    assert "statsCard.tiles(" in _source("settings-models.js")
    page = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    for element in ("health-counts", "health-search", "health-latency"):
        assert f'<div class="setting-control muted stats-wide" id="{element}">' in page
        # Full width under its name: beside it, thirteen kinds stood right-aligned in two columns (owner, 2026-12-22).
        row = page[page.rindex('<div class="setting-row', 0, page.index(f'id="{element}"')) :]
        assert row.startswith('<div class="setting-row setting-row-stack">'), element
