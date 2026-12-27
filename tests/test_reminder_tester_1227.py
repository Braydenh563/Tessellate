"""Source text: these are DOM listeners and notification rows; the words and the clock are run in node.

A tester's reminder findings, 2026-12-27: a stale red error, "Done." naming nothing, a 24-hour chip, "now" for a reminder a minute off.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_chip_writes_the_clock_the_way_settings_says() -> None:
    fn = re.search(r"\n  function qaChipWords\(.*?\n  }\n", _text("quickadd.js"), re.S).group()
    script = """
const clockOptions = { day: (when, o) => when.toLocaleString("en-US", { ...o, hourCycle: "h12" }) };
const qaDateTime = (v) => ({ date: String(v).includes("T") ? String(v).split("T")[0] : "", time: String(v).split("T").at(-1).slice(0, 5) });
const qaDayWords = () => "Sun 27 Dec";
const qaChipValue = () => "";
""" + fn + """
console.log(JSON.stringify([
  qaChipWords({ kind: "time", value: "18:22", read_as: "18:22" }),
  qaChipWords({ kind: "datetime", value: "2026-12-27T06:22:00", read_as: "Sun 27 Dec at 06:22 (tomorrow)" }),
]));
"""
    short, long = _run(script)
    assert re.fullmatch(r"6:22\s?PM", short), short
    assert re.fullmatch(r"Sun 27 Dec at 6:22\s?AM \(tomorrow\)", long), long


def test_a_reminder_seconds_away_is_not_said_to_be_now() -> None:
    fn = re.search(r"\nfunction relativeWhen\(.*?\n}\n", _text("shell-reminders.js"), re.S).group()
    script = "const parseServerTime = (iso) => new Date(iso);" + fn + "console.log(JSON.stringify(relativeWhen(new Date(Date.now() + 20000).toISOString())))"
    assert _run(script) == "in under a minute"


def test_done_in_the_bell_names_the_reminder_and_logs_no_second_row() -> None:
    text = _text("notifications.js")
    assert "toastAction(`${said}: ${item.title}.`" in text and "}, { record: false });" in text
    assert "setNotificationUnread(item.id, false);" in text
    #: The read toggle is not a second Done: an envelope, never a tick.
    assert '"ph:check" : "ph:envelope-simple"' not in text


def test_the_add_error_goes_when_words_are_typed() -> None:
    text = _text("quickadd.js")
    assert 'input.addEventListener("input", () => { status.classList.remove("error")' in text
    assert "control.addEventListener(on, reminderFormClear, { once: true })" in text
