// documents-code-tools.js: symbols, sticky headers, go to definition and references.
// Split out of documents-code.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: `at`, when given, is a window of one position: only the symbols that
//: contain it, found by walking down to it rather than over the whole tree
//: (sticky scroll asks about the top line on every scroll and keystroke: the
//: full pass over a 7,000-line file was 57 ms a key at 4x, audit 1031 CE3).
function docCodeSymbols(CM, state, ext, at = null) {
  if (!DOC_SYMBOL_EXTS.has(ext)) return [];
  const tree = at === null ? CM.language.ensureSyntaxTree(state, state.doc.length, 50) || CM.language.syntaxTree(state) : CM.language.syntaxTree(state);
  const text = (node) => state.sliceDoc(node.from, node.to);
  const nameOf = (node, ...kinds) => {
    for (const kind of kinds) {
      const child = node.getChild(kind);
      if (child) return text(child);
    }
    return "";
  };
  //: The node names the switch below reads: every other node is passed on its
  //: name alone, which the cursor has without building a node object
  //: (L-timeline-21: the walk over a 456,000-character file built about
  //: 200,000 of them a pause, 40 to 62 ms at 4x; 23 to 25 with this).
  docCodeSymbols.nodes ||= new Set(["FunctionDeclaration", "ClassDeclaration", "MethodDeclaration", "InterfaceDeclaration", "TypeAliasDeclaration", "EnumDeclaration", "VariableDeclaration", "FunctionDefinition", "ClassDefinition", "RuleSet", "MediaStatement", "KeyframesStatement", "SupportsStatement"]);
  const found = [];
  const stack = [];
  tree.iterate({
    ...(at === null ? {} : { from: at, to: at }),
    enter: (ref) => {
      if (!docCodeSymbols.nodes.has(ref.name)) return;
      const node = ref.node;
      let label = "";
      switch (node.name) {
        case "FunctionDeclaration":
          label = `${nameOf(node, "VariableDefinition")}()`;
          break;
        case "ClassDeclaration":
          label = `class ${nameOf(node, "VariableDefinition", "TypeDefinition")}`;
          break;
        case "MethodDeclaration":
          label = `${nameOf(node, "PropertyDefinition", "PrivatePropertyDefinition")}()`;
          break;
        case "InterfaceDeclaration":
          label = `interface ${nameOf(node, "TypeDefinition")}`;
          break;
        case "TypeAliasDeclaration":
          label = `type ${nameOf(node, "TypeDefinition")}`;
          break;
        case "EnumDeclaration":
          label = `enum ${nameOf(node, "TypeDefinition")}`;
          break;
        case "VariableDeclaration": {
          //: Only a name bound to a function: `const f = () => ...` is a
          //: function in all but keyword; `const n = 3` is not a symbol.
          if (node.getChild("ArrowFunction") || node.getChild("FunctionExpression")) {
            label = `${nameOf(node, "VariableDefinition")}()`;
          }
          break;
        }
        case "FunctionDefinition":
          label = `${nameOf(node, "VariableName")}()`;
          break;
        case "ClassDefinition":
          label = `class ${nameOf(node, "VariableName")}`;
          break;
        case "RuleSet":
        case "MediaStatement":
        case "KeyframesStatement":
        case "SupportsStatement": {
          const block = node.getChild("Block");
          label = state.sliceDoc(node.from, block ? block.from : node.to).replace(/\s+/g, " ").trim();
          if (label.length > 60) label = `${label.slice(0, 57)}…`;
          break;
        }
        default:
          return;
      }
      if (!label || /^(class |interface |type |enum )?\(?\)?$/.test(label)) return;
      while (stack.length && stack[stack.length - 1] <= node.from) stack.pop();
      found.push({ line: state.doc.lineAt(node.from).number - 1, text: label, level: stack.length + 1, symbol: true, from: node.from, to: node.to });
      stack.push(node.to);
    },
  });
  return found;
}

//: The symbols a position is inside whose first line is above `topLine`
//: (1-based), outermost first, at most `max`: the lines sticky scroll pins.
function docStickyHeaders(symbols, pos, topLine, max = 3) {
  return symbols
    .filter((s) => s.from <= pos && pos < s.to && s.line + 1 < topLine)
    .sort((a, b) => a.from - b.from)
    .slice(-max);
}

//: **A plugin never asks for a measure from inside CodeMirror's measure loop**
//: (INBOX 1492, "Measure loop restarted more than 5 times"). `geometryChanged`,
//: `viewportChanged` and `heightChanged` are set on the updates the loop itself
//: produces, so a `requestMeasure` from `update` on one of them adds a pass to
//: the loop it is in, and a document whose lines take four passes to settle
//: reaches the sixth. This asks once per frame instead, from outside the loop:
//: any number of calls in a frame are one request (`plugin.measureFrame` is
//: the pending frame), and a destroyed plugin's is dropped. The class is
//: pinned by tests/test_cm_measure_loop_1031.py.
function docMeasureNextFrame(plugin, view, spec) {
  if (plugin.measureFrame) return;
  plugin.measureFrame = requestAnimationFrame(() => {
    plugin.measureFrame = 0;
    if (!plugin.measureDead) view.requestMeasure(spec);
  });
}

//: L-documents-227: CodeMirror's "Measure loop restarted more than 5 times"
//: names nobody. The code view's measure is watched: a request made inside the
//: loop is a restart, and five or more in one loop are a lag log row naming the
//: plugins by their class (so the plugins here have named classes). Every
//: request still reaches CodeMirror; this only counts.
docMeasureNextFrame.watch = (view) => {
  if (view.measureWatched) return;
  view.measureWatched = true;
  const measure = view.measure;
  const request = view.requestMeasure;
  let asked = null;
  view.requestMeasure = function (spec) {
    if (asked && spec) asked.push(spec.key?.constructor?.name || spec.read?.name || "a plugin");
    return request.call(this, spec);
  };
  view.measure = function (flush) {
    if (asked) return measure.call(this, flush);
    asked = [];
    const started = performance.now();
    try {
      return measure.call(this, flush);
    } finally {
      const owners = asked;
      asked = null;
      if (owners.length >= 5) {
        const names = [...new Set(owners)].join(", ");
        window.lagNote?.("measure", performance.now() - started, `CodeMirror measure asked again ${owners.length} times in one loop by ${names}`);
      }
    }
  };
};
docMeasureNextFrame.plugin = (CM) =>
  (docMeasureNextFrame.mounted ||= CM.view.ViewPlugin.fromClass(
    class DocMeasureWatch {
      constructor(view) {
        docMeasureNextFrame.watch(view);
      }
    },
  ));

function docStickyScroll(CM) {
  if (docStickyCache) return docStickyCache;
  docStickyCache = CM.view.ViewPlugin.fromClass(
    class DocStickyScroll {
      constructor(view) {
        this.view = view;
        this.dom = document.createElement("div");
        this.dom.className = "cm-sticky hidden";
        this.dom.setAttribute("aria-hidden", "true");
        view.dom.appendChild(this.dom);
        this.key = "";
        this.spec = { key: this, read: () => this.read(), write: (m) => this.write(m) };
        this.onScroll = () => this.schedule();
        view.scrollDOM.addEventListener("scroll", this.onScroll, { passive: true });
        this.schedule();
      }
      update(update) {
        if (update.docChanged) this.schedule();
        else if (update.viewportChanged || update.geometryChanged) docMeasureNextFrame(this, this.view, this.spec);
      }
      schedule() {
        this.view.requestMeasure(this.spec);
      }
      read() {
        const view = this.view;
        //: Only what contains the top line, not the file's whole list (CE3).
        const ext = docFileType().ext;
        const headersAt = (pos) => docStickyHeaders(docCodeSymbols(CM, view.state, ext, pos), pos, view.state.doc.lineAt(pos).number);
        const scroller = view.scrollDOM.getBoundingClientRect();
        const outer = view.dom.getBoundingClientRect();
        const content = view.contentDOM.getBoundingClientRect();
        const lineHeight = view.defaultLineHeight;
        let top = view.lineBlockAtHeight(Math.max(0, scroller.top - view.documentTop));
        let headers = headersAt(top.from);
        //: The pinned lines cover the lines under them: ask again from the
        //: first line they leave showing, so a scope that ends under the
        //: overlay is not still pinned.
        if (headers.length) {
          top = view.lineBlockAtHeight(Math.max(0, scroller.top - view.documentTop + headers.length * lineHeight));
          headers = headersAt(top.from);
        }
        //: The code's own face and line box, and its lines' left padding, so
        //: a pinned line sits column for column over the line it repeats.
        //: Measured from a line rather than the content box, whose own
        //: padding (the reading measure's inset) is not the line's.
        const face = getComputedStyle(view.contentDOM);
        const firstLine = view.contentDOM.querySelector(".cm-line");
        const lineBox = firstLine ? firstLine.getBoundingClientRect() : content;
        return {
          headers,
          top: scroller.top - outer.top,
          left: lineBox.left - outer.left,
          width: Math.min(lineBox.width, scroller.right - lineBox.left),
          font: face.font,
          lineHeight: `${lineHeight}px`,
          pad: firstLine ? getComputedStyle(firstLine).paddingLeft : "0px",
        };
      }
      write({ headers, top, left, width, font, lineHeight, pad }) {
        const key = headers.map((h) => h.line).join(",");
        this.dom.classList.toggle("hidden", !headers.length);
        Object.assign(this.dom.style, { top: `${top}px`, left: `${left}px`, width: `${width}px`, font, lineHeight });
        this.dom.style.setProperty("--sticky-pad", pad);
        if (key === this.key) return;
        this.key = key;
        this.dom.replaceChildren(
          ...headers.map((h) => {
            const row = document.createElement("div");
            row.className = "cm-sticky-line";
            row.textContent = this.view.state.doc.line(h.line + 1).text;
            row.title = `Go to line ${h.line + 1}`;
            row.addEventListener("mousedown", (event) => {
              event.preventDefault();
              jumpToDocLine(h.line);
            });
            return row;
          })
        );
      }
      destroy() {
        this.measureDead = true;
        this.view.scrollDOM.removeEventListener("scroll", this.onScroll);
        this.dom.remove();
      }
    }
  );
  return docStickyCache;
}

//: The identifier at `pos`, as `{ from, to, name }`, or null.
function docWordAt(state, pos) {
  const line = state.doc.lineAt(pos);
  const col = pos - line.from;
  const before = /[\w$]*$/.exec(line.text.slice(0, col))[0];
  const after = /^[\w$]*/.exec(line.text.slice(col))[0];
  const name = before + after;
  if (!name || /^\d/.test(name)) return null;
  return { from: pos - before.length, to: pos + after.length, name };
}
//: The whole top-level statement the caret is in: its line alone (`function add(a, b) {`) is not code that runs.
docWordAt.statement = ({ doc, selection }, tree = window.CM6.language.syntaxTree(docCmView.state)) => {
  const at = selection.main.head;
  let node = tree.resolveInner(at + /^\s*/.exec(doc.sliceString(at, doc.lineAt(at).to))[0].length, 1);
  while (node.parent?.parent) node = node.parent;
  return node.parent ? node : { from: at, to: at };
};

//: Every use of `name` as a whole word in code, as `{ from, to }`.
function docReferencesOf(CM, state, name) {
  const text = docStr(state.doc);
  if (text.length > DOC_CHECK_MAX_CHARS) return [];
  const tree = CM.language.ensureSyntaxTree(state, state.doc.length, 200) || CM.language.syntaxTree(state);
  const found = [];
  const escaped = name.replace(/\$/g, "\\$");
  const re = new RegExp(`(?<![\\w$])${escaped}(?![\\w$])`, "g");
  let match;
  while ((match = re.exec(text)) !== null) {
    if (DOC_BRACKET_NOT_CODE.test(tree.resolveInner(match.index, 1).name)) continue;
    found.push({ from: match.index, to: match.index + name.length });
  }
  return found;
}

//: The node names that define a name, by grammar, and the scopes a
//: definition belongs to; a definition in a scope around the caret wins
//: over one elsewhere, the innermost first.
const DOC_DEFINING = /^(VariableDefinition|TypeDefinition|PropertyDefinition|PrivatePropertyDefinition)$/;

const DOC_SCOPES = /^(Script|Block|ClassBody|FunctionDeclaration|FunctionExpression|ArrowFunction|MethodDeclaration|FunctionDefinition|ClassDefinition|Body)$/;

//: Whether the Python name at `node` is being defined: a def's or a class's
//: name, a parameter, an assignment's target, a for loop's variable, an
//: import.
function docPythonDefines(node) {
  const parent = node.parent;
  if (!parent) return false;
  if (/^(FunctionDefinition|ClassDefinition)$/.test(parent.name)) return parent.getChild("VariableName")?.from === node.from;
  if (parent.name === "ParamList" || parent.name === "ImportStatement" || parent.name === "ForStatement") return true;
  if (parent.name === "AssignStatement") return parent.firstChild?.from === node.from;
  return false;
}

//: The definitions of `name`, as `{ from, to, scope }`; the scope is the
//: range the definition is visible in, for choosing among several.
function docDefinitionsOf(CM, state, name, ext) {
  const refs = docReferencesOf(CM, state, name);
  const tree = CM.language.syntaxTree(state);
  const defs = [];
  if (["js", "ts", "py"].includes(ext)) {
    for (const ref of refs) {
      const node = tree.resolveInner(ref.from, 1);
      const defining = ext === "py" ? node.name === "VariableName" && docPythonDefines(node) : DOC_DEFINING.test(node.name);
      if (!defining) continue;
      let scope = node.parent;
      //: A function's own name belongs to the scope around the function, its
      //: parameters to the function.
      if (scope && /^(FunctionDeclaration|ClassDeclaration|FunctionDefinition|ClassDefinition)$/.test(scope.name)) scope = scope.parent;
      while (scope && !DOC_SCOPES.test(scope.name)) scope = scope.parent;
      defs.push({ ...ref, scope: scope ? [scope.from, scope.to] : [0, state.doc.length] });
    }
    return defs;
  }
  //: A grammar with no tree to ask: a definition is the name after a word
  //: that defines one, or a C-family type in front of it.
  const keyword = /\b(func|fn|def|class|struct|interface|enum|type|trait|impl|var|let|const|val|fun|function|module|record|typedef|sub|proc)\s+[*&]?$/;
  const cType = /\b(int|void|char|float|double|bool|long|short|auto|unsigned|static|String|string|[A-Z][\w<>[\],]*)\s+[*&]?$/;
  for (const ref of refs) {
    const line = state.doc.lineAt(ref.from);
    const before = line.text.slice(0, ref.from - line.from);
    if (keyword.test(before) || cType.test(before)) defs.push({ ...ref, scope: [0, state.doc.length] });
  }
  return defs;
}

//: The definition F12 should go to from `pos`: among those whose scope holds
//: the caret, the innermost, and the nearest before the caret within it;
//: else the first there is.
function docPickDefinition(defs, pos) {
  const visible = defs.filter((d) => d.scope[0] <= pos && pos <= d.scope[1]);
  const pool = visible.length ? visible : defs;
  if (!pool.length) return null;
  const width = (d) => d.scope[1] - d.scope[0];
  const inner = Math.min(...pool.map(width));
  const inScope = pool.filter((d) => width(d) === inner);
  const before = inScope.filter((d) => d.from <= pos);
  return before.length ? before[before.length - 1] : inScope[0];
}

function docGoToDefinition() {
  const CM = window.CM6;
  const view = docCmView;
  if (!CM || !view) return false;
  const pos = view.state.selection.main.head;
  const word = docWordAt(view.state, pos);
  if (!word) return false;
  const def = docPickDefinition(docDefinitionsOf(CM, view.state, word.name, docFileType().ext), pos);
  if (!def) {
    toast(`No definition of ${word.name} in this file.`);
    return true;
  }
  if (def.from <= pos && pos <= def.to) {
    toast(`This is where ${word.name} is defined. Shift+F12 lists its uses.`);
    return true;
  }
  view.dispatch({ selection: { anchor: def.from, head: def.to }, scrollIntoView: true });
  view.focus();
  return true;
}

function docShowReferences() {
  const CM = window.CM6;
  const view = docCmView;
  if (!CM || !view || typeof openMenuAtPoint !== "function") return false;
  const pos = view.state.selection.main.head;
  const word = docWordAt(view.state, pos);
  if (!word) return toast("Put the caret on a name first.", "info"), true;
  const refs = docReferencesOf(CM, view.state, word.name);
  //: One row per line: two uses on a line were two identical rows (L-documents-2129); the row goes to the first.
  const seen = new Set();
  const firsts = refs.filter((ref) => {
    const n = view.state.doc.lineAt(ref.from).number;
    return seen.has(n) ? false : (seen.add(n), true);
  });
  const items = firsts.slice(0, 200).map((ref) => {
    const line = view.state.doc.lineAt(ref.from);
    return {
      label: `ph:arrow-right Line ${line.number}: ${line.text.trim().slice(0, 70)}`,
      title: `Go to this use of ${word.name}`,
      run: () => {
        view.dispatch({ selection: { anchor: ref.from, head: ref.to }, scrollIntoView: true });
        view.focus();
      },
    };
  });
  const at = view.coordsAtPos(pos) || view.contentDOM.getBoundingClientRect();
  openMenuAtPoint(items, `${refs.length} ${refs.length === 1 ? "use" : "uses"} of ${word.name}`, at.left, at.bottom, view.contentDOM);
  return true;
}

//: Ctrl+Shift+F: the app's Find anything, on documents, with the selection
//: (one line of it) or the word at the caret.
function docFindInDocuments(typed = "") {
  const view = docCmView;
  //: What the find panel holds, when it asked (D33); otherwise the selection or the word at the caret.
  let query = typeof typed === "string" ? typed.slice(0, 100) : "";
  if (!query && view) {
    const range = view.state.selection.main;
    if (!range.empty) query = view.state.sliceDoc(range.from, range.to).split("\n")[0].slice(0, 100);
    else query = docWordAt(view.state, range.head)?.name || "";
  }
  openFinder(query, { kind: "document" });
  return true;
}

//: The types that run, and the sandbox page each runs in. The languages
//: themselves (what a run sends) are `RUN_LANGS` in run-core.js, the lazy
//: bundle loaded on the first Run; this table is only what the toolbar and
//: the panel need before it is in.
const DOC_RUN_KINDS = { js: "main", ts: "main", sql: "main", html: "main", css: "main", svg: "main", csv: "main", py: "python" };

//: The types the button shows rather than runs: its word and its title.
docRunSyncAvailability.shown = {
  css: { word: "Preview", title: "Preview this stylesheet on a sample page" },
  svg: { word: "Preview", title: "Preview this drawing" },
  csv: { word: "Preview", title: "Preview this file as a table" },
};

//: Preview live (D6): how long after the last keystroke a preview refreshes.
const DOC_RUN_LIVE_MS = 400;

//: The types whose tests run (D7): the panel's Run tests button.
const DOC_RUN_TESTS = new Set(["js", "ts", "py"]);

//: The last test run's failures, as diagnostics on their lines in the
//: editor (D7), for the document they came from. One object, not a `let`.
const DOC_RUN_TEST_MARKS = { doc: null, marks: [] };

//: What each document's Input box held (D9), for this tab's life.
const DOC_RUN_STDIN = new Map();

//: A run still going after this long is listed in Activity with Stop
//: (DOCUMENTS_PLAN 25 row 9, decision 70), renewed this often.
const DOC_RUN_JOB_AFTER_MS = 2000;

const DOC_RUN_JOB_BEAT_MS = 1000;

const DOC_RUN_SANDBOX_URL = "/documents/run-sandbox";

const DOC_RUN_SANDBOX_PY_URL = "/documents/run-sandbox/python";

//: How long a run or a console line may go before it is stopped. Ten seconds by
//: default; the palette's "Set the run time limit" changes it on this device
//: (L-documents-168, VS Code's per-task timeout), between 2 and 120 seconds.
let DOC_RUN_TIMEOUT_MS = Math.round(prefs.number("docRunTimeoutMs", 10000, { min: 2000, max: 120000 }));

async function docSetRunTimeout() {
  const said = await promptDialog("Run time limit in seconds", String(DOC_RUN_TIMEOUT_MS / 1000), {
    confirmLabel: "Set",
    required: true,
    check: (text) => (Number(text) >= 2 && Number(text) <= 120 ? "" : "The limit is between 2 and 120 seconds."),
  });
  if (!said) return false;
  const seconds = Number(said);
  DOC_RUN_TIMEOUT_MS = Math.round(seconds * 1000);
  prefs.set("docRunTimeoutMs", DOC_RUN_TIMEOUT_MS);
  toast(`A run stops after ${seconds} seconds.`);
  return true;
}

//: Python's first run loads the runtime (a 10 MB WebAssembly compile) before
//: the script starts; the ten seconds start when the script does, and this
//: bounds the load.
const DOC_RUN_START_MS = 60000;

//: Output's rows: the first and the newest halves of this many are kept (`runTrimOutput`).
const DOC_RUN_MAX_ROWS = 500;

//: A true flood, stopped rather than left to run out its time.
function docRunFloodCheck() {
  const DOC_RUN_FLOOD_ROWS = 500000;
  if (docRun.rows >= DOC_RUN_FLOOD_ROWS) docRunStop(`Stopped after ${DOC_RUN_FLOOD_ROWS.toLocaleString("en-US")} lines of output.`);
}

//: Run selection (Shift+Enter) and Run cell (Ctrl+Enter), on the keys notebooks and VS Code use, only where they
//: apply, so Enter still breaks a line with nothing selected or no `# %%` marker in the file (L-documents-284).
function docRunKeys() {
  const cell = /^\s*(?:#|\/\/|--)\s*%%/m;
  return [
    { key: "Shift-Enter", run: () => !docRunnable(docFileType()) || docCmView.state.selection.main.empty ? false : (docRunSelection(), true) },
    { key: "Mod-Enter", run: () => !docRunnable(docFileType()) || !cell.test(docStr(docCmView.state.doc)) ? false : (docRunCell(), true) },
  ];
}

//: Whether a type shows Run: the three that run, and the one that says why not.
function docRunnable(type) {
  return Boolean(DOC_RUN_KINDS[type.ext]);
}

//: Is the Pyodide extra installed? Asked on each Python run (one small
//: request), so an install in Settings counts at the next Run without a
//: reload.
async function docRunPythonReady() {
  if (typeof apiJson !== "function") return false;
  const body = await apiJson("/extras?sizes=false", { silent: true }).catch(() => null);
  return Boolean(body?.extras?.find((e) => e.id === "pyodide")?.installed);
}

//: **The Python page lives for the session** (Brief 101c, the owner
//: 2026-10-07: the runtime reloaded on every document opened, 5.9 to 7.0 s
//: cold). The runtime loads in a worker inside the Python sandbox page, and
//: the page used to be the panel's own frame, so each new document's panel
//: made a new page, a new worker and a new load. Now the page is one hidden
//: frame on the document body, made the first time a Python document opens
//: and kept; panels talk to it and leave it alone. Stop still ends the
//: worker, as it always did, so a stopped run's next start loads again.
const DOC_PY_HOST = { frame: null, warm: false };

function docPyHost() {
  let frame = DOC_PY_HOST.frame;
  if (frame && frame.isConnected) return frame;
  frame = document.createElement("iframe");
  frame.hidden = true;
  frame.setAttribute("aria-hidden", "true");
  frame.setAttribute("sandbox", "allow-scripts");
  frame.setAttribute("allow", "cross-origin-isolated");
  frame.title = "The Python runner";
  frame.dataset.runner = DOC_RUN_SANDBOX_PY_URL;
  frame.mmReady = false;
  frame.src = DOC_RUN_SANDBOX_PY_URL;
  document.body.appendChild(frame);
  DOC_PY_HOST.frame = frame;
  return frame;
}

//: Start loading the runtime before Run is pressed: a Python document is
//: open and the extra is installed. The page ignores it when its worker
//: already holds, or is loading, the runtime.
function docPyWarm() {
  const host = docPyHost();
  if (host.mmReady) host.contentWindow?.postMessage({ type: "warm", mmRun: 0 }, "*");
  else DOC_PY_HOST.warm = true;
}

//: Which frame the panel talks to for this runner: Python's is the shared
//: page above, every other language has the panel's own frame, switched to
//: the page it needs (a switch reloads it and the run waits for `ready`).
function docRunSelectFrame(runner) {
  if (!docRun) return;
  if (runner === DOC_RUN_SANDBOX_PY_URL) {
    docRun.frame = docPyHost();
    return;
  }
  const own = docRun.ownFrame;
  docRun.frame = own;
  if (own.dataset.runner !== runner) {
    own.mmReady = false;
    own.dataset.runner = runner;
    own.src = runner;
  }
}

$("doc-py-chip")?.addEventListener("click", () => revealFeature("extra-row", "pyodide"));

//: Run's state for the open type (25 row 2): a .py document with no Python
//: installed shows Run disabled; the one prompt is the card's notice (L-documents-294).
//: Asked again on every open, so an install counts at the next document.
async function docRunSyncAvailability(type) {
  const run = $("doc-code-run");
  if (!run) return;
  const python = DOC_RUN_KINDS[type.ext] === "python";
  const ready = python ? await docRunPythonReady() : true;
  //: Another document opened while that was asked: its own call decides.
  if (docFileType().ext !== type.ext) return;
  if (python && ready) docPyWarm();
  //: A chip in the status bar, not a 59px banner above the code (L-documents-1545); it opens Settings at the package's row.
  const chip = $("doc-py-chip");
  if (chip) chip.hidden = !(python && !ready);
  //: A stylesheet, a drawing and a table are shown, not run: the button and its title say so (L-documents-166).
  const shown = docRunSyncAvailability.shown[type.ext];
  run.title = ready ? (shown ? `${shown.title} (Ctrl+Shift+Enter)` : "Run in a sandbox (Ctrl+Shift+Enter)") : "Needs the Python package";
  if (!ready) run.setAttribute("aria-description", "Running Python needs the Python package: install it in Settings, Packages");
  else run.removeAttribute("aria-description");
  const word = shown ? shown.word : "Run";
  run.setAttribute("aria-label", word);
  const wordEl = run.querySelector(".toolbar-word");
  if (wordEl) wordEl.textContent = ` ${word}`;
  run.removeAttribute("aria-describedby");
}

// --- Debug (DOCUMENTS_PLAN 23, I2: D2 Python, D3 JavaScript) ---------------
//
//: The session, one object rather than lets: whether a debug run is in
//: flight, the stop on show, the watch list, each document's breakpoints
//: (line and condition, for the tab's life), and the editor parts built once.
const DOC_DEBUG = { on: false, stop: null, said: "", watches: [], breaks: new Map(), parts: null };

function docDebugOn() {
  return Boolean(DOC_DEBUG.on && docRun && docRun.debug);
}

//: The types Debug steps: Python through `bdb` in the Pyodide worker (D2),
//: JavaScript and TypeScript through JS-Interpreter (D3).
const DOC_DEBUG_KINDS = new Set(["js", "ts", "py"]);

//: Why Debug does not start where Run can, in one line.
const DOC_DEBUG_CANNOT = {
  kind: "Debug steps JavaScript, TypeScript and Python files; this one runs with Run.",
  isolation: "Debug needs SharedArrayBuffer, and this window is not cross-origin isolated (a webview without the two headers): Run still works.",
};

//: A stop from the sandbox (D2, D3): the stopped line, its variables, the
//: stack and the watches. The line is lit and brought into view; the caret
//: stays where it was, as VS Code leaves it.
function docDebugStopped(data) {
  if (!docRun || !docRun.debug) return;
  DOC_DEBUG.stop = data;
  const line = Number(data.line) || 0;
  docDebugHere(line, true);
  //: One word in the head: the line and why are the Debug tab's first row.
  docRunSetStatus("Paused", true);
  docRunShowTab("debug");
}

//: A run is about to start: a debug one turns the session on, any other
//: turns it off.
function docDebugBegin(prepared) {
  if (!docRun) return;
  docRun.debug = Boolean(prepared.debug);
  DOC_DEBUG.on = docRun.debug;
  DOC_DEBUG.stop = null;
  DOC_DEBUG.said = "";
  docDebugHere(0);
  if (!docRun.debug) {
    docRunShowTab("output");
    return;
  }
  if (prepared.message?.dom) docRunRow("info", "This script uses the page: Debug runs it against a stand-in document, so nothing is drawn.", null);
  docRunShowTab("debug");
}

//: The session is over: finished, stopped or ended by an error. `quiet`
//: leaves the status to the caller (Stop says its own words).
function docDebugEnded(ended, quiet = false) {
  DOC_DEBUG.on = false;
  DOC_DEBUG.stop = null;
  docDebugHere(0);
  if (!docRun) return;
  docRun.debug = false;
  if (!quiet) docRunSetStatus(ended === "stopped" ? "Stopped." : ended === "error" ? "Stopped by an error." : "Finished.", false);
  docDebugRender();
}

//: The five actions, and `eval` (new watches or breakpoints, answered with
//: a fresh stop). Continue with no session starts one, as F5 does in VS Code.
function docDebugAct(cmd) {
  if (!docRun || !docRun.debug) {
    if (cmd === "continue" && docCmView && DOC_RUN_KINDS[docFileType().ext]) {
      docRunCode({ mode: "debug" });
      return true;
    }
    if (cmd === "stop" && docRun?.running) return docRunStop("Stopped."), true;
    return false;
  }
  const paused = DOC_DEBUG.stop;
  if (cmd === "stop") {
    if (paused) docRunSend({ type: "reply", mmRun: docRun.id, value: { cmd: "stop" } });
    else docRunStop("Stopped.");
    return true;
  }
  if (!paused) return true;
  docRunSend({ type: "reply", mmRun: docRun.id, value: { cmd, breaks: docDebugBreaks(), watches: DOC_DEBUG.watches.slice() } });
  if (cmd === "eval") return true;
  DOC_DEBUG.stop = null;
  docDebugHere(0);
  docRunSetStatus("Debugging", true);
  docRunArmTimeout(docRun.id);
  docDebugRender();
  return true;
}

//: F5, F10, F11, Shift+F11 and Shift+F5 with the focus in the panel (the
//: editor's own keymap has them for the text): a stepping key never reloads
//: the page or toggles full screen while a session is on.
function docDebugKey(event) {
  const keys = { F5: event.shiftKey ? "stop" : "continue", F10: "over", F11: event.shiftKey ? "out" : "in" };
  const cmd = keys[event.key];
  if (!cmd || event.ctrlKey || event.metaKey || event.altKey) return;
  if (!docRun?.debug && cmd !== "continue" && !(cmd === "stop" && docRun?.running)) return;
  event.preventDefault();
  docDebugAct(cmd);
}

//: The open document's breakpoints, `{line, cond}`, from the gutter's field.
function docDebugBreaks() {
  const field = DOC_DEBUG.parts?.field;
  if (!docCmView || !field) return [];
  const state = docCmView.state;
  let marks;
  try {
    marks = state.field(field);
  } catch {
    return [];
  }
  const rows = [];
  marks.between(0, state.doc.length, (from, _to, mark) => {
    rows.push({ line: state.doc.lineAt(from).number, cond: mark.cond || "" });
  });
  return rows;
}

//: A document's breakpoints outlive a reload (OPEN row 1059), as VS Code
//: keeps them in the workspace: kept on this device per document, the
//: DOC_DEBUG_BREAKS_DOCS most recently set, read once into DOC_DEBUG.breaks.
const DOC_DEBUG_BREAKS_KEY = "doc-debug-breakpoints";

const DOC_DEBUG_BREAKS_DOCS = 100;

function docDebugSavedBreaks(id) {
  if (DOC_DEBUG.breaks.has(id)) return DOC_DEBUG.breaks.get(id);
  let rows = [];
  try {
    const saved = prefs.json(DOC_DEBUG_BREAKS_KEY, {})[id];
    if (Array.isArray(saved)) rows = saved.filter((r) => Number.isInteger(r?.line)).map((r) => ({ line: r.line, cond: String(r.cond || "") }));
  } catch { /* storage refused or unreadable: this tab's breakpoints only */ }
  DOC_DEBUG.breaks.set(id, rows);
  return rows;
}

function docDebugKeepBreaks(id, rows) {
  //: Typing calls this on every key; storage is written only on a change.
  const same = JSON.stringify(DOC_DEBUG.breaks.get(id) || []) === JSON.stringify(rows);
  DOC_DEBUG.breaks.set(id, rows);
  if (same) return;
  try {
    const saved = prefs.json(DOC_DEBUG_BREAKS_KEY, {});
    delete saved[id];
    if (rows.length) saved[id] = rows.map((r) => ({ line: r.line, cond: r.cond || "" }));
    const ids = Object.keys(saved);
    for (const old of ids.slice(0, Math.max(0, ids.length - DOC_DEBUG_BREAKS_DOCS))) delete saved[old];
    prefs.set(DOC_DEBUG_BREAKS_KEY, JSON.stringify(saved));
  } catch { /* storage refused: kept for this tab only */ }
}

//: Words a rename may not produce: the reserved words of JavaScript and Python.
docRenameSymbol.reserved = new Set(("break case catch class const continue debugger default delete do else enum export extends false finally for function if import in instanceof let new null return super switch this throw true try typeof var void while with yield await "
  + "def del elif except from global is lambda nonlocal not or pass raise and as assert None True False").split(" "));

//: F2, VS Code's rename symbol: every use of the name at the caret in this file becomes the new name, as one undo step. Same reach as
//: Shift+F12 (the file, not a scope), so the dialog says how many places change before anything does.
async function docRenameSymbol() {
  const CM = window.CM6;
  const view = docCmView;
  if (!CM || !view || typeof promptDialog !== "function") return false;
  const word = docWordAt(view.state, view.state.selection.main.head);
  if (!word) return toast("Put the caret on a name first.", "info"), true;
  //: A member after a dot (`obj.alpha`) is another name unless the caret is on one (L-documents-217).
  const text = docStr(view.state.doc);
  const member = (ref) => text[ref.from - 1] === ".";
  const onMember = text[word.from - 1] === ".";
  const refs = docReferencesOf(CM, view.state, word.name).filter((ref) => member(ref) === onMember);
  if (!refs.length) return false;
  const next = ((await promptDialog(`Rename ${word.name} in ${refs.length} ${refs.length === 1 ? "place" : "places"}`, word.name, { required: true,
    confirmLabel: "Rename",
    check: (name) => (!/^[A-Za-z_$][\w$]*$/.test(name)
      ? "A name starts with a letter, _ or $ and holds only letters, digits, _ and $."
      : docRenameSymbol.reserved.has(name) ? `${name} is a reserved word.` : ""),
  })) || "").trim();
  if (!next || next === word.name) return true;
  view.dispatch({ changes: refs.map((ref) => ({ from: ref.from, to: ref.to, insert: next })), userEvent: "input.rename" });
  view.focus();
  toast(`Renamed ${refs.length} ${refs.length === 1 ? "use" : "uses"} of ${word.name} to ${next}.`);
  return true;
}

//: What a run says before it starts: the runner's own notice, else that Run does not stop at a breakpoint,
//: only Debug does (L-documents-2129), so the dots do not look broken. A property, not a global (the scope ratchet).
docDebugBreaks.notice = function (prepared, type) {
  if (prepared.notice) return prepared.notice;
  const breaks = !prepared.debug && !prepared.tests && DOC_DEBUG_KINDS.has(type.ext) && docDebugBreaks().length;
  return breaks ? "Run does not stop at breakpoints. Press F5 to debug and stop at them." : "";
};
docDebugBreaks.before = (prepared, type, id) => {
  const note = docDebugBreaks.notice(prepared, type);
  if (note) docRunRow("info", note, null);
  return window.docRunData?.give(prepared.message, id);
};

//: The line just said gets the button that goes to the package's row.
function docRunOfferPython(list) {
  const row = list.lastElementChild;
  if (!row || row.querySelector("button")) return;
  row.classList.add("is-offer");
  row.append(smallButton("ph:download-simple Get the Python runner", "Open Settings, Packages at Run Python files", () => revealFeature("extra-row", "pyodide")));
}

//: Run pressed with no Python: the panel says so and offers the package (the
//: owner, 2026-12-22, L-documents-2684; Run was grey, its reason a tooltip).
function docRunPythonMissing() {
  if (!docRun) return;
  const text = "Running Python files needs the Python runner.";
  docRunRow("info", text, null);
  docRunOfferPython(docRun.log);
  docRunSetStatus("", false);
  //: Said on the pane in view: Debug stayed at "Running to the next breakpoint" and Tests empty, this line behind both.
  if (docRun.debug) {
    DOC_DEBUG.said = text;
    docDebugEnded("done", true);
  } else docRunShowTab("output");
}
