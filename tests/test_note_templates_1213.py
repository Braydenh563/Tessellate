"""Source text: the built-in templates are a constant in capture-ask.js shared with the server's list, read here; inserting one is a browser gesture. The owner, 2026-12-13: "add more and improve the note templates and also
make them more impressive". The built-ins are twelve, each with a one-line
description for the picker, short enough to be saved as an edit (2,000
characters, `routes_settings.TemplateItem`), and a "/" menu insert fills
`{weekday}` with one brace as the picker does."""

from __future__ import annotations

import json
import re

from tests._app_js import app_js_text


def _builtins() -> list[dict]:
    js = app_js_text()
    block = js[js.index("const BUILTIN_TEMPLATES = [") :]
    block = block[: block.index("];")]
    row = re.compile(r'^\s*\{ name: ("(?:[^"\\]|\\.)*"), description: ("(?:[^"\\]|\\.)*"), content: ("(?:[^"\\]|\\.)*") \},$')
    found = [row.match(line) for line in block.splitlines()[1:]]
    assert all(found), "a built-in row that is not one line of name, description and content"
    return [dict(zip(("name", "description", "content"), map(json.loads, hit.groups()))) for hit in found]


def test_twelve_built_ins_each_described_and_editable():
    rows = _builtins()
    assert len(rows) == 12, [row["name"] for row in rows]
    for row in rows:
        assert row["description"] and len(row["description"]) <= 200, row["name"]
        assert len(row["content"]) <= 2000, row["name"]
        assert "{{cursor}}" in row["content"], row["name"]
        assert chr(0x2014) not in row["content"] + row["description"], row["name"]


def test_only_variables_the_fill_knows():
    known = {"date", "weekday", "time", "cursor", "clipboard"}
    for row in _builtins():
        names = set(re.findall(r"(?<!\$)\{\{?(\w+)\}\}?", row["content"]))
        assert names <= known, (row["name"], names - known)


def test_the_slash_menu_fills_weekday_with_one_brace():
    js = app_js_text()
    body = js[js.index("function noteTemplateText(") :][:1500]
    assert r"\{\{?weekday\}\}?" in body
