"""Source text: the code editor audit rows fix classic browser scripts that share one global scope, so the guards are pinned by their words here and the behaviour is measured in Chromium by the sweeps named on each ledger row.

The code editor audit of 2026-12-06 (L-documents-147 to 169), one test per row.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import activity, jobruns

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_a_leased_run_whose_tab_went_away_leaves_the_running_list():
    """L-documents-147: `_prune` dropped the job but left its ledger run live,
    so /tasks listed the run as running for ever."""
    activity.clear()
    job = activity.start("code-run", "Running page.html", stoppable=True, lease=12.0)
    assert jobruns.live_kinds() == {"code-run"}
    job.beat -= 13.0
    assert activity.snapshot() == []
    assert jobruns.live_kinds() == set()
    assert job.run.ended
    activity.clear()


def test_menu_typeahead_ignores_keys_typed_in_a_text_field():
    """L-documents-148: a letter typed in a menu's filter field moved focus to a row."""
    menus = frontend_text("menus.js")
    helper = menus[menus.index("wireMenuKeyboard.typeahead = ") :][:900]
    assert 'event.target.closest?.("input, textarea")' in helper


def test_the_run_prelude_removes_the_webrtc_constructors():
    """L-documents-151: the sandbox's no-network held for HTTP only; ICE sent STUN packets out."""
    from tessellate.api import run_sandbox

    prelude_line = next(
        ln for ln in run_sandbox.RUN_SANDBOX_HTML.splitlines() if "'RTCPeerConnection'" in ln
    )
    assert "'webkitRTCPeerConnection'" in prelude_line and "value:undefined" in prelude_line


def test_a_code_file_is_not_scanned_for_front_matter_on_each_key():
    """L-documents-152: `paintLang` copied the whole text and ran a regex over it on every change."""
    prose = frontend_text("documents-prose-check.js")
    body = prose[prose.index("paintLang() {") :][:700]
    assert 'const tag = docIsCodeFile() ? "" : this.tagOf(docText());' in body


def test_the_bracket_colours_count_only_new_text_and_the_space_width_is_not_read_on_a_scroll():
    """L-documents-152: a scroll rescanned from offset 0 and forced a style read per frame."""
    emmet = frontend_text("documents-code-emmet.js")
    assert (
        "docBracketScan(cache, view.state, ranges[0].from, end, CM.language.syntaxTree(view.state))"
        in emmet
    )
    assert "docBracketDepths(view.state.sliceDoc(0, end)" not in emmet
    assert "const faceKey = (view) =>" in emmet and "keys.get(view.contentDOM) === key" in emmet


def test_a_code_documents_download_name_keeps_its_dot():
    """L-documents-149: "greet.py" downloaded as "greetpy.py"."""
    from tessellate.core.safe_filename import safe_filename

    assert safe_filename("greet.py", "py", "document") == "greet.py"
    assert safe_filename("notes v1.2", "md") == "notes-v1.2.md"
    assert safe_filename("My note", "md") == "My-note.md"
    assert safe_filename("..", "md", "document") == "document.md"
    assert safe_filename("../../etc/passwd", "md") == "etcpasswd.md"
    assert safe_filename("a..b", "md") == "a.b.md"


def test_enter_is_a_newline_when_the_only_row_is_the_word_typed():
    """L-documents-150: Enter took `x` for `x` and added no newline."""
    emmet = frontend_text("documents-code-emmet.js")
    body = emmet[emmet.index("function docCompleteEnter(") :][:700]
    assert (
        "chosen.apply" in body
        and "view.state.sliceDoc(Math.max(0, head - chosen.label.length), head) !== chosen.label"
        in body
    )


def test_the_phone_dock_menu_carries_the_code_actions_the_bar_hides():
    """L-documents-153: on a phone Format, Snippets and Assistant are display:none in the bar; the ⋯ menu is their way in."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    menu = html[html.index('id="doc-dock-menu"') :][:9000]
    for target in ("doc-code-format", "doc-code-snippets-open", "doc-code-assist-open"):
        row = next(ln for ln in menu.splitlines() if f'data-click-proxy="{target}"' in ln)
        assert "doc-phone-only" in row and 'type="button"' in row


def test_the_minimap_bundle_hides_its_measuring_line_through_the_cssom():
    """L-documents-154: the minimap built its hidden measuring line with a
    `style` attribute, which `style-src 'self'` refuses with a console error."""
    bundle = (ROOT / "frontend" / "vendor" / "codemirror" / "codemirror.min.js").read_text(
        encoding="utf-8"
    )
    assert 'class:"cm-line",style:"display: none"' not in bundle
    #: The minifier's one-letter names move with the bundle's contents, so the CSSOM hiding is matched whatever the variable is called.
    assert re.search(r'\w+\.style\.display="none"', bundle)
    build = (ROOT / "frontend" / "vendor" / "codemirror" / "build.sh").read_text(encoding="utf-8")
    assert '.style.display="none"' in build


_CONSOLE_DRIVER = """
const vm = require('vm'), fs = require('fs');
const t = fs.readFileSync(process.argv[1], 'utf8');
const src = t.slice(t.indexOf('function consoleShim'), t.indexOf('function stop()'));
const ctx = vm.createContext({ performance, out: [] });
ctx.self = ctx; ctx.addEventListener = () => {};
Object.assign(ctx, { setTimeout, clearTimeout, LIMIT: fs.readFileSync(process.argv[1].replace('sandbox_page.html', 'log_limit.js'), 'utf8') });
vm.runInContext(src + ';this.code = prelude("function(m){out.push(m)}");', ctx);
vm.runInContext(ctx.code, ctx);
vm.runInContext(process.argv[2], ctx);
console.log(JSON.stringify(ctx.out.map((m) => [m.level, m.text])));
"""


def _console(script: str) -> list[list[str]]:
    page = ROOT / "src" / "tessellate" / "api" / "run_sandbox_assets" / "sandbox_page.html"
    done = subprocess.run(
        ["node", "-e", _CONSOLE_DRIVER, str(page), script],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr[-600:]
    return json.loads(done.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_run_console_prints_what_a_console_prints():
    """L-documents-155: table, dir, assert, trace, count, time and group printed
    nothing, Map and Set printed as `{}` and `%c` was printed raw."""
    rows = _console(
        "console.log(new Map([['a',1]]), new Set([1])); console.log('%chi%c there %s', 'color:red', '', 'you');"
        "console.table([{a:1},{a:22}]); console.assert(false,'bad'); console.assert(true,'fine');"
        "console.count(); console.count(); console.group('G'); console.log('in'); console.groupEnd(); console.log('out');"
        "console.dir({x:1}); console.timeEnd('none'); console.log({k:[1,{j:2}]});"
    )
    text = [t for _, t in rows]
    assert text[0] == 'Map(1) {"a" => 1} Set(1) {1}'
    assert text[1] == "hi there you"
    assert text[2].splitlines() == ["(index) | a", "--------+---", "0       | 1", "1       | 22"]
    assert rows[3] == ["error", "Assertion failed: bad"]
    assert text[4:6] == ["default: 1", "default: 2"]
    assert text[6:9] == ["G", "  in", "out"]
    assert text[9] == '{"x":1}' and text[10] == "Timer none does not exist"
    assert text[11] == '{"k":[1,{"j":2}]}'


def test_only_the_python_runner_may_ask_for_input_in_the_log():
    """L-documents-156: an HTML preview posted `{t:"input", prompt}` and the app drew its own password field with the page's text."""
    code = frontend_text("documents-code.js")
    #: d4a426d35 turned the run listener's `if (data.t === ...)` chain into a handler table: `input(data) {`.
    at = code.index("  input(data) {")
    assert "docRun.frame.dataset.runner === DOC_RUN_SANDBOX_PY_URL" in code[at : at + 200]


def test_a_script_with_a_live_timer_keeps_its_ten_seconds():
    """L-documents-157: `done` cleared the run's timer, so a `setInterval` left the status at "Waiting on timers" for ever."""
    code = frontend_text("documents-code.js")
    #: d4a426d35 turned the run listener's `if (data.t === ...)` chain into a handler table: `done(data) {`.
    at = code.index("  done(data) {")
    body = code[at : at + 700]
    assert (
        "const waiting = data.pending > 0" in body
        and "if (!waiting) clearTimeout(docRun.timer)" in body
    )


def test_the_prose_only_commands_are_marked_so_a_code_file_does_not_list_them():
    """L-documents-158: Bold, the headings, lists and the Markdown downloads sat in a .js file's keys sheet and palette and did nothing."""
    text = frontend_text("documents-commands.js")
    for command in (
        "bold",
        "italic",
        "h1",
        "h6",
        "ul",
        "ol",
        "task",
        "quote",
        "link",
        "export-md",
        "paste-code",
    ):
        row = next(line for line in text.splitlines() if f'{{ id: "{command}"' in line)
        assert "prose: true" in row, command


def test_the_date_command_label_carries_no_fixed_date():
    """L-documents-159: the label read "Insert today's date (2026-10-26)", a date that was never today."""
    text = frontend_text("documents-commands.js")
    row = next(line for line in text.splitlines() if '{ id: "date-iso"' in line)
    assert "2026" not in row and "year-month-day" in row


def test_the_split_half_has_its_own_find():
    """L-documents-160: the second half had no search keymap, so Ctrl+F there opened find in the first half."""
    ide = frontend_text("documents-ide.js")
    at = ide.index("function docIdeToggleSplit")
    body = ide[at : at + 4500]
    #: The compact find panel (57280ff9) moved `CM.search.search` into the shared `docCmSearch`; the half still installs it and the search keymap.
    assert "docCmSearch(CM, { scopes: true })" in body and "...CM.search.searchKeymap" in body
    assert "CM.search.search({ top: true" in frontend_text("documents-find-panel.js")


def test_the_find_panel_says_which_match_it_is_on():
    """L-documents-161: the panel read "4 matches" and never "2 of 4"."""
    text = frontend_text("documents-find-panel.js")
    at = text.index("function docSearchCountText")
    assert "`${at} of ${n}`" in text[at : at + 1100]
    #: The text is walked once per query, not again for the selection's move to the match (142 ms of seven keys at 4x CPU).
    assert "docFindSpots.doc === state.doc && docFindSpots.query.eq(query)" in text
    #: The rebuilt panel (57280ff9) redraws on a query, an edit or a selection move, which is the same rule stated positively.
    assert "asked || update.docChanged || update.selectionSet" in text


def test_a_breakpoint_change_is_announced_and_the_marker_is_named():
    """L-documents-162: F9 changed a dot nobody could hear and the dot had no name."""
    text = frontend_text("documents-code-debug.js")
    assert "EditorView.announce.of(said)" in text
    assert (
        'dot.setAttribute("aria-label", dot.title)' in text and "Toggle a breakpoint (F9)" in text
    )


def test_changing_a_documents_type_says_so_and_can_be_undone():
    """L-documents-163: md to js swapped the whole editor with no toast and no way back."""
    text = frontend_text("documents-file-kind.js")
    at = text.index("async function docTypeChoose")
    body = text[at : at + 1500]
    assert "offerUndo(" in body and "docTypeChoose(before, true)" in body
