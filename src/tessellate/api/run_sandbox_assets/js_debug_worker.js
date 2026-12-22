
(function () {
  "use strict";
  var I = Interpreter, interp = null, breaks = {}, watches = [], seen = new WeakSet();
  var mode = "continue", base = 0, last = null, paused = null, finished = false, thrown = null, builtins = null;
  var STEP_BUDGET = 4000, REPR = 200, NAMES = 200;
  //: A statement is where a line stops, as a line is where VS Code stops.
  var SKIP = { BlockStatement: 1, FunctionDeclaration: 1, EmptyStatement: 1 };
  //: The lowering's own statements (a loop's close, the top-level wrapper) start
  //: with `__cl` or `__tl`; nobody wrote them, so no line stops on them.
  var code = "";
  function isStatement(node) {
    if (node.type === "ExpressionStatement" && /^\(?__(?:cl|tl)/.test(code.substr(node.start, 6))) return false;
    return /(?:Statement|Declaration)$/.test(node.type) && !SKIP[node.type];
  }
  function own(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  //: A value as the panel shows it: short, never the interpreter's insides.
  function show(v, depth) {
    depth = depth || 0;
    if (v === undefined) return "undefined";
    if (v === null) return "null";
    if (typeof v === "string") return depth ? JSON.stringify(v) : JSON.stringify(v);
    if (typeof v !== "object") return String(v);
    if (!(v instanceof I.Object)) return String(v);
    var p = v.properties || {};
    if (v.class === "Function") {
      var n = v.node && v.node.id ? v.node.id.name : "";
      return "function " + n + "()";
    }
    if (v.class === "Error") return String(interp.getProperty(v, "name") || "Error") + ": " + String(interp.getProperty(v, "message") || "");
    if (v.class === "RegExp" || v.class === "Date") return String(v.data);
    if (v.gs) return "Generator {}";
    if (p.__st !== undefined) return "Promise { " + (p.__st === 0 ? "<pending>" : (p.__st === 2 ? "<rejected> " : "") + show(p.__v, depth + 1)) + " }";
    if (p.__k) {
      var size = Number(p.size) || 0, held = [];
      for (var h = 0; h < Math.min(size, depth > 1 ? 0 : 30); h++) held.push(show(p.__k.properties[h], depth + 1) + (p.__v ? " => " + show(p.__v.properties[h], depth + 1) : ""));
      return clip((p.__v ? "Map(" : "Set(") + size + ") {" + held.join(", ") + (held.length < size ? "..." : "") + "}");
    }
    if (depth > 1) return v.class === "Array" ? "[...]" : "{...}";
    var parts = [];
    if (v.class === "Array") {
      var len = Number(p.length) || 0;
      for (var i = 0; i < Math.min(len, 50); i++) parts.push(show(p[i], depth + 1));
      if (len > 50) parts.push("...");
      return clip("[" + parts.join(", ") + "]");
    }
    for (var k in p) {
      if (!own(p, k)) continue;
      parts.push(k + ": " + show(p[k], depth + 1));
      if (parts.length >= 30) { parts.push("..."); break; }
    }
    return clip("{" + parts.join(", ") + "}");
  }
  function clip(t) { t = String(t); return t.length <= REPR ? t : t.slice(0, REPR - 3) + "..."; }
  function kind(v) {
    if (v === null) return "null";
    if (v instanceof I.Object) return v.class === "Function" ? "function" : v.class === "Array" ? "array" : "object";
    return typeof v;
  }
  //: A list or an object opens into its children (OPEN row 1058), CHILDREN at
  //: most, and a child that is one opens in turn, DEPTH levels down with
  //: DEEPER rows each level (L312). A value already on the way down (an
  //: object holding itself) keeps its short form, so the walk ends.
  var CHILDREN = 50, DEEPER = 20, DEPTH = 3;
  function children(v, depth, path) {
    depth = depth || 1; path = path || [];
    if (!(v instanceof I.Object) || (v.class !== "Array" && v.class !== "Object")) return null;
    var p = v.properties || {}, rows = [], total = 0, limit = depth === 1 ? CHILDREN : DEEPER, way = path.concat([v]);
    function row(name, item) {
      var r = { name: name, value: clip(show(item, 1)), type: kind(item) };
      var kids = depth < DEPTH && way.indexOf(item) < 0 ? children(item, depth + 1, way) : null;
      if (kids) r.children = kids;
      return r;
    }
    if (v.class === "Array") {
      total = Number(p.length) || 0;
      for (var i = 0; i < Math.min(total, limit); i++) rows.push(row("[" + i + "]", p[i]));
    } else {
      if (v.gs) return null;
      if (p.__k) {
        total = Number(p.size) || 0;
        for (var h = 0; h < Math.min(total, limit); h++) rows.push(p.__v ? row(show(p.__k.properties[h], 1), p.__v.properties[h]) : row("[" + h + "]", p.__k.properties[h]));
      } else for (var k in p) {
        if (!own(p, k) || (p.__st !== undefined && k.indexOf("__") === 0)) continue;
        total++;
        if (rows.length < limit) rows.push(row(k, p[k]));
      }
    }
    if (total > limit) rows.push({ name: "...", value: (total - limit) + " more", type: "" });
    return rows.length ? rows : null;
  }
  function names(props, skip) {
    var rows = [];
    for (var k in props) {
      if (!own(props, k) || (skip && skip[k]) || k.indexOf("__") === 0) continue;
      var row = { name: k, value: clip(show(props[k])), type: kind(props[k]) };
      var kids = children(props[k]);
      if (kids) row.children = kids;
      rows.push(row);
      if (rows.length >= NAMES) break;
    }
    return rows;
  }
  //: The call stack from the interpreter's own state stack: a call whose body
  //: is running opens a frame; every state with a location moves its frame's
  //: line, so a caller's line is its call and the top frame's is the stop.
  function frames(stack) {
    var out = [{ name: "(top level)", line: null, scope: interp.getGlobalScope() }];
    for (var i = 0; i < stack.length; i++) {
      var s = stack[i], n = s.node, top = out[out.length - 1];
      if (n.loc && n.end) {
        top.line = n.loc.start.line;
        if (s.scope) top.scope = s.scope;
      }
      //: The helpers below (promises, generators, spread) are the debugger's:
      //: their calls are not frames of the program.
      if ((n.type === "CallExpression" || n.type === "NewExpression") && s.doneExec_ && s.func_ && s.func_.node && s.func_.node.end) {
        var fn = s.func_.node, co = s.func_.coName;
        //: A top-level await's body is the file itself: its line and scope go to the base frame.
        if (co === "(top level)") { if (s.scope) top.scope = s.scope; continue; }
        out.push({ name: co || (fn.id && fn.id.name) || "(anonymous)", line: top.line, scope: s.scope });
      }
    }
    return out.reverse();
  }
  //: A watch, or a breakpoint's condition, evaluated against the stopped
  //: frame's variables: a name resolves through the frame's scopes to the
  //: interpreter's value, made native; anything else is this worker's own
  //: global (Math, JSON). Read-only by intent: it runs natively, not stepped.
  function evaluate(expr, scope) {
    function find(k) {
      for (var s = scope; s; s = s.parentScope) if (own(s.object.properties, k)) return s;
      return null;
    }
    var view = new Proxy({}, {
      has: function (t, k) { return typeof k === "string" && !!find(k); },
      get: function (t, k) {
        if (typeof k !== "string") return undefined;
        var s = find(k);
        if (!s) return undefined;
        var v = s.object.properties[k];
        try { return nativeOf(v); } catch (e) { return v; }
      },
    });
    return Function("__mmScope", "with (__mmScope) { return (" + expr + "\n); }")(view);
  }
  //: A watch's value is a native value (the proxy hands code real objects), so
  //: it opens by the same rule over plain arrays and objects.
  function nativeChildren(v, depth, path) {
    depth = depth || 1; path = path || [];
    if (!v || typeof v !== "object" || (!Array.isArray(v) && Object.getPrototypeOf(v) !== Object.prototype)) return null;
    var keys = Object.keys(v), limit = depth === 1 ? CHILDREN : DEEPER, way = path.concat([v]), rows = [];
    keys.slice(0, limit).forEach(function (k) {
      var item = v[k], r = { name: Array.isArray(v) ? "[" + k + "]" : k, value: showNative(item), type: item === null ? "null" : Array.isArray(item) ? "array" : typeof item };
      var kids = depth < DEPTH && way.indexOf(item) < 0 ? nativeChildren(item, depth + 1, way) : null;
      if (kids) r.children = kids;
      rows.push(r);
    });
    if (keys.length > limit) rows.push({ name: "...", value: (keys.length - limit) + " more", type: "" });
    return rows.length ? rows : null;
  }
  function nativeOf(v) {
    var p = v instanceof I.Object && v.properties;
    if (!p || !p.__k) return interp.pseudoToNative(v);
    var keys = interp.pseudoToNative(p.__k), values = p.__v && interp.pseudoToNative(p.__v);
    return values ? new Map(keys.map(function (k, i) { return [k, values[i]]; })) : new Set(keys);
  }
  function showNative(r) {
    if (r instanceof Map || r instanceof Set) return clip((r instanceof Map ? "Map(" : "Set(") + r.size + ") " + JSON.stringify(Array.from(r)));
    if (typeof r === "string") return clip(JSON.stringify(r));
    if (r && typeof r === "object") { try { return clip(JSON.stringify(r)); } catch (e) { return clip(String(r)); } }
    return clip(String(r));
  }
  function snapshot(reason, fr, line, text) {
    var top = fr[0], locals = [], globals = [];
    var global = interp.getGlobalScope();
    //: A top-level await's file is a function's body: its frame shows its scope's names as locals.
    if (fr.length > 1 || top.scope !== global) {
      for (var s = top.scope; s && s !== global; s = s.parentScope) locals = locals.concat(names(s.object.properties, { "this": 1, arguments: 1 }));
      globals = names(global.object.properties, builtins);
    } else {
      locals = names(global.object.properties, builtins);
    }
    var w = [];
    for (var i = 0; i < watches.length; i++) {
      try {
        var got = evaluate(watches[i], top.scope), entry = { expr: watches[i], value: showNative(got) };
        var kids = nativeChildren(got);
        if (kids) entry.children = kids;
        w.push(entry);
      }
      catch (e) { w.push({ expr: watches[i], error: String(e && e.name || "Error") + ": " + String(e && e.message || e) }); }
    }
    return {
      t: "stop", reason: reason, line: line, text: text || "",
      locals: locals, globals: globals, watches: w,
      stack: fr.map(function (f) { return { name: f.name, line: f.line }; }),
    };
  }
  function lineNow() {
    var stack = interp.getStateStack();
    for (var i = stack.length - 1; i >= 0; i--) if (stack[i].node.loc && stack[i].node.end) return stack[i].node.loc.start.line;
    return null;
  }
  //: Console rows, with the line that called them.
  function fmt(v) { return typeof v === "string" ? v : show(v); }
  //: Ordinary ES5, read by the interpreter itself ahead of the program: the
  //: helpers the lowering pass calls (spread, rest, for...of, `new` with a
  //: spread, tagged templates), a Promise, and the drivers of an async
  //: function and `yield*`. Its nodes carry no `end`, so the interpreter runs
  //: through it in one go, the stepper never stops in it and its calls are not frames of the program.
  function POLY() {
    var g = this;
    function drain(v, what) {
      if (v != null && v.__k) v = v.entries();
      if (v == null) throw new TypeError("Debug steps " + what + " over an array or a string only, or a generator");
      if (typeof v.length === "number") return v;
      if (typeof v.next !== "function") throw new TypeError("Debug steps " + what + " over an array or a string only, or a generator");
      var out = [], r;
      while (!(r = v.next()).done) out.push(r.value);
      return out;
    }
    g.__spr = function (v) { return Array.prototype.slice.call(drain(v, "spread")); };
    g.__forOf = function (v) { return drain(v, "destructuring"); };
    g.__iter = function (v) {
      if (v != null && v.__k) v = v.entries();
      if (v != null && typeof v.length !== "number" && typeof v.next === "function") return v;
      if (v == null || typeof v.length !== "number") throw new TypeError("Debug steps for...of over an array or a string only, or a generator");
      var i = 0;
      return { next: function () { return i < v.length ? { value: v[i++], done: false } : { value: undefined, done: true }; } };
    };
    g.__rest = function (o, ks) { var r = {}; for (var k in o) { if (Object.prototype.hasOwnProperty.call(o, k) && ks.indexOf(k) < 0) r[k] = o[k]; } return r; };
    g.__ospr = function (t) { for (var i = 1; i < arguments.length; i++) { var s = arguments[i]; if (s != null) { for (var k in s) { if (Object.prototype.hasOwnProperty.call(s, k)) t[k] = s[k]; } } } return t; };
    g.__tt = function (c, r) { c.raw = r; return c; };
    g.__new = function (F, a) {
      switch (a.length) {
        case 0: return new F();
        case 1: return new F(a[0]);
        case 2: return new F(a[0], a[1]);
        case 3: return new F(a[0], a[1], a[2]);
        case 4: return new F(a[0], a[1], a[2], a[3]);
        case 5: return new F(a[0], a[1], a[2], a[3], a[4]);
        case 6: return new F(a[0], a[1], a[2], a[3], a[4], a[5]);
        case 7: return new F(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
      }
      var o = Object.create(F.prototype), r = F.apply(o, a);
      return r !== null && typeof r === "object" ? r : o;
    };
    g.__yieldStar = function (it) {
      it = g.__iter(it);
      var r, sent;
      while (!(r = it.next(sent)).done) sent = g.__yield(r.value);
      return r.value;
    };
    g.String.raw = function (s) {
      var out = s.raw[0];
      for (var i = 1; i < s.raw.length; i++) out += (i < arguments.length ? String(arguments[i]) : "") + s.raw[i];
      return out;
    };
    function settle(p, st, v) {
      p.__st = st; p.__v = v;
      var q = p.__q;
      p.__q = [];
      if (st === 2 && !q.length) g.__unhandled(p);
      for (var i = 0; i < q.length; i++) react(p, q[i]);
    }
    function react(p, h) {
      g.__micro(function () {
        var cb = p.__st === 1 ? h.ok : h.no, out;
        if (typeof cb !== "function") { if (p.__st === 1) adopt(h.p, p.__v); else settle(h.p, 2, p.__v); return; }
        try { out = cb(p.__v); } catch (e) { settle(h.p, 2, e); return; }
        adopt(h.p, out);
      });
    }
    function adopt(p, v) {
      if (v === p) { settle(p, 2, new TypeError("Chaining cycle detected for promise")); return; }
      if (v !== null && (typeof v === "object" || typeof v === "function")) {
        var then;
        try { then = v.then; } catch (e) { settle(p, 2, e); return; }
        if (typeof then === "function") {
          g.__micro(function () {
            var once = false;
            try {
              then.call(v, function (x) { if (!once) { once = true; adopt(p, x); } }, function (e) { if (!once) { once = true; settle(p, 2, e); } });
            } catch (e) { if (!once) { once = true; settle(p, 2, e); } }
          });
          return;
        }
      }
      settle(p, 1, v);
    }
    function Promise(executor) {
      if (!(this instanceof Promise)) throw new TypeError("Promise constructor cannot be invoked without 'new'");
      if (typeof executor !== "function") throw new TypeError("Promise resolver " + executor + " is not a function");
      this.__st = 0; this.__v = undefined; this.__q = [];
      var self = this, once = false;
      try {
        executor(function (v) { if (!once) { once = true; adopt(self, v); } }, function (e) { if (!once) { once = true; settle(self, 2, e); } });
      } catch (e) { if (!once) { once = true; settle(self, 2, e); } }
    }
    Promise.prototype.then = function (ok, no) {
      var child = new Promise(function () {}), h = { ok: ok, no: no, p: child };
      if (this.__st === 0) this.__q.push(h);
      else { if (this.__st === 2) g.__handled(this); react(this, h); }
      return child;
    };
    Promise.prototype["catch"] = function (no) { return this.then(undefined, no); };
    Promise.prototype["finally"] = function (f) {
      return this.then(function (v) { return Promise.resolve(f()).then(function () { return v; }); },
        function (e) { return Promise.resolve(f()).then(function () { throw e; }); });
    };
    Promise.resolve = function (v) { return v instanceof Promise ? v : new Promise(function (res) { res(v); }); };
    Promise.reject = function (e) { return new Promise(function (res, rej) { rej(e); }); };
    function each(xs, fn) {
      var list = Array.prototype.slice.call(drain(xs, "Promise combinators")), out = new Array(list.length), left = list.length;
      return { list: list, out: out, left: left };
    }
    Promise.all = function (xs) {
      return new Promise(function (res, rej) {
        var e = each(xs), n = e.left;
        if (!n) return res([]);
        e.list.forEach(function (x, i) { Promise.resolve(x).then(function (v) { e.out[i] = v; if (--n === 0) res(e.out); }, rej); });
      });
    };
    Promise.allSettled = function (xs) {
      return new Promise(function (res) {
        var e = each(xs), n = e.left;
        if (!n) return res([]);
        e.list.forEach(function (x, i) {
          Promise.resolve(x).then(function (v) { e.out[i] = { status: "fulfilled", value: v }; if (--n === 0) res(e.out); },
            function (r) { e.out[i] = { status: "rejected", reason: r }; if (--n === 0) res(e.out); });
        });
      });
    };
    Promise.race = function (xs) {
      return new Promise(function (res, rej) { each(xs).list.forEach(function (x) { Promise.resolve(x).then(res, rej); }); });
    };
    Promise.any = function (xs) {
      return new Promise(function (res, rej) {
        var e = each(xs), n = e.left;
        if (!n) return rej(new Error("All promises were rejected"));
        e.list.forEach(function (x, i) {
          Promise.resolve(x).then(res, function (r) { e.out[i] = r; if (--n === 0) { var err = new Error("All promises were rejected"); err.errors = e.out; rej(err); } });
        });
      });
    };
    g.Promise = Promise;
    g.__tl = function (self, fn) { return g.__async(self, fn, "(top level)"); };
    g.__close = function (it, r) { if (r && !r.done && typeof it["return"] === "function") it["return"](); };
    g.__aclose = function (it, r) { if (r && !r.done && typeof it["return"] === "function") return it["return"](); };
    g.__aiter = function (v) {
      if (v != null && typeof v.length !== "number" && typeof v.next === "function") return v;
      var s = g.__iter(v);
      return { next: function () { var r = s.next(); return Promise.resolve(r.value).then(function (x) { return { value: x, done: r.done }; }); } };
    };
    var AW = {};
    g.__aw = function (v) { return g.__yield({ __aw: AW, v: v }); };
    g.__ayieldStar = function (it) {
      it = g.__aiter(it);
      var r, sent;
      while (!(r = g.__aw(it.next(sent))).done) sent = g.__yield(r.value);
      return r.value;
    };
    //: An async generator is a generator whose `await`s are tagged (`__aw`) so
    //: the driver can tell them from its `yield`s; requests wait in a queue.
    g.__asyncgen = function (self, fn, name) {
      var gen = g.__gen(self, fn, name), queue = [], busy = false, o = {};
      function pump() {
        if (busy || !queue.length) return;
        busy = true;
        var req = queue[0];
        function done(ok, v) { queue.shift(); busy = false; if (ok) req.res(v); else req.rej(v); pump(); }
        function run(how, arg) {
          var r;
          try { r = gen[how](arg); } catch (e) { done(false, e); return; }
          var v = r.value;
          if (!r.done && v && v.__aw === AW) { Promise.resolve(v.v).then(function (x) { run("next", x); }, function (e) { run("throw", e); }); return; }
          Promise.resolve(v).then(function (x) { done(true, { value: x, done: r.done }); }, function (e) { if (r.done) done(false, e); else run("throw", e); });
        }
        run(req.how, req.arg);
      }
      ["next", "return", "throw"].forEach(function (how) {
        o[how] = function (arg) { return new Promise(function (res, rej) { queue.push({ how: how, arg: arg, res: res, rej: rej }); pump(); }); };
      });
      return o;
    };
    g.__async = function (self, fn, name) {
      var gen = g.__gen(self, fn, name);
      return new Promise(function (res, rej) {
        function step(how, arg) {
          var r;
          try { r = gen[how](arg); } catch (e) { rej(e); return; }
          if (r.done) { res(r.value); return; }
          Promise.resolve(r.value).then(function (v) { step("next", v); }, function (e) { step("throw", e); });
        }
        step("next");
      });
    };
  }

  //: What a run has and the interpreter, which is ES5, does not: the string, array, object, number and Math built-ins of
  //: every current browser, Map and Set. ES5 again, read ahead of the program and never stepped into.
  function BUILTINS() {
    var g = this, A = Array.prototype, S = String.prototype;
    function add(on, list) { for (var k in list) if (!(k in on)) Object.defineProperty(on, k, { value: list[k], writable: true, configurable: true, enumerable: false }); }
    function same(a, b) { return a === b || (a !== a && b !== b); }
    //: What `keys()` and its like answer: a list that a loop, a spread and `next()` all read.
    function walk(list) { var i = 0; add(list, { next: function () { return i < list.length ? { value: list[i++], done: false } : { value: undefined, done: true }; } }); return list; }
    function seek(xs, fn, self, back) {
      for (var n = 0; n < xs.length; n++) { var i = back ? xs.length - 1 - n : n; if (fn.call(self, xs[i], i, xs)) return i; }
      return -1;
    }
    function pad(s, to, by) { by = by === undefined ? " " : String(by); var out = ""; while (by && out.length < to - s.length) out += by; return out.slice(0, Math.max(0, to - s.length)); }
    function flat(xs, depth, out) { xs.forEach(function (x) { if (Array.isArray(x) && depth > 0) flat(x, depth - 1, out); else out.push(x); }); return out; }
    function at(xs, i) { i = Math.trunc(i) || 0; return i < 0 ? xs.length + i : i; }
    function plain(s, what) { if (what instanceof RegExp) throw new TypeError("First argument must not be a regular expression"); return String(what); }
    add(Math, {
      trunc: function (x) { x = +x; return x < 0 ? Math.ceil(x) : Math.floor(x); }, sign: function (x) { x = +x; return x > 0 ? 1 : x < 0 ? -1 : x; },
      cbrt: function (x) { var r = Math.round(Math.pow(Math.abs(x), 1 / 3)); r = r * r * r === Math.abs(x) ? r : Math.pow(Math.abs(x), 1 / 3); return x < 0 ? -r : r; },
      log2: function (x) { var r = Math.log(x) * Math.LOG2E, n = Math.round(r); return Math.pow(2, n) === +x ? n : r; },
      log10: function (x) { var r = Math.log(x) * Math.LOG10E, n = Math.round(r); return Math.abs(r - n) < 1e-13 ? n : r; },
      hypot: function () { var t = 0; for (var i = 0; i < arguments.length; i++) t += arguments[i] * arguments[i]; return Math.sqrt(t); },
    });
    add(Number, {
      EPSILON: Math.pow(2, -52), MAX_SAFE_INTEGER: 9007199254740991, MIN_SAFE_INTEGER: -9007199254740991, parseFloat: parseFloat, parseInt: parseInt,
      isFinite: function (x) { return typeof x === "number" && isFinite(x); }, isNaN: function (x) { return typeof x === "number" && x !== x; },
      isInteger: function (x) { return Number.isFinite(x) && Math.floor(x) === x; }, isSafeInteger: function (x) { return Number.isInteger(x) && Math.abs(x) <= 9007199254740991; },
    });
    add(S, {
      repeat: function (n) { n = Math.trunc(n) || 0; if (n < 0) throw new RangeError("Invalid count value: " + n); var s = String(this), out = ""; while (n-- > 0) out += s; return out; },
      includes: function (x, from) { return String(this).indexOf(plain(this, x), from) >= 0; },
      startsWith: function (x, from) { x = plain(this, x); return String(this).substr(from || 0, x.length) === x; },
      endsWith: function (x, end) { x = plain(this, x); var s = String(this).slice(0, end === undefined ? undefined : end); return x === "" || s.slice(-x.length) === x; },
      padStart: function (to, by) { return pad(this, to, by) + this; }, padEnd: function (to, by) { return this + pad(this, to, by); },
      trimStart: function () { return String(this).replace(/^\s+/, ""); }, trimEnd: function () { return String(this).replace(/\s+$/, ""); },
      at: function (i) { return String(this)[at(this, i)]; },
      codePointAt: function (i) { i = i || 0; var a = this.charCodeAt(i), b = this.charCodeAt(i + 1); if (a !== a) return undefined; return a >= 55296 && a < 56320 && b >= 56320 && b < 57344 ? (a - 55296) * 1024 + b - 56320 + 65536 : a; },
      replaceAll: function (what, by) {
        if (what instanceof RegExp) { if (!what.global) throw new TypeError("replaceAll must be called with a global RegExp"); return this.replace(what, by); }
        var s = String(this);
        return s.split(String(what)).reduce(function (out, part) { return out + (typeof by === "function" ? by(String(what), out.length, s) : String(by)) + part; });
      },
      matchAll: function (re) { var out = [], m, r = new RegExp(re.source, "g" + (re.ignoreCase ? "i" : "") + (re.multiline ? "m" : "")); while ((m = r.exec(this))) { out.push(m); if (m[0] === "") r.lastIndex++; } return walk(out); },
    });
    add(A, {
      find: function (fn, self) { return this[seek(this, fn, self)]; }, findIndex: function (fn, self) { return seek(this, fn, self); },
      findLast: function (fn, self) { return this[seek(this, fn, self, true)]; }, findLastIndex: function (fn, self) { return seek(this, fn, self, true); },
      includes: function (x) { return seek(this, function (y) { return same(x, y); }) >= 0; }, at: function (i) { return this[at(this, i)]; },
      fill: function (x, from, to) { var n = this.length; from = from === undefined ? 0 : at(this, from); to = to === undefined ? n : at(this, to); for (var i = from; i < to; i++) this[i] = x; return this; },
      flat: function (depth) { return flat(this, depth === undefined ? 1 : depth, []); }, flatMap: function (fn, self) { return flat(this.map(fn, self), 1, []); },
      toSorted: function (by) { return this.slice().sort(by); }, toReversed: function () { return this.slice().reverse(); },
      "with": function (i, x) { var out = this.slice(); out[at(this, i)] = x; return out; },
      keys: function () { return walk(Array.from(this, function (_, i) { return i; })); }, values: function () { return walk(this.slice()); },
      entries: function () { return walk(Array.from(this, function (x, i) { return [i, x]; })); },
    });
    add(Array, {
      of: function () { return A.slice.call(arguments); },
      from: function (v, fn, self) {
        var list = v != null && (v.__k || typeof v.length !== "number") && (v.__k || typeof v.next === "function") ? g.__spr(v) : v, out = [], n = list == null ? 0 : Number(list.length) || 0;
        if (v == null) throw new TypeError(v + " is not iterable");
        for (var i = 0; i < n; i++) out.push(fn ? fn.call(self, list[i], i) : list[i]);
        return out;
      },
    });
    add(Object, {
      is: function (a, b) { return a === b ? a !== 0 || 1 / a === 1 / b : a !== a && b !== b; },
      assign: function (to) { for (var i = 1; i < arguments.length; i++) if (arguments[i] != null) Object.keys(Object(arguments[i])).forEach(function (k) { to[k] = this[k]; }, arguments[i]); return to; },
      entries: function (o) { return Object.keys(o).map(function (k) { return [k, o[k]]; }); }, values: function (o) { return Object.keys(o).map(function (k) { return o[k]; }); },
      fromEntries: function (list) { var o = {}; g.__spr(list).forEach(function (pair) { o[pair[0]] = pair[1]; }); return o; },
    });
    add(String, { fromCodePoint: function () { return A.map.call(arguments, function (c) { return c < 65536 ? String.fromCharCode(c) : String.fromCharCode(55296 + ((c - 65536) >> 10), 56320 + ((c - 65536) & 1023)); }).join(""); } });
    //: Map and Set hold their keys in order in `__k`; the place of a plain key is looked up by its type and text.
    function hidden(on, name, value) { Object.defineProperty(on, name, { value: value, writable: true, configurable: true, enumerable: false }); }
    function place(on, key) {
      if (key === null || (typeof key !== "object" && typeof key !== "function")) { var i = on.__i[typeof key + ":" + key]; return i === undefined ? -1 : i; }
      return on.__k.indexOf(key);
    }
    function sync(on) { hidden(on, "size", on.__k.length); return on; }
    function put(on, key, value) {
      var i = place(on, key);
      if (i < 0) { i = on.__k.push(key) - 1; if (key === null || (typeof key !== "object" && typeof key !== "function")) on.__i[typeof key + ":" + key] = i; }
      if (on.__v) on.__v[i] = value;
      return sync(on);
    }
    function wipe(on, map) { hidden(on, "__k", []); hidden(on, "__i", Object.create(null)); if (map) hidden(on, "__v", []); return sync(on); }
    var shared = {
      has: function (key) { return place(this, key) >= 0; }, clear: function () { wipe(this, Boolean(this.__v)); },
      "delete": function (key) {
        var i = place(this, key);
        if (i < 0) return false;
        var keys = this.__k, values = this.__v; wipe(this, Boolean(values));
        for (var j = 0; j < keys.length; j++) if (j !== i) put(this, keys[j], values && values[j]);
        return true;
      },
      keys: function () { return walk(this.__k.slice()); }, values: function () { return walk((this.__v || this.__k).slice()); },
      entries: function () { var v = this.__v; return walk(v ? this.__k.map(function (k, i) { return [k, v[i]]; }) : this.__k.slice()); },
      forEach: function (fn, self) { for (var i = 0; i < this.__k.length; i++) fn.call(self, (this.__v || this.__k)[i], this.__k[i], this); },
    };
    function Map(list) {
      if (!(this instanceof Map)) throw new TypeError("Constructor Map requires 'new'");
      wipe(this, true);
      if (list != null) g.__spr(list).forEach(function (pair) { put(this, pair[0], pair[1]); }, this);
    }
    function Set(list) {
      if (!(this instanceof Set)) throw new TypeError("Constructor Set requires 'new'");
      wipe(this, false);
      if (list != null) g.__spr(list).forEach(function (x) { put(this, x); }, this);
    }
    add(Map.prototype, shared); add(Set.prototype, shared);
    add(Map.prototype, { get: function (key) { var i = place(this, key); return i < 0 ? undefined : this.__v[i]; }, set: function (key, value) { return put(this, key, value); } });
    add(Set.prototype, { add: function (x) { return put(this, x); } });
    hidden(g, "Map", Map); hidden(g, "Set", Set); hidden(g, "WeakMap", Map); hidden(g, "WeakSet", Set); hidden(g, "globalThis", g);
    hidden(g, "queueMicrotask", function (fn) { g.__micro(fn); });
  }

  //: Generators (and async functions, which are generators a promise drives).
  //: The interpreter keeps its call stack as data, so a generator is a slice
  //: of it: `next` pushes the slice back above the call, `yield` takes it off
  //: again and hands the call its value. A marker state sits under the slice
  //: so a body that returns is told from one that yields.
  var unhandled = [];
  function coroutines(it, g) {
    function result(v, done) {
      var o = it.createObjectProto(it.OBJECT_PROTO);
      it.setProperty(o, "value", v);
      it.setProperty(o, "done", done);
      return o;
    }
    it.stepFunctions_.GenFrame_ = function (stack, state) {
      var st = state.gen;
      stack.pop();
      st.done = true; st.running = false; st.frames = null;
      stack[stack.length - 1].value = result(state.value, true);
    };
    function resume(gen, how, v) {
      var st = gen && gen.gs, stack = it.getStateStack(), call = stack[stack.length - 1];
      if (!st) it.throwException(it.TYPE_ERROR, how + " method called on incompatible receiver");
      if (st.running) it.throwException(it.TYPE_ERROR, "Generator is already running");
      if (st.done || (!st.started && how !== "next")) {
        st.done = true;
        if (how === "throw") it.throwException(v);
        return result(how === "return" ? v : undefined, true);
      }
      st.running = true;
      if (!st.started) {
        st.started = true;
        var mark = new I.State({ type: "GenFrame_", end: 1 }, call.scope), node = it.newNode(), at = new I.State(node, call.scope);
        mark.gen = st;
        node.type = "CallExpression";
        at.doneCallee_ = 2; at.funcThis_ = st.self; at.func_ = st.fn; at.doneArgs_ = true; at.arguments_ = [];
        stack.push(mark, at);
        return undefined;
      }
      var frames = st.frames;
      st.frames = null;
      for (var i = 0; i < frames.length; i++) stack.push(frames[i]);
      //: `return` unwinds from the yield, so a `finally` on the way runs (and may yield).
      if (how === "return") {
        //: Not `unwind`, which would stop at the `yield` call's own state as if it
        //: were the function returning: the innermost `try` above the body's call
        //: takes the return (its `finally` runs, even one that yields); with none,
        //: the call itself returns it.
        var at = stack.length - frames.length + 1, j = stack.length - 1;
        while (j > at && stack[j].node.type !== "TryStatement") j--;
        stack.length = j + 1;
        if (j > at) stack[j].cv = { type: I.Completion.RETURN, value: v, label: undefined };
        else stack[at].value = v;
        return undefined;
      }
      if (how === "throw") it.throwException(v);
      frames[frames.length - 1].value = v;
      return undefined;
    }
    var proto = it.createObjectProto(it.OBJECT_PROTO);
    ["next", "return", "throw"].forEach(function (how) {
      it.setProperty(proto, how, it.createNativeFunction(function (v) { return resume(this, how, v); }), I.NONENUMERABLE_DESCRIPTOR);
    });
    it.setProperty(g, "__gen", it.createNativeFunction(function (self, fn, name) {
      //: The frame of a resumed body is named for its function (`frames`).
      if (typeof name === "string") fn.coName = name;
      var gen = it.createObjectProto(proto);
      gen.gs = { self: self, fn: fn, started: false, done: false, running: false, frames: null };
      return gen;
    }));
    it.setProperty(g, "__yield", it.createNativeFunction(function (v) {
      var stack = it.getStateStack(), m = stack.length - 1;
      while (m >= 0 && stack[m].node.type !== "GenFrame_") m--;
      if (m < 1) it.throwException(it.SYNTAX_ERROR, "yield or await outside a generator or an async function");
      var st = stack[m].gen;
      st.frames = stack.splice(m);
      st.running = false;
      stack[stack.length - 1].value = result(v, false);
    }));
    //: A reaction runs before any timer: a task due since the start of time,
    //: queued behind the ones already waiting.
    it.setProperty(g, "__micro", it.createNativeFunction(function (fn) {
      var node = it.newNode(), task = new I.Task(fn, [], it.globalScope, node, -1), at = 0;
      node.type = "CallExpression";
      task.time = 0;
      while (at < it.tasks.length && it.tasks[at].time === 0) at++;
      it.tasks.splice(at, 0, task);
    }));
    //: A rejection nothing has caught by the time the program is idle is
    //: reported, as node does.
    it.setProperty(g, "__unhandled", it.createNativeFunction(function (p) { unhandled.push(p); }));
    it.setProperty(g, "__handled", it.createNativeFunction(function (p) {
      var at = unhandled.indexOf(p);
      if (at >= 0) unhandled.splice(at, 1);
    }));
    it.polyfills_.push("(" + POLY + ").call(this);", "(" + BUILTINS + ").call(this);");
  }

  //: A file of tests (L314): the page's `describe`, `it`, `expect` harness
  //: (run-tests.js) written again in ES5, since the interpreter has no
  //: spread, classes or Map. Its text runs as a polyfill, so its frames are
  //: hidden and only the document's own test bodies stop. The tests start from
  //: a task the driver queues once the file's top level, its promise reactions and
  //: its timers are done; each test row goes up as the page's harness sends it.
  function TESTS() {
    var g = this, tests = [], scopes = [{ name: "", before: [], after: [] }], passed = 0, failed = 0, skipped = 0, t0 = Date.now();
    function Failure(message) { this.message = message; this.failure = true; this.line = __line(); }
    function show(v) {
      if (typeof v === "string") return JSON.stringify(v);
      if (typeof v === "function") return "[Function " + (v.name || "anonymous") + "]";
      if (v instanceof Error) return v.name + ": " + v.message;
      try { var j = JSON.stringify(v); return j === undefined ? String(v) : j; } catch (e) { return String(v); }
    }
    function same(a, b) { return a === b ? (a !== 0 || 1 / a === 1 / b) : (a !== a && b !== b); }
    function equal(a, b) {
      if (same(a, b)) return true;
      if (typeof a !== "object" || typeof b !== "object" || !a || !b) return false;
      if (Array.isArray(a) !== Array.isArray(b) || Object.getPrototypeOf(a) !== Object.getPrototypeOf(b)) return false;
      if (a instanceof Date) return a.getTime() === b.getTime();
      var ka = Object.keys(a);
      return ka.length === Object.keys(b).length && ka.every(function (k) { return Object.prototype.hasOwnProperty.call(b, k) && equal(a[k], b[k]); });
    }
    function add(name, fn, skip) {
      var path = scopes.slice(1).map(function (s) { return s.name; }).concat(String(name));
      var before = [], after = [];
      scopes.forEach(function (s) { before = before.concat(s.before); after = s.after.concat(after); });
      tests.push({ name: path.join(" > "), fn: fn, skip: skip, line: __line(), before: before, after: after });
    }
    g.describe = function (name, fn) {
      scopes.push({ name: String(name), before: [], after: [] });
      try { fn(); } finally { scopes.pop(); }
    };
    g.describe.skip = function () {};
    g.it = function (name, fn) { add(name, fn, false); };
    g.it.skip = function (name, fn) { add(name, fn, true); };
    g.test = g.it;
    g.beforeEach = function (fn) { scopes[scopes.length - 1].before.push(fn); };
    g.afterEach = function (fn) { scopes[scopes.length - 1].after.push(fn); };
    function matchers(actual, negate) {
      function check(pass, said, expected) {
        if (pass === negate) {
          var lines = ["expect(received)" + (negate ? ".not" : "") + "." + said];
          if (expected !== undefined) lines.push("Expected: " + (negate ? "not " : "") + show(expected));
          lines.push("Received: " + show(actual));
          throw new Failure(lines.join("\n"));
        }
      }
      function thrown() {
        try { actual(); } catch (error) { return { error: error }; }
        return null;
      }
      return {
        toBe: function (e) { check(same(actual, e), "toBe(expected)", e); },
        toEqual: function (e) { check(equal(actual, e), "toEqual(expected)", e); },
        toStrictEqual: function (e) { check(equal(actual, e), "toStrictEqual(expected)", e); },
        toBeTruthy: function () { check(Boolean(actual), "toBeTruthy()"); },
        toBeFalsy: function () { check(!actual, "toBeFalsy()"); },
        toBeNull: function () { check(actual === null, "toBeNull()"); },
        toBeUndefined: function () { check(actual === undefined, "toBeUndefined()"); },
        toBeDefined: function () { check(actual !== undefined, "toBeDefined()"); },
        toBeNaN: function () { check(actual !== actual, "toBeNaN()"); },
        toBeGreaterThan: function (e) { check(actual > e, "toBeGreaterThan(expected)", e); },
        toBeGreaterThanOrEqual: function (e) { check(actual >= e, "toBeGreaterThanOrEqual(expected)", e); },
        toBeLessThan: function (e) { check(actual < e, "toBeLessThan(expected)", e); },
        toBeLessThanOrEqual: function (e) { check(actual <= e, "toBeLessThanOrEqual(expected)", e); },
        toBeCloseTo: function (e, digits) { check(Math.abs(actual - e) < Math.pow(10, -(digits === undefined ? 2 : digits)) / 2, "toBeCloseTo(expected)", e); },
        toBeInstanceOf: function (e) { check(actual instanceof e, "toBeInstanceOf(expected)", e); },
        toContain: function (e) { check(actual != null && (typeof actual === "string" ? actual.indexOf(e) >= 0 : Array.isArray(actual) && actual.indexOf(e) >= 0), "toContain(expected)", e); },
        toHaveLength: function (e) { check(actual != null && actual.length === e, "toHaveLength(expected)", e); },
        toHaveProperty: function (key) { check(actual != null && key in Object(actual), "toHaveProperty(key)", key); },
        toMatch: function (e) { check(typeof actual === "string" && (e instanceof RegExp ? e.test(actual) : actual.indexOf(e) >= 0), "toMatch(expected)", String(e)); },
        toThrow: function (e) {
          var got = typeof actual === "function" ? thrown() : null;
          var message = got ? String((got.error && got.error.message) || got.error) : "";
          var pass = Boolean(got) && (e === undefined || (e instanceof RegExp ? e.test(message) : typeof e === "function" ? got.error instanceof e : message.indexOf(String(e)) >= 0));
          check(pass, "toThrow(expected)", e === undefined ? undefined : String(e));
        },
      };
    }
    g.expect = function (actual) {
      var m = matchers(actual, false);
      m.not = matchers(actual, true);
      return m;
    };
    //: A hook or a body may return a promise: the next step waits for it.
    function call(fn, ok, bad) {
      var r;
      try { r = fn(); } catch (e) { return bad(e); }
      if (r && typeof r.then === "function") r.then(function () { ok(); }, bad); else ok();
    }
    function series(list, ok, bad, i) {
      i = i || 0;
      if (i >= list.length) return ok();
      call(list[i], function () { series(list, ok, bad, i + 1); }, bad);
    }
    function run(i) {
      if (i >= tests.length) return __testsDone(passed, failed, skipped, Date.now() - t0);
      var t = tests[i], start = Date.now();
      if (t.skip) { skipped++; __testRow(t.name, "skip", 0, "", t.line); return run(i + 1); }
      function finish(err) {
        if (err) {
          failed++;
          var text = err && err.failure ? err.message : ((err && err.name) || "Error") + ": " + ((err && err.message) || err);
          __testRow(t.name, "fail", Date.now() - start, text, (err && err.line) || t.line);
        } else {
          passed++;
          __testRow(t.name, "pass", Date.now() - start, "", t.line);
        }
        run(i + 1);
      }
      series(t.before, function () {
        call(t.fn, function () { series(t.after, finish, finish); }, function (e) { series(t.after, function () { finish(e); }, function () { finish(e); }); });
      }, finish);
    }
    g.__runTests = function () { run(0); };
  }
  function testsPoly(it, g) {
    it.setProperty(g, "__line", it.createNativeFunction(function () { return lineNow(); }));
    it.setProperty(g, "__testRow", it.createNativeFunction(function (name, state, ms, text, line) {
      postMessage({ t: "test", name: String(name), state: String(state), ms: Number(ms) || 0, text: String(text || ""), line: line || null });
    }));
    it.setProperty(g, "__testsDone", it.createNativeFunction(function (passed, failed, skipped, ms) {
      postMessage({ t: "tests-done", passed: Number(passed), failed: Number(failed), skipped: Number(skipped), ms: Number(ms) || 0 });
    }));
    it.polyfills_.push("(" + TESTS + ").call(this);");
  }

  //: What was picked for the run, frozen all the way down as Run's own copy is: the interpreter keeps a property's flags itself.
  function sealed(it, value) {
    if (!(value instanceof I.Object)) return value;
    Object.keys(value.properties).forEach(function (k) {
      if (k !== "length") it.setProperty(value, k, sealed(it, value.properties[k]), { writable: false, enumerable: true, configurable: false });
    });
    value.preventExtensions = true;
    Object.freeze(value.properties);
    return value;
  }

  function init(it, g) {
    var con = it.nativeToPseudo({});
    ["log", "info", "warn", "error", "debug"].forEach(function (k) {
      it.setProperty(con, k, it.createNativeFunction(function () {
        var parts = [];
        for (var i = 0; i < arguments.length; i++) parts.push(fmt(arguments[i]));
        postMessage({ t: "log", level: k, text: parts.join(" "), line: lineNow() });
      }));
    });
    it.setProperty(g, "console", con);
    if (DATA) it.setProperty(g, "notebook", sealed(it, it.nativeToPseudo(DATA)), { writable: false, enumerable: true, configurable: false });
    coroutines(it, g);
    if (TESTS_ON) testsPoly(it, g);
    if (DOM) stubDocument(it, g);
    //: The names `import` and `export` became, which the sandbox page gives a run.
    //: Set on the global by name: what `import` and `export` become starts "use strict", where a `var` read ahead of the program is not declared.
    if (MODULES) it.polyfills_.push("(function(g){" + MODULES + ";g.exports=exports;g.module=module;g.require=require})(this);");
  }
  //: Scripts that use the DOM debug against a stand-in: every element is a
  //: plain object whose methods do nothing and whose finders hand back
  //: another stand-in, so the script's own logic can be stepped. The app
  //: says so in a row; nothing is drawn.
  function stubDocument(it, g) {
    function noop() { return undefined; }
    function element(tag) {
      var el = it.nativeToPseudo({ tagName: String(tag || "div").toUpperCase(), id: "", className: "", textContent: "", innerHTML: "", value: "", checked: false, style: {}, dataset: {} });
      var cls = it.nativeToPseudo({});
      ["add", "remove", "toggle"].forEach(function (k) { it.setProperty(cls, k, it.createNativeFunction(noop)); });
      it.setProperty(cls, "contains", it.createNativeFunction(function () { return false; }));
      it.setProperty(el, "classList", cls);
      ["addEventListener", "removeEventListener", "setAttribute", "removeAttribute", "remove", "focus", "blur", "click"].forEach(function (k) {
        it.setProperty(el, k, it.createNativeFunction(noop));
      });
      it.setProperty(el, "getAttribute", it.createNativeFunction(function () { return null; }));
      ["appendChild", "append", "prepend", "insertBefore", "replaceChildren"].forEach(function (k) {
        it.setProperty(el, k, it.createNativeFunction(function (child) { return child; }));
      });
      it.setProperty(el, "querySelector", it.createNativeFunction(function () { return element("div"); }));
      it.setProperty(el, "querySelectorAll", it.createNativeFunction(function () { return it.nativeToPseudo([]); }));
      return el;
    }
    var doc = element("#document");
    it.setProperty(doc, "body", element("body"));
    it.setProperty(doc, "documentElement", element("html"));
    it.setProperty(doc, "getElementById", it.createNativeFunction(function (id) { var el = element("div"); it.setProperty(el, "id", String(id)); return el; }));
    it.setProperty(doc, "createElement", it.createNativeFunction(function (tag) { return element(tag); }));
    it.setProperty(doc, "createTextNode", it.createNativeFunction(function (text) { var el = element("#text"); it.setProperty(el, "textContent", String(text)); return el; }));
    it.setProperty(g, "document", doc);
    it.setProperty(g, "window", g);
    it.setProperty(g, "addEventListener", it.createNativeFunction(noop));
  }
  //: An exception nothing catches: seen in `unwind` before the stack is
  //: unwound, so the stop has the frame it was raised in and its variables.
  var unwind = I.prototype.unwind;
  I.prototype.unwind = function (type, value, label) {
    if (type === I.Completion.THROW) {
      var live = this.getStateStack();
      for (var j = live.length - 1; j >= 0 && live[j].node.type !== "TryStatement"; j--) {
        if (live[j].node.type === "GenFrame_") { live[j].gen.done = true; live[j].gen.running = false; }
      }
    }
    //: An error thrown again on its way out of a `finally` is the one already seen; another one is new.
    if (type === I.Completion.THROW && !(thrown && thrown.value === value)) {
      thrown = null;
      var stack = this.getStateStack(), caught = false;
      for (var i = 0; i < stack.length; i++) if (stack[i].node.type === "TryStatement" && stack[i].node.handler && !stack[i].doneBlock_) caught = true;
      if (!caught) {
        var fr = frames(stack);
        var text = "Uncaught " + show(value).replace(/^"|"$/g, "");
        var trace = fr.map(function (f) { return "    at " + f.name + (f.line ? " (line " + f.line + ")" : ""); }).join("\n");
        thrown = { value: value, frames: fr, line: fr[0].line, text: text, trace: text + "\n" + trace };
      }
    }
    return unwind.call(this, type, value, label);
  };
  function condition(line, scope) {
    var cond = breaks[line];
    if (cond === undefined) return false;
    if (!cond) return true;
    try { return Boolean(evaluate(cond, scope)); } catch (e) { return true; }
  }
  function within(node, outer) {
    return outer && node !== outer && node.start >= outer.start && node.end <= outer.end;
  }
  //: Decide, at a statement about to run, whether this is a stop.
  function decide(state) {
    var node = state.node, line = node.loc.start.line;
    if (last && line === last.loc.start.line && within(node, last)) return null;
    //: Continuing past a line with no breakpoint is the common case, and it
    //: needs no stack walk.
    if (mode === "continue" && !own(breaks, line)) return null;
    var fr = frames(interp.getStateStack()), depth = fr.length - 1;
    if (condition(line, fr[0].scope)) return { reason: "breakpoint", frames: fr, line: line };
    if (mode === "in" || (mode === "over" && depth <= base) || (mode === "out" && depth < base)) return { reason: "step", frames: fr, line: line };
    return null;
  }
  function pause(stop) {
    paused = stop;
    if (stop.node) last = stop.node;
    postMessage(snapshot(stop.reason, stop.frames, stop.line, stop.text));
  }
  function finish(ended) {
    finished = true;
    postMessage({ t: "done", ended: ended || "done" });
  }
  function go() {
    if (paused || finished) return;
    var budget = STEP_BUDGET;
    try {
      while (budget-- > 0) {
        var more = interp.step();
        if (!more) {
          if (TESTS_ON && !testsStarted) {
            testsStarted = true;
            var task = new I.Task(interp.getProperty(interp.globalObject, "__runTests"), [], interp.globalScope, interp.newNode(), -1);
            task.node.type = "CallExpression";
            task.time = 0;
            interp.tasks.push(task);
            continue;
          }
          for (var u = 0; u < unhandled.length; u++) {
            postMessage({ t: "log", level: "error", text: "Uncaught (in promise) " + show(unhandled[u].properties.__v).replace(/^"|"$/g, ""), line: null, uncaught: true });
          }
          return finish(unhandled.length ? "error" : "done");
        }
        var stack = interp.getStateStack(), top = stack[stack.length - 1];
        if (top && top.node.loc && top.node.end && !seen.has(top)) {
          seen.add(top);
          if (isStatement(top.node)) {
            var stop = decide(top);
            if (stop) { stop.node = top.node; return pause(stop); }
          }
        }
        if (interp.getStatus() === I.Status.TASK) {
          var due = interp.tasks.length ? interp.tasks[0].time - Date.now() : 0;
          setTimeout(go, Math.max(0, Math.min(due, 1000)));
          return;
        }
      }
    } catch (e) {
      if (thrown) {
        var t = thrown;
        return pause({ reason: "exception", frames: t.frames, line: t.line, text: t.trace, uncaught: t.text });
      }
      postMessage({ t: "log", level: "error", text: "Uncaught " + String(e && e.message || e), line: lineNow(), uncaught: true });
      return finish("error");
    }
    setTimeout(go, 0);
  }
  var DATA = null, DOM = false, MODULES = "", TESTS_ON = false, testsStarted = false;
  self.onmessage = function (e) {
    var d = e.data || {};
    if (d.reply) {
      var r = d.reply;
      if (Array.isArray(r.breaks)) setBreaks(r.breaks);
      if (Array.isArray(r.watches)) watches = r.watches.map(String).slice(0, 50);
      if (!paused) return;
      if (r.cmd === "eval") { postMessage(snapshot(paused.reason, paused.frames, paused.line, paused.text)); return; }
      if (paused.reason === "exception") {
        postMessage({ t: "log", level: "error", text: paused.uncaught, line: paused.line, uncaught: true });
        paused = null;
        return finish("error");
      }
      if (r.cmd === "stop") { paused = null; return finish("stopped"); }
      mode = r.cmd === "in" || r.cmd === "over" || r.cmd === "out" ? r.cmd : "continue";
      base = paused.frames.length - 1;
      paused = null;
      go();
      return;
    }
    if (typeof d.source !== "string") return;
    code = d.source;
    setBreaks(d.breaks || []);
    watches = (d.watches || []).map(String).slice(0, 50);
    DATA = d.data || null;
    DOM = Boolean(d.dom);
    MODULES = String(d.modules || "");
    TESTS_ON = Boolean(d.tests);
    testsStarted = false;
    unhandled = [];
    builtins = {};
    var bare = new I("", function (it, g) { init(it, g); });
    for (var k in bare.getGlobalScope().object.properties) builtins[k] = 1;
    try {
      interp = new I(d.source, init);
    } catch (err) {
      var at = err && err.loc ? err.loc.line : null;
      postMessage({ t: "log", level: "error", text: "Debug could not read this: " + String(err && err.message || err).replace(/\s*\(\d+:\d+\)$/, ""), line: at, uncaught: true });
      return finish("error");
    }
    postMessage({ t: "started" });
    go();
  };
  function setBreaks(list) {
    breaks = {};
    for (var i = 0; i < list.length; i++) {
      var line = Number(list[i] && list[i].line) || 0;
      if (line > 0) breaks[line] = String(list[i].cond || "").trim();
    }
  }
})();
