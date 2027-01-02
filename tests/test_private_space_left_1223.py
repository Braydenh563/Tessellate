"""What was put in or half typed in a private space stays there when it is left (L-general-5505, L-general-5507).

Measured before: a picture and a file waiting in Capture's tray were still in it in the next, ordinary space, whose
note was then saved with them; chat's half-typed words stayed in the box and were written to this tab's storage as
plain text; and a private space's files were put back into an ordinary space's Capture by a reload.
"""

from __future__ import annotations

import re
import shutil

import pytest

from tests._app_js import JS_DIR
from tests.test_private_words_in_the_browser_3722 import WORDS, _page

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: `go(page, id)`: what space-swap.js does, as far as these files hear it: the leaving, the chat emptied, the arrival.
GO = """
const go = async (one, id) => {
  const from = one.space || "home"; one.fire("spaceleave"); one.space = id;
  one.ctx.attachedImages = []; one.ctx.keep?.(); one.keep("chat", []);
  one.fire("spacechange", { detail: { id, from } }); await rest();
};
const wire = (one) => { const c = one.ctx; c.renderCaptureFiles = () => one.keep("capture", [...c.captureStagedImages, ...c.captureStagedFiles.map((f) => ({ file: f }))]);
  c.renderImageAttachments = () => one.keep("chat", [...c.attachedImages, ...c.attachedDocuments]); return one; };
const held = (one) => [...one.ctx.captureStagedImages.map((i) => i.name), ...one.ctx.captureStagedFiles.map((f) => f.name), ...one.ctx.attachedImages.map((i) => i.name)];
const stage = (one, name) => { one.ctx.captureStagedImages.push({ key: `img-${name}`, name, file: file(name) }); one.ctx.renderCaptureFiles(); };
"""


def _run(tmp_path, script: str):
    return _page(tmp_path, GO + script, *WORDS)


def test_files_put_in_in_a_private_space_wait_there(tmp_path):
    assert _run(tmp_path, """
const one = wire(page()); await rest(); await go(one, "shed");
stage(one, "nest.png"); one.ctx.captureStagedFiles.push(file("map.pdf", "application/pdf")); one.ctx.renderCaptureFiles();
one.ctx.attachedImages.push({ key: "c1", name: "chat.png", file: file("chat.png") }); one.ctx.renderImageAttachments(); await rest();
const inside = held(one); await go(one, "home"); const outside = held(one), rows = disk.size;
await go(one, "shed"); say([inside, outside, rows, held(one).sort()])""") == [
        ["nest.png", "map.pdf", "chat.png"], [], 3, ["chat.png", "map.pdf", "nest.png"]]


def test_one_left_in_the_same_moment_is_sealed_for_there_and_comes_back(tmp_path):
    assert _run(tmp_path, """
const one = wire(page()); await rest(); await go(one, "shed");
stage(one, "nest.png"); await go(one, "home");
const outside = held(one), locks = [...disk.values()].map((row) => row.scope); await go(one, "shed");
say([outside, locks, held(one)])""") == [[], ["space"], ["nest.png"]]


def test_an_ordinary_spaces_files_go_along_and_a_file_taken_out_there_is_gone(tmp_path):
    assert _run(tmp_path, """
const one = wire(page()); await rest(); stage(one, "plain.png"); await rest(); await go(one, "shed");
stage(one, "nest.png"); await rest(); await go(one, "home"); const outside = held(one); await go(one, "shed"); const back = held(one);
one.ctx.captureStagedImages = []; one.ctx.renderCaptureFiles(); await rest();
say([outside, back, disk.size])""") == [["plain.png"], ["plain.png", "nest.png"], 0]


def test_a_reload_in_an_ordinary_space_does_not_put_them_in_its_tray(tmp_path):
    assert _run(tmp_path, """
const one = wire(page()); await rest(); await go(one, "shed"); stage(one, "nest.png"); await rest();
const ask = page; const two = wire(ask()); two.ctx.apiJson = async () => ({ needed: true, use: "vault", vault: keyFor(1), space: keyFor(2) });
await two.ctx.heldFilesKeep.restore(); await rest(); say([held(two), disk.size])""") == [[], 1]


#: Chat's box as the page wires it (chat-list.js), over kept-words.js itself.
CHAT = re.search(r'^onSurface\("chat", \(\) => \{\n  const box = \$\("chat-input"\), key = "chat-box";.*?^\}\);', (JS_DIR / "chat-list.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
CHAT_PAGE = f"""
const tab = new Map();
const chat = (one, conv = {{}}) => {{
  const c = one.ctx, on = {{}};
  const box = {{ value: "", addEventListener: (t, f) => {{ on[t] = f; }}, dispatchEvent: (e) => on[e.type]?.(e) }};
  Object.assign(c, {{ onSurface: (name, run) => run(), $: (id) => (id === "chat-input" ? box : {{}}), autoGrow() {{}}, chatQueue: {{ items: [] }}, chatConv: conv,
    sessionStorage: {{ getItem: (k) => tab.get(k) ?? null, setItem: (k, v) => tab.set(k, v), removeItem: (k) => tab.delete(k) }} }});
  vm.runInContext({CHAT!r}, c);
  return {{ box, type: (words) => {{ box.value = words; on.input({{ type: "input" }}); }}, hide: () => one.on.pagehide() }};
}};
const pause = () => new Promise((ok) => setTimeout(ok, 560));
"""


def test_half_typed_chat_words_stay_in_the_private_space_and_are_never_readable(tmp_path):
    assert _run(tmp_path, CHAT_PAGE + """
const one = wire(page()); await rest(); const c = chat(one); await go(one, "shed");
c.type("osprey nest"); await pause(); c.hide(); const kept = [atRest() + JSON.stringify([...tab])].map((t) => [t.includes("osprey"), t.includes("chat-box|space")])[0];
await go(one, "home"); const outside = c.box.value; c.hide(); const plain = tab.size;
await go(one, "shed"); say([kept, outside, plain, c.box.value])""") == [[False, True], "", 0, "osprey nest"]


def test_words_half_typed_in_one_private_space_are_not_in_anothers_box(tmp_path):
    """One lock holds every private space's drafts, and the next one's box was given them."""
    assert _run(tmp_path, CHAT_PAGE + """
const one = wire(page()); await rest(); one.ctx.spacesCache.push({ id: "barn", is_private: true }); const c = chat(one); await go(one, "shed");
c.type("osprey nest"); await pause(); await go(one, "barn"); const barn = c.box.value;
c.type("heron"); await pause(); await go(one, "shed"); const shed = c.box.value;
await go(one, "barn"); say([barn, shed, c.box.value])""") == ["", "osprey nest", "heron"]


def test_ordinary_chat_words_go_along_and_a_sent_or_private_chats_leave_nothing(tmp_path):
    assert _run(tmp_path, CHAT_PAGE + """
const one = wire(page()); await rest(); const c = chat(one); c.type("milk"); await go(one, "shed"); await go(one, "home");
const along = c.box.value; c.hide(); const tabbed = tab.get("chat-box");
await go(one, "shed"); c.type("osprey"); await pause(); c.type(""); await pause(); const sent = stored.has("sealedWords");
one.ctx.chatConv = { private: true }; c.type("heron"); await pause(); await go(one, "home");
say([along, tabbed, sent, c.box.value, stored.has("sealedWords")])""") == ["milk", "milk", False, "", False]
