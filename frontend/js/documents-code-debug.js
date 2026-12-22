// documents-code-debug.js: debugger gutter and the run and output panel.
// Split out of documents-code.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: The gutter, the lit line and the keys, built once (the field keeps its
//: identity across documents; each document's breakpoints come back from
//: DOC_DEBUG.breaks when its state is made).
function docDebugExtension(CM) {
  if (DOC_DEBUG.parts) return DOC_DEBUG.parts.ext;
  class DebugMark extends CM.view.GutterMarker {
    constructor(cond) {
      super();
      this.cond = cond || "";
    }
    eq(other) {
      return other.cond === this.cond;
    }
    toDOM() {
      const dot = document.createElement("span");
      dot.className = `cm-debug-bp${this.cond ? " is-cond" : ""}`;
      dot.title = this.cond ? `Breakpoint when ${this.cond}` : "Breakpoint";
      dot.setAttribute("role", "img");
      dot.setAttribute("aria-label", dot.title);
      return dot;
    }
  }
  const toggle = CM.state.StateEffect.define({ map: (value, mapping) => ({ ...value, pos: mapping.mapPos(value.pos) }) });
  const field = CM.state.StateField.define({
    create: (state) => {
      const rows = docHistoryOwner == null ? [] : docDebugSavedBreaks(docHistoryOwner);
      const ranges = rows.filter((r) => r.line >= 1 && r.line <= state.doc.lines).map((r) => new DebugMark(r.cond).range(state.doc.line(r.line).from));
      return CM.state.RangeSet.of(ranges, true);
    },
    update: (marks, tr) => {
      let next = marks.map(tr.changes);
      for (const e of tr.effects) {
        if (!e.is(toggle)) continue;
        next = next.update({ filter: (from) => from !== e.value.pos });
        if (e.value.on) next = next.update({ add: [new DebugMark(e.value.cond).range(e.value.pos)] });
      }
      return next;
    },
  });
  const here = CM.state.StateEffect.define();
  const hereField = CM.state.StateField.define({
    create: () => CM.view.Decoration.none,
    update: (deco, tr) => {
      let next = deco.map(tr.changes);
      for (const e of tr.effects) {
        if (!e.is(here)) continue;
        const n = e.value;
        next = n >= 1 && n <= tr.state.doc.lines
          ? CM.view.Decoration.set([CM.view.Decoration.line({ class: "cm-debug-here" }).range(tr.state.doc.line(n).from)])
          : CM.view.Decoration.none;
      }
      return next;
    },
    provide: (f) => CM.view.EditorView.decorations.from(f),
  });
  const gutter = CM.view.gutter({
    class: "cm-debug-gutter",
    renderEmptyElements: true,
    markers: (view) => view.state.field(field),
    initialSpacer: () => new DebugMark(""),
    domEventHandlers: {
      //: An empty cell says what a press does (L-documents-162), set on the first hover.
      mouseover: (_view, _line, event) => {
        const cell = event.target?.closest?.(".cm-gutterElement");
        if (cell && !cell.title) cell.title = "Toggle a breakpoint (F9)";
        return false;
      },
      mousedown: (view, line, event) => {
        if (event.button !== 0) return false;
        docDebugToggleAt(view, line.from);
        return true;
      },
      contextmenu: (view, line, event) => {
        event.preventDefault();
        docDebugBreakMenu(view, line.from, event.clientX, event.clientY);
        return true;
      },
    },
  });
  const keys = CM.view.keymap.of([
    { key: "F5", run: () => { docDebugAct("continue"); return true; } },
    { key: "Shift-F5", run: () => { docDebugAct("stop"); return true; } },
    { key: "F9", run: (view) => docDebugToggleAt(view, view.state.selection.main.head) },
    //: The stepping keys only while a session is on: F11 is otherwise
    //: Focus mode's (documents.js), F10 and Shift+F11 the browser's.
    { key: "F10", run: () => docDebugOn() && docDebugAct("over") },
    { key: "F11", run: () => docDebugOn() && docDebugAct("in") },
    { key: "Shift-F11", run: () => docDebugOn() && docDebugAct("out") },
  ]);
  //: Every change to a document's breakpoints is kept for it, and sent to a
  //: session stopped on it, which answers with a fresh stop.
  const keep = CM.view.EditorView.updateListener.of((update) => {
    const changed = update.transactions.some((tr) => tr.effects.some((e) => e.is(toggle)));
    if (!changed && !update.docChanged) return;
    if (docHistoryOwner != null) docDebugKeepBreaks(docHistoryOwner, docDebugBreaks());
    if (changed) {
      docDebugRender();
      if (DOC_DEBUG.stop) docDebugAct("eval");
    }
  });
  DOC_DEBUG.parts = { DebugMark, toggle, field, here, ext: [field, hereField, CM.state.Prec.highest(gutter), CM.state.Prec.high(keys), keep] };
  return DOC_DEBUG.parts.ext;
}

//: A breakpoint on the line at `pos`, on or off; `cond` sets its condition
//: (an empty one is a plain breakpoint).
function docDebugToggleAt(view, pos, cond) {
  const parts = DOC_DEBUG.parts;
  if (!parts || !view) return false;
  const from = view.state.doc.lineAt(pos).from;
  let had = null;
  view.state.field(parts.field).between(from, from, (at, _to, mark) => {
    if (at === from) had = mark;
  });
  const on = cond !== undefined ? true : !had;
  //: Said aloud as well as drawn (L-documents-162): F9 changed nothing a screen reader could hear.
  const said = `${on ? (cond ? "Conditional breakpoint set" : "Breakpoint set") : "Breakpoint removed"} on line ${view.state.doc.lineAt(from).number}`;
  view.dispatch({ effects: [parts.toggle.of({ pos: from, on, cond: cond ?? "" }), window.CM6.view.EditorView.announce.of(said)] });
  return true;
}

//: F9 and the palette's row: the caret's line.
function docDebugToggleHere() {
  if (!docCmView || !DOC_DEBUG_KINDS.has(docFileType().ext)) return false;
  return docDebugToggleAt(docCmView, docCmView.state.selection.main.head);
}

//: The gutter's right-click: add, remove, or give a breakpoint a condition
//: (VS Code's "Edit Breakpoint"), through the app's own small prompt.
function docDebugBreakMenu(view, pos, x, y) {
  const parts = DOC_DEBUG.parts;
  if (!parts) return;
  const line = view.state.doc.lineAt(pos);
  let had = null;
  view.state.field(parts.field).between(line.from, line.from, (at, _to, mark) => {
    if (at === line.from) had = mark;
  });
  const ask = async () => {
    const cond = await promptDialog(`Stop on line ${line.number} only when this is true (empty for always)`, had?.cond || "", { confirmLabel: "Set" });
    if (cond === null || cond === undefined) return;
    docDebugToggleAt(view, line.from, String(cond).trim());
  };
  const items = had
    ? [
      { label: "ph:pencil-simple Edit condition", run: ask },
      { label: "ph:x Remove breakpoint", run: () => docDebugToggleAt(view, line.from) },
    ]
    : [
      { label: "ph:circle Add breakpoint", run: () => docDebugToggleAt(view, line.from) },
      { label: "ph:funnel Add conditional breakpoint", run: ask },
    ];
  openMenuAtPoint(items, `Breakpoint on line ${line.number}`, x, y);
}

//: Light the stopped line (0 clears it), and bring it into view.
function docDebugHere(line, reveal = false) {
  const parts = DOC_DEBUG.parts;
  if (!parts || !docCmView) return;
  const effects = [parts.here.of(line)];
  if (reveal && line >= 1 && line <= docCmView.state.doc.lines) {
    effects.push(window.CM6.view.EditorView.scrollIntoView(docCmView.state.doc.line(line).from, { y: "center" }));
  }
  docCmView.dispatch({ effects });
}

//: The Debug tab's DOM: the five actions, where it stopped, then Variables,
//: Watch, Call stack and Breakpoints. Rebuilt with the panel; filled by
//: `docDebugRender`.
function docDebugView() {
  const parts = docDebugView.parts;
  const view = document.createElement("div");
  view.className = "cm-debug";
  view.id = "doc-run-debug";
  view.setAttribute("role", "tabpanel");
  view.setAttribute("aria-labelledby", "doc-run-tab-debug");
  const { bar, where } = parts.bar();
  const thrown = document.createElement("pre");
  thrown.className = "cm-debug-thrown hidden";
  const grid = document.createElement("div");
  grid.className = "cm-debug-grid";
  const vars = parts.section(grid, "vars", "Variables");
  const watch = parts.section(grid, "watch", "Watch");
  watch.parentElement.appendChild(parts.watchAdd());
  const stack = parts.section(grid, "stack", "Call stack");
  const breaks = parts.section(grid, "breaks", "Breakpoints");
  view.append(bar, thrown, grid);
  view.mmParts = { bar, where, thrown, vars, watch, stack, breaks };
  return view;
}

//: The debug view's parts (L-documents-232): the action bar, a titled list and the watch box. They hang on the
//: function, not in the shared scope, so splitting added no global name.
docDebugView.parts = {
  bar() {
    const bar = document.createElement("div");
    bar.className = "cm-debug-bar";
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "Debug actions");
    const act = (cmd, label, icon, key) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "icon-only ghost small cm-debug-act";
      b.dataset.cmd = cmd;
      b.title = `${label} (${key})`;
      b.setAttribute("aria-label", label);
      const i = document.createElement("i");
      i.className = `ph ${icon}`;
      i.setAttribute("aria-hidden", "true");
      b.appendChild(i);
      b.addEventListener("click", () => docDebugAct(cmd));
      return b;
    };
    bar.append(
      act("continue", "Continue", "ph-play", "F5"),
      act("over", "Step over", "ph-arrow-bend-down-right", "F10"),
      act("in", "Step in", "ph-arrow-elbow-down-right", "F11"),
      act("out", "Step out", "ph-arrow-elbow-left-up", "Shift+F11"),
      act("stop", "Stop", "ph-stop", "Shift+F5"),
    );
    const where = document.createElement("span");
    where.className = "cm-debug-where";
    bar.appendChild(where);
    return { bar, where };
  },

  section(grid, key, title) {
    const box = document.createElement("section");
    box.className = `cm-debug-section cm-debug-${key}`;
    const h = document.createElement("h3");
    h.className = "cm-debug-title";
    h.textContent = title;
    const list = document.createElement("ul");
    list.className = "cm-debug-list";
    list.setAttribute("aria-label", title);
    box.append(h, list);
    grid.appendChild(box);
    return list;
  },

  watchAdd() {
    const add = document.createElement("input");
    add.type = "text";
    add.className = "cm-debug-watch-add";
    add.placeholder = "Add an expression to watch";
    add.setAttribute("aria-label", "Add an expression to watch");
    //: 815: a JavaScript watch is worked out over the paused values, not stepped (api/run_sandbox.py `evaluate`), so the limit is said where it is typed.
    add.title = "Read values at this stop";
    add.setAttribute("aria-description", "A watch reads the values at this stop. In JavaScript it does not call your own functions or change the program.");
    add.spellcheck = false;
    add.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || !add.value.trim()) return;
      event.preventDefault();
      DOC_DEBUG.watches.push(add.value.trim());
      add.value = "";
      if (DOC_DEBUG.stop) docDebugAct("eval");
      docDebugRender();
    });
    return add;
  },
};

//: A name and its value, as one row: text only, never markup.
//: A list, a dict or an object opens into its children, and a child that is
//: one opens in turn (the sandbox sends three levels, L312), as VS Code's
//: Variables tree does (OPEN row 1058); the row is a disclosure then.
function docDebugValueRow(name, value, type, error = false, children = null) {
  const li = document.createElement("li");
  li.className = `cm-debug-row${error ? " is-error" : ""}`;
  const n = document.createElement("span");
  n.className = "cm-debug-name";
  n.textContent = name;
  const v = document.createElement("span");
  v.className = "cm-debug-value";
  v.textContent = value;
  if (type) v.title = type;
  if (!Array.isArray(children) || !children.length) {
    li.append(n, v);
    return li;
  }
  li.classList.add("has-children");
  const tree = document.createElement("details");
  tree.className = "cm-debug-tree";
  const summary = document.createElement("summary");
  summary.append(n, v);
  const list = document.createElement("ul");
  list.className = "cm-debug-list cm-debug-children";
  for (const child of children) list.appendChild(docDebugValueRow(String(child.name), String(child.value), String(child.type || ""), false, child.children));
  tree.append(summary, list);
  li.appendChild(tree);
  return li;
}

function docDebugEmpty(list, text) {
  const li = document.createElement("li");
  li.className = "cm-debug-empty";
  li.textContent = text;
  list.appendChild(li);
}

//: A row that goes to a line: the call stack's frames and the breakpoints.
function docDebugLineButton(text, line) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "ghost small cm-debug-go";
  b.textContent = text;
  b.title = `Go to line ${line}`;
  b.addEventListener("click", () => {
    jumpToDocLine(line - 1);
    docCmView?.focus();
  });
  return b;
}

function docDebugRemoveButton(label, run) {
  const x = document.createElement("button");
  x.type = "button";
  x.className = "icon-only ghost small cm-debug-remove";
  x.title = label;
  x.setAttribute("aria-label", label);
  const i = document.createElement("i");
  i.className = "ph ph-x";
  i.setAttribute("aria-hidden", "true");
  x.appendChild(i);
  x.addEventListener("click", run);
  return x;
}

//: Fill the Debug tab from the session: the stop on show, the watch list,
//: the open document's breakpoints.
//: What the open file reads its Input box with, or "" when it has no such call: Python's
//: `input()`, and `prompt()` in a JavaScript or TypeScript run (L-documents-283).
function docRunReads() {
  return { py: "input()", js: "prompt()", ts: "prompt()" }[docFileType().ext] || "";
}

//: A step pressed on its button disables it until the next stop, which dropped the focus to the page: the button has
//: it back at that stop, and Start debugging has it once the session is over, unless the person went elsewhere.
docDebugRender.hold = (parts) => {
  const at = document.activeElement;
  if (at !== document.body) parts.held = parts.bar.contains(at) ? at : null;
};
docDebugRender.back = ({ held, bar }) => {
  if (DOC_DEBUG.stop || !docRun.debug) (held?.disabled ? bar.querySelector(".cm-debug-act") : held)?.focus();
};

function docDebugRender() {
  const parts = docRun?.debugView?.mmParts;
  if (!parts) return;
  const stop = DOC_DEBUG.stop;
  const on = Boolean(docRun.debug);
  docDebugRender.hold(parts);
  for (const b of parts.bar.querySelectorAll(".cm-debug-act")) {
    const cmd = b.dataset.cmd;
    b.disabled = cmd === "continue" ? on && !stop : cmd === "stop" ? !on : !stop;
    //: The first action starts a session when there is none (F5 either way).
    if (cmd === "continue") {
      const label = on ? "Continue" : "Start debugging";
      b.setAttribute("aria-label", label);
      b.title = `${label} (F5)`;
    }
  }
  docDebugRender.back(parts);
  const line = Number(stop?.line) || 0;
  parts.where.textContent = stop
    ? `Paused at line ${line}, ${DOC_DEBUG_REASONS[stop.reason] || "stopped"}.`
    : on ? "Running to the next breakpoint." : DOC_DEBUG.said || "Debug (F5) runs to the first breakpoint, then steps.";
  const thrownText = stop?.reason === "exception" ? String(stop.text || "") : "";
  parts.thrown.textContent = thrownText;
  parts.thrown.classList.toggle("hidden", !thrownText);

  parts.vars.replaceChildren();
  if (!stop) docDebugEmpty(parts.vars, "Shown while the run is paused.");
  else {
    const locals = Array.isArray(stop.locals) ? stop.locals : [];
    const globals = Array.isArray(stop.globals) ? stop.globals : [];
    for (const row of locals) parts.vars.appendChild(docDebugValueRow(String(row.name), String(row.value), String(row.type || ""), false, row.children));
    if (!locals.length) docDebugEmpty(parts.vars, "No local names yet.");
    if (globals.length) {
      const head = document.createElement("li");
      head.className = "cm-debug-sub";
      head.textContent = "Globals";
      parts.vars.appendChild(head);
      for (const row of globals) parts.vars.appendChild(docDebugValueRow(String(row.name), String(row.value), String(row.type || ""), false, row.children));
    }
  }

  parts.watch.replaceChildren();
  const values = new Map((Array.isArray(stop?.watches) ? stop.watches : []).map((w) => [String(w.expr), w]));
  DOC_DEBUG.watches.forEach((expr, index) => {
    const w = values.get(expr);
    const row = docDebugValueRow(expr, w ? (w.error ? String(w.error) : String(w.value)) : "not evaluated", "", Boolean(w?.error), w?.children);
    row.appendChild(docDebugRemoveButton(`Stop watching ${expr}`, () => {
      DOC_DEBUG.watches.splice(index, 1);
      if (DOC_DEBUG.stop) docDebugAct("eval");
      docDebugRender();
    }));
    parts.watch.appendChild(row);
  });
  if (!DOC_DEBUG.watches.length) docDebugEmpty(parts.watch, "An expression typed below is evaluated at every stop.");

  parts.stack.replaceChildren();
  const frames = Array.isArray(stop?.stack) ? stop.stack : [];
  for (const frame of frames) {
    const li = document.createElement("li");
    li.className = "cm-debug-row";
    const n = Number(frame.line) || 0;
    li.appendChild(n ? docDebugLineButton(`${frame.name}, line ${n}`, n) : document.createTextNode(String(frame.name)));
    parts.stack.appendChild(li);
  }
  if (!frames.length) docDebugEmpty(parts.stack, "Shown while the run is paused.");

  parts.breaks.replaceChildren();
  const breaks = docDebugBreaks();
  for (const b of breaks) {
    const li = document.createElement("li");
    li.className = "cm-debug-row";
    li.appendChild(docDebugLineButton(b.cond ? `Line ${b.line}, when ${b.cond}` : `Line ${b.line}`, b.line));
    li.appendChild(docDebugRemoveButton(`Remove the breakpoint on line ${b.line}`, () => {
      if (docCmView && b.line <= docCmView.state.doc.lines) docDebugToggleAt(docCmView, docCmView.state.doc.line(b.line).from);
    }));
    parts.breaks.appendChild(li);
  }
  if (!breaks.length) docDebugEmpty(parts.breaks, "Click beside a line number, or press F9, to add one.");
}

const DOC_RUN_EMPTY = {
  Output: "Nothing has run yet. Run the file to see what it prints here.",
  Problems: "No problems found in this file.",
  Tests: "Run tests to list each one here.",
  Console: "Type a line below to run it in what the last run left.",
};

//: The run panel's '?' (the `data-help-for` recipe): what a run is, in
//: three lines, the Guide's "Running code" topic at length.
const DOC_RUN_HELP = [
  "Run sends this file to a sandbox with no network and none of your notes. What it prints and its errors come back in Output; Line N goes to the line.",
  "JavaScript, TypeScript (types removed, not checked), SQL (a SQLite per run, with any CSV document the query names as a table; on a CSV, Query as SQL starts one) and Python (once installed; Input feeds input(), and prompt() in JavaScript) run. HTML, CSS, SVG and p5.js sketches show as a page, a CSV or TSV as a table; Live refreshes it as you type.",
  "Problems lists every finding the checks underline. Tests lists each test with its time, a failure underlined on its line. Console evaluates a line in what the last run left: Python for a .py file, JavaScript for the rest, in its own worker apart from any page the file shows.",
  "Debug (F5, or the Debug tab's first button) runs JavaScript, TypeScript or Python to the first breakpoint (F9, or click beside a line number; right-click for a condition), then steps: F10 over, F11 in, Shift+F11 out, Shift+F5 stop. The tab shows variables, watches, the call stack and the breakpoints.",
  "The head's buttons are icons; point at one for its name. Ctrl+J shows or hides the panel, Ctrl+Shift+M opens Problems, Ctrl+Shift+Y the Console, Ctrl+Shift+D Debug; drag the top edge for its height, kept for each tab. A run still going after two seconds is in Activity, where Stop ends it too.",
];

//: The panel's tabs (D8), one row each: its words, the chord that shows it
//: (VS Code's) or "none". A tab is added here and nowhere else: the head,
//: the keys (`docPanelChord`), the grip's heights and the sheet read it.
const DOC_PANEL_TABS = [
  { id: "output", label: "Output", keys: "none" },
  { id: "problems", label: "Problems", keys: "Ctrl+Shift+M" },
  { id: "tests", label: "Tests", keys: "none" },
  { id: "console", label: "Console", keys: "Ctrl+Shift+Y" },
  { id: "debug", label: "Debug", keys: "Ctrl+Shift+D" },
];

//: The tab last shown (one choice for every document this session), the
//: console's history per language, where Up has walked to in it, and the
//: number of the last line sent to be evaluated. One object, not a `let`.
const DOC_PANEL = { tab: "output", history: { python: [], js: [] }, at: -1, evalSeq: 0 };

//: **A document's last output outlives the panel** (L-documents-224): the panel is rebuilt for each document, so leaving one
//: kept nothing. `stash` takes the rows when the panel goes, `adopt` puts them into the next panel for that document with
//: "Stopped when you left" if it was still going, and `reopen` brings the panel back when the document is opened again.
DOC_PANEL.kept = new Map();
DOC_PANEL.stash = (run) => {
  if (run.docId == null || !run.rows) return;
  DOC_PANEL.kept.set(run.docId, { rows: [...run.log.children], count: run.rows, was: run.running, status: run.status.textContent });
  //: A few documents, not a history: the oldest goes first.
  if (DOC_PANEL.kept.size > 8) DOC_PANEL.kept.delete(DOC_PANEL.kept.keys().next().value);
};
DOC_PANEL.adopt = (run) => {
  run.docId = currentDoc?.id ?? null;
  const kept = DOC_PANEL.kept.get(run.docId);
  if (!kept) return;
  DOC_PANEL.kept.delete(run.docId);
  run.log.append(...kept.rows);
  run.rows = kept.count;
  docRunSetStatus(kept.was ? "Stopped when you left." : kept.status, false);
};
DOC_PANEL.reopen = () => {
  if (docRun || !docCmView || !docRunToggle || !DOC_PANEL.kept.has(currentDoc?.id ?? null)) return;
  docCmView.dispatch({ effects: docRunToggle.of(true) });
};

//: The panel's DOM, built when it opens; the sandbox frame lives in it, so
//: closing the panel removes the frame and whatever was running with it.
//: Its head is a dock (DESIGN.md's recipe): the tabs as its identity
//: (`.tabs-line`), the run's status beside them, then the worded ghosts and
//: the icon run, help and Close, last.
function docRunPanel(view) {
  const parts = docRunPanel.parts;
  const dom = document.createElement("div");
  dom.className = "cm-run-panel";
  const ext = docFileType().ext;
  const pythonFile = DOC_RUN_KINDS[ext] === "python";
  const chrome = parts.head();
  const out = parts.output(pythonFile);
  const consoleTab = parts.console(pythonFile, ext);
  //: Debug (Brief 70, D2 and D3): its five actions and four views, as
  //: `docDebugView` builds them, are the pane itself.
  const debugView = docDebugView();
  const problemsLog = parts.logList("Problems");
  const testsLog = parts.logList("Tests");
  const panes = new Map([
    ["output", parts.pane("output", out.body)],
    ["problems", parts.pane("problems", null, problemsLog)],
    ["tests", parts.pane("tests", null, testsLog)],
    ["console", parts.pane("console", null, consoleTab.log, consoleTab.form)],
    ["debug", parts.pane("debug", debugView)],
  ]);
  const tabs = parts.tabs(chrome.tabList, panes);
  dom.append(chrome.head, chrome.helpBody, chrome.stdinWrap, ...panes.values());
  //: The debugger's keys (F9, F10, F11 while a session is on, Shift+F5).
  dom.addEventListener("keydown", (event) => docDebugKey(event));
  wireHelpPopover(chrome.help, chrome.helpBody);
  //: The panel's own chords while the focus is in it (the console, a tab):
  //: the editor's keymap does not see a key typed here.
  dom.addEventListener("keydown", (event) => {
    if (event.target.closest?.(".cm-panel-tabs") && !event.ctrlKey && !event.metaKey) return;
    if (!docPanelChord(event)) return;
    event.preventDefault();
    event.stopPropagation();
  });
  const { frame, log } = out;
  const { status, stopButton, live, stdin, stdinWrap, stdinButton } = chrome;
  const { log: consoleLog, input: consoleInput } = consoleTab;
  docRun = { view, dom, frame: pythonFile ? docPyHost() : frame, ownFrame: frame, log, status, stopButton, live, stdin, stdinWrap, stdinButton, tabs, panes, problemsLog, testsLog, consoleLog, consoleInput, debugView, debug: false, tab: "output", evalId: 0, pending: null, id: 0, rows: 0, timer: null, running: false, preview: false, liveTimer: null, options: {}, job: null, jobWait: null, jobBeat: null };
  //: A new document's panel on the shared page: what the last document's
  //: run left in the console's namespace is not this document's.
  if (pythonFile && docRun.frame.mmReady) docRun.frame.contentWindow?.postMessage({ type: "forget", mmRun: 0 }, "*");
  if (typeof docIdeRunGrip === "function") docIdeRunGrip(dom, view);
  docRunShowTab(DOC_PANEL.tab); DOC_PANEL.adopt(docRun);
  return { dom, top: false, destroy: parts.destroyer(dom) };
}

//: The panel's parts (L-documents-232), one for each thing it holds: the head, the Output pane, the Console, the tab
//: row and the end of the panel. They hang on the function, not in the shared scope, so splitting added no global
//: name. A part is called as `parts.name(...)`, so `this` is `parts`.
docRunPanel.parts = {
  //: **Icons, with their words as the tooltip and the accessible name**
  //: (the owner, 2026-10-10: the head ran onto a second row). Eight actions
  //: with words need 480px the head does not have beside five tabs; as the
  //: app's one icon button they are 28px each at every width. `action` is
  //: left out for a button something else wires (the help question mark).
  button(label, icon, action, hint) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "ghost small icon-only";
    b.title = hint;
    const i = document.createElement("i");
    i.className = `ph ${icon}`;
    i.setAttribute("aria-hidden", "true");
    b.setAttribute("aria-label", label);
    b.append(i);
    if (action) b.addEventListener("click", action);
    return b;
  },

  //: The head: the tabs as its identity, then the run's status and the actions.
  head() {
    const head = document.createElement("div");
    head.className = "cm-run-head dock";
    const identity = document.createElement("div");
    identity.className = "dock-identity cm-run-identity";
    const tabList = document.createElement("div");
    tabList.className = "tabs-line cm-panel-tabs";
    tabList.setAttribute("role", "tablist");
    tabList.setAttribute("aria-label", "Panels");
    const status = document.createElement("span");
    status.className = "cm-run-status";
    status.setAttribute("role", "status");
    identity.append(tabList);
    const actions = document.createElement("div");
    actions.className = "dock-actions cm-run-actions";
    const made = this.actions();
    //: The status is on the actions' row, so where the tabs need the whole line (a phone, a window at 200%) the two rows are
    //: tabs, then what happened and what to do next. It was a 13px chip under the first icon at 720.
    actions.append(status);
    actions.append(made.live, made.stdinButton, made.tests, made.query, made.again, made.stopButton, made.clear, made.help, made.close);
    head.append(identity, actions);
    return { head, tabList, status, ...made };
  },

  //: The run's buttons, the Input box Python's `input()` reads, and the help the question mark opens.
  actions() {
    const { button } = this;
    const again = button("Run again", "ph-play", () => docRunCode(), "Run the file again (Ctrl+Shift+Enter)");
    const tests = button("Run tests", "ph-flask", () => docRunCode({ mode: "test" }), "Run the tests in this file and list each one");
    tests.classList.add("cm-run-tests-btn");
    tests.classList.toggle("hidden", !DOC_RUN_TESTS.has(docFileType().ext));
    //: Preview live (D6): shown once a run is a preview; pressed, the preview
    //: refreshes 400 ms after the typing stops, and on every save.
    const live = button("Live", "ph-lightning", () => docRunSetLive(!docRunLiveOn()), "Preview live: refresh as you type");
    live.classList.add("cm-run-live", "hidden");
    live.setAttribute("aria-pressed", String(docRunLiveOn()));
    const stopButton = button("Stop", "ph-stop", () => docRunStop("Stopped."), "Stop the run");
    //: A CSV document as a SQL table (L317). The SQL run already loads a CSV document whose name the query uses; this is the
    //: way to it from the CSV itself: a new SQL document asking for its first rows, run at once.
    const query = button("Query as SQL", "ph-database", async () => {
      const table = docSqlTableName(currentDoc?.title);
      if (!table) return toast("Give the file a name to query it as a table.", "info");
      const made = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: `${table} query`, content: `select * from ${table} limit 50;\n`, file_type: "sql" }) });
      await loadDocuments(made.id);
      offerCreateUndo(made);
      docRunCode();
    }, "Query this table in a new SQL document: its first 50 rows, run now");
    query.classList.add("cm-run-query");
    query.classList.toggle("hidden", docFileType().ext !== "csv");
    const clear = button("Clear", "ph-eraser", () => docRunClearTab(), "Clear this tab");
    const { stdinButton, stdinWrap, stdin } = this.stdinBox();
    const help = button("About the panel", "ph-question", null, "About the panel");
    help.classList.add("cm-run-help");
    help.setAttribute("data-help-for", "doc-run-help");
    help.setAttribute("aria-controls", "doc-run-help");
    help.setAttribute("aria-expanded", "false");
    const close = button("Close", "ph-x", () => docRunClose(), "Close the panel (Ctrl+J)");
    close.classList.add("cm-run-close");
    const helpBody = document.createElement("div");
    helpBody.className = "help-body hidden";
    helpBody.id = "doc-run-help";
    helpBody.setAttribute("role", "dialog");
    helpBody.setAttribute("aria-label", "About the panel");
    for (const line of DOC_RUN_HELP) {
      const p = document.createElement("p");
      p.textContent = line;
      helpBody.appendChild(p);
    }
    return { again, tests, live, stopButton, query, clear, stdinButton, stdinWrap, stdin, help, close, helpBody };
  },

  //: Input (D9): Python's `input()` reads its lines from this box, one
  //: per call. Shown with its button for Python, and opened by itself when
  //: the file calls `input(`.
  stdinBox() {
    const stdinWrap = document.createElement("label");
    stdinWrap.className = "cm-run-stdin-wrap hidden";
    const stdinButton = this.button("Input", "ph-keyboard", () => docRunShowStdin(stdinWrap.classList.contains("hidden")), `Show the lines ${docRunReads()} reads`);
    stdinButton.classList.add("cm-run-stdin-btn");
    stdinButton.classList.toggle("hidden", !docRunReads());
    stdinButton.setAttribute("aria-expanded", "false");
    const stdinLabel = document.createElement("span");
    stdinLabel.className = "cm-run-stdin-label";
    stdinLabel.textContent = `Input, one line for each ${docRunReads() || "input()"} call`;
    const stdin = document.createElement("textarea");
    stdin.className = "cm-run-stdin";
    stdin.rows = 2;
    stdin.spellcheck = false;
    stdin.value = (currentDoc && DOC_RUN_STDIN.get(currentDoc.id)) || "";
    stdin.addEventListener("input", () => { if (currentDoc) DOC_RUN_STDIN.set(currentDoc.id, stdin.value); });
    stdinWrap.append(stdinLabel, stdin);
    return { stdinButton, stdinWrap, stdin };
  },

  logList(name) {
    const list = document.createElement("ol");
    list.className = "cm-run-log";
    list.setAttribute("role", "log");
    list.setAttribute("aria-label", name);
    //: What an empty log says (CSS draws it from this, `:empty::before`), so
    //: a pane with nothing in it is a sentence, not a blank slab.
    list.dataset.empty = DOC_RUN_EMPTY[name] || "";
    return list;
  },

  //: Output: the page a file makes over the log of what it printed.
  output(pythonFile) {
    const body = document.createElement("div");
    body.className = "cm-run-body cm-run-pane";
    const frame = document.createElement("iframe");
    frame.className = "cm-run-frame";
    frame.setAttribute("sandbox", "allow-scripts");
    //: The sandbox is another origin, so isolation (SharedArrayBuffer, D2) is
    //: delegated to it by name; the app's own page is isolated by its headers.
    frame.setAttribute("allow", "cross-origin-isolated");
    frame.title = "The page this file makes";
    //: The runner this file needs from the start, so a first run is not a
    //: switch (see the `ready` check in the message listener).
    //: A Python document's panel has no page of its own to load: it talks to
    //: the shared one (`docPyHost`), and this frame stays blank until a
    //: language that needs it runs.
    frame.mmReady = false;
    if (!pythonFile) {
      frame.src = DOC_RUN_SANDBOX_URL;
      frame.dataset.runner = DOC_RUN_SANDBOX_URL;
    }
    const log = this.logList("Output");
    body.append(frame, log);
    return { body, frame, log };
  },

  //: A pane: the Output and Debug panes are their own element, the others a new one holding `children`.
  pane(id, own, ...children) {
    const p = own || document.createElement("div");
    if (!own) {
      p.className = "cm-run-pane";
      p.append(...children);
    }
    p.dataset.pane = id;
    p.id = `doc-panel-${id}`;
    p.setAttribute("role", "tabpanel");
    p.setAttribute("aria-labelledby", `doc-panel-tab-${id}`);
    return p;
  },

  //: The console (D8): its log over one line to type in, `>>>` for Python
  //: and `>` for JavaScript, as their own consoles write them.
  console(python, ext) {
    const log = this.logList("Console");
    const form = document.createElement("form");
    form.className = "cm-console-line";
    const prompt = document.createElement("span");
    prompt.className = "cm-console-prompt";
    prompt.setAttribute("aria-hidden", "true");
    prompt.textContent = python ? ">>>" : ">";
    const input = document.createElement("input");
    input.type = "text";
    input.className = "cm-console-input";
    input.spellcheck = false;
    input.autocomplete = "off";
    //: 817: on a page, style or data file the console is a worker of its own, not the page's window, so it does not say it holds what the run left.
    const aloneConsole = !python && !["js", "ts"].includes(ext);
    input.placeholder = python ? "A line of Python, in what the last run left" : aloneConsole ? "A line of JavaScript, run on its own (the page is out of reach)" : "A line of JavaScript, in what the last run left";
    input.setAttribute("aria-label", python ? "Python console: a line to evaluate" : "JavaScript console: a line to evaluate");
    input.addEventListener("keydown", (event) => docConsoleKey(event));
    form.append(prompt, input);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const text = input.value;
      input.value = "";
      docConsoleEval(text);
    });
    return { log, form, input };
  },

  //: One tab button for each pane, and the tablist's keys.
  tabs(tabList, panes) {
    const tabs = new Map();
    for (const tab of DOC_PANEL_TABS) {
      if (!panes.has(tab.id)) continue;
      const b = document.createElement("button");
      b.type = "button";
      b.id = `doc-panel-tab-${tab.id}`;
      b.className = "cm-panel-tab";
      b.dataset.tab = tab.id;
      b.setAttribute("role", "tab");
      b.setAttribute("aria-controls", `doc-panel-${tab.id}`);
      b.title = tab.keys === "none" ? tab.label : `${tab.label} (${tab.keys})`;
      const word = document.createElement("span");
      word.textContent = tab.label;
      //: A count beside the word (Problems, Tests) is quiet text, the dock's
      //: `.dock-chip`, never a pill.
      const count = document.createElement("span");
      count.className = "dock-chip cm-panel-count";
      b.append(word, count);
      b.addEventListener("click", () => docRunShowTab(tab.id));
      tabList.appendChild(b);
      tabs.set(tab.id, b);
    }
    //: The tablist's keys (WAI-ARIA): the arrows move between tabs, and a
    //: tab shows as the focus reaches it.
    tabList.addEventListener("keydown", (event) => {
      const ids = [...tabs.keys()];
      const at = ids.indexOf(event.target.dataset?.tab);
      if (at < 0) return;
      const next = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: ids.length - 1 }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      docRunShowTab(ids[(next + ids.length) % ids.length], true);
    });
    return tabs;
  },

  //: What closing the panel ends: the timers, the job, the script on the shared page and a debug session.
  destroyer(dom) {
    return () => {
      if (docRun && docRun.dom === dom) {
        clearTimeout(docRun.timer); DOC_PANEL.stash(docRun);
        clearTimeout(docRun.liveTimer);
        docRunJobEnd(docRun);
        //: The shared page outlives the panel, so a script still going would
        //: run on: closing the panel ends it, as removing the frame did.
        if (docRun.running && docRun.frame === DOC_PY_HOST.frame) {
          docRun.frame.contentWindow?.postMessage({ type: "stop", mmRun: docRun.id }, "*");
        }
        if (docRun.debug) {
          //: The session ends with the panel, but its lit line is cleared
          //: after: a panel is destroyed inside the editor's own update,
          //: where a dispatch throws (measured: "Calls to EditorView.update
          //: are not allowed while an update is in progress", Ctrl+J while
          //: paused).
          DOC_DEBUG.on = false;
          DOC_DEBUG.stop = null;
          queueMicrotask(() => docDebugHere(0));
        }
        docRun = null;
      }
    };
  },
};
