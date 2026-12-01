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
async function commitCaptureImages() {
  const urlByKey = {};
  for (const image of captureStagedImages) {
    const form = new FormData();
    form.append("file", image.file);
    const uploaded = await apiJson("/media/upload", {
      method: "POST",
      headers: authHeaders(),
      body: form,
    });
    urlByKey[image.key] = uploaded.url;
  }
  return urlByKey;
}

async function uploadStagedFiles(entryId) {
  if (!captureStagedFiles.length) return;
  const staged = captureStagedFiles;
  captureStagedFiles = [];
  renderCaptureFiles();
  let failures = 0;
  for (const file of staged) {
    const form = new FormData();
    form.append("file", file);
    // `api.upload` (F5): multipart keeps its own type, and both headers ride.
    try {
      await api.upload(`/entries/${entryId}/files`, form);
    } catch (error) {
      failures++;
      toast(`${file.name}: ${error.message}`, true);
    }
  }
  // Only mentioned when it worked; a failure already said so, per file, and
  // "attached 2 files" under two error toasts would be the app arguing with
  // itself.
  if (failures < staged.length) await loadEntries();
}

async function handleFileUpload(textarea, files) {
  // The capture composer is the one place that can stage: it is the only
  // textarea whose content becomes a note with an id a moment later. A
  // document's own editor writes into a document, which has no attachment
  // table, so it keeps the inline-markdown path for everything.
  const canStage = textarea.id === "entry-content";
  const images = canStage ? files.filter((f) => f.type.startsWith("image/")) : files;
  const others = canStage ? files.filter((f) => !f.type.startsWith("image/")) : [];
  if (others.length) {
    captureStagedFiles.push(...others);
    renderCaptureFiles();
    toast(
      others.length === 1
        ? `“${others[0].name}” will be attached when you save.`
        : `${others.length} files will be attached when you save.`
    );
  }
  if (!images.length) return;
  files = images;

  const cursorPosition = textarea.selectionStart;
  const selectionEnd = textarea.selectionEnd;
  const originalText = textarea.value;

  //: **The composer stages instead of uploading**, see `captureStagedImages`.
  //: Everywhere else (the document editor) still uploads inline, because a
  //: document has an id from the moment it exists and nothing to wait for.
  //:
  //: Written before the "Uploading…" placeholder below rather than after it:
  //: assigning `textarea.value` moves the selection, so a branch that ran
  //: afterwards and re-sliced against `selectionEnd` would cut the note in a
  //: different place than it meant to.
  if (canStage) {
    let inserted = "";
    for (const file of files) {
      const key = `img-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      captureStagedImages.push({
        key,
        file,
        objectUrl: URL.createObjectURL(file),
        name: file.name,
      });
      inserted += `![${file.name}](${stagedImageUrl(key)})\n`;
    }
    textarea.value =
      originalText.slice(0, cursorPosition) + inserted + originalText.slice(selectionEnd);
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
    const at = cursorPosition + inserted.length;
    textarea.setSelectionRange(at, at);
    toast(
      files.length === 1
        ? `“${files[0].name}” will be saved with the note.`
        : `${files.length} images will be saved with the note.`,
    );
    return;
  }

  let textToInsert = "";
  for (const file of files) {
    textToInsert += `![Uploading ${file.name}…]()\n`;
  }
  textarea.value = originalText.substring(0, cursorPosition) + textToInsert + originalText.substring(selectionEnd);
  textarea.dispatchEvent(new Event('input', { bubbles: true }));

  let added = 0;
  for (const file of files) {
    const formData = new FormData();
    formData.append("file", file);
    try {
      const res = await apiJson("/media/upload", {
        method: "POST",
        headers: authHeaders(),
        body: formData
      });
      // Image syntax (`![]()`) unconditionally became an <img> at render
      // time (renderInlineMarkdown): a non-image upload (PDF, docx, audio)
      // failed to decode as an image and the img.onerror handler then
      // reported it as "filename deleted", which is actively wrong: the
      // file uploaded fine and is sitting at res.url. Link syntax for
      // anything that isn't actually an image.
      const fileMarkdown = file.type.startsWith("image/")
        ? `![${res.filename}](${res.url})\n`
        : `[${res.filename}](${res.url})\n`;
      textarea.value = textarea.value.replace(`![Uploading ${file.name}…]()\n`, fileMarkdown);
      textarea.dispatchEvent(new Event('input', { bubbles: true }));
      added += 1;
    } catch (err) {
      // Reported directly (§89 item 2): an upload failure rendered as if it
      // were the AI's own message: literal error text left sitting in the
      // note/document content, indistinguishable from something the user
      // actually typed. A toast is a notification; content is what gets
      // saved. Removing the placeholder outright (not replacing it with
      // more text) leaves the composer exactly as if the file were never
      // dropped/pasted, which is the honest description of what happened.
      console.error("Upload failed", err);
      textarea.value = textarea.value.replace(`![Uploading ${file.name}…]()\n`, "");
      textarea.dispatchEvent(new Event('input', { bubbles: true }));
      toast(err.message || voiceLine("failed", `upload "${file.name}"`), true);
    }
  }
  if (added) pushTextUndo("Added a file", textarea, originalText, textarea.value);
}
