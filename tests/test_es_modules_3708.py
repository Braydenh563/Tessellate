"""Source text: whether a file is a module, and how it is listed, is a fact about the source; the loader is run in node below.

Lazy files that are real ES modules (L-general-3708, docs/ARCHITECTURE.md).

`lazyScript.modules` (lazy-entries.js) names them; the loader `import()`s each
with its own stamp and puts its exports on `window`. These keep a module a
module, and keep the ways a module can go wrong out: a static `import` (its URL
would carry no stamp, so a cache could pair two versions), a place in a run of
classic scripts, and a bundle whose next file expects it to have run.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tessellate.api.app import asset_stamps
from tessellate.api.asset_strip import strip_js_comments
from tests._app_js import JS_DIR, index_html_text, lazy_modules_source, stand_ins_source
from tests._js_scope import global_names, is_module

ENTRIES = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
LISTED = re.findall(r'"(/js/[\w.-]+\.js)"', re.search(r"^lazyScript\.modules = new Set\(\[(.*?)\]\);$", ENTRIES, re.M | re.S).group(1))


def test_the_list_is_exactly_the_files_that_export():
    exporting = {f"/js/{p.name}" for p in JS_DIR.glob("*.js") if is_module(p.read_text(encoding="utf-8"))}
    assert LISTED and set(LISTED) == exporting


def _rows(source: str) -> list[tuple[str, list[str]]]:
    """`name: [...]` and `LAZY_MODULES.name = [...]` rows, comments out."""
    found = re.findall(r"(?:\b|LAZY_MODULES\.)(\w+)(?::| =) \[([^\]]*)\]", strip_js_comments(source))
    return [(name, re.findall(r'"([^"]+)"', body)) for name, body in found]


@pytest.mark.parametrize("file", LISTED)
def test_a_module_is_loaded_only_as_a_module_and_stamped(file):
    code = strip_js_comments((JS_DIR / file[4:]).read_text(encoding="utf-8"))
    assert not re.search(r"^\s*(?:import\s+[\w{*\"']|export\s+(?:\*|\{)[^;]*from\b)", code, re.M), "a static import has no stamp"
    assert "export default" not in code, "a default export would land on window.default"
    for specifier in re.findall(r"\bimport\(([^)]*\)?)", code):
        assert "lazyAssetStamp(" in specifier, f"import({specifier}) is not stamped"
    assert file not in index_html_text(), "a module is loaded by lazyScript, never by a script tag"
    assert file in asset_stamps()
    assert not any(f'lazyScript("{file}"' in p.read_text(encoding="utf-8") for p in JS_DIR.glob("*.js")), "lazyScript makes a classic tag"
    bundles = {name: files for name, files in _rows(lazy_modules_source()) if file in files}
    assert bundles
    for name, files in bundles.items():
        #: `import()` is not ordered with the inserted classic scripts.
        assert [f for f in files if f.endswith(".js")] == [file], f"{name}: a module is its bundle's only script"
        missing = set(dict(_rows(stand_ins_source())).get(name, [])) - global_names((JS_DIR / file[4:]).read_text(encoding="utf-8"))
        assert not missing, f"{name}: stand-ins with no export: {sorted(missing)}"


HARNESS = """
const src = require('fs').readFileSync(process.argv[2], 'utf8');
const code = src.slice(src.indexOf('lazyScript.modules = '), src.indexOf("//: **A bundle's scripts in one request**")).replace('import(', 'load(');
const window = {}, asked = [], lazyFileLoads = new Map(), lazyBundleRuns = {};
let online = false;
const load = (url) => (asked.push(url), online ? Promise.resolve({ editConflictPrompt: 'real' }) : Promise.reject(new Error('offline')));
const lazyAssetStamp = () => '?v=1-abc', ensureModule = {}, lazyScript = {};
console.warn = () => {};
eval(code);
(async () => {
  const first = await lazyScript.module('/js/edit-conflict.js');
  const kept = lazyFileLoads.size;
  online = true;
  const second = await lazyScript.module('/js/edit-conflict.js');
  console.log(JSON.stringify({ first, kept, second, asked, published: window.editConflictPrompt }));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")
def test_a_failed_import_is_retried_at_a_new_url_and_exports_reach_window(tmp_path):
    (tmp_path / "run.js").write_text(HARNESS, encoding="utf-8")
    out = subprocess.run(
        ["node", str(tmp_path / "run.js"), str(JS_DIR / "lazy-entries.js")], capture_output=True, text=True, check=True, timeout=60
    )
    got = json.loads(out.stdout)
    assert got == {
        "first": False,
        "kept": 0,
        "second": True,
        "asked": ["/js/edit-conflict.js?v=1-abc", "/js/edit-conflict.js?v=1-abc&retry=1"],
        "published": "real",
    }
