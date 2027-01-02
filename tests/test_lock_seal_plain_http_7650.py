"""Source text: held-files.js is a closure, so its door is run in Node over fakes. A tab locked where the browser gives
no `crypto.subtle` (plain http from another device) still seals the words being typed, so the page can be loaded afresh
and nothing of the notes stays in its memory (L-general-7650).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "frontend" / "vendor" / "noble-ciphers" / "noble-gcm.min.js"
HELD = ROOT / "frontend" / "js" / "held-files.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not here")


def _node(script: str) -> dict:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_the_library_and_the_browser_open_each_others_boxes():
    got = _node(f"""
globalThis.window = globalThis;
require({json.dumps(str(LIB))});
(async () => {{
  const raw = crypto.getRandomValues(new Uint8Array(32)), iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
  const text = new TextEncoder().encode("kestrel ".repeat(5000));
  const ours = tabSeal.seal(raw, iv, text), theirs = new Uint8Array(await crypto.subtle.encrypt({{ name: "AES-GCM", iv }}, key, text));
  const back = new Uint8Array(await crypto.subtle.decrypt({{ name: "AES-GCM", iv }}, key, ours));
  const bent = ours.slice(); bent[3] ^= 1;
  let refused = false; try {{ tabSeal.open(raw, iv, bent); }} catch {{ refused = true; }}
  console.log(JSON.stringify({{ same: Buffer.compare(ours, theirs) === 0, back: Buffer.compare(back, text) === 0,
    open: Buffer.compare(tabSeal.open(raw, iv, theirs), text) === 0, refused }}));
}})();
""")
    assert got == {"same": True, "back": True, "open": True, "refused": True}


def _held(subtle: bool, body: str, loads: bool = True) -> dict:
    """held-files.js over fakes: `subtle` whether the browser seals, `loads` whether the library can be fetched."""
    return _node(f"""
const real = globalThis.crypto, fs = require("fs");
Object.defineProperty(globalThis, "crypto", {{ configurable: true, value: {{ subtle: {"real.subtle" if subtle else "undefined"},
  getRandomValues: (a) => real.getRandomValues(a) }} }});
globalThis.window = globalThis;
const keyText = Buffer.from(real.getRandomValues(new Uint8Array(32))).toString("base64");
const loaded = [];
globalThis.lazyScript = async (file) => {{
  loaded.push(file);
  if ({json.dumps(loads)}) require({json.dumps(str(ROOT / "frontend"))} + file);
  return {json.dumps(loads)};
}};
globalThis.apiJson = async () => ({{ needed: true, use: "vault", vault: keyText, space: null, older: [] }});
globalThis.spacesCache = [{{ id: 1 }}]; globalThis.activeSpaceId = () => 1; globalThis.toast = () => {{}};
let up = false;
const heard = {{}};
globalThis.document = {{ body: {{ dataset: {{}} }}, getElementById: () => ({{ classList: {{ contains: (n) => n === "hidden" && !up }} }}),
  addEventListener: (n, f) => ((heard[n] ||= []).push(f)), querySelectorAll: () => [] }};
globalThis.addEventListener = () => {{}};
globalThis.prefs = {{ has: () => false, get: () => "", set() {{}}, remove() {{}}, json: () => [], setJSON() {{}} }};
globalThis.localStorage = globalThis.sessionStorage = {{ getItem: () => null, setItem() {{}}, removeItem() {{}} }};
(0, eval)(fs.readFileSync({json.dumps(str(HELD))}, "utf8"));
(async () => {{ {body} }})().then((o) => {{ console.log(JSON.stringify(o)); process.exit(0); }});
""")


ROUND = """
  await heldFilesKeep.scope();
  const seal = heldFilesKeep.sealer();
  up = true; for (const f of heard.lockscreen || []) f();
  const after = heldFilesKeep.sealer();
  const box = seal && (await seal("kestrel half a note"));
  up = false;
  return { sealed: Boolean(box), clear: JSON.stringify(box || "").includes("kestrel"), later: Boolean(after),
    back: box && (await heldFilesKeep.unseal(box)), loaded };
"""


def test_without_the_browsers_own_seal_the_typed_words_are_sealed_and_come_back():
    got = _held(False, ROUND)
    assert got["sealed"] and not got["clear"] and got["back"] == "kestrel half a note"
    assert not got["later"], "the key outlived the lock"
    assert set(got["loaded"]) == {"/vendor/noble-ciphers/noble-gcm.min.js"}


def test_with_the_browsers_own_seal_the_library_is_never_fetched():
    got = _held(True, ROUND)
    assert got["sealed"] and got["back"] == "kestrel half a note" and got["loaded"] == []


def test_a_library_that_cannot_be_fetched_seals_nothing():
    got = _held(False, ROUND, loads=False)
    assert not got["sealed"]


def test_a_draft_comes_to_rest_sealed_there_and_a_file_not_at_all():
    """Kept words go through the library's seal too since meeting drafts are sealed (L-general-12002); a file stays in the
    window, as it did."""
    got = _held(False, """
  await heldFilesKeep.scope();
  const box = await heldFilesKeep.seal("kestrel, a private draft");
  const files = await heldFilesKeep.pack({ images: [], files: [new File(["kestrel"], "kestrel.txt")] });
  return { scope: box.scope, clear: JSON.stringify(box).includes("kestrel"), back: await heldFilesKeep.unseal(box), files };
""")
    assert got == {"scope": "vault", "clear": False, "back": "kestrel, a private draft", "files": None}


@pytest.mark.parametrize("signed_in, back", [(True, "kestrel half a note"), (False, None)])
def test_a_key_that_comes_while_the_lock_screen_fades_opens_the_words(signed_in, back):
    """The fade told held-files.js the lock had changed, the key on its way was thrown away, and the words stayed sealed.
    Behind a real lock (no sign-in left) the key does go."""
    got = _held(False, f"""
  await heldFilesKeep.scope();
  const box = await heldFilesKeep.sealer()("kestrel half a note");
  up = true; for (const f of heard.lockscreen) f();
  prefs.get = (key) => (key === "token" && {json.dumps(signed_in)} ? "t" : "");
  const load = lazyScript;
  globalThis.lazyScript = async (file) => {{ const done = await load(file); for (const f of heard.lockscreen) f(); return done; }};
  const words = await heldFilesKeep.unseal(box);
  return {{ words, key: Boolean(heldFilesKeep.sealer()) }};
""")
    assert got == {"words": back, "key": signed_in}
