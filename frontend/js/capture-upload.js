// capture-upload.js: dropping, pasting and picking files into a note box, and what Save does with the ones staged in the composer.
// Moved out of settings-wiring.js (L-world-class-914) for the boot gzip budget. Loaded by the `captureUpload` bundle (lazy-entries.js); `handleFileUpload`, `commitCaptureImages` and `uploadStagedFiles` are `installStandIns` stand-ins there, so a drop, paste or Save before it arrives loads it first. The pure helpers (`stagedImageUrl`, `rewriteStagedUrls`, `clearStagedImages`) stay in settings-wiring.js: Save and the quick-note outbox read them synchronously.

//: Files waiting to become attachments on a note that does not exist yet.
//:
//: **Why staging rather than uploading immediately.** `/media/upload`, the
//: only endpoint the composer could reach, accepts nine image types and
//: `.pdf`, and that allowlist is not paranoia to widen: `/media/{name}`
//: serves inline from the app's own origin, so an `.html` or `.svg` landing
//: there is stored XSS, and the AI can write to that folder too. So a
//: `.docx`, a `.txt` or a code file dropped into the composer got a 415 and
//: a red toast, while **the same file attached fine to an already-saved
//: note** through `POST /entries/{id}/files`, whose allowlist covers about
//: sixty types precisely because attachments are served as downloads.
//:
//: The difference was never the file. It was that the composer has no note
//: id yet. So the file waits here until Save produces one, and then takes
//: the attachment path it should have taken all along, which also gets it
//: a real row, a card with a delete button, and a place in the Library.
//:
//: Images are deliberately *not* staged: an image in the middle of a
//: paragraph is content, and it needs to be inline markdown at the point in
//: the text where it was dropped, not an attachment at the bottom.

//: **Images wait for the note too now.**
//:
//: The composer used to `POST /media/upload` the moment a picture was dropped
//: or pasted, and the comment above explained why that was different from the
//: files beside it: an image is *content*, it has to land as inline markdown
//: at the point in the text where it was dropped. That is still true, and it
//: was never a reason for the file to survive a note nobody saved. Every
//: abandoned draft with a pasted screenshot left a row in the Library and a
//: file on disk, which is exactly the leak asked about: "files should only be
//: staged and not permanently saved while uploaded to a note that hasnt been
//: saved yet".
//:
//: So the markdown goes in immediately, pointing at a `staged:<key>` url the
//: renderer resolves to the local Blob, and Save swaps every one of those for
//: the real `/media/...` url the upload returns. The bytes never leave the
//: browser until there is a note to attach them to.
//: Upload everything staged in the composer and return `{key: url}`. Throws
//: on the first failure, which is deliberate: Save must not write a note
//: whose picture is a dead `staged:` url, and it must not silently drop the
//: picture either: the same rule `commitStagedImages` follows for chat.
//: A picture already sent (a save the server then refused, pressed again) keeps
//: its url and is not sent twice, as in the capture card (capture-stage.js).
async function commitCaptureImages() {
  const urlByKey = {};
  for (const image of captureStagedImages) {
    if (!image.uploaded) {
      const form = new FormData();
      form.append("file", image.file);
      image.uploaded = (await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: form })).url;
    }
    urlByKey[image.key] = image.uploaded;
  }
  return urlByKey;
}

//: The note is saved and the box is on to the next one by now, so a file the
//: server refused is offered again from its notice (`again`), to this same note.
async function uploadStagedFiles(entryId, again = null) {
  if (!again && !captureStagedFiles.length) return;
  const staged = again || captureStagedFiles;
  if (!again) {
    captureStagedFiles = [];
    renderCaptureFiles();
  }
  let failures = 0;
  for (const file of staged) {
    const form = new FormData();
    form.append("file", file);
    // `api.upload` (F5): multipart keeps its own type, and both headers ride.
    try {
      await api.upload(`/entries/${entryId}/files`, form);
    } catch (error) {
      failures++;
      toastAction(`${file.name}: ${error.message}`, "Try again", () => uploadStagedFiles(entryId, [file]));
    }
  }
  // Only mentioned when it worked; a failure already said so, per file, and
  // "attached 2 files" under two error toasts would be the app arguing with
  // itself.
  if (failures < staged.length) await refreshEntries([entryId]);
}

async function handleFileUpload(textarea, files) {
  //: The work is in the lazy attach-accept.js (`attachAcceptRun`): only a paste, drop or pick needs it, and the boot scripts are at their cap.
  await lazyScript("/js/attach-accept.js");
  return attachAcceptRun(textarea, files);
}
