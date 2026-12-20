// batch-more.js: the selection bar's More menu (Favourites, Publish, Archive, Property, Space, Export) and the
// one-note-at-a-time actions it holds. Lazy: loaded by the fillBatchMore stand-in in skills.js on the first Select, so
// the boot bytes do not carry actions only a click on that menu reaches. Wrapped so its helpers add no globals.

(() => {
function batchPut(body) {
  return (id) => apiJson(`/entries/${id}`, { method: "PUT", body: JSON.stringify(body) });
}

async function batchFavourite(on) {
  const ids = batchSelection().filter((id) => Boolean(allEntries.find((e) => e.id === id)?.pinned) !== on);
  if (!ids.length) return toast(on ? "They are all Favourites already." : "None of them is a Favourite.");
  await batchEach((done) => `${on ? "Added" : "Removed"} ${batchNoun(done)} ${on ? "to" : "from"} Favourites`, ids, batchPut({ pinned: on }), batchPut({ pinned: !on }));
}

async function batchArchive() {
  const ids = batchSelection();
  if (!ids.length) return;
  await batchEach(
    (done) => `Archived ${batchNoun(done)}`,
    ids,
    (id) => apiJson(`/entries/${id}/archive`, { method: "POST" }),
    (id) => apiJson(`/entries/${id}/unarchive`, { method: "POST" })
  );
}

async function batchPublish() {
  const ids = batchSelection().filter((id) => allEntries.find((e) => e.id === id)?.is_draft);
  if (!ids.length) return toast("None of them is a draft.");
  await batchEach((done) => `Published ${batchNoun(done)}`, ids, batchPut({ is_draft: false }), batchPut({ is_draft: true }));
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
        { label: "ph:list-dashes Set a property…", run: () => openBulkProperty(batchSelection()), group: "edit" },
        { label: "ph:file-text Write a document", title: "Make one document from the selected notes, a section each; the notes stay as they are", run: batchWriteDocument, group: "move" },
        { label: "ph:stack Move to space…", run: batchMoveToSpace, group: "move" },
        { label: "ph:download-simple Download .md", title: "Save the selected notes as markdown files in one zip", run: batchExport, group: "move" },
      ],
      "More for the selected notes"
    )
  );
};

//: **A document from the selection** (L-graph-126): the graph dock's
//: "Compose into a draft", on the Notes list too; the notes are not changed.
function batchWriteDocument() {
  const ids = batchSelection();
  if (!ids.length) return toast("Select some notes first.");
  expandNoteIntoDocument(ids);
}

//: **Export the selection** (WORLD_CLASS_PLAN 5 item 6): the Markdown zip
//: Settings' Export writes, for these notes only.
function batchExport() {
  const ids = batchSelection();
  if (!ids.length) return;
  downloadFromApi(`/export/markdown?ids=${ids.join(",")}`, `memorymap-${ids.length}-notes.zip`);
}
})();
