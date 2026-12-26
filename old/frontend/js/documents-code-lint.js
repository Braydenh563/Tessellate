// documents-code-lint.js: lint for .js, .ts and .py documents (DOCUMENTS_PLAN 25 row 4, L-documents-50).
//
// **Loaded on the first check of such a file**, by `lazyScript` in documents-code.js, which then calls
// `DOC_LINT_CONFIG.codeLint` (a field of an existing const, so the shared scope gains no name and the boot
// bundle gains no bytes).
//
// **JavaScript and TypeScript: a small in-house pass over CodeMirror's own parse tree**, run only on text the
// tree already calls valid, so it never underlines a half-typed line. No eslint: it is MIT but 3 MB of rules
// and a parser that CodeMirror already has. The rules are the ones that are nearly always a mistake: a
// duplicate key in an object, an assignment where a condition goes, code after a return, a duplicate `case`,
// a comparison with NaN (never true), and a `typeof` compared with a word it never gives.
//
// **Python: Ruff** (`@astral-sh/ruff-wasm-web`, MIT), the optional "Python lint (Ruff)" extra. Its 10 MB wasm is
// over the 5 MB line for vendoring, so it is downloaded on an Install click and served from the data folder
// (`/documents/ruff/`), then imported here on the first Python check. The rules E4, E7, E9 and F (syntax, imports,
// undefined names) run; its own fix is offered where it has one. Not installed: no underlines and no request
// more than once in half a minute.
(() => {
  const LEVELS = { warning: "warning", error: "error" };
  const TYPEOF = new Set(["undefined", "object", "boolean", "number", "bigint", "string", "symbol", "function"]);
  const NEVER_RETURNS = new Set(["ReturnStatement", "ThrowStatement", "BreakStatement", "ContinueStatement"]);
  const TEST_PARENT = new Set(["IfStatement", "WhileStatement", "DoStatement"]);

  const found = (out, from, to, message, key) => out.push({ from, to: Math.max(to, from + 1), severity: LEVELS.warning, source: "Lint", message, key });

  function js(CM, state) {
    const tree = CM.language.syntaxTree(state);
    const out = [];
    const text = (n) => state.sliceDoc(n.from, n.to);
    const keyOf = (prop) => {
      const first = prop.firstChild;
      if (!first || first.name === "[" || first.name === "Spread") return null;
      if (first.name === "PropertyDefinition") return text(first);
      if (first.name === "String") return text(first).slice(1, -1);
      return null;
    };
    const isNumberOrString = (n) => n && (n.name === "Number" || n.name === "String");
    tree.iterate({
      enter(ref) {
        const name = ref.name;
        if (name === "ObjectExpression") {
          const seen = new Map();
          for (let c = ref.node.firstChild; c; c = c.nextSibling) {
            if (c.name !== "Property") continue;
            const key = keyOf(c);
            if (key === null) continue;
            //: A getter and a setter share a name on purpose; the word before the name says which.
            const kind = /^\s*(get|set)\s/.exec(state.sliceDoc(c.from, c.to).slice(0, 5))?.[1] || "";
            const id = `${kind}:${key}`;
            if (seen.has(id)) found(out, c.from, c.from + (c.firstChild ? c.firstChild.to - c.from : 1), `Duplicate key “${key}”: the later value replaces the earlier one`, "dup-key");
            else seen.set(id, true);
          }
        //: The name first: `ref.node` builds a node object, and asking every
        //: node for its parent was most of the walk (L-timeline-21).
        } else if (name === "ParenthesizedExpression" && TEST_PARENT.has(ref.node.parent?.name)) {
          //: `if (a = b)`; one more pair of parentheses, `if ((a = b))`, is the usual way to say it is meant.
          const inner = ref.node.firstChild?.nextSibling;
          if (inner && inner.name === "AssignmentExpression" && inner.getChild("Equals")) {
            found(out, inner.from, inner.to, "An assignment where a condition goes: did you mean ===? Wrap it in another pair of parentheses if it is meant", "assign-in-test");
          }
        } else if (name === "Block" || name === "SwitchBody") {
          let dead = false;
          for (let c = ref.node.firstChild; c; c = c.nextSibling) {
            if (c.name === "{" || c.name === "}" || c.name === "CaseLabel" || c.name === "DefaultLabel" || c.name === "LineComment" || c.name === "BlockComment") {
              //: A label starts reachable code again.
              if (c.name === "CaseLabel" || c.name === "DefaultLabel") dead = false;
              continue;
            }
            if (dead && c.name !== "FunctionDeclaration" && c.name !== "ClassDeclaration" && c.name !== "EmptyStatement") {
              found(out, c.from, c.to, "This code can never run: the statement above it leaves the block", "unreachable");
              dead = false;
            }
            if (NEVER_RETURNS.has(c.name)) dead = true;
          }
          if (name === "SwitchBody") {
            const seen = new Set();
            for (let c = ref.node.firstChild; c; c = c.nextSibling) {
              if (c.name !== "CaseLabel") continue;
              const label = state.sliceDoc(c.from, c.to).replace(/^case\s*/, "").replace(/\s*:$/, "");
              if (seen.has(label)) found(out, c.from, c.to, `Duplicate case ${label}: the earlier one runs`, "dup-case");
              else seen.add(label);
            }
          }
        } else if (name === "BinaryExpression") {
          const op = ref.node.getChild("CompareOp");
          if (!op || !/^[!=]=/.test(text(op))) return;
          const left = ref.node.firstChild;
          const right = op.nextSibling;
          if (!left || !right) return;
          const isNaN = (n) => n.name === "VariableName" && text(n) === "NaN";
          if (isNaN(left) || isNaN(right)) found(out, ref.from, ref.to, "Nothing equals NaN, not even NaN: use Number.isNaN(x)", "nan-compare");
          const typeofSide = left.name === "UnaryExpression" && /^typeof\b/.test(text(left)) ? right : right.name === "UnaryExpression" && /^typeof\b/.test(text(right)) ? left : null;
          if (typeofSide && typeofSide.name === "String" && !TYPEOF.has(text(typeofSide).slice(1, -1))) {
            found(out, typeofSide.from, typeofSide.to, `typeof never gives ${text(typeofSide)}: it gives one of ${[...TYPEOF].join(", ")}`, "typeof-word");
          }
          if (isNumberOrString(left) && isNumberOrString(right) && text(left) === text(right)) found(out, ref.from, ref.to, "Both sides are the same value, so this is always the same answer", "self-compare");
        }
      },
    });
    return out;
  }

  //: Ruff, loaded once. `ready` is whether the extra is installed: a yes is kept, a no is asked again after half a minute.
  const RUFF = { mod: null, workspace: null, loading: null, asked: 0, ready: false };

  //: `fresh`: a press of Format asks again, so an install just made counts at once.
  async function ruffReady(fresh = false) {
    if (RUFF.workspace) return true;
    if (!RUFF.ready) {
      if (!fresh && Date.now() - RUFF.asked < 30000) return false;
      RUFF.asked = Date.now();
      const body = await apiJson("/extras?sizes=false", { silent: true }).catch(() => null);
      RUFF.ready = Boolean(body?.extras?.find((e) => e.id === "ruff")?.installed);
      if (!RUFF.ready) return false;
    }
    RUFF.loading = RUFF.loading || (async () => {
      const mod = await DOC_LINT_CONFIG.codeLint.load();
      RUFF.mod = mod;
      RUFF.workspace = new mod.Workspace({ lint: { select: ["E4", "E7", "E9", "F"] } }, mod.PositionEncoding.Utf16);
    })().catch(() => {
      //: A load that failed is forgotten so the next check tries again, a half minute on.
      RUFF.loading = null;
      RUFF.ready = false;
    });
    await RUFF.loading;
    return Boolean(RUFF.workspace);
  }

  async function py(CM, state) {
    if (!(await ruffReady())) return [];
    let rows;
    try {
      rows = RUFF.workspace.check(docStr(state.doc));
    } catch {
      return [];
    }
    const doc = state.doc;
    const at = (loc) => {
      const row = Math.min(Math.max(loc.row, 1), doc.lines);
      const line = doc.line(row);
      return Math.min(line.from + Math.max(loc.column - 1, 0), line.to);
    };
    return rows.slice(0, 100).map((r) => {
      const from = at(r.start_location);
      const to = Math.max(at(r.end_location), from + 1);
      const edits = r.fix ? r.fix.edits.map((e) => ({ from: at(e.location), to: at(e.end_location), insert: e.content || "" })) : [];
      const label = r.fix && r.fix.message ? r.fix.message : "Apply Ruff's fix";
      return {
        from,
        to: Math.min(to, doc.length),
        severity: r.code && /^(E9|F82|F63|F7)/.test(r.code) ? "error" : "warning",
        source: r.code ? `Ruff ${r.code}` : "Ruff",
        message: r.message,
        key: `ruff:${r.code}`,
        actions: edits.length
          ? [{ name: label, apply: (view, start) => view.dispatch({ changes: edits.map((e) => ({ from: e.from + (start - from), to: e.to + (start - from), insert: e.insert })) }) }]
          : [],
      };
    });
  }

  //: Ruff's own formatter, once `ready` said yes: a whole file, or whole lines of one. The wasm has no range
  //: format, so an indented selection is moved to the margin, formatted and moved back.
  function format(text, unit) {
    const lines = text.split("\n");
    const lead = /^[ \t]*/.exec(lines.find((line) => line.trim()) || "")[0];
    if (lines.some((line) => line.trim() && !line.startsWith(lead))) return { error: "Not formatted: the selection is not whole statements." };
    const flat = lines.map((line) => line.slice(lead.length)).join("\n");
    const style = unit === "\t" ? { "indent-style": "tab" } : {};
    const workspace = new RUFF.mod.Workspace({ "indent-width": unit === "\t" ? 4 : unit.length, format: style }, RUFF.mod.PositionEncoding.Utf16);
    let out;
    try {
      out = workspace.format(flat);
    } catch (error) {
      return { error: `Not formatted: ${String(error?.message || error).replace(/\.$/, "")}.` };
    } finally {
      workspace.free();
    }
    if (!flat.endsWith("\n")) out = out.replace(/\n$/, "");
    if (!lead) return { text: out };
    //: Two blank lines are the rule at the margin only; inside a block it is one.
    return { text: out.replace(/\n{3,}/g, "\n\n").split("\n").map((line) => (line ? lead + line : line)).join("\n") };
  }

  //: A dynamic import is the one way a classic script reaches a module; the path is this server's own. A field
  //: so a test can hand over a stand-in for the 10 MB wasm.
  async function load() {
    const mod = await import("/documents/ruff/ruff_wasm.js");
    await mod.default({ module_or_path: "/documents/ruff/ruff_wasm_bg.wasm" });
    return mod;
  }

  //: **A misspelt CSS property parses** (`paddding: 4px`), so the tree says
  //: nothing; the browser knows its own names. An at-rule's descriptors, custom
  //: properties and vendor prefixes are left alone.
  function cssNames(CM, state) {
    const found = [];
    CM.language.syntaxTree(state).iterate({
      enter: (node) => {
        if (node.name === "AtRule" || found.length >= 50) return false;
        if (node.name !== "PropertyName") return true;
        const name = state.doc.sliceString(node.from, node.to);
        if (!name.startsWith("-") && !CSS.supports(name, "initial")) {
          found.push({ from: node.from, to: node.to, severity: "warning", message: `“${name}” is not a CSS property this browser knows` });
        }
        return true;
      },
    });
    return found;
  }

  DOC_LINT_CONFIG.codeLint = { js, py, css: cssNames, load, ready: ruffReady, format };
})();
