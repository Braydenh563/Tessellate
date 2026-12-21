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
