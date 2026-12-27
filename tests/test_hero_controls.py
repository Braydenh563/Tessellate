"""Source text: the panel, the ticker and the CSS run only in a browser, and
the sweep that measured them is not in CI.

The dashboard hero's own control and its clock's look (owner, 2026-12-22:
"a quicker way or shortcut to adjust/regenerate the persona and generated
message" and "customise the look of the time and font")."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import greeting_fact
from tessellate.api import routes_insights
from tessellate.entry.settings_apply import _HERO_LOOK, _validated_hero_look

ROOT = Path(__file__).resolve().parents[1]
HERO = (ROOT / "frontend" / "js" / "dash-hero.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "dash-hero-lazy.css").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node runs the painter")


def test_the_panel_and_the_server_offer_the_same_look():
    rows = re.findall(r'\{ key: "(\w+)",.*?options: (\[\[.*?\]\]) \}', HERO)
    offered = {key: tuple(v for v, _ in json.loads(options) if v) for key, options in rows}
    assert offered == _HERO_LOOK


def test_only_known_choices_are_stored():
    assert _validated_hero_look({"face": "mono", "size": "huge", "x": "y", "seconds": "on"}) == {
        "face": "mono",
        "seconds": "on",
    }
    assert _validated_hero_look("serif") == {}


def test_every_choice_that_is_css_has_a_rule():
    for key, values in _HERO_LOOK.items():
        if key in ("seconds", "next"):
            continue  # the ticker and the tile (test_hero_next_4815.py), not a rule
        for value in values:
            if key == "date" and value != "none":
                assert "[data-date]" in CSS
                continue
            if key == "style" and value == "dial":
                assert ".dash-dial" in CSS
                continue
            assert f'[data-{key}="{value}"]' in CSS, (key, value)


def test_the_look_travels_in_the_preferences(client):
    look = {"style": "tiles", "colour": "accent"}
    client.put("/preferences", json={"dashboard_hero": look}).raise_for_status()
    assert client.get("/preferences").json()["dashboard_hero"] == look
    assert client.get("/preferences/export").json()["preferences"]["dashboard_hero"] == look


def test_the_facts_time_is_sent_apart_so_the_page_writes_it_its_way():
    now = datetime(2026, 12, 22, 9, 0)
    fact = greeting_fact.Fact("due_today", "x is due at 6pm.", said="6pm", at=now.isoformat())
    assert fact.said in fact.text
    source = (ROOT / "frontend" / "js" / "dashboard-cards.js").read_text(encoding="utf-8")
    assert "clockOptions()" in source and "replace(cached.said, time)" in source


def test_a_late_greeting_in_another_voice_is_not_shown(monkeypatch):
    from concurrent.futures import Future

    stale: Future = Future()
    stale.set_result({"phrase": "Arr", "source": "model"})
    stale.speaks = ("Pirate", "Atlas")
    monkeypatch.setattr(routes_insights, "_GREETING_FLIGHT", {"morning": stale})
    fresh: Future = Future()
    fresh.set_result({"phrase": "New", "source": "model"})
    monkeypatch.setattr(routes_insights.jobs, "future", lambda *args: fresh)

    class Config:
        def get_preference(self, key, default=None):
            return "Coach" if key == "dashboard_persona" else default

    body = routes_insights._greeting_within(Config(), None, "morning", {"phrase": "Old", "source": "composed"})
    assert body["phrase"] == "New"


@needs_node
def test_seconds_tick_only_while_the_dashboard_shows_and_the_default_stays_a_minute():
    body = HERO[HERO.index("  function secondTicker") : HERO.index("  //: The look as data attributes")]
    script = f"""
const timers = []; let hidden = false; let ticks = 0;
global.setTimeout = (fn, ms) => {{ timers.push({{ fn, ms }}); return timers.length; }};
global.clearTimeout = () => {{}};
Date.now = () => 1000250;
const $ = () => ({{ classList: {{ contains: () => hidden }} }});
{body}
secondTicker(() => ticks++);
const first = timers.shift(); first.fn();
hidden = true; timers.shift().fn();
console.log(JSON.stringify([first.ms, ticks, timers.length]));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [755, 2, 0]
    dashboard = (ROOT / "frontend" / "js" / "dashboard.js").read_text(encoding="utf-8")
    assert "paintDashClock.look?.seconds?.(paintDashClock) || startMinuteTicker(paintDashClock)" in dashboard
    assert 'look.seconds === "on" ? secondTicker : null' in HERO


def test_a_phone_leads_with_the_position_and_tab_leaves_to_the_greeting() -> None:
    """The review of 2026-12-22: at 390 the clock is hidden until its position is Below, and that row stood sixth, under
    the fold; and Tab past the panel's end went to the top of the page."""
    js = (ROOT / "frontend/js/dash-hero.js").read_text(encoding="utf-8")
    assert """body.prepend(body.querySelector('[data-look="place"]'), note)""" in js
    assert 'event.key === "Tab"' in js
    assert ".dash-hero-menu .kebab-opener" in js


def test_the_calendars_arrows_stand_together_before_the_date() -> None:
    """After the title, Later moved 87px between Month and Day."""
    js = (ROOT / "frontend/js/timeline-calendar.js").read_text(encoding="utf-8")
    #: The day adds "Show in feed" after the title; the two arrows still open the row, side by side.
    assert "head.prepend(back, on, title, " in js


@needs_node
def test_a_refused_change_goes_back_to_what_is_stored_not_to_the_change_before_it():
    """Review 2026-12-22: two quick changes, the first refused and the second stored, and the page went back to the
    look before both while the server held the second; the next change then overwrote it."""
    save = HERO[HERO.index("  function save(look) {") : HERO.index("  function choose(key, value) {")]
    writes = HERO[HERO.index("  function writes(now) {") : HERO.index("  // --- the greeting's menu")]
    script = f"""
let prefsCache = {{ dashboard_hero: {{}} }}; let answers = []; const said = []; const undo = [];
const lookNow = () => prefsCache.dashboard_hero;
const dress = () => {{}}; const syncPanel = dress; const toast = (words) => said.push(words); toast.over = dress;
const pushRequestUndo = (name, url, verb, before, after) => undo.push([before.dashboard_hero, after.dashboard_hero]);
const apiJson = () => new Promise((done, no) => setTimeout(() => (answers.shift() ? done({{}}) : no(new Error("500"))), 1));
{writes}
let saving = Promise.resolve(); const looks = writes(() => lookNow());
{save}
(async () => {{
  answers = [false, true]; save({{ colour: "accent" }}); save({{ colour: "accent", size: "l" }}); await saving;
  const kept = lookNow(); const quiet = said.length;
  answers = [false, false]; save({{ size: "s" }}); save({{ size: "xl" }}); await saving;
  console.log(JSON.stringify({{ kept, quiet, back: lookNow(), toasts: said.length, undo }}));
}})();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    both = {"colour": "accent", "size": "l"}
    assert json.loads(out.stdout) == {"kept": both, "quiet": 0, "back": both, "toasts": 1, "undo": [[{}, both]]}
    assert "voices.end(saved, persona)" in HERO, "the greeting's voice is kept the same way"


def test_escape_closes_the_panel_from_the_select_it_opens_on():
    """The panel opens on its first select, and Escape was left to every select, open or not, so it did nothing there.
    The panel stands on the status bar: 24px over it at 1440 by 900 it covered the bar's right half."""
    assert """!event.target.closest(".select-shell")?.querySelector('[aria-expanded="true"]')""" in HERO
    panel = CSS[CSS.index("\n.dash-look {") :].split("}", 1)[0]
    assert "bottom: calc(var(--status-bar-h) + var(--space-4));" in panel
