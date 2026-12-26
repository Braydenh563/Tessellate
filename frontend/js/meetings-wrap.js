// meetings-wrap.js: the meeting sheet's wrap-up (TIMELINE_PLAN decision 35): the decisions, action items and next date typed
// into it, saved in one press with one Undo. Classic script, wrapped; loads after meetings.js, sharing `window.MeetingsKit`.
"use strict";
(() => {
  //: **Lines to type into**: one field, and another under it as soon as it has words, so nothing has to be pressed to
  //: write the next. Enter goes to the next, Backspace in an empty one takes it away, and pasted lines are a field each.
  function meetingWrapLines(name, placeholder, typed, changed) {
    const box = document.createElement("div");
    box.className = "meeting-wrap-lines";
    const fields = () => [...box.children];
    const settle = () => {
      if (!fields().length || fields().at(-1).value.trim()) box.appendChild(line());
      fields().forEach((field, at) => {
        field.placeholder = at ? "" : placeholder;
        field.setAttribute("aria-label", `New ${name} ${at + 1}`);
      });
      changed();
    };
    const line = (text = "") => {
      const field = document.createElement("input");
      field.type = "text";
      field.maxLength = 2000;
      field.enterKeyHint = "next";
      field.autocomplete = "off";
      field.value = text;
      return field;
    };
    box.addEventListener("input", settle);
    box.addEventListener("paste", (event) => {
      const lines = (event.clipboardData?.getData("text/plain") || "").split(/\r?\n/).map((t) => t.replace(/^\s*(?:[-*+]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s*)?/, "").trim()).filter(Boolean);
      if (lines.length < 2 || event.target.value) return;
      event.preventDefault();
      const fresh = lines.map(line);
      event.target.replaceWith(...fresh);
      settle();
      fresh.at(-1).focus();
    });
    box.addEventListener("keydown", (event) => {
      const at = fields().indexOf(event.target);
      if (event.key === "Enter" && !event.isComposing) {
        event.preventDefault();
        fields()[at + 1]?.focus();
      } else if (event.key === "Backspace" && !event.target.value && fields().length > 1) {
        event.preventDefault();
        event.target.remove();
        settle();
        fields()[Math.max(0, at - 1)].focus();
      }
    });
    box.append(...typed.map(line));
    settle();
    return { box, read: () => fields().map((field) => field.value.trim()).filter(Boolean) };
  }

  window.MeetingsKit.meetingWrapLines = meetingWrapLines;
})();

(() => {
  const kit = window.MeetingsKit;
  //: What was typed and not saved, by meeting: Escape, or leaving for the recorder, gives it back when the sheet reopens.
  const drafts = new Map();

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

  //: The sheet's three parts to fill: `decisions` and `actions` go under their own lists, `next` after them, `save` in the bar.
  function meetingWrap(entryId, data, status, close) {
    const kept = drafts.get(entryId) || { decisions: [], actions: [], when: "", remind: true };
    const remind = document.createElement("label");
    remind.className = "setting-check meeting-wrap-remind";
    const tick = Object.assign(document.createElement("input"), { type: "checkbox", id: "meeting-wrap-remind", checked: kept.remind });
    remind.append(tick, "Set a reminder for each one that says when");
    const when = Object.assign(document.createElement("input"), { type: "datetime-local", className: "prop-value", value: kept.when });
    const keep = () => {
      const now = { decisions: decisions.read(), actions: actions.read(), when: when.value, remind: tick.checked };
      remind.classList.toggle("hidden", !now.actions.length);
      if (now.decisions.length || now.actions.length || now.when) drafts.set(entryId, now);
      else drafts.delete(entryId);
      return now;
    };
    //: Built before either is read: each settles its fields as it is made.
    let ready = false;
    const changed = () => ready && keep();
    const decisions = kit.meetingWrapLines("decision", "What was decided", kept.decisions, changed);
    const actions = kit.meetingWrapLines("action item", "Send the deck @Sam by Friday", kept.actions, changed);
    ready = true;
    tick.addEventListener("change", keep);
    when.addEventListener("input", keep);
    keep();

    const next = kit.meetingFormRow("Next meeting", when, "meeting-wrap-next");
    next.classList.add("meeting-wrap-next");
    for (const [weeks, said] of [[1, "In a week"], [2, "In 2 weeks"]]) {
      next.appendChild(smallButton(said, "A new meeting with the same name and people, its agenda the tasks still to do", () => {
        when.value = meetingWrapAhead(data.date, weeks);
        when.dispatchEvent(new Event("input", { bubbles: true }));
        when.dispatchEvent(new Event("change", { bubbles: true }));
      }));
    }

    const save = smallButton("Save", "Save what you typed here, all at once", async () => {
      const typed = keep();
      status.classList.remove("error");
      if (!drafts.has(entryId)) {
        status.textContent = "Nothing new to save. Write a decision, an action item or the next date.";
        return;
      }
      save.disabled = true;
      try {
        if (!(await meetingNoteFormDone(entryId))) throw new Error("This note is open with changes that could not be saved. Save or cancel them first.");
        const made = await apiJson(`/entries/${entryId}/meeting/wrap`, {
          method: "POST",
          body: JSON.stringify({ decisions: typed.decisions, actions: typed.actions, remind: typed.remind, next_when: typed.when, tz_offset_minutes: -new Date().getTimezoneOffset() }),
        });
        drafts.delete(entryId);
        close();
        await refreshEntries([entryId, made.next_id].filter(Boolean)).catch(() => {});
        if (made.reminder_ids.length) loadReminders();
        meetingWrapUndo(entryId, made, meetingWrapSaid(made, typed.when));
      } catch (error) {
        save.disabled = false;
        status.textContent = error.message || "Couldn't save this meeting.";
        status.classList.add("error");
      }
    }, false);
    save.id = "meeting-wrap-save";
    return { decisions: decisions.box, actions: actions.box, remind, next, save };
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

  kit.meetingWrap = meetingWrap;
  kit.meetingWrapHasWork = (entryId) => drafts.has(entryId);
  Object.assign(window, { openLastMeeting });
})();
