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
  const said = [];
  const apiJson = (path) =>
    path === "/adapt/capture/removed" ? (said.push(path), Promise.resolve({ undo: "u1" })) : new Promise((answer) => reads.push(answer));
  const focus = { on: "" };
  const media = { coarse: false };
  const tags = {
    value: "typed", heard: 0, inputMode: "", quiet: 0, once: {},
    dispatchEvent: () => (tags.heard += 1),
    addEventListener: (type, fn) => (tags.once[type] = fn),
    focus: () => { focus.on = "Tags"; tags.once.focusin?.({ stopPropagation: () => (tags.quiet += 1) }); },
  };
  const chip = (label, _cls, press) => {
    const item = {
      label, press, attrs: {},
      get nextElementSibling() { return row.children[row.children.indexOf(item) + 1] || null; },
      setAttribute: (k, v) => (item.attrs[k] = v),
      focus: () => (focus.on = item.label),
      remove: () => (row.children = row.children.filter((c) => c !== item)),
    };
    return item;
  };
  vm.runInNewContext(src, {
    $: (id) => ({ capture, "save-btn": save, "entry-tags": tags })[id] || row,
    Event: function () {},
    matchMedia: () => ({ matches: media.coarse }),
    get row() { return row; },
    apiJson,
    api: () => Promise.resolve(),
    chip,
    pushUndo: (_label, undo, redo) => undos.push({ undo, redo }),
  });
  const say = (type) => (heard[type] || []).forEach((fn) => fn({}));
  //: What resetCaptureForm does to the row; the file under test may hear "reset" as well.
  const labels = () => row.children.map((c) => c.value);
  return { row, reads, undos, say, labels, held, tags, said, focus, media };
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
  f.reads[0](guess("category:a"));
  await settle();
  await f.row.children[0].press();
  out.takenOff = f.labels();
  f.say("reset");
  f.reads[1]?.(guess("category:b"));
  await settle();
  const undoing = f.undos[0].undo();
  await settle();
  f.reads[2]?.([...guess("category:a"), ...guess("category:b")]);
  await undoing;
  await settle();
  out.undoneAfterASave = f.labels();
  f = form();
  f.reads[0]([...guess("category:Work"), { id: "tag:sea", label: "sea", why: "why" }]);
  await settle();
  out.offered = f.row.children.map((c) => c.label);
  await f.row.children[1].press();
  out.pressed = { field: f.tags.value, heard: f.tags.heard, left: f.labels(), said: f.said.length, undos: f.undos.length };
  const offers = (...names) => names.map((n) => ({ id: `tag:${n}`, label: n, why: "" }));
  f = form();
  f.tags.value = "Work";
  f.reads[0](offers("work", "sea"));
  await settle();
  out.names = f.row.children.map((c) => c.attrs["aria-label"]);
  await f.row.children[0].press();
  out.sameWord = f.tags.value;
  out.toNext = f.focus.on;
  await f.row.children[0].press();
  out.toField = [f.focus.on, f.tags.inputMode, f.tags.quiet];
  f = form();
  f.media.coarse = true;
  f.reads[0](offers("sea"));
  await settle();
  await f.row.children[0].press();
  const touched = [f.focus.on, f.tags.inputMode];
  f.tags.once.pointerdown();
  out.touch = [...touched, f.tags.inputMode];
  console.log(JSON.stringify(out));
})();
