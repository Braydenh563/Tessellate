// meetings-wrap.js: the meeting page's wrap-up (TIMELINE_PLAN decision 35): reminders for what says when and the next
// meeting, in one press with one Undo. Classic script, wrapped; loads after meetings.js, sharing `window.MeetingsKit`.
"use strict";
(() => {
  const kit = window.MeetingsKit;
  //: The date a week or two after this meeting, at its time, and never one gone by.
  function meetingWrapAhead(held, weeks) {
    const at = held ? new Date(held.includes(":") ? held.replace(" ", "T") : `${held}T09:00`) : new Date();
    if (Number.isNaN(at.getTime())) at.setTime(Date.now());
    do at.setDate(at.getDate() + 7 * weeks);
    while (at <= new Date());
    return toLocalInputValue(at.toISOString());
  }

  function meetingWrapSaid(made, nextWhen) {
    const parts = [];
    if (made.decisions) parts.push(nounCount(made.decisions, "decision"));
    if (made.actions) parts.push(nounCount(made.actions, "action item"));
    if (made.reminder_ids.length) parts.push(nounCount(made.reminder_ids.length, "reminder"));
    const saved = parts.length ? `Saved ${parts.join(", ")}.` : "";
    const next = made.next_id ? ` Next meeting ${clockOptions.day(new Date(nextWhen), { weekday: "short", day: "numeric", month: "short" })}.` : "";
    return `${saved}${next}`.trim();
  }

  //: One Undo for all of it: the note's words back as they were, the reminders and the next meeting to the bin.
  async function meetingWrapUndo(entryId, made, said) {
    const things = [...made.reminder_ids.map((id) => `/reminders/${id}`), ...(made.next_id ? [`/entries/${made.next_id}`] : [])];
    const text = made.before === made.content ? [] : [{ id: entryId, before: { content: made.before }, after: { content: made.content } }];
    const action = await pushEntriesPutUndo("Wrapped up a meeting", text, async (key) => {
      for (const thing of things) await apiJson(`${thing}${key === "before" ? "" : "/restore"}`, { method: key === "before" ? "DELETE" : "POST" });
      await refreshEntries([entryId, made.next_id].filter(Boolean)).catch(() => {});
      if (made.reminder_ids.length) loadReminders();
    });
    offerUndo.shown(action, said);
  }

  //: **The note's own form, open behind the sheet, is saved and closed first** (starting a meeting opens it): it held the
  //: words from before the wrap-up, so its Save asked about "another window", and Keep mine erased what was just written.
  async function meetingNoteFormDone(entryId) {
    if (appState.get("note") !== entryId) return true;
    if (noteFormDirty) {
      noteRowFor(entryId)?.querySelector('.note-edit-actions button[title="Save your corrections"]')?.click();
      await window.renderEditForm?.saving;
    } else await window.renderEditForm?.saved(entryId, null);
    return appState.get("note") !== entryId;
  }

  //: What Finish (and the ⋯'s Next meeting) offers, in place: reminders for the actions that say when, and the next
  //: meeting's date. Nothing is asked that can be decided, so leaving both as they are is fine.
  function meetingFinishPanel(entryId, data, said, status, redraw) {
    const panel = document.createElement("section");
    panel.className = "meeting-finish";
    const close = smallButton("ph:x", "Close", () => panel.remove());
    close.classList.add("icon-only", "meeting-finish-close");
    close.setAttribute("aria-label", "Close");
    const head = Object.assign(document.createElement("p"), { textContent: said });
    head.setAttribute("role", "status");
    const timed = data.actions.filter((a) => !a.done && !a.reminder_id && a.due);
    const open = timed.length;
    const remind = document.createElement("label");
    remind.className = "setting-check meeting-wrap-remind";
    const tick = Object.assign(document.createElement("input"), { type: "checkbox", id: "meeting-wrap-remind", checked: true });
    remind.append(tick, open === 1 ? `Remind me: ${timed[0].what || timed[0].text}, ${timed[0].due}` : `Remind me about the ${open} with a day or time`);
    const when = Object.assign(document.createElement("input"), { type: "datetime-local", className: "prop-value" });
    const next = kit.meetingFormRow("Next meeting", when, "meeting-wrap-next");
    next.classList.add("meeting-wrap-next");
    for (const [weeks, words] of [[1, "In a week"], [2, "In 2 weeks"]]) {
      next.appendChild(smallButton(words, "A new meeting with the same name and people, its agenda what is still to do", () => {
        when.value = meetingWrapAhead(data.date, weeks);
        when.dispatchEvent(new Event("change", { bubbles: true }));
      }));
    }
    const save = smallButton("Save", "Make the reminders and the next meeting", async () => {
      const body = { remind_open: Boolean(open) && tick.checked, next_when: when.value, tz_offset_minutes: -new Date().getTimezoneOffset() };
      if (!body.remind_open && !body.next_when) return panel.remove();
      save.disabled = true;
      status.classList.remove("error");
      try {
        if (!(await meetingNoteFormDone(entryId))) throw new Error("This note is open with changes that could not be saved. Save or cancel them first.");
        const made = await apiJson(`/entries/${entryId}/meeting/wrap`, { method: "POST", body: JSON.stringify(body) });
        panel.remove();
        await refreshEntries([entryId, made.next_id].filter(Boolean)).catch(() => {});
        if (made.reminder_ids.length) loadReminders();
        meetingWrapUndo(entryId, made, meetingWrapSaid(made, body.next_when));
        redraw();
      } catch (error) {
        save.disabled = false;
        status.textContent = error.message || "Couldn't save this meeting.";
        status.classList.add("error");
      }
    }, false);
    save.id = "meeting-wrap-save";
    panel.append(close, head, ...(open ? [remind] : []), next, save);
    return panel;
  }

  //: Ctrl+K's "Wrap up a meeting": the last one held, or New meeting's sheet when there is none to wrap up.
  //: `noteIsMeeting`'s own test, written out: its file is not one this one loads with.
  function openLastMeeting() {
    const held = (note) => (note.properties?.date?.[0] || toLocalInputValue(note.created_at)).replace("T", " ");
    const now = toLocalInputValue(new Date().toISOString()).replace("T", " ");
    const notes = allEntries.filter((note) => !note.is_private && (note.tags.includes("meeting") || /^meeting$/i.test(note.properties?.type?.[0] || "")));
    const last = notes.filter((note) => held(note) <= now).sort((a, b) => held(b).localeCompare(held(a)))[0] || notes[0];
    if (last) return openMeetingSheet(last.id);
    return toastAction("No meetings yet.", "New meeting", () => openNewMeeting());
  }

  Object.assign(kit, { meetingFinishPanel, meetingNoteFormDone });
  Object.assign(window, { openLastMeeting });
})();
