// library-ocr-edit.js: what writes a reading and what undoes it: the text fields, the bin, the loop cleaning.
// Classic script; the workspace's own controls are wired in library-ocr-wire.js.

//: **The five reading acts undo** (WORLD_CLASS_PLAN 28.4 row 2, rule 1):
//: saving an edit, deleting a reading, cleaning loops, a region read and a
//: fresh read (the one an engine install leads to) each go on the app's undo
//: stack with a toast whose Undo is the same entry (`offerUndo`). A text
//: change is undone by writing the text it replaced back through the same
//: route; a delete is undone from the bin it went to (`/reading-bin`).
function ocrBase(image) {
  return image._isAttachment ? `/files/${image.id}` : `/media/${image.id}`;
}

async function ocrRepaintReading(image) {
  renderLibraryImagesGallery();
  const open = !$("ocr-workspace")?.classList.contains("hidden");
  if (open && ocrWorkspaceCurrent && ocrRailKey(ocrWorkspaceCurrent) === ocrRailKey(image)) {
    await ocrLoadPage(ocrWorkspaceCurrent, ocrWorkspacePage);
  }
}

//: The text a reading field holds now, from the readings the workspace last
//: painted (`ocr-regions`' `readings`): "ocr" is Tesseract's, "vision-ocr"
//: the model's.
function ocrFieldText(kind) {
  const source = kind === "ocr" ? "tesseract" : "vision";
  return ocrWorkspaceReadings.find((r) => r.source === source)?.text || "";
}

//: `edited` is the redo's flag: an edit redone is still the person's
//: correction (`VisionOcrBody.edited`), and the reading it undoes to is not.
//: `model` (L517): a vision reading's reader, put back with its text by Undo
//: and Redo of a fresh read; undefined leaves the stored name alone.
function ocrTextWriter(image, kind, text, edited = false, model = undefined) {
  return async () => {
    const payload = edited ? { text, edited: true } : { text };
    if (kind === "vision-ocr" && model !== undefined) payload.model = model;
    await analyseMediaRow(image, kind, payload);
    await ocrRepaintReading(image);
  };
}

//: A delete went to the bin as `binnedId`; Undo restores it from there and
//: Redo deletes it again (`remove` answers the new bin id).
function ocrOfferBinUndo(image, label, message, binnedId, remove, page = 0) {
  const held = { id: binnedId };
  return offerUndo(
    label,
    message,
    async () => {
      if (held.id) await apiJson(`/reading-bin/${held.id}/restore`, { method: "POST" });
      ocrUi.setAside.delete(`${ocrRailKey(image)}:${page}`);
      await ocrRepaintReading(image);
    },
    async () => {
      held.id = await remove();
      await ocrRepaintReading(image);
    },
    { also: GO_TO_BIN }
  );
}

async function ocrBinPage(image, page) {
  const body = await apiJson(`${ocrBase(image)}/page-reads/${page}`, { method: "DELETE" });
  ocrUi.setAside.add(`${ocrRailKey(image)}:${page}`);
  return body?.binned_id || null;
}

async function ocrBinField(image, kind) {
  const source = kind === "ocr" ? "tesseract" : "vision";
  const body = await apiJson(`${ocrBase(image)}/readings/${source}`, { method: "DELETE" });
  ocrUi.setAside.add(`${ocrRailKey(image)}:0`);
  return body?.binned_id || null;
}

//: "Clean up repeated lines", undoable: the two fields as they were go back
//: through the same text routes, whichever of them the clean changed.
async function ocrCleanLoops(image) {
  const before = { ocr: ocrFieldText("ocr"), "vision-ocr": ocrFieldText("vision-ocr") };
  const after = await apiJson(`${ocrBase(image)}/ocr-clean-loops`, { method: "POST" });
  const now = { ocr: (after?.ocr_text || "").trim(), "vision-ocr": (after?.vision_ocr_text || "").trim() };
  const changed = Object.keys(before).filter((kind) => before[kind].trim() !== now[kind]);
  renderLibraryImagesGallery();
  if (!changed.length) {
    toast("No repeated lines to clean up.");
  } else {
    const put = (texts) => async () => {
      for (const kind of changed) await ocrTextWriter(image, kind, texts[kind])();
    };
    offerUndo("Clean up repeated lines", "Cleaned up repeated lines.", put(before), put(now));
  }
  await ocrLoadPage(image, ocrWorkspacePage);
}

//: `signal` lets Stop abandon the request.
async function analyseMediaRow(image, kind, payload = {}, signal = undefined) {
  if (image._isAttachment) {
    return apiJson(`/files/${image.id}/analyse`, {
      method: "POST",
      body: JSON.stringify({ kind: kind === "vision-ocr" ? "vision" : kind, ...payload }),
      signal,
    });
  }
  return apiJson(`/media/${image.id}/${kind}`, {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}
