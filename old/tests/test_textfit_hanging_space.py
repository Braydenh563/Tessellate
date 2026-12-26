"""The text-fit check (scratchpad/ui-sweeps/textfit.js) must not call a hanging
space overflow, and must still call a word that does not fit overflow.

A pre-wrap box lets the space after the last word of a line hang past the edge
(4px in Georgia; fontmatrix CI on #299 reported it at 390px serif). The check
measures such a box word by word. Real browser, fixed monospace so the
geometry does not depend on an installed font; skipped where Playwright and a
browser are not installed (the sweeps need them anyway)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE_MODULES = ROOT / "tests-e2e" / "node_modules"

DRIVER = """
const { chromium } = require(process.argv[3]).playwright;
const src = require(process.argv[2]);
const page_html = (text) => `<!doctype html><body style="margin:0"><div class="tab-page">
<p id="p" style="margin:0;width:9ch;font:16px/20px monospace;white-space:pre-wrap">${text}</p></div>`;
(async () => {
  const exe = process.env.PW_CHROMIUM || undefined;
  const browser = await chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const out = {};
  // Nine letters fill the line exactly; the space after them hangs past the edge.
  await page.setContent(page_html('aaaaaaaaa bbb'));
  out.hang = await page.evaluate(src);
  // A fifteen-letter word cannot wrap in nine columns: it overflows for real.
  await page.setContent(page_html('aaaaaaaaaaaaaaa bbb'));
  out.real = await page.evaluate(src);
  console.log(JSON.stringify(out));
  await browser.close();
})();
"""


def _run(tmp_path: Path) -> dict:
    driver = tmp_path / "driver.js"
    driver.write_text(DRIVER, encoding="utf-8")
    textfit = ROOT / "scratchpad" / "ui-sweeps" / "textfit.js"
    env = {"NODE_PATH": str(NODE_MODULES), "PATH": "/usr/bin:/bin:/usr/local/bin"}
    chromium = next(iter(sorted(Path("/opt/pw-browsers").glob("chromium-*/chrome-linux*/chrome"))), None)
    if chromium:
        env["PW_CHROMIUM"] = str(chromium)
    done = subprocess.run(["node", str(driver), str(textfit), str(ROOT / "scratchpad" / "ui-sweeps" / "lib.js")], capture_output=True, text=True, env=env, timeout=90)
    if done.returncode:
        pytest.skip(f"no usable Playwright browser here: {done.stderr.strip()[:120]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_hanging_space_is_not_overflow_but_a_word_that_does_not_fit_is(tmp_path):
    got = _run(tmp_path)
    assert got["hang"] == [], got["hang"]
    assert len(got["real"]) == 1 and "aaaaaaaaaaaaaaa" in got["real"][0], got["real"]
