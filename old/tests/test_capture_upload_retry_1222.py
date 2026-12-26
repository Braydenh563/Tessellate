"""Saving a note with a picture or a file, when the server says no (hunt 2026-12-22).

Measured in the browser: a save refused twice and pressed a third time left
"retry-pic.png" in the Library three times, one per press. And a file the
server refused after the note was saved was dropped with a passing toast: no
chip, no way to send it again.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STUBS = """
let captureStagedImages = [], captureStagedFiles = [], refuse = new Set(), loads = 0;
const sent = [], notices = [], drawn = [];
class FormData { append(k, value) { this[k] = value; } }
const authHeaders = () => ({}), lazyScript = async () => {};
const toast = (m) => notices.push({ m }), toastAction = (m, label, run) => notices.push({ m, label, run });
const renderCaptureFiles = () => drawn.push(captureStagedFiles.length), refreshEntries = async () => { loads += 1; };
const prefsCache = { new_notes_private: false }, stagedImageUrl = (key) => "staged:" + key, createNoteSafely = {};
const heldFilesKeep = (slot, file, send) => send(), privately = [];
const apiJson = async (path, { body }) => { sent.push(body.file.name); privately.push(body.private || ""); return { url: "/media/" + sent.length }; };
const api = { upload: async (path, form) => { if (refuse.has(form.file.name)) throw new Error("Disk full"); sent.push(path + " " + form.file.name); } };
"""


def _node(script: str):
    source = (JS_DIR / "capture-upload.js").read_text(encoding="utf-8")
    out = subprocess.run(["node", "-e", STUBS + source + "(async () => {" + script + "})();"], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_second_press_of_save_sends_the_picture_once():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(
        """
  captureStagedImages = [{ key: "a", file: { name: "pic.png" } }];
  const words = "![pic.png](staged:a)", first = await commitCaptureImages(words), second = await commitCaptureImages(words);
  console.log(JSON.stringify([sent, first, second]));
"""
    )
    assert got == [["pic.png"], {"a": "/media/1"}, {"a": "/media/1"}]


def test_a_private_note_seals_its_picture_even_one_already_sent_readable():
    """L-general-3340: Private pressed after a refused save sends the picture again, sealed; a picture no longer in
    the words is not sent at all, and one whose bytes are not here stops the save instead of leaving a dead address."""
    got = _node(
        """
  captureStagedImages = [{ key: "a", file: { name: "a.png" } }, { key: "b", file: { name: "b.png" } }];
  const words = "![a.png](staged:a)";
  await commitCaptureImages(words, {}); await commitCaptureImages(words, { private: true }); await commitCaptureImages(words, { private: true });
  let refused = ""; try { await commitCaptureImages("![c.png](staged:c)", {}); } catch (error) { refused = error.message; }
  console.log(JSON.stringify([sent, privately, refused]));
"""
    )
    assert got[:2] == [["a.png", "a.png"], ["", "true"]]
    assert "c.png" in got[2]


def test_a_refused_file_can_be_sent_again_to_the_same_note():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(
        """
  captureStagedFiles = [{ name: "a.csv" }, { name: "b.csv" }];
  refuse.add("b.csv");
  await uploadStagedFiles(7);
  const said = notices.map((n) => [n.m, n.label]);
  refuse.clear(); captureStagedFiles = [{ name: "next.csv" }];
  await notices[0].run();
  console.log(JSON.stringify([said, sent, captureStagedFiles.length, loads]));
"""
    )
    #: The next note's own waiting file is not taken along.
    assert got == [[["b.csv: Disk full", "Try again"]], ["/entries/7/files a.csv", "/entries/7/files b.csv"], 1, 2]
