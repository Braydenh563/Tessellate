"""Source text: the redraw is a browser step run here on the function alone.

L-general-3400: a reminder that ticks a task on a note (in-app Done, undo,
or the notification's Done) redraws that note's card on the open page."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _function(text: str, head: str) -> str:
    start = text.index(head)
    return text[start : text.index("\n}\n", start) + 2]


def _redrawn(path: str, method: str) -> list:
    js = _function(app_js_text(), "async function apiJson(") + _function(app_js_text(), "function afterWrite(") + f"""
const _apiCache = new Map(), drawn = [];
async function api() {{ return {{ json: async () => ({{ entry_id: 7 }}) }}; }}
function refreshEntries(ids) {{ drawn.push(ids); }}
apiJson({json.dumps(path)}, {{ method: {json.dumps(method)} }}).then(() => console.log(JSON.stringify(drawn)));
"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


@pytest.mark.parametrize("path,method", [("/reminders/3/complete?tz_offset_minutes=0", "POST"), ("/reminders/3", "PUT")])
def test_a_reminder_write_redraws_its_note(path, method):
    assert _redrawn(path, method) == [[7]]


def test_a_read_or_another_write_redraws_nothing():
    assert _redrawn("/reminders/3", "GET") == [] and _redrawn("/links", "POST") == []


def test_the_notification_answer_names_the_note(ai_client):
    from tessellate.core import deps, reminder_token

    note = ai_client.post("/entries", json={"content": "- [ ] call the bank"}).json()
    made = ai_client.post("/reminders", json={"text": "call the bank", "due_at": "2030-01-01T09:00:00Z", "entry_id": note["id"]}).json()
    token = reminder_token.mint(made["id"], data_dir=deps.get_config().data_dir)["token"]
    answer = ai_client.post(f"/reminders/{made['id']}/notification-act", json={"token": token, "action": "done"})
    assert answer.json()["entry_id"] == note["id"]
