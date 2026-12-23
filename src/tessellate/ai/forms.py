"""Forms in chat answers (L-chat-2239): a declarative spec, never HTML.

The composer or a model names fields; `check` keeps only the keys and types
listed here, `values` checks what the page sends against that spec, and `steps`
turns it into the card steps `commands.run` already runs. What a row acts on
(a reminder's id, a task's note) stays in `meta`, parked on the server with the
spec (`consent_store`): the page sends values, never steps."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from tessellate.core import ring_times
from tessellate.core.calendar_words import localised_days

TYPES = ("text", "long_text", "date", "time", "choice", "multi_choice", "checkbox", "number")
KINDS = ("ask", "plan_week", "due", "record", "table", "board")
MAX_FIELDS = 40
MAX_OPTIONS = 20
MAX_ROWS = 10

_NAME = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
_PICKS = ("choice", "multi_choice")


class Refused(ValueError):
    """A spec or a value this app will not take; the text is shown to the person."""


def _words(value, limit: int) -> str:  # noqa: ANN001
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def check(spec) -> dict:  # noqa: ANN001
    """`spec` cut to the known keys, or `Refused`."""
    if not isinstance(spec, dict) or spec.get("kind") not in KINDS:
        raise Refused("That is not a form this app knows.")
    fields = spec.get("fields")
    if not isinstance(fields, list) or not 0 < len(fields) <= MAX_FIELDS:
        raise Refused(f"A form has 1 to {MAX_FIELDS} fields.")
    kept = [_field(field) for field in fields]
    if len({f["name"] for f in kept}) != len(kept):
        raise Refused("Two fields have the same name.")
    return {"kind": spec["kind"], "title": _words(spec.get("title"), 120) or "Form", "submit": _words(spec.get("submit"), 40) or "Send", "fields": kept}


def _field(field) -> dict:  # noqa: ANN001
    if not isinstance(field, dict) or field.get("type") not in TYPES or not _NAME.match(str(field.get("name") or "")):
        raise Refused("A field needs a known type and a plain name.")
    out = {"name": field["name"], "type": field["type"], "label": _words(field.get("label"), 200)}
    if not out["label"]:
        raise Refused("Every field needs a label.")
    if field["type"] in _PICKS:
        out["options"] = _options(field.get("options"))
    for key in ("group", "help"):
        if _words(field.get(key), 200):
            out[key] = _words(field[key], 200)
    if field.get("required") is True:
        out["required"] = True
    if field.get("default") not in (None, ""):
        out["default"] = _value(out, field["default"])
    return out


def _options(options) -> list[dict]:  # noqa: ANN001
    kept = []
    for option in options if isinstance(options, list) else []:
        option = {"value": option, "label": option} if isinstance(option, str) else option
        value, label = (_words(option.get(k), 120) for k in ("value", "label")) if isinstance(option, dict) else ("", "")
        if value:
            kept.append({"value": value, "label": label or value})
    if not 0 < len(kept) <= MAX_OPTIONS:
        raise Refused(f"A choice has 1 to {MAX_OPTIONS} options.")
    return kept


def values(spec: dict, raw) -> dict:  # noqa: ANN001
    """What the page sent, checked field by field; every field is in the result."""
    raw = raw if isinstance(raw, dict) else {}
    if set(raw) - {f["name"] for f in spec["fields"]}:
        raise Refused("The form has no such field.")
    out = {}
    for field in spec["fields"]:
        value = _value(field, raw.get(field["name"]))
        if field.get("required") and value in ("", [], False):
            raise Refused(f"Fill in “{field['label']}”.")
        out[field["name"]] = value
    return out


def _value(field: dict, value):  # noqa: ANN001, ANN202
    kind = field["type"]
    bad = Refused(f"“{field['label']}” cannot take that value.")
    if kind == "checkbox":
        if value not in (None, True, False):
            raise bad
        return bool(value)
    if kind == "multi_choice":
        return _many(field, value, bad)
    if kind == "number" and type(value) in (int, float):
        value = str(value)
    if not isinstance(value, str | None):
        raise bad
    text = (value or "").strip()
    return _text(field, text, bad) if text else ""


def _many(field: dict, value, bad: Refused) -> list[str]:  # noqa: ANN001
    allowed = [o["value"] for o in field["options"]]
    if not isinstance(value, list | None) or any(v not in allowed for v in value or []):
        raise bad
    return [v for v in allowed if v in (value or [])]


def _text(field: dict, text: str, bad: Refused) -> str:
    kind = field["type"]
    if kind in ("text", "long_text"):
        return _words(text, 500) if kind == "text" else text[:4000]
    if kind == "choice" and text not in [o["value"] for o in field["options"]]:
        raise bad
    if kind == "time" and not _TIME.match(text):
        raise bad
    try:
        if kind == "date":
            return date.fromisoformat(text).isoformat()
        if kind == "number" and not abs(float(text)) < 1e15:
            raise bad
    except ValueError as exc:
        raise bad from exc
    return text


# --- the composer's two forms -------------------------------------------------------


def _day(day: date) -> str:
    return localised_days(f"{day:%a} {day.day} {day:%b}")


def plan_week(tasks: list[tuple[str, int | None]], days: list[date], span: str) -> dict:
    """One row per open task: a day (the free ones first, as given) and a time."""
    options = [{"value": d.isoformat(), "label": _day(d)} for d in days[:MAX_OPTIONS]]
    fields, rows = [], {}
    for i, (text, note_id) in enumerate(tasks[:MAX_ROWS]):
        label = _words(text, 200)
        fields.append({"name": f"day_{i}", "type": "choice", "label": "Day", "group": label, "options": options})
        fields.append({"name": f"time_{i}", "type": "time", "label": "Time", "group": label, "default": ring_times.default_clock()})
        rows[f"day_{i}"] = {"text": label, "time": f"time_{i}", "note_id": note_id}
    fields.append({"name": "week_note", "type": "checkbox", "label": "Also write a week note", "default": True})
    spec = check({"kind": "plan_week", "title": "Pick a day for each task", "submit": "Set reminders", "fields": fields})
    return {"form": spec, "meta": {"rows": rows, "span": span}}


def plan_form(tasks: list, days: list[date], load: dict, today: date, span: str) -> dict | None:
    """A day picker per undated open task, the free weekdays listed first."""
    rows = [(task, note.get("id")) for task, note, elsewhere in tasks if not elsewhere]
    ahead = sorted((d for d in days if d >= today), key=lambda d: (load[d] > 0, d.weekday() >= 5, d))
    return plan_week(rows, ahead, span) if rows and ahead else None


def due_form(events: list) -> dict | None:
    """Done or snooze for the reminders a due answer lists (`composer_plan.Event`)."""
    rows = [(e.text, e.rid, e.when) for e in events if e.rid]
    return due(rows) if rows else None


def _cell(value) -> str:  # noqa: ANN001
    return ("yes" if value else "") if isinstance(value, bool) else " ".join(str(value).split()).replace("|", "\\|")


def _board_lines(fields: list[dict], clean: dict) -> list[str]:
    body = []
    for f in fields:
        body += [f"## {f['label']}", "", *[f"- {c.strip()}" for c in clean[f["name"]].splitlines() if c.strip()], ""]
    return body


def _table_lines(fields: list[dict], clean: dict) -> list[str]:
    rows: dict[str, list] = {}
    for f in fields:
        rows.setdefault(f["group"], []).append(f)
    heads = [f["label"] for f in next(iter(rows.values()))]
    filled = [row for row in rows.values() if any(clean[f["name"]] for f in row)]
    return [f"| {' | '.join(heads)} |", f"|{' --- |' * len(heads)}", *[f"| {' | '.join(_cell(clean[f['name']]) for f in row)} |" for row in filled]]


def _note_of(spec: dict, clean: dict) -> str:
    """A written form as its note's text; `Refused` when nothing was filled in."""
    kind, fields = spec["kind"], spec["fields"]
    if not any(clean[f["name"]] for f in fields):
        raise Refused("Fill in at least one field.")
    if kind == "board":
        body = _board_lines(fields, clean)
    elif kind == "table":
        body = _table_lines(fields, clean)
    else:
        body = [f"- {f['label']}: {_cell(clean[f['name']])}" for f in fields if clean[f["name"]]]
    return "\n".join([f"# {spec['title']}", "", *body]).strip()


def from_model(arguments: dict) -> dict:
    """`ask_user`'s `fields` as an `ask` card: names are ours, a bare string is a text field."""
    raw = arguments.get("fields")
    fields = []
    for i, field in enumerate(raw if isinstance(raw, list) else []):
        field = {"label": field} if isinstance(field, str) else field
        if isinstance(field, dict):
            kind = field.get("type") or ("choice" if field.get("options") else "text")
            #: A type the app lacks ("html", "string") is a plain text box.
            fields.append({**field, "type": kind if kind in TYPES else "text", "name": f"f{i}"})
    title = _words(arguments.get("question"), 120)
    return {"form": check({"kind": "ask", "title": title, "submit": "Send", "fields": fields}), "meta": {}}


def event(card: dict) -> dict:
    """A form card as an act card (`renderActCard`): parked whole, its values the only thing sent back."""
    from tessellate.ai import consent_store

    label = card["form"]["title"]
    key = consent_store.park({"label": label, "steps": [], "skipped": [], **card})
    return {"type": "act", "label": label, "steps": [], "skipped": [], "items": [], "notice": consent_store.CONFIRM_NOTICE, "form": card["form"], "consent_id": key}


def build(asked: tuple | None) -> dict | None:
    """The card for a composed `Reply.form`: its kind, then what `plan_form` or `due_form` reads. None when it has no row."""
    makers = {"plan_week": plan_form, "due": due_form, "custom": lambda spec: {"form": check(spec), "meta": {}}}
    return makers[asked[0]](*asked[1:]) if asked else None


_DUE = [{"value": "", "label": "Leave it"}, {"value": "done", "label": "Done"}, {"value": "tomorrow", "label": "Snooze a day"}, {"value": "week", "label": "Snooze a week"}]


def due(reminders: list[tuple[str, int, datetime]]) -> dict:
    """Done or snooze for each reminder a due answer lists."""
    fields, rows = [], {}
    for i, (text, reminder_id, when) in enumerate(reminders[:MAX_ROWS]):
        options = [{**o, "value": o["value"] or "leave"} for o in _DUE]
        fields.append({"name": f"item_{i}", "type": "choice", "label": _words(text, 200), "options": options, "default": "leave"})
        rows[f"item_{i}"] = {"reminder_id": reminder_id, "was": when.replace(tzinfo=None, microsecond=0).isoformat()}
    spec = check({"kind": "due", "title": "Tick off or snooze", "submit": "Apply", "fields": fields})
    return {"form": spec, "meta": {"rows": rows}}


def steps(card: dict, clean: dict, now: datetime) -> list[dict]:
    """The card steps a submit runs; none for an `ask` form."""
    kind = card["form"]["kind"]
    if kind == "ask":
        return []
    if kind not in ("plan_week", "due"):
        return [{"name": "create_note", "arguments": {"content": _note_of(card["form"], clean)}}]
    rows = card["meta"]["rows"]
    out = _plan_steps(card["meta"], clean) if kind == "plan_week" else [s for name, row in rows.items() if (s := _due_step(row, clean.get(name), now))]
    if not out:
        raise Refused("Choose at least one day." if kind == "plan_week" else "Choose done or snooze for at least one.")
    return out


def _plan_steps(meta: dict, clean: dict) -> list[dict]:
    out, lines = [], []
    for name, row in meta["rows"].items():
        day, clock = clean.get(name), clean.get(row["time"]) or ring_times.default_clock()
        if not day:
            lines.append(f"- [ ] {row['text']}")
            continue
        args = {"text": row["text"], "due_at": f"{day}T{clock}:00", **({"note_id": row["note_id"]} if row["note_id"] else {})}
        out.append({"name": "set_reminder", "arguments": args})
        lines.append(f"- [ ] {row['text']} ({_day(date.fromisoformat(day))}, {clock})")
    if clean.get("week_note"):
        out.append({"name": "create_note", "arguments": {"content": f"# Plan for {meta['span']}\n\n" + "\n".join(lines)}})
    return out


def _due_step(row: dict, choice: str | None, now: datetime) -> dict | None:
    if choice == "done":
        return {"name": "complete_reminder", "arguments": {"reminder_id": row["reminder_id"], "done": True}}
    days = {"tomorrow": 1, "week": 7}.get(choice or "")
    if not days:
        return None
    was = datetime.fromisoformat(row["was"])
    #: From today for an overdue one, so a snooze never lands in the past.
    moved = datetime.combine(max(was.date(), now.date()) + timedelta(days=days), was.time())
    return {"name": "snooze_reminder", "arguments": {"reminder_id": row["reminder_id"], "due_at": moved.isoformat(), "was": row["was"]}}


def said(spec: dict, clean: dict) -> str:
    """An `ask` form's answers as the next turn's words."""
    lines = [spec["title"]]
    for field in spec["fields"]:
        value = clean[field["name"]]
        if field["type"] == "checkbox":
            value = "yes" if value else "no"
        elif "options" in field:
            names = {o["value"]: o["label"] for o in field["options"]}
            value = ", ".join(names[v] for v in (value if isinstance(value, list) else [value]) if v)
        if value:
            lines.append(f"- {field.get('group') + ', ' if field.get('group') else ''}{field['label']}: {value}")
    return "\n".join(lines)
