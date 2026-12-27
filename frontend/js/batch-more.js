// batch-more.js: the selection bar's More menu (Favourites, Publish, Archive, Property, Space, Export) and the
// one-note-at-a-time actions it holds. Lazy: loaded by the fillBatchMore stand-in in skills.js on the first Select, so
// the boot bytes do not carry actions only a click on that menu reaches. Wrapped so its helpers add no globals.

(() => {
function batchPut(body) {
  return (id) => apiJson(`/entries/${id}`, { method: "PUT", body: JSON.stringify(body) });
}

//: One request for all of them (`/entries/mark-many`), so a page closed part way leaves none half done.
function batchMark(mark, on) {
  return async (some) => (await apiJson("/entries/mark-many", { method: "POST", body: JSON.stringify({ ids: some.map(Number), mark, on }) })).changed;
}

async function batchFavourite(on) {
  const ids = batchSelection().filter((id) => Boolean(allEntries.find((e) => e.id === id)?.pinned) !== on);
  if (!ids.length) return toast(on ? "They are all Favourites already." : "None of them is a Favourite.");
  await batchMany((done) => `${on ? "Added" : "Removed"} ${batchNoun(done)} ${on ? "to" : "from"} Favourites`, ids, batchMark("favourite", on), batchMark("favourite", !on));
}

async function batchArchive() {
  const ids = batchSelection();
  if (!ids.length) return;
  await batchMany((done) => `Archived ${batchNoun(done)}`, ids, batchMark("archived", true), batchMark("archived", false));
}

async function batchPublish() {
  const ids = batchSelection().filter((id) => allEntries.find((e) => e.id === id)?.is_draft);
  if (!ids.length) return toast("None of them is a draft.");
  await batchEach((done) => `Published ${batchNoun(done)}`, ids, batchPut({ is_draft: false }), batchPut({ is_draft: true }));
}

async function batchMerge() {
  const ids = batchSelection();
  if (!ids.length) return;
  if (ids.length < 2 || ids.length > prefs.limits.merge_max) return toast(`Tick between 2 and ${prefs.limits.merge_max} notes to merge.`, "info");
  if (!(await confirmDialog(`Merge ${batchNoun(ids)} into one?\n\nThe first one ticked keeps its place and takes the others' words and tags. The others go to the bin, and Undo brings them back.`))) return;
  try {
    await batchEach.merge(ids);
    exitSelectMode();
  } catch (error) {
    toast(error.message, true);
  }
}

function batchCompare() {
  const ids = batchSelection();
  if (ids.length !== 2) return ids.length ? toast("Tick two notes to compare.", "info") : undefined;
  return compareNotes(ids, { merge: batchMerge });
}

//: Print, or a Word file, of the ticked notes as one (skills.js joins them).
async function batchOut(how) {
  const ids = batchSelection();
  if (!ids.length) return;
  try {
    if (how === "print") return await downloadBlob.print(ids);
    return await downloadBlob.asWord(...(await downloadBlob.notes(ids)));
  } catch (error) {
    toast(error.message, true);
  }
}

async function batchPrivate() {
  const ids = batchSelection().filter((id) => !allEntries.find((e) => e.id === id)?.is_private);
  if (!ids.length) return toast(selectedIds.size ? "They are all private already." : "Tick some notes first.", "info");
  const ok = await confirmDialog(`Make ${batchNoun(ids)} private?\n\n` +
    `They are locked with your password, stop appearing in search and stop being given to Atlas.\n\n` +
    `If you forget your password, only a recovery key opens them again.`, { confirmLabel: "Make private", danger: false });
  if (!ok || !(await ensureVaultOpen())) return;
  const privacy = (on) => async (some) =>
    (await apiJson("/entries/privacy-many", { method: "POST", body: JSON.stringify({ ids: some.map(Number), private: on }) })).changed;
  await batchMany((done) => `Made ${batchNoun(done)} private`, ids, privacy(true), privacy(false));
}

fillBatchMore.run = (host) => {
  if (host.childElementCount) return;
  host.appendChild(
    kebabMenu(
      [
        { label: "ph:star Add to Favourites", run: () => batchFavourite(true), group: "mark" },
        { label: "ph:star-half Remove from Favourites", run: () => batchFavourite(false), group: "mark" },
        { label: "ph:paper-plane-tilt Publish drafts", run: batchPublish, group: "state" },
        { label: "ph:archive Archive", run: batchArchive, group: "state" },
        { label: "ph:lock Make private", run: batchPrivate, group: "state" },
        { label: "ph:git-merge Merge into one note", title: "Join the ticked notes into one", run: batchMerge, group: "edit" },
        { label: "ph:columns Compare two notes", title: "Side by side, what differs marked", run: batchCompare, group: "edit" },
        { label: "ph:list-dashes Set a property…", run: () => openBulkProperty(batchSelection()), group: "edit" },
        { label: "ph:file-text Write a document", title: "One document from the selected notes", run: () => (batchSelection().length ? expandNoteIntoDocument(batchSelection()) : toast("Select some notes first.")), group: "move" },
        { label: "ph:stack Move to space…", run: batchMoveToSpace, group: "move" },
        { label: "ph:download-simple Download .md", title: "Save notes as markdown files", description: "Save the selected notes as markdown files in one zip", run: batchExport, group: "move" },
        { label: "ph:file-doc Download as Word", title: "One Word file of the ticked notes", run: () => batchOut("asWord"), group: "move" },
        { label: "ph:printer Print or save as PDF", title: "Print the ticked notes, or save a PDF", run: () => batchOut("print"), group: "move" },
        { label: "ph:globe Save as a web page", title: "One page that opens in any browser", run: () => batchSelection().length && saveWebCopy(batchSelection()), group: "move" },
      ],
      "More for the selected notes"
    )
  );
};

//: **Export the selection** (WORLD_CLASS_PLAN 5 item 6): the Markdown zip
//: Settings' Export writes, for these notes only.
function batchExport() {
  const ids = batchSelection();
  if (!ids.length) return;
  downloadExport("markdown", ids);
}
})();
