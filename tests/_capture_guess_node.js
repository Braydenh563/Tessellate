// Runs capture-guess.js on a small stand-in for the form, with the reads answered by hand and in any order.
const fs = require("fs");
const vm = require("vm");

const src = fs.readFileSync(process.argv[2], "utf8");
const settle = () => new Promise((done) => setImmediate(done));

function form() {
  const heard = {};
  const row = {
    dataset: {},
    children: [],
    set textContent(_v) { this.children = []; },
    append(item) { this.children.push(item); },
    replaceChildren(...items) { this.children = items; },
  };
  const capture = { addEventListener: (type, fn) => ((heard[type] ??= []).push(fn)) };
  const held = [];
  const save = {
    addEventListener: (type, fn) => type === "pointerdown" && fn({ currentTarget: save, pointerId: 7 }),
    setPointerCapture: (id) => held.push(id),
  };
  const reads = [];
  const undos = [];
  const apiJson = (path) =>
    path === "/adapt/capture/removed" ? Promise.resolve({ undo: "u1" }) : new Promise((answer) => reads.push(answer));
  const chip = (label, _cls, press) => {
    const item = { label, press, remove: () => (row.children = row.children.filter((c) => c !== item)) };
    return item;
  };
  vm.runInNewContext(src, {
    $: (id) => ({ capture, "save-btn": save })[id] || row,
    apiJson,
    api: () => Promise.resolve(),
    chip,
    pushUndo: (_label, undo, redo) => undos.push({ undo, redo }),
  });
  const say = (type) => (heard[type] || []).forEach((fn) => fn({}));
  //: What resetCaptureForm does to the row; the file under test may hear "reset" as well.
  const labels = () => row.children.map((c) => c.value);
  return { row, reads, undos, say, labels, held };
}
const guess = (id) => [{ id, label: id, why: "" }];

(async () => {
  const out = {};
  let f = form();
  f.reads[0](guess("category:Work"));
  await settle();
  out.first = f.labels();
  out.held = f.held;
  f.say("reset");
  out.askedOnReset = f.reads.length;
  out.emptiedOnReset = f.labels();
  f.reads[1]?.(guess("category:Work"));
  await settle();
  out.next = f.labels();
  f.say("focusin");
  out.askedOncePerNote = f.reads.length;

  f = form();
  f.say("reset"); // Save beat the first read
  f.reads[1]?.(guess("tag:new"));
  await settle();
  f.reads[0](guess("tag:old"));
  await settle();
  out.afterALateAnswer = f.labels();

  f = form();
  f.reads[0](guess("tag:a"));
  await settle();
  await f.row.children[0].press();
  out.takenOff = f.labels();
  f.say("reset");
  f.reads[1]?.(guess("tag:b"));
  await settle();
  const undoing = f.undos[0].undo();
  await settle();
  f.reads[2]?.([...guess("tag:a"), ...guess("tag:b")]);
  await undoing;
  await settle();
  out.undoneAfterASave = f.labels();
  console.log(JSON.stringify(out));
})();
