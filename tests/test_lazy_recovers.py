"""Source text: lazy-back.js is run in node against a stub page; a real server drop is the sweep's job.

A bundle that lost a file is fetched again when the server answers (L-general-8515).
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACK = (ROOT / "frontend" / "js" / "lazy-back.js").read_text(encoding="utf-8")
ENTRIES = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")

HARNESS = """
const heard = {}, dead = [], moved = [], toasts = [], asked = [], opened = [];
let downs = 0, serving = true, health = false;
const settled = () => new Promise((go) => setTimeout(go, 5));
const document = {
  head: { querySelectorAll: () => els },
  addEventListener: (type, fn) => (heard[type] = fn),
  createElement: () => ({ content: { append: (el) => moved.push(el.i) } }),
};
const made = (i) => ({
  tagName: 'SCRIPT', i, ownerDocument: document, getAttribute: () => `/js/f${i}.js?v=x`,
  compareDocumentPosition(o) { return o.i > this.i ? 4 : 2; }, onerror() { dead.push(this.i); },
});
const els = [0, 1, 2, 3].map(made);
const window = { noteServerDown: () => downs++, serverAnswers: async () => health };
const lazyLoadFailed = {};
const lazyScript = (file) => (asked.push(file), Promise.resolve(serving));
const toast = (text) => toasts.push(text);
const prefs = { get: () => 'documents' };
const switchTab = (name) => opened.push(name);
const location = {};
eval(BACK);
(async () => {
  heard.error({ target: { tagName: 'LINK', rel: 'preload', ownerDocument: document, getAttribute: () => '/vendor/hint.js' } }); // a hint is not lost
  heard.error({ target: { tagName: 'LINK', rel: 'prefetch', ownerDocument: document, getAttribute: () => '/vendor/module.js' } }); // nor is this one
  heard.error({ target: { tagName: 'SCRIPT', ownerDocument: document, getAttribute: () => '/vendor/codemirror/codemirror.min.js' } }); // it has a textarea
  heard.load({ target: els[0] });
  heard.load({ target: els[2] });
  heard.error({ target: els[1] });
  await settled();
  await heard['server-back']();
  const first = { downs, moved: [...moved], dead: [...dead], asked: [...asked], opened: [...opened] };
  serving = false;
  health = true; // the server answers: only the file is missing
  for (let i = 0; i < 3; i++) { heard.error({ target: els[1] }); await settled(); }
  console.log(JSON.stringify({ ...first, toasts, stillDowns: downs }));
})();
"""


def test_later_files_are_stopped_and_the_bundle_comes_back(tmp_path):
    script = tmp_path / "run.js"
    script.write_text(f"const BACK = {json.dumps(BACK)};\n{HARNESS}", encoding="utf-8")
    out = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["moved"] == [3] and got["dead"] == [3], "what follows the missing file and has not run must not run"
    assert got["downs"] == 1 and got["asked"] == ["/js/f1.js", "/js/f3.js"] and got["opened"] == ["documents"]
    assert got["toasts"] == ["Part of the app did not load."], "a file that never comes is said"
    assert got["stillDowns"] == 1, "with the server answering, a missing file never calls it down (saves were refused)"


def test_it_is_asked_for_before_any_bundle():
    assert 'lazyScript("/js/lazy-back.js");' in ENTRIES
