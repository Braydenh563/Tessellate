// documents-actions.js: what can be done to one document, listed once. Loaded with the Library, in both its
// bundles, after library-skills-docs.js (it hangs the list on `libraryNewDocument`, so no new shared name).
(() => {
  //: **One list of what can be done to a document** (L-general-4608, 4661): Library > All, Library > Documents, the
  //: editor's list and the open page draw from it, so a row met in one place is met in all four.
  libraryNewDocument.actions = (doc, reload = () => {}) => {
    const attempt = (work) => async () => {
      await Promise.resolve(work()).catch((e) => toast(e.message, true));
      reload();
    };
    const sub = (name, ...more) => attempt(() => lazyScript("/js/documents-subpages.js").then(() => docSubpagesPiece[name](doc, ...more)));
    const diagram = doc.kind === "diagram" || doc.file_type === "mmd";
    return [
      makeMenuItem("ph:pencil-simple Rename", "Rename this document", attempt(async () => {
        const next = await promptDialog("Rename this document", doc.title || "", { required: true });
        if (next && next !== doc.title) await renameDocumentWithUndo(doc, next);
      })),
      //: INBOX 904 B17: the model names it when one runs, else the document's own words do; Rename's undoable path.
      makeMenuItem("ph:sparkle Suggest a name", "A name from what the document says", attempt(async () => {
        const got = await apiJson(`/documents/${doc.id}/suggest-title`, { method: "POST" });
        if (got?.title === doc.title) toast("No better name found, so it keeps this one.");
        else if (got?.title) await renameDocumentWithUndo(doc, got.title);
      })),
      makeMenuItem("ph:copy Duplicate", "Make a copy of this document beside it", sub("duplicate")),
      makeMenuItem("ph:file-plus New sub-page", "Make a document under this one", sub("newSubpage")),
      makeMenuItem("ph:tree-view Move under", "Put this document under another one", sub("moveUnder")),
      ...(doc.parent_id != null ? [makeMenuItem("ph:arrow-line-left Move to the top level", "Take this document out from under its parent", sub("moveUnder", true))] : []),
      ...filedLine.menu("document", doc.id, reload),
      makeMenuItem(`ph:download-simple Download .${diagram ? "mmd" : "md"}`, diagram ? "Save a copy as a Mermaid file" : "Save a copy as a markdown file", () =>
        downloadFromApi(`/documents/${doc.id}/export.md`, diagram ? "document.mmd" : "document.md")),
      appLinkMenuItem("document", doc.id),
      makeMenuItem("ph:columns Open beside", "Read it beside the page you are on", () => openBeside("document", doc.id)),
      makeMenuItem("ph:list-numbers Follow along", "Its steps one at a time, in large type", () => ensureModule.follow("document", doc.id)),
      //: The "act on this" rows (INBOX 393; WORLD_CLASS_PLAN 1.3, row 15).
      makeMenuItem("ph:graph Show in graph", "Open the graph centred on this document", () => showNoteInGraph(doc.id, { document: true })),
      ...(atlasMayRead(doc) ? [makeMenuItem("ph:chat-circle Ask Atlas about this", "Start a chat about this document", () => askAtlasAboutThing("document", doc.title))] : []),
      makeMenuItem("ph:alarm Remind me", "Set a reminder about this document", () => remindAbout({ title: doc.title, documentId: doc.id })),
      //: A document is joined to a note by attaching it (`POST /documents/{id}/notes`).
      makeMenuItem("ph:link Link to…", "Attach a note to this document", async () => {
        const other = await pickEntryDialog("Link to which note?");
        if (!other) return;
        try {
          await apiJson(`/documents/${doc.id}/notes`, { method: "POST", body: JSON.stringify({ entry_id: other.id }) });
        } catch (error) {
          toast(error.message, true);
          return;
        }
        const path = `/documents/${doc.id}/notes`;
        offerUndo.shown(await pushRoutePairUndo("Linked a note to a document", [`${path}/${other.id}`, "DELETE"], [path, "POST", { entry_id: other.id }]), voiceLine("done", "Linked"));
      }),
      makeMenuItem("ph:archive Archive", "Keep it, but out of the way, not deleted", attempt(() => archiveDocumentWithUndo(doc))),
      makeMenuItem("ph:trash Move to bin", "Move this document to the bin", attempt(() => deleteDocumentWithUndo(doc))),
    ];
  };
})();
