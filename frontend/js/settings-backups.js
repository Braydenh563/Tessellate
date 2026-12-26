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

  function restored({ files: put, missing, held } = {}) {
    const back = put ? ` with ${files(put)} put back` : "";
    const lost = missing ? ` ${files(missing)} could not be found.` : "";
    return `Backup restored${back}.${lost}${held ? ` ${held}` : ""} Unlock it to carry on.`;
  }

  //: What a row does to its backup once it is agreed to: puts it back, or deletes the file.
  async function change(item, act, redraw) {
    try {
      if (act === "restore") {
        await ensureModule("settingsControls"); // lockNow.restore
        const result = await lockNow.restore(() => apiJson("/backups/restore", { method: "POST", body: JSON.stringify({ name: item.name }) }));
        toast(restored(result));
        return setTimeout(() => location.reload(), result.held || result.missing ? 8000 : 3000);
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

  // --- One thing out of a backup (L-general-4644) ---------------------------

  const KIND = {
    note: "Note", board: "Board", document: "Document", picture: "Picture", recording: "Recording",
    chat: "Chat", bookmark: "Link", contact: "Contact", goal: "Goal", list: "List", reminder: "Reminder",
  };
  const WHY = { gone: "Gone now", bin: "In the bin", changed: "Different now" };

  function state(row) {
    const lost = row.missing ? `, ${nounCount(row.missing, "file")} missing here` : "";
    return `${KIND[row.kind]}. ${WHY[row.why]}${lost}. `;
  }

  //: What the list leaves out, so nothing is missing from it without a word.
  function leftOut({ private: locked, more, lost }) {
    const parts = [];
    if (locked) parts.push(`${nounCount(locked, "private note")} not looked at. Unlock private notes to see ${locked === 1 ? "it" : "them"}.`);
    if (more) parts.push(`${more} more ${more === 1 ? "is" : "are"} not listed. Restore brings back everything.`);
    if (lost) parts.push(`${files(lost)} it names cannot be found any more.`);
    return parts.join(" ");
  }

  const asks = (when) => ({
    title: "Inside this backup",
    sub: `What the backup of ${when} has that is gone, in the bin or different now. Nothing else is changed.`,
    verb: "Bring back", what: "thing", stop: "Bring nothing back", off: true, state, find: "Search this backup",
    count: (ticked) => `${ticked.filter(Boolean).length} of ${ticked.length} ticked.`,
  });

  //: Every space, not the one on screen: each thing went back to its own.
  const everywhere = (path, method, body) =>
    apiJson(path, { method, headers: { "X-Workspace-ID": SPACE_ALL }, ...(body && { body: JSON.stringify(body) }) });

  const ROUTE = {
    note: "entries", board: "entries", document: "documents", picture: "media", recording: "recordings",
    chat: "conversations", bookmark: "bookmarks", contact: "contacts", goal: "goals", list: "goals", reminder: "reminders",
  };

  //: Takes one thing back out, the way it came in: to the bin, or to the words and files it had.
  async function takeOut(one) {
    const { kind, id, why, version, files: came } = one;
    const at = ROUTE[kind];
    //: The links it brought first: one may be to a contact an earlier take-out has already removed, with them.
    for (const link of one.relations || []) await everywhere(`/${at}/${id}/relations/${link}`, "DELETE").catch(() => {});
    //: "unmade" is for good: only for one that was gone altogether. One out of the bin goes back to it.
    if (why !== "changed") return everywhere(`/${at}/${id}${kind === "contact" && why === "gone" ? "?unmade=true" : ""}`, "DELETE");
    if (one.was) return oldWords(one, at);
    for (const file of came) await everywhere(`/files/${file}`, "DELETE");
    if (version) await everywhere(`/${at}/${id}/${kind === "document" ? "revisions" : "history"}/${version}/restore`, "POST");
    if (one.canvas !== undefined) await everywhere(`/whiteboard/history/${one.canvas}/restore?board_id=${id}`, "POST", {});
  }

  //: The words it had before, sent back the way the person's own edit sends them; a goal whole, under its own id.
  async function oldWords({ kind, id, was, log = [] }, at) {
    for (const line of log) await everywhere(`/${at}/${id}/interactions/${line}`, "DELETE");
    if (at !== "goals") return everywhere(`/${at}/${id}`, kind === "contact" ? "PATCH" : "PUT", was);
    await everywhere(`/${at}/${id}`, "DELETE");
    await everywhere(`/${at}`, "POST", was);
  }

  //: The lists that may show one of them draw it again.
  function shown() {
    loadEntries().catch(() => {});
    if (typeof loadReminders === "function") loadReminders().catch(() => {});
  }

  async function lookInside(item) {
    const busy = toastProgress("Looking inside that backup…");
    let inside;
    try {
      [inside] = await Promise.all([apiJson(`/backups/inside?name=${encodeURIComponent(item.name)}`), ensureModule("appImport")]);
    } catch (error) {
      busy.done(error.message || voiceLine("failed", "look inside that backup"), { isError: true });
      return;
    }
    const rows = inside.items;
    const skipped = leftOut(inside);
    busy.done(rows.length ? `${nounCount(rows.length, "thing")} to bring back.` : `Everything in it is still here. ${skipped}`.trim(), { record: false });
    if (!rows.length) return;
    const left = await importPreview({ rows, skipped, asks: asks(whenText(item.created_at)) });
    if (!left) return;
    const keys = rows.map((row) => row.key).filter((key) => !left.includes(key));
    let back = [];
    const bring = async () => {
      back = (await apiJson("/backups/bring-back", { method: "POST", body: JSON.stringify({ name: item.name, keys }) })).items;
      shown();
    };
    try {
      await bring();
      offerUndo(
        "bring back from a backup",
        `${nounCount(back.length, "thing")} back from the backup.`,
        async () => {
          for (const one of back) await takeOut(one);
          shown();
        },
        bring
      );
    } catch (error) {
      toast(error.message || voiceLine("failed", "bring that back"), true);
    }
  }

  //: When a backup was last made: the job's own record, or a newer copy in the list. The record goes
  //: back in time with a restore, and the panel said the daily backup had never run (L-general-4647).
  function lastRun(run, backups) {
    const made = backups.find((b) => b.origin === "daily" || b.origin === "manual");
    if (!made || (run?.ran && !(parseServerTime(run.finished_at) < parseServerTime(made.created_at)))) return run;
    return { ran: true, status: "ok", finished_at: made.created_at };
  }

  window.BackupsKit = { humanBytes, holds, question, restored, restore, remove, lookInside, lastRun, takeOut };
})();
