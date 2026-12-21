"""`GET /entries?lean=true` (L-general-2209): fields at their default are left out, the page puts them back."""

from __future__ import annotations

import json
import re

from tessellate.api.schemas import EntryOut
from tessellate.entry import manager
from tests._app_js import app_js_text


def _notes(session, count=30):
    for n in range(count):
        manager.create_entry(session, f"# Note {n}\n\nBody {n}.", category_name="Home", tags=["t"])


def test_lean_rows_are_a_strict_subset_with_equal_values(client, session):
    _notes(session)
    full = client.get("/entries?preview=300&limit=100").json()
    lean_response = client.get("/entries?preview=300&limit=100&lean=true")
    lean = lean_response.json()
    assert lean_response.headers["X-Total-Count"] == "30"
    assert len(lean) == len(full)
    defaults = {k: f.get_default(call_default_factory=True) for k, f in EntryOut.model_fields.items() if not f.is_required()}
    for a, b in zip(full, lean):
        assert set(b) <= set(a)
        for key in set(a) - set(b):
            assert a[key] == defaults[key], key
        for key in b:
            assert a[key] == b[key]


def test_lean_is_at_least_a_third_smaller(client, session):
    _notes(session, 100)
    full = len(client.get("/entries?preview=300&limit=100").content)
    lean = len(client.get("/entries?preview=300&limit=100&lean=true").content)
    assert lean < full * 0.67, (lean, full)


def test_the_page_table_of_defaults_equals_the_schema(client):
    js = app_js_text()
    block = re.search(r"const ENTRY_DEFAULTS = (\{.*?\});", js, re.S)
    assert block, "ENTRY_DEFAULTS missing"
    table = json.loads(block.group(1))
    schema = {k: f.get_default(call_default_factory=True) for k, f in EntryOut.model_fields.items() if not f.is_required()}
    assert table == schema
