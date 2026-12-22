// documents-code-names.js: which uses of a word are the same name (Rename, F2; Find uses, Shift+F12). Loaded on the first press.
//: A word spelled alike is not the same name: F2 on a method renamed a loop's variable and left the method's own calls
//: (blind test, 2026-12-22). JavaScript, TypeScript and Python are read by scope; another language takes every use.
(() => {
  "use strict";

  const MEMBER = ".";
  const key = (scope) => (scope ? `${scope.from}:${scope.to}:${scope.name}` : "");
  const upTo = (node, test) => {
    let at = node;
    while (at.parent && !test.test(at.name)) at = at.parent;
    return at;
  };

  //: JavaScript and TypeScript. `scope` is where a definition is seen, or null for a node that defines nothing;
  //: `member` a property's name; `how` what a rename writes when the use is a short form of two names.
  const JS_NAME = /^(VariableName|VariableDefinition|TypeName|TypeDefinition|JSXIdentifier)$/;
  const JS_PROPERTY = /^(Private)?Property(Name|Definition)$/;
  const JS_BLOCK = /^(Script|Block|SwitchBody|ForStatement|CatchClause)$/;
  const JS_FUNCTION = /^(Script|FunctionDeclaration|FunctionExpression|ArrowFunction|MethodDeclaration|Property)$/;
  const JS_NAMED = /^(Ambient)?(Function|Class|TypeAlias|Interface|Enum|Namespace)\w*Declaration$/;

  function jsScope(node) {
    let child = node;
    for (let at = node.parent; at; child = at, at = at.parent) {
      if (JS_NAMED.test(at.name)) return upTo(at.parent, JS_BLOCK);
      if (/^(Function|Class)Expression$/.test(at.name)) return at;
      if (/^(Type)?ParamList$/.test(at.name)) return at.parent;
      if (at.name === "ImportDeclaration") return upTo(at, /^Script$/);
      if (at.getChild("var") && child.name !== "Block") return upTo(at, JS_FUNCTION);
      if (JS_BLOCK.test(at.name)) return at;
    }
    return null;
  }

  function jsUse(node) {
    const parent = node.parent;
    const before = node.prevSibling?.name;
    const after = node.nextSibling?.name;
    if (JS_PROPERTY.test(node.name)) {
      const short = node.name === "PropertyDefinition" && parent.name === "Property" && parent.lastChild.from === node.from;
      return { member: true, read: short, how: short ? "property" : "" };
    }
    if (!JS_NAME.test(node.name)) return null;
    //: The other file's name for it, not this one's.
    if (parent.name === "ImportGroup" && after === "as") return null;
    if (parent.name === "ExportGroup" && (before === "as" || parent.parent.getChild("from"))) return null;
    if (parent.name === "ExportGroup") return { read: true, how: after === "as" ? "" : "export" };
    if (!node.name.endsWith("Definition")) return { read: true };
    const short = parent.name === "PatternProperty" && parent.firstChild.from === node.from;
    const how = short ? "property" : parent.name === "ImportGroup" && before !== "as" ? "import" : "";
    //: `constructor(private name)` makes a field as well as a parameter.
    const field = parent.name === "ParamList" && /^(Privacy|readonly)$/.test(before || "");
    return { scope: jsScope(node), member: short, field, how };
  }

  //: Python. A name made in a class's own body is reached with a dot, so it is a member.
  const PY_SCOPE = /^(Script|FunctionDefinition|LambdaExpression|ClassDefinition|\w*ComprehensionExpression)$/;

  //: Whether the walk back from `node` meets `stop` before `past`.
  function comesAfter(node, stop, past) {
    for (let at = node.prevSibling; at; at = at.prevSibling) {
      if (at.name === stop) return true;
      if (at.name === past) return false;
    }
    return false;
  }

  const comesLater = (node, name) => {
    for (let at = node.nextSibling; at; at = at.nextSibling) if (name.test(at.name)) return true;
    return false;
  };

  //: The last word of `a as b`, and a name after `import` that no `as` renames.
  const pyImports = (at, before) => before === "as" || (before !== "." && at.nextSibling?.name !== "as" && comesAfter(at, "import"));

  function pyDefines(node) {
    let at = node;
    while (/^(Tuple|Array|Parenthesized)Expression$/.test(at.parent.name)) at = at.parent;
    const parent = at.parent;
    const before = at.prevSibling?.name;
    switch (parent.name) {
      case "FunctionDefinition":
      case "ClassDefinition":
        return parent.getChild("VariableName")?.from === node.from ? parent.parent : null;
      case "ParamList":
        return before === "AssignOp" ? null : parent.parent;
      case "AssignStatement":
        return comesLater(at, /^(AssignOp|TypeDef)$/) ? parent : null;
      case "UpdateStatement":
      case "NamedExpression":
        return parent.firstChild.from === at.from ? parent : null;
      case "WithStatement":
      case "TryStatement":
        return before === "as" ? parent : null;
      case "ImportStatement":
        return pyImports(at, before) ? parent : null;
      default:
        return /^ForStatement$|ComprehensionExpression$/.test(parent.name) && comesAfter(at, "for", "in") ? parent : null;
    }
  }

  function pyUse(node, outside) {
    if (node.name === "PropertyName") return { member: true };
    if (node.name !== "VariableName") return null;
    const parent = node.parent;
    if (parent.name === "ArgList" && node.nextSibling?.name === "AssignOp") return { keyword: parent.parent.firstChild };
    const from = pyDefines(node);
    if (!from) return parent.name === "ImportStatement" ? null : { read: true };
    let scope = upTo(from, PY_SCOPE);
    if (parent.name === "NamedExpression") while (/ComprehensionExpression$/.test(scope.name)) scope = upTo(scope.parent, PY_SCOPE);
    //: `global name` and `nonlocal name` say it is made further out.
    const said = outside.get(key(scope));
    if (said) scope = upTo(scope.parent, said === "global" ? /^Script$/ : /^(Script|FunctionDefinition)$/);
    if (scope.name === "ClassDefinition") return { member: true, read: true };
    const how = parent.name === "ImportStatement" && node.prevSibling?.name !== "as" ? "import" : "";
    return { scope, how, called: parent.name === "ParamList" ? scope : null };
  }

  function pyOutside(places) {
    const outside = new Map();
    for (const { node } of places) {
      if (node.parent?.name === "ScopeStatement") outside.set(key(upTo(node, PY_SCOPE)), node.parent.firstChild.name);
    }
    return outside;
  }

  //: What a keyword argument's call names: `f(name=1)` is f's parameter, `A(name=1)` its `__init__`'s.
  function pyCalled(scope, text) {
    const named = text(scope.getChild("VariableName"));
    const holder = named === "__init__" ? upTo(scope, /^ClassDefinition$/) : scope;
    return text(holder.getChild("VariableName"));
  }

  //: The uses of the name at `at`, each `{ from, to, how, name }`; [] with no name there.
  function uses(CM, state, ext, at) {
    const word = docWordAt(state, at);
    if (!word) return [];
    const found = docReferencesOf(CM, state, word.name);
    const text = (node) => (node ? state.doc.sliceString(node.from, node.to) : "");
    if (!["js", "ts", "py"].includes(ext)) {
      const member = (ref) => state.doc.sliceString(ref.from - 1, ref.from) === ".";
      return found.filter((ref) => member(ref) === member(word)).map((ref) => ({ ...ref, how: "", name: word.name }));
    }
    const tree = CM.language.ensureSyntaxTree(state, state.doc.length, 200) || CM.language.syntaxTree(state);
    const places = found.map((ref) => ({ ...ref, node: tree.resolveInner(ref.from, 1) }));
    const outside = ext === "py" ? pyOutside(places) : null;
    for (const place of places) place.use = ext === "py" ? pyUse(place.node, outside) : jsUse(place.node);
    const kept = places.filter((place) => place.use);
    const scopes = new Set(kept.map(({ use }) => key(use.scope)).filter(Boolean));
    //: The innermost scope around a use that makes the name; "" for a name this file never makes.
    const seen = (node) => {
      for (let up = node.parent, own = true; up; up = up.parent) {
        if (scopes.has(key(up))) return key(up);
        if (own && up.name === "ClassDefinition" && kept.some(({ node: n, use }) => use.member && use.read && key(upTo(n.parent, PY_SCOPE)) === key(up))) return MEMBER;
        if (/^(FunctionDefinition|LambdaExpression)$/.test(up.name)) own = false;
      }
      return "";
    };
    const called = new Map(kept.filter(({ use }) => use.called).map(({ use }) => [pyCalled(use.called, text), key(use.called)]));
    for (const place of kept) {
      const { use, node } = place;
      place.names = new Set();
      if (use.member) place.names.add(MEMBER);
      if (use.scope) place.names.add(key(use.scope));
      if (use.read && !(ext === "py" && use.member)) place.names.add(seen(node));
      if (use.keyword) place.names.add(called.get(/[\w]+$/.exec(text(use.keyword))?.[0]) ?? "keyword");
    }
    const here = kept.find((place) => place.from === word.from);
    if (!here) return [];
    //: On a short form (`{ name }`) the caret is on the variable; the property when there is none.
    const wanted = new Set([[...here.names].reverse().find((name) => name && name !== MEMBER) ?? (here.names.has(MEMBER) ? MEMBER : "")]);
    if (kept.some(({ use, names }) => use.field && (wanted.has(MEMBER) || [...names].some((name) => wanted.has(name))))) {
      for (const { use } of kept) if (use.field) wanted.add(key(use.scope)).add(MEMBER);
    }
    return kept
      .filter(({ names }) => [...names].some((name) => wanted.has(name)))
      .map(({ from, to, use, names }) => {
        const both = [...names].every((name) => wanted.has(name));
        const how = use.how === "property" ? (both ? "" : wanted.has(MEMBER) ? "value" : "key") : use.how || "";
        return { from, to, how, name: word.name };
      });
  }

  //: The edit that renames them. A short form keeps its other half: `{ a }` becomes `{ a: b }`.
  const written = { "": (old, next) => next, key: (old, next) => `${old}: ${next}`, value: (old, next) => `${next}: ${old}`, import: (old, next) => `${old} as ${next}`, export: (old, next) => `${next} as ${old}` };
  const changes = (refs, next) => refs.map(({ from, to, how, name }) => ({ from, to, insert: written[how](name, next) }));

  const RESERVED = new Set(("break case catch class const continue debugger default delete do else enum export extends false finally for function if import in " +
    "instanceof new null return super switch this throw true try typeof var void while with yield let static await " +
    "None True False and as assert async def del elif except from global is lambda nonlocal not or pass raise").split(" "));

  //: The uses of the name at the caret, or null when the caret is on none (said).
  function atCaret() {
    const view = docCmView;
    if (!window.CM6 || !view) return null;
    const at = view.state.selection.main.head;
    const refs = uses(window.CM6, view.state, docFileType().ext, at);
    if (!refs.length) toast("Put the caret on a name first.", "info");
    return refs.length ? { view, at, refs, name: refs[0].name } : null;
  }

  //: Shift+F12: every use in a menu at the name, each row the line and a jump. One row per line: two uses on a line were
  //: two identical rows (L-documents-2129); the row goes to the first.
  function list() {
    const found = atCaret();
    if (!found) return;
    const { view, at, refs, name } = found;
    const lines = new Set();
    const firsts = refs.filter((ref) => {
      const n = view.state.doc.lineAt(ref.from).number;
      return lines.has(n) ? false : lines.add(n);
    });
    const rows = firsts.slice(0, 200).map((ref) => {
      const line = view.state.doc.lineAt(ref.from);
      return {
        label: `ph:arrow-right Line ${line.number}: ${line.text.trim().slice(0, 70)}`,
        title: `Go to this use of ${name}`,
        run: () => {
          view.dispatch({ selection: { anchor: ref.from, head: ref.to }, scrollIntoView: true });
          view.focus();
        },
      };
    });
    const point = view.coordsAtPos(at) || view.contentDOM.getBoundingClientRect();
    openMenuAtPoint(rows, `${nounCount(refs.length, "use")} of ${name}`, point.left, point.bottom, view.contentDOM, "start");
  }

  //: F2: a new name for every use of the one at the caret, in one undo step (L-documents-168).
  async function rename() {
    const found = atCaret();
    if (!found) return;
    const { view, refs, name } = found;
    const next = ((await promptDialog(`Rename ${name} in ${nounCount(refs.length, "place")}`, name, {
      required: true,
      confirmLabel: "Rename",
      check: (typed) => (!/^[A-Za-z_$][\w$]*$/.test(typed)
        ? "A name starts with a letter, _ or $ and holds only letters, digits, _ and $."
        : RESERVED.has(typed) ? `${typed} is a reserved word.` : ""),
    })) || "").trim();
    if (!next || next === name) return;
    view.dispatch({ changes: changes(refs, next), userEvent: "input.rename" });
    view.focus();
    toast(`Renamed ${nounCount(refs.length, "use")} of ${name} to ${next}.`);
  }

  window.docNames = { uses, changes, list, rename };
})();
