"""Source text: the behaviour is measured in the running app (Playwright, 2026-12-20); here the wiring is read.

Code editor polish from the deep audit of 2026-12-19 (K-xx rows, L-documents-283 to 299).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import runtable
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def test_no_key_hint_line_is_left_to_show_on_a_touch_screen():
    """L-documents-289: the code line's keys showed on a touch screen. The lines
    are gone from the page (the Guide has the keys), so no screen shows one."""
    page = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")
    assert "doc-hint-" not in page and ".doc-hint-" not in CSS


def test_history_counts_lines_for_a_code_file():
    """L-documents-297: "+4 lines" and "8 lines" instead of words."""
    js = (ROOT / "frontend" / "js" / "documents-history.js").read_text(encoding="utf-8")
    assert 'docFileType().previewable ? "word" : "line"' in js
    assert "entry.line_delta" in js and "entry.lines" in js


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_ctrl_shift_o_opens_the_symbol_list_in_the_code_editor_only():
    """L-documents-299: the editor answers it and the app's new chat chord stands aside."""
    code = (ROOT / "frontend" / "js" / "documents-code.js").read_text(encoding="utf-8")
    assert '{ key: "Mod-Shift-o", run: () => docOpenSymbols() }' in code
    seen = run(function("settings-wiring.js", "typingBurst.skips"), "const typingBurst = {}, boardHistoryActive = () => false;", """
    return [true, false].map((defaultPrevented) => typingBurst.skips("newChat", { defaultPrevented }));
    """)
    assert seen == [True, False]
    help_text = (ROOT / "src" / "tessellate" / "ai" / "help_topics_core_mid.py").read_text(encoding="utf-8")
    assert "Ctrl+Alt+O or Ctrl+Shift+O goes" in help_text


def _command_rows() -> dict[str, str]:
    text = (ROOT / "frontend" / "js" / "documents-commands.js").read_text(encoding="utf-8")
    table = text[text.index("const DOC_COMMANDS = appName.live([") : text.index("// DOC-COMMANDS-END")]
    rows = re.split(r"\n    \{ id: ", table)[1:]
    return {re.match(r'"([^"]+)"', row).group(1): row for row in rows}


def test_prose_only_commands_are_marked_so_a_code_palette_leaves_them_out():
    """L-documents-298: statistics, paste as plain text and the calculator are prose commands."""
    rows = _command_rows()
    for command in ("stats", "paste-plain", "insert-calculator"):
        assert "prose: true" in rows[command], command
    js = (ROOT / "frontend" / "js" / "documents-commands.js").read_text(encoding="utf-8")
    assert "command.run && docCommandFits(command, docFileType())" in js
    assert "function docCommandFits(command, type)" in js


def test_js_prompt_reads_the_input_box_and_answers_null_when_it_is_empty():
    """L-documents-283: the run carries the Input box's lines and the worker defines `prompt`."""
    page = (ROOT / "src" / "tessellate" / "api" / "run_sandbox_assets" / "sandbox_page.html").read_text(encoding="utf-8")
    assert "self.prompt=function(){return q.length?q.shift():null}" in page
    core = (ROOT / "frontend" / "js" / "run-core.js").read_text(encoding="utf-8")
    assert 'stdin: String(request.stdin || "")' in core[core.index("async function runJsRequest") :][:800]
    debug = (ROOT / "frontend" / "js" / "documents-code-debug.js").read_text(encoding="utf-8")
    #: Which call reads the box moved to core/runtable.py (L-general-4516); the panel reads the served row.
    assert runtable.row("js")["reads"] == runtable.row("ts")["reads"] == "prompt()"
    assert runtable.row("py")["reads"] == "input()"
    assert 'return docRunWay(docFileType().ext).reads || "";' in debug
    #: The box opens from Run's own menu now (w-dsgn-code-1222), only for a file that reads.
    kind = (ROOT / "frontend" / "js" / "documents-file-kind.js").read_text(encoding="utf-8")
    assert "docRunReads() && input" in kind


def test_an_array_literal_gets_array_members_only_and_an_unknown_receiver_keeps_the_list():
    """L-documents-295: `arr.` lists no promise or string names; `mystery.` keeps the shared list."""
    if shutil.which("node") is None:
        return
    src = (ROOT / "frontend" / "js" / "documents-code-check.js").read_text(encoding="utf-8")

    def piece(start: str, end: str) -> str:
        i = src.index(start)
        return src[i : src.index(end, i)]

    script = (
        piece("const DOC_JS_MEMBERS = {", "//: The names a file uses")
        + """
const docFileType = () => ({ ext: "js" });
const docStr = (d) => d;
const at = (text, typed) => docJsMemberSource()({ state: { doc: text }, matchBefore: () => ({ text: typed, from: text.length - typed.length }) }).options.map((o) => o.label);
console.log(JSON.stringify({
  arr: at("const arr=[1];\\narr.", "arr."),
  mystery: at("mystery.", "mystery."),
  obj: at("const o = { a: 1 };\\no.", "o."),
}));
"""
    )
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)
    assert "push" in out["arr"] and "map" in out["arr"]
    assert not {"catch", "finally", "endsWith", "then", "split"} & set(out["arr"])
    assert {"catch", "finally", "endsWith"} <= set(out["mystery"])
    assert out["obj"][0] == "a"
