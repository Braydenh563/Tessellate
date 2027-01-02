"""Private spaces in the window (INBOX 1727): the switch, the lock, the questions.

The server's half is `tests/test_private_spaces.py`; this holds the wiring a
person meets: the Private switch in New space and Edit space (the
`.setting-check` recipe), the lock glyph in the switcher, the lazy file that
unlocks and asks, the note menu's locked Private row, the move-out question
and the help that says all of it.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.ai import help_topics_more
from tests._js_scope import unwrapped, canvas_text
from tests._app_js import index_html_text, with_pieces
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
INDEX = index_html_text()
LAZY = (JS / "private-spaces.js").read_text(encoding="utf-8")


def _dialog(dialog_id: str) -> str:
    start = INDEX.index(f'<sheet-host id="{dialog_id}"')
    return INDEX[start : INDEX.index("</sheet-host>", start)]


def test_new_space_and_edit_space_carry_a_private_switch_with_help():
    """Built on first open (the boot document's element cap), from the recipes."""
    assert 'row.className = "setting-check space-private-row";' in LAZY
    assert 'input.setAttribute("role", "switch");' in LAZY
    assert 'help.setAttribute("data-help-for", `${prefix}-help`);' in LAZY and "initHelpToggles(head);" in LAZY
    finder = (JS / "spaces-find.js").read_text(encoding="utf-8")
    assert 'privateSpaces("mount", "space-create");' in finder and 'mount("space-edit");' in LAZY
    for dialog_id in ("space-create-dialog", "space-edit-dialog"):
        assert '<p id="' + dialog_id.replace("-dialog", "-error") + '"' in _dialog(dialog_id)


def test_the_create_request_sends_the_switch_and_the_switcher_draws_a_lock():
    finder = (JS / "spaces-find.js").read_text(encoding="utf-8")
    assert 'is_private: $("space-create-private")?.checked === true' in finder
    assert 'mark("ph-lock-simple", "a private space")' in finder and "isPrivate: Boolean(space.is_private)" in finder
    assert 'privateSpaces("enter", activeSpaceId())' in finder


def test_the_lazy_file_is_registered_and_exports_one_name():
    lazy = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    #: hello-unlock.js rides in the same bundle (INBOX 1727's Windows Hello), after it.
    assert 'privateSpaces: ["/css/private-spaces-lazy.css", "/js/private-spaces.js", "/js/hello-unlock.js"]' in lazy
    assert 'privateSpaces: ["privateSpaces"]' in lazy
    assert "Object.assign(window, { privateSpaces });" in LAZY


def test_it_unlocks_with_the_password_or_pin_and_locks_on_close():
    assert '"/private-spaces/unlock"' in LAZY and "Password or PIN" in LAZY
    assert 'window.addEventListener("pagehide"' in LAZY and '"/private-spaces/lock"' in LAZY
    assert '"/private-spaces/touch"' in LAZY


def test_leaving_asks_keep_private_first():
    assert 'cancelLabel: "Keep it private"' in LAZY and 'confirmLabel: "Make it ordinary"' in LAZY
    batch = unwrapped((JS / "batch-space.js").read_text(encoding="utf-8"))
    assert 'privateSpaces("askKeep"' in batch and "keep_private: keepPrivate" in batch


def test_a_notes_private_row_is_locked_on_inside():
    menu = unwrapped((JS / "entry-menu.js").read_text(encoding="utf-8"))
    assert '"Move it out of this space to share it"' in menu and "disabled: true" in menu


def test_the_idle_minutes_are_in_settings():
    assert 'id="account-private-idle"' in INDEX
    assert 'setPreference("private_space_idle_minutes"' in with_pieces("settings-controls.js")


def test_the_guide_explains_private_spaces():
    topic = next(t for t in help_topics_more.MORE_TOPICS if t["id"] == "private-spaces")
    for words in ("Keep it private", "Make it ordinary", "Move it out of this space to share it", "A private reminder", "PIN"):
        assert words in topic["body"]


def test_a_private_reminder_is_announced_by_its_notice():
    """Round 2: the browser's notification, toast and centre say "A private
    reminder" (the server's `notice`), never the words."""
    status = frontend_text("status.js")
    assert ".map((r) => ({ ...r, ...r.notice }))" in status


def test_the_graph_draws_a_sealed_link_end_as_a_muted_dashed_node():
    canvas = canvas_text()
    assert "private: [1, 2]" in canvas
    assert 'node.type === "private") return `${node.preview}\\nIn a locked private space`' in canvas
    assert 'node.type === "unresolved" || node.type === "private") return gcTokens.muted' in canvas


def test_a_locked_backlink_carries_no_sentence():
    """The server's row for a sealed source is not a "note" row, the only
    kind whose sentence the Connections sheet borrows."""
    connections = (JS / "connections.js").read_text(encoding="utf-8")
    assert 'if (row.kind === "note" && !context.has(row.id))' in connections


def test_the_idle_lock_is_noticed_from_an_open_state():
    """The touch's answer is read against the state the unlock just set."""
    assert "state.status = { ...(state.status || {}), open: true };" in LAZY
    assert 'toastAction("Private spaces locked.", "Unlock", unlock)' in LAZY
    assert "setInterval" not in LAZY


def test_deleting_a_locked_space_asks_for_the_password_and_sends_again():
    """L697: the 423 used to land as a bare message with no way to unlock."""
    text = unwrapped((JS / "batch-space.js").read_text(encoding="utf-8"))
    start = text.index("async function spaceDeleteSubmit")
    body = text[start : text.index("\n}\n", start)]
    assert "answered.status === 423" in body
    assert 'privateSpaces("unlock")' in body
    assert '(await privateSpaces("unlock"))) answered = await send();' in body


def test_a_move_into_a_locked_space_asks_for_the_password_and_goes_on():
    """The server's 423 was a toast for a file and "They are all in Vault already." for a note, which had not moved."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    code = """
const fs = require("fs"), said = [];
let locked = true, yes = true;
Object.assign(globalThis, { window: globalThis, SPACE_ALL: "all", spacesCache: [], activeSpaceId: () => "default",
  nounCount: (n, w) => `${n} ${w}`, batchNoun: (ids) => `${ids.length} note`, refreshEntries: async () => {}, pushUndo: () => ({}),
  toast: (w) => said.push(w), toastAction: (w) => said.push(w), confirmDialog: async () => false,
  privateSpaces: async () => { said.push("asked"); if (yes) locked = false; return yes; },
  apiJson: async () => { if (locked) throw Object.assign(new Error("Unlock first."), { status: 423 }); return { moved: 1, from: { default: [1], 1: "default" }, linked: [] }; } });
eval(fs.readFileSync("frontend/js/batch-space.js", "utf8"));
(async () => {
  const vault = { id: "v", name: "Vault", is_private: true };
  await moveNotesToSpace([1], vault);
  locked = true; yes = false;
  await moveNotesToSpace([1], vault);
  console.log(said.join("|"));
})();
"""
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "asked|Moved 1 to Vault. Hidden whenever it is locked.|asked|Unlock first."
