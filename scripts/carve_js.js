#!/usr/bin/env node
// Carve one long function of a classic script into sibling functions, one per run of its top-level
// statements (L-whiteboard-78). usage:
//   node scripts/carve_js.js <file> <name|@line> [maxLines=140] [--write] [--base=prefix]
// <name> is a function declaration, or a const/let bound to a function; @line is any function that starts on
// that line (an arrow handler; pass --base for the parts' name). Each run becomes
// `function <base>Part<N>({ imports }) { ...; return { exports }; }` placed before the statement that holds
// the target, so it sees the same enclosing scope; the target then calls the parts in order. Rules:
//  - a name a run reads that a LATER run declares pulls the runs together;
//  - a let/var that is reassigned and used by two or more runs moves into one state object
//    (`<base>State.x`) so every run sees the live value;
//  - a final `return` stays in the target (its names are exported by the runs that declare them);
//  - a `return`, `await` or `this` at the target's own level refuses to write.
// WHY=1 prints the reasons.
const fs = require("fs");
const acorn = (() => { for (const p of [process.env.ACORN_PATH, "acorn", "/opt/node-tools/node_modules/acorn"]) { if (!p) continue; try { return require(p); } catch (e) { /* try the next */ } } throw new Error("acorn not found; set ACORN_PATH"); })();

const args = process.argv.slice(2);
const flags = args.filter((a) => a.startsWith("--"));
const pos = args.filter((a) => !a.startsWith("--"));
const [file, target] = pos;
const MAX = Number(pos[2]) || 146; // a part is its statements, their leading comments, a header, a return and a brace
const WRITE = flags.includes("--write");
const liftFlag = (flags.find((f) => f.startsWith("--lift=")) || "").slice(7);
const baseFlag = (flags.find((f) => f.startsWith("--base=")) || "").slice(7);
let src = fs.readFileSync(file, "utf8");
const why = (...a) => process.env.WHY && console.error(...a);

const SKIP_KEY = (parent, key) =>
  (parent.type === "MemberExpression" && key === "property" && !parent.computed) ||
  ((parent.type === "Property" || parent.type === "MethodDefinition" || parent.type === "PropertyDefinition") && key === "key" && !parent.computed && !parent.shorthand) ||
  ((parent.type === "LabeledStatement" || parent.type === "BreakStatement" || parent.type === "ContinueStatement") && key === "label");

function patternNames(p, out = []) {
  if (!p) return out;
  if (p.type === "Identifier") out.push(p.name);
  else if (p.type === "ObjectPattern") p.properties.forEach((q) => patternNames(q.type === "RestElement" ? q.argument : q.value, out));
  else if (p.type === "ArrayPattern") p.elements.forEach((q) => patternNames(q, out));
  else if (p.type === "AssignmentPattern") patternNames(p.left, out);
  else if (p.type === "RestElement") patternNames(p.argument, out);
  return out;
}
function declared(s) {
  if (s.type === "VariableDeclaration") return s.declarations.flatMap((d) => patternNames(d.id));
  if ((s.type === "FunctionDeclaration" || s.type === "ClassDeclaration") && s.id) return [s.id.name];
  return [];
}
const kindOf = (s) => (s.type === "VariableDeclaration" ? s.kind : "function");
const isFn = (n) => /^(FunctionDeclaration|FunctionExpression|ArrowFunctionExpression)$/.test(n.type);
const children = (n, f) => {
  for (const k of Object.keys(n)) {
    const v = n[k];
    if (Array.isArray(v)) v.forEach((c) => c && typeof c.type === "string" && f(c, n, k));
    else if (v && typeof v.type === "string") f(v, n, k);
  }
};
const lineOfIn = (text, at) => text.slice(0, at).split("\n").length;

function locate(ast) {
  let hit = null;
  (function walk(n, parent, key) {
    if (hit) return;
    if (isFn(n) && n.body.type === "BlockStatement") {
      const byLine = target.startsWith("@") && lineOfIn(src, n.start) === Number(target.slice(1));
      const byName =
        (n.type === "FunctionDeclaration" && n.id && n.id.name === target) ||
        (parent.type === "VariableDeclarator" && parent.id.name === target && key === "init");
      if (byLine || byName) { hit = n; return; }
    }
    children(n, (c, p, k) => walk(c, p, k));
  })(ast, {}, "");
  return hit;
}

// the statement of the innermost enclosing block that holds `host` (where the parts go)
function anchorOf(ast, host) {
  let found = null;
  (function walk(n, blockStmt) {
    if (found) return;
    if (n === host) { found = blockStmt; return; }
    const isBlock = n.type === "Program" || n.type === "BlockStatement";
    children(n, (c) => walk(c, isBlock ? c : blockStmt));
  })(ast, null);
  return found;
}

// the module-level statement holding `host`: the file's own statement list, or the body of its one wrapper IIFE
function moduleAnchor(ast, host) {
  let list = ast.body;
  if (list.length === 1 && list[0].type === "ExpressionStatement" && list[0].expression.type === "CallExpression") {
    const callee = list[0].expression.callee;
    if (isFn(callee) && callee.body.type === "BlockStatement") list = callee.body.body;
  }
  return list.find((s) => s.start <= host.start && host.end <= s.end) || null;
}
// names a nested function can see from the scopes around it (not module level), to be passed in when it is lifted out
function enclosingLocals(ast, host, anchor) {
  const names = new Set();
  (function walk(n) {
    if (n === host || !(n.start <= host.start && host.end <= n.end)) return;
    if (isFn(n)) { n.params.forEach((p) => patternNames(p).forEach((x) => names.add(x))); if (n.type === "FunctionExpression" && n.id) names.add(n.id.name); }
    if (n.type === "BlockStatement") n.body.forEach((s) => declared(s).forEach((x) => names.add(x)));
    if (n.type === "CatchClause" && n.param) patternNames(n.param).forEach((x) => names.add(x));
    if ((n.type === "ForStatement") && n.init && n.init.type === "VariableDeclaration") declared(n.init).forEach((x) => names.add(x));
    if ((n.type === "ForInStatement" || n.type === "ForOfStatement") && n.left.type === "VariableDeclaration") declared(n.left).forEach((x) => names.add(x));
    children(n, (c) => walk(c));
  })(anchor);
  return names;
}

// free identifiers of a node (names it reads that nothing inside it declares) and the names it assigns
function refsOf(node) {
  const used = new Set(), assigned = new Set();
  const scopes = [];
  const has = (n) => scopes.some((s) => s.has(n));
  const addDecls = (stmts, scope, lexical) => {
    for (const s of stmts) {
      if (s.type === "VariableDeclaration") { if (s.kind === "var" || lexical) declared(s).forEach((x) => scope.add(x)); }
      else if (s.type === "FunctionDeclaration" || s.type === "ClassDeclaration") { if (s.id) scope.add(s.id.name); }
    }
  };
  // `var` and function declarations anywhere in a function body (not in nested functions) belong to the function scope
  const hoisted = (n, scope) => {
    if (n.type === "VariableDeclaration" && n.kind === "var") declared(n).forEach((x) => scope.add(x));
    if (n.type === "FunctionDeclaration") { if (n.id) scope.add(n.id.name); return; }
    if (n.type === "FunctionExpression" || n.type === "ArrowFunctionExpression") return;
    children(n, (c) => hoisted(c, scope));
  };
  (function walk(n, parent, key) {
    if (n.type === "Identifier") { if (!SKIP_KEY(parent, key) && !has(n.name)) used.add(n.name); return; }
    const pushed = [];
    const scope = new Set();
    if (isFn(n)) {
      n.params.forEach((p) => patternNames(p).forEach((x) => scope.add(x)));
      if (n.type === "FunctionExpression" && n.id) scope.add(n.id.name);
      if (n.body.type === "BlockStatement") { hoisted(n.body, scope); addDecls(n.body.body, scope, true); }
      scopes.push(scope); pushed.push(1);
    } else if (n.type === "BlockStatement" && !(isFn(parent) && key === "body")) {
      addDecls(n.body, scope, true); scopes.push(scope); pushed.push(1);
    } else if (n.type === "SwitchStatement") {
      n.cases.forEach((c) => addDecls(c.consequent, scope, true)); scopes.push(scope); pushed.push(1);
    } else if (n.type === "CatchClause") {
      if (n.param) patternNames(n.param).forEach((x) => scope.add(x)); scopes.push(scope); pushed.push(1);
    } else if (n.type === "ForStatement" && n.init && n.init.type === "VariableDeclaration" && n.init.kind !== "var") {
      declared(n.init).forEach((x) => scope.add(x)); scopes.push(scope); pushed.push(1);
    } else if ((n.type === "ForInStatement" || n.type === "ForOfStatement") && n.left.type === "VariableDeclaration" && n.left.kind !== "var") {
      declared(n.left).forEach((x) => scope.add(x)); scopes.push(scope); pushed.push(1);
    } else if (n.type === "ClassDeclaration" || n.type === "ClassExpression") {
      if (n.id) { scope.add(n.id.name); scopes.push(scope); pushed.push(1); }
    }
    const note = (x) => { if (!has(x)) assigned.add(x); };
    if (n.type === "AssignmentExpression") patternNames(n.left).forEach(note);
    if (n.type === "UpdateExpression" && n.argument.type === "Identifier") note(n.argument.name);
    if ((n.type === "ForInStatement" || n.type === "ForOfStatement") && n.left.type !== "VariableDeclaration") patternNames(n.left).forEach(note);
    children(n, (c, p, k) => walk(c, p, k));
    pushed.forEach(() => scopes.pop());
  })(node, {}, "");
  return { used, assigned };
}
function hazardsOf(node) {
  const found = new Set();
  if (node.type === "FunctionDeclaration") return found;
  (function walk(n, inArrow) {
    if (n.type === "ReturnStatement" && !inArrow) found.add("return");
    if (n.type === "AwaitExpression" && !inArrow) found.add("await");
    if (n.type === "ThisExpression") found.add("this");
    if (n.type === "FunctionExpression" || n.type === "FunctionDeclaration") return;
    children(n, (c) => walk(c, inArrow || n.type === "ArrowFunctionExpression"));
  })(node, false);
  return found;
}

function ownReturns(node, out = []) {
  if (node.type === "ReturnStatement") out.push(node);
  if (node.type === "FunctionExpression" || node.type === "FunctionDeclaration" || node.type === "ArrowFunctionExpression") return out;
  children(node, (c) => ownReturns(c, out));
  return out;
}

function ownThis(node, out = []) {
  if (node.type === "ThisExpression") out.push(node);
  if (node.type === "FunctionExpression" || node.type === "FunctionDeclaration") return out;
  children(node, (c) => ownThis(c, out));
  return out;
}

let ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "script" });
let host = locate(ast);
if (!host) throw new Error(`no function ${target} in ${file}`);
const base = baseFlag || (target.startsWith("@") ? `carve${target.slice(1)}` : target);
const stateName = `${base}State`;

function analyse() {
  const stmts = host.body.body;
  const tail = stmts.length && stmts[stmts.length - 1].type === "ReturnStatement" ? stmts[stmts.length - 1] : null;
  const body = tail ? stmts.slice(0, -1) : stmts;
  const params = [...host.params.flatMap((p) => patternNames(p)), ...(usesThis ? ["thisArg"] : [])];
  const info = body.map((s) => ({ s, d: declared(s), r: refsOf(s), h: hazardsOf(s) }));
  return { stmts, tail, body, params, info };
}
const spanLines = (a, b, body) => src.slice(a === 0 ? host.body.start + 1 : body[a - 1].end, body[b].end).replace(/^[ \t]*\n+/, "").split("\n").length + 3;
function greedy(body) {
  const cuts = []; let from = 0;
  for (let i = 0; i < body.length; i++) if (i > from && spanLines(from, i, body) > MAX) { cuts.push([from, i - 1]); from = i; }
  cuts.push([from, body.length - 1]);
  return cuts;
}

// reassigned let/var names read by several greedy runs move into one state object (text rewrite, re-parse)
function boxState(a, cuts) {
  const { body, info } = a;
  const runOf = (i) => cuts.findIndex(([x, y]) => i >= x && i <= y);
  const declAt = new Map(), kind = new Map();
  body.forEach((s, i) => declared(s).forEach((n) => { declAt.set(n, i); kind.set(n, kindOf(s)); }));
  const reassigned = new Set(); info.forEach((x) => x.r.assigned.forEach((n) => declAt.has(n) && reassigned.add(n)));
  const runsUsing = new Map();
  body.forEach((s, i) => info[i].r.used.forEach((n) => {
    if (!declAt.has(n)) return;
    (runsUsing.get(n) || runsUsing.set(n, new Set()).get(n)).add(runOf(i));
  }));
  const boxed = [...reassigned].filter((n) => /^(let|var)$/.test(kind.get(n)) && (runsUsing.get(n) || new Set()).size > 1);
  if (!boxed.length) return null;
  const decls = new Map();
  const bump = (x) => decls.set(x, (decls.get(x) || 0) + 1);
  (function walk(n) {
    if (n.type === "VariableDeclarator") patternNames(n.id).forEach(bump);
    if (isFn(n)) { n.params.forEach((p) => patternNames(p).forEach(bump)); if (n.id) bump(n.id.name); }
    if (n.type === "CatchClause" && n.param) patternNames(n.param).forEach(bump);
    children(n, (c) => walk(c));
  })(host.body);
  const bad = boxed.filter((n) => decls.get(n) !== 1);
  if (bad.length) { console.error("cannot box (declared more than once):", bad.join(",")); process.exit(2); }
  const set = new Set(boxed), edits = [], seen = new Set();
  body.forEach((s) => {
    if (s.type !== "VariableDeclaration") return;
    const mine = s.declarations.filter((d) => d.id.type === "Identifier" && set.has(d.id.name));
    if (!mine.length) return;
    if (mine.length !== s.declarations.length) { console.error("cannot box: a declaration mixes boxed and plain names at line", lineOfIn(src, s.start)); process.exit(2); }
    const indent = src.slice(src.lastIndexOf("\n", s.start - 1) + 1, s.start);
    edits.push([s.start, s.end, mine.map((d) => `${stateName}.${d.id.name} = ${d.init ? src.slice(d.init.start, d.init.end) : "undefined"};`).join("\n" + indent)]);
    (function mark(n) { if (n.type === "Identifier") seen.add(n.start); children(n, (c) => mark(c)); })(s);
  });
  (function walk(n, parent, key, inPattern) {
    if (n.type === "Identifier") {
      if (!set.has(n.name) || SKIP_KEY(parent, key) || seen.has(n.start)) return;
      seen.add(n.start);
      if (parent.type === "Property" && parent.shorthand) {
        if (inPattern) { console.error("cannot box: destructuring target", n.name); process.exit(2); }
        if (key === "value") edits.push([n.start, n.end, `${n.name}: ${stateName}.${n.name}`]);
        return;
      }
      edits.push([n.start, n.end, `${stateName}.${n.name}`]);
      return;
    }
    children(n, (c, p, k) => walk(c, p, k, n.type === "ObjectPattern" || (inPattern && n.type === "Property")));
  })(host.body, {}, "", false);
  edits.sort((x, y) => y[0] - x[0]);
  let out = src;
  for (const [s0, e0, t] of edits) out = out.slice(0, s0) + t + out.slice(e0);
  const at = host.body.start + 1;
  const first = body.length ? src.slice(src.lastIndexOf("\n", body[0].start - 1) + 1, body[0].start) : "    ";
  out = out.slice(0, at) + `\n${first}const ${stateName} = {};` + out.slice(at);
  console.error(`boxed into ${stateName}: ${boxed.join(", ")}`);
  return out;
}


// --lift=<name>: move the target function expression out to module level as a named function
if (liftFlag) {
  if (host.type !== "FunctionExpression") { console.error("--lift needs a function expression"); process.exit(6); }
  const anchor = moduleAnchor(ast, host);
  const locals = enclosingLocals(ast, host, anchor);
  const free = [...refsOf(host).used].filter((n) => locals.has(n));
  if (free.length) { console.error("cannot lift: it reads names of its enclosing scopes:", free.join(", ")); process.exit(6); }
  const ind = src.slice(src.lastIndexOf("\n", anchor.start - 1) + 1, anchor.start).match(/^\s*/)[0];
  const text = src.slice(host.start, host.end).replace(/^(async\s+)?function\s*\*?\s*[A-Za-z_$][\w$]*?\s*\(/, (m) => m).replace(/^(async\s+)?function\s*\(/, (m, a) => `${a || ""}function ${liftFlag}(`);
  const fnText = text.split("\n").map((l, i) => (i === 0 ? ind + l : l)).join("\n");
  console.error(`lifting ${fnText.split("\n").length} lines as ${liftFlag}`);
  if (WRITE) {
    let out = src.slice(0, host.start) + liftFlag + src.slice(host.end);
    out = out.slice(0, anchor.start - ind.length) + fnText + "\n\n" + ind + out.slice(anchor.start);
    fs.writeFileSync(file, out);
  }
  process.exit(0);
}

// `this` of the target becomes a `thisArg` import, passed as `thisArg: this` at the call
let usesThis = false;
{
  const a = analyse();
  const ths = a.body.flatMap((s) => (s.type === "FunctionDeclaration" ? [] : ownThis(s)));
  if (ths.length && host.type !== "FunctionDeclaration" ) {
    ths.sort((x, y) => y.start - x.start);
    for (const n of ths) src = src.slice(0, n.start) + "thisArg" + src.slice(n.end);
    ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "script" }); host = locate(ast); usesThis = true;
    console.error(`${ths.length} uses of this become thisArg`);
  }
}

// early `return;` statements: each part returns null for "the handler returned", an object otherwise
let protocol = false;
{
  const a = analyse();
  const rets = a.body.flatMap((s) => (s.type === "FunctionDeclaration" ? [] : ownReturns(s)));
  if (rets.length) {
    if (rets.some((r) => r.argument)) { console.error("a return with a value at the target's own level; not carved"); process.exit(3); }
    rets.sort((x, y) => y.start - x.start);
    for (const r of rets) src = src.slice(0, r.start) + "return null" + (src.slice(r.start, r.end).endsWith(";") ? ";" : "") + src.slice(r.end);
    ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "script" }); host = locate(ast); protocol = true;
    console.error(`${rets.length} early returns become return null`);
  }
}

// a function declaration an earlier statement uses moves up to just before its first user, with whatever it
// needs from the body that is declared after that point (declarations are hoisted, so the order does not
// matter to JS; a moved const initialiser must need only names declared before the target spot)
for (let moves = 0; moves < 300; moves++) {
  const a = analyse();
  const at = new Map(); a.body.forEach((s, i) => declared(s).forEach((n) => at.set(n, i)));
  let moved = false;
  for (let i = 0; i < a.body.length && !moved; i++) {
    const s = a.body[i];
    const fnConst = s.type === "VariableDeclaration" && s.declarations.length === 1 && s.declarations[0].id.type === "Identifier" &&
      s.declarations[0].init && /^(ArrowFunctionExpression|FunctionExpression)$/.test(s.declarations[0].init.type);
    if (s.type !== "FunctionDeclaration" && !fnConst) continue;
    const sname = s.type === "FunctionDeclaration" ? s.id.name : s.declarations[0].id.name;
    // a use before the declaration only needs the value at call time, so only uses outside a nested function are a TDZ error: either way the move is safe
    const first = a.body.findIndex((q, j) => j < i && a.info[j].r.used.has(sname));
    if (first < 0) continue;
    const group = new Set([i]); const queue = [i]; let ok = true;
    while (queue.length && ok) {
      const cur = queue.pop();
      for (const n of a.info[cur].r.used) {
        if (!at.has(n)) continue;
        const di = at.get(n);
        if (di < first || group.has(di)) continue;
        if (di > i || (a.body[di].type !== "FunctionDeclaration" && a.body[di].type !== "VariableDeclaration")) { ok = false; break; }
        group.add(di); queue.push(di);
      }
    }
    if (!ok) continue;
    const idx = [...group].sort((x, y) => x - y);
    const texts = idx.map((j) => src.slice(a.body[j - 1].end, a.body[j].end));
    let out = src, cutAt = idx.map((j) => [a.body[j - 1].end, a.body[j].end]).sort((x, y) => y[0] - x[0]);
    const dest = first === 0 ? host.body.start + 1 : a.body[first - 1].end;
    for (const [s0, e0] of cutAt) out = out.slice(0, s0) + out.slice(e0);
    // every cut lies after `dest`, so `dest` is still right
    out = out.slice(0, dest) + texts.join("") + out.slice(dest);
    why("moved", sname, "with", idx.length - 1, "more, above statement", first);
    src = out; ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "script" }); host = locate(ast); moved = true;
  }
  if (!moved) break;
}

{
  const a = analyse();
  const boxed = boxState(a, greedy(a.body));
  if (boxed) { src = boxed; ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "script" }); host = locate(ast); }
}

const { stmts, tail, body, params, info } = analyse();
const hazards = info.map((x, i) => [i, [...x.h].filter((k) => !(protocol && k === "return"))]).filter(([, h]) => h.length);
if (hazards.length) console.error("hazards:", JSON.stringify(hazards), "lines", hazards.map(([i]) => lineOfIn(src, body[i].start)).join(","));
const declAt = new Map(), declKind = new Map();
body.forEach((s, i) => declared(s).forEach((n) => { declAt.set(n, i); declKind.set(n, kindOf(s)); }));
const reassigned = new Set(); info.forEach((x) => x.r.assigned.forEach((n) => declAt.has(n) && reassigned.add(n)));

let cuts = greedy(body);
const chunkOf = (i) => cuts.findIndex(([a, b]) => i >= a && i <= b);
for (let changed = true; changed;) {
  changed = false;
  for (let c = 0; c < cuts.length && !changed; c++) {
    const [a, b] = cuts[c];
    const used = new Set(), mine = new Set();
    for (let i = a; i <= b; i++) { info[i].r.used.forEach((n) => used.add(n)); info[i].d.forEach((n) => mine.add(n)); }
    let join = -1;
    for (const n of used) {
      if (mine.has(n) || !declAt.has(n)) continue;
      const dc = chunkOf(declAt.get(n));
      if (dc > c) { why("later decl", n, "run", c, "->", dc); join = Math.max(join, dc); }
    }
    for (const n of used) {
      if (mine.has(n) || !declAt.has(n) || !reassigned.has(n) || declKind.get(n) === "function") continue;
      const dc = chunkOf(declAt.get(n));
      if (dc < c) { why("stale", n, dc, "->", c); cuts.splice(dc, c - dc + 1, [cuts[dc][0], cuts[c][1]]); changed = true; break; }
    }
    if (!changed && join > c) { cuts.splice(c, join - c + 1, [a, cuts[join][1]]); changed = true; }
  }
}

const tailUsed = tail ? refsOf(tail).used : new Set();
const anchorNode = moduleAnchor(ast, host);
if (!anchorNode) { console.error("no module-level statement holds the target"); process.exit(4); }
const lexicalFrees = host === anchorNode ? new Set() : enclosingLocals(ast, host, anchorNode);
if (anchorNode.type === "FunctionDeclaration" && anchorNode === host) lexicalFrees.clear();
const targetAssigned = refsOf(host.body).assigned;
const staleFrees = [...lexicalFrees].filter((n) => targetAssigned.has(n) && !declAt.has(n) && !params.includes(n));
if (staleFrees.length) console.error("note: assigns enclosing names (passed by value, would go stale):", staleFrees.join(","));
const parts = cuts.map(([a, b], k) => {
  const used = new Set(), mine = new Set();
  for (let i = a; i <= b; i++) { info[i].r.used.forEach((n) => used.add(n)); info[i].d.forEach((n) => mine.add(n)); }
  const imports = [...used].filter((n) => !mine.has(n) && (params.includes(n) || (declAt.has(n) && declAt.get(n) < a) || (lexicalFrees.has(n) && !declAt.has(n)))).sort();
  return { a, b, mine: [...mine], imports, lines: spanLines(a, b, body), k: k + 1 };
});
for (const p of parts) {
  const later = new Set(tailUsed); parts.filter((q) => q.k > p.k).forEach((q) => q.imports.forEach((n) => later.add(n)));
  p.exports = p.mine.filter((n) => later.has(n)).sort();
}
console.error(`${target}: ${body.length} statements${tail ? " + return" : ""}, ${src.slice(host.start, host.end).split("\n").length} lines -> ${parts.length} runs`);
for (const p of parts) console.error(`  Part${p.k}: statements ${p.a}-${p.b}, ${p.lines} lines, imports ${p.imports.length}, exports ${p.exports.length}${p.lines > 150 ? "  <-- OVER" : ""}`);
if (staleFrees.length && WRITE) { console.error("refusing to write: it assigns names of an enclosing scope"); process.exit(5); }
if (hazards.length && WRITE) { console.error("refusing to write: return/await/this at the target's own level"); process.exit(3); }

if (WRITE) {
  const anchor = anchorNode;
  const indentAt = (at) => src.slice(src.lastIndexOf("\n", at - 1) + 1, at).match(/^\s*/)[0];
  const ind = indentAt(anchor.start);
  const callInd = body.length ? indentAt(body[0].start) : ind + "  ";
  const pieces = [], calls = [];
  parts.forEach((p) => {
    const prevEnd = p.a === 0 ? host.body.start + 1 : body[p.a - 1].end;
    const text = src.slice(prevEnd, body[p.b].end).replace(/^[ \t]*\n+/, "");
    const name = `${base}Part${p.k}`;
    const arg = p.imports.length ? `{ ${p.imports.join(", ")} }` : "";
    pieces.push(`${ind}function ${name}(${arg}) {\n${text}\n${callInd}return {${p.exports.length ? " " + p.exports.join(", ") + " " : ""}};\n${ind}}\n`);
    const call = `${name}(${p.imports.length ? `{ ${p.imports.map((n) => (n === "thisArg" ? "thisArg: this" : n)).join(", ")} }` : ""})`;
    if (protocol) {
      calls.push(`${callInd}const r${p.k} = ${call};\n${callInd}if (!r${p.k}) return;` + (p.exports.length ? `\n${callInd}const { ${p.exports.join(", ")} } = r${p.k};` : ""));
    } else {
      calls.push(`${callInd}${p.exports.length ? `const { ${p.exports.join(", ")} } = ` : ""}${call};`);
    }
  });
  const newBody = "{\n" + calls.join("\n") + (tail ? "\n" + callInd + src.slice(tail.start, tail.end) : "") + "\n" + indentAt(host.body.end) + "}";
  let out = src.slice(0, host.body.start) + newBody + src.slice(host.body.end);
  out = out.slice(0, anchor.start - ind.length) + pieces.join("\n") + "\n" + ind + out.slice(anchor.start);
  fs.writeFileSync(file, out);
}
