// capture-guess.js: the Guessed chips on the New note form (L-general-2322): the category and tags this note is likely to
// get, from how the person has filed before (routes_adapt.py, `/adapt/capture/guess`). Asked once per new note, on the
// form's first focus (settings-wiring.js brings this file; the note surface takes the focus, not the textarea). Save takes
// the ones left (capture-save.js); pressing one takes it off, with Undo.

(() => {
  function guessChip(row, { id, label, why }) {
    const say = () => apiJson("/adapt/capture/removed", { method: "POST", body: JSON.stringify({ id }) });
    const item = chip(`ph:x ${label}`, "tag", async () => {
      let { undo } = await say();
      item.remove();
      pushUndo(
        "Guess",
        async () => {
          await api(`/adapt/undo/${undo}`, { method: "POST" });
          row.append(item);
        },
        async () => {
          ({ undo } = await say());
          item.remove();
        },
      );
    });
    item.value = id;
    item.title = why;
    return item;
  }

  async function ask() {
    const row = $("capture-defaults");
    if (row.dataset.q) return;
    row.dataset.q = 1;
    //: A guess is optional: a failed read shows none, and the next focus asks again.
    const got = await apiJson("/adapt/capture/guess", { silent: true }).catch(() => null);
    if (got) row.replaceChildren(...got.map((guess) => guessChip(row, guess)));
    else delete row.dataset.q;
  }

  $("capture").addEventListener("focusin", ask);
  ask();
})();
