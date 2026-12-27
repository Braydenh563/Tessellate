"""What an import and its Undo say on screen, run in node: every line that speaks of one import tells the same truth
(L-general-10605), and a finished job's row goes where the job was (L-general-10603)."""

from __future__ import annotations

from tests._js_run import function, run

LINE = """
const line = () => ({ words: "Imported 7 notes.", button: { see: true }, kids: [], querySelector() { return this.button; },
  set textContent(t) { this.words = t; this.kids = []; }, append(...k) { this.kids.push(...k); } });
const pane = line(), sheet = { ...line(), querySelector: () => null, append() {} };
let onPage = [pane];
const document = { querySelectorAll: () => onPage, dispatchEvent() {} }, CSS = { escape: (s) => s }, toasts = [], stack = [];
const toast = (w) => toasts.push(w), importsRedrawn = () => {}, patient = (send) => send();
const nounCount = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`, pushUndo = (name) => stack.push(name);
const apiJson = async (path) => (path.endsWith("/undo") ? { notes: [1, 2], updated: [], kept: 1 } : { notes: 2, updated: 0 });
"""


def test_an_undo_from_the_report_changes_the_panes_line_too_and_keeps_its_way_to_the_report():
    said = run(function("settings-data.js", "undoKept"), LINE, """
      const press = undoKept({ report: "r1" }, sheet, () => {});
      await press(false);
      const undone = [pane.words, Boolean(pane.kids.find((k) => k.see)), toasts.length];
      await press(true);
      return [undone, pane.words, stack];""")
    assert said == [["Undone. 2 imported items moved to the Bin. 1 item changed since stays.", True, 0], "Brought back 2 items.",
                    ["Undid an import", "Brought an import back"]]


def test_with_no_line_on_the_page_the_words_are_a_notice():
    assert run(function("settings-data.js", "undoKept"), LINE, """
      onPage = [];
      await undoKept({ report: "r1" }, null, () => {})(false);
      return toasts;""") == ["Undone. 2 imported items moved to the Bin. 1 item changed since stays."]


def test_a_finished_jobs_row_goes_to_its_report_or_the_one_thing_it_worked_on():
    goes = run('const TASK_THINGS = { note: "entry", document: "doc" };\n' + function("status-tasks.js", "taskEndingGoes"), "", """
      return [[["report", "r1"]], [["note", 4]], [["note", 4], ["note", 5]], [["category", 2]], undefined].map((about) => taskEndingGoes({ about }));""")
    assert goes == [{"open": "report", "id": "r1", "label": "See the report"}, {"open": "entry", "id": 4}, None, None, None]


def test_a_button_whose_words_come_later_is_not_a_square_glyph():
    classes = run(function("app.js", "smallButton"), """
      const document = { createElement: () => ({ className: "", textContent: "", list: [], classList: { add(c) { this.of.list.push(c); }, contains() { return false; } }, querySelector: () => null, setAttribute() {}, addEventListener() {} }) };
      const made = document.createElement; document.createElement = () => { const b = made(); b.classList.of = b; return b; };
      const setLabel = (b, label) => { b.textContent = label.replace(/^ph:\\S+ ?/, ""); };""", """
      return ["", "x", "ph:trash", "Undo this import"].map((label) => smallButton(label, "", () => {}).list);""")
    assert classes == [[], ["icon-only"], ["icon-only"], []]
