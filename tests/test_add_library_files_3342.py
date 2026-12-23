"""Source text: the wiring (each door calls the one module) is read; the module itself runs in node, as no browser runs here.

One way into the Library for a file, which says where the file went (L-general-3342, 3344).

Create's "Upload a file" always opened Files, whose picker took no picture; the command palette had no upload;
a picture pasted on the Library did nothing and said nothing. library-add-files.js is what they all call now.
The real file runs under node against a small page.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, app_js_text, picture_name_js, script_file_text, with_pieces

ADD = picture_name_js() + (JS_DIR / "library-add-files.js").read_text(encoding="utf-8")

PAGE = """
globalThis.window = globalThis;
const log = { sent: [], docs: [], toasts: [], opened: [], taken: 0 };
const on = JSON.parse(process.argv[1]);
let paste;
const tab = (where) => ({ getAttribute: () => String(on.sub === where), click: () => log.opened.push(where) });
globalThis.document = {
  addEventListener: (name, fn) => { if (name === "paste") paste = fn; },
  getElementById: (id) => id === "tab-library" ? { classList: { contains: () => !on.library } } : tab(id.replace("library-subtab-", "")),
  querySelector: () => (on.over ? {} : null),
};
globalThis.FormData = class { constructor() { this.f = {}; } append(k, v) { this.f[k] = v; } };
const heldFilesKeep = (slot, file, send) => send();
const api = { upload: async (path, form) => {
  if (on.gone) throw new Error("The server is not answering.");
  if (/heic$/.test(form.f.file.name)) throw Object.assign(new Error("HEIC pictures cannot be shown here."), { status: 415 });
  log.sent.push(form.f.file.name); return { json: async () => ({ id: 1 }) }; } };
const pushUploadUndo = () => {}, renderLibraryImagesGallery = () => {}, loadLibrary = async () => {}, switchTab = async () => {};
const ensureModule = async () => true, importLibraryDocuments = async (files) => log.docs.push(...files.map((f) => f.name));
const toast = (m) => log.toasts.push(m), toastAction = (m, label) => log.toasts.push(`${m} [${label}]`);
"""


def _run(body: str, **on) -> dict:
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    script = PAGE + ADD + f"(async () => {{ {body}; await new Promise((r) => setTimeout(r, 5)); console.log(JSON.stringify(log)); }})();"
    out = subprocess.run([node, "-e", script, json.dumps({"library": True, "sub": "all", **on})], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _add(names: list[str], options: str = "", **on) -> dict:
    return _run(f"await addLibraryFiles({json.dumps([{'name': n} for n in names])}{options})", **on)


def test_it_says_where_the_file_went_and_offers_the_way_there():
    assert _add(["lease.pdf"], sub="images")["toasts"] == ["Added “lease.pdf” to your Library, under Files. [Show it]"]
    assert _add(["shot.png"], sub="images")["toasts"] == ["Added “shot.png” to your Library, under Images."]
    assert _add(["a.png", "b.png", "c.pdf"], sub="images")["toasts"] == ["Added 3 files to your Library: 2 under Images, 1 under Files. [Show it]"]


def test_a_picked_file_opens_the_tab_that_holds_it():
    got = _add(["shot.png"], ", { open: true }", library=False)
    assert got["opened"] == ["images"] and got["toasts"] == ["Added “shot.png” to your Library, under Images."]


def test_words_become_a_document_and_a_refused_picture_does_not():
    got = _add(["a.md", "b.heic"])
    assert got["docs"] == ["a.md"] and got["sent"] == []
    assert got["toasts"] == ["b.heic: HEIC pictures cannot be shown here."]


def test_no_server_offers_to_try_again():
    assert _add(["a.png"], gone=True)["toasts"] == ["a.png: The server is not answering. [Try again]"]


PASTE = """
const plain = { closest: () => null }, field = { closest: () => ({}) };
const at = (target, words, taken) => paste({ target, defaultPrevented: taken, preventDefault: () => (log.taken += 1),
  clipboardData: { getData: () => words, files: [{ name: "image.png" }] } });
"""


def test_a_picture_pasted_on_the_library_is_added_to_it():
    got = _run(PASTE + "at(plain, '', false)")
    assert got["taken"] == 1 and got["sent"] == ["image.png"]
    assert got["toasts"] == ["Added “image.png” to your Library, under Images. [Show it]"]


def test_a_paste_something_else_takes_is_left_alone():
    for body, on in [("at(field, '', false)", {}), ("at(plain, 'words', false)", {}), ("at(plain, '', true)", {}), ("at(plain, '', false)", {"library": False}), ("at(plain, '', false)", {"over": True})]:
        got = _run(PASTE + body, **on)
        assert got["taken"] == 0 and got["sent"] == [], (body, on)


def test_every_door_uses_it():
    assert "await addLibraryFiles(files)" in script_file_text("library-selectbars.js")
    assert "run: () => addLibraryFiles.pick()" in script_file_text("library-create-skills.js")
    assert "await addLibraryFiles(" in script_file_text("file-drop.js")
    assert '"ph:upload-simple Upload a file"' in script_file_text("app-features.js")
    assert "/js/library-add-files.js" in app_js_text() or "/js/library-add-files.js" in script_file_text("lazy-entries.js")


def test_the_picker_offers_only_what_the_upload_takes():
    offered = with_pieces("library-docs-images.js")
    assert "image/heic" not in offered and "image/tiff" not in offered


def test_a_refused_picture_is_told_what_to_do(client):
    got = client.post("/media/upload", files={"file": ("a.heic", b"x" * 40, "image/heic")}, data={"direct": "true"})
    assert got.status_code == 415
    assert got.json()["detail"] == "HEIC pictures cannot be shown here. Save it as a JPEG or PNG and add that."
