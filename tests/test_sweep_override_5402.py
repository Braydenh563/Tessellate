"""`OVERRIDE_JS` reaches a file that is served in a bundle, or the sweep fails (L-general-5402)."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
#: `lib.js` needs Playwright, which the CI test job does not install (its browser job does).
pytestmark = pytest.mark.skipif(
    subprocess.run(["node", "-e", "require.resolve('playwright')"], cwd=ROOT / "scratchpad/ui-sweeps", capture_output=True).returncode != 0,
    reason="Playwright is not installed for node",
)

#: A context that keeps what `serveOverrides` routes, answered from three app files.
HARNESS = """
const { serveOverrides } = require(process.argv[1]);
const app = { 'a.js': 'A', 'b.js': 'B', 'c.js': 'C' };
const routes = [];
const ctx = { route: async (match, act) => routes.push([match, act]),
  request: { get: async (url) => { const body = app[url.split('/js/')[1]];
    return { ok: () => body !== undefined, status: () => (body === undefined ? 404 : 200), text: async () => body }; } } };
const ask = async (path) => { const url = 'http://x' + path; let sent = "the app's";
  const hit = routes.find(([match]) => match(new URL(url)));
  if (hit) await hit[1]({ request: () => ({ url: () => url }), fulfill: (r) => { sent = r.body; } });
  console.log(sent.split('\\n;\\n').join('|')); };
(async () => {
  try { await serveOverrides(ctx, process.argv[2]); } catch (e) { console.log(e.message); process.exit(1); }
  for (const path of process.argv.slice(3)) await ask(path);
})();
"""


def _run(scratch: Path, spec: str, *paths: str) -> tuple[int, str]:
    got = subprocess.run(["node", "-e", HARNESS, str(ROOT / "scratchpad/ui-sweeps/lib.js"), spec, *paths],
                         capture_output=True, text=True, timeout=60, env={**os.environ, "SCRATCH": str(scratch)})
    return got.returncode, got.stdout.strip() or got.stderr


def test_a_bundled_file_is_overridden_in_its_place(tmp_path):
    mine = tmp_path / "b.js"
    mine.write_text("MINE")
    code, said = _run(tmp_path, f"b.js={mine}", "/bundle.js?f=a.js,b.js,c.js&h=1", "/js/b.js?v=2", "/bundle.js?f=a.js,c.js", "/js/a.js")
    assert (code, said) == (0, "A|MINE|C\nMINE\nthe app's\nthe app's")


def test_an_override_nothing_asked_for_fails_the_run(tmp_path):
    mine = tmp_path / "b.js"
    mine.write_text("MINE")
    code, said = _run(tmp_path, f"b.js={mine}", "/js/a.js")
    assert code == 3 and "OVERRIDE NOT SERVED: b.js" in said


def test_a_file_the_app_does_not_have_fails_at_once(tmp_path):
    mine = tmp_path / "gone.js"
    mine.write_text("MINE")
    code, said = _run(tmp_path, f"gone.js={mine}", "/js/a.js")
    assert code == 1 and "no /js/gone.js" in said
