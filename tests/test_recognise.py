"""The recogniser suite (CHAT_PLAN "The deterministic foundation", module 1,
decisions 46 and 56): one reader of numbers, dates, durations, units and
contacts, measured on `fixtures/composer/recognise_1010.json` (written by
`scripts/recognise_fixture.py`, expected values worked out by hand).
"""

from __future__ import annotations

import ast
import json
import time as clock
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from tessellate.ai import recognise as rec
from tessellate.ai import recognise_units
from tessellate.ai import recognise_reminders

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((ROOT / "tests/fixtures/composer/recognise_1010.json").read_text(encoding="utf-8"))
NOW = datetime.fromisoformat(FIXTURE["now"])


def _num(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _value(span: rec.Span) -> str:
    v = span.value
    if span.kind == "range":
        first, last, grain = v
        fmt = (lambda t: t.strftime("%H:%M")) if isinstance(first, time) else (lambda d: d.isoformat())
        return f"{fmt(first)}..{fmt(last)}/{grain}"
    if span.kind == "datetime":
        return v.strftime("%Y-%m-%dT%H:%M")
    if span.kind == "time":
        return v.strftime("%H:%M")
    if span.kind == "date":
        return v.isoformat()
    if span.kind == "duration":
        return str(int(v.total_seconds()))
    if span.kind in ("money", "quantity", "temperature"):
        return f"{_num(v[0])} {v[1]}"
    if span.kind == "number":
        return _num(v)
    return str(v)


def _text(text: str) -> str:
    low = text.strip()
    for lead in ("on ", "at ", "by ", "for "):
        if low.lower().startswith(lead):
            low = low[len(lead):]
    return low


def _brief(span: rec.Span) -> str:
    return f"{span.kind}|{_text(span.text)}|{_value(span)}"


def _norm(expected: str) -> str:
    kind, text, value = expected.split("|", 2)
    return f"{kind}|{_text(text)}|{value}"


def _run(row: dict) -> tuple[list[str], list[str]]:
    spans = rec.recognise(row["text"], now=NOW, locale=row["locale"])
    return [_brief(s) for s in spans if s.rank == 0], [_brief(s) for s in spans if s.rank > 0]


def test_the_fixture_reads_at_one():
    rows = FIXTURE["rows"]
    assert len(rows) >= 200
    wrong = []
    for row in rows:
        got, alt = _run(row)
        want = [_norm(e) for e in row["expect"]]
        want_alt = [_norm(e) for e in row["alt"]]
        if got != want or any(a not in alt for a in want_alt):
            wrong.append((row["text"], row["locale"], got, alt, want, want_alt))
    assert not wrong, f"{len(wrong)} of {len(rows)} wrong:\n" + "\n".join(map(repr, wrong[:25]))


def test_spans_point_at_their_text():
    for row in FIXTURE["rows"]:
        for span in rec.recognise(row["text"], now=NOW, locale=row["locale"]):
            assert row["text"][span.start:span.end] == span.text
            assert span.read_as


def test_each_phrase_reads_inside_its_budget():
    """5 ms a phrase, best of five (CHAT_PLAN section 3: the chips draw as you type)."""
    rec.recognise("warm up", now=NOW, locale="en-GB")
    best = None
    for _ in range(5):
        start = clock.process_time()
        for row in FIXTURE["rows"]:
            rec.recognise(row["text"], now=NOW, locale=row["locale"])
        took = (clock.process_time() - start) / len(FIXTURE["rows"])
        best = took if best is None else min(best, took)
    assert best < 0.005, f"{best * 1000:.2f} ms a phrase"


def test_no_network_and_no_app_imports():
    """Decision 56: nothing in the deterministic layer reaches past the computer."""
    def imported(path: str) -> set[str]:
        tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module if node.module.startswith("tessellate.") else node.module.split(".")[0])
        return names - words

    # The names of the months and days, and a list said in a sentence (2026-12-22): words every layer shares, held to
    # the standard library with no I/O here, so nothing reaches past the computer through them.
    words: set[str] = set()
    assert imported("src/tessellate/core/calendar_words.py") <= {"__future__", "re", "datetime"}
    assert imported("src/tessellate/core/listing.py") <= {"__future__", "collections", "collections.abc", "typing"}
    # The person's zone (2026-12-23): a pasted time that names its own zone is put on their clock. It asks the config
    # already loaded, if there is one, and imports none of the app itself, so the same holds.
    assert imported("src/tessellate/core/clock.py") <= {"__future__", "sys", "datetime"}
    # Which half of the day a bare hour is in (2026-12-26): one rule for the reader and the note dates, words only.
    assert imported("src/tessellate/core/bare_hours.py") <= {"__future__", "re", "contextlib", "contextvars", "datetime", "tessellate.core.lazyre"}
    # collections.abc (2026-12-27): Callable, for a type; the standard library, no I/O.
    words = {"collections", "tessellate.core.calendar_words", "tessellate.core.listing", "tessellate.core.clock", "tessellate.core.bare_hours"}

    # contextlib and contextvars (2026-10-27): the call's locale for season words
    # rides a ContextVar; both are stdlib with no I/O, so the intent stands.
    # tessellate.core.lazyre (2026-11-02): the patterns compile on first use so the
    # composer imports cold under its budget; the one app module allowed, held below
    # to the standard library with no I/O, so nothing reaches past the computer still.
    names = imported("src/tessellate/ai/recognise.py")
    # tessellate.ai.recognise_windows (2026-11-11, K24): the span-of-days half moved out whole; it follows the same rule.
    # The units, reminders and questions halves (2026-11-11, K24/BK11) moved out whole under the same rule: standard library, lazyre and the recogniser's own layers.
    # tessellate.ai.recognise_around (2026-12-06, L-chat-315): a unit of days around a day, the same rule, checked below.
    # tessellate.ai.recognise_holidays (2026-12-06): read as `recognise.with_holiday_year`, the front door; the layer's own imports are checked below.
    # tessellate.ai.recognise_repeats and recognise_days (2026-12-22): repeats and counted days moved out under the size cap, the same rule, checked below.
    layers = {"tessellate.ai.recognise_repeats", "tessellate.ai.recognise_days", "tessellate.ai.recognise_windows", "tessellate.ai.recognise_units", "tessellate.ai.recognise_around", "tessellate.ai.recognise_holidays"}
    assert names <= {"__future__", "re", "dataclasses", "datetime", "typing", "contextlib", "contextvars", "tessellate.core.lazyre"} | layers, names
    # tessellate.ai.recognise_holidays (L-chat-326): the holiday prepositions moved out of recognise_windows to keep it under its size cap, same layer.
    assert imported("src/tessellate/ai/recognise_years.py") <= {"__future__", "datetime"}
    # "holidays" (MIT, offline calendar tables, imported lazily) moved here with the holiday tables (L-timeline-17), the
    # one outside name allowed in the layer: the test guards against network and app imports, and it has neither.
    assert imported("src/tessellate/ai/recognise_holidays.py") <= {"__future__", "re", "datetime", "holidays", "tessellate.core.lazyre"}
    assert imported("src/tessellate/ai/recognise_around.py") <= {"__future__", "re", "calendar", "datetime", "tessellate.core.lazyre"}
    for lower in ("recognise_repeats", "recognise_days", "recognise_steps"):
        got = imported(f"src/tessellate/ai/{lower}.py")
        assert got <= {"__future__", "math", "re", "typing", "datetime", "calendar", "typing", "tessellate.core.lazyre", "tessellate.ai.recognise_windows", "tessellate.ai.recognise_around", "tessellate.ai.recognise_units", "tessellate.ai.recognise_holidays", "tessellate.ai.repeat_exceptions"}, (lower, got)
    # tessellate.ai.repeat_exceptions (L-general-6351): the months and holidays a repeat leaves out, the same rule.
    assert imported("src/tessellate/ai/repeat_exceptions.py") <= {"__future__", "calendar", "datetime", "tessellate.ai.recognise_holidays", "tessellate.ai.recognise_windows", "tessellate.core.calendar_words", "tessellate.core.lazyre", "tessellate.core.listing"}
    # tessellate.ai.recognise_rules (2026-12-23): a stored repeat's calendar arithmetic moved out of reminders under the size cap, same rule.
    rules = imported("src/tessellate/ai/recognise_rules.py")
    assert rules <= {"__future__", "re", "datetime", "calendar", "tessellate.ai.recognise_windows", "tessellate.ai.repeat_exceptions"}, rules
    for upper in ("recognise_units", "recognise_reminders", "recognise_questions"):
        got = imported(f"src/tessellate/ai/{upper}.py")
        # tessellate.core.text_memo (2026-12-22, L-general-2440 and the sealed-note caches): a cache kept by a note's text
        # must be one a seal can empty; held below to the standard library with no I/O, as lazyre is.
        memo = {"tessellate.core.text_memo"} if upper == "recognise_questions" else set()
        assert got <= {"__future__", "math", "re", "typing", "datetime", "calendar", "tessellate.core.lazyre", "tessellate.ai.recognise", "tessellate.ai.recognise_windows", "tessellate.ai.recognise_repeats", "tessellate.ai.recognise_days", "tessellate.ai.recognise_rules", "tessellate.ai.repeat_exceptions"} | memo, (upper, got)
    assert imported("src/tessellate/core/text_memo.py") <= {"__future__", "collections", "collections.abc", "functools", "threading", "typing"}
    windows = imported("src/tessellate/ai/recognise_windows.py")
    assert windows <= {"__future__", "re", "datetime", "typing", "contextlib", "contextvars", "tessellate.core.lazyre", "tessellate.ai.recognise_around", "tessellate.ai.recognise_holidays", "tessellate.ai.recognise_years"}, windows
    assert imported("src/tessellate/core/lazyre.py") <= {"__future__", "re", "threading", "collections.abc", "collections"}


def test_the_unit_table_has_150_units():
    assert len({said for _dim, _size, said in recognise_units.UNITS.values()}) >= 150


def test_the_json_form_is_plain():
    spans = rec.recognise("dentist 21st 9am, £4.50, every tuesday, next week", now=NOW, locale="en-GB")
    body = json.dumps([s.json() for s in spans])
    assert '"kind": "datetime"' in body and '"currency": "GBP"' in body and "FREQ=WEEKLY" in body


def test_tense_is_read_from_the_sentence():
    past = rec.recognise("what did I do on friday", now=NOW, locale="en-GB")[0]
    future = rec.recognise("see Sam on friday", now=NOW, locale="en-GB")
    assert past.value == date(2026, 10, 2)
    assert [s.value for s in future if s.kind == "date"] == [date(2026, 10, 9)]
    assert rec.recognise("in 20 minutes", now=NOW, locale="en-GB")[0].value == NOW + timedelta(minutes=20)


# A monthly repeat set for a day some months lack keeps that day.


def test_a_monthly_repeat_from_the_31st_keeps_its_day(client):
    """Row 414: "monthly" from the 31st landed on 28 February and stayed on
    the 28th. The day it was set for is kept (BYMONTHDAY) from the first
    roll on, so March is the 31st again; a day the store collapsed to
    "monthly" keeps its rule when the month may not hold it."""
    assert recognise_reminders.stored_repeat("FREQ=MONTHLY;BYMONTHDAY=31") == "FREQ=MONTHLY;BYMONTHDAY=31"
    assert recognise_reminders.stored_repeat("FREQ=MONTHLY;BYMONTHDAY=5") == "monthly"
    made = client.post("/reminders", json={"text": "Pay rent", "due_at": "2030-01-31T09:00:00Z", "recurring": "monthly"}).json()
    february = client.post(f"/reminders/{made['id']}/complete").json()
    assert february["due_at"].startswith("2030-02-28T09:00"), february
    march = client.post(f"/reminders/{made['id']}/complete").json()
    assert march["due_at"].startswith("2030-03-31T09:00"), march
    assert march["repeat_words"] == "monthly"
    plain = client.post("/reminders", json={"text": "Water", "due_at": "2030-01-10T09:00:00Z", "recurring": "monthly"}).json()
    rolled = client.post(f"/reminders/{plain['id']}/complete").json()
    assert rolled["recurring"] == "monthly"


# Recurrence beyond four, and early alerts (TIMELINE_PLAN 11 row 8): every
# weekday, every 2 weeks, the last Friday of the month, every other Monday, and
# "1 day before" / "an hour before", read by `ai/recognise.py` (the one reader,
# `tests/test_one_reader.py`), kept by the reminder store as the rule itself, and
# rolled on by `next_occurrence` when one is done. The 20 phrases in
# `fixtures/composer/recurrence_1010.json` score 1.0.

RECURRENCE_FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "composer" / "recurrence_1010.json").read_text(encoding="utf-8"))
RECURRENCE_NOW = datetime.fromisoformat(RECURRENCE_FIXTURE["now"])


def _got(text: str) -> dict:
    parsed = recognise_reminders.parse_reminder_text(text, RECURRENCE_NOW)
    assert parsed is not None, text
    return {
        "title": parsed["text"],
        "due_at": parsed["due_at"].isoformat(timespec="minutes"),
        "recurring": parsed.get("recurring", "none"),
        "alert_minutes": parsed.get("alert_minutes"),
    }


def test_the_twenty_phrases_score_one():
    phrases = RECURRENCE_FIXTURE["phrases"]
    assert len(phrases) == 20
    wrong = [(p["text"], _got(p["text"]), p["expect"]) for p in phrases if _got(p["text"]) != p["expect"]]
    assert not wrong, wrong


def test_the_set_covers_what_the_row_names():
    kept = {p["expect"]["recurring"] for p in RECURRENCE_FIXTURE["phrases"]}
    assert {"FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "FREQ=WEEKLY;INTERVAL=2", "FREQ=MONTHLY;BYDAY=-1FR",
            "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO"} <= kept
    assert {1440, 60} <= {p["expect"]["alert_minutes"] for p in RECURRENCE_FIXTURE["phrases"]}


def test_last_friday_alone_is_a_day_gone_not_a_repeat():
    spans = rec.recognise("what did I do last friday", now=RECURRENCE_NOW)
    assert not [s for s in spans if s.kind == "recurrence"]


@pytest.mark.parametrize(
    ("rule", "after", "expected"),
    [
        ("FREQ=MONTHLY;BYDAY=-1FR", "2026-10-30T12:30", "2026-11-27T12:30"),
        ("FREQ=MONTHLY;BYDAY=2WE", "2026-10-14T19:00", "2026-11-11T19:00"),
        ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "2026-10-16T09:00", "2026-10-19T09:00"),
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO", "2026-10-19T07:00", "2026-11-02T07:00"),
        ("FREQ=WEEKLY;INTERVAL=2", "2026-10-15T09:00", "2026-10-29T09:00"),
        ("FREQ=MONTHLY;INTERVAL=3", "2026-10-15T09:00", "2027-01-15T09:00"),
        ("daily", "2026-10-15T08:00", "2026-10-16T08:00"),
        ("weekly", "2026-10-18T18:00", "2026-10-25T18:00"),
        ("monthly", "2026-01-31T09:00", "2026-02-28T09:00"),
    ],
)
def test_next_occurrence(rule, after, expected):
    assert recognise_reminders.next_occurrence(rule, datetime.fromisoformat(after)).isoformat(timespec="minutes") == expected


def test_alert_words_say_the_alert_back():
    assert [rec.alert_words(m) for m in (30, 60, 120, 1440, 10080)] == [
        "30 minutes before", "1 hour before", "2 hours before", "1 day before", "1 week before"]


def test_the_store_keeps_a_rule_and_an_alert_and_rolls_a_rule_on(client):
    """`/reminders` keeps the rule as itself and the alert in minutes; the ICS
    says both; `/reminders/{id}/complete` rolls a rule on, in the person's
    own days, and marks a one-off done."""
    made = client.post("/reminders", json={"text": "Team lunch", "due_at": "2030-01-25T12:30:00Z",
                                           "recurring": "FREQ=MONTHLY;BYDAY=-1FR", "alert_minutes": 1440})
    assert made.status_code == 201, made.text
    body = made.json()
    assert (body["recurring"], body["alert_minutes"]) == ("FREQ=MONTHLY;BYDAY=-1FR", 1440)
    assert (body["repeat_words"], body["alert_words"]) == ("every last Friday of the month", "1 day before")
    ics = client.get(f"/reminders/{body['id']}/export.ics").text
    assert "RRULE:FREQ=MONTHLY;BYDAY=-1FR" in ics and "TRIGGER:-PT1440M" in ics
    rolled = client.post(f"/reminders/{body['id']}/complete").json()
    assert rolled["done"] is False and rolled["due_at"].startswith("2030-02-22T12:30")
    assert rolled["was_due_at"].startswith("2030-01-25T12:30")
    # 9am Monday in Auckland (UTC+13) is 20:00 Sunday in UTC: the next
    # weekday is Tuesday 9am there, not Monday's evening in UTC.
    weekday = client.post("/reminders", json={"text": "Standup", "due_at": "2030-01-27T20:00:00Z",
                                              "recurring": "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"}).json()
    nz = client.post(f"/reminders/{weekday['id']}/complete?tz_offset_minutes=780").json()
    assert nz["due_at"].startswith("2030-01-28T20:00")
    once = client.post("/reminders", json={"text": "Once", "due_at": "2030-01-25T12:30:00Z"}).json()
    done = client.post(f"/reminders/{once['id']}/complete").json()
    assert done["done"] is True
    cleared = client.put(f"/reminders/{body['id']}", json={"alert_minutes": 0}).json()
    assert cleared["alert_minutes"] is None
    refused = client.post("/reminders", json={"text": "x", "due_at": "2030-01-25T12:30:00Z", "recurring": "sometimes"})
    assert refused.status_code == 422


def test_quick_add_by_words_keeps_the_rule_and_the_alert(client):
    made = client.post("/reminders/parse", json={"text": "gym every other monday at 7am, an hour before", "tz_offset_minutes": 0})
    assert made.status_code in (200, 201), made.text
    body = made.json()
    assert body["recurring"] == "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO" and body["alert_minutes"] == 60


def test_a_monthly_repeat_from_the_31st_goes_back_to_31_when_the_month_allows(client):
    """Brief 101b: the clamp is per month, not forever. Ticking a reminder
    off on 31 January lands it on 28 February, then on 31 March, 30 April."""
    made = client.post("/reminders", json={"text": "Pay rent", "due_at": "2030-01-31T09:00:00Z", "recurring": "monthly"}).json()
    seen = []
    for _ in range(4):
        seen.append(client.post(f"/reminders/{made['id']}/complete").json()["due_at"][:10])
    assert seen == ["2030-02-28", "2030-03-31", "2030-04-30", "2030-05-31"]


def test_editing_the_due_day_moves_the_anchor(client):
    made = client.post("/reminders", json={"text": "Pay rent", "due_at": "2030-01-31T09:00:00Z", "recurring": "monthly"}).json()
    first = client.post(f"/reminders/{made['id']}/complete").json()
    assert first["due_at"][:10] == "2030-02-28"
    # The person moves it to the 15th: that is the day it keeps from now on.
    client.put(f"/reminders/{made['id']}", json={"due_at": "2030-03-15T09:00:00Z"})
    after = client.post(f"/reminders/{made['id']}/complete").json()
    assert after["due_at"][:10] == "2030-04-15"


def test_an_alert_can_be_changed_and_cleared_by_the_edit(client):
    """The reminder edit form sends `alert_minutes` with every save: a number
    sets it, 0 clears it, and leaving it out leaves it as it is."""
    made = client.post("/reminders", json={"text": "Dentist", "due_at": "2030-01-25T12:30:00Z", "alert_minutes": 1440}).json()
    changed = client.put(f"/reminders/{made['id']}", json={"alert_minutes": 60}).json()
    assert (changed["alert_minutes"], changed["alert_words"]) == (60, "1 hour before")
    kept = client.put(f"/reminders/{made['id']}", json={"text": "Dentist at 12"}).json()
    assert kept["alert_minutes"] == 60
    cleared = client.put(f"/reminders/{made['id']}", json={"alert_minutes": 0}).json()
    assert cleared["alert_minutes"] is None and not cleared.get("alert_words")
    added = client.put(f"/reminders/{made['id']}", json={"alert_minutes": 10080}).json()
    assert added["alert_minutes"] == 10080


def test_count_kind_reads_counted_things_only_when_asked_for():
    """L501: `count` is a kind of `recognise` the fact layer delegates to; other readers leave it off."""
    now = datetime(2026, 11, 12, 12)
    spans = rec.recognise("Baked 3 loaves of Sourdough. Did five sets.", now=now, counts=True)
    got = [(s.kind, s.text, s.value) for s in spans if s.kind == "count"]
    assert got == [("count", "3 loaves of Sourdough", (3, "loaves", "Sourdough")), ("count", "five sets", (5, "sets", None))]
    assert [s.json()["value"] for s in spans if s.kind == "count"][0] == {"amount": 3, "noun": "loaves", "of": "Sourdough"}
    assert not [s for s in rec.recognise("Baked 3 loaves and did five sets.", now=now) if s.kind == "count"]
    assert not [s for s in rec.recognise("Ran 5 km in 20 minutes", now=now, counts=True) if s.kind == "count"]


def test_the_fact_layer_has_no_quantity_pattern_of_its_own():
    from tessellate.ai import factgraph

    assert not hasattr(factgraph, "_QUANTITY")


def test_a_stay_a_timed_distance_and_a_bare_price_are_read_here():
    """Moved in from ask_focus, ask_sentence and composer_money (one reader): what each reads, and what it leaves."""
    assert recognise_units.stay_length("Staying at the Harbour Lodge for 4 nights.") == "4 nights"
    assert recognise_units.stay_length("Four nights at the lodge") == ""
    assert recognise_units.timed_distance("Ran 5k in 25 minutes") == ("m", 5000.0, 1500)
    assert recognise_units.timed_distance("20 laps in 18:30") == ("lap", 20.0, 1110)
    assert recognise_units.timed_distance("ran for 25 minutes") is None
    assert [v for v, _a, _b in recognise_units.bare_prices("Paid electricity 84.20, rent 1,250.00, ran 10.50 km, 3 apples")] == [84.2, 1250.0]
