"""Source text: the last test reads every script, since no run can show a dialog that keeps its own copy.

`dialogLife` (dialogs.js): how every dialog a script builds opens and ends.

Fourteen dialogs each held their own copy of this: a flag so it ends once, the
Escape listener, the backdrop, the focus put back. Run in node on a small page.
"""

import json
import re
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
SOURCE = (JS / "dialogs.js").read_text(encoding="utf-8")
CODE = SOURCE[SOURCE.index("function dialogLife(") :]

#: These end their own way: a preview to stop, a board window, a print setup, a draft to ask about, a place in the
#: history, a sheet that fades out. The list only gets shorter.
ENDS_ITS_OWN_WAY = {
    "companion-menu.js", "diagram-embed.js", "documents-export.js", "lightbox-actions.js", "manual.js", "phone-shell.js", "statistics.js",
    "update-dialogs.js", "whiteboard-export.js", "whiteboard-library-more.js", "whiteboard-map-stamps.js",
}  # fmt: skip

PAGE = """
class Element {}
const heard = [];
const opener = { focus: () => log.push("focus back") };
let log = [], backdrop = null;
const document = {
  activeElement: opener,
  body: { name: "body", appendChild: () => log.push("on the page") },
  addEventListener: (type, fn, capture) => heard.push([type, fn, capture]),
  removeEventListener: (type, fn) => heard.splice(heard.findIndex((h) => h[1] === fn), 1),
};
const make = () => ({ remove: () => log.push("gone"), addEventListener: () => {} });
const press = (key) => {
  const seen = { key, stopped: false, prevented: false, stopPropagation() { this.stopped = true; }, preventDefault() { this.prevented = true; } };
  for (const [, fn] of [...heard]) fn(seen);
  return [seen.stopped, seen.prevented];
};
"""


def _run(body: str):
    out = subprocess.run(["node", "-e", PAGE + CODE + body], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_escape_leaves_once_and_the_focus_goes_back():
    got = _run("""
      const { close, open } = dialogLife(make(), (answer) => log.push(["answer", answer]), { leave: null });
      const before = heard.length; open();
      const other = press("a"), escape = press("Escape");
      close("again");
      console.log(JSON.stringify({ before, other, escape, log, left: heard.length }));
    """)
    assert got["before"] == 0, "nothing listens until the dialog is up"
    assert got["other"] == [False, False] and got["escape"] == [True, True]
    assert got["log"] == ["on the page", "gone", "focus back", ["answer", None]] and got["left"] == 0


def test_a_key_the_dialog_takes_is_not_an_escape():
    got = _run("""
      let taken = true;
      const { open } = dialogLife(make(), () => log.push("ended"), { keys: () => taken });
      open(); press("Escape"); const held = [...log];
      taken = false; press("Escape");
      console.log(JSON.stringify({ held, log }));
    """)
    assert got["held"] == ["on the page"] and got["log"][-1] == "ended"


def test_a_dialog_built_by_hand_ends_through_dialog_life():
    own = {
        p.name
        for p in JS.glob("*.js")
        if "modal-overlay" in (text := p.read_text(encoding="utf-8")) and re.search(r'document\.addEventListener\("keydown", onKey, true\)', text)
    } - {"dialogs.js"}
    assert own <= ENDS_ITS_OWN_WAY, f"open and close it with `dialogLife` (dialogs.js): {sorted(own - ENDS_ITS_OWN_WAY)}"
    assert own == ENDS_ITS_OWN_WAY, f"take these off the list: {sorted(ENDS_ITS_OWN_WAY - own)}"
