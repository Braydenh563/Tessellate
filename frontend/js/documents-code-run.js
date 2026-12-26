// documents-code-run.js: run output, problems and console panels, plus completion name tables.
// Split out of documents-code.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time; at load it only adds the panel's key listener.

//: Show one of the panel's tabs. Problems is drawn as it is shown; the
//: grip (documents-ide.js) hears `mm-panel-tab` and sets that tab's height.
function docRunShowTab(id, focus = false) {
  if (!docRun || !docRun.panes.has(id)) return false;
  DOC_PANEL.tab = id;
  docRun.tab = id;
  for (const [tab, button] of docRun.tabs) {
    const on = tab === id;
    button.setAttribute("aria-selected", String(on));
    button.tabIndex = on ? 0 : -1;
    docRun.panes.get(tab).classList.toggle("hidden", !on);
  }
  docRun.tabs.get(id).scrollIntoView({ block: "nearest", inline: "nearest" });
  if (id === "problems") docProblemsRender();
  //: Drawn as it is shown: a panel built on this tab (Ctrl+Shift+D, a document opened again) had five lit actions and four empty lists.
  if (id === "debug") docDebugRender();
  docRunHeadSync();
  docRun.dom.dispatchEvent(new CustomEvent("mm-panel-tab", { detail: id }));
  docRun.view.requestMeasure();
  if (focus) (id === "console" && focus !== "tab" ? docRun.consoleInput : docRun.tabs.get(id))?.focus();
  return true;
}

//: Ctrl+J (no tab): the panel shown or hidden, on the tab it had. A tab's own chord shows the panel on that tab, or hides
//: it when that tab is already the one showing: VS Code's toggles.
function docPanelToggle(tab = null) {
  const CM = window.CM6;
  if (!docCmView || !CM || !docRunToggle) return false;
  if (docRun && (tab === null || docRun.tab === tab)) {
    docRunClose();
    return true;
  }
  if (!docRun) docCmView.dispatch({ effects: docRunToggle.of(true) });
  if (!docRun) return false;
  const next = tab || DOC_PANEL.tab;
  docRunShowTab(next, next === "console");
  return true;
}

//: The panel's chords, from `DOC_PANEL_TABS`: true when one was pressed and done (also documents-ide.js's keymap).
function docPanelChord(event) {
  if (matchesShortcut(event, "Ctrl+J")) return docPanelToggle(null);
  for (const tab of DOC_PANEL_TABS) {
    if (tab.keys !== "none" && matchesShortcut(event, tab.keys)) return docPanelToggle(tab.id);
  }
  return false;
}

//: The panel's chords reach an open code file from anywhere in the window, before the app's table (after Run,
//: Ctrl+Shift+D was "new document"). The key first, then the boxes (134 to 320 ms a key); `docCmView` comes with a later file.
document.addEventListener("keydown", (event) => {
  if (typeof docCmView === "undefined" || !docCmView || !["Ctrl+J", ...DOC_PANEL_TABS.map((tab) => tab.keys)].some((keys) => keys !== "none" && matchesShortcut(event, keys))) return;
  if (!docCmView.dom.getClientRects().length || docCmView.dom.contains(event.target) || [...document.querySelectorAll(".modal-overlay:not(.hidden), dialog[open]")].some((m) => m.getClientRects().length)) return;
  if (docPanelChord(event)) { event.preventDefault(); event.stopImmediatePropagation(); }
}, true);

//: Clear clears the tab you are looking at; Problems is the checks', not yours to clear.
function docRunClearTab() {
  if (!docRun) return;
  if (docRun.tab === "console") docRun.consoleLog.replaceChildren();
  else if (docRun.tab === "tests") docRun.testsLog.replaceChildren();
  else if (docRun.tab === "output") docRunClear();
  docRunHeadSync();
}

//: Problems (D8): every diagnostic the editor holds, whichever check made it (the structure checks, Python's compiler on
//: the server, the scans, the indentation mix, a failed test), in line order, each row a link to its line; the count in
//: the tab whether it is showing or not, and in the status bar with the panel closed.
function docProblemsRender() {
  const lint = window.CM6?.lint;
  if (!docCmView || !lint) return;
  const state = docCmView.state;
  const found = [];
  lint.forEachDiagnostic(state, (d, from) => found.push({ d, from }));
  found.sort((a, b) => a.from - b.from);
  docRunBits.problems(found.length, found.some(({ d }) => d.severity === "error"), state.doc.length > DOC_CHECK_MAX_CHARS);
  if (!docRun) return;
  const count = docRun.tabs.get("problems")?.querySelector(".cm-panel-count");
  if (count) count.textContent = found.length ? String(found.length) : "";
  if (docRun.tab !== "problems") return;
  const list = docRun.problemsLog;
  list.replaceChildren();
  if (!found.length) {
    docRunRow("info", state.doc.length > DOC_CHECK_MAX_CHARS ? `Checking is off above ${DOC_CHECK_MAX_CHARS.toLocaleString("en-US")} characters, so this file was not checked.` : "No problems in this file.", null, list);
    return;
  }
  for (const { d, from } of found.slice(0, DOC_RUN_MAX_ROWS)) {
    const level = d.severity === "error" ? "error" : d.severity === "warning" ? "warn" : "info";
    const line = state.doc.lineAt(Math.min(from, state.doc.length)).number;
    docRunRow(level, `${d.message}${d.source ? ` (${d.source})` : ""}`, line, list, false);
  }
}

//: The console's language: Python for a .py file, JavaScript for the rest.
function docConsoleLang() {
  return docRunWay(docFileType().ext).page === "python" ? "python" : "js";
}

//: Evaluate one line (D8) in what the last run left: the worker's global for JavaScript (a fresh one when nothing has
//: run), the document's namespace for Python. The sandbox's `eval` message (api/run_sandbox.py); what comes back carries
//: `mmEval` and is routed here, not to Output.
async function docConsoleEval(source) {
  if (!docRun) return false;
  const text = String(source || "");
  if (!text.trim()) return false;
  const lang = docConsoleLang();
  const history = DOC_PANEL.history[lang];
  if (history[history.length - 1] !== text) history.push(text);
  if (history.length > 100) history.shift();
  DOC_PANEL.at = -1;
  const log = docRun.consoleLog;
  docRunRow("input", `${lang === "python" ? ">>>" : ">"} ${text}`, null, log);
  if (docRun.running) {
    docRunRow("info", "A run is still going: stop it, or wait for it to finish.", null, log, false);
    return false;
  }
  if (lang === "python") {
    docRunSetStatus("Checking for Python", true);
    const ready = await docRunPythonReady();
    if (!docRun) return false;
    if (!ready) {
      docRunSetStatus("Not run.", false);
      docRunRow("info", "The Python console needs the Python runner.", null, log, false);
      docRunOfferPython(log);
      return false;
    }
  }
  docRunSelectFrame(lang === "python" ? DOC_RUN_SANDBOX_PY_URL : DOC_RUN_SANDBOX_URL);
  DOC_PANEL.evalSeq += 1;
  const seq = DOC_PANEL.evalSeq;
  docRun.evalId = seq;
  docRunSetStatus("Evaluating", true);
  docRunSend({ type: "eval", mmRun: Math.max(0, docRun.id), mmEval: seq, source: text });
  clearTimeout(docRun.timer);
  //: Python's first line may start the runtime: a minute, as a run's start,
  //: until the sandbox says the line has started (`docConsoleMessage`).
  docRun.timer = setTimeout(() => docConsoleOvertime(seq, lang), lang === "python" ? DOC_RUN_START_MS : DOC_RUN_TIMEOUT_MS);
  return true;
}

//: A console line still running at its limit (OPEN row 1065). Python is interrupted (KeyboardInterrupt in the line,
//: through Pyodide's interrupt buffer), so the namespace the last run left is kept; the worker goes only if that does not
//: answer within DOC_CONSOLE_INTERRUPT_MS. A JavaScript loop cannot be interrupted inside its worker, so that worker
//: goes.
const DOC_CONSOLE_INTERRUPT_MS = 3000;

function docConsoleOvertime(seq, lang) {
  if (!docRun || docRun.evalId !== seq) return;
  if (lang !== "python" || docRun.interrupted === seq) {
    docRunStop(`Stopped after ${DOC_RUN_TIMEOUT_MS / 1000} seconds: the line was still running.`, "timeout");
    //: The worker is gone with the names the last run left (L293); what the page holds stays and the console says which is which.
    docRunRow("info", `Stopped after ${DOC_RUN_TIMEOUT_MS / 1000} seconds. The output above is kept, and so is Problems; the names the last run left are gone. Run the file again to bring them back.`, null, docRun.consoleLog, false);
    return;
  }
  docRun.interrupted = seq;
  docRunSend({ type: "interrupt", mmRun: Math.max(0, docRun.id) });
  docRun.timer = setTimeout(() => docConsoleOvertime(seq, lang), DOC_CONSOLE_INTERRUPT_MS);
}

//: What the sandbox says about an evaluation: its prints and errors as rows,
//: then its value (`eval-done`), and the console is ready again.
function docConsoleMessage(data) {
  if (!docRun || data.mmEval !== docRun.evalId) return;
  const log = docRun.consoleLog;
  if (data.t === "status") {
    docRunSetStatus(String(data.text || "Evaluating"), true);
    return;
  }
  if (data.t === "started") {
    //: The runtime is up and the line is running: its own ten seconds now.
    const seq = docRun.evalId;
    clearTimeout(docRun.timer);
    docRun.timer = setTimeout(() => docConsoleOvertime(seq, docConsoleLang()), DOC_RUN_TIMEOUT_MS);
    return;
  }
  if (data.t === "skip") return void docRunRow("info", `${nounCount(Number(data.n) || 0, "line")} hidden`, null, log);
  if (data.t === "log") {
    docRunRow(String(data.level || "log"), String(data.text ?? ""), Number(data.line) || null, log);
    return;
  }
  if (data.t !== "eval-done") return;
  clearTimeout(docRun.timer);
  const interrupted = docRun.interrupted === docRun.evalId;
  docRun.evalId = 0;
  docRun.interrupted = 0;
  if (typeof data.text === "string" && data.text !== "") docRunRow(data.ok === false ? "error" : "result", String(data.text), null, log);
  if (interrupted) docRunRow("info", `Stopped after ${DOC_RUN_TIMEOUT_MS / 1000} seconds. The names the last run left are kept.`, null, log, false);
  docRunSetStatus("Ready.", false);
}

//: Up and Down walk the history (newest first), as a terminal's do;
//: Ctrl+L clears, as it does in both consoles.
function docConsoleKey(event) {
  const input = event.target;
  if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "l") {
    event.preventDefault();
    docRun?.consoleLog.replaceChildren();
    return;
  }
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
  const history = DOC_PANEL.history[docConsoleLang()];
  if (!history.length) return;
  event.preventDefault();
  let at = DOC_PANEL.at === -1 ? history.length : DOC_PANEL.at;
  at += event.key === "ArrowUp" ? -1 : 1;
  if (at >= history.length) {
    DOC_PANEL.at = -1;
    input.value = "";
    return;
  }
  DOC_PANEL.at = Math.max(0, at);
  input.value = history[DOC_PANEL.at];
  input.setSelectionRange(input.value.length, input.value.length);
}

//: Show or hide the Input box (D9).
function docRunShowStdin(show) {
  if (!docRun) return;
  docRun.stdinWrap.classList.toggle("hidden", !show);
  docRun.view.requestMeasure();
  if (show) docRunShowTab("output"), docRun.stdin.focus();
}

//: Preview live, remembered for every document (a preference, not a
//: property of one file).
function docRunLiveOn() {
  return docToolPref("runLive", false);
}

function docRunSetLive(on) {
  prefs.set(DOC_TOOL_KEYS.runLive, on ? "1" : "0");
  if (!docRun) return;
  docRun.live.setAttribute("aria-pressed", String(on));
  if (on && docRun.preview) docRunCode(docRun.options);
}

//: A change to the text, while a preview is open with Live on: run again
//: once the typing has stopped for 400 ms.
function docRunLiveSchedule() {
  if (!docRun || !docRun.preview || !docRunLiveOn()) return;
  clearTimeout(docRun.liveTimer);
  docRun.liveTimer = setTimeout(() => {
    if (docRun && docRun.preview) docRunCode(docRun.options);
  }, DOC_RUN_LIVE_MS);
}

//: A save refreshes an open preview (D6); with Live on, the typing already has.
function docRunAfterSave() {
  if (docRun && docRun.preview && !docRunLiveOn()) docRunCode(docRun.options);
}

//: The field that says whether the panel is open, and the effect that flips it; the panel follows it through `showPanel`.
//: With it, the listener that feeds Preview live.
function docRunExtension(CM) {
  if (!docRunPanelField) {
    docRunToggle = CM.state.StateEffect.define();
    docRunPanelField = CM.state.StateField.define({
      create: () => false,
      update: (open, tr) => {
        for (const e of tr.effects) if (e.is(docRunToggle)) open = e.value;
        return open;
      },
      provide: (field) => CM.view.showPanel.from(field, (open) => (open ? docRunPanel : null)),
    });
    docRunPanelField = [docRunPanelField, CM.view.EditorView.scrollMargins.of(docStickyScroll.margins), CM.view.EditorView.updateListener.of((update) => {
      if (update.docChanged) docRunLiveSchedule();
      //: Problems follows the checks: redrawn when their answer changes.
      if (update.transactions.some((tr) => tr.effects.some((e) => e.is(CM.lint.setDiagnosticsEffect)))) docProblemsRender();
    })];
  }
  return docRunPanelField;
}

function docRunSetStatus(text, running, outcome = "") {
  if (!docRun) return;
  docRun.status.textContent = text;
  docRun.running = running;
  //: Stop goes under the press: the focus moves to Run, or the next key went to the page.
  if (!running && document.activeElement === docRun.stopButton) $("doc-code-run")?.focus();
  docRunHeadSync();
  if (!running) docRunJobEnd(docRun, outcome);
}

//: A long run in Activity (25 row 9): listed once it has gone on for two seconds, renewed every second, and stopped when
//: Activity's Stop was pressed (the renewal's answer). Its row goes when the run ends here. The Activity row is a
//: courtesy: the run goes on whether or not it is listed, and a beat a second would bury a person in toasts. So a refusal
//: is written to the Logs (Settings, Logs) instead of shown, and the call answers null.
function docRunJobCall(path, options) {
  return apiJson(path, { ...options, silent: true }).catch((error) => {
    recordBrowserLog("WARN", [`[Run] Activity row ${options.method} ${path}: ${error.message}`]);
    return null;
  });
}

function docRunJobArm(id, prepared) {
  //: A preview on screen is not a background job.
  if (!docRun || (prepared?.shows && !prepared.debug)) return;
  const run = docRun;
  docRunJobEnd(run);
  //: D38: the end of a job bumps `jobSeq`, so an answer that lands after the
  //: panel closed (the run still going) finds its own generation gone and
  //: starts no beat: the run's state alone could not tell.
  const seq = run.jobSeq;
  const live = () => docRun === run && run.id === id && run.running && run.jobSeq === seq;
  run.jobWait = setTimeout(async () => {
    if (!live()) return;
    const label = `Running ${currentDoc?.is_private ? "a private document" : currentDoc?.title || "a code document"}`.slice(0, 120);
    const body = await docRunJobCall("/documents/run-jobs", { method: "POST", body: JSON.stringify({ label, ran_ms: DOC_RUN_JOB_AFTER_MS }) });
    if (!body?.id) return;
    if (!live()) {
      docRunJobCall(`/documents/run-jobs/${encodeURIComponent(body.id)}`, { method: "DELETE" });
      return;
    }
    run.job = body.id;
    run.jobBeat = setInterval(async () => {
      const job = run.job;
      if (!job) return;
      const beat = await docRunJobCall(`/documents/run-jobs/${encodeURIComponent(job)}/beat`, { method: "POST" });
      if (beat?.stopped && live() && run.job === job) docRunStop("Stopped from Activity.");
    }, DOC_RUN_JOB_BEAT_MS);
  }, DOC_RUN_JOB_AFTER_MS);
}

function docRunJobEnd(run, outcome = "") {
  if (!run) return;
  run.jobSeq = (run.jobSeq || 0) + 1;
  clearTimeout(run.jobWait);
  clearInterval(run.jobBeat);
  const job = run.job;
  run.job = null;
  const limit = outcome === "timeout" ? `&limit=${DOC_RUN_TIMEOUT_MS / 1000}` : "";
  if (job) docRunJobCall(`/documents/run-jobs/${encodeURIComponent(job)}${outcome ? `?outcome=${outcome}${limit}` : ""}`, { method: "DELETE" });
}

function docRunClear() {
  if (!docRun) return;
  docRun.log.replaceChildren();
  docRun.rows = 0;
}

docRunRow.again = (row) => {
  row.dataset.times = String((Number(row.dataset.times) || 1) + 1);
  if (!row.querySelector(".cm-run-times")) {
    const badge = document.createElement("span");
    badge.className = "muted cm-run-times";
    row.querySelector(".cm-run-text")?.after(badge);
  }
  row.querySelector(".cm-run-times").textContent = ` x ${row.dataset.times}`;
};
//: One row of output: its text, and the line it came from as a link back to the editor. Text only, never markup: this is
//: the one place in the app that shows words a program chose.
function docRunRow(level, text, line, into = null, follow = true) {
  if (!docRun) return;
  if (line && docCmView) line = Math.min(line, docCmView.state.doc.lines); //: an unfinished last line is found in the runner's own words after it.
  //: `into` is another tab's list (Problems, Tests, Console); only Output's rows count toward its cap.
  const list = into || docRun.log;
  //: **The same line again is a count, not another row** (1031 CE6: a loop
  //: printing "tick" made a column of identical rows, each with its own "Line
  //: N" button): "tick x 11", one link, and the row cap counts it once.
  const last = list.lastElementChild;
  if (last && level !== "input" && level !== "result" && last.dataset.said === `${level}\u0000${line || 0}\u0000${text}`) {
    return docRunRow.again(last);
  }
  if (level === "error" && / is not defined/.test(text)) docRunBits.nameHint(text, list);
  const row = document.createElement("li");
  row.dataset.said = `${level}\u0000${line || 0}\u0000${text}`;
  row.className = `cm-run-row is-${["error", "warn", "info", "debug"].includes(level) ? level : "log"}`;
  //: A console's typed line and the value it gave back.
  if (level === "input" || level === "result") row.classList.add(`is-${level}`);
  if (level === "result") {
    //: The value's mark is a Phosphor icon, never a glyph in CSS content (tests/test_no_ui_emoji.py).
    const mark = document.createElement("i");
    mark.className = "ph ph-arrow-elbow-down-right cm-run-mark";
    mark.setAttribute("aria-hidden", "true");
    row.appendChild(mark);
  }
  //: The tone is on an icon that says it, the words stay ink: a page of red bands was hard to read.
  docRunRow.icon(row, docRunRow.icons[level]);
  const words = document.createElement("span");
  words.className = "cm-run-text";
  words.textContent = cutOutput(text);
  row.appendChild(words);
  if (Number.isInteger(line) && line > 0) {
    const link = document.createElement("button");
    link.type = "button";
    link.className = "linklike cm-run-line";
    link.textContent = `Line ${line}`;
    link.title = `Go to line ${line}`;
    row.appendChild(link);
    //: The whole row goes to its line; a drag that selects the words does not.
    row.classList.add("is-go");
    row.addEventListener("click", () => {
      if (row.contains(getSelection().anchorNode) && !getSelection().isCollapsed) return;
      jumpToDocLine(line - 1);
      docCmView?.focus();
    });
  }
  list.appendChild(row);
  if (list !== docRun.log) return void (follow && row.scrollIntoView({ block: "nearest" }));
  docRun.rows += 1;
  window.runTrimOutput?.(docRun, DOC_RUN_MAX_ROWS);
  //: Once a frame: scrolling to each of a flood's lines laid the panel out for each.
  if (follow) docRun.view.requestMeasure({ key: docRun.log, read: () => null, write: () => docRun?.log.lastElementChild?.scrollIntoView({ block: "nearest" }) });
}

docRunRow.icon = (row, tone) => {
  if (!tone) return;
  row.appendChild(Object.assign(document.createElement("i"), { className: `ph ${tone[0]} cm-run-tone`, role: "img", ariaLabel: tone[1] }));
};
docRunRow.icons = { error: ["ph-x-circle", "Error"], warn: ["ph-warning", "Warning"] };

//: A statement's result (SQL, D5): a table row in the log, its cells as
//: text (never markup), NULL shown as such, and how many rows were left out.
function docRunTable(columns, rows, more, line) {
  if (!docRun) return;
  docRunRow("log", rows.length || more ? `${rows.length + more} row${rows.length + more === 1 ? "" : "s"}` : "No rows.", line);
  const row = docRun.log.lastElementChild;
  row.classList.add("is-table");
  const wrap = document.createElement("div");
  wrap.className = "cm-run-table-wrap";
  const table = document.createElement("table");
  table.className = "cm-run-table";
  const head = table.createTHead().insertRow();
  for (const name of columns.slice(0, 64)) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = String(name);
    head.appendChild(th);
  }
  const body = table.createTBody();
  for (const values of rows.slice(0, 200)) {
    const tr = body.insertRow();
    for (const value of (Array.isArray(values) ? values : []).slice(0, 64)) {
      const td = tr.insertCell();
      td.textContent = value === null ? "NULL" : String(value).slice(0, 400);
      if (value === null) td.className = "is-null";
    }
  }
  wrap.appendChild(table);
  if (more > 0) {
    const note = document.createElement("p");
    note.className = "cm-run-more";
    note.textContent = `${more} more not shown.`;
    wrap.appendChild(note);
  }
  row.appendChild(wrap);
}

//: One test (D7): its state as an icon and a word for the screen reader, its name, its time, the line it is on; a
//: failure's message (the diff unittest or `expect` wrote) under it, as text.
function docRunTestRow(name, state, ms, text, line) {
  if (!docRun) return;
  const kind = ["pass", "fail", "skip"].includes(state) ? state : "fail";
  docRunRow(kind === "fail" ? "error" : kind === "skip" ? "info" : "log", name, line, docRun.testsLog);
  const row = docRun.testsLog.lastElementChild;
  row.classList.add("cm-run-test", `is-${kind}`);
  row.dataset.state = kind;
  const icon = document.createElement("i");
  icon.className = `ph ${{ pass: "ph-check-circle", fail: "ph-x-circle", skip: "ph-minus-circle" }[kind]}`;
  //: The state in words for a screen reader: the icon's colour and shape
  //: alone would be colour alone.
  icon.setAttribute("role", "img");
  icon.setAttribute("aria-label", { pass: "Passed", fail: "Failed", skip: "Skipped" }[kind]);
  row.querySelector(".cm-run-tone")?.remove();
  row.prepend(icon);
  const time = document.createElement("span");
  time.className = "cm-run-ms";
  time.textContent = `${Math.max(0, Math.round(ms))} ms`;
  row.querySelector(".cm-run-text").after(time);
  if (text) {
    const why = document.createElement("pre");
    why.className = "cm-run-why";
    why.textContent = cutOutput(text);
    row.appendChild(why);
  }
  if (kind === "fail" && Number.isInteger(line) && line > 0) {
    DOC_RUN_TEST_MARKS.marks.push({ line, message: `Test failed: ${name}. ${String(text || "").split("\n")[0]}`.slice(0, 400) });
  }
}

//: The failures of the last test run, as the linter's diagnostics, while
//: the document they came from is the one open.
function docRunTestDiagnostics(state) {
  if (!currentDoc || DOC_RUN_TEST_MARKS.doc !== currentDoc.id) return [];
  const out = [];
  for (const mark of DOC_RUN_TEST_MARKS.marks) {
    if (mark.line > state.doc.lines) continue;
    const line = state.doc.line(mark.line);
    out.push({ from: line.from, to: line.to, severity: "error", source: "tests", message: mark.message });
  }
  return out;
}

//: The totals, as the run's last row and its status; the editor's
//: diagnostics are asked for again so the failures show on their lines.
function docRunTestsDone(data) {
  if (!docRun) return;
  const passed = Number(data.passed) || 0;
  const failed = Number(data.failed) || 0;
  const skipped = Number(data.skipped) || 0;
  const parts = [`${passed} passed`, `${failed} failed`];
  if (skipped) parts.push(`${skipped} skipped`);
  const said = `${parts.join(", ")} in ${Math.max(0, Math.round(Number(data.ms) || 0))} ms.`;
  docRunRow(failed ? "error" : "info", said, null, docRun.testsLog);
  docRun.testsLog.lastElementChild.classList.add("cm-run-summary");
  const count = docRun.tabs.get("tests")?.querySelector(".cm-panel-count");
  if (count) count.textContent = String(passed + failed + skipped);
  clearTimeout(docRun.timer);
  docRunSetStatus(passed + failed + skipped ? `${parts.join(", ")}.` : "No tests ran.", false);
  docRunShowTestMarks();
}

//: The failures on their lines now, without waiting for an edit: the linter only runs again on a change (`forceLinting`
//: does nothing until one), so its last answer, less any older test marks, plus these. The linter's own source adds them
//: too, so the next pass keeps them.
function docRunShowTestMarks() {
  const lint = window.CM6?.lint;
  if (!docCmView || !lint?.setDiagnostics) return;
  const kept = [];
  lint.forEachDiagnostic(docCmView.state, (d, from, to) => {
    if (d.source !== "tests") kept.push({ ...d, from, to });
  });
  docCmView.dispatch(lint.setDiagnostics(docCmView.state, kept.concat(docRunTestDiagnostics(docCmView.state))));
}

//: A line for input(), typed in the log where the prompt is (Brief 70): Enter sends it and the run goes on; Escape sends
//: none (input() raises EOFError, as at the end of a file). The prompt and the answer then come back as one row, as a
//: terminal shows them.
function docRunAsk(prompt) {
  if (!docRun) return;
  clearTimeout(docRun.timer);
  docRunSetStatus("Waiting for input", true);
  const id = docRun.id;
  const row = document.createElement("li");
  row.className = "cm-run-row is-ask";
  const label = document.createElement("label");
  label.className = "cm-run-ask";
  const said = document.createElement("span");
  said.className = "cm-run-text";
  said.textContent = prompt.slice(0, 400);
  const field = document.createElement("input");
  field.type = "text";
  field.className = "cm-run-ask-field";
  field.spellcheck = false;
  field.setAttribute("aria-label", prompt.trim() ? `Input: ${prompt.trim().slice(0, 80)}` : "Input for input()");
  label.append(said, field);
  row.appendChild(label);
  const answer = (line) => {
    if (!docRun || docRun.id !== id || !row.isConnected) return;
    row.remove();
    docRunSend({ type: "reply", mmRun: id, value: { line } });
    docRunSetStatus(docDebugOn() ? "Debugging" : "Running", true);
    if (!docDebugOn()) docRunArmTimeout(id);
  };
  field.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      answer(field.value);
    } else if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      answer(null);
    }
  });
  docRun.log.appendChild(row);
  row.scrollIntoView({ block: "nearest" });
  field.focus();
}

function docRunSend(message) {
  if (!docRun) return;
  if (!docRun.frame.mmReady) {
    docRun.pending = message;
    return;
  }
  docRun.frame.contentWindow?.postMessage(message, "*");
}

function docRunStop(why, outcome = "stopped") {
  if (!docRun) return;
  clearTimeout(docRun.timer);
  docRunSend({ type: "stop", mmRun: docRun.id });
  //: A later message from this run is dropped: the id no longer matches.
  docRun.id = -1;
  docRun.evalId = 0;
  if (docRun.debug) docDebugEnded("stopped", true);
  docRunSetStatus(why, false, outcome);
}

function docRunClose() {
  const CM = window.CM6;
  if (docCmView && CM && docRunToggle) docCmView.dispatch({ effects: docRunToggle.of(false) });
  $("doc-problems-chip")?.setAttribute("aria-expanded", "false");
  DOC_PANEL.kept.delete(currentDoc?.id ?? null); //: Closed on purpose: nothing to bring back when this document returns.
  docCmView?.focus();
}

//: The time limit, from now, for run `id`.
function docRunArmTimeout(id) {
  if (!docRun) return;
  clearTimeout(docRun.timer);
  docRun.timer = setTimeout(() => {
    if (docRun && docRun.id === id && docRun.running) {
      if (!docRun.frame.mmReady) return docRunSelectFrame.lost();
      docRunStop(`Stopped after ${DOC_RUN_TIMEOUT_MS / 1000} seconds: the script was still running.`, "timeout");
    }
  }, DOC_RUN_TIMEOUT_MS);
}

//: **A CSV document is a table to a SQL run** (D5, OPEN 1069). A query that names a CSV document's table (its title
//: without ".csv", in lower case with anything but letters, digits and _ as _: "Sales 2026.csv" is `sales_2026`) gets
//: that document loaded first, its first row the column names. Nothing to pick: writing the name is the choice, as it is
//: in any database. Numbers stay numbers, so `WHERE amount > 9` compares as numbers.
const DOC_SQL_CSV_TABLES = 8;

const DOC_SQL_CSV_ROWS = 50000, DOC_SQL_CSV_CELLS = 1000000;

function docSqlTableName(title) {
  const base = String(title || "").replace(/\.csv$/i, "").trim().toLowerCase().replace(/[^a-z0-9_]+/g, "_").replace(/^_+|_+$/g, "");
  if (!base) return "";
  return /^[0-9]/.test(base) ? `t_${base}` : base;
}

//: RFC 4180: quoted fields may hold commas, quotes ("") and line breaks.
//: One row past the cap is read, so a cut table can say it was cut.
function docSqlCsvRows(text, cap = DOC_SQL_CSV_ROWS + 2, delimiter = ",") {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  const src = String(text || "").replace(/^\uFEFF/, "");
  for (let i = 0; i < src.length && rows.length < cap; i += 1) {
    const ch = src[i];
    if (quoted) {
      if (ch === '"' && src[i + 1] === '"') { cell += '"'; i += 1; }
      else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"' && cell === "") quoted = true;
    else if (ch === delimiter) { row.push(cell); cell = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && src[i + 1] === "\n") i += 1;
      row.push(cell); cell = "";
      if (row.length > 1 || row[0] !== "") rows.push(row);
      row = [];
    } else cell += ch;
  }
  if (rows.length < cap && (cell !== "" || row.length)) { row.push(cell); rows.push(row); }
  return rows;
}

//: **A CSV or TSV as a table** (1031 CE7: it opened as raw text with no grid). Run shows it read-only in the preview
//: frame, the first 500 rows, the first row as the head; Live keeps it current as the file is edited.
function docCsvTableHtml(text, title) {
  const tabs = /\.tsv$/i.test(String(title || "")) || (!/,/.test(String(text).split("\n", 1)[0]) && /\t/.test(String(text).split("\n", 1)[0]));
  const rows = docSqlCsvRows(text, DOC_RUN_MAX_ROWS + 2, tabs ? "\t" : ",");
  const cut = rows.length > DOC_RUN_MAX_ROWS + 1;
  const shown = rows.slice(0, DOC_RUN_MAX_ROWS + 1);
  const esc = (value) => String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const cells = (row, tag) => `<tr>${row.map((cell) => `<${tag}>${esc(cell)}</${tag}>`).join("")}</tr>`;
  const head = shown.length ? `<thead>${cells(shown[0], "th")}</thead>` : "";
  const body = shown.slice(1).map((row) => cells(row, "td")).join("");
  const note = cut ? `<p>Only the first ${DOC_RUN_MAX_ROWS} rows are shown.</p>` : "";
  return `<!doctype html><meta charset="utf-8"><style>:root{color-scheme:light dark}body{margin:0;font:13px system-ui,sans-serif}table{border-collapse:collapse;width:max-content;min-width:100%}th,td{border:1px solid #8884;padding:4px 10px;text-align:left;white-space:nowrap}th{position:sticky;top:0;background:Canvas}tbody tr:nth-child(even){background:#8881}p{margin:8px 10px}</style>${shown.length ? `<table>${head}<tbody>${body}</tbody></table>` : "<p>This file has no rows yet.</p>"}${note}`;
}

function docSqlCsvTable(name, text) {
  const rows = docSqlCsvRows(text);
  if (!rows.length) return null;
  const seen = new Set(), columns = rows[0].map((head, i) => {
    let col = String(head).trim() || `column_${i + 1}`;
    while (seen.has(col.toLowerCase())) col = `${col}_${i + 1}`;
    seen.add(col.toLowerCase());
    return col;
  });
  const number = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/;
  const most = Math.min(DOC_SQL_CSV_ROWS, Math.ceil(DOC_SQL_CSV_CELLS / columns.length));
  const body = rows.slice(1, most + 1).map((r) =>
    columns.map((_, i) => {
      const v = r[i] ?? null;
      return v !== null && number.test(v.trim()) ? Number(v) : v;
    })
  );
  return { name, columns, rows: body, cut: rows.length - 1 > most };
}

//: The CSV documents the query names, read in one request.
async function docSqlCsvTables(sql) {
  const words = new Set(String(sql || "").toLowerCase().match(/[a-z_][a-z0-9_]*/g) || []);
  const docs = await apiJson("/documents/contents?file_type=csv");
  const tables = [];
  const taken = new Set();
  for (const doc of docs || []) {
    const name = docSqlTableName(doc.title);
    if (!name || taken.has(name) || !words.has(name) || doc.id === currentDoc?.id) continue;
    const table = docSqlCsvTable(name, doc.content);
    if (!table) continue;
    taken.add(name);
    tables.push(table);
    if (tables.length >= DOC_SQL_CSV_TABLES) break;
  }
  return tables;
}
function docNamesIn(doc) {
  let scan = docNameScans.get(doc);
  if (!scan) {
    const counts = new Map();
    for (const match of doc.toString().matchAll(/[A-Za-z_$][\w$]{2,}/g)) {
      counts.set(match[0], (counts.get(match[0]) || 0) + 1);
      if (counts.size >= 2000) break;
    }
    docNameScans.set(doc, (scan = counts));
  }
  return scan;
}

function docCodeCompletionSource(CM) {
  if (docCodeCompletionCache) return docCodeCompletionCache;
  //: The names, keywords and snippets of the open file.
  const plain = (context) => {
    const word = context.matchBefore(/[A-Za-z_$][\w$]*/);
    if (!word || (word.from === word.to && !context.explicit)) return null;
    const ext = docFileType().ext;
    const snippets = docCodeSnippetOptions(CM, ext);
    const keywords = (DOC_CODE_KEYWORDS[ext] || "").split(" ").filter(Boolean);
    const seen = new Set(keywords);
    const snipped = new Set(snippets.map((o) => o.label));
    for (const label of snipped) seen.add(label);
    const options = [...snippets, ...keywords.filter((k) => !snipped.has(k)).map((label) => ({ label, type: "keyword" }))];
    //: The word being typed is not a suggestion for itself unless it is
    //: already written elsewhere.
    const typing = context.state.sliceDoc(word.from, word.to);
    for (const [name, times] of docNamesIn(context.state.doc)) {
      if (seen.has(name) || (name === typing && times < 2)) continue;
      seen.add(name);
      options.push({ label: name, type: "variable" });
    }
    return CM.autocomplete.completeFromList(options)(context);
  };
  docCodeCompletionCache = (context) => {
    //: Key completion from a "$schema" in the library (documents-json-schema.js, loaded on the first ask).
    if (docFileType().ext === "json" && /"\$schema"\s*:/.test(docStr(context.state.doc))) {
      return lazyScript("/js/documents-json-schema.js").then((ok) => (ok && DOC_LINT_CONFIG.jsonSchema.complete(CM, context).catch(() => null)) || plain(context));
    }
    return plain(context);
  };
  return docCodeCompletionCache;
}

function docCodeCompletionData(CM) {
  if (!docCodeCompletionDataCache) {
    const entry = [{ autocomplete: docCodeCompletionSource(CM) }];
    docCodeCompletionDataCache = CM.state.EditorState.languageData.of(() => entry);
  }
  return docCodeCompletionDataCache;
}

//: The code tools for the open document, or nothing. Whether a type counts as code is the file-type table's own answer
//: (`previewable` is prose); plain text and CSV have no syntax and no vocabulary, so they get neither.
function docCodeTools(CM) {
  const type = docFileType();
  if (type.previewable || docView === "plain" || ["txt", "csv"].includes(type.ext)) {
    docIndent.show(null);
    //: **An inert completer, so the field always exists.** The bundled
    //: autocomplete (6.20.3) has no `destroy` that clears its debounce
    //: timer, and `docResetDocument` swaps states on one view: a keystroke in
    //: a code file followed within ~100ms by opening a markdown one fired
    //: the old timer into a state with no completion field, which throws
    //: "Field is not present in this state" (found by the code editor pass).
    //: Plain text has no sources and no typing trigger. Markdown has one, the
    //: `#tag` list (`docPairInput.tagSource`), which answers null unless a `#word` is
    //: being typed, so the rest of the typing is as before.
    //: A CSV keeps the output panel, which is where its table is shown.
    return [CM.autocomplete.autocompletion({ override: type.ext === "md" ? [docPairInput.tagSource(CM), docPairInput.refSource(CM), docPairInput.fenceSource(CM)] : [], activateOnTyping: type.ext === "md" }), type.ext === "csv" ? docRunExtension(CM) : [], (window.docIdeExtensions?.(CM, type, true) ?? [])];
  }
  const native = ["js", "ts", "py", "css", "html"].includes(type.ext);
  return [
    CM.lint.linter(docCodeLintSource(CM), DOC_LINT_CONFIG),
    CM.lint.lintGutter(),
    //: The list, opening as you type; Emmet, the CSS values, the ghost text
    //: and Tab (`docCompletionExtras`, part three below).
    docCompletionExtras(CM, type),
    //: Beside the language's own sources, not instead of them: `override`
    //: would switch off the scope-aware completion the JavaScript and
    //: Python packages bring.
    native ? [] : docCodeCompletionData(CM),
    //: Pairs, Enter and the indent unit (`docCodeEditing`, below).
    docCodeEditing(CM, type),
  ];
}

//: The file type or the view changed: the code tools follow, by compartment,
//: so the caret, the scroll position and the undo history survive.
function docCmSyncCodeTools() {
  const CM = window.CM6;
  if (!docCmView || !CM || !docCmParts.code) return;
  docCmView.dispatch({ effects: docCmParts.code.reconfigure(docCodeTools(CM)) });
}
  const OUTPUT_CAP = 4000;
  const cutOutput = (text) => String(text).length > OUTPUT_CAP
    ? `${String(text).slice(0, OUTPUT_CAP)}\nOutput cut at ${OUTPUT_CAP.toLocaleString("en-GB")} characters.` : String(text);

