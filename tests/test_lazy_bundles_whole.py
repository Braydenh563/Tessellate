"""Source text: the tables live in the page's first script, which no node test can start whole; they are cut out and run.

Every lazy bundle can be fetched and answers for its stand-ins (L-general-3702).

A dozen features each had a test quoting their own row of `LAZY_MODULES`, file for file, so adding a file to a bundle
turned one red and it was reworded: none could see a wrong row. This runs both tables as the page builds them and asks
of every bundle what those rows were for: its files are there, none is a boot script too, and each name a stand-in
answers for is defined by a file of its own bundle (else the first press says the module failed to load).
"""

from __future__ import annotations

import functools
import json
import re
import subprocess
from pathlib import Path

from tests._js_scope import global_names, unwrapped

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
JS = FRONTEND / "js"

HARNESS = """
const vm = require("vm");
const any = () => new Proxy(function () {}, {
  get: (t, k) => (k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? undefined : any()),
  apply: () => any(), construct: () => any() });
const table = {}, stands = {};
const scope = vm.createContext(new Proxy({ LAZY_MODULES: table, installStandIns: (more) => {
    for (const [k, v] of Object.entries(more)) (stands[k] ||= []).push(...v);
  } },
  { has: () => true, get: (t, k) => (k in t ? t[k] : k in globalThis ? globalThis[k] : any()) }));
const [app, late] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const run = (code) => vm.runInContext(code, scope);
run(`Object.assign(LAZY_MODULES, ${app.modules}); installStandIns(${app.stands});`);
for (const statement of late) run(statement);
console.log(JSON.stringify([table, stands]));
"""


def _literal(source: str, name: str) -> str:
    start = source.index("{", source.index(f"const {name} = "))
    return source[start : source.index("\n};", start) + 2]


def _statements(source: str) -> list[str]:
    """The statements of one file that write the two tables."""
    found = []
    for m in re.finditer(r"^ *(?:Object\.assign\(LAZY_MODULES, |installStandIns\(|LAZY_MODULES\.\w+ = |const CHARACTER_DEPENDENTS|for \(const name of CHARACTER_DEPENDENTS\) LAZY)", source, re.M):
        line_end = source.index("\n", m.start())
        line = source[m.start() : line_end]
        ends = "\n});" if line.endswith("{") else "\n];" if line.endswith("[") else None
        found.append(source[m.start() : source.index(ends, m.start()) + len(ends)] if ends else line)
    return found


@functools.cache
def tables() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    app = unwrapped((JS / "app.js").read_text(encoding="utf-8"))
    late = [unwrapped((JS / name).read_text(encoding="utf-8")) for name in ("lazy-entries.js", "documents-math.js", "documents-mermaid.js", "lag-watch.js")]
    given = [{"modules": _literal(late[0], "LAZY_MODULES"), "stands": _literal(app, "LAZY_ENTRY_POINTS")}, [s for text in late for s in _statements(text)]]
    done = subprocess.run(["node", "-e", HARNESS], input=json.dumps(given), capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    modules, stands = json.loads(done.stdout)
    return modules, stands


def test_the_tables_are_read_whole():
    """Source text: the names asked for are found by reading every file; the page asks for one at a time."""
    modules, stands = tables()
    named = set(re.findall(r"ensureModule\(\"(\w+)\"\)", "\n".join(
        line for p in JS.glob("*.js") for line in p.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("//"))))
    assert len(modules) > 100 and sorted(named - set(modules)) == [] and set(stands) <= set(modules)


def test_every_file_a_bundle_names_is_there():
    """Source text: the table is run, and its files are looked for on disk."""
    gone = {f"{bundle}: {f}" for bundle, files in tables()[0].items() for f in files if not (FRONTEND / f.lstrip("/")).is_file()}
    assert gone == set()


def test_no_file_of_a_bundle_is_a_boot_script_too():
    """Source text: what the page loads first is only in its markup."""
    page = re.sub(r"<!--.*?-->", "", (FRONTEND / "index.html").read_text(encoding="utf-8"), flags=re.S)
    boot = {src.split("?")[0] for src in re.findall(r"<script[^>]+src=\"([^\"]+)\"", page)}
    assert boot and {f for files in tables()[0].values() for f in files} & boot == set()


def test_each_stand_in_is_answered_by_its_own_bundle():
    """Source text: opening all the bundles in a browser is what the errors sweep does, for the ones it presses."""
    modules, stands = tables()

    @functools.cache
    def defines(path: str) -> frozenset[str]:
        text = (FRONTEND / path.lstrip("/")).read_text(encoding="utf-8")
        shared = set(re.findall(r"\bwindow\.(\w+) = ", text)) | set(re.findall(r"Object\.assign\(window, \{([^}]*)\}", text))
        return frozenset(global_names(text) | {w for part in shared for w in re.findall(r"\w+", part)})

    unanswered = [f"{bundle}: {name}" for bundle, names in stands.items() for name in names
                  if not any(name in defines(f) for f in modules[bundle] if f.endswith(".js") and "/vendor/" not in f)]
    assert unanswered == []
