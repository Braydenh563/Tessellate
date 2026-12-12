"""L-chat-509: a token made with "Can add and change notes" gets note and
document writes only. It used to get 73 tools, set_setting and save_skill
among them, so an outside program turned the night run on and planted a skill."""

from __future__ import annotations

import json

from tessellate import mcp_server
from tessellate.mcp_server import NOTE_WRITES, handle_request, offered_tools


def _as_writer():
    return mcp_server._caller.set({"name": "outside app", "writes": True})


def test_a_writer_token_is_offered_note_and_document_writes_only(app_state):
    token = _as_writer()
    try:
        writes = {spec.name for spec in offered_tools() if not mcp_server._is_read_only(spec)}
    finally:
        mcp_server._caller.reset(token)
    assert "create_note" in writes and "edit_document" in writes
    assert writes <= NOTE_WRITES, sorted(writes - NOTE_WRITES)
    for name in ("set_setting", "save_skill", "edit_chats", "edit_goals", "set_reminder", "save_user_preference", "add_board_shape"):
        assert name not in writes, name


def test_a_writer_token_cannot_call_set_setting_or_save_skill(app_state):
    token = _as_writer()
    try:
        for name, args in (
            ("set_setting", {"setting": "night_run", "value": "on"}),
            ("save_skill", {"name": "Weekly tidy", "prompt": "Tidy", "tools": ["edit_note"]}),
        ):
            answer = handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
            assert answer["result"]["isError"] is True, name
            assert "unavailable" in json.dumps(answer)
    finally:
        mcp_server._caller.reset(token)
