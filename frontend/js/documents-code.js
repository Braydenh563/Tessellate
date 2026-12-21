// documents-code.js: the document editor's code side (split out of
// documents.js on 2026-09-24).
//
// What is here: everything that makes a code document behave like a code
// editor rather than a text box. The syntax checks and the lint source
// (DOC-JSON), the completion sources, snippets and the Emmet glue
// (DOC-COMPLETE), hover docs, colour swatches, indent guides and bracket
// colours, the outline's code symbols and sticky scroll, go to definition,
// references and find in documents, the Run panel, and the scanner, the
// formatter and the quick fixes (DOC-CODE). It moved verbatim, one
// contiguous block: no function was renamed and none changed.
//
// What stayed in documents.js, and why: the CodeMirror engine itself
// (`loadCodeMirror`, the theme, the highlighter, the keymap) and
// `docCmExtensions`, which assembles the editor from both files, because
// markdown documents and the note boxes mount the same engine and need none
// of this file.
//
// **Loaded in the Library bundle, before documents.js**, not after it
// (`LAZY_MODULES` in app.js). Measured on the split, with a scope analysis
// of both files: this file's own top-level code reads nothing from
// documents.js (its top level is declarations, tables and constants), while
// documents.js has top-level wiring (`onDomReady` callbacks, the command
// tables, listeners registered while it evaluates) that names functions
// defined here. `ensureModule` runs the bundle's files in order with a
// microtask checkpoint after each, so a microtask documents.js queued would
// run before a file listed after it. Listed first, every name documents.js
// could reach is already defined when documents.js runs, which makes the
// order a guarantee rather than an argument. Nothing outside the bundle
// calls in here before the bundle's promise resolves.

// -----------------------------------------------------------------------------
// Code documents as a code editor: diagnostics and completions (INBOX 392)
// -----------------------------------------------------------------------------
//
// The owner: "the code document types dont act like a code editor with
// errors, suggestions and that needs to be improved." Before this the editor
// mounted no linter and no completion source at all (this file had no use of
// `CM.lint` or `CM.autocomplete`), in a bundle that already carried
// CodeMirror's own linter, lint gutter and completion engine, exported by
// `frontend/vendor/codemirror/entry.js` since it was first built; nothing
// needed rebuilding.
//
// **Where each language is checked, and why there.** The browser checks what
// it has a real parser for and the server checks the rest, never the other
// way round, because a round trip per pause in typing is only worth paying
// where the browser cannot answer:
//
// - JSON: `JSON.parse`, whose error names the offset.
// - JavaScript, TypeScript and CSS: the Lezer tree CodeMirror has already
//   built to colour the file. A node the grammar could not place is an error
//   node, so this costs nothing the highlighter had not already spent. Never
//   `new Function` or `eval`: the CSP forbids both, and running somebody's
//   file to find out whether it parses is not a check, it is execution.
// - Python, TOML, XML and YAML: `POST /documents/check-syntax`, which uses
//   `ast.parse`, `tomllib`, `defusedxml` and PyYAML's composer
//   (`src/tessellate/core/syntaxcheck.py`). Offline, stateless, capped.
//
// Only for code: a markdown document is prose, and its checker is the
// writing panel's. Plain view turns these off with the highlighting, because
// Plain is defined as the editor with nothing interpreting the text.

//: The languages the server checks. A 400 from it (PyYAML not installed, say)
//: takes that language out of this set for the session, so a file is not
//: asked about again on every pause in typing.
const DOC_CHECK_REMOTE = new Set(["py", "toml", "xml", "svg", "yaml"]);


//: For JavaScript, TypeScript and Python, whose packages bring their own
//: snippets and sources: the rows they lack, as language data on their own
//: language, never inside a string or a comment.
let docNativeSnippetCache = null;


//: **The standard library after a dot** (D9, OPEN 1070): `math.` offers
//: math's names, each with its signature and its doc's first line, from a
//: table generated from CPython's `inspect` (scripts/gen_python_completions.py,
//: frontend/vendor/python-stdlib/stdlib.json, 28 KB gzipped, fetched the first time a
//: Python file asks). A module counts when the file imports it, by its name
//: or its `as` name; `from os import path` makes `path.` os.path's.
let docPyStdlibLoad = null;


let docCodeCompletionCache = null;


//: The language-data entry, built once for the same reason as the source.
let docCodeCompletionDataCache = null;


// -----------------------------------------------------------------------------
// Code documents as a code editor, part three: completions, Emmet and the
// ghost text
// -----------------------------------------------------------------------------
//
// The owner, 2026-09-23 (INBOX 394 (c)): "on the document editor code files I
// want ALL THE PREFILL SUGGESTIONS AND POPUP BOXES FOR OPTIONS. like if I do
// just '!' on a document and press enter it does base html code, or for all
// the available css properties for that css feature, or doinf inline
// suggestions."
//
// Three things, each on the editor's own machinery rather than beside it:
//
// - **Emmet**, the abbreviation language VS Code expands (`!`, `ul>li*3`,
//   `a[href]`, `m10`), vendored as its core expander (frontend/vendor/emmet,
//   MIT, loaded the first time an HTML or CSS document opens) and offered as
//   a row in the completion list, so Enter takes it exactly as it takes any
//   other row, and Tab expands it with the list closed.
// - **Each CSS property's own values.** The CSS package completes every
//   property, but a value from one flat list of four hundred keywords;
//   `display: ` should offer `flex` and `grid`, not `dashed`. The values are
//   read out of Emmet's own CSS snippet table (the `display:block|flex|...`
//   rows it expands from), so there is no second table here to fall behind.
// - **Ghost text**: the rest of the chosen row after the caret, in muted ink,
//   taken with Tab. Enter stays the list's key, as it is in VS Code.
//
// The pure half is the region below; `tests/test_code_completion.py` runs it
// in node against the vendored bundle. The wiring after it is measured in
// Chromium by `scratchpad/ui-sweeps/doccomplete.js`.


let docEmmetLoad = null;


//: **Wrap with abbreviation**, VS Code's Emmet command: the selection (or
//: the line, without its indentation) goes inside what an abbreviation
//: makes, `ul>li*` taking one item per line. The abbreviation is asked for
//: in the app's own dialog; the last one is offered again.
let docEmmetLastWrap = "div";


//: The CSS document's list: the package's own properties, pseudo-classes and
//: at-rules, with each property's own values in place of its flat list.
let docCssCompletionCache = null;


let docCssSourcesCache = null;


//: The ghost text: a widget after the caret holding the rest of the chosen
//: row, rebuilt on every update (the list's choice moves with the arrows).
let docGhostPluginCache = null;


//: XML's auto-close and `</` completion, as an input handler: `>` after
//: `<item` writes `></item>` with the caret between, and `/` after `<`
//: finishes the innermost open element's close. HTML and JSX already have
//: both from their grammars (`autoCloseTags`).
let docXmlCloseCache = null;


let docColorPluginCache = null;


//: **Hover docs** (INBOX 402): a CSS property, an HTML element or an HTML
//: attribute under the pointer gets its one line (`docHoverLine`), on the
//: hover card the diagnostics already use. From the tree, so a word in text
//: or in a comment gets nothing.
let docHoverDocsCache = null;


let docBracketColourCache = null;


//: **Sticky scroll** (INBOX 402, VS Code's): while the view is scrolled into
//: a function, a class or a rule, its first line stays pinned at the top of
//: the pane, and the lines of the scopes around it above that, so the reader
//: always knows what they are inside. An overlay laid over the top of the
//: scroller rather than a panel, because a panel would shrink and grow the
//: scroller as scopes are entered and the text would jump under the pointer.
//: Opaque, as anything laid over words is; a click jumps to that line. The
//: symbols are read once per tree, not per scroll event.
let docStickyCache = null;


// --- Go to definition, references, find in documents (INBOX 404) ---------------
//
// Within one file, from the tree: F12 goes to where the name at the caret is
// defined, Shift+F12 lists every place it is used. A name in a string or a
// comment is text, not a use (the bracket colours' own test, so the two
// cannot disagree about what is code). Across documents, Ctrl+Shift+F opens
// the app's own Find anything on documents, with the selection or the word.


//: The fallback find bar's two reach-outs (wiring.js `openGlobalFind`), made on first use, not in the page (the boot
//: element cap). Moved here from wiring.js (L624): only the Documents tab shows them.
openGlobalFind.docsReach = (bar) => {
  let reach = bar.querySelector(".global-find-docs");
  if (!reach) {
    reach = Object.assign(document.createElement("span"), { className: "global-find-docs" });
    const mk = (name, label, title, run) => {
      const b = Object.assign(document.createElement("button"), { type: "button", className: "ghost small", name, textContent: label, title });
      b.addEventListener("click", run);
      return b;
    };
    reach.append(
      mk("all-documents", "All documents", "Find this in every document", () => docFindInDocuments($("global-find-input").value)),
      mk("replace-in-all", "Replace in all", "Replace this in every document", () => openDocReplace({ find: $("global-find-input").value })),
    );
    $("global-find-count").after(reach);
  }
  return reach;
};


// --- Run, and its output (INBOX 404) ------------------------------------------
//
// The owner: "what about code errors, debugging console or smth??" A `.js`
// file runs in a worker and an `.html` file renders in a frame, both inside
// `/documents/run-sandbox`, a page served under its own policy (an opaque
// origin with no network; `api/run_sandbox.py` says why each line is there).
// What comes back is `console.*` and uncaught errors as text, each with the
// line it came from, into a panel under the editor. Stop ends the run; so do
// ten seconds of a top level that never finishes, and five hundred lines of
// output. Nothing is compiled, so TypeScript says what it would need rather
// than pretending.
//
// A `.py` file runs too, once the Pyodide extra is installed (the owner,
// 2026-09-24: "Run Python files: yes, as an opt-in extra"): in the same
// sandbox's Python twin, `/documents/run-sandbox/python`, which may read the
// runtime's own files and nothing else. Until it is installed, Run says so
// and offers the button that installs it.


//: The run in flight and the panel it writes to, or null.
let docRun = null;
let docRunSeq = 0;
let docRunPanelField = null;
let docRunToggle = null;


//: Run the open file: the panel opens (or is reused), the output is
//: cleared, and the text as it is now goes to the sandbox as one request of
//: the run protocol (run-core.js). `options.mode` is "run" or "test";
//: `options.range` runs part of the file (a selection or a cell) with its
//: line numbers kept.
async function docRunCode(options = {}) {
  const CM = window.CM6;
  const type = docFileType();
  if (!docCmView || !CM || !docRunToggle) return false;
  const page = DOC_RUN_KINDS[type.ext];
  if (!docRun) docCmView.dispatch({ effects: docRunToggle.of(true) });
  if (!docRun) return false;
  docRunClear();
  //: A run's output is what a run is for: the panel shows it (and Tests,
  //: once the run turns out to be one).
  if (docRun.tab !== "output") docRunShowTab("output");
  clearTimeout(docRun.timer);
  docRun.dom.classList.remove("is-page");
  if (!page) {
    docRunRow("info", DOC_RUN_CANNOT[type.ext] || "This kind of file does not run here.", null);
    docRunSetStatus("Not run.", false);
    return false;
  }
  const debug = options.mode === "debug";
  //: Debug's one line where it cannot run (D2): another kind of file, or a
  //: Python run in a window without SharedArrayBuffer. Run still works.
  const cannot = !debug ? "" : !DOC_DEBUG_KINDS.has(type.ext) ? DOC_DEBUG_CANNOT.kind : page === "python" && !self.crossOriginIsolated ? DOC_DEBUG_CANNOT.isolation : "";
  if (cannot) {
    docRunShowTab("debug");
    docRunRow("info", cannot, null);
    docDebugEnded("done", true);
    DOC_DEBUG.said = cannot;
    docDebugRender();
    docRunSetStatus("Not run.", false);
    return false;
  }
  const doc = docCmView.state.doc;
  const range = options.range || null;
  //: A file that asks for input (Python `input(`, JavaScript `prompt(`) with the box closed: open it, so the
  //: lines it reads have somewhere to be typed (the run still goes ahead).
  if (docRunReads() && docRun.stdinWrap.classList.contains("hidden") && new RegExp(`\\b${docRunReads().replace("()", "")}\\s*\\(`).test(doc.toString())) {
    docRun.stdinWrap.classList.remove("hidden");
    docRun.stdinButton.setAttribute("aria-expanded", "true");
  }
  let source = range ? doc.sliceString(range.from, range.to) : doc.toString();
  if (range && options.dedent) {
    const lines = source.split("\n");
    const indents = lines.filter((l) => l.trim()).map((l) => /^[ \t]*/.exec(l)[0].length);
    const cut = indents.length ? Math.min(...indents) : 0;
    if (cut) source = lines.map((l) => l.slice(Math.min(cut, /^[ \t]*/.exec(l)[0].length))).join("\n");
  }
  const request = {
    ext: type.ext,
    source,
    lineOffset: range ? doc.lineAt(range.from).number - 1 : 0,
    path: currentDoc?.title || "",
    stdin: docRun.stdin?.value || "",
  };
  if (type.ext === "sql") {
    try {
      request.tables = await docSqlCsvTables(source);
      for (const t of request.tables) {
        if (t.cut) docRunRow("info", `${t.name}: only the first ${DOC_SQL_CSV_ROWS.toLocaleString("en")} rows were loaded.`, null);
      }
    } catch {
      request.tables = [];
    }
  }
  const id = ++docRunSeq;
  docRun.id = id;
  docRunSetStatus("Preparing", true);
  let prepared;
  try {
    if (!(await ensureModule("run"))) throw new Error("The runner did not load. Check the connection to the app and run again.");
    prepared = await runPrepare(request, options.mode || "run");
  } catch (error) {
    if (!docRun || docRun.id !== id) return false;
    docRunRow("error", String(error?.message || error), Number.isInteger(error?.line) ? error.line + request.lineOffset : null);
    docRunSetStatus("Not run.", false);
    return false;
  }
  //: Another Run, a Stop or a closed panel while that was loading: this run
  //: is not the current one any more.
  if (!docRun || docRun.id !== id) return false;
  docRun.dom.classList.toggle("is-page", prepared.shows && !prepared.debug);
  docRun.preview = prepared.preview && !prepared.debug;
  docRun.tests = prepared.tests;
  docDebugBegin(prepared);
  if (prepared.tests) {
    DOC_RUN_TEST_MARKS.doc = currentDoc?.id ?? null;
    DOC_RUN_TEST_MARKS.marks = [];
    docRun.testsLog.replaceChildren();
    //: Debug keeps its own pane in front; the Tests tab fills behind it.
    if (!prepared.debug) docRunShowTab("tests");
  }
  docRun.options = { mode: options.mode, range: options.range };
  docRun.live.classList.toggle("hidden", !prepared.preview);
  if (prepared.notice) docRunRow("info", prepared.notice, null);
  if (prepared.page === "python") {
    docRunSetStatus("Checking for Python", true);
    const ready = await docRunPythonReady();
    if (!docRun || docRun.id !== id) return false;
    if (!ready) {
      docRunPythonMissing();
      return false;
    }
  }
  //: One frame, two pages: Python's for .py, the other for the rest. A
  //: switch reloads the frame, and the run waits for its `ready`.
  const runner = prepared.page === "python" ? DOC_RUN_SANDBOX_PY_URL : DOC_RUN_SANDBOX_URL;
  docRunSelectFrame(runner);
  docRunSetStatus(prepared.page === "python" ? "Starting Python" : prepared.debug ? "Debugging" : "Running", true);
  docRunSend({ ...prepared.message, ...(prepared.debug ? { breaks: docDebugBreaks(), watches: DOC_DEBUG.watches.slice() } : {}), type: "run", mmRun: id });
  docRunJobArm(id);
  if (prepared.page === "python") {
    docRun.timer = setTimeout(() => {
      if (docRun && docRun.id === id && docRun.running) {
        docRunStop("Stopped: Python did not start within a minute.");
      }
    }, DOC_RUN_START_MS);
  } else {
    docRunArmTimeout(id);
  }
  return true;
}

//: Run the selected lines (D9), or the caret's line: whole lines, their
//: shared indent taken off so a block's body runs on its own, its line
//: numbers the document's (the protocol's `lineOffset`).
function docRunSelection() {
  if (!docCmView || !DOC_RUN_KINDS[docFileType().ext]) return false;
  const { doc, selection } = docCmView.state;
  const from = doc.lineAt(selection.main.from);
  const to = doc.lineAt(selection.main.to);
  return docRunCode({ range: { from: from.from, to: to.to }, dedent: true });
}

//: The cell at the caret (D9): from the `# %%` (or `// %%`, `-- %%`) line
//: at or above it to the line before the next one. With no markers, the
//: whole file.
function docRunCell() {
  if (!docCmView || !DOC_RUN_KINDS[docFileType().ext]) return false;
  const { doc, selection } = docCmView.state;
  const marker = /^\s*(?:#|\/\/|--)\s*%%/;
  const here = doc.lineAt(selection.main.head).number;
  let start = 1;
  for (let n = here; n >= 1; n -= 1) {
    if (marker.test(doc.line(n).text)) {
      start = n;
      break;
    }
  }
  let end = doc.lines;
  for (let n = Math.max(here, start) + 1; n <= doc.lines; n += 1) {
    if (marker.test(doc.line(n).text)) {
      end = n - 1;
      break;
    }
  }
  return docRunCode({ range: { from: doc.line(start).from, to: doc.line(end).to } });
}

//: The sandbox's messages. Only from the panel's own frame, only for the run
//: in flight; everything in them is treated as text.
//: The shared Python page says `ready` whether or not a panel is open: it
//: loads when a Python document does, before any panel exists, so this does
//: not wait for one (the listener below only hears the panel's own frame).
window.addEventListener("message", (event) => {
  const host = DOC_PY_HOST.frame;
  if (!host || event.source !== host.contentWindow) return;
  const data = event.data && typeof event.data === "object" ? event.data : {};
  if (data.t !== "ready" || data.mmRun !== 0 || data.runner !== "python") return;
  host.mmReady = true;
  if (DOC_PY_HOST.warm) {
    DOC_PY_HOST.warm = false;
    host.contentWindow.postMessage({ type: "warm", mmRun: 0 }, "*");
  }
});

//: What each message a run's worker posts does (L-documents-232), keyed by its `t`; the listener below
//: calls `messages[data.t](data)` for a message that is the run's own. `ready` and the console's answers are handled
//: before this, and `idle` comes from the page runner. A word not here is dropped.
docRunCode.messages = {
  //: Python's runner says when its runtime is loading and when the script
  //: itself begins; the ten seconds start then.
  status(data) {
    if (docRun.running) docRunSetStatus(String(data.text || "Running"), true);
  },
  started() {
    if (docRun.running) docRunSetStatus(docRun.debug ? "Debugging" : "Running", true);
    docRunArmTimeout(docRun.id);
  },

  //: input() past the Input box's lines, asked mid-run (Brief 70): the
  //: worker waits on D2's buffer for the answer, so the ten seconds wait too.
  //: Only the Python runner asks (L-documents-156): an HTML preview can post the same words, and its text would be drawn as the app's own prompt.
  input(data) {
    if (docRun.frame.dataset.runner === DOC_RUN_SANDBOX_PY_URL) docRunAsk(String(data.prompt || ""));
  },

  //: A debugger stop (D2, D3): the Debug tab shows it; the ten seconds wait.
  stop(data) { clearTimeout(docRun.timer); docDebugStopped(data); },

  //: INBOX 736: a script is over when its top level is and no timer of its own is pending (the worker says `idle` then); a page stays live.
  done(data) {
    //: A script that left a timer running is still running: its ten seconds go on (L-documents-157).
    const waiting = data.pending > 0 && !docRun.debug && !docRun.tests && !docRun.dom.classList.contains("is-page") && !["css", "svg"].includes(docFileType().ext);
    if (!waiting) clearTimeout(docRun.timer);
    if (docRun.debug) {
      docDebugEnded(String(data.ended || "done"));
      return;
    }
    if (!docRun.running) return;
    if (docRun.tests) {
      //: The harness's totals are the run's end; `done` comes after them.
      docRunSetStatus(docRun.status.textContent, false);
      return;
    }
    //: A stylesheet or an SVG is a still picture: nothing left to stop.
    if (["css", "svg"].includes(docFileType().ext)) docRunSetStatus("Preview shown.", false);
    else if (docRun.dom.classList.contains("is-page")) docRunSetStatus("Page loaded.", true);
    else if (data.pending > 0) docRunSetStatus("Waiting on timers", true);
    else docRunSetStatus("Finished.", false);
  },

  idle() {
    clearTimeout(docRun.timer);
    if (docRun.running) docRunSetStatus("Finished.", false);
  },
  test(data) {
    docRunTestRow(String(data.name || "test"), String(data.state || "fail"), Number(data.ms) || 0, String(data.text || ""), Number(data.line) || null);
  },

  "tests-done"(data) { docRunTestsDone(data); },

  table(data) {
    docRunTable(Array.isArray(data.columns) ? data.columns : [], Array.isArray(data.rows) ? data.rows : [], Number(data.more) || 0, Number(data.line) || null);
    if (docRun.rows >= DOC_RUN_MAX_ROWS) docRunStop(`Stopped after ${DOC_RUN_MAX_ROWS} lines of output.`);
  },

  log(data) {
    docRunRow(String(data.level || "log"), String(data.text ?? ""), Number(data.line) || null);
    //: An uncaught error ends a script's top level as surely as its last line
    //: does: the run is over, not still going for the timeout to find.
    //: A still preview (a stylesheet, an SVG) that fails to read is over too.
    if (data.uncaught && docRun.running && (!docRun.dom.classList.contains("is-page") || ["css", "svg"].includes(docFileType().ext))) {
      clearTimeout(docRun.timer);
      docRunSetStatus("Stopped by an error.", false);
    }
    if (docRun.rows >= DOC_RUN_MAX_ROWS) docRunStop(`Stopped after ${DOC_RUN_MAX_ROWS} lines of output.`);
  },
};

window.addEventListener("message", (event) => {
  if (!docRun || event.source !== docRun.frame.contentWindow) return;
  const data = event.data && typeof event.data === "object" ? event.data : {};
  if (data.t === "ready" && data.mmRun === 0) {
    //: Only the runner the frame is on now: a .py panel loaded the JavaScript runner first, and its late `ready` released
    //: the run into a page on its way out (measured in Chromium). The Python page says which it is; the JavaScript one says nothing.
    const wanted = docRun.frame.dataset.runner === DOC_RUN_SANDBOX_PY_URL ? "python" : undefined;
    if (data.runner !== wanted) return;
    docRun.frame.mmReady = true;
    if (docRun.pending) {
      const message = docRun.pending;
      docRun.pending = null;
      docRunSend(message);
    }
    return;
  }
  //: The console's answers (D8), tagged by the sandbox with the line's number.
  if (typeof data.mmEval === "number" && data.mmEval > 0) {
    docConsoleMessage(data);
    return;
  }
  if (data.mmRun !== docRun.id) return;
  //: One handler for each `t` a worker posts (`docRunCode.messages`); any other word is dropped.
  const handlers = docRunCode.messages;
  if (Object.hasOwn(handlers, data.t)) handlers[data.t](data);
});

//: Go to a symbol, from the palette: the file's symbols in the menu at the
//: caret, VS Code's Ctrl+Shift+O list, on Ctrl+Alt+O too. Outside the editor
//: the registry gives Ctrl+Shift+O to starting a new chat.
function docOpenSymbols() {
  const CM = window.CM6;
  const view = docCmView;
  if (!CM || !view || typeof openMenuAtPoint !== "function") return false;
  const symbols = docCodeSymbols(CM, view.state, docFileType().ext);
  const items = symbols.length
    ? symbols.slice(0, 200).map((s) => ({
      label: `${s.text.startsWith("class ") ? "ph:cube" : /\(\)$/.test(s.text) ? "ph:function" : "ph:hash"} ${s.text}`,
      title: `Line ${s.line + 1}`,
      run: () => jumpToDocLine(s.line),
    }))
    : [{ label: "ph:info No symbols in this file", disabled: true, run: () => {} }];
  const at = view.coordsAtPos(view.state.selection.main.head) || view.contentDOM.getBoundingClientRect();
  openMenuAtPoint(items, "Symbols in this file", at.left, at.bottom);
  return true;
}

//: XML's Emmet source, as language data for the stream mode: one stable
//: array, for the identity reason above.
let docEmmetXmlData = null;

function docCompletionExtras(CM, type) {
  if (DOC_EMMET_SYNTAX[type.ext]) docLoadEmmet();
  //: Indented Sass and Stylus are plain text here, so their Emmet source rides as language data, one stable array each.
  const sheet = DOC_EMMET_SYNTAX[type.ext] === "sass" || DOC_EMMET_SYNTAX[type.ext] === "stylus" ? DOC_EMMET_SYNTAX[type.ext] : null;
  if (sheet && !docEmmetSourceCache[`data-${sheet}`]) docEmmetSourceCache[`data-${sheet}`] = [{ autocomplete: docEmmetSource(CM, sheet) }];
  if (!docEmmetXmlData) docEmmetXmlData = [{ autocomplete: docEmmetSource(CM, "xml") }];
  //: Words that start with what is typed, not every name that holds its letters in order (`tot` offered TimeoutError).
  const config = { activateOnTyping: true, maxRenderedOptions: 60, filterStrict: true };
  if (type.ext === "css") config.override = docCssSources(CM);
  return [
    //: Before `autocompletion`: the list's own Enter is Prec.highest too, and the earlier extension answers first.
    docCompleteEnterKeys(CM),
    CM.autocomplete.autocompletion(config),
    type.ext === "html" ? CM.html.htmlLanguage.data.of({ autocomplete: docEmmetSource(CM, "html") }) : [],
    //: The JSX dialect shares JavaScript's language data, so this reaches a
    //: `.js` file; the source itself answers only inside JSX.
    type.ext === "js" ? CM.javascript.javascriptLanguage.data.of({ autocomplete: docEmmetSource(CM, "jsx") }) : [],
    type.ext === "xml" ? CM.state.EditorState.languageData.of(() => docEmmetXmlData) : [],
    sheet ? CM.state.EditorState.languageData.of(() => docEmmetSourceCache[`data-${sheet}`]) : [],
    type.ext === "xml" ? docXmlAutoClose(CM) : [],
    ["css", "html"].includes(type.ext) ? docColorSwatches(CM) : [],
    ["css", "html", "py"].includes(type.ext) ? docHoverDocs(CM) : [],
    docIndentGuides(CM, type.indent || "  "),
    DOC_SYMBOL_EXTS.has(type.ext) ? docStickyScroll(CM) : [],
    docNativeSnippets(CM, type.ext),
    //: Every code file has the panel (Problems, Console); Run says itself
    //: when a kind does not run.
    docRunExtension(CM),
    DOC_DEBUG_KINDS.has(type.ext) ? docDebugExtension(CM) : [],
    docBracketColours(CM),
    docMeasureNextFrame.plugin(CM),
    ["html", "xml", "js"].includes(type.ext) ? docTagLink(CM, DOC_EMMET_SYNTAX[type.ext]) : [],
    docGhostPlugin(CM),
    //: documents-ide.js: the minimap, the merge view, Ctrl+Shift+M.
    typeof docIdeExtensions === "function" ? docIdeExtensions(CM, type) : [],
    CM.state.Prec.highest(CM.view.keymap.of([{ key: "Tab", run: (view) => docCompleteTab(view, CM) }])),
  ];
}

// -----------------------------------------------------------------------------
// Code documents as a code editor, part two: pairs, indentation, formatting
// and quick fixes
// -----------------------------------------------------------------------------
//
// The owner, 2026-09-23: "on the code document types as well, can you add
// the things like with vs code how if I write a \" it automatically does \"\"
// and puts my cursor position in between them ... if Im writing in a c
// language or java or smth where I write var_name { and it automatically
// does {} and then if I press enter it automatically indents and code
// structures them?? also a button to automatically format the whole
// document, ot just a selection ... also recommended fixes to apply like the
// other autocorrect feature."
//
// The pure half first: everything here is string work with no editor in
// it, so `tests/test_code_editing.py` runs it in node and holds every
// indent, every format and every fix to the exact text it must produce.

// DOC-CODE-BEGIN (tests/test_code_editing.py runs this region in node)
//: **What the editor has to know about a language to leave its strings and
//: comments alone**, per file type. Not a grammar: the four things a
//: bracket, an indent or a trailing space depends on, which are where a
//: comment starts, where a string starts and ends, whether a string may run
//: onto the next line, and the handful of oddities (a C++ raw string, a
//: Rust lifetime, a JavaScript regex) that would otherwise be read as an
//: unclosed quote or an unmatched bracket. The Lezer grammars in the bundle
//: know more than this for five languages; the other seventeen have a
//: highlighter that colours a line at a time and cannot answer "which `{`
//: does this `}` close", so this is the one answer all of them share.
//:
//: Each quote is `[open, close, multi, escape, doubled]`: `multi` is whether
//: the string may cross a line break, `escape` whether a backslash escapes
//: the next character, `doubled` whether writing the quote twice is how the
//: language escapes it (SQL's `'it''s'`). Longer openers come first, so a
//: `"""` is never read as three empty strings.
function docCodeProfile(ext) {
  const q = (open, close, multi, escape = true, doubled = false) => ({ open, close, multi, escape, doubled });
  const dq = q('"', '"', false);
  const sq = q("'", "'", false);
  const slash = { line: ["//"], block: ["/*", "*/"] };
  const cLike = { ...slash, quotes: [dq, sq], stmt: true, caseStyle: "indent" };
  switch (ext) {
    case "c": return { ...cLike, preproc: true };
    case "cpp": return { ...cLike, preproc: true, rawCpp: true, digitSep: true };
    case "cs": return { ...cLike, quotes: [q('"""', '"""', true, false), dq, sq], verbatimCs: true };
    case "java": return { ...cLike, quotes: [q('"""', '"""', true), dq, sq] };
    case "kt": return { ...cLike, nest: true, quotes: [q('"""', '"""', true, false), dq, sq], caseStyle: null };
    case "go": return { ...cLike, quotes: [dq, sq, q("`", "`", true, false)], caseStyle: "flush" };
    case "rs": return { ...cLike, nest: true, quotes: [q('"', '"', true)], rustChars: true, rustRaw: true, caseStyle: null };
    case "swift": return { ...cLike, nest: true, quotes: [q('"""', '"""', true), dq], caseStyle: "flush" };
    case "php":
      return { ...cLike, line: ["//", "#"], quotes: [q('"', '"', true), q("'", "'", true)], phpTags: true,
        heredoc: /^<<<[ \t]*(['"]?)([A-Za-z_]\w*)\1/ };
    case "js":
    case "ts":
      return { ...cLike, quotes: [dq, sq, q("`", "`", true)], template: true, regex: true };
    case "css": return { line: [], block: ["/*", "*/"], quotes: [dq, sq] };
    case "json": return { line: [], block: null, quotes: [dq] };
    case "r": return { line: ["#"], block: null, quotes: [q('"', '"', true), q("'", "'", true), q("`", "`", true)], stmt: true };
    case "sql":
      return { line: ["--"], block: ["/*", "*/"],
        quotes: [q("'", "'", true, false, true), q('"', '"', true, false, true), q("`", "`", true, false, true)] };
    case "bash":
      return { line: ["#"], hashAtWord: true, block: null, heredoc: /^<<-?[ \t]*(['"]?)([A-Za-z_]\w*)\1/,
        quotes: [q('"', '"', true), q("'", "'", true, false), q("`", "`", true)] };
    case "toml":
      return { line: ["#"], block: null,
        quotes: [q('"""', '"""', true), q("'''", "'''", true, false), dq, q("'", "'", false, false)] };
    case "ini": return { line: [";", "#"], block: null, quotes: [] };
    case "py":
      return { line: ["#"], block: null,
        quotes: [q('"""', '"""', true), q("'''", "'''", true), dq, sq] };
    case "rb":
      return { line: ["#"], block: null, heredoc: /^<<[-~]?(['"]?)([A-Z_]\w*)\1/,
        quotes: [q('"', '"', true), q("'", "'", true), q("`", "`", true)] };
    //: No quotes for YAML: a quote only opens a string at the start of a
    //: value there, so `note: don't` is an apostrophe, and reading it as a
    //: string that never closes would refuse to tidy a valid file. What YAML
    //: does have that matters here is the block scalar, handled by the
    //: formatter itself.
    case "yaml": return { line: ["#"], hashAtWord: true, block: null, quotes: [] };
    default: return null;
  }
}

const DOC_CODE_OPEN = { "(": ")", "[": "]", "{": "}" };
const DOC_CODE_CLOSE = { ")": "(", "]": "[", "}": "{" };

//: **One pass over the text: where every string and comment is, which
//: bracket each closer closes, and how deep every line sits.** Everything
//: this section does (the indent on Enter, the formatter, the bracket
//: diagnostics and their fixes) reads this one answer, so the three cannot
//: disagree about whether a `{` inside a string counts.
//:
//: Each line comes back with:
//:
//: - `startsIn`: `null` when it starts in code, else `"string"`,
//:   `"comment"`, `"preproc"` (the continuation of a C `#define`) or
//:   `"outside"` (HTML around a PHP block). Such a line is never re-indented,
//:   because its leading spaces are part of something else.
//: - `endsIn`: the same question asked at its end, which is what decides
//:   whether its trailing spaces are content.
//: - `level`: how many indent units deep it belongs, or `null` when
//:   `startsIn` says it is not code's to move.
//: - `code`: the line with every comment removed and every string reduced
//:   to its quotes, which is what the rules below match against.
//:
//: And `problems`: an unmatched or wrong closer, an opener never closed, a
//: string or a comment that never ends, each with its offset.
//:
//: **How deep a line is.** A frame's lines sit one unit in from the line
//: that opened it, however many brackets that line opened (`foo(bar, {`
//: indents its body once, not twice), and a line that starts by closing
//: frames sits where the line that opened the last of them sat. That is the
//: rule every editor's "increase indent after an opener" pattern
//: approximates, stated structurally, so it gives the same answer for a
//: line typed now and for the same line reformatted later. Three further
//: rules for statement languages: a `case` label and its body (indented
//: under a C, Java or JavaScript `switch`, flush under Go's and Swift's, as
//: their own formatters put them); the one statement under a brace-less
//: `if`, `for`, `while` or `else`; and a line that continues an expression
//: (the previous line ended on an operator, or this one starts with `.`,
//: `?`, `:`, `&&` or `||`), each one unit further in.
function docCodeScan(text, ext) {
  const profile = docCodeProfile(ext);
  const problems = [];
  if (!profile) return { lines: text.split("\n").map(() => ({ level: null })), problems, profile };
  const kit = docCodeScan.kit;
  const st = kit.start(text, profile, problems);
  while (st.i < st.n) {
    const ch = text[st.i];
    if (ch === "\n") kit.newline(st);
    else kit[st.mode](st, ch);
  }
  return kit.finish(st);
}

//: The scanner's steps (L-documents-232), one for each thing the scanner can be inside, each taking the state `st`
//: that `start` makes and moving `st.i` on by at least one character. They hang on the function, not in the shared
//: scope, so splitting the scan added no global name. `this` is the kit: a step is called as `kit[mode](st, ch)`.
docCodeScan.kit = {
  //: `mode` is what the scanner is inside: code, a string (`quote` says
  //: which), a block comment, a preprocessor line, or HTML outside `<?php`.
  //: `lastSig` and `lastWord` are the last significant code character and
  //: word, across lines, which is what tells a regex from a division in
  //: JavaScript.
  start(text, profile, problems) {
    const st = {
      text, n: text.length, profile, lines: [], problems, stack: [],
      mode: profile.phpTags ? "outside" : "code",
      quote: null, quoteAt: 0, commentAt: 0, commentDepth: 0, rawClose: "", heredoc: null,
      lastSig: "", lastWord: "", prevCode: null, i: 0, lineNo: 0, commentOpenLine: null, line: null,
      labelRe: profile.caseStyle === "flush"
        ? /^(case\b[^\n]*|default\s*):\s*(\/\/.*)?$/
        : /^(case\b|default\s*:)/,
      bracelessRe: /^(\}\s*)?(else\s+)?(if|for|foreach|while)\b.*\)$|^(\}\s*)?else$|^do$/,
      endOpRe: /(?:[*/%=&|^?]|(?<!\+)\+|(?<!-)-)$/,
      startOpRe: /^(\.(?!\.)|\?|:(?!:)|&&|\|\|)/,
    };
    st.line = this.newLine(st, 0);
    return st;
  },

  newLine(st, from) {
    const startsIn = st.mode === "code" ? null : st.mode;
    const line = {
      from, to: from, startsIn, endsIn: null, level: null, code: "",
      commentOpenLine: startsIn === "comment" ? st.commentOpenLine : null,
      preproc: startsIn === "preproc",
      pending: startsIn === null,
      lastPopped: null,
    };
    st.lines.push(line);
    return line;
  },

  top(st) { return st.stack[st.stack.length - 1] || null; },

  //: The level of the line in hand, decided at its first character that is
  //: not a leading closer: that is the first moment all of the above is
  //: known.
  settle(st, at) {
    const { line, text, profile } = st;
    if (!line.pending) return;
    line.pending = false;
    const rest = text.slice(at, text.indexOf("\n", at) === -1 ? st.n : text.indexOf("\n", at));
    const t = this.top(st);
    if (line.lastPopped) {
      line.level = line.lastPopped.lineLevel;
      return;
    }
    let level = t ? t.inner : 0;
    if (profile.stmt) {
      const inBraces = !t || t.ch === "{";
      if (t && t.ch === "{" && profile.caseStyle && st.labelRe.test(rest)) {
        t.inCase = true;
        level += profile.caseStyle === "flush" ? -1 : 0;
      } else if (t && t.inCase) {
        level += profile.caseStyle === "flush" ? 0 : 1;
      }
      const sameFrame = st.prevCode && st.prevCode.frame === t;
      const prev = sameFrame ? st.prevCode.code.trim() : "";
      if (sameFrame && inBraces && st.bracelessRe.test(prev) && !rest.startsWith("{")) level += 1;
      else if (sameFrame && inBraces && st.endOpRe.test(prev)) level += 1;
      else if (st.startOpRe.test(rest)) level += 1;
    }
    line.level = Math.max(0, level);
  },

  push(st, ch, at, extra = {}) {
    const t = this.top(st);
    const level = st.line.level === null ? (t ? t.inner : 0) : st.line.level;
    st.stack.push({ ch, at, line: st.lineNo, lineLevel: level, inner: level + 1, inCase: false, ...extra });
  },

  close(st, ch, at) {
    const { stack } = st;
    const want = DOC_CODE_CLOSE[ch];
    let k = stack.length - 1;
    while (k >= 0 && stack[k].ch !== want) k -= 1;
    if (k < 0 || (k < stack.length - 1 && stack.length - 1 - k > 3)) {
      const t = this.top(st);
      st.problems.push({ kind: "stray", at, ch, expect: t ? DOC_CODE_OPEN[t.ch] : null, line: st.lineNo });
      return null;
    }
    while (stack.length - 1 > k) {
      const lost = stack.pop();
      st.problems.push({ kind: "unclosed", at: lost.at, ch: lost.ch, line: lost.line, before: at });
    }
    return stack.pop();
  },

  //: A line break: it ends a string that cannot span lines, a `//` comment and a `#define` that does not continue.
  newline(st) {
    const { text, i } = st;
    if (st.mode === "string" && !st.quote.multi) {
      st.problems.push({ kind: "string", at: st.quoteAt, ch: st.quote.open, line: st.lineNo });
      st.mode = "code";
    }
    if (st.mode === "preproc" && text[i - 1] !== "\\" && !(text[i - 1] === "\r" && text[i - 2] === "\\")) st.mode = "code";
    if (st.mode === "line") st.mode = "code";
    //: A heredoc's body starts on the line after its `<<EOF`, and is a
    //: string until a line that is just the word.
    if (st.heredoc && st.mode === "code") {
      st.mode = "string";
      st.quote = { open: "<<", close: "\n", multi: true, escape: false, heredoc: st.heredoc };
      st.quoteAt = i;
      st.heredoc = null;
    }
    const { line } = st;
    line.to = i;
    line.endsIn = st.mode === "code" ? null : st.mode;
    if (line.pending) {
      //: A blank line, or one that was nothing but closers.
      this.settle(st, i);
      line.blank = true;
    }
    if (line.code.trim() && !line.preproc) st.prevCode = { code: line.code, frame: this.top(st) };
    st.i += 1;
    st.lineNo += 1;
    st.line = this.newLine(st, st.i);
  },

  outside(st) {
    const has = (s) => st.text.startsWith(s, st.i);
    if (has("<?")) {
      st.mode = "code";
      st.i += has("<?php") ? 5 : has("<?=") ? 3 : 2;
      st.line.pending = false;
      return;
    }
    st.i += 1;
  },

  line(st) { st.i += 1; },

  preproc(st) { st.i += 1; },

  comment(st) {
    const { profile, i } = st;
    if (profile.nest && st.text.startsWith(profile.block[0], i)) {
      st.commentDepth += 1;
      st.i += profile.block[0].length;
      return;
    }
    if (st.text.startsWith(profile.block[1], i)) {
      st.i += profile.block[1].length;
      st.commentDepth -= 1;
      if (st.commentDepth <= 0) st.mode = "code";
      return;
    }
    st.i += 1;
  },

  string(st, ch) {
    const { text, quote } = st;
    const i = st.i;
    if (quote.heredoc) {
      let end = text.indexOf("\n", i);
      if (end === -1) end = st.n;
      const body = text.slice(i, end);
      const word = body.indexOf(quote.heredoc);
      if (i === st.line.from && word !== -1 && body.trim().replace(/[;,)]+$/, "") === quote.heredoc) {
        st.mode = "code";
        st.i += word + quote.heredoc.length;
        st.lastSig = "0";
        return;
      }
      st.i = end;
      return;
    }
    if (st.rawClose) {
      if (text.startsWith(st.rawClose, i)) {
        st.i += st.rawClose.length;
        st.rawClose = "";
        st.mode = "code";
        st.line.code += '"';
        st.lastSig = "0";
        return;
      }
      st.i += 1;
      return;
    }
    if (quote.escape && ch === "\\") {
      st.i += 2;
      return;
    }
    if (quote.template && ch === "$" && text[i + 1] === "{") {
      this.push(st, "{", i, { template: quote });
      st.mode = "code";
      st.i += 2;
      st.lastSig = "{";
      return;
    }
    if (text.startsWith(quote.close, i)) {
      if (quote.doubled && text.startsWith(quote.close, i + quote.close.length)) {
        st.i += quote.close.length * 2;
        return;
      }
      st.i += quote.close.length;
      st.mode = "code";
      st.line.code += quote.close;
      st.lastSig = "0";
      return;
    }
    st.i += 1;
  },

  //: Code: what leads a token (space, `?>`, a `#` directive, a comment, a closer at a line's start), then the
  //: string forms with their own starts, then a regex, then the plain token.
  code(st, ch) {
    const { text, profile, line } = st;
    const i = st.i;
    if (ch === " " || ch === "\t" || ch === "\r") {
      line.code += ch;
      st.i += 1;
      return;
    }
    if (profile.phpTags && text.startsWith("?>", i)) {
      st.mode = "outside";
      st.i += 2;
      return;
    }
    if (line.pending && profile.preproc && ch === "#") {
      line.pending = false;
      line.level = 0;
      line.preproc = true;
      st.mode = "preproc";
      st.i += 1;
      return;
    }
    if (profile.block && text.startsWith(profile.block[0], i)) {
      st.mode = "comment";
      st.commentAt = i;
      st.commentDepth = 1;
      st.commentOpenLine = st.lineNo;
      st.i += profile.block[0].length;
      return;
    }
    const lineComment = profile.line.find((tok) => text.startsWith(tok, i));
    if (lineComment && (!profile.hashAtWord || i === 0 || /\s/.test(text[i - 1]))) {
      st.mode = "line";
      line.commentAt = i;
      st.i += lineComment.length;
      return;
    }
    if (line.pending && DOC_CODE_CLOSE[ch]) {
      this.closer(st, ch, i, true);
      return;
    }
    this.settle(st, i);
    if (this.rawStart(st, ch) || this.literalStart(st, ch)) return;
    if (this.regexLiteral(st, ch)) return;
    this.token(st, ch);
  },

  //: A closer: it pops its frame, and the `}` of a `${ }` goes back into the template string. One that opens a
  //: line also names the line's level (`first`); one met later in the line has already been settled.
  closer(st, ch, at, first) {
    const popped = this.close(st, ch, at);
    if (first && popped) st.line.lastPopped = popped;
    st.line.code += ch;
    st.lastSig = ch;
    if (!first) st.lastWord = "";
    if (popped && popped.template) {
      st.quote = popped.template;
      st.mode = "string";
      st.quoteAt = at;
    }
    st.i += 1;
  },

  //: A C++ raw string, `R"delim( ... )delim"`, which may hold anything, and Rust's raw strings (`r"…"`, `r#"…"#`).
  rawStart(st, ch) {
    const { text, profile, i } = st;
    let open = null;
    if (profile.rawCpp && ch === "R" && text[i + 1] === '"' && !/[\w]/.test(text[i - 1] || "")) {
      open = /^R"([^()\\\s]{0,16})\(/.exec(text.slice(i, i + 20));
      if (open) st.rawClose = `)${open[1]}"`;
    }
    if (!open && profile.rustRaw && (ch === "r" || ch === "b") && !/[\w]/.test(text[i - 1] || "")) {
      open = /^b?r(#*)"/.exec(text.slice(i, i + 20));
      if (open) st.rawClose = `"${open[1]}`;
    }
    if (!open) return false;
    st.mode = "string";
    st.quote = { open: '"', close: st.rawClose, multi: true, escape: false };
    st.quoteAt = i;
    st.line.code += '"';
    st.i += open[0].length;
    return true;
  },

  //: The other places a literal starts: Rust's chars and lifetimes, a C++ digit separator, C#'s verbatim strings
  //: (`@"…"`, where `""` is a quote and a line break is content), a heredoc's `<<EOF`, then an ordinary quote.
  literalStart(st, ch) {
    const { text, profile, line, i } = st;
    if (profile.rustChars && ch === "'") {
      const lit = /^'(?:\\(?:u\{[0-9a-fA-F]{1,6}\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])'/.exec(text.slice(i, i + 12));
      st.i += lit ? lit[0].length : 1;
      line.code += lit ? "''" : "'";
      st.lastSig = "0";
      return true;
    }
    if (profile.digitSep && ch === "'" && /[0-9A-Za-z]/.test(text[i - 1] || "") && /[0-9A-Fa-f]/.test(text[i + 1] || "")) {
      st.i += 1;
      return true;
    }
    if (profile.verbatimCs && (text.startsWith('@"', i) || text.startsWith('$@"', i) || text.startsWith('@$"', i))) {
      const len = text[i] === "@" && text[i + 1] === '"' ? 2 : 3;
      st.mode = "string";
      st.quote = { open: '"', close: '"', multi: true, escape: false, doubled: true };
      st.quoteAt = i;
      line.code += '"';
      st.i += len;
      return true;
    }
    if (profile.heredoc && ch === "<") {
      const doc = profile.heredoc.exec(text.slice(i, i + 80));
      if (doc) {
        st.heredoc = doc[2];
        line.code += "<<";
        st.i += doc[0].length;
        return true;
      }
    }
    const opened = profile.quotes.find((qq) => text.startsWith(qq.open, i));
    if (!opened) return false;
    st.mode = "string";
    st.quote = profile.template && opened.open === "`" ? { ...opened, template: true } : opened;
    st.quoteAt = i;
    line.code += opened.open;
    st.i += opened.open.length;
    return true;
  },

  //: A JavaScript regex literal, whose brackets and quotes are not code.
  //: A `/` is a regex where a value may start: after an operator, an
  //: opener, a comma, a keyword that takes a value, or at the start.
  regexLiteral(st, ch) {
    const { text, profile, n, i } = st;
    if (!(profile.regex && ch === "/" && (!st.lastSig || "(,=:[!&|?{};+-*%<>~^".includes(st.lastSig) ||
      /^(return|typeof|case|do|else|in|of|new|delete|void|throw|yield|await)$/.test(st.lastWord)))) return false;
    let j = i + 1;
    let inClass = false;
    let ok = false;
    while (j < n && text[j] !== "\n") {
      const c = text[j];
      if (c === "\\") {
        j += 2;
        continue;
      }
      if (c === "[") inClass = true;
      else if (c === "]") inClass = false;
      else if (c === "/" && !inClass) {
        ok = true;
        break;
      }
      j += 1;
    }
    if (!ok) return false;
    j += 1;
    while (j < n && /[a-z]/i.test(text[j])) j += 1;
    st.line.code += "/r/";
    st.lastSig = "0";
    st.lastWord = "";
    st.i = j;
    return true;
  },

  //: An opener, a closer, a word or any other character.
  token(st, ch) {
    const { text, i } = st;
    if (DOC_CODE_OPEN[ch]) {
      this.push(st, ch, i);
      st.line.code += ch;
      st.lastSig = ch;
      st.lastWord = "";
      st.i += 1;
      return;
    }
    if (DOC_CODE_CLOSE[ch]) {
      this.closer(st, ch, i, false);
      return;
    }
    const word = /^[A-Za-z_$][\w$]*/.exec(text.slice(i, i + 64));
    if (word) {
      st.line.code += word[0];
      st.lastSig = "a";
      st.lastWord = word[0];
      st.i += word[0].length;
      return;
    }
    st.line.code += ch;
    st.lastSig = ch;
    st.lastWord = "";
    st.i += 1;
  },

  //: The end of the text: the last line closes, and any bracket left unclosed is a problem.
  finish(st) {
    const { text, profile, problems, n } = st;
    const { line, mode, quote } = st;
    line.to = n;
    line.endsIn = mode === "code" ? null : mode;
    if (line.pending) {
      this.settle(st, n);
      line.blank = true;
    }
    if (mode === "string" && (quote.multi || st.rawClose)) {
      problems.push({ kind: "string", at: st.quoteAt, ch: quote.open, line: docCodeLineOf(text, st.quoteAt), eof: true });
    } else if (mode === "string") {
      problems.push({ kind: "string", at: st.quoteAt, ch: quote.open, line: st.lineNo });
    }
    if (mode === "comment") {
      problems.push({ kind: "comment", at: st.commentAt, ch: profile.block[0], line: docCodeLineOf(text, st.commentAt) });
    }
    while (st.stack.length) {
      const lost = st.stack.pop();
      problems.push({ kind: "unclosed", at: lost.at, ch: lost.ch, line: lost.line, before: n });
    }
    //: **One mistake, one report.** An unclosed string on its line swallows
    //: the `)` and `;` after it, so the `(` before it then reads as unclosed
    //: too: two underlines for one missing quote, and a second "fix" that
    //: would add a bracket the code never lacked. The string is the cause, so
    //: a bracket opened earlier on the same line is not reported beside it.
    const open = problems.filter((p) => p.kind === "string");
    const kept = problems.filter((p) => !(p.kind === "unclosed" && open.some((s) => s.line === p.line && p.at < s.at)));
    kept.sort((a, b) => a.at - b.at);
    return { lines: st.lines, problems: kept, profile };
  },
};

//: The 0-based line an offset is on.
function docCodeLineOf(text, at) {
  let count = 0;
  for (let k = text.indexOf("\n"); k !== -1 && k < at; k = text.indexOf("\n", k + 1)) count += 1;
  return count;
}

//: **How deep a new line belongs, for Enter and for a typed closer.**
//: `before` is everything above the line, `lineText` the text that will be
//: on it; `null` means the line is inside a string or a comment and is not
//: this function's to place, which hands the choice back to the editor
//: (it keeps the line above's indent, which is what a comment wants).
function docCodeIndentLevel(before, lineText, ext) {
  const joined = before && !before.endsWith("\n") ? `${before}\n${lineText}` : `${before}${lineText}`;
  const scan = docCodeScan(joined, ext);
  const last = scan.lines[scan.lines.length - 1];
  return last ? last.level : null;
}


//: What a scanner problem says, in words, for a toast or an underline.
function docCodeProblemMessage(problem) {
  const q = (ch) => `“${ch}”`;
  switch (problem.kind) {
    case "unclosed": return `This ${q(problem.ch)} is never closed`;
    case "stray":
      return problem.expect
        ? `Expected ${q(problem.expect)} here, found ${q(problem.ch)}`
        : `Nothing is open for this ${q(problem.ch)} to close`;
    case "string": return "This string is never closed";
    case "comment": return "This comment is never closed";
    default: return "This does not parse";
  }
}

//: HTML's elements that never hold anything, the ones whose end tag may be
//: left out (a `<li>` ends at the next `<li>`), and the ones whose text is
//: not markup at all.
const DOC_HTML_VOID = new Set(["area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
  "param", "source", "track", "wbr"]);
const DOC_HTML_OPTIONAL = new Set(["li", "dt", "dd", "p", "tr", "td", "th", "option", "optgroup", "thead",
  "tbody", "tfoot", "colgroup", "caption", "rt", "rp", "html", "head", "body"]);
const DOC_HTML_RAW = new Set(["script", "style", "textarea", "pre", "title"]);

//: **The quick fixes, as edits on the text.** Each problem the checks find
//: comes back as a diagnostic with the fixes that are certain enough to
//: offer: a fix here is a small, mechanical edit whose result can be stated
//: before it is made ("add the missing `}`"), never a guess at what the code
//: meant. Every fix is a list of `{from, to, insert}` against the text it
//: was computed from, so the editor recomputes them against the text at the
//: moment one is chosen rather than applying offsets that have gone stale.
//:
//: `key` names the problem so the editor can find the same one again after
//: the text has moved.

//: Where a missing closer goes on a line: before the run of `;` and `{` the
//: line ends with, and before its trailing comment, so `foo(a;` becomes
//: `foo(a);` and `if (x > 1 {` becomes `if (x > 1) {`.
function docCodeInsertPoint(text, info, floor) {
  let end = info.commentAt !== undefined ? info.commentAt : info.to;
  while (end > info.from && /[ \t]/.test(text[end - 1])) end -= 1;
  let at = end;
  while (at > info.from && /[;{ \t]/.test(text[at - 1])) at -= 1;
  if (at <= floor) at = end;
  return at;
}

function docCodeFixes(text, ext, unit) {
  const scan = docCodeScan(text, ext);
  const out = [];
  const q = (ch) => `“${ch}”`;
  for (const p of scan.problems.slice(0, 50)) {
    const info = scan.lines[p.line];
    const diag = {
      from: p.at,
      to: p.at + (p.ch ? p.ch.length : 1),
      severity: "error",
      message: docCodeProblemMessage(p),
      key: `${p.kind}:${p.ch}`,
      fixes: [],
    };
    if (p.kind === "stray") {
      if (p.expect) {
        diag.fixes.push({ name: `Change it to ${q(p.expect)}`, edits: [{ from: p.at, to: p.at + 1, insert: p.expect }] });
      }
      diag.fixes.push({ name: `Remove this ${q(p.ch)}`, edits: [{ from: p.at, to: p.at + 1, insert: "" }] });
    } else if (p.kind === "unclosed") {
      const shut = DOC_CODE_OPEN[p.ch];
      const level = info.level !== null ? info.level : 0;
      const rest = text.slice(p.at + 1, info.commentAt !== undefined ? info.commentAt : info.to);
      let edit;
      if (p.ch !== "{" && /\{[ \t]*$/.test(rest)) {
        //: `if (x > 1 {`: the bracket closes where the block opens.
        const at = docCodeInsertPoint(text, info, p.at);
        edit = { from: at, to: at, insert: shut };
      } else {
        //: Otherwise after the last code before whatever gave it away: the
        //: closer that closed its parent, or the end of the file. A brace
        //: gets a line of its own at the opener's indent; a bracket that
        //: spans lines does too; a parenthesis closes inline, before the
        //: `;` its statement ends with.
        const end = docCodeLastCodeBefore(scan, text, p.before, p.line, p.at);
        const multi = docCodeLineOf(text, end) > p.line;
        if (p.ch === "{" || (p.ch === "[" && multi)) {
          edit = { from: end, to: end, insert: `\n${unit.repeat(level)}${shut}` };
        } else {
          let at = end;
          while (at > p.at + 1 && /[;{ \t]/.test(text[at - 1])) at -= 1;
          edit = { from: at, to: at, insert: shut };
        }
      }
      diag.fixes.push({ name: `Add the missing ${q(shut)}`, edits: [edit] });
    } else if (p.kind === "string" && !p.eof) {
      const at = docCodeInsertPointForString(text, info, p.at);
      diag.fixes.push({ name: "Close the string", edits: [{ from: at, to: at, insert: p.ch }] });
    } else if (p.kind === "comment") {
      const end = text.replace(/\s+$/, "").length;
      diag.fixes.push({ name: "Close the comment", edits: [{ from: end, to: end, insert: ` ${scan.profile.block[1]}` }] });
    }
    out.push(diag);
  }
  return out;
}

//: The offset just after the last code at or before `before`, looking no
//: higher than line `minLine` and no earlier than the opener at `floor`.
//: Comments and blank lines are stepped over, so a fix never lands inside a
//: `// note` at the end of the line it belongs on.
function docCodeLastCodeBefore(scan, text, before, minLine, floor) {
  for (let k = docCodeLineOf(text, before); k >= minLine; k -= 1) {
    const info = scan.lines[k];
    if (!info || (info.startsIn && k !== minLine)) continue;
    let end = info.commentAt !== undefined ? info.commentAt : info.to;
    if (before < end) end = before;
    const start = k === minLine ? floor + 1 : info.from;
    while (end > start && /[ \t]/.test(text[end - 1])) end -= 1;
    if (end > start) return end;
  }
  return floor + 1;
}

//: An unclosed string on its line closes before the `);` or `;` the line
//: ends with, which is where it was meant to end in every case that is not
//: a string with a bracket inside it: `printf("hi);` becomes
//: `printf("hi");`.
function docCodeInsertPointForString(text, info, openAt) {
  let end = info.to;
  while (end > openAt + 1 && /[ \t]/.test(text[end - 1])) end -= 1;
  let at = end;
  while (at > openAt + 1 && /[;,)\] \t]/.test(text[at - 1])) at -= 1;
  return at;
}

//: The JSON checker's own messages, with the fixes that follow from each.
//: `found` is `docJsonErrorAt`'s answer for the text.
function docJsonFixes(text, found, unit) {
  const fixes = [];
  if (!found) return fixes;
  const at = found.at;
  const back = (from) => {
    let k = from;
    while (k > 0 && " \t\n\r".includes(text[k - 1])) k -= 1;
    return k;
  };
  if (found.message === "A comma with nothing after it") {
    const comma = back(at) - 1;
    if (text[comma] === ",") fixes.push({ name: "Remove the trailing comma", edits: [{ from: comma, to: comma + 1, insert: "" }] });
  } else if (/^Expected a comma/.test(found.message) && at < text.length && /["{[\-0-9tfn]/.test(text[at])) {
    const end = back(at);
    fixes.push({ name: "Add the missing comma", edits: [{ from: end, to: end, insert: "," }] });
  } else if (found.message === "Expected a property name in double quotes") {
    const single = /^'([^'"\\\n]*)'/.exec(text.slice(at));
    const bare = /^([A-Za-z_$][\w$]*)(?=\s*:)/.exec(text.slice(at));
    if (single) {
      fixes.push({ name: "Use double quotes", edits: [{ from: at, to: at + single[0].length, insert: `"${single[1]}"` }] });
    } else if (bare) {
      fixes.push({ name: "Put the name in double quotes", edits: [{ from: at, to: at + bare[0].length, insert: `"${bare[1]}"` }] });
    }
  } else if (found.message === "Expected a value" && text[at] === "'") {
    const single = /^'([^'"\\\n]*)'/.exec(text.slice(at));
    if (single) fixes.push({ name: "Use double quotes", edits: [{ from: at, to: at + single[0].length, insert: `"${single[1]}"` }] });
  }
  //: At the end of the text with unclosed brackets: close them all, each
  //: on its own line, innermost first.
  if (at >= text.trimEnd().length) {
    const scan = docCodeScan(text, "json");
    const open = scan.problems.filter((p) => p.kind === "unclosed").sort((a, b) => b.at - a.at);
    if (open.length && !scan.problems.some((p) => p.kind !== "unclosed")) {
      let end = text.trimEnd().length;
      let insert = "";
      if (text[end - 1] === ",") {
        end -= 1;
        insert = "";
      }
      const from = end;
      for (const p of open) {
        const level = Math.max(0, (scan.lines[p.line] && scan.lines[p.line].level) || 0);
        insert += `\n${unit.repeat(level)}${DOC_CODE_OPEN[p.ch]}`;
      }
      fixes.push({ name: "Close what is still open", edits: [{ from, to: text.trimEnd().length, insert }] });
    }
  }
  return fixes;
}

//: **Python's missing colon.** The compiler says "expected ':'" and points
//: at the line; the fix is the colon, at the end of the line's code and
//: before any comment, and only on a line that opens a block.
function docPythonColonFix(text, lineNo) {
  const lines = text.split("\n");
  const raw = lines[lineNo - 1];
  if (raw === undefined) return null;
  const head = /^\s*(async\s+)?(def|class|if|elif|else|for|while|try|except|finally|with|match|case)\b/;
  if (!head.test(raw)) return null;
  const scan = docCodeScan(raw, "py");
  const info = scan.lines[0];
  let end = info.commentAt !== undefined ? info.commentAt : raw.length;
  while (end > 0 && /[ \t]/.test(raw[end - 1])) end -= 1;
  if (raw[end - 1] === ":") return null;
  let from = 0;
  for (let k = 0; k < lineNo - 1; k += 1) from += lines[k].length + 1;
  return { name: "Add the missing colon", edits: [{ from: from + end, to: from + end, insert: ":" }] };
}

//: **Indentation that mixes tabs and spaces**, reported only where the file
//: really is mixed: a line whose indent holds the character the rest of the
//: file does not use. A file indented wholly with tabs is somebody's
//: choice, not a mistake, and is left alone. Offered for every code type,
//: as a note rather than an error, with the conversion of this line and of
//: every line as its two fixes. `tabWidth` is how many columns a tab counts
//: for when it becomes spaces.
function docIndentMixFixes(text, unit, tabWidth, ext = null) {
  const lines = text.split("\n");
  const wantTabs = unit === "\t";
  const leads = lines.map((l) => /^[ \t]*/.exec(l)[0]);
  //: In a tab-indented file, spaces *after* the tabs are alignment (Go's
  //: own formatter writes them); spaces before a tab, or a whole indent of
  //: spaces, are the mix.
  const wrongLead = (lead) => (wantTabs ? / \t/.test(lead) || (/^ +$/.test(lead) && lead.length >= tabWidth) : lead.includes("\t"));
  //: No indent of the wrong kind, nothing to report, and the structure scan below is not run
  //: (L-documents-213: 159 ms of the pause's lint in a 465,000-character file at 4x, for no row).
  if (!leads.some(wrongLead)) return [];
  //: A line inside a string or a comment is somebody's content.
  const scan = ext ? docCodeScan(text, ext) : null;
  const content = (k) => Boolean(scan && scan.lines[k] && scan.lines[k].startsIn);
  const good = leads.some((lead, k) => lead && !content(k) && !lead.includes(wantTabs ? " " : "\t"));
  if (!good) return [];
  const convert = (lead) => {
    let cols = 0;
    for (const ch of lead) cols = ch === "\t" ? cols + tabWidth - (cols % tabWidth) : cols + 1;
    return wantTabs ? "\t".repeat(Math.floor(cols / tabWidth)) + " ".repeat(cols % tabWidth) : " ".repeat(cols);
  };
  const bad = [];
  let at = 0;
  lines.forEach((line, k) => {
    const lead = leads[k];
    if (wrongLead(lead) && line.trim() && !content(k)) bad.push({ from: at, to: at + lead.length, lead });
    at += line.length + 1;
  });
  const all = bad.map((b) => ({ from: b.from, to: b.to, insert: convert(b.lead) }));
  const word = wantTabs ? "tabs" : "spaces";
  return bad.slice(0, 50).map((b) => ({
    from: b.from,
    to: Math.max(b.to, b.from + 1),
    severity: "info",
    message: wantTabs
      ? "Indented with spaces, where the rest of the file uses tabs"
      : "Indented with tabs, where the rest of the file uses spaces",
    key: "indent-mix",
    fixes: [
      { name: `Convert this line to ${word}`, edits: [{ from: b.from, to: b.to, insert: convert(b.lead) }] },
      ...(bad.length > 1 ? [{ name: `Convert every line to ${word}`, edits: all }] : []),
    ],
  }));
}
// DOC-CODE-END

// --- the editor half: pairs, Enter and the indent unit ----------------------
//
// **Pairs.** CodeMirror's own `closeBrackets`, which the bundle has always
// carried and this editor never mounted: typing `"` gives `""` with the caret
// between, `(` `[` `{` likewise, typing the closer it inserted steps over it,
// Backspace between an empty pair takes both, and a pair typed over a
// selection wraps it. Which characters pair is the language's own answer:
// the JavaScript, TypeScript, Python, CSS and HTML packages each declare
// theirs (backticks, triple quotes, string prefixes); for the rest this says,
// through the same language-data facet, so a Rust lifetime `'a` is not closed
// into `'a'` and Go's raw-string backtick is.
//
// **Enter.** The same packages indent from their grammars. The other
// seventeen types have a line-at-a-time highlighter, or nothing, and
// CodeMirror's fallback is "copy the line above's indent", which is why
// `{` then Enter in a C file gave `{`, a blank line at the same depth, and
// `}` beside the caret. `docCodeIndentAt` answers from the structure scan
// instead, so the three-line split every code editor does (`{`, the caret
// one unit in, `}` back at the opener's depth) happens for every code type,
// and a typed `}` snaps back to its opener through `indentOnInput`.
//
// **Tab** is unchanged, on purpose: `indentDocSelection` already indents the
// caret or the selected lines by the file type's own unit and Shift+Tab takes
// it back, in code and prose alike, with Escape then Tab as the way out of
// the editor (`docTabEscapes`). The unit below is that same `type.indent`, so
// Enter, Tab and the formatter all indent by one amount.

//: The types whose indentation this file answers, because the bundle has no
//: grammar for them that could: every code type except the five with Lezer
//: grammars (and YAML and JSON, whose packages indent) and Ruby and XML,
//: whose legacy modes do indent by their own keywords and tags.
const DOC_CODE_INDENT_OWN = new Set(["c", "cpp", "cs", "java", "kt", "go", "rs", "swift", "php", "r", "sql",
  "bash", "toml", "ini"]);

//: The packages that bring their own pairs and their own indent-on-input.
const DOC_CODE_NATIVE = new Set(["js", "ts", "py", "css", "html"]);

//: What auto-closes, for the types whose package does not say. A single
//: quote is a lifetime in Rust and not a string in Swift; a backtick is a raw
//: string in Go, a command in shell and an identifier in SQL and R.
function docCodePairs(ext) {
  if (ext === "rs" || ext === "swift") return ["(", "[", "{", '"'];
  if (ext === "json") return ["[", "{", '"'];
  if (["go", "bash", "sql", "r", "rb"].includes(ext)) return ["(", "[", "{", "'", '"', "`"];
  return ["(", "[", "{", "'", '"'];
}

//: The indent service. Asked for a line's indent in columns; answers from the
//: structure scan for the types above and passes (undefined) for the rest, so
//: a grammar that knows better is never overruled. `null` means "inside a
//: string or a comment", where the editor then keeps the line above's indent.
function docCodeIndentAt(cx, pos) {
  const ext = docFileType().ext;
  if (!DOC_CODE_INDENT_OWN.has(ext) || docView === "plain") return undefined;
  const doc = cx.state.doc;
  //: The scan is linear, measured at a few milliseconds for a long file;
  //: past the checker's own cap it is not worth a keystroke.
  if (doc.length > DOC_CHECK_MAX_CHARS) return undefined;
  const level = docCodeIndentLevel(doc.sliceString(0, pos), cx.textAfterPos(pos, 1), ext);
  if (level === null || level === undefined) return null;
  return level * cx.unit;
}

//: **The indent, shown and changed per document** (L-documents-1103): VS Code's "Spaces: 4" in the
//: status bar. The file's own indent is read (`docDetectIndent`); a choice made from the button is kept
//: for that document in this browser (one prefs map, the 200 most recent), and Detect drops it.
const docIndent = {
  KEY: "doc-indents",
  read() {
    const map = prefs.json(docIndent.KEY, {});
    return map && typeof map === "object" && !Array.isArray(map) ? map : {};
  },
  unit(type) {
    const chosen = currentDoc?.id ? docIndent.read()[currentDoc.id] : null;
    return chosen === "\t" || /^ {2,8}$/.test(chosen || "") ? chosen : docDetectIndent(currentDoc?.content, type.indent || "  ");
  },
  choose(unit) {
    if (!currentDoc?.id) return;
    const map = docIndent.read();
    delete map[currentDoc.id];
    if (unit) map[currentDoc.id] = unit;
    const keys = Object.keys(map);
    for (const stale of keys.slice(0, Math.max(0, keys.length - 200))) delete map[stale];
    try {
      prefs.set(docIndent.KEY, JSON.stringify(map));
    } catch {
      // Storage blocked or full: the choice holds until the document is opened again.
    }
    docCmSyncCodeTools();
  },
  //: The button's label follows the unit in use; `null` (a prose or plain file) hides it.
  show(unit) {
    const slot = $("doc-indent-slot");
    if (!slot) return unit;
    slot.hidden = unit === null;
    if (unit === null) return unit;
    if (!slot.firstChild) {
      const row = (label, value) => ({ label, run: () => docIndent.choose(value) });
      const wrap = kebabMenu([
        row("ph:arrow-line-right Indent with tabs", "\t"),
        row("ph:text-indent Indent with 2 spaces", "  "),
        row("ph:text-indent Indent with 4 spaces", "    "),
        row("ph:text-indent Indent with 8 spaces", "        "),
        row("ph:magic-wand Detect from the file", null),
      ], "Indentation of this document");
      const opener = wrap.querySelector("button");
      opener.id = "doc-indent";
      opener.classList.remove("icon-only", "kebab-opener", "ghost", "small");
      opener.classList.add("doc-statusbar-item", "doc-statusbar-button");
      slot.replaceChildren(wrap);
    }
    const opener = slot.querySelector("#doc-indent");
    setLabel(opener, unit === "\t" ? "Tabs" : `Spaces: ${unit.length}`);
    opener.title = "Indentation: change or detect";
    return unit;
  },
};

//: Pairs, Enter and the unit, for the open code document. Part of
//: `docCodeTools`, so it is in the same compartment and follows the file
//: type and Plain the same way the diagnostics do.
function docCodeEditing(CM, type) {
  const ext = type.ext;
  const parts = [
    CM.language.indentUnit.of(docIndent.show(docIndent.unit(type))),
    CM.autocomplete.closeBrackets(),
    CM.view.keymap.of([
      ...CM.autocomplete.closeBracketsKeymap,
      //: VS Code's chord for Format Document, which formats the selection
      //: when there is one, as the dock's button does.
      { key: "Shift-Alt-f", run: () => { docFormatCode("auto"); return true; } },
      //: VS Code's word-wrap toggle (INBOX 402); free in the registry.
      { key: "Alt-z", run: () => { docToggleCodeDraw("codeWrap"); return true; } },
      //: Run (INBOX 404): not F5 (reloads the page) nor Ctrl+Alt+R (forced reload).
      { key: "Mod-Shift-Enter", run: () => { if (!docRunnable(docFileType())) return false; docRunCode(); return true; } },
      ...docRunKeys(),
      //: VS Code's own keys for these two (INBOX 404), free in the registry.
      { key: "F12", run: () => docGoToDefinition() },
      { key: "Shift-F12", run: () => docShowReferences() },
      { key: "F2", run: () => { docRenameSymbol(); return true; } },
      //: Go to symbol (L-documents-168): VS Code's Ctrl+Shift+O is a new chat here, so Ctrl+Alt+O.
      { key: "Mod-Alt-o", run: () => docOpenSymbols() },
      { key: "Mod-Shift-o", run: () => docOpenSymbols() }, //: VS Code's own chord; the app's new chat chord stands aside (L-documents-299)
      //: The quick fixes at the caret, on the prose menu's own chord, and the
      //: problems one at a time on the prose findings' own keys.
      { key: "Alt-Enter", run: () => docOpenCodeFixes() },
      ...CM.lint.lintKeymap,
      { key: "Mod-Alt-.", run: CM.language.toggleFold },
      { key: "Shift-F8", run: CM.lint.previousDiagnostic },
    ]),
  ];
  if (!DOC_CODE_NATIVE.has(ext)) {
    const data = [{ closeBrackets: { brackets: docCodePairs(ext) }, indentOnInput: /^\s*[}\])]$/ }];
    parts.push(CM.state.EditorState.languageData.of(() => data));
  }
  if (DOC_CODE_INDENT_OWN.has(ext)) parts.push(CM.language.indentService.of(docCodeIndentAt));
  return parts;
}

// --- Format: the dock button, Shift+Alt+F and the palette -------------------
//
// One command with two scopes, VS Code's: with text selected it formats the
// lines the selection touches, with nothing selected the whole document. The
// dock's Format button, Shift+Alt+F and the palette's row all call
// `docFormatCode`, and the Alt+Enter menu offers both scopes by name.
//
// **Refused before it is attempted** wherever the file does not parse,
// because the layout is computed from structure and a structure that is not
// there gives a layout that scatters the text: the Lezer tree's errors for
// JavaScript, TypeScript and CSS, the server's own check for Python, TOML and
// YAML (the same `POST /documents/check-syntax` the underline uses, so no new
// endpoint), `JSON.parse` for JSON, and the scan's own balance for the rest.
// A refusal says which line and why, in a toast, and changes nothing.
//
// **One undo step.** The result goes in as one transaction, isolated in the
// history, and only the lines that changed are touched, so the caret and the
// scroll position stay where they were.

//: Whether a JavaScript file's tree holds JSX. The structure scan reads
//: JSX's text as code (an apostrophe in `<p>Don't</p>` would open a
//: string), so neither the formatter nor the bracket fixes go near one.
function docTreeHasJsx(CM, state) {
  const tree = CM.language.ensureSyntaxTree(state, state.doc.length, 200) || CM.language.syntaxTree(state);
  let jsx = false;
  tree.iterate({
    enter: (node) => {
      if (/^JSX/.test(node.name)) jsx = true;
      return !jsx;
    },
  });
  return jsx;
}

//: Format, fetched on the first press: `scope` is "auto", "document" or "selection" and it resolves to whether
//: anything was done (documents-code-format.js; this stand-in is replaced by the function of that name on load).
async function docFormatCode(...args) {
  if (!(await lazyScript("/js/documents-code-format.js"))) return toast("The formatter could not be loaded.", true, { action: ["Try again", () => docFormatCode(...args)] });
  return docCodeFormatPiece.docFormatCode(...args);
}

// --- Quick fixes -------------------------------------------------------------
//
// "Recommended fixes to apply like the other autocorrect feature." The prose
// checker's shape, in code: the underline says where, hovering it says what
// and offers the fixes as buttons (CodeMirror's own lint tooltip, restyled in
// `docCmTheme`), and the keyboard reaches the same list with the prose menu's
// own chord, Alt+Enter, opening at the caret through the app's one
// menu-at-a-point recipe (`openMenuAtPoint`). F8 and Shift+F8 walk the
// problems, as they walk the prose findings.
//
// **Not Ctrl+.**, which is what VS Code binds: this app already gives that
// chord to "stop the answer being written" (app.js's shortcut registry), and
// taking it inside the editor would make the one shortcut whose whole value is
// being reachable in a hurry stop working exactly when a writer is in a code
// file. Alt+Enter is the chord the prose menu already uses for the same job,
// and JetBrains' for this one.
//
// **A fix is recomputed at the moment it is chosen.** The list was built
// against the text of the last check, up to 750ms and any number of
// keystrokes ago; applying its offsets then would edit the wrong place. So a
// fix carries only which check it came from, which problem and which fix,
// and `docCodeFixNow` asks that check again of the text as it is now and
// applies what it answers. When the problem has gone the fix says so and does
// nothing.

//: Which of the pure checks a diagnostic came from, so the fix can be asked
//: for again: "scan" (brackets, strings, comments), "json", "py-colon",
//: "indent-mix".
function docCodeFixNow(view, source, key, name, from) {
  const text = docStr(view.state.doc);
  const type = docFileType();
  const unit = type.indent || "  ";
  if (source === "py-colon") {
    const fix = docPythonColonFix(text, view.state.doc.lineAt(from).number);
    return fix && fix.name === name ? fix : null;
  }
  if (source === "json") {
    return docJsonFixes(text, docJsonErrorAt(text), unit).find((fix) => fix.name === name) || null;
  }
  const found = source === "indent-mix"
    ? docIndentMixFixes(text, unit, view.state.tabSize, type.ext)
    : docCodeFixes(text, type.ext, unit);
  const diag = found.find((d) => d.key === key && d.from === from);
  return diag ? diag.fixes.find((fix) => fix.name === name) || null : null;
}

function docApplyCodeFix(view, source, key, name, from) {
  const CM = window.CM6;
  const fix = CM && docCodeFixNow(view, source, key, name, from);
  if (!fix) {
    toast("That fix no longer applies: the text has changed since it was offered.", "info");
    return;
  }
  view.dispatch({
    changes: fix.edits,
    annotations: [CM.commands.isolateHistory.of("full"), CM.state.Transaction.userEvent.of("input.fix")],
  });
  view.focus();
}

//: A pure check's answer as CodeMirror diagnostics, each fix an action.
function docCodeActions(source, list) {
  return list.map((d) => ({
    from: d.from,
    to: d.to,
    severity: d.severity || "error",
    message: d.message,
    actions: (d.fixes || []).map((fix) => ({
      name: fix.name,
      apply: (view, from) => docApplyCodeFix(view, source, d.key, fix.name, from),
    })),
  }));
}

//: The quick-fix menu at the caret: the fixes for every problem under it,
//: then the two formats, so the one chord is also where "tidy this" lives.
function docOpenCodeFixes() {
  const CM = window.CM6;
  const view = docCmView;
  if (!CM || !view || typeof openMenuAtPoint !== "function") return false;
  const state = view.state;
  const pos = state.selection.main.head;
  const items = [];
  //: The problems under the caret, or failing that the ones on its line: a
  //: compiler puts "expected ':'" at the end of `def f(x)`, and a caret
  //: anywhere in that line is asking about it.
  const here = [];
  const line = state.doc.lineAt(pos);
  CM.lint.forEachDiagnostic(state, (d, from, to) => {
    if (from <= pos && pos <= to) here.push({ d, from, to, exact: true });
    else if (from <= line.to && to >= line.from) here.push({ d, from, to, exact: false });
  });
  const chosen = here.some((h) => h.exact) ? here.filter((h) => h.exact) : here;
  for (const { d, from, to } of chosen) {
    for (const action of d.actions || []) {
      items.push({
        group: "fix",
        label: `ph:wrench ${action.name}`,
        title: d.message,
        run: () => action.apply(view, from, to),
      });
    }
  }
  if (!items.length) {
    items.push({
      group: "fix",
      label: "ph:info No quick fix at the caret",
      title: "F8 goes to the next problem",
      disabled: true,
      run: () => toast("Nothing to fix at the caret. F8 goes to the next problem."),
    });
  }
  items.push({
    group: "format",
    label: "ph:brackets-curly Format the document",
    title: "Shift+Alt+F with nothing selected",
    run: () => docFormatCode("document"),
  });
  if (!state.selection.main.empty) {
    items.push({
      group: "format",
      label: "ph:brackets-curly Format the selection",
      title: "Shift+Alt+F with text selected",
      run: () => docFormatCode("selection"),
    });
  }
  const at = view.coordsAtPos(pos) || view.contentDOM.getBoundingClientRect();
  openMenuAtPoint(items, "Quick fixes", at.left, at.bottom);
  return true;
}

// -----------------------------------------------------------------------------
// A code file's keys on the phone (INBOX 1400 dogfood)
// -----------------------------------------------------------------------------
//
// A phone has no Tab key and buries the brackets two layers down, so a code
// file could not be indented or closed off with touch alone, and the bar at
// the thumb offered Bold, Italic and Heading for a Python file. The same bar
// (`#doc-phone-bar`, which already rides above the keyboard) carries these
// buttons instead of the markdown ones for a code file; `.doc-is-code` on the
// tab picks the half that shows (10-responsive.css). Each is one editor step,
// so Undo takes it back.

//: A pair wraps the selection or, with none, lands with the caret inside.
const DOC_CODE_KEY_PAIRS = new Set(["{}", "()", "[]", '""']);

function docCodeKeyPress(key) {
  if (key === "undo") return docUndo();
  if (key === "redo") return docRedo();
  const box = docSurface();
  if (!box) return;
  if (key === "tab" || key === "outdent") return indentDocSelection(box, key === "outdent");
  const start = box.selectionStart;
  const end = box.selectionEnd;
  const pair = DOC_CODE_KEY_PAIRS.has(key);
  const text = pair ? key[0] + box.value.slice(start, end) + key[1] : key;
  docUndoBreak();
  docReplaceRange(box, start, end, text);
  const caret = pair && start === end ? start + 1 : start + text.length;
  box.setSelectionRange(caret, caret);
  box.focus();
}

//: Pressed, a key must not take the focus: the keyboard would close and the
//: caret would go with it.
$("doc-phone-bar")?.addEventListener("pointerdown", (event) => {
  if (event.target.closest(".doc-code-key")) event.preventDefault();
});
$("doc-phone-bar")?.addEventListener("click", (event) => {
  const button = event.target.closest(".doc-code-key");
  if (button) docCodeKeyPress(button.dataset.codeKey);
});
