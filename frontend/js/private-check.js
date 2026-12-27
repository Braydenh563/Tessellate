// private-check.js: Settings, Privacy and security, "Check my private notes" (`GET /privacy/private-check`): one press
// says every private note is sealed where it is stored, or names what is not and seals it. Loaded with the pane.
(() => {
  async function busily(button, run) {
    setBusy(button, true);
    try {
      await run();
    } catch (error) {
      toast(error.message, true);
    } finally {
      setBusy(button, false);
    }
  }

  const list = (...rows) => {
    const box = $("private-check-list");
    box.replaceChildren(...rows);
    box.classList.toggle("hidden", !rows.length);
  };

  function said(words, warn) {
    const line = $("private-check-said");
    line.classList.remove("hidden");
    line.classList.toggle("notice-warn", warn);
    setLabel(line, `${warn ? "ph:warning" : "ph:lock-key"} ${words}`);
  }

  //: "12 private notes, 2 documents and 3 files", leaving out what there is none of.
  function whole({ notes, documents, files }) {
    const parts = [nounCount(notes, "private note"), documents && nounCount(documents, "document"), files && nounCount(files, "file")].filter(Boolean);
    return parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}` : parts[0];
  }

  function row({ kind, id, label }) {
    const li = document.createElement("li");
    li.className = "entry-item recent-change";
    const words = document.createElement("div");
    words.className = "recent-change-words";
    const name = document.createElement("span");
    name.className = "recent-change-label";
    name.textContent = label;
    const what = document.createElement("small");
    what.className = "muted";
    what.textContent = kind === "document" ? "Document. Open it and save it to seal it." : "Note, or a file in it";
    words.append(name, what);
    const open = () => { closeSettingsModal(); (kind === "document" ? openDocument : flashEntry)(id); };
    li.append(words, rowActions([{ label: "Open", run: open }], `Actions for ${label}`));
    return li;
  }

  function button(words, run) {
    const made = document.createElement("button");
    made.type = "button";
    made.className = "small";
    made.textContent = words;
    made.addEventListener("click", () => busily(made, run));
    return made;
  }

  //: Undo is the note menu's own: it makes the notes readable again, and Redo seals them.
  async function sealNow(notes) {
    if (!(await ensureVaultOpen())) return;
    const setAll = async (on) => {
      await apiJson("/entries/privacy-many", { method: "POST", body: JSON.stringify({ ids: notes.map((note) => note.id), private: on }) });
      await check();
    };
    await setAll(true);
    offerUndo("Seal private notes", `${nounCount(notes.length, "note")} sealed.`, () => setAll(false), () => setAll(true));
  }

  async function replaceBackups(names) {
    await ensureModule("settingsData");
    await offerFreshBackup("", names);
    await check();
  }

  function paint(found) {
    const acts = [];
    const { unsealed_count: bad, unsealed, backups } = found;
    const old = backups.length ? ` ${nounCount(backups.length, "backup")} made before a note was private still ${backups.length === 1 ? "has" : "have"} its words readable.` : "";
    if (!found.notes && !found.documents && !found.files) said("You have no private notes.", false);
    else if (bad) said(`Not sealed: ${bad} of ${whole(found)}. Anyone with the notebook's files could read ${bad === 1 ? "it" : "them"}.${old}`, true);
    else said(`Sealed: ${whole(found)}.${old || " No backup holds their words."}`, Boolean(old));
    list(...unsealed.map(row));
    const notes = unsealed.filter((one) => one.kind === "note");
    if (notes.length) acts.push(button("Seal them now", () => sealNow(notes)));
    if (backups.length) acts.push(button("Replace those backups", () => replaceBackups(backups)));
    $("private-check-acts").replaceChildren(...acts);
    $("private-check-acts").classList.toggle("hidden", !acts.length);
  }

  async function check() {
    try {
      paint(await apiJson("/privacy/private-check"));
    } catch (error) {
      list();
      said(error.message || voiceLine("failed", "check your private notes"), true);
    }
  }

  SURFACES.wire("private-check", "click", () => busily($("private-check"), check));
})();
