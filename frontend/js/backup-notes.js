// backup-notes.js: Look inside, on a backup's row (L-general-4745): its notes, searched and read, and one brought back as a new note.
(() => {
  //: How a note in the backup stands beside the notebook now, in the row's second line.
  const STATE_WORDS = { gone: "Not here now", bin: "In the bin now", changed: "Different now", same: "Same as now" };

  function backupNoteRow(note) {
    return {
      icon: note.is_private ? "ph:lock" : "ph:note",
      label: note.title,
      about: [STATE_WORDS[note.state], note.category, relativeTime(note.updated_at), note.preview].filter(Boolean).join(" · "),
      value: note,
    };
  }

  //: The list. Resolves with the note chosen, null when closed. `term` is what was typed before Back.
  function pickBackupNote(name, when, words) {
    return new Promise((resolve) => {
      const shell = pickerDialog({
        title: "Look inside a backup",
        about: when,
        placeholder: "Search this backup…",
        searchLabel: "Search the notes in this backup",
      });
      const box = pickerListbox(shell, "Notes in this backup");
      let turn = 0;
      let waiting = 0;
      const paint = async () => {
        const term = shell.search.value.trim();
        words.term = term;
        const mine = (turn += 1);
        let body;
        try {
          body = await apiJson(`/backups/notes?name=${encodeURIComponent(name)}&q=${encodeURIComponent(term)}`, { silent: true });
        } catch (error) {
          if (mine === turn) box.fill([], "", { icon: "ph:warning-circle", title: "This backup can’t be read", text: error.message });
          return;
        }
        if (mine !== turn) return;
        const about = shell.list.parentElement?.querySelector(".entry-pick-about");
        if (about) {
          about.textContent = [
            when,
            body.total > body.notes.length ? `${body.notes.length} of ${nounCount(body.total, "note")} shown: search for the rest` : nounCount(body.total, "note"),
            body.locked ? `${nounCount(body.locked, "private note")} not shown while locked` : "",
          ].filter(Boolean).join(" · ");
        }
        box.fill(body.notes.map(backupNoteRow), term, pickerEmpty("notes", term, "ph:note", "This backup was made before any note was written."));
      };
      shell.search.addEventListener("input", () => {
        clearTimeout(waiting);
        waiting = setTimeout(paint, 180); // a backup is unpacked for each look
      });
      shell.search.value = words.term;
      box.loading("Opening the backup…");
      paint();
      shell.open((note) => {
        clearTimeout(waiting);
        turn += 1;
        resolve(note);
      });
    });
  }

  //: The note whole. Resolves "bring", "back" (to the list) or null.
  function readBackupNote(note, whole) {
    return new Promise((resolve) => {
      let answer = null;
      openSheet({
        label: note.title,
        sub: [STATE_WORDS[whole.state], whole.category, `edited ${relativeTime(whole.updated_at)}`].filter(Boolean).join(" · "),
        name: "backup-note",
        build: (card, close) => {
          const text = document.createElement("div");
          text.className = "markdown-body backup-note-text";
          text.tabIndex = 0;
          text.setAttribute("role", "region");
          text.setAttribute("aria-label", "The note as it was");
          renderMarkdown(text, whole.content.replace(/^\s*#[ \t]+[^\n]*\n*/, "") || whole.content); // its title is the sheet's
          const foot = document.createElement("div");
          foot.className = "row space-dialog-actions";
          const go = (word) => () => {
            answer = word;
            close();
          };
          const back = smallButton("ph:arrow-left Back to the list", "Back to the list", go("back"));
          const bring = smallButton("Bring this note back", "Adds it as a new note; nothing here is replaced", go("bring"));
          back.classList.add("quiet");
          bring.classList.remove("ghost");
          bring.classList.add("accent");
          foot.append(back, bring);
          card.append(text, foot);
        },
        onClose: () => resolve(answer),
      });
    });
  }

  async function bringBack(name, note) {
    const { id } = await apiJson("/backups/note/bring-back", { method: "POST", body: JSON.stringify({ name, id: note.id }) });
    await refreshEntries([id]);
    offerUndo(
      `Brought back “${note.title}”`,
      note.state === "gone" || note.state === "bin" ? `“${note.title}” is back in your notes.` : `“${note.title}” is back as a copy, beside the one you have.`,
      async () => {
        await api(`/entries/${id}`, { method: "DELETE" });
        await refreshEntries([id]);
      },
      async () => {
        await api(`/entries/${id}/restore`, { method: "POST" });
        await refreshEntries([id]);
      },
      { also: { label: "Open", run: () => flashEntry(id) } }
    );
  }

  async function lookInsideBackup(name, when) {
    const words = { term: "" };
    for (;;) {
      const note = await pickBackupNote(name, when, words);
      if (!note) return;
      try {
        const whole = await apiJson(`/backups/note?name=${encodeURIComponent(name)}&id=${note.id}`);
        const answer = await readBackupNote(note, whole);
        if (answer === "bring") return await bringBack(name, note);
        if (answer !== "back") return;
      } catch (error) {
        return toast(error.message, true);
      }
    }
  }

  Object.assign(window, { lookInsideBackup });
})();
