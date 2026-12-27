"""Source text: the functions are lifted out of the page's scripts and run in node, as no browser runs in this suite.

Signed in without a password, private notes are still locked, and the app says so and offers the way in.

Found by driving it: Settings, "Make all private", answered "Unlock the app first" in an app that was open,
with nothing on the page to unlock.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tessellate.core import vault
from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]


def test_make_all_private_asks_for_the_password_first():
    body = app_js_text().split('wire("account-make-all-private").addEventListener', 1)[1].split("/entries/make-all-private", 1)[0]
    assert "ensureVaultOpen()" in body


def test_the_refusal_names_private_notes_and_is_written_once():
    assert "private notes" in vault.LOCKED and "the app" not in vault.LOCKED
    said = [p for p in (ROOT / "src").rglob("*.py") if re.search(r"Unlock the app first", p.read_text()) and p.name != "vault.py"]
    assert said == []


def test_a_locked_vault_answers_with_those_words(client):
    note = client.post("/entries", json={"content": "gate code"}).json()
    vault.close()
    for path, body in (("/entries/make-all-private", {"confirm": True}), ("/entries/privacy-many", {"ids": [note["id"]], "private": True}),
                       (f"/entries/{note['id']}/privacy", {"private": True}), ("/entries", {"content": "x", "private": True})):
        answer = client.post(path, json=body)
        said = answer.json()
        assert (answer.status_code, said["detail"], said["code"]) == (409, vault.LOCKED, "private_locked"), path


def _refuse(*, code: str, write: bool = True, opens: bool = True, unlocked: bool = False) -> dict:
    """`api.refuse` alone in node, against one answer from the server."""
    body = app_js_text().split("api.refuse = async", 1)[1].split("\n};\n", 1)[0]
    script = f"""
const api = async (_path, options) => options.unlocked; let vaultOpen = true; let asked = 0;
const toast = {{ refused: new Set() }}, recordBrowserLog = () => {{}}, setActiveSpace = () => {{}}, SPACE_ALL = "all";
const plainHttpError = (_status, detail) => detail;
const ensureVaultOpen = async () => {{ asked += 1; return vaultOpen || {json.dumps(opens)}; }};
api.refuse = async{body}
}};
(async () => {{
  const response = {{ status: 409, json: async () => ({{ detail: "Unlock private notes first.", code: {json.dumps(code)} }}) }};
  let again = null, error = null;
  try {{ again = await api.refuse(response, "/entries", {{ method: "POST", unlocked: {json.dumps(unlocked)} }}, false, {json.dumps(write)}); }}
  catch (e) {{ error = e.message; }}
  console.log(JSON.stringify({{ again, error, asked }}));
}})();
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)


def test_a_save_that_private_notes_refused_asks_for_the_password_and_is_sent_again():
    """Every way to make a note (some twenty) ended in the refusal with "New notes start private" on."""
    assert _refuse(code="private_locked") == {"again": True, "error": None, "asked": 1}


def test_not_now_says_why_and_a_second_refusal_is_not_asked_about_again():
    assert _refuse(code="private_locked", opens=False) == {"again": None, "error": "Unlock private notes first.", "asked": 1}
    assert _refuse(code="private_locked", unlocked=True)["asked"] == 0


def test_another_refusal_and_a_background_write_ask_nothing():
    assert _refuse(code="conflict")["asked"] == 0
    assert _refuse(code="private_locked", write=False)["asked"] == 0


def test_the_password_prompt_over_a_quick_note_is_not_taken_for_a_lock():
    """The prompt closed the box for good, so "Not now" left the words in a box nobody could see, and it told the
    quick capture window that the notebook was locked, which empties it."""
    js = (ROOT / "frontend" / "js" / "quick-note.js").read_text(encoding="utf-8")
    watcher = js.split("$(\"quick-note\").close();\n        if (", 1)[1].split("observe(lock", 1)[0]
    assert watcher.index('dataset.mode === "prompt") return') < watcher.index('type: "locked"')
    failed = js.split("async function saveQuickNote()", 1)[1].split("} catch (error) {", 1)[1].split("} finally {", 1)[0]
    assert failed.index("openQuickNote()") < failed.index("quickNoteStatus(error.message, true)")


def test_the_password_prompt_over_the_notes_card_leaves_it_open():
    """The prompt took the focus over the card, which shut it as if the person had moved on: no reason, no words."""
    js = (ROOT / "frontend" / "js" / "capture-card.js").read_text(encoding="utf-8")
    covers = js.split("function captureCardCovers(event)", 1)[1].split("\n  }\n", 1)[0]
    assert covers.index('#lock-overlay[data-mode="prompt"]') < covers.index("closeCaptureCard(false)")
