// Names a frontend file uses outside the function that declares them: what is left when a piece of a function is moved
// out and one of its locals is not handed over. Node's own copy of acorn reads the files, so there is nothing to install:
// A name that is called and declared nowhere at all is told too.
//   node --expose-internals tests/undefined_names.js frontend/js
const fs = require("fs");
const path = require("path");
const acorn = require("internal/deps/acorn/acorn/dist/acorn");

const FUNCTION = /Function/;
const names = (node, out = []) => {
  if (!node) return out;
  if (node.type === "Identifier") out.push(node.name);
  else if (node.type === "ObjectPattern") node.properties.forEach((p) => names(p.value || p.argument, out));
  else if (node.type === "ArrayPattern") node.elements.forEach((e) => names(e, out));
  else if (node.type === "AssignmentPattern") names(node.left, out);
  else if (node.type === "RestElement") names(node.argument, out);
  return out;
};
const children = (node) => Object.entries(node).flatMap(([key, value]) =>
  [value].flat().filter((n) => n && typeof n.type === "string").map((n) => [key, n]));

function read(file, text) {
  const isModule = /^(?:import|export) |\bimport\.meta\b/m.test(text);
  const tree = acorn.parse(text, { ecmaVersion: "latest", sourceType: isModule ? "module" : "script", locations: true });
  const top = { own: new Set(), up: null, fn: true };
  const locals = new Set();
  const uses = [];
  const guarded = new Set(); // `if (typeof f === "function") f()`: a piece that may not be loaded
  const reach = (scope) => { while (!scope.fn) scope = scope.up; return scope; };
  const add = (scope, name) => { scope.own.add(name); if (scope !== top) locals.add(name); };
  const visit = (node, scope, key, parent) => {
    const type = node.type;
    if (type === "Identifier") {
      const label = /^(?:LabeledStatement|BreakStatement|ContinueStatement|MetaProperty|ImportSpecifier|ExportSpecifier)$/.test(parent.type);
      const property = (key === "property" || key === "key") && !parent.computed;
      const asked = parent.type === "UnaryExpression" && parent.operator === "typeof";
      if (asked) guarded.add(node.name);
      if (!label && !property && !asked) uses.push([node.name, scope, node.loc.start.line, key === "callee" && parent.type === "CallExpression"]);
      return;
    }
    if (type === "FunctionDeclaration" || type === "ClassDeclaration") { if (node.id) add(scope, node.id.name); }
    if (type === "VariableDeclaration") for (const d of node.declarations) names(d.id).forEach((n) => add(node.kind === "var" ? reach(scope) : scope, n));
    if (/^Import.*Specifier$/.test(type)) add(scope, node.local.name);
    let inner = scope;
    if (FUNCTION.test(type)) {
      inner = { own: new Set(["arguments"]), up: scope, fn: true };
      if (type === "FunctionExpression" && node.id) inner.own.add(node.id.name);
      node.params.forEach((p) => names(p).forEach((n) => add(inner, n)));
    } else if (/^(?:BlockStatement|For.*|SwitchStatement|CatchClause|StaticBlock|ClassExpression)$/.test(type)) {
      inner = { own: new Set(), up: scope, fn: type === "StaticBlock" };
      if (type === "CatchClause") names(node.param).forEach((n) => add(inner, n));
      if (type === "ClassExpression" && node.id) inner.own.add(node.id.name);
    }
    for (const [k, child] of children(node)) if (!(k === "id" && child.type === "Identifier")) visit(child, inner, k, node);
  };
  visit(tree, top, "", tree);
  return { file, top, locals, uses, guarded };
}

//: The browser's own functions node has not got. Any other name that is called is declared in a file here, or is gone:
//: a merge took both of two like copies of `noteClampRefit` out, and each side had dropped only one.
const BROWSER = new Set(("cancelAnimationFrame cancelIdleCallback close createImageBitmap getSelection importScripts matchMedia " +
  "registerProcessor").split(" "));

const dir = process.argv[2];
const texts = fs.readdirSync(dir).filter((f) => f.endsWith(".js")).map((f) => [f, fs.readFileSync(path.join(dir, f), "utf8")]);
const files = texts.map(([f, text]) => read(f, text));
const shared = new Set(files.flatMap((f) => [...f.top.own]));
//: What a file puts on `window` by hand is everyone's too.
for (const [, text] of texts) {
  for (const m of text.matchAll(/(?:window|globalThis|self)\.([\w$]+)\s*(?:\|\||\?\?)?=[^=]/g)) shared.add(m[1]);
  for (const m of text.matchAll(/(?:Object\.assign|Object\.defineProperties|\w+)\((?:window|globalThis|self), \{([^]*?)\}\)/g)) for (const w of m[1].matchAll(/[\w$]+/g)) shared.add(w[0]);
  //: `for (const [name, get, set] of [["docs", () => docs, ...]])`: a lazy file's own state, read by the files beside it.
  for (const m of text.matchAll(/\["([\w$]+)", \(\) => \1\b/g)) shared.add(m[1]);
  for (const m of text.matchAll(/defineProperty\((?:window|globalThis|self), "([\w$]+)"/g)) shared.add(m[1]);
}
for (const { file, locals, uses, guarded } of files) {
  for (const [name, from, line, called] of uses) {
    if (!(called || locals.has(name)) || shared.has(name) || name in globalThis || (called && (BROWSER.has(name) || guarded.has(name)))) continue;
    let scope = from;
    while (scope && !scope.own.has(name)) scope = scope.up;
    if (!scope) console.log(`${file}:${line} ${name}`);
  }
}
