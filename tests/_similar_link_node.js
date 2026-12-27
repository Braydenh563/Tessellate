// Runs connections.js's Link on a similar note with the server and the undo stack stood in for.
const fs = require("fs");
const vm = require("vm");
const sent = [];
const undo = [];
const said = [];
let fails = false;
const context = vm.createContext({
  $: () => ({ classList: { contains: () => true }, addEventListener: () => {}, textContent: "" }),
  document: { addEventListener: () => {}, createElement: () => ({}) },
  window: {},
  apiJson: async (path, request) => {
    if (fails) throw new Error("Not linked");
    sent.push([path, JSON.parse(request.body)]);
    return { id: 9 };
  },
  pushLinkCreateUndo: (from, to, made) => undo.push([from, to, made.id]),
  refreshEntries: async () => {},
  offerUndo: { shown: (action, words) => said.push([words, false]) },
  renderNotesRail: () => {},
  voiceLine: (_kind, what) => what,
  toast: (words, bad) => said.push([words, !!bad]),
});
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), context);
context.renderNotesRail = () => {};
(async () => {
  const link = vm.runInContext("buildConnectionGroups.linkSimilar", context);
  const button = {};
  await link(1, 2, button);
  fails = true;
  const again = {};
  await link(1, 3, again);
  console.log(JSON.stringify({ sent, undo, said, pressableAfterFailure: again.disabled === false }));
})();
