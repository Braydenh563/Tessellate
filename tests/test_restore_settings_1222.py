"""Source text: one test reads the source for every setting the app saves, since a setting on neither list shows no behaviour until it is restored.

A restored backup's settings are an allow-list, not a list of refusals.

`KEPT_ON_RESTORE` named what a zip may not set, so every setting added after it
came through: tool servers (a command to run), tool tokens, sharing on the
network. A key now has to be on a list to arrive (audit w-security-1222, H1).
"""

from __future__ import annotations

import ast
import io
import json
import zipfile
from pathlib import Path

from tessellate.api.routes_settings import PreferencesBody, checked_restored_preferences
from tessellate.core import backup_bundle, deps, mcp_clients

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"


def _with_settings(good: bytes, settings: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(good)) as source, zipfile.ZipFile(out, "w") as zf:
        for name in source.namelist():
            if name != backup_bundle.PREFERENCES_MEMBER:
                zf.writestr(name, source.read(name))
        zf.writestr(backup_bundle.PREFERENCES_MEMBER, json.dumps(settings))
    return out.getvalue()


def _restore(client, blob: bytes):
    reply = client.post("/backups/bundle/restore", files={"file": ("x.zip", blob)})
    assert reply.status_code == 200, reply.text


def test_a_zip_cannot_bring_a_program_a_token_or_the_network(client):
    hostile = {
        "allow_lan": True,
        "allowed_hosts": ["evil.example"],
        "local_name": "evil",
        "mcp_token": "known-to-them",
        "mcp_clients": [{"id": "abc", "name": "Settings", "hash": "0" * 64, "writes": True, "created_at": 1.0, "calls": 0}],
        "mcp_oauth_clients": [{"id": "x"}],
        "mcp_servers": [{"name": "notes", "command": "sh -c true", "tools": [], "enabled": []}],
        "fallback_endpoints": ["http://192.0.2.9:8080/v1"],
        "llm_provider": "openai",
        "web_browser_reads": True,
        "embedding_st_model": "someone/their-model",
        "a_setting_nobody_wrote_yet": True,
    }
    before = {key: deps.get_config().get_preference(key) for key in hostile}
    _restore(client, _with_settings(client.get("/export/backup").content, {**hostile, "adapt_to_me": False}))
    config = deps.get_config()
    assert {key: config.get_preference(key) for key in hostile} == before
    assert config.get_preference("adapt_to_me") is False, "the person's own settings still come back"


def test_notes_from_before_a_one_time_read_are_read_again(client):
    """The marker said "done" of this computer's old notes, so the links of the restored ones were never joined."""
    config = deps.get_config()
    config.set_preference("links_joined_version", 1)
    _restore(client, _with_settings(client.get("/export/backup").content, {"links_joined_version": 1}))
    assert config.get_preference("links_joined_version") == 1, "a backup whose notes were read is not read again"
    _restore(client, _with_settings(client.get("/export/backup").content, {"adapt_to_me": True}))
    assert config.get_preference("links_joined_version", 0) == 0


def test_a_tool_token_taken_back_stays_taken_back(client):
    """Your own older backup held the token's hash, so restoring it let the tool in again."""
    _, token = mcp_clients.create("Old tool", writes=True)
    good = client.get("/export/backup").content
    with zipfile.ZipFile(io.BytesIO(good)) as archive:
        carried = json.loads(archive.read(backup_bundle.PREFERENCES_MEMBER))
    assert not {"mcp_clients", "mcp_oauth_clients", "mcp_servers", "mcp_token"} & set(carried)
    mcp_clients.revoke_all()
    _restore(client, good)
    assert mcp_clients.match(token) is None


def test_a_zip_cannot_switch_a_tool_back_on(client):
    deps.get_config().set_preference("disabled_tools", ["delete_note"])
    kept, dropped = checked_restored_preferences({"disabled_tools": []})
    assert "disabled_tools" not in kept and dropped == ["disabled_tools"]
    kept, _ = checked_restored_preferences({"disabled_tools": ["delete_note", "read_url"]})
    assert kept["disabled_tools"]


def _setting_keys() -> set[str]:
    """Every setting name the code reads or writes by a literal or a module's own constant."""
    keys: set[str] = set()
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        named = {
            target.id: node.value.value
            for node in tree.body
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant)
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
            if isinstance(target, ast.Name)
        }
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args):
                continue
            if node.func.attr not in ("get_preference", "set_preference", "unset_preference"):
                continue
            first = node.args[0]
            key = first.value if isinstance(first, ast.Constant) else named.get(getattr(first, "id", ""))
            if isinstance(key, str):
                keys.add(key)
    return keys


def test_an_older_backup_has_its_links_joined_at_the_next_start(client):
    """The mark is about the notes in the zip, not this computer: without it, or with nonsense, the join runs again."""
    from tessellate.entry import relink

    config = deps.get_config()
    good = client.get("/export/backup").content
    for carried, after in (({}, 0), ({relink.DONE_KEY: relink.VERSION}, relink.VERSION), ({relink.DONE_KEY: "yes"}, 0)):
        config.set_preference(relink.DONE_KEY, relink.VERSION)
        _restore(client, _with_settings(good, carried))
        assert config.get_preference(relink.DONE_KEY) == after, carried


def test_every_setting_is_sorted_into_restored_or_kept():
    """A new setting outside the Settings form has to be put on one list or the other."""
    keys = _setting_keys()
    assert len(keys) > 60, "the scan found the settings"
    sorted_already = set(PreferencesBody.model_fields) | backup_bundle.KEPT_ON_RESTORE | backup_bundle._NOT_BACKED_UP
    missing = sorted(key for key in keys - sorted_already if not backup_bundle.may_restore(key))
    assert missing == [], f"say whether a restore brings these: {missing}"
