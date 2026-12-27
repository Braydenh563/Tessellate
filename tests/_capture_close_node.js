// Runs capture-close.js on a small stand-in for the New note form, with the reads answered by hand and in any order.
const fs = require("fs");
const vm = require("vm");

const settle = () => new Promise((done) => setImmediate(done));

function element() {
  const heard = {};
  const el = {
    dataset: {}, children: [], attrs: {}, heard, value: "", isConnected: true, classes: new Set(),
    classList: { toggle: (name, on) => (on ? el.classes.add(name) : el.classes.delete(name)) },
    setAttribute: (name, value) => (el.attrs[name] = value),
    append: (...items) => items.forEach((item) => { item.parent = el; el.children.push(item); }),
    replaceChildren: (...items) => { el.children = []; el.append(...items); },
    contains: (other) => !!other && (other === el || el.children.some((c) => c.contains(other))),
    remove: () => (el.parent.children = el.parent.children.filter((c) => c !== el)),
    addEventListener: (type, fn) => (heard[type] ??= []).push(fn),
    dispatchEvent: (event) => (heard[event.type] || []).forEach((fn) => fn(event)),
    setRangeText: (text, from, to) => (el.value = el.value.slice(0, from) + text + el.value.slice(to)),
    focus: () => (el.focused = true),
    getBoundingClientRect: () => ({ top: 0, height: 0 }),
  };
  return el;
}

const byId = { capture: element(), "entry-content": element(), "entry-title": element() };
const document = { createElement: element, activeElement: null, querySelector: () => null };
const commit = element();
commit.insertBefore = (item) => commit.append(item);
byId.capture.querySelector = () => commit;
const timers = [];
const reads = [];
const undos = [];
let seen = () => {};
const control = (press) => Object.assign(element(), { press });
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), {
  $: (id) => byId[id],
  document,
  Event: function (type) { this.type = type; },
  setTimeout: (fn) => timers.push(fn) - 1,
  clearTimeout: (at) => (timers[at] = null),
  setLabel: () => {},
  noteOffersAttach: { ask: (path, words) => new Promise((answer) => reads.push({ path, ...words, answer })) },
  connectionRowEl: (_icon, name, title, sub, press) => Object.assign(control(press), { name, title, sub }),
  smallButton: (_label, title, press) => Object.assign(control(press), { title }),
  noteSurfaceIfAny: () => null,
  IntersectionObserver: function (fn) { this.observe = () => (seen = fn); },
  window: { innerHeight: 844 },
  reducedMotionWanted: () => true,
  ensureModule: async () => {},
  citationPeekState: { link: null },
  toast: () => {},
  offerUndo: (_label, words, undo) => undos.push({ words, undo }),
  voiceLine: (_kind, what) => what,
  Object, Promise, Date, JSON,
});

const [list] = byId.capture.children;
const rows = list.children[1];
const box = byId["entry-content"];
const later = () => { const due = timers.splice(0); due.forEach((fn) => fn && fn()); return settle(); };
const type = (text) => { box.value = text; box.dispatchEvent({ type: "input" }); return later(); };
const shown = () => (list.classes.has("hidden") ? null : rows.children.map((r) => r.children[0].sub.split(" · ")[1]));
const note = (id, extra = {}) => ({
  id, title: `Title ${id}`, written: "2026-05-04T10:00:00Z", reason: `why ${id}`, words: ["w"], snippet: `sentence ${id}`, link: `Title ${id}`, ...extra,
});

(async () => {
  const out = {};
  await type("Too few words");
  out.askedOfAFewWords = reads.length;
  byId["entry-title"].value = "The boat";
  await type("The ferryman leaves the coin on the thwart");
  out.sent = [reads[0].path, reads[0].content];
  reads[0].answer([note(1), note(2, { snippet: "Title 2", link: null })]);
  await settle();
  out.shown = shown();
  const jump = commit.children[0];
  list.children[0].getBoundingClientRect = () => ({ top: 900, height: 24 });
  seen();
  out.jump = [jump.classes.has("hidden"), jump.title];
  list.children[0].getBoundingClientRect = () => ({ top: 300, height: 24 });
  seen();
  out.jumpSeen = jump.classes.has("hidden");
  out.links = rows.children.map((r) => [!!r.children[1].disabled, r.children[1].title]);
  rows.children[0].children[1].press();
  out.linked = box.value;
  out.left = shown();
  box.value += " and more";
  undos[0].undo();
  out.undone = box.value;
  box.value = out.linked;
  await later();
  out.readsAfterLink = reads.length;
  byId.capture.dispatchEvent({ type: "reset" });
  out.afterReset = shown();
  reads[1].answer([note(3)]);
  await settle();
  out.lateAnswer = shown();
  await type("The ferryman mends the nets he does not use");
  reads[2].answer([note(4)]);
  await settle();
  document.activeElement = rows.children[0].children[0];
  await type("The ferryman mends the nets he does not use at all");
  reads[3].answer([note(5)]);
  await settle();
  out.whileInFocus = shown();
  console.log(JSON.stringify(out));
})();
