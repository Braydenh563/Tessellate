// Slop audit, the page-script and stylesheet half (L-general-6364). Reads only; deletes nothing.
//   node --expose-internals scratchpad/slop/audit.js OUT.jsonl
// The parser is the one inside Node, so nothing is installed. Hits have audit.py's shape; sample.py reads both.
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const { execFileSync } = require("child_process");
const acorn = require("internal/deps/acorn/acorn/dist/acorn");
const walk = require("internal/deps/acorn/acorn-walk/dist/walk");
const ROOT = path.resolve(__dirname, "../..");
const files = execFileSync("git", ["ls-files"], { cwd: ROOT, encoding: "utf8", maxBuffer: 1e8 }).split("\n").filter(Boolean);
const read = (f) => fs.readFileSync(path.join(ROOT, f), "utf8");
const out = fs.createWriteStream(process.argv[2]);
const hit = (p, w, f, n, k, t) => out.write(JSON.stringify({ p, w, f, n, k, t: String(t).replace(/\s+/g, " ").slice(0, 300) }) + "\n");

const js = files.filter((f) => /^frontend\/js\/.*\.js$|^frontend\/sw\.js$/.test(f));
const html = files.filter((f) => /^frontend\/.*\.html$/.test(f) && !f.includes("vendor"));
const css = files.filter((f) => /^frontend\/css\/.*\.css$/.test(f));
const product = files.filter((f) => /^(src|frontend|packaging|migrations|tools|editors)\//.test(f) && /\.(js|html|py)$/.test(f) && !f.includes("/vendor/"));
const others = files.filter((f) => /^(tests|scripts|scratchpad|tests-e2e)\//.test(f) && /\.(js|mjs|py)$/.test(f) && !f.startsWith("scratchpad/slop/"));

// Who says a name. Comments are taken out of the scripts first: a comment is not a caller.
const says = new Map(), tested = new Map();
const plain = (t, isJs) => (isJs ? t.replace(/\/\*[\s\S]*?\*\/|(?<![:"'`\\/])\/\/[^\n]*/g, " ") : t);
for (const f of product) for (const w of plain(read(f), f.endsWith(".js")).match(/[A-Za-z_$][\w$]*/g) || []) says.set(w, (says.get(w) || 0) + 1);
for (const f of others) for (const w of read(f).match(/[A-Za-z_$][\w$]*/g) || []) tested.set(w, (tested.get(w) || 0) + 1);
const staticIds = new Set(), eager = new Set();
const index = read("frontend/index.html");
for (const m of index.matchAll(/\bid="([^"]+)"/g)) staticIds.add(m[1]);
for (const m of index.matchAll(/<script[^>]+src="[^"]*?js\/([\w.-]+\.js)/g)) eager.add(m[1]);

const alone = new Set(); // scripts another page loads without the rest of the app
for (const f of html) if (f !== "frontend/index.html" && !f.includes("/surfaces/")) for (const m of read(f).matchAll(/js\/([\w.-]+\.js)/g)) alone.add(m[1]);
const globals = new Map(), trees = new Map(), bodies = new Map();
for (const f of js) {
  let tree;
  try { tree = acorn.parse(read(f), { ecmaVersion: "latest", sourceType: "script", locations: true }); }
  catch { try { tree = acorn.parse(read(f), { ecmaVersion: "latest", sourceType: "module", locations: true }); } catch (e) { console.error(f, e.message); continue; } }
  trees.set(f, tree);
  if (eager.has(path.basename(f))) for (const s of tree.body) if (s.type === "FunctionDeclaration") globals.set(s.id.name, f);
}
const size = (n) => n.loc.end.line - n.loc.start.line + 1;
// A body with its own names blanked; `strict` keeps the literals.
function shape(fn) {
  const own = new Set();
  walk.full(fn, (n) => { if (n.type === "VariableDeclarator" && n.id.type === "Identifier") own.add(n.id.name); });
  for (const p of fn.params) walk.full(p, (n) => n.type === "Identifier" && own.add(n.name), { ...walk.base, Pattern: (n, s, c) => c(n, s) });
  return JSON.stringify(fn.body, (k, v) => (k === "start" || k === "end" || k === "loc" || k === "raw" ? undefined : v && v.type === "Identifier" && own.has(v.name) ? "_" : v));
}
const quiet = new Set(["Identifier", "Literal", "ExpressionStatement", "BlockStatement", "ReturnStatement", "LogicalExpression", "ConditionalExpression", "VariableDeclaration", "VariableDeclarator", "EmptyStatement"]);
for (const [f, tree] of trees) {
  const src = read(f);
  const told = new Set();
  walk.fullAncestor(tree, (n, _s, anc) => {
    const line = n.loc.start.line, text = () => src.slice(n.start, n.end);
    if (n.type === "BlockStatement" || n.type === "Program" || n.type === "SwitchCase") {
      const list = n.type === "SwitchCase" ? n.consequent : n.body;
      const i = list.findIndex((s) => /^(Return|Throw|Continue|Break)Statement$/.test(s.type));
      const rest = i < 0 ? [] : list.slice(i + 1).filter((s) => s.type !== "FunctionDeclaration");
      if (rest.length) hit("unreachable", "frontend js", f, rest[0].loc.start.line, size(rest[0]), src.slice(rest[0].start, rest[0].end));
    }
    if (n.type === "TryStatement") {
      let safe = true;
      walk.full(n.block, (x) => { if (!quiet.has(x.type)) safe = false; });
      if (safe) hit("guard-cannot-fail", "frontend js", f, line, size(n), text());
    }
    // `typeof fn === "function"` about a function a file the page always loads declares.
    if (n.type === "BinaryExpression" && n.left.type === "UnaryExpression" && n.left.operator === "typeof" && n.left.argument.type === "Identifier" && n.right.value === "function" && globals.has(n.left.argument.name) && !alone.has(path.basename(f)))
      hit("guard-global-exists", "frontend js", f, line, 1, `${n.left.argument.name} is in ${globals.get(n.left.argument.name)} | ${src.split("\n")[line - 1]}`);
    // `$("id")?.x` where the id stands in index.html itself.
    if (n.type === "MemberExpression" && n.optional && n.object.type === "CallExpression" && n.object.arguments.length === 1) {
      const c = src.slice(n.object.callee.start, n.object.callee.end), id = n.object.arguments[0].value;
      if ((c === "$" || c === "document.getElementById") && staticIds.has(id)) hit("guard-static-element", "frontend js", f, line, 0, `#${id} | ${src.split("\n")[line - 1]}`);
    }
    const fn = /^(FunctionDeclaration|FunctionExpression|ArrowFunctionExpression)$/.test(n.type);
    if (!fn) return;
    const up = anc[anc.length - 2];
    const name = n.id?.name || (up?.type === "VariableDeclarator" && up.id.name) || (up?.type === "Property" && up.key.name) || "";
    if (/Part\d+$/.test(name)) hit("sliced-function", "frontend js", f, line, size(n), name);
    if (size(n) >= 6) { const h = crypto.createHash("sha1").update(shape(n)).digest("hex"); if (!bodies.has(h)) bodies.set(h, []); bodies.get(h).push([f, line, size(n), name]); }
    if (n.type === "FunctionDeclaration") {
      if ((says.get(name) || 0) <= 1) hit(tested.has(name) ? "js-only-tests-call" : "js-uncalled", "frontend js", f, line, size(n), name);
      const one = n.body.body.length === 1 && n.body.body[0], call = one && (one.type === "ReturnStatement" ? one.argument : one.type === "ExpressionStatement" ? one.expression : null);
      if (call?.type === "CallExpression" && call.callee.type === "Identifier" && call.arguments.length === n.params.length && call.arguments.every((a, i) => a.type === "Identifier" && a.name === n.params[i].name))
        hit("wrapper-adds-nothing", "frontend js", f, line, size(n), `${name} -> ${src.slice(call.start, call.end)}`);
    }
    if (up?.type === "AssignmentExpression" && up.left.type === "MemberExpression" && up.left.property.type === "Identifier" && !up.left.computed && (says.get(up.left.property.name) || 0) <= 1)
      hit(tested.has(up.left.property.name) ? "js-only-tests-call" : "js-uncalled", "frontend js", f, line, size(n), src.slice(up.left.start, up.left.end));
    // Names a function makes and never reads.
    const made = new Map(), seen = new Map();
    walk.full(n.body, (x) => {
      if (x.type === "VariableDeclarator" && x.id.type === "Identifier") made.set(x.id.name, x);
      if (x.type === "FunctionDeclaration") made.set(x.id.name, x);
    });
    if (made.size) {
      for (const w of plain(src.slice(n.start, n.end), true).match(/[A-Za-z_$][\w$]*/g) || []) seen.set(w, (seen.get(w) || 0) + 1);
      for (const [v, x] of made) if (seen.get(v) === 1 && !told.has(x)) { told.add(x); hit("js-unread-local", "frontend js", f, x.loc.start.line, size(x), `${v} | ${src.slice(x.start, x.end)}`); }
    }
  });
}
const inside = new Set(); // a copy inside a copy is counted once
for (const places of bodies.values()) if (places.length > 1) for (const [f, n, k] of places) for (let i = n + 1; i < n + k; i++) inside.add(f + i);
for (const places of bodies.values()) if (places.length > 1) for (const [f, n, k, name] of places.slice(1)) if (!inside.has(f + n)) hit("js-copy", "frontend js", f, n, k, `${name} x${places.length}, first ${places[0][0]}:${places[0][1]} ${places[0][3]}`);

// ---- stylesheets
const words = new Set(), glued = new Set();
for (const f of product) {
  const t = plain(read(f), f.endsWith(".js"));
  for (const w of t.match(/[A-Za-z_][\w-]*/g) || []) words.add(w);
  // "wb-" + kind, `wb-${kind}`, f"wb-{kind}": any class may start with what comes before the join.
  for (const m of t.matchAll(/([A-Za-z_]\w*-[\w-]*)(?:\$\{|["'`]\s*\+|\{)/g)) glued.add(m[1]);
  for (const m of t.matchAll(/\}(-[\w-]+)/g)) glued.add(m[1]);
}
const named = (c) => words.has(c) || [...glued].some((g) => (g[0] === "-" ? c.endsWith(g) : c.startsWith(g)));
const memo = new Map(), isNamed = (c) => memo.get(c) ?? (memo.set(c, named(c)), memo.get(c));
// Commas outside brackets.
function splitTop(t) { const parts = [""]; let deep = 0; for (const c of t) { if (c === "(" || c === "[") deep++; if (c === ")" || c === "]") deep--; if (c === "," && !deep) parts.push(""); else parts[parts.length - 1] += c; } return parts.map((x) => x.trim()); }
// A selector is dead when a class or id it needs is named nowhere; in `:is(a, b)` every choice must be dead, `:not()` never counts.
function isDead(sel) {
  for (let m; (m = /:(is|where|has|not|host|slotted|nth-child|nth-last-child)\(/.exec(sel)); ) {
    let end = m.index + m[0].length, deep = 1;
    while (deep && end < sel.length) { if (sel[end] === "(") deep++; if (sel[end] === ")") deep--; end++; }
    if (/^(is|where|has)$/.test(m[1]) && splitTop(sel.slice(m.index + m[0].length, end - 1)).every(isDead)) return true;
    sel = sel.slice(0, m.index) + sel.slice(end);
  }
  return [...sel.replace(/\[[^\]]*\]/g, "").matchAll(/[.#]([A-Za-z_][\w-]*)/g)].some((m) => !isNamed(m[1]));
}
const blocks = new Map();
let allCss = "";
const buddy = /nmb|atl-|nm-|nmp|companion|desk-|buddy|\.atlas/; // the companions move by design
for (const f of css) allCss += plain(read(f), true);
for (const f of css) {
  const raw = read(f), t = raw.replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " "));
  const lineAt = (i) => t.slice(0, i).split("\n").length;
  const stack = [];
  let from = 0;
  for (let i = 0; i < t.length; i++) {
    if (t[i] === ";" && !stack.some((s) => s.rule)) from = i + 1;
    if (t[i] === "{") { const head = t.slice(from, i).trim(); stack.push({ head, at: i - t.slice(from, i).trimStart().length, open: i, rule: !head.startsWith("@") }); from = i + 1; }
    if (t[i] !== "}") continue;
    const s = stack.pop(); from = i + 1;
    if (!s) continue;
    const line = lineAt(s.at), k = lineAt(i) - line + 1, scope = stack.map((x) => x.head).join(" ");
    const kf = /^@(?:-webkit-)?keyframes\s+([\w-]+)/.exec(s.head);
    if (kf) { if ((allCss.match(new RegExp(`(?<![\\w-])${kf[1]}(?![\\w-])`, "g")) || []).length <= 1 && !words.has(kf[1])) hit("css-keyframes-unused", "frontend css", f, line, k, kf[1]); continue; }
    if (!s.rule || /@(-webkit-)?keyframes/.test(scope)) continue;
    const body = t.slice(s.open + 1, i), decls = body.split(";").map((d) => d.replace(/\s+/g, " ").trim()).filter(Boolean);
    const alts = splitTop(s.head), dead = alts.filter(isDead);
    if (dead.length === alts.length) hit("css-names-nothing", "frontend css", f, line, k, s.head);
    else if (dead.length) hit("css-names-nothing-part", "frontend css", f, line, dead.length, dead.join(", "));
    if (!decls.length) hit("css-empty-rule", "frontend css", f, line, k, s.head);
    const same = scope + "|" + s.head.replace(/\s+/g, " ") + "|" + decls.join(";");
    if (blocks.has(same)) hit("css-rule-twice", "frontend css", f, line, k, `${s.head} also ${blocks.get(same)}`); else blocks.set(same, `${f}:${line}`);
    if (decls.length >= 7) { const key = "D" + scope + [...decls].sort().join(";"); if (blocks.has(key)) hit("css-block-copied", "frontend css", f, line, k, `${s.head} same as ${blocks.get(key)}`); else blocks.set(key, `${f}:${line} ${s.head}`.slice(0, 120)); }
    const deco = [];
    if (/backdrop-filter:\s*(?!none)/.test(body)) deco.push("deco-glass");
    if (/(?:linear|radial|conic)-gradient/.test(body) && !/mask/.test(body)) deco.push(/background-clip:\s*text/.test(body) ? "deco-gradient-text" : "deco-gradient");
    if (/animation[^;]*infinite/.test(body) && !buddy.test(s.head + scope + f)) deco.push("deco-endless-motion");
    if (/box-shadow:[^;]*0 0 \d+px(?! 0 0)/.test(body) && !/inset/.test(body)) deco.push("deco-glow");
    if (/border-left:\s*[2-9]px solid/.test(body) || /border-inline-start:\s*[2-9]px solid/.test(body)) deco.push("deco-side-stripe");
    if (/:hover/.test(s.head) && /transform:[^;]*(?:translateY\(-|scale\(1)/.test(body)) deco.push("deco-hover-lift");
    for (const d of deco) hit(d, "frontend css", f, line, 1, `${s.head} { ${decls.join("; ")}`);
  }
}
// Style variables set and never read.
const readVars = new Set(), everything = allCss + product.map(read).join("\n") + files.filter((f) => /^frontend\/.*\.svg$/.test(f)).map(read).join("\n");
for (const m of everything.matchAll(/var\(\s*(--[\w-]+)/g)) readVars.add(m[1]);
for (const m of product.map(read).join("\n").matchAll(/["'`](--[\w-]+)/g)) readVars.add(m[1]);
for (const f of css) { const t = read(f).replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " ")); for (const m of t.matchAll(/(?:^|[;{\s])(--[\w-]+)\s*:/g)) if (!readVars.has(m[1])) hit("css-var-unread", "frontend css", f, t.slice(0, m.index).split("\n").length, 1, m[1]); }
