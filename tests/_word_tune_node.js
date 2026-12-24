// Loads documents-complete.js in a bare context and runs a simulated user against the ranker.
// Fixed clock and a seeded generator: no Date, no Math.random.
const fs = require("fs");
const vm = require("vm");
//: The two functions are private to the file's scope; the harness lifts them out at its export line.
const src = fs.readFileSync(process.argv[2], "utf8").replace("Object.assign(window, {", "Object.assign(window, { docCompleteMatchWords, docTuneUpdate,");
const win = {};
vm.runInNewContext(src, { window: win, document: {}, setTimeout() {}, clearTimeout() {}, Event: function () {} });
const { docCompleteMatchWords, docTuneUpdate } = win;

let seed = 20261221;
const rand = () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296);
// The notebook's words: "project" and "protocol" share the prefix "pro"; the user means protocol.
const words = [["project", 40], ["process", 30], ["protocol", 4], ["problem", 20], ["program", 12], ["promise", 8],
  ["review", 25], ["revenue", 3], ["result", 18], ["report", 15], ["reply", 6], ["meeting", 22], ["measure", 2]];
// What this user actually writes after each three-letter prefix, with how often.
const habits = { pro: [["protocol", 0.85], ["promise", 0.15]], rev: [["revenue", 0.9], ["review", 0.1]] };
function pick(list) {
  let x = rand();
  for (const [w, p] of list) { if ((x -= p) <= 0) return w; }
  return list[list.length - 1][0];
}
const pool = () => words.map(([w, c]) => [w, c]).sort((a, b) => b[1] - a[1]); // the vocabulary is sorted by count
let weights = {};
const sessions = [];
const skippedTrace = [];
for (let s = 0; s < 8; s++) {
  let hits = 0, total = 0;
  for (let i = 0; i < 8; i++) {
    const prefix = Object.keys(habits)[Math.floor(rand() * 2)];
    const target = pick(habits[prefix]);
    const rows = docCompleteMatchWords(pool(), prefix, 6, weights);
    const top = rows[0].word;
    total++;
    if (top === target) { hits++; weights = docTuneUpdate(weights, "take", target); }
    else {
      weights = docTuneUpdate(weights, "skip", top); // typed past the top row
      if (rows.some((r) => r.word === target)) weights = docTuneUpdate(weights, "take", target);
    }
  }
  sessions.push(hits / total);
  skippedTrace.push(docCompleteMatchWords(pool(), "pro", 6, weights).map((r) => r.word).indexOf("project"));
}
// undo: a wrongly taken word that is put back falls further than a plain skip
const afterTake = docTuneUpdate({}, "take", "alpha");
const afterUndo = docTuneUpdate(afterTake, "undo", "alpha");
// bounded: a thousand takes of one word and a thousand distinct words
let big = {};
for (let i = 0; i < 1000; i++) big = docTuneUpdate(big, "take", "same");
const maxWeight = big.same;
let wide = {};
for (let i = 0; i < 1000; i++) wide = docTuneUpdate(wide, "take", "w" + i);
// with no weights the order is the vocabulary's own
const plain = docCompleteMatchWords(pool(), "pro", 6, {}).map((r) => r.word);
console.log(JSON.stringify({ sessions, skippedTrace, undoWeight: afterUndo.alpha, takeWeight: afterTake.alpha, maxWeight, wideSize: Object.keys(wide).length, plain }));
