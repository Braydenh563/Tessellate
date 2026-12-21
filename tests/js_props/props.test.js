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

test("hexToRgbParts reads a six-digit hex back to the same bytes, or says null", () => {
  const hexToRgbParts = take("settings.js", "hexToRgbParts");
  fc.assert(
    fc.property(fc.tuple(fc.nat(255), fc.nat(255), fc.nat(255)), fc.boolean(), ([r, g, b], hash) => {
      const hex = [r, g, b].map((n) => n.toString(16).padStart(2, "0")).join("");
      assert.equal(hexToRgbParts((hash ? "#" : "") + hex), `${r}, ${g}, ${b}`);
    }),
    cfg,
  );
  fc.assert(
    fc.property(fc.string({ maxLength: 12 }), (text) => {
      const out = hexToRgbParts(text);
      assert.ok(out === null || /^\d{1,3}, \d{1,3}, \d{1,3}$/.test(out));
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
