"""Reading a stored JSON blob that may be hand-edited, half-written or missing.

One place for "parse it, and if it is not the shape wanted, answer empty", so a
bad row or file never takes down the screen that reads it.
"""

from __future__ import annotations

import json
from pathlib import Path


def json_dict(raw: str | bytes | None) -> dict:
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def json_list(raw: str | bytes | None) -> list:
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def wrapped_json_object(text: str) -> dict:
    """The `{...}` in a model's reply, chatter around it dropped. ValueError
    when there is none, it does not parse, or it is nested too deeply."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError(f"no JSON object in reply: {text!r}")
    try:
        parsed = json.loads(text[start : end + 1])
    except RecursionError as exc:
        raise ValueError("reply JSON is nested too deeply") from exc
    if not isinstance(parsed, dict):
        raise ValueError("reply JSON is not an object")
    return parsed


def json_file_dict(path: Path) -> dict:
    try:
        return json_dict(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
