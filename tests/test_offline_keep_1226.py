"""Source text: browser and worker scripts, cut out or run whole under node, since pytest has no page.

The server or the network going away just after a load left two faults. A lazy file was held only once it had been
used (and a bundle's one request never), so the next press had no code; and a bundle whose request failed for one run
of files ran the others, which threw on each other's names (`libraryNewDocument`, `docProseRoomSide`, `mdRunFormat`
is not defined). Now the worker keeps the version's lazy files once the page is idle, answers a bundle's request from
them, and a bundle that cannot be had whole runs nothing.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
JS = FRONTEND / "js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")


def _node(tmp_path: Path, script: str) -> dict:
    runner = tmp_path / "run.js"
    runner.write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(runner)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


#: The worker whole, over a cache and a network made of maps.
WORKER = """
const fs = require('fs');
const listeners = {}, store = new Map(), asked = [];
let down = false, busy = 0, most = 0;
const bare = (u) => u.split('?')[0];
const url = (k) => (typeof k === 'string' ? k : k.url);
const cache = {
  keys: async (k, o) => [...store.keys()].filter((u) => !k || (o?.ignoreSearch ? bare(u) === bare(url(k)) : u === url(k))).map((u) => ({ url: u })),
  match: async (k, o) => store.get((await cache.keys(k, o))[0]?.url)?.clone(),
  put: async (k, r) => void store.set(url(k), r),
  delete: async (k) => store.delete(url(k)),
};
globalThis.caches = { open: async () => cache };
globalThis.self = { location: new URL('http://app.test/sw.js?v=1.0.0'), addEventListener: (t, fn) => (listeners[t] = fn), skipWaiting() {}, clients: {} };
globalThis.fetch = async (input) => {
  const at = url(input);
  asked.push(at.replace('http://app.test', ''));
  most = Math.max(most, ++busy);
  await new Promise((go) => setImmediate(go));
  busy--;
  if (down) throw new TypeError('gone');
  return new Response('/* ' + new URL(at).pathname + ' */');
};
eval(fs.readFileSync(SW, 'utf8'));
const send = async (urls) => { let wait; listeners.message({ data: { type: 'keep', urls }, waitUntil: (p) => (wait = p) }); await wait; };
const get = async (path) => {
  let answer;
  listeners.fetch({ request: { method: 'GET', url: 'http://app.test' + path, headers: new Headers() }, respondWith: (p) => (answer = p), waitUntil() {} });
  const response = await answer;
  return response.type === 'error' ? null : response.text();
};
"""


def _worker(tmp_path: Path, body: str) -> dict:
    return _node(tmp_path, f"const SW = {json.dumps(str(FRONTEND / 'sw.js'))};\n{WORKER}\n(async () => {{\n{body}\n}})();")


def test_the_worker_keeps_what_it_is_sent_a_few_at_a_time_and_skips_what_it_holds(tmp_path):
    got = _worker(tmp_path, """
      store.set('http://app.test/js/a.js?v=1', new Response('held'));
      store.set('http://app.test/js/b.js?v=old', new Response('old'));
      const list = ['/js/a.js?v=1', '/js/b.js?v=2', '/api/v1/entries', '/bundle.js?f=a.js', '/js/unstamped.js', '/vendor/d3.v7.min.js'];
      for (let i = 0; i < 12; i++) list.push(`/css/s${i}.css?v=1`);
      await send(list);
      const first = asked.splice(0).length;
      await send(list);
      console.log(JSON.stringify({ first, again: asked.length, most, held: [...store.keys()].filter((k) => k.includes('/js/')).sort() }));
    """)
    assert got["first"] == 14, "the held file, the API, a bundle and an unstamped script are not fetched"
    assert got["again"] == 0
    assert 1 < got["most"] <= 4
    assert got["held"] == ["http://app.test/js/a.js?v=1", "http://app.test/js/b.js?v=2"], "one stamp a path"


def test_a_server_gone_part_way_ends_the_run(tmp_path):
    got = _worker(tmp_path, """
      down = true;
      await send(Array.from({ length: 40 }, (_, i) => `/js/f${i}.js?v=1`));
      console.log(JSON.stringify({ asked: asked.length, held: store.size }));
    """)
    assert got["asked"] <= 4 and got["held"] == 0


def _bundle_url(tmp_path: Path, names: list[str]) -> str:
    """The url the page asks for, from the page's own code."""
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    start = entries.index("function lazyBundleRuns(")
    code = entries[start : entries.index("\n}\n", start) + 3]
    return _node(tmp_path, f"""const lazyFileLoads = new Map(), lazyAssetStamp = (f) => '?v=' + f.slice(4);
      {code}
      console.log(JSON.stringify({{ url: lazyBundleRuns({json.dumps([f'/js/{n}' for n in names])})[0].url }}));""")["url"]


def test_a_bundle_request_is_answered_from_the_kept_files_only_when_all_are_the_ones_named(tmp_path):
    names = ["a.js", "b.js", "c.js", "d.js"]
    url = _bundle_url(tmp_path, names)
    got = _worker(tmp_path, f"""
      const names = {json.dumps(names)}, path = {json.dumps(url)};
      await send(names.slice(0, 3).map((n) => `/js/${{n}}?v=${{n}}`));
      down = true;
      const short = await get(path);
      down = false;
      await send(names.map((n) => `/js/${{n}}?v=${{n}}`));
      down = true;
      const whole = await get(path);
      const other = await get(path.replace(/h=.*/, 'h=zzz'));
      console.log(JSON.stringify({{ short, whole, other }}));
    """)
    assert got["short"] is None, "a missing file fails the request; it is never a short bundle"
    assert got["other"] is None, "another version's stamps are not these bytes"
    assert got["whole"] == "\n;\n".join(f"/* /js/{n} */" for n in names)


#: `lazyScript` and the bundle loader from app.js and lazy-entries.js over a page that only records.
LOADER = """
const fs = require('fs');
const app = fs.readFileSync(APP, 'utf8'), entries = fs.readFileSync(ENTRIES, 'utf8');
const code = app.slice(app.indexOf('const lazyFileLoads'), app.indexOf('//: **The note editor\\'s door, kept at boot.**')) +
  entries.slice(entries.indexOf('function lazyBundleRuns('));
const ran = [], lost = new Set();
const window = { addEventListener() {}, removeEventListener() {} };
let slow = null;
const el = (tag) => ({ tag, remove() {} });
const add = (node) => {
  const at = node.href || node.src;
  setImmediate(() => { if (lost.has(at)) return node.onerror(); ran.push(at); node.onload(); });
};
//: The gate's fetch of each request: a lost one rejects, `slow` is one still on its way.
const fetch = (at) => new Promise((resolve, reject) => {
  const done = () => (lost.has(at) ? reject(new TypeError('Failed to fetch')) : resolve({ ok: true, arrayBuffer: async () => 0 }));
  if (slow === at) slow = done; else setImmediate(done);
});
const document = { head: { appendChild: add }, body: { appendChild: add }, createElement: el };
const lazyAssetStamp = () => '', lazyModuleLoads = new Map();
const LAZY_MODULES = {
  m: ['/js/a.js', '/js/b.js', '/css/c.css'],
  shared: ['/js/x.js', '/js/y.js'], uses: ['/js/x.js', '/js/y.js', '/js/z.js'],
};
const keep = fs.readFileSync(ENTRIES.replace('lazy-entries', 'offline-keep'), 'utf8');
eval(code + ';globalThis.ensureModule = ensureModule;' + keep);
"""


def _loader(tmp_path: Path, body: str) -> dict:
    head = f"const APP = {json.dumps(str(JS / 'app.js'))}, ENTRIES = {json.dumps(str(JS / 'lazy-entries.js'))};\n"
    return _node(tmp_path, f"{head}{LOADER}\n(async () => {{\n{body}\n}})();")


def test_a_bundle_that_cannot_be_had_whole_runs_nothing(tmp_path):
    got = _loader(tmp_path, """
      lost.add('/js/b.js');
      const first = await ensureModule('m');
      const after = ran.splice(0);
      lost.clear();
      const second = await ensureModule('m');
      console.log(JSON.stringify({ first, after, second, ran }));
    """)
    assert got["first"] is False
    assert got["after"] == [], "a.js and the stylesheet arrived and must not run without b.js"
    assert got["second"] is True
    assert [f for f in got["ran"] if f.endswith(".js")] == ["/js/a.js", "/js/b.js"]


def test_a_bundle_sharing_a_file_still_on_its_way_runs_after_it(tmp_path):
    got = _loader(tmp_path, """
      slow = '/js/y.js';
      const one = ensureModule('shared'), two = ensureModule('uses');
      await new Promise((go) => setTimeout(go, 20));
      const early = ran.slice();
      slow();
      console.log(JSON.stringify({ early, ok: await Promise.all([one, two]), ran }));
    """)
    assert got["early"] == []
    assert got["ok"] == [True, True]
    assert got["ran"] == ["/js/x.js", "/js/y.js", "/js/z.js"]


KEEP = """
const fs = require('fs');
const sent = [];
const later = [];
const window = {};
let lazyFiles = () => [];
Object.defineProperty(globalThis, 'navigator', { value: { connection: { saveData: SAVER }, serviceWorker: { ready: Promise.resolve({ active: { postMessage: (m) => sent.push(m) } }) } } });
globalThis.setTimeout = (fn, ms) => later.push([fn, ms]);
const assetStampMap = { '/js/a.js': '1', '/css/b.css': '2' };
const lazyAssetStamp = (f) => (f ? `?v=${assetStampMap[f]}` : '');
const src = (s) => ({ dataset: { src: s } });
const tree = (own, inner = []) => ({ querySelectorAll: (q) => (q === 'template' ? inner : own) });
const document = {};
Object.assign(document, tree([src('/surfaces/library.html?v=3')], [{ content: tree([]) }]));
const LAZY_MODULES = { graph: ['/vendor/d3.v7.min.js', '/js/a.js'], other: ['/vendor/d3.v7.min.js'] };
eval(fs.readFileSync(FILE, 'utf8'));
(async () => {
  const waits = later.map(([, ms]) => ms);
  for (const [fn] of later.splice(0)) await fn();
  console.log(JSON.stringify({ waits, sent }));
})();
"""


ENGINE = "/vendor/codemirror/codemirror.min.js"


@pytest.mark.parametrize("saver", [False, True])
def test_the_page_sends_its_own_lists_once_idle_and_not_when_saving_data(tmp_path, saver):
    head = f"const SAVER = {json.dumps(saver)}, FILE = {json.dumps(str(JS / 'offline-keep.js'))};\n"
    got = _node(tmp_path, head + KEEP)
    if saver:
        assert got == {"waits": [], "sent": []}
        return
    assert got["waits"] == [10000], "long after boot"
    assert got["sent"] == [{"type": "keep", "urls": ["/js/a.js?v=1", "/css/b.css?v=2", "/surfaces/library.html?v=3", "/vendor/d3.v7.min.js", ENGINE]}]


def test_it_is_lazy_and_boot_carries_none_of_it():
    assert f'const DOC_CM_BUNDLE = "{ENGINE}";' in (JS / "documents-cm-load.js").read_text(encoding="utf-8")
    assert "offline-keep.js" not in (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert 'globalThis.lazyScript?.("/js/offline-keep.js");' in (JS / "page-ahead.js").read_text(encoding="utf-8")


def test_a_tab_whose_code_did_not_arrive_says_so_and_a_real_fault_still_raises(tmp_path):
    head = f"const APP = {json.dumps(str(JS / 'app.js'))}, ENTRIES = {json.dumps(str(JS / 'lazy-entries.js'))};\n"
    page = """
      var said = 0, TAB_MODULES = { library: 'library' };
      var lazyLoadFailed = () => said++;
      var switchTab = async () => { loadLibrary(); };
    """
    got = _node(tmp_path, head + page + LOADER + """
(async () => {
  await switchTab('library');
  ensureModule.ready.add('library');
  const real = await switchTab('library').then(() => false, () => true);
  console.log(JSON.stringify({ said, real }));
})();
""")
    assert got == {"said": 1, "real": True}


def test_a_helper_a_worker_names_without_a_stamp_is_the_kept_file_when_the_server_is_gone(tmp_path):
    """Graph offline: `importScripts("/js/graph-forces-worker.js")` threw, though the stamped file was held."""
    got = _worker(tmp_path, """
      await send(['/js/helper-worker.js?v=1']);
      const up = await get('/js/helper-worker.js');
      const freshly = asked.at(-1);
      down = true;
      console.log(JSON.stringify({ up, freshly, held: await get('/js/helper-worker.js'), none: await get('/js/never-kept-worker.js') }));
    """)
    assert got["freshly"] == "/js/helper-worker.js", "the server is asked while it is there"
    assert got["up"] == got["held"] == "/* /js/helper-worker.js */"
    assert got["none"] is None
