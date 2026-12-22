// capture-guess.js: the Guessed chips on the New note form (L-general-2322): the category this note is likely to get,
// and tags it may be given, from how the person has filed before (routes_adapt.py, `/adapt/capture/guess`). Asked once
// per new note: when the form is first used (settings-wiring.js brings this file on its first focus) and at every reset
// after a save, as the focus stays in the editor then. Save takes the category that shows (capture-save.js); pressing it
// takes it off, with Undo. A tag chip is an offer: pressing it puts the tag in the Tags field, and Save takes no other.

(() => {
  const form = $("capture");
  const row = $("capture-defaults");
  //: The note the row belongs to. An answer or an Undo that comes after Save is for the note before: it adds no chip.
  let note = 0;
  let asked = false;

  //: The tag suggestions' chip (capture-ask-more.js): a press writes it in the field, so it is a tag like any typed.
  function offerChip({ id, label, why }) {
    const item = chip(`ph:plus ${label}`, "tag", () => {
      const box = $("entry-tags");
      const have = box.value.split(",").map((t) => t.trim()).filter(Boolean);
      if (!have.includes(label)) box.value = [...have, label].join(", ");
      box.dispatchEvent(new Event("input")); // kept with the draft
      item.remove();
    });
    item.value = id;
    item.title = why;
    return item;
  }

  function guessChip({ id, label, why }) {
    if (id.startsWith("tag:")) return offerChip({ id, label, why });
    const mine = note;
    const say = () => apiJson("/adapt/capture/removed", { method: "POST", body: JSON.stringify({ id }) });
    const item = chip(`ph:x ${label}`, "tag", async () => {
      let { undo } = await say();
      item.remove();
      pushUndo(
        "Guess",
        async () => {
          await api(`/adapt/undo/${undo}`, { method: "POST" });
          if (mine === note) row.append(item);
          else next();
        },
        async () => {
          ({ undo } = await say());
          if (mine === note) item.remove();
          else next();
        },
      );
    });
    item.value = id;
    item.title = why;
    return item;
  }

  async function ask() {
    if (asked) return;
    asked = true;
    const mine = note;
    //: A guess is optional: a failed read shows none, and the next focus asks again.
    const got = await apiJson("/adapt/capture/guess", { silent: true }).catch(() => null);
    if (mine !== note) return;
    if (got) row.replaceChildren(...got.map(guessChip));
    else asked = false;
  }

  function next() {
    note += 1;
    asked = false;
    row.replaceChildren();
    ask();
  }

  //: The rows above Save (the offers, the tag suggestions) come and go by the clock too: the press holds its
  //: button, so one that moves under the pointer still saves.
  $("save-btn").addEventListener("pointerdown", (event) => event.currentTarget.setPointerCapture(event.pointerId));
  form.addEventListener("focusin", ask);
  form.addEventListener("reset", next);
  ask();
})();
