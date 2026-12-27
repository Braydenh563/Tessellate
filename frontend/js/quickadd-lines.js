// quickadd-lines.js: what the reminders box does with several lines, and with words that name no time.
// Lazy (lazy-entries.js `LAZY_MODULES.quickAdd`), beside quickadd.js, whose `magicAddReminder` calls these.

//: A line each is a reminder each (L-general-4709): listed first, made together, one Undo. False when fewer than two
//: lines name a time of their own: the text is one reminder broken over lines.
const quickLines = (() => {
  async function add(input, status, formClear) {
    const body = { text: input.value.trim(), tz_offset_minutes: -new Date().getTimezoneOffset(), locale: (navigator.language || "").slice(0, 16) };
    const post = (save) => apiJson("/reminders/lines", { method: "POST", body: JSON.stringify({ ...body, save }) });
    try {
      const { lines } = await post(false);
      const read = lines.filter((line) => !line.error);
      if (read.length < 2) return false;
      const bad = lines.find((line) => line.error);
      if (bad) throw new Error(`“${bad.said}”: ${bad.error}`);
      const listed = read.map((line) => `“${line.text}”: ${relativeWhen(line.due_at)}`).join("\n\n");
      const count = nounCount(read.length, "reminder");
      if (!(await confirmDialog(`Add ${count}?\n\n${listed}`, { confirmLabel: `Add ${read.length}`, danger: false }))) return true;
      const { reminders } = await post(true);
      input.value = "";
      quickAddClear(input);
      formClear();
      const each = async (path, method) => {
        for (const made of reminders) await apiJson(`/reminders/${made.id}${path}`, { method });
        loadReminders();
      };
      const action = await pushUndo(`Added ${count}`, () => each("", "DELETE"), () => each("/restore", "POST"));
      offerUndo.shown(action, `Added ${count}.`);
      status.textContent = "";
      askNotificationPermission();
      loadReminders();
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
    return true;
  }

  //: **A thing with no date can still be kept** (L-general-4708): beside "Remind you when?", it goes to the Inbox of
  //: Notes, Tasks, and the button goes as soon as the words change.
  function offer(input, status, words) {
    const keep = smallButton("ph:check-square Keep without a date", "Add it to the Inbox in Notes, Tasks", () => keepUndated(input, status, words));
    status.replaceChildren(keep);
    input.addEventListener("input", () => status.replaceChildren(), { once: true });
  }

  async function keepUndated(input, status, words) {
    try {
      const { projects } = await apiJson("/note-tasks");
      const inbox = projects.find((project) => project.title.trim().toLowerCase() === "inbox");
      let action;
      if (inbox) {
        const saved = await apiJson(`/note-tasks/${inbox.entry_id}/add`, { method: "POST", body: JSON.stringify({ text: words }) });
        action = await pushEntriesPutUndo("Added a task", [{ id: inbox.entry_id, before: { content: saved.before }, after: { content: saved.content } }]);
        refreshEntries([inbox.entry_id]).catch(() => {});
      } else {
        const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `# Inbox\n\n- [ ] ${words.replace(/\s+/g, " ")}`, defer_filing: true }) });
        action = await pushEntryCreateUndo(made, "Added a task");
        refreshEntries([made.id]).catch(() => {});
      }
      input.value = "";
      quickAddClear(input);
      status.replaceChildren();
      offerUndo.shown(action, "Added to Tasks, in the Inbox.");
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
    }
  }

  return { add, offer, keep: keepUndated };
})();
