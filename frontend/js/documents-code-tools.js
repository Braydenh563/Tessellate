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

//: **What Live hides is not counted as height** (L-documents-3255). CodeMirror
//: works out how tall the lines it has not drawn are from how long they are, and
//: draws as many as it thinks fill the page. Live hides a link's address, so a
//: list of sources with 600-character addresses was thought seven times taller
//: than it draws: every pass drew a few lines more, the sixth gave up ("Measure
//: loop restarted more than 5 times", or "Viewport failed to stabilize" when no
//: plugin was waiting), and the foot of the page stayed empty until the next
//: scroll. `field` holds the address of every link over `LONG` characters, for the
//: height map to read; `ahead` hides them where the parser has not been.
docMeasureNextFrame.hidden = {
  LONG: 24,

  //: Where the hidden addresses of `text` are, as [from, to] pairs from `at`.
  find(text, at = 0) {
    const found = [];
    for (const m of text.matchAll(/\]\(([^()\s]+)\)/g)) {
      if (m[1].length > docMeasureNextFrame.hidden.LONG) found.push([at + m.index, at + m.index + m[0].length]);
    }
    return found;
  },

  field(CM) {
    if (docMeasureNextFrame.hidden.made) return docMeasureNextFrame.hidden.made;
    const { Decoration } = CM.view;
    const hidden = Decoration.replace({});
    const ranges = (doc, from, to) => docMeasureNextFrame.hidden.find(doc.sliceString(from, to), from).map(([a, b]) => hidden.range(a, b));
    docMeasureNextFrame.hidden.made = CM.state.StateField.define({
      create: (state) => Decoration.set(ranges(state.doc, 0, state.doc.length)),
      update(value, tr) {
        if (!tr.docChanged) return value;
        let next = value.map(tr.changes);
        const doc = tr.state.doc;
        tr.changes.iterChangedRanges((_a, _b, start, end) => {
          const from = doc.lineAt(start).from;
          const to = doc.lineAt(end).to;
          next = next.update({ filterFrom: from, filterTo: to, filter: () => false, add: ranges(doc, from, to) });
        });
        return next;
      },
    });
    return docMeasureNextFrame.hidden.made;
  },

  //: How many characters of a line are hidden.
  within(state, { from, to }) {
    let hidden = 0;
    (docMeasureNextFrame.hidden.made && state.field(docMeasureNextFrame.hidden.made, false))?.between(from, to, (a, b) => { hidden += b - a; });
    return hidden;
  },

  //: Live's `drawn` set with the long addresses past `parsed` hidden as well. A jump
  //: can arrive before the parser does: the lines were drawn whole, ten rows each,
  //: and that height stayed in the map after they had scrolled away. A line the
  //: caret is in keeps its address.
  ahead(drawn, view, parsed) {
    const ahead = view.visibleRanges.filter((r) => r.to > parsed);
    const set = ahead.length && docMeasureNextFrame.hidden.made && view.state.field(docMeasureNextFrame.hidden.made, false);
    if (!set) return drawn;
    const add = [];
    for (const { from, to } of ahead) {
      set.between(Math.max(from, parsed), to, (a, b, value) => {
        const line = view.state.doc.lineAt(a);
        const held = view.hasFocus && view.state.selection.ranges.some((r) => r.from <= line.to && r.to >= line.from);
        if (a >= Math.max(from, parsed) && !held) add.push(value.range(a, b));
      });
    }
    return add.length ? drawn.update({ add, sort: true }) : drawn;
  },

  //: The field joined to what the height map reads (`stateDeco`), and to nothing
  //: else: with it among the visible ranges, Live would draw a line it cuts twice.
  wire(state) {
    if (state.hiddenHeights) return;
    state.hiddenHeights = true;
    const hidden = () => (docMeasureNextFrame.hidden.made && state.state.field(docMeasureNextFrame.hidden.made, false)) || null;
    let own = state.stateDeco;
    let extra = hidden();
    let plain = 0;
    Object.defineProperty(state, "stateDeco", {
      get: () => (extra && !plain ? [...own, extra] : own),
      set: (value) => {
        own = value;
        extra = hidden();
      },
    });
    for (const name of ["computeVisibleRanges", "ensureLineGaps"]) {
      const run = state[name];
      state[name] = function (...args) {
        plain += 1;
        try {
          return run.apply(this, args);
        } finally {
          plain -= 1;
        }
      };
    }
  },
};

//: **A measure that gives up is finished in the next frame, and says why.**
//: CodeMirror stops after six passes with the page part drawn, and its message
//: names nobody. The passes are counted here: a loop that reached the limit is
//: asked for again a frame later (at most `RETRIES` in a row, so one that never
//: settles cannot run for ever) and is a lag log row naming the plugins that
//: asked for a measure inside it (L-documents-227; the plugins here have named
//: classes for it) and the line whose estimate was furthest from what it drew,
//: with the kinds of thing drawn in it. No words of the document are in the row.
docMeasureNextFrame.watch = (view, plugin = {}) => {
  docMeasureNextFrame.hidden.wire(view.viewState);
  if (view.measureWatched) return;
  view.measureWatched = true;
  const PASSES = 6;
  const RETRIES = 10;
  const measure = view.measure;
  const request = view.requestMeasure;
  let asked = null;
  let gaveUp = 0;
  view.requestMeasure = function (spec) {
    if (asked && spec) asked.push(spec.key?.constructor?.name || spec.read?.name || "a plugin");
    return request.call(this, spec);
  };
  view.measure = function (flush) {
    if (asked) return measure.call(this, flush);
    const state = this.viewState;
    const pass = state.measure;
    let passes = 0;
    state.measure = function () {
      passes += 1;
      return pass.call(this);
    };
    asked = [];
    const started = performance.now();
    try {
      return measure.call(this, flush);
    } finally {
      const owners = [...new Set(asked)].join(", ");
      asked = null;
      state.measure = pass;
      if (passes <= PASSES) gaveUp = 0;
      else {
        gaveUp += 1;
        if (gaveUp <= RETRIES) docMeasureNextFrame(plugin, view);
        const why = [owners && `asked again by ${owners}`, docMeasureNextFrame.misjudged(view)].filter(Boolean).join("; ");
        window.lagNote?.("measure", performance.now() - started, `CodeMirror gave up measuring after ${PASSES} passes${why && `: ${why}`}`);
      }
    }
  };
};

//: The drawn line whose height was furthest from its estimate, as one phrase.
docMeasureNextFrame.misjudged = (view) => {
  let worst = null;
  for (const block of view.viewportLineBlocks || []) {
    const guess = view.viewState.heightOracle.heightForLine(block.length - docMeasureNextFrame.hidden.within(view.state, block));
    const off = Math.abs(guess - block.height);
    if (!worst || off > worst.off) worst = { off, guess, block };
  }
  if (!worst || worst.off < 2) return "";
  const { node } = view.domAtPos(worst.block.from);
  const lineEl = node.nodeType === 1 ? node : node.parentElement;
  const names = [...(lineEl?.querySelectorAll("[class]") || [])].map((el) => el.classList[0]);
  const kinds = new Set(names.filter((name) => /^(cm|doc)-/.test(name)));
  const drew = [...kinds].slice(0, 4).join(", ");
  const line = view.state.doc.lineAt(worst.block.from).number;
  const sizes = `drew ${Math.round(worst.block.height)} px for ${Math.round(worst.guess)} expected`;
  return `line ${line} ${sizes}${drew && ` (${drew})`}`;
};
docMeasureNextFrame.plugin = (CM) =>
  (docMeasureNextFrame.mounted ||= CM.view.ViewPlugin.fromClass(
    class DocMeasureWatch {
      constructor(view) {
        docMeasureNextFrame.watch(view, this);
      }
      destroy() {
        this.measureDead = true;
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
        const gutters = view.dom.querySelector(".cm-gutters")?.getBoundingClientRect().right || scroller.left;
        const numbers = view.dom.querySelector(".cm-lineNumbers")?.getBoundingClientRect().right || 0;
        const lineBox = firstLine ? firstLine.getBoundingClientRect() : content;
        return {
          headers,
          top: scroller.top - outer.top,
          left: scroller.left - outer.left,
          width: scroller.right - scroller.left,
          //: Over the gutter too, with the line's own number: the numbers of the lines underneath stood beside it.
          vars: { gutter: gutters - scroller.left, after: numbers ? gutters - numbers : 0, shift: lineBox.left - gutters },
          font: face.font,
          lineHeight: `${lineHeight}px`,
          pad: firstLine ? getComputedStyle(firstLine).paddingLeft : "0px",
        };
      }
      write({ headers, top, left, width, font, lineHeight, pad, vars }) {
        const key = headers.map((h) => h.line).join(",");
        this.dom.classList.toggle("hidden", !headers.length);
        Object.assign(this.dom.style, { top: `${top}px`, left: `${left}px`, width: `${width}px`, font, lineHeight });
        this.dom.style.setProperty("--sticky-pad", pad);
        for (const [name, px] of Object.entries(vars)) this.dom.style.setProperty(`--sticky-${name}`, `${px}px`);
        if (key === this.key) return;
        this.key = key;
        this.dom.replaceChildren(...headers.map((h) => docStickyScroll.line(h.line, this.view.state.doc, vars.gutter > 0)));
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

//: One pinned line: its number, and its words indented as the lines under it are drawn, 2em a step (`docIndentGuides`).
docStickyScroll.line = (at, doc, numbered) => {
  const row = document.createElement("div");
  row.className = "cm-sticky-line";
  const number = document.createElement("span");
  number.className = "cm-sticky-number";
  number.textContent = numbered ? at + 1 : "";
  const said = doc.line(at + 1).text;
  const unit = docFileType().indent || "  ";
  const steps = unit === "\t" ? 0 : Math.floor(/^ */.exec(said)[0].length / unit.length);
  const words = document.createElement("span");
  words.className = "cm-sticky-text";
  words.textContent = said.slice(steps * unit.length);
  words.style.setProperty("--sticky-steps", steps);
  row.append(number, words);
  row.title = `Go to line ${at + 1}`;
  row.addEventListener("mousedown", (event) => {
    event.preventDefault();
    jumpToDocLine(at);
  });
  return row;
};

//: What a jump leaves clear: the pinned lines at the top, and the panel at the foot where it is a sheet over the code (a phone):
//: "Line 7" in the output went to a line behind the output.
docStickyScroll.margins = (view) => {
  const panel = docRun?.view === view ? docRun.dom : null;
  return {
    top: view.dom.querySelector(":scope > .cm-sticky:not(.hidden)")?.offsetHeight || 0,
    bottom: panel && getComputedStyle(panel).position === "absolute" ? panel.offsetHeight : 0,
  };
};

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

function docShowReferences(act = (names) => names.list()) {
  lazyScript("/js/documents-code-names.js").then((ok) => (ok ? act(window.docNames) : toast("That did not load. Try again.", "info")));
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
  if (frame && frame.isConnected && !docRunSelectFrame.stale(frame)) return frame;
  frame?.remove();
  frame = document.createElement("iframe");
  frame.hidden = true;
  frame.setAttribute("aria-hidden", "true");
  frame.setAttribute("sandbox", "allow-scripts");
  frame.setAttribute("allow", "cross-origin-isolated");
  frame.title = "The Python runner";
  frame.dataset.runner = DOC_RUN_SANDBOX_PY_URL;
  frame.mmReady = false;
  frame.mmAsked = performance.now();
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
  if (own.dataset.runner !== runner || docRunSelectFrame.stale(own)) {
    own.mmReady = false;
    own.mmAsked = performance.now();
    own.dataset.runner = runner;
    own.src = runner;
  }
}

//: A runner's page that never said it was ready (the app was out of reach) is asked for again by the next run: it was waited on
//: until a reload, every run ending as a script that ran too long (blind test, 2026-12-22).
docRunSelectFrame.stale = (frame) => !frame.mmReady && performance.now() - (frame.mmAsked || 0) > 5000;
docRunSelectFrame.lost = () => {
  docRunRow("error", "The runner did not load. Check the connection to the app and run again.", null);
  docRunStop("Not run.");
  docRun.pending = null;
};
//: A promise nobody caught ends a script as an error does, though the browser lets its timers go on.
docRunSelectFrame.ended = () => (docRun.rejected === docRun.id ? "Stopped by an error." : "Finished.");
docRunSelectFrame.rejected = () => {
  docRun.rejected = docRun.id;
  if (!docRun.running && !docRun.tests) docRunSetStatus(docRunSelectFrame.ended(), false);
};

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

//: F2, VS Code's rename symbol: every use of the name at the caret becomes the new one, in one undo step.
docShowReferences.rename = () => docShowReferences((names) => names.rename());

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
