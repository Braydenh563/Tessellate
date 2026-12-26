// media-acts.js: renaming and deleting one picture or file, for the Library's card, its selection and the full-screen
// viewer (L-general-4665). `row` is a `/media` or `/files/gallery` row: `id`, `original_name`, `shown` where the caller
// has a better name for it than `pictureName` can make, and `_isAttachment` for a note's own file, which is another table with its own routes and ids. In the `library` bundle; the viewer fetches it.

(() => {
  /** Where one file's row lives: an attachment's id could name an unrelated upload, so the two are never mixed. */
  function mediaRowDeleteEndpoint(row) {
    return row._isAttachment ? `/files/${row.id}` : `/media/${row.id}`;
  }

  //: A deleted Library file in the undo kit's shape (INBOX 898): the server kept its row and bytes under `gone.undo_token`.
  function libraryMediaBinItem(row, endpoint, gone) {
    return { del: [endpoint, "DELETE"], restore: `${row._isAttachment ? "/files" : "/media"}/restore`, token: gone.undo_token };
  }

  /**
   * Gives a file its new name and one Undo; answers the name the server kept, or null for a refusal it has said.
   * The two routes take different fields, and `PUT /files/{id}` answers with the whole note.
   */
  async function mediaRename(row, next, repaint) {
    const was = row.original_name;
    const path = mediaRowDeleteEndpoint(row);
    const body = (name) => (row._isAttachment ? { filename: name } : { original_name: name });
    try {
      const saved = await apiJson(path, { method: "PUT", body: JSON.stringify(body(next)) });
      const name = row._isAttachment ? (saved.attachments || []).find((a) => a.id === row.id)?.filename || next : saved.original_name;
      if (name !== was) {
        pushRequestUndo("Renamed a file", path, "PUT", body(was), body(name), repaint);
        offerWikiRename(null, { renamed_from: was }, path); // `![[the old name]]` still written somewhere (L-general-3329)
      }
      return name;
    } catch (error) {
      toast(error.message || voiceLine("failed", "rename that file"), true);
      return null;
    }
  }

  /**
   * Asks, then deletes a file with one Undo; answers whether it went. The one dialog asks the second question too
   * ("notes still mention removed images"): ticked, because nobody keeps a reference to a file that is gone on purpose.
   */
  async function mediaDelete(row, repaint) {
    const shown = row.shown || pictureName(row);
    const answer = await confirmDialog(`Delete “${shown}”?\n\n${GO_TO_BIN.promise()} ` +
      `Until then, any note or board still showing it has a “deleted” placeholder instead.`, {
      checkbox: {
        label: "Also remove it from the notes that show it",
        title: "Remove from notes that embed it",
        description: "Takes the ![image](…) out of every note that embeds this file. Links to it are left alone.",
        checked: true,
      },
    });
    if (!answer.ok) return false;
    const endpoint = `${mediaRowDeleteEndpoint(row)}${answer.checked ? "?strip_references=true" : ""}`;
    const gone = await apiJson(endpoint, { method: "DELETE" }).catch((err) => toast(err.message, true));
    if (!gone) return false; // refused, and said so
    const after = async () => {
      await repaint?.();
      if (answer.checked) loadEntries().catch(() => {});
    };
    pushTokenUndo(`Deleted “${shown}”`, [libraryMediaBinItem(row, endpoint, gone)], after, `Moved “${shown}” to the bin.`, { also: GO_TO_BIN });
    //: The notes on screen are out of date by exactly the edit the server just made.
    if (answer.checked) loadEntries().catch(() => {});
    return true;
  }

  //: One name for the four, as `LinkShelf` is.
  const mediaActs = { endpoint: mediaRowDeleteEndpoint, binItem: libraryMediaBinItem, rename: mediaRename, remove: mediaDelete };
  Object.assign(window, { mediaActs });
})();
