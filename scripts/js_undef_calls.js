// Calls to a function another file defines but the caller cannot see (L-documents-2120).
// Run: node --expose-internals scripts/js_undef_calls.js < {"files":[...],"visible":[...]}
// Uses the acorn bundled with node, so there is no npm dependency. Prints JSON {file: [[line, name]]}.
const acorn = require("internal/deps/acorn/acorn/dist/acorn");
const fs = require("fs");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const visible = new Set(input.visible || []);
const parsed = {};
const declared = new Set(); // every function name any file declares anywhere
function patNames(p, out) {
  if (!p) return;
  if (p.type === "Identifier") out.add(p.name);
  else if (p.type === "ObjectPattern") p.properties.forEach((q) => patNames(q.type === "Property" ? q.value : q.argument, out));
  else if (p.type === "ArrayPattern") p.elements.forEach((q) => patNames(q, out));
  else if (p.type === "RestElement") patNames(p.argument, out);
  else if (p.type === "AssignmentPattern") patNames(p.left, out);
}
function kids(n) {
  const out = [];
  for (const k in n) {
    if (k === "type" || k === "start" || k === "end" || k === "loc") continue;
    const v = n[k];
    if (Array.isArray(v)) v.forEach((c) => c && typeof c.type === "string" && out.push(c));
    else if (v && typeof v.type === "string") out.push(v);
  }
  return out;
}
function hoisted(n, out, top) { // var and function declarations, not crossing functions
  if (!n) return;
  if (n.type === "VariableDeclaration" && n.kind === "var") n.declarations.forEach((d) => patNames(d.id, out));
  if (n.type === "FunctionDeclaration") { out.add(n.id.name); if (!top) return; }
  if (/Function/.test(n.type) && !top) return;
  kids(n).forEach((c) => hoisted(c, out, false));
}
function direct(list, out) { // let, const, class, function directly in a block
  for (const s of list) {
    if (s.type === "VariableDeclaration" && s.kind !== "var") s.declarations.forEach((d) => patNames(d.id, out));
    else if (s.type === "ClassDeclaration" || s.type === "FunctionDeclaration") out.add(s.id.name);
  }
}
const has = (sc, n) => { for (; sc; sc = sc.up) if (sc.names.has(n)) return true; return false; };
function walk(n, sc, hits) {
  let here = sc;
  const t = n.type;
  if (/^Function/.test(t) || t === "ArrowFunctionExpression") {
    const names = new Set();
    n.params.forEach((p) => patNames(p, names));
    if (n.id && t !== "FunctionDeclaration") names.add(n.id.name);
    names.add("arguments");
    if (n.body.type === "BlockStatement") { hoisted(n.body, names, true); direct(n.body.body, names); }
    here = { names, up: sc };
    n.params.forEach((p) => walk(p, here, hits));
    walk(n.body, here, hits);
    return;
  }
  if (t === "ClassExpression" && n.id) here = { names: new Set([n.id.name]), up: sc };
  if (t === "Program" || t === "BlockStatement" || t === "StaticBlock") {
    const names = new Set();
    direct(n.body, names);
    if (t === "Program") hoisted(n, names, true);
    here = { names, up: sc };
  } else if (t === "SwitchStatement") {
    const names = new Set();
    n.cases.forEach((c) => direct(c.consequent, names));
    here = { names, up: sc };
  } else if (t === "ForStatement" || t === "ForInStatement" || t === "ForOfStatement") {
    const names = new Set();
    const i = n.init || n.left;
    if (i && i.type === "VariableDeclaration") i.declarations.forEach((d) => patNames(d.id, names));
    here = { names, up: sc };
  } else if (t === "CatchClause") {
    const names = new Set();
    patNames(n.param, names);
    here = { names, up: sc };
  }
  if (t === "CallExpression" && n.callee.type === "Identifier") {
    const name = n.callee.name;
    if (!has(here, name) && !visible.has(name) && declared.has(name)) hits.push([n.loc.start.line, name]);
  }
  kids(n).forEach((c) => walk(c, here, hits));
}
const isWin = (o) => o && o.type === "Identifier" && (o.name === "window" || o.name === "globalThis" || o.name === "self");
function exportsOf(n) { // names put on window: Object.assign(window, {...}), window.X = ...
  if (n.type === "CallExpression" && n.callee.type === "MemberExpression" && n.callee.object.name === "Object" && n.callee.property.name === "assign" && isWin(n.arguments[0])) {
    n.arguments.slice(1).forEach((a) => a.type === "ObjectExpression" && a.properties.forEach((q) => q.key && visible.add(q.key.name || q.key.value)));
  }
  if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && isWin(n.left.object)) visible.add(n.left.property.name || n.left.property.value);
  kids(n).forEach(exportsOf);
}
function allFns(n) { if (n.type === "FunctionDeclaration" && n.id) declared.add(n.id.name); kids(n).forEach(allFns); }
for (const f of input.files) {
  const src = fs.readFileSync(f, "utf8");
  const opt = { ecmaVersion: "latest", locations: true, allowHashBang: true };
  try { parsed[f] = acorn.parse(src, opt); } catch (e) { parsed[f] = acorn.parse(src, { ...opt, sourceType: "module" }); }
  allFns(parsed[f]);
  exportsOf(parsed[f]);
  const top = new Set();
  direct(parsed[f].body, top);
  hoisted(parsed[f], top, true);
  top.forEach((x) => visible.add(x));
}
const res = {};
for (const f of input.files) {
  const hits = [];
  walk(parsed[f], null, hits);
  if (hits.length) res[f] = hits;
}
process.stdout.write(JSON.stringify(res));
