// note-over-limit.js: the way out of "this note is over the limit" (L-general-8620). Fetched by the capture box
// (capture-save.js) and the capture card (capture-card.js) only when a note is refused for its length.
"use strict";

(() => {
  //: Where to cut a text too long even for a document: after a blank line, a line or a word, in that order.
  function parts(text, max) {
    const made = [];
    let rest = text;
    while (rest.length > max) {
      const head = rest.slice(0, max);
      let cut = max;
      for (const gap of ["\n\n", "\n", " "]) {
        const at = head.lastIndexOf(gap);
        if (at > max / 2) {
          cut = at + gap.length;
          break;
        }
      }
      made.push(rest.slice(0, cut));
      rest = rest.slice(cut);
    }
    made.push(rest);
    return made;
  }

  async function save(pieces, text, done) {
    const name = (text.match(/\S[^\n]*/)?.[0] || "Pasted text").replace(/^#+\s*/, "").slice(0, 80);
    const made = [];
    for (const [i, content] of pieces.entries()) {
      const title = pieces.length > 1 ? `${name} (${i + 1} of ${pieces.length})` : name;
      made.push(await apiJson("/documents", { method: "POST", body: JSON.stringify({ title, content, file_type: "txt" }) }));
    }
    const each = (undo) => async () => {
      for (const doc of made) await apiJson(`/documents/${doc.id}${undo ? "" : "/restore"}`, { method: undo ? "DELETE" : "POST" });
    };
    pushUndo(`Saved ${nounCount(made.length, "document")}`, each(true), each(false));
    done();
    const said = made.length > 1 ? `Saved as ${made.length} documents.` : "Saved as a document.";
    toastAction(said, "Open", () => openDocumentFromNote(made[0].id), { go: { open: "doc", id: made[0].id } });
  }

  function emptyCaptureBox() {
    $("save-status").textContent = "";
    for (const id of ["entry-title", "entry-content"]) {
      $(id).value = "";
      $(id).dispatchEvent(new Event("input", { bubbles: true }));
    }
  }

  //: A button under the refusal in `host`; `done` empties the box the text came from (the capture box's, unless said).
  captureNeedsWords.offerDocument = async (text, host, done = emptyCaptureBox) => {
    //: A plain-text document holds more than a note or a prose document does; the server says how much.
    const { code_max_chars: max } = await apiJson("/documents/file-types");
    const pieces = parts(text, max);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "small";
    button.textContent = pieces.length > 1 ? `Save as ${pieces.length} documents` : "Save as a document";
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await save(pieces, text, done);
      } catch (error) {
        button.disabled = false;
        toast(error.message, true);
      }
    });
    host.append(" ", button);
  };
})();
