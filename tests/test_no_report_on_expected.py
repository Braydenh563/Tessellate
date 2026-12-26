"""A condition the app expects is said plainly, never as an error with Report
this (INBOX 648, learnability; found by the no-model crawl,
scratchpad/ui-sweeps/e2e648-crawl.js).

An error toast carries "Report this", which mails the owner a support bundle.
Three presses on a plain install raised one for something that is not a fault:
Dictate with the voice add-on not installed (the hint already says to install
it in Settings, Packages), Compress on a chat with nothing to compress, and
Add on an empty reminder.
"""

from __future__ import annotations

from pathlib import Path

from tests import _js_scope
from tests._app_js import with_pieces
from tests._js_run import function, run

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}\n", start) + 3]


def test_dictation_without_the_add_on_says_where_to_get_it_not_report_this():
    """The hint is the server's (ai/voice.py): it names Settings, Packages. A toast with no error flag offers no report."""
    stands = """let recorder = null, voiceStatus = null; const said = []; const $ = () => null, MediaRecorder = function () {}, toast = (...given) => said.push(given);
      let hint = "Get it in Settings, Packages."; const apiJson = async () => ({ available: false, hint });"""
    said = run(function("gesture-kit.js", "toggleDictation"), stands, """await toggleDictation({ id: "mic" }, {}); hint = "";
      await toggleDictation({ id: "mic" }, {}); return said;""")
    assert said[0] == ["Get it in Settings, Packages."], "asked again at the next press, as the package may be there by then"
    assert len(said) == 2 and len(said[1]) == 1 and said[1][0]


def test_nothing_to_compress_is_not_an_error():
    body = _function(with_pieces("chat.js"), "async function compressChatContext(")
    # The copy now counts the exchanges and shows while muted (L-chat-706); still not an error.
    line = next(ln for ln in body.splitlines() if "Compress needs" in ln)
    assert line.strip().startswith("toast(`") and ", false, { exempt: true }" in line


def test_a_reminder_with_a_field_left_empty_is_not_an_error():
    # Found by the same crawl: Add on the empty Reminders form.
    body = _function((JS / "shell-reminders-late.js").read_text(encoding="utf-8"), "async function addReminder(")
    assert '"A reminder needs text and a due time."' in body
    assert '"Write what to be reminded of."' in body and '"Pick a due time for this reminder."' in body
    assert "toast(!text && !dueValue" in body and ", true)" not in body.split("toast(!text")[1].split("\n")[0]


def test_a_package_action_the_server_refuses_is_a_notice_and_a_failed_request_is_red():
    # OPEN.md: "Another install is already running." and "... is already
    # installed." came back as started: false and were shown as errors.
    text = (JS / "settings-packages.js").read_text(encoding="utf-8")
    assert "toast(result.message, !result." not in text
    #: One place (`packagesPost`) answers all four actions.
    assert text.count('result.failed ? true : result.') == 1
    assert text.count("failed: true, message: e.message") == 1


def test_a_held_quick_note_says_what_happens_to_its_reminder():
    # OPEN.md: a reminder chip on a note saved while the server is away was
    # dropped without a word. L497 moved the intent on: the reminder is now
    # held with the note and set when it goes in, and the toast says that.
    body = _function(_js_scope.unwrapped((JS / "quick-note.js").read_text(encoding="utf-8")), "async function saveQuickNote(")
    queued = body[body.index("if (result.queued) {") :]
    queued = queued[: queued.index("return;")]
    assert "heldReminder ?" in queued and "Its reminder is set then too." in queued


def test_a_silent_write_refused_by_a_restarted_server_shows_the_lock_screen():
    # OPEN.md (scan-1011): changing a setting after the server restarted toasted
    # "Locked" with Open the logs and drew no lock screen, because the PUT is
    # silent. A silent read stays quiet; a silent write now draws it.
    api = (JS / "app.js").read_text(encoding="utf-8")
    assert "lockNow.over(key, !silent || fetchOptions.method)" in api
    over = api[api.index("lockNow.over = ") :]
    assert "else if (loud) showLockScreen(false);" in over[: over.index("\n};")]


def test_the_model_sheets_missing_models_notice_has_a_button_to_settings():
    # OPEN.md: "Open Settings, Models" was words in a toast, none a link.
    text = with_pieces("ai-tools.js")
    assert 'toastAction("Models aren\'t available yet.", "Open Settings, Models", () => openSettingsModal("models"));' in text
