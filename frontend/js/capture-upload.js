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
//: Only the pictures `content` still names, and each sealed as it lands when the note is to be private: one
//: sent readable before Private was pressed is sent again (L-general-3340).
async function commitCaptureImages(content, asked = createNoteSafely.lock?.ask() || {}) {
  const named = captureStagedImages.filter((image) => content.includes(stagedImageUrl(image.key)));
  await commitCaptureImages.send(named, asked.private ?? Boolean(prefsCache?.new_notes_private));
  const urlByKey = Object.fromEntries(named.map((image) => [image.key, image.uploaded]));
  //: Still sealed, or not back yet after a reload: a note is never saved naming a picture nobody has.
  const missing = [...content.matchAll(/!\[([^\]\n]*)\]\(staged:([^)\n]+)\)/g)].find(([, , key]) => !urlByKey[key]);
  if (missing) throw new Error(`“${missing[1] || "A picture"}” is not open here yet. Unlock the notebook, or take its line out, then save.`);
  return urlByKey;
}

//: The one sender of a new note's pictures: the Capture page's, the capture card's and a quick note's. Each picture
//: (`{ file }`) is left with its address in `uploaded`, so a save pressed again does not send it twice.
commitCaptureImages.send = async (images, isPrivate, silent = false, headers = {}) => {
  for (const image of images) {
    if (image.uploaded && (image.sealed || !isPrivate)) continue;
    const form = new FormData();
    form.append("file", image.file);
    if (isPrivate) form.append("private", "true");
    const sent = await apiJson("/media/upload", { method: "POST", headers: { ...authHeaders(), ...headers }, body: form, silent });
    if (!sent?.url) throw new Error("Couldn't upload a picture. Nothing was saved.");
    Object.assign(image, { uploaded: sent.url, sealed: isPrivate });
  }
};

//: The note is saved and the box is on to the next one by now, so a file the
//: server refused is offered again from its notice (`again`), to this same note.
async function uploadStagedFiles(entryId, again = null, headers = {}) {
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
      await heldFilesKeep("uploads", file, () => api.upload(`/entries/${entryId}/files`, form, { headers }));
    } catch (error) {
      failures++;
      toastAction(`${file.name}: ${error.message}`, "Try again", () => uploadStagedFiles(entryId, [file], headers));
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
