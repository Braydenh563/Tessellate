"""Source text: the Settings sidebar's use of the most-words rule is read from settings-pane-tools.js, because its filter runs only inside the drawn Settings pane; the rule itself is run in node and every other surface is driven.

L-general-182: every surface that reads typed words uses the word machinery.

The anything eval (2026-12-07) measured, per surface: tag suggest offered
"trip" and "travel" for "Japn trip", not #japan; the Library and graph
filters found 0 notes for "tagged japn", "jogging" and "money"; the Settings
sidebar hid every section for "bigger letters" and "colour scheme" though
"bigger" and "colour" name a group; Magic Add answered "pay rent in too
days" with a 503; the Guide answered "where is the bin" with "It's in the
bin". One coverage test per surface."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import filters, meaning
from tests._clock import SUITE_NOW, pin_clock

from tests._app_js import shared_js

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
NOW = datetime(2026, 8, 1, 12, 0)


@pytest.fixture()
def notebook(session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, SUITE_NOW)
    made = {
        "japan": manager.create_entry(session, "Japan trip: Tokyo first, then the temples", tags=["japan", "travel"]),
        "itinerary": manager.create_entry(session, "Japan itinerary, day by day", tags=["japan"]),
        "running": manager.create_entry(session, "Running log: five km along the river", tags=["fitness"]),
        "rent": manager.create_entry(session, "Rent is due on the first, budget for it", tags=["home"]),
    }
    session.commit()
    return made


def test_the_library_filter_reads_a_slip_in_a_tag_name(session, notebook):
    found = filters.resolve(session, filters.read("tagged japn", NOW)["filters"], NOW)
    assert set(found) == {notebook["japan"].id, notebook["itinerary"].id}


@pytest.mark.parametrize(("said", "want"), [("jogging", "running"), ("money", "rent")])
def test_the_library_filter_finds_a_related_word(session, notebook, said, want):
    assert notebook[want].id in filters.by_words(session, said)


def test_tag_suggest_reads_a_slip_as_the_tag_it_meant(session, notebook):
    from tessellate.ai import tagging

    assert "japan" in tagging.suggest(session, "Japn trip next spring, book the ryokan", have=[])


@pytest.mark.parametrize("said", ["pay rent in too days", "pay rent in to days"])
def test_magic_add_reads_too_days_as_two(said):
    from tessellate.ai import reminder_parser

    parsed = reminder_parser.read_by_rule(said, NOW)
    assert parsed is not None
    assert parsed["due_at"].date() == datetime(2026, 8, 3).date()


def test_the_guide_says_where_the_bin_is_not_that_it_is_in_the_bin():
    from tessellate.ai import help_chat, wiring
    from tests.fakes import FakeOllama

    wiring.register()
    said = help_chat.answer("where is the bin", None, FakeOllama(running=False))["content"]
    assert not said.startswith("It's in the bin")
    assert "Include the bin" in said.split("\n")[0]


def _page(queries: list[tuple[str, str]]) -> list[bool]:
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    script = f"""
const vm = require("vm");
const table = {json.dumps(meaning.table())};
const ctx = {{ apiJson: () => Promise.resolve(table), document: {{ dispatchEvent() {{}} }}, Event, console }};
ctx.window = ctx;
ctx.escapeForFind = escapeForFind;
vm.createContext(ctx);
vm.runInContext(require("fs").readFileSync({json.dumps(str(JS / "meaning.js"))}, "utf8"), ctx);
(async () => {{
  vm.runInContext("meaningAsk()", ctx);
  await new Promise((r) => setTimeout(r, 20));
  const out = [];
  for (const [q, text] of {json.dumps(queries)}) out.push(vm.runInContext(`meaningHolds(meaningAlts(${{JSON.stringify(q)}}), ${{JSON.stringify(text)}}, true)`, ctx));
  process.stdout.write(JSON.stringify(out));
}})();
"""
    done = subprocess.run([node, "-e", shared_js() + script], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_settings_search_holds_most_words_not_every_word():
    """A word that names no group and is held nowhere ("letters", "scheme")
    does not hide the section the other word names."""
    assert _page([
        ("bigger letters", "appearance text size and density"),
        ("colour scheme", "theme accent colour"),
        #: Two words each naming a group: both are still asked for.
        ("bigger bin", "appearance text size and density"),
        #: One word alone is still every word.
        ("letters", "appearance text size and density"),
    ]) == [True, True, False, False]


def test_the_settings_sidebar_uses_the_most_words_rule():
    source = (JS / "settings-pane-tools.js").read_text(encoding="utf-8")
    assert "meaningHolds(alts, text, true)" in source
