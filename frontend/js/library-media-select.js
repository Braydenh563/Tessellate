// library-media-select.js: the Library's media rows: their keys, delete endpoints, and the select bar's
// bulk delete. Moved out of library.js whole for the size cap (L624); loads just before it, and nothing here runs at load.

function mediaRowKey(image) {
  const kind = image._isAttachment ? "attachment" : "media";
  return `${kind}:${image.id}`;
}

//: The one place that knows where each kind of row is deleted, so the tile's
//: own Delete and the bulk bar cannot drift apart.
function mediaRowDeleteEndpoint(image) {
  if (image._isAttachment) return `/files/${image.id}`;
  return `/media/${image.id}`;
}

//: A deleted Library file in the undo kit's shape (INBOX 898): the server kept
//: its row and bytes under `gone.undo_token`.
function libraryMediaBinItem(image, endpoint, gone) {
  return { del: [endpoint, "DELETE"], restore: `${image._isAttachment ? "/files" : "/media"}/restore`, token: gone.undo_token };
}

//: What shows the Library's files, drawn again after a delete's Undo or Redo.
const libraryMediaRepaint = (notesToo) => async () => {
  await renderLibraryImagesGallery();
  if (notesToo) loadEntries().catch(() => {});
};

function syncLibraryMediaSelectbar() {
  const bar = document.getElementById("library-media-selectbar");
  const count = document.getElementById("library-media-selected-count");
  if (!bar || !count) return;
  //: Only uploads carry the three; a file attached to a note is filed with its note.
  libraryMeta("menu", "media", () => [...libraryMediaSelection.values()].filter((row) => !row._isAttachment).map((row) => row.id), async () => {
    clearLibraryMediaSelection();
  }, bar);
  const n = libraryMediaSelection.size;
  bar.classList.toggle("hidden", n === 0);
  //: Not `body:has(#library-media-selectbar)`: it restyled every tile on any page change (INBOX 1716).
  document.body.classList.toggle("library-media-selecting", n > 0);
  count.textContent = `${n} selected`;
}

function clearLibraryMediaSelection() {
  libraryMediaSelection.clear();
  for (const tick of document.querySelectorAll(".library-tile-tick")) tick.checked = false;
  syncLibraryMediaSelectbar();
}

async function bulkDeleteLibraryMedia() {
  const rows = [...libraryMediaSelection.values()];
  if (!rows.length) return;
  const answer = await confirmDialog(
    `Delete ${rows.length} selected item${rows.length === 1 ? "" : "s"}?\n\n` +
      'Any note or board still showing one will show a "deleted" placeholder instead.',
    {
      checkbox: {
        label: "Also remove them from the notes that show them",
        title: "Takes the ![image](…) out of every note that embeds these files. Links to them are left alone.",
        checked: true,
      },
    },
  );
  if (!answer.ok) return;
  const kept = [];
  for (const image of rows) {
    const endpoint = `${mediaRowDeleteEndpoint(image)}${answer.checked ? "?strip_references=true" : ""}`;
    const gone = await apiJson(endpoint, { method: "DELETE" }).catch((err) =>
      toast(err.message, true)
    );
    if (gone) kept.push(libraryMediaBinItem(image, endpoint, gone));
    const idx = libraryImagesCache.indexOf(image);
    if (idx !== -1) libraryImagesCache.splice(idx, 1);
  }
  pushTokenUndo(rows.length === 1 ? `Deleted “${rows[0].original_name}”` : `Deleted ${rows.length} files`, kept, libraryMediaRepaint(answer.checked));
  libraryMediaSelection.clear();
  syncLibraryMediaSelectbar();
  filterLibraryImagesGallery();
  if (answer.checked) loadEntries().catch(() => {});
}
