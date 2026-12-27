"""Source text: the setting is declared in routes_settings.py and index.html, and every clock in the app has to take it; only the source shows that.

One 12 or 24 hour setting for every clock the app shows (WORLD_CLASS_PLAN
22.2). `time_format` is a preference ("auto" follows the browser's region);
prefs.js turns it into `clockOptions()` and `clockOptions.formatter()` (both run in
node here), and every frontend time formatter takes one of them. The lint: a new
`toLocaleTimeString`, `timeStyle` or `hour:` that skips them fails here."""


from tests._help_text import help_more_text
import re
from pathlib import Path

from tessellate.core import config as config_module
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]
JS = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend/js").glob("*.js"))}


def test_the_preference_exists_with_an_auto_default():
    assert config_module.DEFAULT_PREFERENCES["time_format"] == "auto"
    routes = (ROOT / "src/tessellate/api/routes_settings.py").read_text(encoding="utf-8")
    assert 'time_format: Literal["auto", "12", "24"] | None = None' in routes
    assert '"time_format": config.get_preference("time_format", "auto")' in routes


def test_the_helpers_pick_the_hour_cycle():
    """Five past midnight, written by the shipped helpers under each setting, both as spread options and as a kept formatter."""
    source = "\n".join(function("prefs.js", name) for name in ("clockOptions", "clockOptions.choice", "clockOptions.formatter"))
    seen = run(source, "let prefsCache;", """
    const at = new Date(2026, 0, 2, 0, 5), shape = { hour: "2-digit", minute: "2-digit" };
    const kept = clockOptions.formatter(shape);
    return ["12", "24", "auto", "12"].map((time_format) => {
      prefsCache = { time_format };
      return [kept.format(at), at.toLocaleTimeString("en-US", { ...shape, ...clockOptions() }), Object.keys(clockOptions()).length];
    });
    """)
    twelve, day, auto, again = seen
    for said in twelve[:2] + again[:2]:
        assert said.startswith("12") and "05" in said, seen
    for said in day[:2]:
        assert said.startswith("00") and "05" in said, seen
    assert auto[2] == 0, "auto leaves the region's own clock"


def test_a_day_with_an_hour_takes_the_setting():
    """`clockOptions.day` is a third way to write a clock: with an hour in its options it follows the setting."""
    body = function("prefs.js", "clockOptions.day")
    assert "...(options.hour ? clockOptions() : {})" in body, body


def test_every_time_formatter_takes_the_setting():
    """Source text: a lint over every frontend file, so a clock added tomorrow is held to the setting too."""
    bare = []
    for name, text in JS.items():
        if name == "prefs.js":
            continue
        lines = text.split("\n")
        for i, line in enumerate(lines):
            code = line.split("//", 1)[0]
            if not re.search(r"toLocaleTimeString\(|timeStyle|\bhour: *\"(?:numeric|2-digit)\"|Intl\.DateTimeFormat\(", code):
                continue
            #: A multi-line options object is read a few lines on.
            span = "\n".join(lines[max(0, i - 3):i + 8])
            #: `clockOptions.day` puts the setting in itself wherever an hour is asked for (prefs.js).
            if "clockOptions()" in span or "clockOptions.formatter(" in span or "clockOptions.day(" in code:
                continue
            if re.search(r"clockOptions\.day\([^;]*\bhour:", code):
                continue  # it adds the setting itself when an hour is asked for (the test above)
            if "Intl.DateTimeFormat(" in code and not re.search(r"hour|timeStyle", span):
                continue  # a date-only formatter or the time zone name
            if ".resolvedOptions().hour12" in code:
                continue  # asks which clock the region keeps (what "automatic" comes to), writes no time
            if "timeZoneName" in span and "hour" not in span:
                continue
            bare.append(f"{name}:{i + 1}: {line.strip()[:90]}")
    assert not bare, "a clock that ignores the 12 or 24 hour setting:\n" + "\n".join(bare)


def test_settings_has_the_choice_and_the_guide_names_it():
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    assert 'id="pref-time-format"' in html
    assert 'value="12"' in html.split('id="pref-time-format"', 1)[1][:600]
    assert '{ key: "time_format", id: "pref-time-format" }' in JS["settings-rows.js"]
    assert 'setPreference("time_format"' in JS["settings-controls.js"]
    assert 'prefsCache.time_format' in JS["settings-prefs.js"]
    topics = help_more_text()
    assert "12 or 24 hour" in topics
