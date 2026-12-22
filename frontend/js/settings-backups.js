// settings-backups.js: a kept backup, in words and put back. Settings, Import & export, Backups.
// Loaded before settings-data.js (app.js, `settingsData`), which draws the list; both read
// `window.BackupsKit`.

(() => {
  //: "4.2 MB", for a line a person reads rather than a byte count. The server
  //: has the same function (`core/diskspace.human_bytes`), because the low-space
  //: notice is drawn from raw bytes and its toast is built server-side.
  function humanBytes(count) {
    if (typeof count !== "number" || !isFinite(count)) return "";
    let size = count;
    for (const unit of ["bytes", "KB", "MB", "GB"]) {
      if (size < 1024 || unit === "GB") {
        return unit === "bytes" ? `${Math.round(size)} bytes` : `${size.toFixed(1)} ${unit}`;
      }
      size /= 1024;
    }
    return "";
  }

  const files = (n) => nounCount(n, "picture or file", "pictures and files");

  //: What a backup has besides the notes (L-general-4645). One from before backups held files says so.
  function holds(item) {
    if (typeof item.files !== "number") return "notes and documents only, no pictures or files";
    return item.files ? `${files(item.files)}, ${humanBytes(item.files_bytes)}` : "no pictures or files to keep";
  }

  //: The restore question: what comes back, next to what is here now (audit 1028 S69). Nothing about
  //: a number that could not be read.
  function question({ backup, live, files: kept } = {}) {
    const parts = ["Restore this backup?\n\n"];
    if (backup && live) {
      parts.push(`It holds ${nounCount(backup.notes, "note")} and ${nounCount(backup.documents, "document")}; the notebook has ${live.notes} and ${live.documents} now. `);
    }
    if (kept?.held) parts.push(`${files(kept.held)} ${kept.held === 1 ? "comes" : "come"} back with it. `);
    if (kept && kept.held === null) parts.push("It was made before backups held pictures and files. ");
    if (kept?.lost) parts.push(`${files(kept.lost)} it names cannot be found any more. `);
    else if (kept && kept.held === null) parts.push("The ones its notes use are all still here. ");
    parts.push("Your current notebook is backed up first, then replaced by the backup.");
    return parts.join("");
  }

  function restored({ files: put, missing } = {}) {
    const back = put ? ` with ${files(put)} put back` : "";
    const lost = missing ? ` ${files(missing)} could not be found.` : "";
    return `Backup restored${back}.${lost} Unlock it to carry on.`;
  }

  //: What a row does to its backup once it is agreed to: puts it back, or deletes the file.
  async function change(item, act, redraw) {
    try {
      if (act === "restore") {
        toast(restored(await apiJson("/backups/restore", { method: "POST", body: JSON.stringify({ name: item.name }) })));
        loadEntries().catch(() => {});
      } else {
        await apiJson(`/backups/${item.name}`, { method: "DELETE" });
      }
    } catch (error) {
      toast(error.message || voiceLine("failed", `${act} that backup`), true);
    }
    redraw();
  }

  async function restore(item, redraw) {
    const summary = await apiJson(`/backups/summary?name=${encodeURIComponent(item.name)}`).catch(() => ({}));
    if (await confirmDialog(question(summary), { confirmLabel: "Restore" })) await change(item, "restore", redraw);
  }

  async function remove(item, redraw) {
    if (await confirmDialog("Delete this backup file?")) await change(item, "delete", redraw);
  }

  //: When a backup was last made: the job's own record, or a newer copy in the list. The record goes
  //: back in time with a restore, and the panel said the daily backup had never run (L-general-4647).
  function lastRun(run, backups) {
    const made = backups.find((b) => b.origin === "daily" || b.origin === "manual");
    if (!made || (run?.ran && !(parseServerTime(run.finished_at) < parseServerTime(made.created_at)))) return run;
    return { ran: true, status: "ok", finished_at: made.created_at };
  }

  window.BackupsKit = { humanBytes, holds, question, restored, restore, remove, lastRun };
})();
