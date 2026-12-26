"""Source text: the pane draws inside the Settings window, run here from its own text with a stand-in for the page.

Settings, Packages, "Running code": a list the server did not answer says so and can be asked again."""

import json
import subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "frontend/js/settings-packages.js"


def test_running_code_says_it_could_not_load_and_asks_again():
    text = SOURCE.read_text(encoding="utf-8")
    start = text.index("async function packagesRunTypes")
    body = text[start : text.index("\n  async function renderExtras", start)]
    script = """
const node = () => ({ kids: [], get firstChild() { return this.kids[0]; }, replaceChildren(...k) { this.kids = k; } });
const list = node();
const $ = () => list, document = { createElement: node };
let retry, answer = null;
const apiJson = async () => { if (!answer) throw new Error("offline"); return answer; };
const surfaceFailed = (el, what, again) => { el.failed = what; retry = again; };
%s
(async () => {
  await packagesRunTypes();
  const first = list.kids.map((k) => k.failed);
  answer = { run_summary: ["Python runs here"] };
  retry();
  await new Promise((done) => setTimeout(done, 0));
  console.log(JSON.stringify([first, list.kids.map((k) => k.textContent)]));
})();
""" % body
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [["what Run can do"], ["Python runs here"]]
