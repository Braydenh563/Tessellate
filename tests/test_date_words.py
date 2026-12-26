"""Source text: the last test is a lint, which only the source can show; the others run the code in node.

One formatter for every date the app writes (L-general-8501): `dateWords` in
prefs.js adds the year when the date is in another year and applies the 12 or 24
hour setting. Run for real in node; the lint keeps a second way out."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend/js").glob("*.js"))}


def _function(name: str, source: str) -> str:
    return source[source.index(f"function {name}(") :].split("\n}\n", 1)[0] + "\n}\n"


def _run(script: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    clock = 'const clockOptions = () => ({ hourCycle: "h23" });\n'
    prefs = JS["prefs.js"]
    head = clock + _function("dateWords", prefs) + "dateWords.made = new Map();\n"
    return subprocess.run([node, "-e", head + script], capture_output=True, text=True, check=True).stdout.strip()


def test_the_year_shows_only_for_another_year():
    out = _run(
        "const y = new Date().getFullYear(); const o = { day: 'numeric', month: 'short' };"
        "console.log(dateWords(new Date(y, 0, 5), o, 'en-GB'));"
        "console.log(dateWords(new Date(y + 4, 11, 1), o, 'en-GB'));"
        "console.log(dateWords(new Date(y - 1, 11, 1), { ...o, year: undefined }, 'en-GB'));"
        "console.log(dateWords(new Date(y + 4, 11, 1, 22, 5), { ...o, hour: 'numeric', minute: '2-digit' }, 'en-GB'));"
        "console.log(JSON.stringify([dateWords(null, o), dateWords('nonsense', o)]));"
    ).split("\n")
    year = int(_run("console.log(new Date().getFullYear())"))
    assert out[0] == "5 Jan"
    assert out[1] == f"1 Dec {year + 4}"
    assert out[2] == "1 Dec"
    assert str(year + 4) in out[3] and "22:05" in out[3]
    assert out[4] == '["",""]'


def test_a_reminder_years_away_is_said_in_years():
    body = _function("relativeWhen", JS["shell-reminders.js"])
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = (
        "const parseServerTime = (v) => new Date(v);\n" + body +
        "const at = (days) => relativeWhen(new Date(Date.now() + days * 864e5).toISOString());"
        "console.log([at(61), at(200), at(344), at(365), at(1460), at(-1460)].join('|'))"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "in 2 months|in 7 months|in 11 months|in 1 year|in 4 years|4 years ago"


def test_the_calendar_import_says_what_came_in_and_what_did_not():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = JS["reminder-edit.js"]
    body = text[text.index("function reminderImportWords(") :].split("\n  }\n", 1)[0] + "\n}\n"
    script = (
        "const nounCount = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;\n" + body +
        "const row = (reason) => ({ reason });"
        "console.log(reminderImportWords({ added: [1, 2, 3], updated: [], skipped: [row('line 13: already past'), row('x')] }));"
        "console.log(reminderImportWords({ added: [], updated: [], skipped: [] }));"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout.split("\n")
    assert out[0] == "Imported 3 reminders. Left out 2 reminders: line 13, already past, and 1 more."
    assert out[1] == "That calendar has no reminders."


#: A date in words made any other way. A time alone (`toLocaleTimeString`), a sortable key (`"sv"`, `"en-CA"`), a zone name, a span
#: (`formatRange`, whose options name the year) and the clock's own parts (`formatToParts`) are not dates said on their own.
OTHER_WAY = re.compile(r"toLocaleDateString\((?!\"(?:sv|en-CA|en-GB)\")|new Intl\.DateTimeFormat\((?!.*(?:formatRange|formatToParts|resolvedOptions))|\.toLocaleString\([^)\n]*(?:day|month|weekday|dateStyle)")


def test_no_second_way_to_write_a_date():
    found = []
    for name, text in JS.items():
        source = text if name != "prefs.js" else text.replace(_function("dateWords", text), "")
        for number, line in enumerate(source.split("\n"), 1):
            code = line.split("//", 1)[0]
            #: intl-warm.js shows nothing: it makes the first ICU call in a worker.
            if OTHER_WAY.search(code) and name != "intl-warm.js" and not (name == "prefs.js" and "made = new Intl.DateTimeFormat" in code):
                found.append(f"{name}:{number}: {line.strip()[:100]}")
    assert not found, "write a date with dateWords (prefs.js):\n" + "\n".join(found)


#: A day written by hand, `{day.day} {day:%B}` or `%d %b`, with no year: the server's one way is `realise.say_day`
#: (and `calendar_words.day_said`), which adds the year when it is another one.
BY_HAND = re.compile(r"\.day\}[^\n]*(?::%[Bb]\}|strftime\(.%[Bb])|%-?d %[Bb]")


def test_the_server_writes_no_day_by_hand_without_its_year():
    #: The first seven days from today, listed for the model: the year is today's or the next, never read by a person.
    prompts = {"agent_turn.py", "librarian.py", "activity.py", "realise.py"}
    found = []
    for path in sorted((ROOT / "src/tessellate").rglob("*.py")):
        if path.name in prompts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if BY_HAND.search(line) and "%Y" not in line and ".year" not in line and "strptime" not in line and not line.lstrip().startswith("#"):
                found.append(f"{path.name}:{number}: {line.strip()[:110]}")
    assert not found, "say a day with realise.say_day:\n" + "\n".join(found)


def test_a_day_from_another_year_is_said_with_it():
    from datetime import date

    from tessellate.ai import realise

    today = date(2026, 12, 26)
    assert realise.say_day(date(2030, 12, 1), today) == "Sunday 1 December 2030"
    assert realise.say_day(date(2026, 12, 1), today, short=True) == "Tue 1 Dec"
    assert realise.say_day(date(date.today().year, 6, 1), weekday=False) == "1 June"
    assert realise.about_span(61) == "about 2 months"
    assert realise.about_span(1460) == "about 4 years"
