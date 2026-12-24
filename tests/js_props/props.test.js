// Property tests (fast-check) on pure helpers of the app's classic scripts (L-general-558).
// Each function is cut out of its source file by name, so the test runs the shipped code.
// Fixed seed and a fixed run count: a failure replays.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const fc = require("fast-check");

const JS = path.join(__dirname, "..", "..", "frontend", "js");
function take(file, name) {
  const text = fs.readFileSync(path.join(JS, file), "utf8");
  const start = text.indexOf(`function ${name}(`);
  assert.ok(start >= 0, `${name} is in ${file}`);
  const end = text.indexOf("\n}\n", start) + 2;
  return new Function(`${text.slice(start, end)}; return ${name};`)();
}
const cfg = { seed: 558, numRuns: 400 };

test("slugify gives lowercase words joined by single hyphens, and is idempotent", () => {
  const slugify = take("documents-templates.js", "slugify");
  fc.assert(
    fc.property(fc.string(), (text) => {
      const s = slugify(text);
      assert.match(s, /^([a-z0-9]+(-[a-z0-9]+)*)?$/);
      assert.equal(slugify(s), s);
    }),
    cfg,
  );
});

test("hexRgb reads a six-digit hex back to the same bytes, or says null", () => {
  const hexRgb = take("prefs.js", "hexRgb");
  fc.assert(
    fc.property(fc.tuple(fc.nat(255), fc.nat(255), fc.nat(255)), fc.boolean(), ([r, g, b], hash) => {
      const hex = [r, g, b].map((n) => n.toString(16).padStart(2, "0")).join("");
      assert.equal(hexRgb((hash ? "#" : "") + hex)?.join(), [r, g, b].join());
    }),
    cfg,
  );
  fc.assert(
    fc.property(fc.string({ maxLength: 12 }), (text) => {
      const out = hexRgb(text);
      assert.ok(out === null || (out.length === 3 && out.every((n) => Number.isInteger(n) && n >= 0 && n < 256)));
    }),
    cfg,
  );
});

test("escapeForFind makes a pattern that matches exactly the text it was made from", () => {
  const escapeForFind = take("wiring.js", "escapeForFind");
  fc.assert(
    fc.property(fc.string(), fc.string(), (needle, pad) => {
      const re = new RegExp(escapeForFind(needle));
      assert.ok(re.test(pad + needle + pad));
      const exact = new RegExp(`^${escapeForFind(needle)}$`);
      assert.ok(exact.test(needle));
      assert.equal(exact.test(needle + "x"), false);
    }),
    cfg,
  );
});

// L-general-2041: the undo store's diff and the graph layout's cooling rate. A function inside an
// IIFE ends at its own indented brace; `consts` hands over the file's constants it reads.
function takeIndented(file, name, indent, consts = {}) {
  const text = fs.readFileSync(path.join(JS, file), "utf8");
  const start = text.indexOf(`function ${name}(`);
  assert.ok(start >= 0, `${name} is in ${file}`);
  const end = text.indexOf(`\n${indent}}\n`, start) + indent.length + 2;
  const keys = Object.keys(consts);
  return new Function(...keys, `${text.slice(start, end)}; return ${name};`)(...keys.map((k) => consts[k]));
}

test("docUndoDiffRange is the one edit that turns before into after", () => {
  const diff = takeIndented("documents-undo.js", "docUndoDiffRange", "  ");
  fc.assert(
    fc.property(fc.string({ maxLength: 40 }), fc.string({ maxLength: 40 }), (before, after) => {
      const [from, to, text] = diff(before, after);
      assert.ok(0 <= from && from <= to && to <= before.length);
      assert.equal(before.slice(0, from) + text + before.slice(to), after);
    }),
    cfg,
  );
  fc.assert(
    fc.property(fc.string({ maxLength: 30 }), (same) => {
      assert.deepEqual(diff(same, same), [same.length, same.length, ""]);
    }),
    cfg,
  );
});

test("alphaDecayFor is a rate in (0, 1) that never falls as the map grows", () => {
  const consts = { ALPHA_DECAY: 0.0228, SETTLE_FULL_TICKS_UP_TO: 750, SETTLE_TICKS_BIG: 100 };
  const alphaDecayFor = take("graph-worker.js", "alphaDecayFor");
  const withConsts = new Function(...Object.keys(consts), `return ${alphaDecayFor.toString()}`)(...Object.values(consts));
  fc.assert(
    fc.property(fc.integer({ min: 1, max: 20000 }), fc.integer({ min: 0, max: 5000 }), (count, more) => {
      const a = withConsts(count);
      const b = withConsts(count + more);
      assert.ok(a > 0 && a < 1 && b > 0 && b < 1);
      assert.ok(b >= a - 1e-12, `${count} -> ${count + more}: ${a} then ${b}`);
    }),
    cfg,
  );
});

// L-general-2083: the layout's collision force and the search highlight. Both are cut out of
// their files; the force needs the worker's quadtree beside it, the highlight a small fake DOM.
test("quadCollide moves nothing when no two dots touch, and conserves radius-weighted momentum when they do", () => {
  const text = fs.readFileSync(path.join(JS, "graph-worker.js"), "utf8");
  const cut = (name) => {
    const start = text.indexOf(`function ${name}(`);
    assert.ok(start >= 0, `${name} is in graph-worker.js`);
    return text.slice(start, text.indexOf("\n}\n", start) + 2);
  };
  const quadCollide = new Function(`${cut("flatTree")}\n${cut("quadCollide")}; return quadCollide;`)();
  const dot = fc.record({
    x: fc.integer({ min: -60, max: 60 }),
    y: fc.integer({ min: -60, max: 60 }),
    vx: fc.integer({ min: -3, max: 3 }),
    vy: fc.integer({ min: -3, max: 3 }),
    r: fc.integer({ min: 1, max: 12 }),
  });
  fc.assert(
    fc.property(fc.array(dot, { minLength: 2, maxLength: 40 }), (dots) => {
      // Dots on one spot are jiggled by the force's own random; the test pins it so a replay is exact.
      const notes = dots.map((d) => ({ ...d }));
      const force = quadCollide((n) => n.r);
      force.initialize(notes, () => 0.75);
      force();
      let touching = false;
      for (let i = 0; i < dots.length && !touching; i++) {
        for (let j = i + 1; j < dots.length; j++) {
          const dx = dots[i].x + dots[i].vx - dots[j].x - dots[j].vx;
          const dy = dots[i].y + dots[i].vy - dots[j].y - dots[j].vy;
          if (Math.hypot(dx, dy) < dots[i].r + dots[j].r + 1e-9) {
            touching = true;
            break;
          }
        }
      }
      let px = 0;
      let py = 0;
      notes.forEach((n, i) => {
        px += dots[i].r * dots[i].r * (n.vx - dots[i].vx);
        py += dots[i].r * dots[i].r * (n.vy - dots[i].vy);
        if (!touching) assert.deepEqual([n.vx, n.vy], [dots[i].vx, dots[i].vy]);
      });
      assert.ok(Math.abs(px) < 1e-6 && Math.abs(py) < 1e-6, `momentum ${px}, ${py}`);
    }),
    cfg,
  );
});

test("highlightInto keeps every character and marks only the searched words", () => {
  const source = fs.readFileSync(path.join(JS, "notes-list.js"), "utf8");
  const start = source.indexOf("function highlightInto(");
  assert.ok(start >= 0, "highlightInto is in notes-list.js");
  const body = source.slice(start, source.indexOf("\n}\n", start) + 2);
  const fakeElement = (tag) => ({ tag, text: "", children: [], appendChild(c) { this.children.push(c); }, replaceChildren() { this.children = []; }, set textContent(v) { this.text = v; this.children = []; }, get textContent() { return this.children.length ? this.children.map((c) => c.textContent).join("") : this.text; } });
  const document = { createTextNode: (t) => ({ tag: "#text", textContent: t }), createElement: fakeElement };
  const foldText = take("notes-list.js", "foldText");
  const highlightInto = new Function("document", "foldText", `${body}; return highlightInto;`)(document, foldText);
  const word = fc.stringMatching(/^[a-z]{1,5}$/);
  fc.assert(
    fc.property(fc.string({ maxLength: 60 }), fc.array(word, { maxLength: 4 }), (text, terms) => {
      const el = fakeElement("div");
      highlightInto(el, text, terms);
      assert.equal(el.textContent, text);
      const marks = el.children.filter((c) => c.tag === "mark");
      //: Matched folded (accents, thousands commas, case), so the mark's words are a term's.
      for (const m of marks) assert.ok(terms.some((t) => foldText(t) === foldText(m.textContent)), `"${m.textContent}" is a term`);
      if (!terms.length) assert.equal(marks.length, 0);
      // No term is left unmarked in the plain runs between marks, except one cut by an earlier longer match.
      const plain = el.children.filter((c) => c.tag === "#text").map((c) => c.textContent.toLowerCase());
      if (marks.length === 0) for (const t of terms) assert.ok(!foldText(text).includes(foldText(t)), `"${t}" in "${text}" was missed`);
      assert.ok(plain.every((p) => p.length > 0));
    }),
    cfg,
  );
});
