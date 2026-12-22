"""Text the store cannot hold is a 422, never a 500 (audit 2026-12-21, B2 to B4)."""

from __future__ import annotations

import pytest

JSON = {"content-type": "application/json"}


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("PUT", "/models/hf-token", '{"token":"\\ud800"}'),
        ("PUT", "/entries/{n}/properties", '{"properties":{"k":"\\ud800"}}'),
    ],
)
def test_lone_surrogate_is_422(client, method, url, body):
    n = client.post("/entries", json={"content": "x"}).json()["id"]
    assert client.request(method, url.format(n=n), content=body, headers=JSON).status_code == 422


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("PUT", "/preferences", '{"ui_state":{"a":"cut \\ud83d"}}'),
        ("PUT", "/preferences", '{"disabled_tools":["\\ud83d"]}'),
        ("PUT", "/preferences", '{"ui_state":{"\\uDE00":"a key"}}'),
        ("PUT", "/kept-words", '{"fields":{"note:1":"cut \\ud83d"}}'),
        ("POST", "/logs/client", '{"level":"warning","message":"cut \\ud83d"}'),
    ],
)
def test_half_an_emoji_is_refused_before_it_is_kept(client, method, url, body):
    """It was saved (a JSON file holds the escape), and from then on every read of it was a 500: the settings
    stayed unreadable over restarts (security review 2026-12-22)."""
    assert client.request(method, url, content=body, headers=JSON).status_code == 422
    for read in ("/preferences", "/kept-words", "/debug/health"):
        assert client.get(read).status_code == 200, read


def test_a_whole_emoji_and_a_written_out_escape_are_kept(client):
    body = '{"ui_state":{"a":"\\ud83d\\ude00 and the text \\\\ud83d"}}'
    sent = client.put("/preferences", content=body, headers=JSON)
    assert sent.status_code == 200
    assert client.get("/preferences").json()["ui_state"]["a"] == "\U0001f600 and the text \\ud83d"


def test_settings_saved_with_half_an_emoji_read_again(tmp_path):
    """A file written before the check: the bad half reads as the replacement mark, the rest as it was."""
    from tessellate.core.config import ConfigManager

    path = ConfigManager(tmp_path).preferences_path
    path.write_text('{"ui_state":{"a":"kept \\ud83d","b":"\\ud83d\\ude00"}}', encoding="utf-8")
    assert ConfigManager(tmp_path).get_preference("ui_state") == {"a": "kept \ufffd", "b": "\U0001f600"}


def test_nul_in_property_key_is_not_a_500(client):
    n = client.post("/entries", json={"content": "x"}).json()["id"]
    r = client.put(f"/entries/{n}/properties", content='{"properties":{"a\\u0000b":"x"}}', headers=JSON)
    assert r.status_code < 500


def test_nul_in_backup_name_is_404(client):
    assert client.get("/backups/summary?name=%00").status_code == 404
