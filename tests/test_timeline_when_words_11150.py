"""A range said in words in the Timeline's search finds that range (L-timeline-11150): "March 2026" and "yesterday" were
looked for as letters, so the box said nothing matched while the calendar held nine things in March."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture()
def when(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)  # Saturday 1 August 2026, noon UTC

    def ask(q: str, **params) -> dict:
        answer = client.get("/timeline/when", params={"q": q, **params})
        assert answer.status_code == 200
        return answer.json()

    return ask


@pytest.mark.parametrize(
    ("q", "since", "until", "words"),
    [
        ("March 2026", "2026-03-01", "2026-03-31", ""),
        ("yesterday", "2026-07-31", "2026-07-31", ""),
        ("last week", "2026-07-20", "2026-07-26", ""),
        ("invoices last week", "2026-07-20", "2026-07-26", "invoices"),
        ("since june", "2026-06-01", "2026-08-01", ""),
        ("after:2026-02-28 before:2026-04-01", "2026-03-01", "2026-03-31", ""),
    ],
)
def test_a_range_in_words_is_read(when, q, since, until, words):
    got = when(q)
    assert (got["since"], got["until"], got["words"]) == (since, until, words)
    assert got["when"]


def test_the_days_ahead_are_kept(when):
    """Find drops a window nothing was written in yet; the Timeline holds what is to come."""
    got = when("dentist next week")
    assert (got["since"], got["until"], got["words"]) == ("2026-08-03", "2026-08-09", "dentist")


def test_today_is_the_readers_today(when):
    assert when("today", tz=840)["since"] == "2026-08-02"
    assert when("today", tz=-840)["since"] == "2026-07-31"


@pytest.mark.parametrize("q", ["", "heat pump", "budget 2026-27 plan"])
def test_words_with_no_range_stay_words(when, q):
    assert when(q) == {"when": "", "since": None, "until": None, "words": q}


SEARCH = r"""
const boxes = { "timeline-search": { value: "" }, "timeline-scroll": { scrollTop: 9 } };
const $ = (id) => boxes[id];
const did = [];
const timelineRenders = { asked: null };
const navigator = { language: "en-GB" };
let answer = null, found = 3;
const apiJson = async (url) => { did.push("read"); return answer; };
const syncTimelineWhenChip = () => {};
const renderTimeline = async () => did.push("range");
const surfaceRecovered = () => {}, timelineBodyEmpty = () => {};
const timelineScrollToToday = () => did.push("today");
const timelineViewMode = () => "feed";
const timelineVisibleRows = () => Array(found).fill(0);
%s
(async () => {
  const say = async (text, reading, rows = 3) => {
    did.length = 0; answer = reading; found = rows; boxes["timeline-search"].value = text;
    await timelineSearch();
    return { did: [...did], asked: timelineRenders.asked && { words: timelineRenders.asked.words, since: timelineRenders.asked.since || null } };
  };
  const march = { when: "March 2026", since: "2026-03-01", until: "2026-03-31", words: "" };
  process.stdout.write(JSON.stringify({
    range: await say("March 2026", march),
    cleared: await say("", null),
    words: await say("heat", { when: "", words: "heat" }),
    away: await say("invoices", null),
    none: await say("the march of time", { ...march, words: "the of time" }, 0),
  }));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_box_applies_the_range_and_gives_it_back():
    source = frontend_text("timeline-scrubber.js")
    found = "\n".join(
        re.search(rf"^( *)async function {name}\(.*?^\1\}}", source, re.S | re.M).group(0) for name in ("timelineWhenSaid", "timelineSearch")
    )
    out = json.loads(subprocess.run(["node", "-e", SEARCH % found], capture_output=True, text=True, check=True, timeout=20).stdout)
    assert out["range"] == {"did": ["read", "range"], "asked": {"words": "", "since": "2026-03-01"}}
    #: An emptied box reads the range in Options again.
    assert out["cleared"] == {"did": ["range", "today"], "asked": None}
    #: Its words are the server's to look for over the range (L-timeline-10650): each search is one load, no more pages.
    assert out["words"] == {"did": ["read", "range"], "asked": {"words": "heat", "since": None}}
    #: The reader away: the words are looked for as they stand.
    assert out["away"]["asked"] == {"words": "invoices", "since": None}
    #: Nothing in the range for the words beside it: the whole text is looked for instead.
    assert out["none"]["asked"] == {"words": "the march of time", "since": None}


def test_the_calendar_and_the_list_ask_the_range_with_one_function():
    assert frontend_text("timeline-calendar.js").count("timelineSpanAsked(first, last)") == 1
    assert "timelineSpanAsked(said.since, said.until)" in frontend_text("timeline.js")
