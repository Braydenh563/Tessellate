// settings-exports.js: the saved exports, in Settings, Data. Out of settings-data.js, loaded with it (app.js, `settingsData`).

(() => {
  //: **The exports folder, as a list in Settings** (INBOX 159). Fed by `GET /files/exports`, newest first; each row
  //: downloads through `GET /files/exports/{name}` with the app's own auth header, since a bare link cannot carry the
  //: token.
  async function renderExportsList() {
    const list = $("exports-list");
    const empty = $("exports-empty");
    if (!list || !empty) return;
    const body = await apiJson("/files/exports", { silent: true }).catch(() => null);
    const files = (body && body.files) || [];
    list.replaceChildren();
    empty.classList.toggle("hidden", files.length > 0);
    empty.textContent = body
      ? `Nothing saved here yet. Saved files land in ${body.path}.`
      : "The exports folder could not be read.";
    if (!body) empty.append(" ", smallButton("ph:arrow-clockwise Try again", "Read the exports folder again", () => renderExportsList()));
    for (const file of files) {
      const row = document.createElement("li");
      row.className = "exports-row";
      const name = document.createElement("span");
      name.className = "exports-name";
      name.textContent = file.filename;
      name.title = file.filename;
      const facts = document.createElement("span");
      facts.className = "muted text-sm exports-facts";
      const size = formatFileSize(file.bytes);
      facts.textContent = `${size} · ${relativeTime(file.modified_at)}`;
      const get = smallButton("ph:download-simple Download", `Download ${file.filename}`, async () => {
        try {
          const response = await api(`/files/exports/${encodeURIComponent(file.filename)}`);
          downloadBlob(await response.blob(), file.filename);
        } catch (error) {
          toast(error.message || voiceLine("failed", `fetch ${file.filename}`), true);
        }
      });
      get.classList.add("ghost");
      row.append(name, facts, get);
      list.appendChild(row);
    }
  }
  Object.assign(window, { renderExportsList });
})();
