"""A formatter is made once, and a reminder's menu when it is opened (L-general-8553).

The slow frame the owner's machine logged on the dashboard was the Reminders list, drawn while another tab was up:
212 rows, each making four date formatters and fourteen menu rows. 77 ms of script at 1x, before; the list is the
same list after.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests.test_day_words import _cut

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _run(script: str, zone: str = "Australia/Sydney"):
    ran = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=30, env={"TZ": zone, "LANG": "en_GB.UTF-8"})
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


#: Counts every formatter made, by `new` or inside `toLocaleString`.
COUNT = """
    let made = 0;
    for (const kind of ["DateTimeFormat", "RelativeTimeFormat"]) {
      const real = Intl[kind];
      Intl[kind] = new Proxy(real, { construct: (to, given) => (made++, new to(...given)) });
    }
    const plain = Date.prototype.toLocaleString;
    Date.prototype.toLocaleString = function (...given) { made++; return plain.apply(this, given); };
    let choice = "auto";
    const clockOptions = () => ({ 12: { hourCycle: "h12" }, 24: { hourCycle: "h23" } })[choice] || {};
"""


def test_two_hundred_days_are_written_by_a_few_formatters_and_read_as_before():
    day = _cut("prefs.js", "clockOptions.day = ", "\n};")
    got = _run(f"""
        {COUNT}
        {day}
        const words = {{ weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }};
        const now = new Date();
        const days = Array.from({{ length: 200 }}, (_, i) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + i * 5, i % 24, 7));
        const out = [], as = [];
        for (choice of ["auto", "12", "24"]) for (const when of days) {{
          out.push(clockOptions.day(when, words));
          const far = when.getFullYear() !== now.getFullYear() ? {{ year: "numeric" }} : {{}};
          as.push(plain.call(when, undefined, {{ ...words, ...far, ...clockOptions() }}));
        }}
        out.push(clockOptions.day(new Date(NaN), words));
        as.push("Invalid Date");
        console.log(JSON.stringify([out, as, made]));
    """)
    said, before, made = got
    assert said == before
    #: This year's and another's, summer time and not, three clocks, and the one that is no day.
    assert made <= 13, made


def test_a_machine_taken_to_another_zone_reads_its_own_clock():
    day = _cut("prefs.js", "clockOptions.day = ", "\n};")
    got = _run(f"""
        {COUNT}
        {day}
        const when = new Date(Date.UTC(2026, 5, 1, 12, 0));
        const words = {{ hour: "2-digit", minute: "2-digit" }};
        choice = "24";
        const home = clockOptions.day(when, words);
        process.env.TZ = "Europe/Paris";
        console.log(JSON.stringify([home, clockOptions.day(when, words)]));
    """)
    assert got == ["22:00", "14:00"]


def test_how_far_off_makes_two_formatters_however_many_rows():
    span = _cut("shell-reminders.js", "function relativeSpan(", "\n}")
    got = _run(f"""
        {COUNT}
        {span}
        const out = [];
        for (let i = 0; i < 50; i++) out.push(relativeSpan(i, "day"), relativeSpan(1, "day", "auto"));
        console.log(JSON.stringify([out.slice(4, 6), made]));
    """)
    assert got == [["in 2 days", "tomorrow"], 2]


def test_a_button_names_the_time_by_the_clock_that_is_set():
    """The clock is asked once for each setting, so a change of setting is heard at once."""
    says = _cut("shell-reminders.js", "presetDate.says = ", "\n};")
    got = _run(f"""
        {COUNT}
        const presetDate = {{ time: () => "09:00" }};
        {says}
        const out = [];
        for (choice of ["12", "24", "12", "24"]) out.push(presetDate.says(), presetDate.says("19:30"));
        console.log(JSON.stringify([out, made]));
    """)
    assert got == [["9am", "7:30pm", "09:00", "19:30"] * 2, 2]


def test_a_reminders_menu_is_built_by_its_first_press():
    """The rows of the menu are not in the row that is drawn; `rowMenu` still has them for a right-click and F2."""
    row = (JS_DIR / "shell-reminders.js").read_text(encoding="utf-8")
    row = row[row.index("function reminderItem(") : row.index("function reminderTarget(")]
    assert "kebabMenu.late(menuItems" in row and "kebabMenu(menuItems" not in row
    late = _cut("sheets-selects.js", "kebabMenu.late = ", "\n};")
    got = _run(f"""
        const said = [];
        let heard;
        const kebabMenu = (items) => ({{ stub: items === null, firstElementChild: {{ addEventListener: (_, run, how) => (heard = [run, how.once]) }} }});
        kebabMenu.fill = (wrap, items) => (said.push(items.length), {{ press: () => said.push("open") }});
        {late}
        const wrap = kebabMenu.late([1, 2, 3], "Actions");
        const before = said.length;
        heard[0]();
        console.log(JSON.stringify([wrap.stub, wrap.rowMenu.items.length, before, said, heard[1]]));
    """)
    assert got == [True, 3, 0, [3, "open"], True]


def test_how_long_ago_keeps_its_formatter_and_says_the_same():
    """A Library of 5,000 notes made 233 of them on opening (11 ms of script, 52 at 4x CPU)."""
    prefs, sheets = (JS_DIR / "prefs.js").read_text(encoding="utf-8"), (JS_DIR / "sheets-selects.js").read_text(encoding="utf-8")
    start = prefs.index("clockOptions.day = ")
    day = prefs[start : prefs.index("\n};\n", start) + 4]
    made, said = _run(f"""
        {COUNT}
        const plainDay = Date.prototype.toLocaleDateString;
        Date.prototype.toLocaleDateString = function (...given) {{ made++; return plainDay.apply(this, given); }};
        const nounCount = (n, w) => `${{n}} ${{w}}${{n === 1 ? "" : "s"}}`;
        {day}
        {sheets[sheets.index("function parseServerTime("):sheets.index("//: How many chats the switcher shows")]}
        const now = new Date(), days = Array.from({{ length: 200 }}, (_, i) => new Date(now - (31 + 4 * i) * 864e5));
        const said = days.map((day) => relativeTime(day.toISOString()));
        const count = made;
        const want = days.map((day) => plainDay.call(day, undefined, {{ day: "numeric", month: "short", year: day.getFullYear() === now.getFullYear() ? undefined : "numeric" }}));
        console.log(JSON.stringify([count, said.filter((one, i) => one !== want[i])]));
    """)
    assert said == []
    assert made <= 4, "one for this year and one for another, on each side of a clock change"


def test_a_feeds_headings_share_their_formatters_and_say_the_same():
    """Clearing the Timeline's search drew its feed again and made one a heading: 39 of its 228 ms at 4x CPU."""
    prefs, line, boot = ((JS_DIR / name).read_text(encoding="utf-8") for name in ("prefs.js", "timeline.js", "timeline-boot.js"))
    start = prefs.index("clockOptions.day = ")
    day = prefs[start : prefs.index("\n};\n", start) + 4]
    label = line[line.index("function timelineBucketLabel(") : line.index("//: **The four kinds a row can be**")]
    short = boot[boot.index("function shortDate(") :]
    made, wrong = _run(f"""
        {COUNT}
        const parseServerTime = (iso) => new Date(iso);
        const timelineBucketKey = (d) => `${{d.getFullYear()}}-${{String(d.getMonth() + 1).padStart(2, "0")}}-${{String(d.getDate()).padStart(2, "0")}}`;
        {day}
        {label}
        {short[: short.index(chr(10) + "}" + chr(10)) + 3]}
        const now = new Date(), wrong = [];
        const days = Array.from({{ length: 200 }}, (_, i) => new Date(now.getFullYear(), now.getMonth(), now.getDate() - 2 - 3 * i));
        const said = days.map((d) => ["day", "week", "month"].map((scale) => timelineBucketLabel(timelineBucketKey(d), scale)).concat(shortDate(d.toISOString())));
        const count = made;
        days.forEach((d, i) => {{
          const say = (options) => new Intl.DateTimeFormat(undefined, options).format(d);
          const year = d.getFullYear() === now.getFullYear() ? {{}} : {{ year: "numeric" }}, short = {{ day: "numeric", month: "short" }};
          const want = [say({{ weekday: "short", ...short, ...year }}), `Week of ${{say({{ ...short, ...year }})}}`,
            say({{ month: "long", year: "numeric" }}), say({{ ...short, year: "numeric" }})];
          if (String(want) !== String(said[i])) wrong.push([said[i], want]);
        }});
        console.log(JSON.stringify([count, wrong]));
    """)
    assert wrong == []
    assert made <= 12, "six shapes, on each side of a clock change"
