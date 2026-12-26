"""Source text: the causes are CSS rules, measured in Chromium; this keeps them.

The code editor's findings from the 2026-12-22 audits (b3 and a3).

What Chromium measured is in each test's words; the static half holds the
cause, so it cannot come back unnoticed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.api import run_sandbox
from tessellate.core import jobruns
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    match = re.search(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert match, f"no rule for {selector}"
    return match.group(1)


def test_the_editors_layers_stay_inside_the_editor():
    """The run panel (z-index 300, the library's) painted over the conflict
    question, the palette and Settings: 18 to 36 of 81 points in each."""
    assert "isolation: isolate" in _rule(".doc-editor .cm-editor:not(:has(> .cm-tooltip))")


def test_the_find_bar_is_above_the_pinned_function_line():
    """The pinned line (z-index 3) covered the find field's top half."""
    rule = _rule(":is(.doc-editor, .note-surface) .cm-panels.cm-panels-top")
    assert "z-index: calc(var(--layer-raised) + 2)" in rule
    assert 'zIndex: "3"' in frontend_text("documents-cm-theme-rules.js")


def test_ctrl_s_saves_once():
    """The editor's Mod-s and the document's key listener both answered one press:
    two PUTs and "Document saved." twice."""
    assert '{ key: "Mod-s", stopPropagation: true,' in frontend_text("documents-view.js")


TRIM = """
const rows = [];
const node = () => {
  const n = { dataset: {}, className: "", textContent: "" };
  n.remove = () => rows.splice(rows.indexOf(n), 1);
  Object.defineProperty(n, "nextElementSibling", { get: () => rows[rows.indexOf(n) + 1] });
  return n;
};
globalThis.document = { createElement: node };
globalThis.nounCount = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
const log = {
  querySelector: () => rows.find((r) => r.className.includes("cm-run-gap")) || null,
  get childElementCount() { return rows.length; },
  get children() { return rows; },
  insertBefore: (a, b) => rows.splice(rows.indexOf(b), 0, a),
};
for (let i = 0; i < 2000; i++) { const r = node(); r.textContent = String(i); rows.push(r); runTrimOutput({ log }, 500); }
console.log(JSON.stringify([rows.length, rows[0].textContent, rows[249].textContent, rows[250].textContent, rows[251].textContent, rows[500].textContent]));
"""


def test_a_long_run_keeps_its_first_and_last_lines():
    """The 500th line ended the program, so what it printed after was never shown."""
    core = frontend_text("run-core.js")
    start = core.index("function runTrimOutput")
    body = core[start : core.index("\n}", start) + 2]
    out = subprocess.run(["node", "-e", body + TRIM], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [501, "0", "249", "1500 lines hidden", "1750", "1999"]


FLOOD = """
globalThis.self = globalThis;
const sent = [];
const post = mmLimit((m) => sent.push(m));
for (let i = 0; i < 200000; i++) post({ t: "log", i });
post({ t: "done" });
const logs = sent.filter((m) => m.t === "log");
const lost = sent.filter((m) => m.t === "skip").reduce((n, m) => n + m.n, 0);
console.log(JSON.stringify([logs.length + lost, logs.length < 20000, logs[0].i, logs.at(-1).i, sent.at(-1).t,
  logs.every((m, k) => !k || m.i > logs[k - 1].i)]));
"""


def test_a_flood_is_thinned_at_the_source_and_every_line_is_counted():
    out = subprocess.run(["node", "-e", run_sandbox.LOG_LIMIT + FLOOD], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [200000, True, 0, 199999, "done", True]


MIXED = """
const vm = require("vm"), fs = require("fs");
const ctx = vm.createContext({ console });
ctx.window = ctx.self = ctx;
for (const f of ["run-tests.js", "run-core.js"]) vm.runInContext(fs.readFileSync(process.argv[1] + "/" + f, "utf8"), ctx);
const py = (source, mode) => ctx.runPrepare({ ext: "py", source }, mode).then((p) => [p.tests, p.notice.includes("Run tests")]);
const only = "import unittest\\n\\nLIMIT = 3\\n\\ndef test_x():\\n    assert LIMIT\\n\\nif __name__ == '__main__':\\n    unittest.main()\\n";
const mixed = "def test_x():\\n    assert 1\\n\\nif __name__ == '__main__':\\n    print('total')\\n";
(async () => {
  const js = "const n = 1;\\ntest('a', () => expect(n).toBe(1));\\nconsole.log('total');\\n";
  const lowered = (await ctx.runPrepare({ ext: "js", source: js })).message.source;
  const said = [];
  vm.runInContext(lowered, vm.createContext({ self: {}, console: { log: (x) => said.push(x) }, test: () => {} }));
  console.log(JSON.stringify([await py(only), await py(mixed), await py(mixed, "debug"), await py(mixed, "test"),
    ctx.runOnlyTests("js", "test('a', () => expect(1).toBe(1));\\n"), ctx.runOnlyTests("js", js), lowered.endsWith(js), said]));
})();
"""


def test_run_runs_the_program_when_the_file_also_holds_a_test():
    """Run switched to test mode on any test in the file, so the program never ran."""
    done = subprocess.run(["node", "-e", MIXED, str(ROOT / "frontend" / "js")], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [[True, False], [False, True], [False, False], [True, False], True, False, True, ["total"]]


def test_a_run_on_screen_does_not_open_activity_and_a_preview_is_not_a_job():
    """A run opened Activity over the file list, and an HTML preview counted as "1 running"."""
    assert jobruns.lane_of("code-run") == "user"
    assert "docRunJobArm(id, prepared);" in frontend_text("documents-code.js")
    assert "prepared?.shows && !prepared.debug" in frontend_text("documents-code-run.js")


def test_an_open_code_files_chords_come_before_the_apps():
    """Ctrl+Shift+D, pressed after clicking Run, started a new document instead of showing the Debug tab."""
    run = frontend_text("documents-code-run.js")
    chords = run[run.index('document.addEventListener("keydown", (event) => {') :][:600]
    assert "docPanelChord(event)" in chords and "stopImmediatePropagation" in chords and "}, true);" in chords


BLANK = """
console.log(JSON.stringify([docIsUntouched("untitled.py", ""), docIsUntouched("untitled 2.js", ""), docIsUntouched("notes.py", ""),
  docCodeTitle("py", []), docCodeTitle("py", ["Untitled.py", "untitled 2.py"])]));
"""


def test_new_code_file_has_a_blank_file_first():
    """New code file offered only templates: no empty file and no language to pick."""
    source = frontend_text("documents-templates.js")
    assert source.index('id: "code-blank", group: "code"') < source.index('id: "p5"')
    start = source.index("// DOC-UNTITLED-BEGIN")
    block = source[start : source.index("// DOC-UNTITLED-END", start)]
    out = subprocess.run(["node", "-e", block + BLANK], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, True, False, "untitled.py", "untitled 3.py"]


def test_a_phones_gutter_is_the_number_column():
    """Four lanes took 108 of 390px: the breakpoint and problem lanes lie over the numbers and the fold lane goes."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    block = css[css.index("**A phone's gutter is the number column**") :][:1600]
    assert ".cm-gutter:is(.cm-debug-gutter, .cm-gutter-lint) {\n    position: absolute;" in block
    assert "content: none;\n    background: var(--error-soft);" in block


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_alert_and_confirm_answer_in_a_script():
    """A worker has neither, so `alert("hi")` was a ReferenceError. Alert prints; confirm reads the Input box."""
    page = (ROOT / "src/tessellate/api/run_sandbox_assets/sandbox_page.html").read_text(encoding="utf-8")
    shim = re.search(r"var promptShim = (.*);\n    var src", page).group(1)
    script = (
        "const lines=['y','no'];const self={};const out=[];const console_={log:(m)=>out.push(String(m))};"
        f"new Function('self','console',{shim})(self,console_);"
        "self.alert('hi');out.push(String(self.confirm('a?')),String(self.confirm('b?')),String(self.prompt()));"
        "process.stdout.write(JSON.stringify(out));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == ["hi", "a? yes", "b? no", "true", "false", "null"]


def test_the_input_box_shows_on_the_output_tab_only():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert '.cm-run-panel:has(.cm-panel-tab[data-tab="output"][aria-selected="false"]) .cm-run-stdin-wrap {' in css


def test_the_log_limiter_adds_no_line_to_a_run():
    """It is written into the first line of the script, so a second line moved every log's "Line N" by 27."""
    assert "\n" not in run_sandbox.LOG_LIMIT
    assert run_sandbox.LOG_LIMIT.startswith("function mmLimit(send)")


def test_installing_a_package_is_asked_as_an_install_not_a_danger():
    """The question had a red "OK": `confirmDialog` takes its defaults from a destructive ask."""
    js = frontend_text("settings-packages.js")
    ask = js[js.index("async function packagesInstallOne") : js.index("async function packagesReinstallOne")]
    assert "Install “${extra.label}”?" in ask
    assert '{ confirmLabel: "Install", danger: false }' in ask


def test_a_js_file_completes_the_standard_globals():
    """Source text: `cons`, `Mat`, `JSO` and `docu` offered nothing; members came only after the dot."""
    js = frontend_text("documents-code-check.js")
    body = js[js.index("function docNativeSnippets") : js.index("function docPyStdlibTable")]
    assert "Object.keys(DOC_JS_MEMBERS)" in body and "document window" in body


def test_a_code_file_offers_no_words_from_the_notes():
    """Source text: Tab after `pri` took "Private" from a note over the shown `print`."""
    js = frontend_text("documents-complete.js")
    body = js[js.index("function docCompleteRowsAt") : js.index("function docCompleteGhostAt")]
    assert 'type.previewable || type.ext === "txt" || type.ext === "csv"' in body


def test_a_stopped_job_reads_as_one_word():
    """Source text: a job the person stopped read "Stalled cancelled", two states for one ending."""
    assert 'if (state === "stalled") return "ph:pause-circle Stopped";' in frontend_text("agent-activity.js")
    assert 'endAgentRun(row, { state: "stalled" });' in frontend_text("status-tasks.js")


def test_a_phone_drops_the_counts_for_the_runner_notice():
    """At 360 the notice was cut to "Python run..." (73 of 92px) beside "12,000 lines"."""
    assert re.search(r"\.doc-statusbar:has\(> #doc-py-chip:not\(\.hidden\)\) > #doc-counts,\s*"
                     r"\.doc-statusbar:has\(> #doc-py-chip:not\(\.hidden\)\) > #doc-indent-slot \{\s*display: none;", CSS)
