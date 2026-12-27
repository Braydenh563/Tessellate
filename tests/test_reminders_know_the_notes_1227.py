"""Source text: a phone's media query and a script's wiring have no Python behaviour to call.

The Reminders page's month knows the days the notes name (dates-ahead.js, reminder-month.js), and a bar's action keeps
its `hidden` through the fold (phone-dock-folding.js)."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _cut(name: str, head: str, end: str) -> str:
    source = (JS_DIR / name).read_text(encoding="utf-8")
    start = source.index(head)
    return source[start:source.index(end, start) + len(end)]


def _run(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
def test_an_action_hidden_in_the_menu_comes_back_hidden_and_one_shown_comes_back_shown():
    dress = _cut("phone-dock-folding.js", "function dressAction(", "\n  }")
    got = _run(f"""
        {dress}
        const control = (className) => {{
          const c = {{ className, dataset: {{}} }};
          const words = () => c.className.split(" ").filter(Boolean);
          c.classList = {{ contains: (w) => words().includes(w), toggle: (w, on) => {{ c.className = [...words().filter((x) => x !== w), ...(on ? [w] : [])].join(" "); }} }};
          return c;
        }};
        const out = [];
        for (const [before, inMenu] of [["ghost small", true], ["ghost small hidden", false], ["ghost hidden", null]]) {{
          const c = control(before);
          dressAction(c, "item");
          out.push(c.className);
          if (inMenu !== null) c.classList.toggle("hidden", inMenu);
          dressAction(c, null);
          out.push(c.className);
        }}
        console.log(JSON.stringify(out));
    """)
    assert got == ["item", "ghost small hidden", "item hidden", "ghost small", "item hidden", "ghost hidden"]


@needs_node
def test_a_week_with_only_a_notes_day_in_it_is_not_called_empty():
    quiet = _cut("reminder-month.js", "function quietWords(", "\n  }")
    got = _run(f"""
        const day = (n) => {{ const d = new Date(Date.now() + n * 86400000); return `${{d.getFullYear()}}-${{String(d.getMonth() + 1).padStart(2, "0")}}-${{String(d.getDate()).padStart(2, "0")}}`; }};
        const state = {{ today: day(0), picked: day(0) }};
        {quiet}
        console.log(JSON.stringify([quietWords([], []), quietWords([], [{{ on: day(3) }}]), quietWords([], [{{ on: day(20) }}])]));
    """)
    assert got == ["Nothing due in the next seven days.", "Nothing due today.", "Nothing due in the next seven days."]


def test_the_month_is_told_by_the_list_and_reads_nothing_itself():
    listed, month = frontend_text("dates-ahead.js"), frontend_text("reminder-month.js")
    assert 'appState.set("datesNoted", found.dates)' in listed
    assert 'appState.subscribe("datesNoted"' in month and "apiJson" not in month


def test_a_noted_day_has_the_ring_and_a_reminders_day_the_dot():
    css = (JS_DIR.parent / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    ring = re.search(r"\.timeline-monthday\.is-noted::after \{([^}]*)\}", css).group(1)
    assert "background: none" in ring and "var(--accent)" in ring
