"""Source text: the sums run in node, but what wires them (a tap, a filter kept over a reload, the paper) needs a
browser and is measured by scratchpad/ui-sweeps/calyear.js.

The Timeline calendar's year: every day in the colour of what most of it was about.

The rules that colour a day are run in node; what only a page shows is pinned by the line that does it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests import _js_scope
from tests._app_js import JS_DIR, frontend_text

CSS = JS_DIR.parent / "css"
node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _js(name: str) -> str:
    return _js_scope.unwrapped((JS_DIR / name).read_text(encoding="utf-8"))


def _fn(source: str, name: str) -> str:
    match = re.search(rf"^( *)(?:async )?function {name}\(.*?^\1\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


YEAR = _js("timeline-cal-year.js")
CALENDAR = _js("timeline-calendar.js")


def _run(body: str):
    head = "\n".join(
        [
            *(re.search(rf"^ *const {name} = .*$", YEAR, re.M).group(0) for name in ("STEPS", "level")),
            *(_fn(YEAR, name) for name in ("namesOf", "tally", "leading")),
            "const row = (category, tags = []) => ({ category, tags });",
        ]
    )
    script = f"{head}\nprocess.stdout.write(JSON.stringify((() => {{ {body} }})()));"
    env = {"TZ": "UTC", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/node22/bin"}
    return json.loads(subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, check=True, env=env).stdout)


@node
def test_a_day_takes_the_category_most_of_it_carries():
    assert _run("return leading([row('Work'), row('Cooking'), row('Cooking')], 'category', '', ['Work', 'Cooking'])") == "Cooking"


@node
def test_between_two_as_common_the_rarer_one_in_the_year_names_the_day():
    assert _run("return leading([row('Work'), row('Travel')], 'category', '', ['Work', 'Cooking', 'Travel'])") == "Travel"


@node
def test_a_day_of_reminders_or_unfiled_notes_has_no_category():
    assert _run("return leading([row(''), row('Uncategorised')], 'category', '', [])") == ""


@node
def test_a_filter_colours_its_days_alike():
    assert _run("return leading([row('Work'), row('Work'), row('Cooking')], 'category', 'Cooking', [])") == "Cooking"


@node
def test_the_key_lists_the_largest_first_by_category_or_tag_and_nothing_else():
    rows = "[row('Work', ['q3']), row('Work', ['q3', 'team']), row('', []), row('Home', ['team', 'q3'])]"
    assert _run(f"return tally({rows}, 'category')") == [["Work", 2], ["Home", 1]]
    assert _run(f"return tally({rows}, 'tag')") == [["q3", 3], ["team", 2]]
    assert _run(f"return tally({rows}, 'thread')") == _run(f"return tally({rows}, 'none')") == []


@node
def test_a_day_deepens_in_four_fixed_steps():
    assert _run("return [0, 1, 2, 3, 4, 5, 80].map(level)") == [0, 1, 2, 3, 3, 4, 4]


def _date(name: str, args: str):
    script = f"const timelineCalDate = (key) => new Date(`${{key}}T00:00:00`);\n{_fn(CALENDAR, name)}\nprocess.stdout.write(JSON.stringify({name}({args})));"
    return json.loads(subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, check=True).stdout)


@node
def test_a_year_runs_from_its_first_day_to_its_last():
    assert _date("timelineCalRange", "'year', '2024-02-29'") == ["2024-01-01", "2024-12-31"]


def test_every_width_can_reach_the_year_and_come_back():
    assert 'const TIMELINE_CAL_SPANS = ["year", "month", "week", "day"];' in CALENDAR
    assert 'if (timelineCal.span === "year") return "year";' in _fn(CALENDAR, "timelineCalSpan")
    head = _fn(CALENDAR, "timelineCalHead")
    # Intent moved (L-timeline-11156): a phone has a week too, so the one button became one menu of the three.
    assert "phone ? timelineCalSpanPick(span)" in head
    assert 'of ["week", "month", "year"]' in _fn(CALENDAR, "timelineCalSpanPick")
    assert 'unit === "year" ? 12 : 1' in _fn(CALENDAR, "timelineCalMove")


def test_a_reminder_sent_to_the_calendar_is_never_shown_as_a_shade():
    assert "timelineCalNearer();" in _fn(CALENDAR, "timelineCalendarOn")
    assert "timelineCalNearer();" in _fn(CALENDAR, "timelineCalendarReminders")
    assert "prefs.set" not in _fn(CALENDAR, "timelineCalNearer"), "the stored choice is the reader's"


def test_a_day_is_the_calendars_own_stop_with_its_facts_in_words():
    day = _fn(YEAR, "dayCell")
    assert '"timeline-cal-stop"' in day and "dataset.calDay = key" in day, "the calendar's keys, press and double click are the year's"
    assert 'setAttribute("aria-label"' in day and "facts(rows.length, lead)" in day, "colour is not the only signal"
    assert "timelineShowOnly(" in _fn(YEAR, "key"), "the key is the Show filter, not a second one"


def test_a_phone_month_holds_still_under_a_tap():
    """The press shrink made the name the box of its own stretched target: the finger came up on the month and nothing opened."""
    css = (CSS / "timeline-calendar-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.timeline-cal-yearname:active \{([^}]*)\}", css)
    assert rule and "transform: none" in rule.group(1) and "position: static" in rule.group(1)


def test_t_on_a_calendar_day_does_not_also_open_the_chord_guide():
    wiring = _js("settings-wiring.js")
    arm = wiring[: wiring.index("tabJumpArmedAt = performance.now();")]
    assert "chordKeyFree(e)" in arm[arm.rindex("} else if (") :]
    assert "const chordKeyFree = (e) => !e.metaKey && !e.altKey && !e.defaultPrevented;" in wiring


def test_the_graphs_part_of_the_map_notice_leaves_with_the_graph():
    assert re.search(r'toast\("Showing part of the map\.[^"]*", "info"', _js("graph-canvas-pane.js"))


def test_an_open_board_stands_in_from_both_edges_alike():
    css = (CSS / "board-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"#library-view-whiteboard:not\(\.wb-fullscreen\):has\(> #wb-canvas-view:not\(\.hidden\)\) \{([^}]*)\}", css).group(1)
    assert "width: calc(100% + 2 * var(--ring-room));" in rule and "margin-right: calc(-1 * var(--ring-room));" in rule


def test_a_filter_the_feed_does_not_hold_is_kept_while_the_calendar_shows_it() -> None:
    """The key can name a category from a year the feed has not read: a reload cleared it and left the Show menu blank."""
    text = frontend_text("timeline.js")
    # The check is a step of its own now, so the load must still take it, after the rows it reads are in.
    assert "timelineOpenKey = null;\n  timelineRenders.dropFilter();" in _fn(text, "renderTimeline")
    drop = text[text.index("timelineRenders.dropFilter = () => {") :]
    assert "|| timelineFilterOnCalendar()) return;" in drop[: drop.index("\n};\n")]
    options = _fn(text, "fillTimelineBandOptions")
    # Under a search too (2026-12-27): the rows are the search's own now, so a filter they lack is still the one chosen.
    assert "if (timelineQuery.words() || timelineFilterOnCalendar()) select.appendChild(new Option(timelineFilter, timelineFilter));" in options
    assert "fillTimelineBandOptions();" in _fn(text, "timelineShowOnly")


def test_a_year_says_only_what_it_shows() -> None:
    summary = _fn(YEAR, "summary")
    assert summary.index("if (!day.rows.length) continue;") < summary.index("filled += 1;"), "a night past midnight is not a day with something"
    assert '", week by week"' in _fn(YEAR, "monthOf") and "(min-width: 1024px)" in YEAR
    assert "day?.page ? [day.page] : []" in frontend_text("print-lists.js"), "a coloured day is on the paper too"


def test_a_year_cut_short_says_where_it_starts_and_a_filtered_one_that_nothing_matches() -> None:
    """Rows come newest first: 12,000 in a year left January and February looking empty (review, 2026-12-26)."""
    summary = _fn(YEAR, "summary")
    assert "timelineCal.readTo" in summary and "this starts at" in summary
    assert '"Nothing matches" : "Nothing here"' in summary
    fetch = _fn(CALENDAR, "timelineCalFetch")
    assert fetch.index("const readTo = more") < fetch.index("rows.push(...coming"), "a repeat's later day is not where the reading stopped"
    assert 'span === "year" ? TIMELINE_CAL_YEAR_PAGES : TIMELINE_CAL_PAGES' in CALENDAR


def test_a_days_number_reads_on_any_colour_a_reader_picks() -> None:
    """#000000 gave 2.55:1 in light and #ffffff 1.86:1 in dark; the held lightness gives 4.5:1 on all 216 web colours."""
    css = (CSS / "timeline-calendar-lazy.css").read_text(encoding="utf-8")
    for held in ("max(l, 0.55)", "min(l, 0.62)"):
        assert css.count(f"background: oklch(from var(--swatch) {held} c h / ") == 4, held


def test_the_key_of_a_year_by_tag_does_not_promise_colours() -> None:
    assert """look.group === "category" ? "What the colours mean" : "The year's tags\"""" in _fn(YEAR, "key")
