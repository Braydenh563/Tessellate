"""A day is written one way, with its year when that is another one (L-general-8501).

A reminder on 1 December 2030 read "Sun, Dec 1": no year. `dayText` (prefs.js)
writes a day and its time; a new call that names a day and a month and no year
is refused here unless it says why the year is never needed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

TODAY = "writes today's date, which is never another year"

#: file: (how many such calls, why none of them needs the year).
NEEDS_NO_YEAR: dict[str, tuple[int, str]] = {
    "ask-chart.js": (1, "an axis tick; the bar's own words carry the year"),
    "birthdays.js": (1, "the next time a birthday comes round, never more than a year ahead"),
    "dashboard.js": (1, TODAY),
    "intl-warm.js": (1, "warms the formatter and shows nothing"),
    "screensaver-quiet.js": (2, "today's date, and the next full or new moon"),
    "screensaver-savers.js": (1, TODAY),
    "screensaver.js": (1, TODAY),
    "timeline.js": (1, "the this-year half of a pair that picks by the year"),
}

_CALL = re.compile(r"(?:\.toLocale(?:Date)?String|Intl\.DateTimeFormat)\(")


def _arguments(source: str, start: int) -> str:
    depth = 0
    for at in range(start, len(source)):
        depth += {"(": 1, ")": -1}.get(source[at], 0)
        if not depth:
            return source[start:at + 1]
    return source[start:]


def yearless(source: str) -> list[int]:
    """The lines that write a day of a month and can never say which year."""
    found = []
    for call in _CALL.finditer(source):
        said = _arguments(source, call.end() - 1)
        if re.search(r"\bday:", said) and re.search(r"\bmonth\b", said) and not re.search(r"\byear\b|dateStyle", said):
            found.append(source.count("\n", 0, call.start()) + 1)
    return found


def test_the_lint_sees_one():
    assert yearless('a.toLocaleDateString(undefined, { day: "numeric", month: "short" })') == [1]
    assert yearless('x\nnew Intl.DateTimeFormat([], {\n day: "numeric",\n month: "long" })') == [2]
    assert not yearless('a.toLocaleDateString(undefined, { day: "numeric", month: "short", year })')


def test_a_day_names_its_year_when_it_is_another_one():
    found = {path.name: lines for path in sorted(JS_DIR.glob("*.js")) if (lines := yearless(path.read_text(encoding="utf-8")))}
    new = {name: lines for name, lines in found.items() if len(lines) > NEEDS_NO_YEAR.get(name, (0, ""))[0]}
    assert not new, f"write these with dayText (prefs.js), which adds the year: {new}"
    spare = {name for name, (count, _) in NEEDS_NO_YEAR.items() if count > len(found.get(name, []))}
    assert not spare, f"lower or drop these allowances: {spare}"


def _cut(name: str, head: str, end: str) -> str:
    source = (JS_DIR / name).read_text(encoding="utf-8")
    start = source.index(head)
    return source[start:source.index(end, start) + len(end)]


def _run(script: str) -> list:
    ran = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=30, env={"TZ": "UTC", "LANG": "en_GB.UTF-8"})
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


@needs_node
def test_the_formatter_names_the_year_only_when_it_is_another_one():
    day = _cut("prefs.js", "clockOptions.day = ", "\n};")
    days = _cut("prefs.js", "clockOptions.days = ", "\n};")
    got = _run(f"""
        const clockOptions = () => ({{}});
        {day}
        {days}
        const year = new Date().getFullYear();
        const words = {{ day: "numeric", month: "short" }};
        const out = [year, year + 4].map((y) => clockOptions.day(new Date(y, 11, 1), words));
        out.push(...[year, year + 4].map((y) => clockOptions.days(words).format(new Date(y, 11, 1))));
        out.push(clockOptions.day(null, words), String(year + 4));
        console.log(JSON.stringify(out));
    """)
    here, far, listed_here, listed_far, none, year = got
    assert year in far and year in listed_far and str(int(year) - 4) not in here + listed_here and not none, got


def _relative():
    return "\n".join(_cut("shell-reminders.js", f"function {name}(", "\n}") for name in ("relativeWhen", "relativeDays", "relativeSpan"))


@needs_node
def test_a_day_away_is_counted_in_days_and_not_in_hours():
    """Saturday 23:00: ten on Monday morning is two days on, though only 35 hours."""
    got = _run(f"""
        const parseServerTime = (iso) => new Date(iso);
        {_relative()}
        const now = new Date(2026, 11, 26, 23, 0).getTime();
        Date.now = () => now;
        const at = (day, hour) => relativeWhen(new Date(2026, 11, day, hour).toISOString());
        console.log(JSON.stringify([at(27, 10), at(27, 23), at(28, 10), at(29, 9), at(25, 9), at(24, 23), at(33, 9)]));
    """)
    assert got == ["in 11 hours", "tomorrow", "in 2 days", "in 3 days", "yesterday", "2 days ago", "in 1 week"]


@needs_node
def test_years_are_said_in_years():
    body = _relative()
    got = _run(f"""
        const parseServerTime = (iso) => new Date(iso);
        {body}
        const at = (days) => relativeWhen(new Date(Date.now() + days * 86400000 + 60000).toISOString());
        console.log(JSON.stringify([at(300), at(360), at(1461), at(-800)]));
    """)
    assert got == ["in 10 months", "in 1 year", "in 4 years", "2 years ago"]


@needs_node
def test_the_import_says_what_happened_in_sentences_and_never_a_zero():
    said = _cut("reminder-edit.js", "const icsImportSaid = ", "\n    };")
    got = _run(f"""
        const nounCount = (n, noun) => `${{n}} ${{noun}}${{n === 1 ? "" : "s"}}`;
        {said}
        const line = (text, why) => ({{ line: 13, text, reason: `line 13: ${{why}}` }});
        const none = {{ added: [], updated: [], once: [], skipped: [] }};
        console.log(JSON.stringify([
          icsImportSaid({{ ...none, added: [1, 2, 3], once: [line("Water the seedlings", "")] }}),
          icsImportSaid({{ ...none, updated: [1], skipped: [line("Dentist", "already past"), line("", "no summary")] }}),
          icsImportSaid(none),
        ]));
    """)
    assert got == [
        '3 reminders came in. "Water the seedlings" came in once: its repeat cannot be kept.',
        '1 reminder was brought up to date. "Dentist" was left out: already past. 1 more was left out.',
        "That file has no reminders in it.",
    ]


@needs_node
def test_a_weekday_alone_never_gains_a_year():
    """Early January's chat headings read "2026 Wednesday": the year goes only beside a date."""
    day = _cut("prefs.js", "clockOptions.day = ", "\n};")
    days = _cut("prefs.js", "clockOptions.days = ", "\n};")
    got = _run(f"""
        const clockOptions = () => ({{}});
        {day}
        {days}
        const last = new Date(new Date().getFullYear() - 1, 11, 31);
        console.log(JSON.stringify([clockOptions.day(last, {{ weekday: "long" }}), clockOptions.days({{ weekday: "short" }}).format(last),
          clockOptions.day(last, {{ dateStyle: "medium" }}), clockOptions.day(last, {{ month: "short" }}), last.getFullYear()]));
    """)
    #: The year the script itself took: a clock the lint allows, and never a turn of the year between the two.
    year = str(got.pop())
    assert year not in got[0] + got[1] and year in got[2] and year in got[3], got
