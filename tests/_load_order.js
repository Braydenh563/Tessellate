// Load-order guard for tests/test_load_order_guard.py (run with `node --expose-internals`).
// argv[2]: the repo root. Prints a JSON list of "file: NAME read at load before FILE2 declares it".
//
// The app's scripts share one global scope and each bundle (boot, a lazy row, the desk page) runs
// its files in order. A top-level read of a name that only a LATER file of the bundle declares
// throws a ReferenceError when the file loads, and the rest of the file never runs (the carve of
// 2026-12-05: nmb.measure, NMB_COVERS_MAX_MS, GRAPH_MINIMAP_FOLD_KEY). This walks only the code
// that runs as a file loads: top-level statements, immediately-invoked functions, and the bodies
// of named functions that load-time code calls. Deferred bodies (handlers, timers, methods) are
// skipped, and a name read only inside `typeof NAME` is a guard, not a read.
"use strict";
const fs = require("fs");
const path = require("path");
const acorn = require("internal/deps/acorn/acorn/dist/acorn");
const root = process.argv[2];
const JS = path.join(root, "frontend");

//: The files fetched as ES modules (`lazyScript.modules`): a classic parse refuses their `export`.
const MODULES = (() => {
  const table = path.join(JS, "js/lazy-entries.js");
  const named = fs.existsSync(table) && /lazyScript\.modules = new Set\((\[.*?\])\)/s.exec(fs.readFileSync(table, "utf8"));
  return new Set(named ? JSON.parse(named[1]) : []);
})();
const cache = new Map();
function parse(rel) {
  if (!cache.has(rel)) {
    const src = fs.readFileSync(path.join(JS, rel), "utf8");
    const module = MODULES.has(`/${rel}`);
    const program = acorn.parse(src, { ecmaVersion: "latest", sourceType: module ? "module" : "script", allowHashBang: true });
    //: An `export` in front of a declaration changes nothing about when it runs.
    if (module) program.body = program.body.map((st) => st.declaration || st);
    cache.set(rel, program);
  }
  return cache.get(rel);
}

function patternNames(p, out = []) {
  if (!p) return out;
  if (p.type === "Identifier") out.push(p.name);
  else if (p.type === "ObjectPattern") for (const x of p.properties) patternNames(x.type === "RestElement" ? x.argument : x.value, out);
  else if (p.type === "ArrayPattern") for (const x of p.elements) patternNames(x, out);
  else if (p.type === "RestElement") patternNames(p.argument, out);
  else if (p.type === "AssignmentPattern") patternNames(p.left, out);
  return out;
}

// Names a statement list declares in its own scope (var and function hoist out of nested blocks).
function declare(body, scope, fnLevel) {
  for (const st of body) {
    if (st.type === "FunctionDeclaration") scope.set(st.id.name, { kind: "function", node: st });
    else if (st.type === "ClassDeclaration") scope.set(st.id.name, { kind: "class", end: st.end });
    else if (st.type === "VariableDeclaration") {
      for (const d of st.declarations) {
        for (const n of patternNames(d.id)) scope.set(n, { kind: st.kind, end: d.end, fn: d.init && /Function|Arrow/.test(d.init.type) ? d.init : null });
      }
    } else if (fnLevel) hoistVars(st, scope);
  }
}
function hoistVars(st, scope) {
  if (!st || typeof st.type !== "string") return;
  if (st.type === "VariableDeclaration" && st.kind === "var") {
    for (const d of st.declarations) for (const n of patternNames(d.id)) scope.set(n, { kind: "var", end: 0 });
    return;
  }
  if (/Function|Arrow|Class/.test(st.type)) return;
  for (const k of Object.keys(st)) {
    const v = st[k];
    if (Array.isArray(v)) v.forEach((x) => x && x.type && hoistVars(x, scope));
    else if (v && typeof v.type === "string" && /Statement|Block|Switch|Try|Catch|Declaration|Clause/.test(v.type)) hoistVars(v, scope);
  }
}

// What each file puts in the one global scope, and when.
function globalsOf(rel) {
  const prog = parse(rel);
  const names = new Map();
  const top = new Map();
  declare(prog.body, top, true);
  for (const [n, v] of top) names.set(n, v);
  (function find(node) {
    if (!node || typeof node.type !== "string") return;
    if (node.type === "AssignmentExpression" && node.left.type === "MemberExpression" && !node.left.computed) {
      const o = node.left.object;
      if (o.type === "Identifier" && (o.name === "window" || o.name === "globalThis")) names.set(node.left.property.name, { kind: "window" });
    }
    if (node.type === "CallExpression" && node.callee.type === "MemberExpression" && node.callee.property.name === "assign" && node.arguments[0]?.type === "Identifier" && node.arguments[0].name === "window") {
      for (const a of node.arguments.slice(1)) if (a.type === "ObjectExpression") for (const p of a.properties) if (p.key) names.set(p.key.name || p.key.value, { kind: "window" });
    }
    for (const k of Object.keys(node)) {
      const v = node[k];
      if (Array.isArray(v)) v.forEach(find);
      else if (v && typeof v.type === "string") find(v);
    }
  })(prog);
  return { names, top };
}

function checkBundle(files, label, problems, from = 0) {
  const info = files.map((f) => globalsOf(f));
  for (let i = from; i < files.length; i++) {
    const before = new Set();
    for (let j = 0; j < i; j++) for (const n of info[j].names.keys()) before.add(n);
    const later = new Map();
    for (let j = files.length - 1; j > i; j--) for (const n of info[j].names.keys()) later.set(n, files[j]);
    const guarded = new Set();
    (function typeofs(node) {
      if (!node || typeof node.type !== "string") return;
      if (node.type === "UnaryExpression" && node.operator === "typeof" && node.argument.type === "Identifier") guarded.add(node.argument.name);
      for (const k of Object.keys(node)) {
        const v = node[k];
        if (Array.isArray(v)) v.forEach(typeofs);
        else if (v && typeof v.type === "string") typeofs(v);
      }
    })(parse(files[i]));
    const seen = new Set();
    const report = (name, where) => {
      const key = files[i] + name;
      if (seen.has(key)) return;
      seen.add(key);
      problems.push(`${label}: ${files[i]} reads ${name} at load${where ? ` (in ${where})` : ""} before ${later.get(name)} declares it`);
    };
    const globalScope = new Map(info[i].top);
    const chain0 = [globalScope];
    const visited = new Set();

    const lookup = (chain, name) => {
      for (let k = chain.length - 1; k >= 0; k--) if (chain[k].has(name)) return { entry: chain[k].get(name), scope: chain[k], k };
      return null;
    };
    const check = (chain, name, pos, where) => {
      const hit = lookup(chain, name);
      if (hit) {
        const e = hit.entry;
        if ((e.kind === "let" || e.kind === "const" || e.kind === "class") && e.end && pos < e.end && !where) {
          problems.push(`${label}: ${files[i]} reads ${name} at load before its own declaration`);
        }
        return;
      }
      if (before.has(name) || guarded.has(name)) return;
      if (later.has(name)) report(name, where);
    };
    let fnAsync = false;
    // A branch or loop that holds an await may suspend the function: what follows is not straight-line any more.
    const hasAwait = (n) => {
      if (!n || typeof n.type !== "string" || /Function|Arrow/.test(n.type)) return false;
      if (n.type === "AwaitExpression" || (n.type === "ForOfStatement" && n.await)) return true;
      return Object.keys(n).some((k) => (Array.isArray(n[k]) ? n[k].some(hasAwait) : n[k] && typeof n[k].type === "string" && hasAwait(n[k])));
    };
    const maybeHalt = (n) => {
      if (fnAsync && hasAwait(n)) halt = true;
    };
    let halt = false; // an async body runs only as far as its first await when called
    const callFn = (chain, fnNode, where, depth) => {
      if (depth > 6 || visited.has(fnNode.start)) return;
      visited.add(fnNode.start);
      const saved = halt;
      const savedAsync = fnAsync;
      halt = false;
      fnAsync = !!fnNode.async;
      const scope = new Map();
      for (const p of fnNode.params) for (const n of patternNames(p)) scope.set(n, { kind: "param" });
      const c = chain.concat([scope]);
      for (const p of fnNode.params) walkPatternDefaults(p, c, where || "a call", depth + 1);
      if (fnNode.body.type === "BlockStatement") {
        declare(fnNode.body.body, scope, true);
        scope.set("arguments", { kind: "param" });
        for (const st of fnNode.body.body) walk(st, c, where || "a call", depth + 1);
      } else walk(fnNode.body, c, where || "a call", depth + 1);
      halt = saved;
      fnAsync = savedAsync;
    };
    function walk(node, chain, where, depth) {
      if (!node || typeof node.type !== "string" || (halt && fnAsync)) return;
      switch (node.type) {
        case "AwaitExpression":
          walk(node.argument, chain, where, depth);
          if (fnAsync) halt = true;
          return;
        case "Identifier":
          check(chain, node.name, node.start, where);
          return;
        case "FunctionDeclaration":
        case "FunctionExpression":
        case "ArrowFunctionExpression":
          return; // deferred: its parameter defaults run at the call
        case "ClassDeclaration":
        case "ClassExpression":
          if (node.superClass) walk(node.superClass, chain, where, depth);
          return;
        case "MemberExpression":
          walk(node.object, chain, where, depth);
          if (node.computed) walk(node.property, chain, where, depth);
          return;
        case "Property":
          if (node.computed) walk(node.key, chain, where, depth);
          walk(node.value, chain, where, depth);
          return;
        case "UnaryExpression":
          if (node.operator === "typeof" && node.argument.type === "Identifier") return;
          break;
        case "AssignmentExpression":
          if (node.left.type === "Identifier") {
            if (node.operator !== "=") walk(node.left, chain, where, depth);
          } else walk(node.left, chain, where, depth);
          walk(node.right, chain, where, depth);
          return;
        case "VariableDeclarator":
          for (const n of patternNames(node.id)) void n;
          if (node.id.type !== "Identifier") walkPatternDefaults(node.id, chain, where, depth);
          walk(node.init, chain, where, depth);
          return;
        // Only the straight line: a read behind a condition may never run (a guard says so).
        case "IfStatement":
        case "ConditionalExpression":
          walk(node.test, chain, where, depth);
          maybeHalt(node.consequent);
          maybeHalt(node.alternate);
          return;
        case "LogicalExpression":
          walk(node.left, chain, where, depth);
          maybeHalt(node.right);
          return;
        case "SwitchStatement":
          walk(node.discriminant, chain, where, depth);
          maybeHalt(node);
          return;
        case "WhileStatement":
        case "DoWhileStatement":
          walk(node.test, chain, where, depth);
          maybeHalt(node.body);
          return;
        case "TryStatement": // a throw inside is caught
          if (!node.handler) walk(node.block, chain, where, depth);
          else maybeHalt(node);
          if (node.finalizer) walk(node.finalizer, chain, where, depth);
          return;
        case "ChainExpression":
          return;
        case "LabeledStatement":
          walk(node.body, chain, where, depth);
          return;
        case "BreakStatement":
        case "ContinueStatement":
          return;
        case "BlockStatement": {
          const s = new Map();
          declare(node.body, s, false);
          const c = chain.concat([s]);
          for (const st of node.body) walk(st, c, where, depth);
          return;
        }
        case "CatchClause": {
          const s = new Map();
          for (const n of patternNames(node.param)) s.set(n, { kind: "param" });
          walk(node.body, chain.concat([s]), where, depth);
          return;
        }
        case "ForStatement":
        case "ForInStatement":
        case "ForOfStatement": {
          const s = new Map();
          const init = node.init || node.left;
          if (init && init.type === "VariableDeclaration") declare([init], s, false);
          const c = chain.concat([s]);
          for (const k of ["init", "left", "right"]) if (node[k] && !(node[k] === init && init.type === "VariableDeclaration" && k === "left")) walk(node[k], c, where, depth);
          maybeHalt(node.body);
          return;
        }
        case "CallExpression": {
          const callee = node.callee;
          const iife = callee.type === "FunctionExpression" || callee.type === "ArrowFunctionExpression";
          for (const a of node.arguments) walk(a, chain, where, depth);
          if (iife) {
            callFn(chain, callee, where, depth);
            return;
          }
          if (callee.type === "Identifier") {
            walk(callee, chain, where, depth);
            const hit = lookup(chain, callee.name);
            const fn = hit && (hit.entry.kind === "function" ? hit.entry.node : hit.entry.fn);
            if (fn) callFn(chain.slice(0, hit.k + 1), fn, where || `${callee.name}()`, depth);
            else if (!hit) {
              const k = info.findIndex((x, j) => j <= i && x.top.get(callee.name)?.kind === "function");
              if (k >= 0 && depth < 3) callFn([info[k].top], info[k].top.get(callee.name).node, where || `${callee.name}()`, depth);
            }
            return;
          }
          walk(callee, chain, where, depth);
          return;
        }
      }
      for (const k of Object.keys(node)) {
        if (k === "type" || k === "start" || k === "end") continue;
        const v = node[k];
        if (Array.isArray(v)) v.forEach((x) => x && x.type && walk(x, chain, where, depth));
        else if (v && typeof v.type === "string") walk(v, chain, where, depth);
      }
    }
    function walkPatternDefaults(p, chain, where, depth) {
      if (!p) return;
      if (p.type === "AssignmentPattern") {
        walk(p.right, chain, where, depth);
        walkPatternDefaults(p.left, chain, where, depth);
      } else if (p.type === "ObjectPattern") for (const x of p.properties) walkPatternDefaults(x.type === "RestElement" ? x.argument : x.value, chain, where, depth);
      else if (p.type === "ArrayPattern") for (const x of p.elements) walkPatternDefaults(x, chain, where, depth);
    }
    const prog = parse(files[i]);
    for (const st of prog.body) walk(st, chain0, "", 0);
  }
}

// The bundles: the boot scripts (index.html order), each lazy row after them, the desk page.
function bundlesOf() {
  const read = (rel) => fs.readFileSync(path.join(JS, rel), "utf8");
  const scripts = (html) => [...read(html).matchAll(/<script[^>]*\ssrc="\/(js\/[^"?]+)/g)].map((m) => m[1]);
  const slice = (text, start, end) => text.slice(text.indexOf(start) + start.length, text.indexOf(end, text.indexOf(start)));
  const entries = read("js/lazy-entries.js");
  const LAZY_MODULES = new Function(`return {${slice(entries, "const LAZY_MODULES = {", "\n};")}\n}`)();
  new Function("LAZY_MODULES", `Object.assign(LAZY_MODULES, {${slice(entries, "Object.assign(LAZY_MODULES, {", "\n});")}\n})`)(LAZY_MODULES);
  const boot = scripts("index.html");
  const out = { boot: { files: boot, from: 0 } };
  for (const [name, row] of Object.entries(LAZY_MODULES)) {
    const js = row.filter((f) => /^\/js\/.*\.js$/.test(f)).map((f) => f.slice(1));
    if (js.length && !js.every((f) => boot.includes(f))) out[`lazy ${name}`] = { files: boot.concat(js.filter((f) => !boot.includes(f))), from: boot.length };
  }
  out["desk page"] = { files: scripts("desktop-companion.html"), from: 0 };
  return out;
}
const bundles = process.argv[3] === "bundles" ? bundlesOf() : JSON.parse(fs.readFileSync(0, "utf8"));
const problems = [];
if (process.argv[3] !== "bundles") {
  for (const [label, { files, from }] of Object.entries(bundles)) {
    try {
      checkBundle(files, label, problems, from);
    } catch (e) {
      problems.push(`${label}: could not analyse (${e.message})`);
    }
  }
}
process.stdout.write(JSON.stringify(process.argv[3] === "bundles" ? bundles : problems));
