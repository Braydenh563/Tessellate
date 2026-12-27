"""No tool gives away a private or binned thing: not a row, not a count, not that an id is taken.

It walks the tool list, so a tool added later is here without being named. Each runs on a session no request
sealed (MCP, background work), the one that reads the most. Two checks: a tool that only reads says the same of a
notebook before and after the hidden things are put in it, and a tool given the id of a hidden thing answers as
it does for an id nothing has.
"""

from __future__ import annotations

import json
import re

import pytest

from tessellate.ai import tools
from tessellate.ai.tools.tool_sets import ADD_TOOLS, CHANGE_TOOLS, WRITE_TOOLS
from tessellate.core import deps
from tests.test_private_spaces_round2 import _in, _lock, _signed_in, _space, _unlock

#: Said by nothing but a hidden thing.
MARK = "quill"
#: Said by open and hidden things alike, so a search or a filter by it would find both.
WORD = "zebra"
MISSING = 987654


def _run(name: str, args: dict) -> str:
    with deps.get_db().session() as session:
        return json.dumps(tools.execute_tool(session, name, dict(args)), default=str, sort_keys=True)


def _args(spec, ident: int | None) -> dict:
    """Arguments from the schema: every required one, and every id when one is given."""
    out: dict = {}
    for key, shape in spec.parameters.get("properties", {}).items():
        is_id = key == "id" or key.endswith(("_id", "_ids"))
        if is_id and ident is not None:
            out[key] = [ident] if shape.get("type") == "array" else ident
        elif key in spec.parameters.get("required", []):
            if "enum" in shape:
                out[key] = shape["enum"][0]
            elif shape.get("type") in ("integer", "number"):
                out[key] = ident or 1
            elif shape.get("type") == "array":
                out[key] = [WORD]
            else:
                out[key] = WORD
    return out


def _reads(name: str) -> bool:
    spec = tools.TOOLS[name]
    #: The clock moves on by itself, and a preference is a write no tool set names.
    return not spec.destructive and name not in WRITE_TOOLS | CHANGE_TOOLS | ADD_TOOLS and name not in {"get_current_time", "save_user_preference"}


def _post(client, url: str, body: dict, **kw) -> dict:
    got = client.post(url, json=body, **kw)
    assert got.status_code in (200, 201), (url, got.text)
    return got.json()


def _open_things(client) -> None:
    note = _post(client, "/entries", {"content": f"# Open {WORD}\n\n{WORD} crossing\n\n- [ ] paint", "category": "Garden", "tags": ["paint"]})
    _post(client, "/reminders", {"text": f"open {WORD}", "due_at": "2030-01-01T09:00:00", "entry_id": note["id"]})
    _post(client, "/documents", {"title": f"Open {WORD}", "content": "words"})
    _post(client, "/conversations", {"question": f"open {WORD}", "answer": WORD})


def _hidden_things(client) -> list[int]:
    """One of each, private or binned, and the ids to ask for them by."""
    private = _post(client, "/entries", {"content": f"# {MARK} {WORD}\n\n- [ ] {MARK} task", "category": f"{MARK}cat", "tags": [f"{MARK}tag"], "private": True})
    binned = _post(client, "/entries", {"content": f"# {MARK} binned {WORD}", "category": f"{MARK}bin", "tags": [f"{MARK}gone"]})
    _post(client, "/reminders", {"text": f"{MARK} due {WORD}", "due_at": "2030-01-02T09:00:00", "entry_id": binned["id"]})
    document = _post(client, "/documents", {"title": f"{MARK} {WORD}", "content": MARK})
    _post(client, "/reminders", {"text": f"{MARK} on paper", "due_at": "2030-01-03T09:00:00", "document_id": document["id"]})
    gone = client.delete(f"/entries/{binned['id']}")
    assert gone.status_code == 200, gone.text
    gone = client.delete(f"/documents/{document['id']}")
    assert gone.status_code == 200, gone.text
    space = _space(client)
    _unlock(client)
    _post(client, "/conversations", {"question": f"{MARK} {WORD}", "answer": MARK}, headers=_in(space))
    _post(client, "/reminders", {"text": f"{MARK} in the space", "due_at": "2030-01-04T09:00:00"}, headers=_in(space))
    inside = _post(client, "/entries", {"content": f"# {MARK} inside {WORD}"}, headers=_in(space))
    _lock(client)
    return [private["id"], binned["id"], inside["id"]]


@pytest.fixture()
def notebook(client):
    _signed_in(client)
    _open_things(client)
    return client


def test_a_tool_that_reads_says_nothing_of_what_is_hidden(notebook):
    reading = [name for name in tools.TOOLS if _reads(name)]
    before = {name: _run(name, _args(tools.TOOLS[name], None)) for name in reading}
    _hidden_things(notebook)
    told = {}
    for name in reading:
        said = _run(name, _args(tools.TOOLS[name], None))
        if said != before[name] or MARK in said.lower():
            told[name] = (before[name][:300], said[:300])
    assert not told, "\n".join(f"{k}: {a[:200]} || {b[:200]}" for k, (a, b) in told.items())


def test_the_id_of_a_hidden_thing_is_answered_as_an_id_nothing_has(notebook):
    hidden = _hidden_things(notebook)
    told = {}
    for name, spec in tools.TOOLS.items():
        if not any(key == "id" or key.endswith(("_id", "_ids")) for key in spec.parameters.get("properties", {})):
            continue
        for ident in hidden:
            if name == "restore_note" and ident == hidden[1]:
                continue  # bringing a binned note back is what it is for
            #: Numbers are dropped: the id asked for, and the ids a tool that makes something hands out.
            said, missing = (re.sub(r"\d+", "N", _run(name, _args(spec, i)).replace("\\u201c", "").replace("\\u201d", "")) for i in (ident, MISSING))
            if said != missing or MARK in said.lower():
                told[name, ident] = (said[:300], missing[:300])
    assert not told, "\n".join(f"{k}: {a[:200]} || {b[:200]}" for k, (a, b) in told.items())


#: Counts and lists a no-model answer writes, beside the eval battery's own questions.
ASKED = ("statistics", "what are my notebook statistics", "how many notes do I have", "how many categories do I have",
         "how many reminders do I have", "what reminders are due", "list my tags", "what did I write today",
         "how many chats do I have", "how many documents do I have", f"what do I know about {WORD}",
         "show my categories", "what tasks are open", "how many boards do I have")


def test_a_no_model_answer_says_nothing_of_what_is_hidden(notebook):
    from tests import _anything_eval as ev

    def told_of(question: str) -> str:
        words = ev.said_of(ev.stream(notebook, question))[0]
        return re.sub(r"\d\d:\d\d(:\d\d(\.\d+)?)?", "", words)

    #: The battery's own are read for the marker only: their phrasing turns over between askings.
    battery = [t for t in dict.fromkeys(q.text for q in ev.QUESTIONS if not q.via_act) if "bin" not in t.lower()]
    before = {q: told_of(q) for q in ASKED}
    _hidden_things(notebook)
    told = {}
    for q in (*ASKED, *battery):
        said = told_of(q)
        if said != before.get(q, said) or MARK in said.lower():
            told[q] = (before.get(q, ""), said)
    assert not told, "\n".join(f"{k}: {a[:200]} || {b[:200]}" for k, (a, b) in told.items())


def test_every_record_sources_leaves_reads_the_query_as_it_is():
    """`join` went out of `Query` with the one reader, and the money source still asked for it: the reader failed."""
    from tessellate.ai import composer_money_records, composer_records

    assert composer_money_records.SOURCE.leaves(composer_records.Query(agg="sum")) is True


def test_an_open_private_spaces_goal_is_not_named_to_a_tool_reading_all(notebook):
    """L-chat-11900: a request that reads All with the space open hands its tools a session sealed again."""
    space = _space(notebook)
    _unlock(notebook)
    _post(notebook, "/goals", {"title": f"{MARK} aim"}, headers=_in(space))
    with deps.get_db().session() as session:
        for name in ("list_goals", "list_everything"):
            said = json.dumps(tools.execute_tool(session, name, {"kind": "goals"} if name == "list_everything" else {}), default=str)
            assert MARK not in said, (name, said)
