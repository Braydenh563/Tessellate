// meetings.js: meeting notes (INBOX 644). Loaded on first use by
// `LAZY_MODULES.meetings` (lazy-entries.js), whose stand-ins for `openNewMeeting` and
// `openMeetingSheet` (meetings-page.js) fetch these files and call the real one: nothing here is
// needed until someone starts or opens a meeting.
//
// The owner: "Can you also redesign and expand and improve the meeting notes
// feature?? I feel like it is neglected and a bit left behind and tucked
// away." The audit (docs/roadmap/agent-remaining/meetings-644.md) found the
// one-click home entry opened a recorder, not a meeting, and four meeting
// shapes that disagreed. A meeting is now one thing: an ordinary note in one
// shape (`entry/meetings.py`), started from New meeting wherever things are
// started, and worked from one sheet: its action items (each one a reminder
// on demand), its decisions, Summarise with the words each line came from,
// and Record into it. Everything but Summarise works with no model.

//: The datetime field's value for "now", to the nearest five minutes: a
//: meeting starts at 14:00, not at 14:03:27.
(() => {
  window.MeetingsKit = window.MeetingsKit || { state: {} };
  const kit = window.MeetingsKit;
  //: The recorder's card is a surface (index.html, L621): this file loads on first use, so it is built here, before
  //: the wiring below reads its ids.
  surfaceBuild("meeting");
  function meetingNowValue(at = new Date()) {
    const d = new Date(at.getTime());
    d.setSeconds(0, 0);
    d.setMinutes(Math.round(d.getMinutes() / 5) * 5);
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  //: "2026-10-07 14:00" (the note's own `date:`, a wall clock with no zone) as
  //: words: "Wed 7 Oct, 14:00". A date alone has no time; anything that does
  //: not read as a date is shown as written.
  function meetingWhenText(value) {
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?$/.exec(String(value || "").trim());
    if (!m) return String(value || "");
    const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4] || 0), Number(m[5] || 0));
    const day = clockOptions.day(d, { weekday: "short", day: "numeric", month: "short" });
    return m[4] ? `${day}, ${d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() })}` : day;
  }

  //: Who can be picked: the contacts, then the people the notes name, by their whole names.
  const WHO = {
    named: "People you know",
    glyph: "ph:user",
    about: (what) => what,
    load: () => apiJson("/contacts/people", { silent: true }).then(({ people }) => Object.fromEntries(people.map((p) => [p.name, p.contact ? "Contact" : "In your notes"]))),
  };

  //: The people field: one chip per name and the field to type the next in,
  //: Enter or a comma making a chip, Backspace in an empty field taking the
  //: last. The note edit form's tag field (note-edit-panels.js), for names.
  function meetingPeopleField(initial = []) {
    const people = [...initial];
    const field = document.createElement("div");
    field.className = "tag-field meeting-people prop-value";
    const input = document.createElement("input");
    input.type = "text";
    input.className = "note-edit-tag-input";
    input.placeholder = "Add a name";
    input.autocomplete = "off";
    input.setAttribute("aria-label", "Who is in this meeting: type a name, then Enter");
    const draw = () => {
      for (const old of field.querySelectorAll(".chip")) old.remove();
      for (const name of people) {
        const person = chip(`ph:user ${name}`, "tag", () => {
          people.splice(people.indexOf(name), 1);
          draw();
          input.focus();
        });
        person.append(Object.assign(document.createElement("i"), { className: "ph ph-x" }));
        person.title = `Remove ${name}`;
        person.setAttribute("aria-label", `Remove ${name}`);
        field.insertBefore(person, input);
      }
    };
    const commit = () => {
      const typed = input.value.split(",").map((t) => t.trim().replace(/^@/, "")).filter(Boolean);
      input.value = "";
      for (const name of typed) if (!people.some((p) => p.toLowerCase() === name.toLowerCase())) people.push(name);
      draw();
    };
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === ",") {
        event.preventDefault();
        commit();
      } else if (event.key === "Backspace" && !input.value && people.length) {
        people.pop();
        draw();
      }
    });
    //: A comma pasted or typed by a keyboard that sends no keydown for it.
    input.addEventListener("input", () => {
      if (input.value.includes(",")) commit();
    });
    input.addEventListener("blur", commit);
    input.heldTags = () => people;
    for (const type of ["focusin", "input"]) input.addEventListener(type, () => openTagSuggest(input, WHO));
    field.appendChild(input);
    draw();
    return { field, input, read: () => (commit(), [...people]) };
  }

  function meetingFormRow(label, control, id) {
    const row = document.createElement("div");
    row.className = "prop-row";
    const name = document.createElement("label");
    name.className = "prop-key muted";
    name.textContent = label;
    if (id) {
      control.id = id;
      name.htmlFor = id;
    }
    row.append(name, control);
    return row;
  }

  //: **Every meeting act undoes** (WORLD_CLASS_PLAN 28.5 row 4, decision 53):
  //: a note or a document it made goes to the bin and comes back, a reminder
  //: likewise, and an addition puts the text back as it was. One pair per
  //: kind, so each act names its words and two functions, nothing more.
  //: Not an undo itself: the pair each act hands to `pushUndo`.
  function meetingBinPair(kind, id, after = () => {}) {
    const base = kind === "note" ? "/entries" : kind === "document" ? "/documents" : "/reminders";
    const refresh = async () => {
      if (kind === "note") await refreshEntries([id]).catch(() => {});
      after();
    };
    return {
      undo: async () => {
        await apiJson(`${base}/${id}`, { method: "DELETE" });
        await refresh();
      },
      redo: async () => {
        await apiJson(`${base}/${id}/restore`, { method: "POST" });
        await refresh();
      },
    };
  }

  function newFields({ title, when, named, agenda }) {
    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.maxLength = 200;
    titleInput.className = "prop-value";
    titleInput.placeholder = "Weekly sync";
    titleInput.value = title;
    const whenInput = document.createElement("input");
    whenInput.type = "datetime-local";
    whenInput.className = "prop-value";
    whenInput.value = when ? when.replace(" ", "T") : meetingNowValue();
    const openedAt = when ? "" : whenInput.value;
    const people = meetingPeopleField(named);
    const points = document.createElement("textarea");
    points.className = "prop-value meeting-new-points";
    points.rows = 3;
    points.placeholder = "One point per line, like Cabinet 10 min";
    points.value = agenda.join("\n");
    return { titleInput, whenInput, openedAt, people, points };
  }

  //: Unsent words (L-general-12002): sealed under their space's lock, never as typed; a meeting's are its tab's.
  const latest = new Map();
  const newTab = () => sessionStorage.setItem("meeting-tab", Math.random().toString(36).slice(2));
  const tabId = () => sessionStorage.getItem("meeting-tab") || (newTab(), tabId());
  const tabs = typeof BroadcastChannel === "function" ? new BroadcastChannel("meeting-drafts") : null;
  const answered = new Set();
  if (tabs) tabs.onmessage = ({ data }) => (data.ask ? tabs.postMessage({ here: tabId() }) : answered.add(data.here));
  const ask = async () => {
    if (!tabs) return;
    answered.clear();
    tabs.postMessage({ ask: true });
    await new Promise((done) => setTimeout(done, 150));
  };
  //: A duplicated tab copies sessionStorage: one that hears its own id from another takes a new one.
  let alone = null;
  const settle = () => (alone ||= ask().then(() => answered.has(tabId()) && newTab()));
  const drafts = {
    tab: tabId,
    lock: () => (spacesCache.length ? (spacesCache.find((space) => space.id === activeSpaceId())?.is_private ? "space" : "vault") : null),
    newKey: () => `meeting-draft:new:${activeSpaceId()}`,
    //: The key is fetched early: the server may be gone at the sealing.
    ready: () => ensureModule("heldFiles").then(() => heldFilesKeep.scope()),
    put(key, words, lock = drafts.lock()) {
      const text = JSON.stringify(words);
      latest.set(key, text);
      return ensureModule("heldFiles").then(async () => {
        const sealed = await heldFilesKeep.seal(text, lock);
        if (sealed && latest.get(key) === text) prefs.setJSON(key, { at: Date.now(), sealed });
      });
    },
    drop: (key) => (latest.delete(key), prefs.remove(key)),
    async open(key) {
      const held = prefs.json(key, null);
      if (!held?.sealed) return null;
      await ensureModule("heldFiles");
      const text = await heldFilesKeep.unseal(held.sealed);
      return text ? JSON.parse(text) : null;
    },
    //: This tab's key, a closed tab's draft moved to it.
    async claim(prefix) {
      await settle();
      const mine = prefix + tabId();
      const held = () => Object.keys(localStorage).filter((key) => key.startsWith(prefix));
      if (prefs.has(mine) || !held().length) return mine;
      await ask();
      const left = held().filter((key) => !answered.has(key.slice(prefix.length)));
      const newest = left.sort((a, b) => prefs.json(a, {}).at - prefs.json(b, {}).at).pop();
      if (newest) prefs.set(mine, prefs.get(newest)), prefs.remove(newest);
      return mine;
    },
  };
  Object.assign(kit, { drafts });

  //: **Escape loses nothing** (L-general-12002): a form opened blank comes back with what was typed in it, until the
  //: meeting is made or Cancel is pressed.
  const blankForm = (given) => !(given.title || given.people?.length || given.agenda?.length || given.notes || given.when);
  const formWords = ({ titleInput, points, people, whenInput, openedAt }) => () => ({
    title: titleInput.value,
    agenda: points.value ? points.value.split("\n") : [],
    people: [...people.input.heldTags(), ...(people.input.value.trim() ? [people.input.value.trim()] : [])],
    when: whenInput.value === openedAt ? "" : whenInput.value,
  });
  const heldForm = async (given, blank) => (blank ? { ...given, ...(await drafts.open(drafts.newKey())) } : given);
  function keepForm(card, on, read) {
    let held = on;
    const [key, lock] = [drafts.newKey(), drafts.lock()];
    if (on) drafts.ready();
    const keep = () => {
      if (!held) return;
      const words = read();
      if (Object.values(words).join("")) drafts.put(key, words, lock);
      //: A sheet the lock emptied keeps its draft.
      else if (!lockNow.open || authToken()) drafts.drop(key);
    };
    card.addEventListener("input", keep);
    card.addEventListener("focusout", keep);
    return () => {
      held = false;
      if (on) drafts.drop(key);
    };
  }

  //: **New meeting** (decision 1): a sheet with what a meeting is named, when
  //: it is and who is in it, then the note itself in the editor, where the
  //: agenda, notes, decisions and action items are written. `notes` and
  //: `then` are the recorder's: a recording saved as a new meeting arrives
  //: with its transcript under Notes.
  async function openNewMeeting(given = {}) {
    const blank = blankForm(given);
    const { title = "", people: named = [], agenda = [], when = "", notes = "", then = null, stay = false } = await heldForm(given, blank);
    //: One at a time: a double click on a Create row (whose dialog fades
    //: rather than vanishing) pressed it twice and stacked two sheets.
    if (document.querySelector('[data-sheet="new-meeting"]')) return;
    openSheet({
      label: "New meeting",
      sub: "A page for what to talk about, notes, decisions and who does what.",
      name: "new-meeting",
      build: (card, close) => {
        card.classList.add("inbox-card", "meeting-new");
        const body = document.createElement("div");
        body.className = "inbox-body";
        const { titleInput, whenInput, openedAt, people, points } = newFields({ title, when, named, agenda });
        //: The title's chips (quickadd.js): "Sync with Ana friday 2pm" sets When
        //: as it is read and names Ana; a chip pressed off puts When back.
        let typedWhen = whenInput.value;
        let chipWhen = false;
        //: One for another day is planned, not started, and has nothing to record yet.
        const drawStart = () => {
          const ahead = new Date(whenInput.value) - Date.now() > 30 * 60000;
          setLabel(create, ahead ? "ph:calendar-plus Plan the meeting" : "ph:users-three Start the meeting");
          recordButton.classList.toggle("hidden", ahead);
        };
        whenInput.addEventListener("input", () => {
          typedWhen = whenInput.value;
          chipWhen = false;
          drawStart();
        });
        whenInput.addEventListener("change", drawStart);
        body.append(
          meetingFormRow("Title", titleInput, "meeting-new-title"),
          meetingFormRow("When", whenInput, "meeting-new-when"),
          meetingFormRow("Who", people.field),
          meetingFormRow("To talk about", points, "meeting-new-points")
        );
        people.field.previousElementSibling.htmlFor = "meeting-new-people";
        people.input.id = "meeting-new-people";
        const status = document.createElement("p");
        status.className = "status";
        status.setAttribute("role", "status");
        const actions = document.createElement("div");
        actions.className = "row right space-dialog-actions";
        const cancel = document.createElement("button");
        cancel.type = "button";
        cancel.className = "ghost small";
        cancel.textContent = "Cancel";
        const forget = keepForm(card, blank, formWords({ titleInput, points, people, whenInput, openedAt }));
        cancel.addEventListener("click", () => (forget(), close()));
        const create = document.createElement("button");
        create.type = "button";
        create.className = "accent small";
        create.id = "meeting-new-create";
        //: `record`: "Start and open recorder" (INBOX 704: the redesign took the
        //: recorder's tile away and left recording two levels deep): the
        //: meeting is made, then the recorder opens writing into its Notes.
        const make = async (record = false) => {
          create.disabled = true;
          recordButton.disabled = true;
          status.classList.remove("error");
          let made = null;
          try {
            const slots = await quickAddSlots(titleInput);
            const attendees = people.read();
            for (const name of slots?.people || []) {
              //: "with Ines" in the title is the Ines already in Who, not a second one.
              if (!attendees.some((p) => `${p} `.toLowerCase().startsWith(`${name} `.toLowerCase()))) attendees.push(name);
            }
            made = await apiJson("/meetings", {
              method: "POST",
              body: JSON.stringify({
                title: slots ? slots.title : titleInput.value.trim(),
                when: whenInput.value || "",
                attendees,
                agenda: points.value.split("\n").map((line) => line.trim()).filter(Boolean).slice(0, 50),
                notes,
              }),
            });
          } catch (error) {
            status.textContent = error.message || "Couldn't start the meeting.";
            status.classList.add("error");
            create.disabled = false;
            recordButton.disabled = false;
            return;
          }
          forget();
          close();
          //: The one note it made, not a re-read of the notebook (the
          //: refresh ratchet, tests/test_refresh_entries.py).
          await refreshEntries([made.id]).catch(() => {});
          if (then) then(made);
          const binned = meetingBinPair("note", made.id);
          pushUndo("Started a meeting", binned.undo, binned.redo);
          //: From the "/" menu: the link is written where the person is, so they stay there.
          if (stay && !record) return toastAction("Meeting started and linked here.", "Open it", () => openMeetingSheet(made.id));
          //: Onto its page: the meeting is where the writing happens.
          await flashEntry(made.id);
          if (record) return meetingRecordInto(made.id, true);
          await openMeetingSheet(made.id, { fresh: true });
        };
        const recordButton = document.createElement("button");
        recordButton.type = "button";
        recordButton.className = "ghost small";
        recordButton.id = "meeting-new-record";
        recordButton.title = "Start the meeting and the recorder";
        recordButton.setAttribute("aria-description", "Start the meeting and open the recorder, writing into its Notes");
        setLabel(recordButton, "ph:microphone Start and open recorder");
        recordButton.addEventListener("click", () => make(true));
        create.addEventListener("click", () => make());
        drawStart();
        quickAddAttach(titleInput, "meeting", {
          after: titleInput.closest(".prop-row"),
          onSlots: (slots) => {
            if (slots?.date || slots?.time) {
              whenInput.value = `${slots.date || typedWhen.slice(0, 10)}T${slots.time || typedWhen.slice(11, 16)}`;
              chipWhen = true;
            } else if (chipWhen) {
              whenInput.value = typedWhen;
              chipWhen = false;
            }
            drawStart();
          },
        });
        for (const input of [titleInput, whenInput]) {
          input.addEventListener("keydown", (event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              make();
            }
          });
        }
        actions.append(cancel, recordButton, create);
        card.append(body, status, actions);
        requestAnimationFrame(() => titleInput.focus());
      },
    });
  }

  async function meetingRemind(entryId, item, button, redraw, when = "") {
    button.disabled = true;
    try {
      const made = await apiJson(`/entries/${entryId}/meeting/remind`, {
        method: "POST",
        body: JSON.stringify({ line: item.line, when, tz_offset_minutes: -new Date().getTimezoneOffset() }),
      });
      const due = parseServerTime(made.due_at) || new Date(made.due_at);
      const binned = meetingBinPair("reminder", made.id, redraw);
      pushUndo("Made a reminder from an action item", binned.undo, binned.redo);
      toastAction(`Reminder set for ${clockOptions.day(due, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", ...clockOptions() })}.`, "Show it",
        () => openThing("reminder", made.id));
      redraw();
    } catch (error) {
      button.disabled = false;
      //: The line says no time: ask for one, read by the same rules. One they cannot read is asked again with the
      //: typed words still in the box and why, not thrown away.
      if (error.status === 422) {
        const first = when || `tomorrow at ${presetDate.says()}`;
        const asked = await promptDialog(`When should “${item.text}” remind you?`, first, { confirmLabel: "Remind me", note: when ? error.message : "" });
        if (asked) return meetingRemind(entryId, item, button, redraw, asked);
        return;
      }
      toast(error.message || voiceLine("failed", "make that reminder"), true);
    }
  }

  //: **Summarise** (decision 3): the server keeps only the lines whose source
  //: words are in the note; this shows them with those words and adds them
  //: only when asked, after the person's own lines, with Undo.
  async function meetingSummarise(entryId, proposal, status, redraw) {
    status.classList.remove("error");
    setLabel(status, "ph:spin Reading your notes…");
    let result = null;
    try {
      result = await apiJson(`/entries/${entryId}/meeting/summarise`, { method: "POST" });
    } catch (error) {
      status.textContent = error.message || "Couldn't summarise this meeting.";
      status.classList.add("error");
      return;
    }
    const lines = [...result.lines.decisions, ...result.lines.actions];
    const dropped = result.dropped
      ? ` ${result.dropped === 1 ? "One line had" : `${result.dropped} lines had`} no source in your notes and ${result.dropped === 1 ? "was" : "were"} left out.`
      : "";
    //: With no model the rules read the notes (28.5 row 2), and the sheet
    //: says so in one line rather than going quiet.
    const how = result.note ? ` ${result.note}` : "";
    if (!lines.length) {
      status.textContent = `Nothing to add: no decision or action item was found in the notes.${dropped}${how}`;
      return;
    }
    status.textContent = result.note || "";
    proposal.replaceChildren();
    proposal.classList.remove("hidden");
    const head = document.createElement("p");
    head.className = "muted";
    head.textContent = `Found ${result.decisions.length} ${result.decisions.length === 1 ? "decision" : "decisions"} and ${result.actions.length} action ${result.actions.length === 1 ? "item" : "items"}, each with the words it came from.${dropped}`;
    const list = document.createElement("ul");
    list.className = "meeting-proposal-list";
    for (const item of [...result.decisions.map((d) => ({ ...d, kind: "Decision" })), ...result.actions.map((a) => ({ ...a, kind: "Action" }))]) {
      const li = document.createElement("li");
      const what = document.createElement("span");
      const named = item.owner && item.text.includes(`@${item.owner}`);
      const facts = [named ? "" : item.owner, item.due].filter(Boolean).join(", ");
      what.textContent = `${item.kind}: ${item.text}${facts ? ` (${facts})` : ""}`;
      const cite = document.createElement("q");
      cite.className = "muted meeting-cite";
      cite.textContent = item.quote;
      li.append(what, cite);
      list.appendChild(li);
    }
    const row = document.createElement("div");
    row.className = "row right";
    const discard = smallButton("Discard", "Leave the note as it is", () => {
      proposal.classList.add("hidden");
      proposal.replaceChildren();
    });
    const add = smallButton("ph:plus Add to the meeting", "Add these after your own lines under Decisions and Action items", async () => {
      add.disabled = true;
      try {
        const before = await apiJson(`/entries/${entryId}`);
        const send = (section, items) =>
          items.length
            ? apiJson(`/entries/${entryId}/meeting/append`, { method: "POST", body: JSON.stringify({ section, lines: items }) })
            : null;
        await send("Decisions", result.lines.decisions);
        await send("Action items", result.lines.actions);
        const undo = async () => {
          await apiJson(`/entries/${entryId}`, { method: "PUT", body: JSON.stringify({ content: before.content }) });
          await refreshEntries([entryId]);
        };
        const redo = async () => {
          await send("Decisions", result.lines.decisions);
          await send("Action items", result.lines.actions);
          await refreshEntries([entryId]);
        };
        pushUndo("Added the meeting summary", undo, redo);
        toastAction("Added to the meeting.", "Undo", async () => {
          await undo();
          redraw();
        });
        proposal.classList.add("hidden");
        proposal.replaceChildren();
        await refreshEntries([entryId]).catch(() => {});
        redraw();
      } catch (error) {
        add.disabled = false;
        toast(error.message || voiceLine("failed", "add that"), true);
      }
    }, false);
    add.classList.add("accent");
    row.append(discard, add);
    proposal.append(head, list, row);
  }

  //: **A recording saved** (media.js's Save as a meeting / Add to the meeting):
  //: under the Notes of the meeting it was opened from, after what is already
  //: there, or a new meeting in the one shape dated now with the transcript
  //: under Notes. The uncited summary this save used to prepend is gone: a
  //: line nobody can check against the transcript is not one to file under
  //: the person's name; the meeting page's Summarise cites every line.
  async function meetingSaveTranscript(content, title, target) {
    const status = $("meeting-status");
    const button = $("meeting-save");
    button.disabled = true;
    status.classList.remove("error");
    setLabel(status, "ph:spin Saving…");
    try {
      const saved = target !== null ? await meetingAppendUndoable(target, content) : await meetingCreateUndoable(content, title);
      await refreshEntries([saved.id]);
      meetingShowSaved(content, "Open the meeting", () => openMeetingSheet(saved.id), target !== null ? "Added under the meeting's Notes." : "Saved as a meeting. Summarise finds its decisions and action items.");
    } catch (error) {
      status.textContent = error.message;
      status.classList.add("error");
    } finally {
      button.disabled = false;
    }
  }

  //: Under the meeting's Notes, with Undo putting the note back as it was.
  async function meetingAppendUndoable(target, content) {
    const before = await apiJson(`/entries/${target}`);
    const append = () => apiJson(`/entries/${target}/meeting/append`, { method: "POST", body: JSON.stringify({ section: "Notes", lines: [content], transcript: true }) });
    const saved = await append();
    pushEntriesPutUndo("Added a transcript to the meeting", [{ id: target, before: { content: before.content }, after: { content: saved.content } }]);
    return saved;
  }

  //: A new meeting with the transcript under Notes, binned by Undo.
  async function meetingCreateUndoable(content, title) {
    const saved = await apiJson("/meetings", {
      method: "POST",
      body: JSON.stringify({ title: title || `Recording ${new Date().toLocaleDateString()}`, when: meetingNowValue(), notes: content }),
    });
    const binned = meetingBinPair("note", saved.id);
    pushUndo("Saved a recording as a meeting", binned.undo, binned.redo);
    //: The meeting is saved; only the recording's link to it can fail, and the person is told why.
    if (meetingTake.id) apiJson(`/recordings/${meetingTake.id}`, { method: "PATCH", body: JSON.stringify({ entry_id: saved.id }) }).catch((error) => toast(error.message, true));
    return saved;
  }

  //: The recorder, aimed at one meeting: its transcript goes under that
  //: meeting's Notes. `.meeting-into` hides the name field (the meeting has
  //: its name) and swaps the save's words (02-chat-graph.css).
  function meetingRecordInto(entryId, start = false) {
    openMeetingRecorder();
    $("meeting-overlay").dataset.target = String(entryId);
    $("meeting-overlay").classList.add("meeting-into");
    //: "Start and open recorder" starts it (L-ui-modernisation-342); the mic prompt, if any, follows the press.
    if (start && !meetingRecorder) toggleMeetingRecording();
  }

  //: Moved from media.js (boot) on 2026-10-06: the recorder is only reached
  //: through openMeetingRecorder, a stand-in in LAZY_ENTRY_POINTS.meetings.
  // --- meeting notes (§17) -------------------------------------------------------------
  //
  // What the backlog called its "highest-value single addition", built here: the quick
  // microphone button above is sized for a spoken note (server caps it at 25MB,
  // `routes_voice.py`'s own comment says "a spoken note, not a podcast"), a
  // meeting or a lecture needs a separate flow with its own recording cap, a
  // visible elapsed timer so a long recording doesn't feel stalled, and a
  // review step before the transcript becomes a note, the same "you're in
  // control before it's saved" shape the persona-peek and compression-summary
  // features already use elsewhere.
  //
  // **A recording is a meeting's, not a note of its own** (INBOX 644). Saved,
  // a transcript becomes a meeting note in the one shape (`POST /meetings`,
  // the transcript under Notes), or goes under Notes of the meeting it was
  // opened from (`openMeetingRecorder({ entryId })`, the meeting page's
  // Record into it). The action items and decisions are the meeting page's
  // (meetings.js): each item a reminder on demand, and Summarise, whose every
  // line carries the words it came from. The uncited summary this save used
  // to prepend is gone: a line nobody can check against the transcript is
  // not one to file under the person's name. faster-whisper is not installed
  // in the sandbox, so the transcription itself is untested past its request
  // shape (CLAUDE.md's standing caveat).

  let meetingRecorder = null;
  //: A recording in hand, live or paused (navigation.js asks before a reload or a close).
  function meetingRecordingLive() {
    return !!meetingRecorder && meetingRecorder.state !== "inactive";
  }
  let meetingStream = null;
  let meetingChunks = [];
  let meetingStartedAt = 0;

  //: **The recording in hand is an object** (WORLD_CLASS_PLAN 28.5 row 1,
  //: decision 2): made on the server before the first sound (`POST
  //: /recordings`), its audio appended as it arrives, finished on Stop with its
  //: length, the waveform the recorder drew and the markers pressed. So Record
  //: never refuses: with no Whisper add-on the audio is kept and the sheet says
  //: how long it is; transcription is offered only when `/voice/status` says
  //: the add-on is there. One object, not more top-level lets.
  const meetingTake = { id: null, queue: [], sending: null, failed: null, tries: 0, peaks: [], markers: [], ms: 0, bytes: 0, lostMs: 0 };

  //: How long the audio is, in ms: the clock stops while paused.
  function meetingElapsedMs() {
    const end = meetingRecorder?.state === "paused" ? meetingPausedAt : Date.now();
    return Math.max(0, end - meetingStartedAt);
  }

  function meetingClockText(ms) {
    const seconds = Math.max(0, Math.round(ms / 1000));
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = String(seconds % 60).padStart(2, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
  }

  //: What the status line says while a take is live: the state and what the
  //: server really holds, never a fixed claim (audit 1029 X3).
  function meetingStatusLine() {
    const b = meetingTake.bytes;
    const saved = b ? `${b < 1048576 ? Math.max(1, Math.round(b / 1024)) + " KB" : (b / 1048576).toFixed(1) + " MB"} saved so far.` : "Nothing saved yet.";
    if (meetingTake.failed) return `Not saving: ${meetingFailText()}. Retrying. ${saved}`;
    return meetingRecorder?.state === "paused" ? `Paused. ${saved} Resume to keep recording, or stop to transcribe.` : `Recording. ${saved}`;
  }

  const meetingFailText = () => meetingTake.failed?.message || "the notebook did not answer";

  function meetingElapsedText() {
    return meetingClockText(Date.now() - meetingStartedAt);
  }

  //: The container's own name for the sheet (decision 3: what the browser made, by its own name).
  function meetingContainerName(mime) {
    return (String(mime || "").split(";")[0].split("/")[1] || "audio").replace(/^x-/, "");
  }

  //: **The type is named before the start** (L-world-class-991): Firefox leaves
  //: `mimeType` empty until then and writes Ogg, so the object was made as webm
  //: and every slice was refused: the whole recording was lost.
  const MEETING_TYPES = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];
  function meetingNewRecorder(stream) {
    const mimeType = MEETING_TYPES.find((type) => MediaRecorder.isTypeSupported?.(type));
    return new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
  }

  async function meetingTakeBegin(recorder) {
    Object.assign(meetingTake, { id: null, queue: [], sending: null, failed: null, tries: 0, peaks: [], markers: [], ms: 0, bytes: 0, lostMs: 0 });
    const made = await apiJson("/recordings", {
      method: "POST",
      body: JSON.stringify({
        title: ($("meeting-title")?.value || "").trim() || `Recording ${whenText()}`,
        mime: recorder.mimeType || "audio/webm",
        entry_id: Number($("meeting-overlay").dataset.target) || null,
      }),
    });
    meetingTake.id = made.id;
  }

  //: A slice every 2 s: a crash loses at most that, not ten seconds (audit 1029 X3).
  const MEETING_CHUNK_MS = 2000;

  const MEETING_RETRY_MAX_MS = 15000;
  const MEETING_FINISH_TRIES = 3;

  //: One slice of audio onto the object, queued in order.
  function meetingTakeAppend(blob) {
    if (!meetingTake.id || !blob?.size) return;
    meetingTake.queue.push({ blob, ms: Math.round(meetingElapsedMs()) });
    meetingTakeFlush();
  }

  //: Sends the queued slices in order; a failed one stays at the head and is
  //: retried, said at once (audit 1030 Y1). `at` stops a landed retry doubling.
  function meetingTakeFlush(limit = Infinity) {
    return (meetingTake.sending ||= (async () => {
      const id = meetingTake.id;
      for (let tries = 0; meetingTake.queue.length && tries < limit; ) {
        const { blob, ms } = meetingTake.queue[0];
        const form = new FormData();
        form.append("file", blob, "chunk");
        form.append("duration_ms", String(ms));
        form.append("at", String(meetingTake.bytes));
        try {
          const saved = await (await api.upload(`/recordings/${id}/chunk`, form)).json();
          meetingTake.queue.shift();
          Object.assign(meetingTake, { bytes: saved.size_bytes || 0, failed: null, tries: 0 });
        } catch (error) {
          tries += 1;
          Object.assign(meetingTake, { failed: error, tries: meetingTake.tries + 1 });
          if (tries < limit) await new Promise((done) => setTimeout(done, Math.min(MEETING_RETRY_MAX_MS, 2000 * meetingTake.tries)));
        }
        if (meetingRecorder) meetingSay(meetingStatusLine(), Boolean(meetingTake.failed));
      }
    })().finally(() => (meetingTake.sending = null)));
  }

  //: The waveform kept with the object: the recorder's levels, the loudest of
  //: each of up to 400 buckets, 0 to 100.
  function meetingPeaksSummary(levels, size = 400) {
    if (levels.length <= size) return levels.map((v) => Math.round(v * 100));
    const out = [];
    const step = levels.length / size;
    for (let i = 0; i < size; i++) {
      const slice = levels.slice(Math.floor(i * step), Math.floor((i + 1) * step));
      out.push(Math.round(Math.max(0, ...slice) * 100));
    }
    return out;
  }

  //: Stop: a few more tries, then the take is kept as far as it got.
  async function meetingTakeFinish() {
    while (meetingTake.sending) await meetingTake.sending;
    if (meetingTake.queue.length) await meetingTakeFlush(MEETING_FINISH_TRIES);
    if (meetingTake.queue.length) {
      meetingTake.lostMs = Math.max(0, meetingTake.ms - Math.max(0, meetingTake.queue[0].ms - MEETING_CHUNK_MS));
      meetingTake.queue = [];
      if (!meetingTake.bytes) throw meetingTake.failed || new Error("Couldn't save the recording.");
    }
    return apiJson(`/recordings/${meetingTake.id}/finish`, {
      method: "POST",
      body: JSON.stringify({ duration_ms: meetingTake.ms, peaks: meetingPeaksSummary(meetingTake.peaks), markers: meetingTake.markers }),
    });
  }

  //: How many amplitude samples the waveform holds. About four seconds at the
  //: sample rate below, which is enough to see the shape of a sentence without
  //: the line becoming a texture.
  const MEETING_WAVE_POINTS = 140;
  //: Frames between samples. Every frame would fill the window in two seconds
  //: and spend a redraw on a difference nobody can see.
  const MEETING_WAVE_EVERY = 3;
  //: With reduced motion (V4): a level bar stepping four times a second at 60 fps.
  const MEETING_WAVE_STILL_EVERY = 15;

  //: Kept at module level so `closeMeetingRecorder` can stop a draw loop that
  //: `toggleMeetingRecording` started: the two are different user actions and
  //: neither can reach the other's locals.
  let stopMeetingWave = () => {};

  // The line that moves while you talk. See the note in index.html for why the
  // six-bar meter on the Record button was not enough: a recording with no
  // visible response to your voice is indistinguishable from a broken
  // microphone, and that is what was actually being reported.
  const blendOn = () => document.documentElement.dataset.design === "blend";

  //: The new design's meter: a round-ended bar for each moment, newest at the right, a dot where it was quiet.
  function meetingBars(canvas, paint, levels, colour) {
    const { width, height } = canvas;
    const bar = Math.max(2, Math.round((width / canvas.clientWidth) * 3)) || 2;
    const step = bar * 2;
    paint.clearRect(0, 0, width, height);
    paint.fillStyle = colour;
    for (let i = 0, x = width - bar; i < levels.length && x >= 0; i++, x -= step) {
      const tall = Math.max(bar, levels[levels.length - 1 - i] * height);
      paint.beginPath();
      paint.roundRect(x, (height - tall) / 2, bar, tall, bar / 2);
      paint.fill();
    }
  }

  function startMeetingWave(stream) {
    const canvas = document.getElementById("meeting-wave");
    if (!canvas) return () => {};
    let ctx;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch {
      return () => {}; // no Web Audio: the recording itself is unaffected
    }
    const analyser = ctx.createAnalyser();
    // 2048 in the *time* domain: this draws a level line, and a bigger window
    // gives a steadier RMS than the 256-bin frequency analyser the button meter
    // uses. Both can run at once, they are separate nodes on the same stream.
    analyser.fftSize = 2048;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const samples = new Uint8Array(analyser.fftSize);
    const levels = new Array(MEETING_WAVE_POINTS).fill(0);

    const paint = canvas.getContext("2d");
    canvas.classList.remove("hidden");
    // Size the backing store to the box it is actually drawn in, at the
    // device's own pixel density. The markup's 960×120 is a fallback for the
    // frame before layout; leaving it there stretches the line horizontally and
    // makes it soft on any HiDPI screen. Measured after `remove("hidden")`, 
    // a hidden element has no width to read.
    const box = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    if (box.width) {
      canvas.width = Math.round(box.width * ratio);
      canvas.height = Math.round(box.height * ratio);
    }
    let frame = null;
    let ticks = 0;
    let stopped = false;
    //: **Reduced motion is a still meter** (V4): no line scrolling past, one
    //: bar from the middle whose length is the level now.
    const still = reducedMotionWanted();
    canvas.dataset.mode = still ? "meter" : "line";
    const look = getComputedStyle(document.documentElement);
    const ink = () => (blendOn() ? look.getPropertyValue("--ink") : look.getPropertyValue("--accent")).trim() || "#4664f0";

    function drawStill(level) {
      const { width, height } = canvas;
      paint.clearRect(0, 0, width, height);
      const bar = Math.max(4, height * 0.18);
      const length = Math.max(bar, level * width);
      paint.fillStyle = ink();
      paint.globalAlpha = 0.18;
      paint.fillRect(0, (height - bar) / 2, width, bar);
      paint.globalAlpha = 1;
      paint.fillRect((width - length) / 2, (height - bar) / 2, length, bar);
    }

    function draw() {
      if (blendOn()) return meetingBars(canvas, paint, levels, ink());
      const { width, height } = canvas;
      const middle = height / 2;
      paint.clearRect(0, 0, width, height);
      // The accent, read from the live stylesheet rather than hard-coded, so
      // the line follows whatever theme is set, including a custom one.
      paint.strokeStyle = ink();
      paint.lineWidth = 2;
      paint.lineJoin = "round";
      paint.lineCap = "round";
      const step = width / (levels.length - 1);
      // Two mirrored strokes rather than one: a level line drawn only upward
      // reads as a graph, and the symmetrical pair reads as sound.
      for (const direction of [-1, 1]) {
        paint.beginPath();
        levels.forEach((level, i) => {
          const y = middle + direction * level * (middle - 4);
          if (i === 0) paint.moveTo(0, y);
          else paint.lineTo(i * step, y);
        });
        paint.stroke();
      }
    }

    function tick() {
      if (stopped) return;
      if (ticks % (still ? MEETING_WAVE_STILL_EVERY : MEETING_WAVE_EVERY) === 0) {
        analyser.getByteTimeDomainData(samples);
        // RMS around the 128 midpoint, the honest measure of loudness, and
        // steadier than a peak, which flickers on consonants.
        let sum = 0;
        for (let i = 0; i < samples.length; i++) {
          const value = (samples[i] - 128) / 128;
          sum += value * value;
        }
        const rms = Math.sqrt(sum / samples.length);
        // sqrt again for the same reason the bar meter gives: ordinary speech
        // sits low in the range and a linear map leaves it near the floor.
        const level = Math.min(1, Math.sqrt(rms) * 1.6);
        levels.push(level);
        levels.shift();
        //: Every level, not only the window drawn: the saved waveform (row 6),
        //: repeated while the meter is still, so the saved density matches.
        if (meetingRecorder?.state === "recording") {
          for (let i = 0; i < (still ? MEETING_WAVE_STILL_EVERY / MEETING_WAVE_EVERY : 1); i++) meetingTake.peaks.push(level);
        }
        canvas.dataset.level = level.toFixed(3);
        if (still) drawStill(level);
        else draw();
      }
      ticks++;
      frame = requestAnimationFrame(tick);
    }

    // Chrome creates an AudioContext suspended even inside a click handler, and
    // the analyser reads all-zero until it is running, the same trap the bar
    // meter documents. Start the loop after resume resolves.
    ctx.resume().then(tick, tick);

    return () => {
      stopped = true;
      if (frame) cancelAnimationFrame(frame);
      ctx.close().catch(() => {});
      canvas.classList.add("hidden");
      paint.clearRect(0, 0, canvas.width, canvas.height);
    };
  }

  function stopMeetingTimer() {
    secondTick.remove(meetingTick);
  }

  //: **One state at a time** (INBOX 708, "these panels feel badly designed and
  //: neglected"). The recorder was five things on screen at once whatever it was
  //: doing: a Record button that was sometimes Stop, a clock reading 0:00 before
  //: anything had started, a Pause that said Resume after the recording it
  //: belonged to had ended, and a transcript box twelve rem tall around one
  //: sentence. Now the card says which state it is in (`data-state`) and shows
  //: only what that state needs:
  //:   ready          Record (the one filled control)
  //:   recording      Stop (filled), Pause, the clock, the level line
  //:   paused         Stop (filled), Resume, the clock stopped
  //:   transcribing   a progress bar and how long the audio was
  //:   review         the transcript, sized to its words, and the save actions
  //:   saved          the recording kept with its length (no add-on, or no
  //:                  words heard), and Record for the next one
  function setMeetingState(state) {
    const held = $("meeting-card").contains(document.activeElement);
    $("meeting-card").dataset.state = state;
    const live = state === "recording" || state === "paused";
    $("meeting-stage").classList.toggle("hidden", state === "review" || state === "done");
    $("meeting-done")?.classList.toggle("hidden", state !== "done");
    $("meeting-controls").classList.toggle("hidden", !(live || state === "ready" || state === "saved"));
    $("meeting-pause").classList.toggle("hidden", !live);
    $("meeting-marker").classList.toggle("hidden", !live);
    $("meeting-timer").classList.toggle("hidden", !live);
    $("meeting-progress").classList.toggle("hidden", state !== "transcribing");
    //: The live words stay up while the full pass runs, then review replaces them (V5).
    $("meeting-live")?.classList.toggle("hidden", !(live || state === "transcribing") || !$("meeting-live").textContent);
    $("meeting-stop-transcribe")?.classList.toggle("hidden", state !== "transcribing");
    $("meeting-discard-take")?.classList.toggle("hidden", !live);
    $("meeting-captions")?.classList.toggle("hidden", live || state === "transcribing");
    const review = state === "review";
    $("meeting-transcript").classList.toggle("hidden", !review);
    $("meeting-save-row").classList.toggle("hidden", !review);
    stagePrimary("meeting-save", "meeting-done-open", state === "done");
    stagePrimary("meeting-record", "meeting-save", review);
    syncRecordingDock();
    //: A state can hide the control that was pressed (Stop hides the controls while the take saves): focus goes to
    //: the new state's own act, never the page body (L-world-class-935, WCAG 2.4.3).
    const now = document.activeElement;
    if (held && (now === document.body || !now?.getClientRects().length)) focusBackTo($(MEETING_FOCUS[state] || "meeting-record"), "#meeting-close");
  }
  const MEETING_FOCUS = { transcribing: "meeting-stop-transcribe", review: "meeting-save", done: "meeting-done-open" };

  //: **A recording outlives its dialog** (UI_MODERNISATION V1, INBOX 828):
  //: closed while recording, the dialog folds into this dock over every
  //: surface, with the clock, Pause and Stop, and Open to bring it back.
  function syncRecordingDock() {
    const dock = $("recording-dock");
    if (!dock) return;
    const state = $("meeting-card").dataset.state;
    const live = state === "recording" || state === "paused";
    const shown = live && $("meeting-overlay").classList.contains("hidden");
    //: Its place over every surface is the captions dock's rule (captions-lazy.css).
    if (shown) ensureModule("captions");
    dock.classList.toggle("hidden", !shown);
    dock.classList.toggle("is-paused", state === "paused");
    setLabel($("recording-dock-pause"), state === "paused" ? "ph:play Resume" : "ph:pause Pause");
    $("recording-dock-title").textContent = ($("meeting-title")?.value || "").trim() || "Recording";
  }

  //: The clock in the dialog and the dock, from one place.
  function meetingTick() {
    const text = meetingElapsedText();
    $("meeting-timer").textContent = text;
    if ($("recording-dock-time")) $("recording-dock-time").textContent = text;
  }

  // Resets the overlay to "ready to record", whether it's opening fresh or
  // coming back after a discard, the same state either way.
  function resetMeetingUI() {
    stopMeetingTimer();
    $("meeting-timer").textContent = "0:00";
    $("meeting-status").textContent = "";
    $("meeting-status").classList.remove("error");
    $("meeting-transcript").value = "";
    if (blendOn()) {
      $("meeting-title").placeholder = "Name this recording";
      $("meeting-status").after($("meeting-mic"));
    }
    if ($("meeting-live")) $("meeting-live").textContent = "";
    $("meeting-record").disabled = false;
    $("meeting-record").classList.remove("recording");
    setLabel($("meeting-record"), "ph:record Record");
    setLabel($("meeting-pause"), "ph:pause Pause");
    $("meeting-wave")?.classList.add("hidden");
    setMeetingState("ready");
  }

  //: The meeting a recording goes into, or null for a new one: set by the
  //: meeting page's Record into it (meetings.js `meetingRecordInto`), which
  //: also puts `.meeting-into` on the overlay (the name field goes, the save
  //: says where the words land). Every other way in is a new meeting.
  //: Held on the overlay (`data-target`), not a top-level `let` (the
  //: global-scope ratchet).

  async function openMeetingRecorder() {
    surfaceBuild("meeting");
    //: A recording folded into the dock is brought back, not reset.
    if (meetingRecorder) return showMeetingRecorder();
    nameMeetingMic();
    syncCaptionsDoors();
    overlayReturnFocus = document.activeElement;
    delete $("meeting-overlay").dataset.target;
    $("meeting-overlay").classList.remove("meeting-into", "voice-note");
    resetMeetingUI();
    $("meeting-overlay").classList.remove("hidden");
    meetingFocusFirstField();
  }

  //: First focus is the first field you can type in, never an action: Record
  //: focused meant a typed space started the microphone (audit 1029 X1).
  function meetingFocusFirstField() {
    const fields = $("meeting-overlay").querySelectorAll("input:not([type=hidden]), select, textarea");
    [...fields].find((el) => el.getClientRects().length)?.focus();
  }

  //: **Voice note** (WORLD_CLASS_PLAN 28.5 row 3; the owner: "meeting notes
  //: should be different ... from dictation"): a memo, not a meeting. The same
  //: recorder and the same kept object, its head saying Voice note, and its
  //: transcript, when the add-on makes one, saved as a plain note rather than
  //: a meeting. Dictation is the composer's mic, which types into the box.
  function openVoiceNote() {
    openMeetingRecorder();
    $("meeting-overlay").classList.add("voice-note");
  }

  function showMeetingRecorder() {
    $("meeting-overlay").classList.remove("hidden");
    syncRecordingDock();
    meetingFocusFirstField();
  }

  //: Closed while recording, the recording goes on in the dock (V1): a live
  //: microphone is never ownerless, because the dock says it is listening and
  //: stops it. Discard is the way to throw a take away
  //: (`discardMeetingTake`). Closed in any other state the dialog just goes;
  //: a transcription carries on in the background.
  function closeMeetingRecorder() {
    if (meetingRecorder && meetingRecorder.state !== "inactive") {
      $("meeting-overlay").classList.add("hidden");
      syncRecordingDock();
      overlayReturnFocus?.focus?.();
      overlayReturnFocus = null;
      return;
    }
    $("meeting-overlay").classList.add("hidden");
    overlayReturnFocus?.focus?.();
    overlayReturnFocus = null;
  }

  //: Discard while recording: what was sent goes to the bin, not nowhere.
  function discardMeetingTake() {
    if (meetingRecorder && meetingRecorder.state !== "inactive") {
      // A discard is not transcribed: the stop listener reads this (`onstop = null`
      // here removed nothing, the listener is an `addEventListener` one).
      meetingRecorder.discarded = true;
      meetingRecorder.stop();
    }
    meetingStream?.getTracks().forEach((t) => t.stop());
    stopMeetingWave();
    stopMeetingWave = () => {};
    meetingRecorder = null;
    meetingStream = null;
    stopMeetingTimer();
    resetMeetingUI();
    meetingSay("Discarded. The audio is in the bin.");
  }

  async function toggleMeetingRecording() {
    const button = $("meeting-record");
    if (meetingRecorder) {
      button.disabled = true; // one press, not a double-fire while it stops
      // The clock keeps the length of the audio: stopped while recording it is
      // up to a second stale, stopped while paused it is already right.
      if (meetingRecorder.state === "recording") $("meeting-timer").textContent = meetingElapsedText();
      meetingTake.ms = Math.round(meetingElapsedMs());
      // Asking for what it has heard before the stop makes the last chunk arrive
      // on every engine, paused or not (INBOX 708: Stop from Paused).
      if (meetingRecorder.state === "paused" || meetingRecorder.state === "recording") meetingRecorder.requestData();
      meetingRecorder.stop();
      return;
    }
    if (typeof MediaRecorder === "undefined") {
      meetingSay("This browser cannot record audio. Live captions still work.", true);
      return;
    }
    //: Asked now, used after Stop: transcription is offered only when the
    //: add-on is there, and its absence no longer stops a recording (row 1).
    if (voiceStatus === null) {
      voiceStatus = await apiJson("/voice/status").catch(() => ({ available: false }));
    }
    try {
      meetingStream = await navigator.mediaDevices.getUserMedia({ audio: micAudioConstraints() });
    } catch {
      meetingSay("Microphone access was blocked, allow it in your browser.", true);
      return;
    }
    const recorder = meetingNewRecorder(meetingStream);
    try {
      await meetingTakeBegin(recorder);
    } catch (error) {
      meetingStream.getTracks().forEach((t) => t.stop());
      meetingStream = null;
      meetingSay(error.message || "Couldn't start a recording.", true);
      return;
    }
    meetingChunks = [];
    meetingRecorder = recorder;
    recorder.addEventListener("dataavailable", (e) => {
      meetingChunks.push(e.data);
      if (!recorder.discarded) meetingTakeAppend(e.data);
    });
    recorder.addEventListener("stop", () => meetingRecordingStopped(recorder, button));
    //: A slice every 2 s, each appended to the object as it arrives (row 5):
    //: a tab killed at 2:00 keeps at least 1:58.
    recorder.start(MEETING_CHUNK_MS);
    meetingRecordingStarted(button);
  }

  function meetingSay(text, error = false) {
    $("meeting-status").textContent = text;
    $("meeting-status").classList.toggle("error", error);
  }

  function meetingRecordingStarted(button) {
    meetingStartedAt = Date.now();
    $("meeting-timer").textContent = meetingElapsedText();
    secondTick.add(meetingTick);
    button.classList.add("recording");
    setLabel(button, "ph:stop Stop");
    // Appended after setLabel, not before: setLabel's replaceChildren() wipes
    // every child on the button, and the bar meter startMicLevelMeter() builds
    // is one: appending it earlier just got it discarded a line later.
    const stopLevel = startMicLevelMeter(meetingStream, button);
    const stopWave = startMeetingWave(meetingStream);
    stopMeetingWave = () => {
      stopLevel();
      stopWave();
    };
    setMeetingState("recording");
    meetingSay(meetingStatusLine());
    meetingLiveWordsStart();
  }

  // --- live words while recording (UI_MODERNISATION V5) ------------------------
  //
  // The captions pipeline (captions.js) borrows the recorder's stream and
  // paints its last lines here as they are spoken; nothing is saved from it.
  // The full pass after Stop replaces them in review. Without the captions
  // helper the line says where to get it, once, muted.

  const meetingLive = { on: false };

  function meetingLiveWords(lines, running) {
    const box = $("meeting-live");
    box.classList.remove("muted");
    box.textContent = [...lines.slice(-2), running].filter(Boolean).join(" ") || "Listening…";
  }

  async function meetingLiveWordsStart() {
    const box = $("meeting-live");
    box.textContent = "";
    box.classList.remove("hidden");
    if (!(await ensureModule("captions")) || !meetingStream) return;
    const ok = await startLiveCaptions({ stream: meetingStream, into: meetingLiveWords, save: false, quiet: true });
    if (ok === true) {
      meetingLive.on = true;
      if (!meetingRecorder) meetingLiveWordsStop();
      return;
    }
    box.classList.add("muted");
    box.textContent = `Live words while recording: ${ok}`;
  }

  function meetingLiveWordsStop() {
    if (!meetingLive.on) return;
    meetingLive.on = false;
    stopRecorderWords();
  }

  //: Stop: the object is finished first, so the audio is kept whatever the
  //: transcription does; then the add-on transcribes it, or the sheet says
  //: how long the kept recording is.
  async function meetingRecordingStopped(recorder, button) {
    if (meetingLive.on) {
      meetingLive.on = false;
      stopRecorderWords();
    }
    meetingStream?.getTracks().forEach((t) => t.stop());
    stopMeetingWave();
    stopMeetingWave = () => {};
    meetingStream = null;
    meetingRecorder = null;
    stopMeetingTimer();
    if (recorder.discarded) return meetingTakeDiscard();
    button.classList.remove("recording");
    setLabel(button, "ph:record Record");
    setLabel($("meeting-pause"), "ph:pause Pause");
    button.disabled = false;
    setMeetingState("transcribing");
    meetingSay("Saving the recording…");
    let saved = null;
    try {
      saved = await meetingTakeFinish();
    } catch (error) {
      setMeetingState("ready");
      meetingSay(error.message || "Couldn't save the recording.", true);
      return;
    }
    //: Info, not a fault: the loss was retried, is named, and the rest is kept.
    if (meetingTake.lostMs) toast(`The last ${meetingClockText(meetingTake.lostMs)} could not be saved (${meetingFailText()}). The rest is kept.`, "info");
    saved = await meetingEnhanceTake(saved);
    const length = meetingClockText(saved.duration_ms);
    const away = $("meeting-overlay").classList.contains("hidden");
    pushBinPairUndo(`Recorded ${length}`, `/recordings/${saved.id}`, `/recordings/${saved.id}/restore`, true, () => (typeof loadLibrary === "function" ? loadLibrary() : null));
    if (!voiceStatus?.available) {
      setMeetingState("saved");
      meetingSay(`Saved a ${length} recording (${meetingContainerName(saved.mime)}). Transcribing it needs the Voice notes package, in Settings, Packages.`);
      //: Stopped from the dock: the dialog is not on screen to say so.
      if (away) toastAction(`Saved “${saved.title || "Recording"}”, ${length}.`, "Open it", () => kit.openRecordings(saved.id));
      return;
    }
    return meetingTranscribeTake(saved, length);
  }

  //: **Transcribed in the background** (V1): the run is the server's, so
  //: closing this dialog never stops it. While it is open the bar shows how far
  //: it is and Stop ends it; done with the dialog still on this take, the
  //: transcript comes back here to review; otherwise a notification says so.
  async function meetingTranscribeTake(saved, length) {
    meetingSay(`Saved a ${length} recording. Transcribing it in the background: close this if you like, you will be told when it is done.`);
    const progress = $("meeting-progress");
    progress.removeAttribute("value");
    try {
      await kit.startRecordingTranscription(saved, {
        progress: (run) => {
          if (meetingTake.id !== saved.id || run.progress == null) return;
          progress.max = 1;
          progress.value = run.progress;
          meetingSay(`Transcribing ${length}: ${Math.round(run.progress * 100)}%. Close this if you like; you will be told when it is done.`);
        },
        here: () => meetingTake.id === saved.id && !$("meeting-overlay").classList.contains("hidden") && $("meeting-card").dataset.state === "transcribing",
        done: async (run) => {
          const body = await apiJson(`/recordings/${saved.id}/transcript`).catch(() => null);
          if (!body) {
            setMeetingState("saved");
            return meetingSay(`Transcribed, but the text couldn't be read just now. It is kept with the ${length} of audio in Recordings.`, true);
          }
          const text = (body.lines || body.segments.map((seg) => seg.text).join(" ")).trim(); //: timed lines, so the note keeps when each thing was said (L578)
          if (!text) {
            setMeetingState("saved");
            return meetingSay(`Nothing was heard in that recording. The ${length} of audio is kept in Recordings.`);
          }
          meetingSay(`Transcript of ${length}. Read it, trim it, then save. The audio is kept in Recordings.`);
          $("meeting-transcript").value = text;
          setMeetingState("review");
          autoGrow($("meeting-transcript"));
          $("meeting-transcript").focus();
        },
        ended: (run) => {
          if (meetingTake.id !== saved.id) return;
          setMeetingState("saved");
          if (run.state === "failed") meetingSay(`Saved a ${length} recording, but it couldn't be transcribed: ${run.error}`, true);
          else meetingSay(`Stopped transcribing. The ${length} of audio is kept in Recordings; Transcribe in its menu starts again.`);
        },
      });
    } catch (error) {
      setMeetingState("saved");
      meetingSay(`Saved a ${length} recording, but it couldn't be transcribed: ${error.message}`, true);
    }
  }

  // --- enhancement on save (UI_MODERNISATION V3, INBOX 828) -------------------
  //
  // The kept audio, cleaned in the page: a 80 Hz high-pass for rumble and
  // handling noise, then one gain that brings speech to about -20 dBFS RMS,
  // never past -1 dBFS peak nor by more than 20 dB. Written as 16 kHz mono
  // wav (what Whisper reads, and the one container a page can write) to a new
  // object pointing at the original, which is binned when the transcript is
  // saved and kept otherwise. Takes over ENHANCE_MAX_MS are left as recorded:
  // decoding an hour in the page would hold about 700 MB.

  const ENHANCE_RATE = 16000;
  const ENHANCE_TARGET_RMS = 0.1;
  const ENHANCE_PEAK = 0.89;
  const ENHANCE_MAX_GAIN = 10;
  const ENHANCE_MAX_MS = 30 * 60 * 1000;

  //: The gain for one channel of samples: the RMS of the frames above a
  //: -50 dBFS gate (so silence does not pull speech up too far), bounded.
  function enhanceGain(data) {
    const frame = 1600;
    let sum = 0;
    let count = 0;
    let peak = 0;
    for (let at = 0; at < data.length; at += frame) {
      let local = 0;
      const end = Math.min(data.length, at + frame);
      for (let i = at; i < end; i++) {
        local += data[i] * data[i];
        peak = Math.max(peak, Math.abs(data[i]));
      }
      if (Math.sqrt(local / (end - at)) > 0.003) {
        sum += local;
        count += end - at;
      }
    }
    if (!count || !peak) return 1;
    const rms = Math.sqrt(sum / count);
    return Math.min(ENHANCE_TARGET_RMS / rms, ENHANCE_PEAK / peak, ENHANCE_MAX_GAIN);
  }

  async function enhanceRecording(rec) {
    const buffer = await (await api(`/media/recordings/${rec.id}`)).arrayBuffer();
    const probe = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, 1, 44100);
    const decoded = await probe.decodeAudioData(buffer);
    const offline = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, Math.ceil(decoded.duration * ENHANCE_RATE), ENHANCE_RATE);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    const filter = offline.createBiquadFilter();
    filter.type = "highpass";
    filter.frequency.value = 80;
    filter.Q.value = Math.SQRT1_2;
    source.connect(filter);
    filter.connect(offline.destination);
    source.start();
    const rendered = await offline.startRendering();
    const data = rendered.getChannelData(0);
    const gain = enhanceGain(data);
    for (let i = 0; i < data.length; i++) data[i] *= gain;
    const wav = kit.recordingWav(rendered, 0, rendered.duration);
    const made = await apiJson("/recordings", {
      method: "POST",
      body: JSON.stringify({ title: rec.title, mime: "audio/wav", source_id: rec.id, entry_id: rec.entry_id, derived: "enhanced" }),
    });
    const form = new FormData();
    form.append("file", wav, "enhanced.wav");
    form.append("duration_ms", String(rec.duration_ms));
    await api.upload(`/recordings/${made.id}/chunk`, form);
    const done = await apiJson(`/recordings/${made.id}/finish`, {
      method: "POST",
      body: JSON.stringify({ duration_ms: rec.duration_ms, peaks: rec.peaks, markers: rec.marks || rec.markers }),
    });
    done.enhanceGain = gain;
    return done;
  }

  //: After Stop: the cleaned copy becomes the take and the original goes to the bin the moment it does
  //: (L-world-class-940: one take is one row). It was held until a transcript was saved, so every take
  //: without the Voice notes add-on, or whose dialog closed unsaved, was listed twice. Any failure keeps the
  //: recording as it was made and says so in the status line.
  async function meetingEnhanceTake(saved) {
    if (!prefs.bool("micEnhance", true) || !saved.duration_ms || saved.duration_ms > ENHANCE_MAX_MS) return saved;
    meetingSay("Enhancing the audio…");
    let clean;
    try {
      clean = await enhanceRecording(saved);
    } catch {
      meetingSay("Couldn't enhance the audio; it is kept as recorded.");
      return saved;
    }
    meetingTake.id = clean.id;
    await apiJson(`/recordings/${saved.id}`, { method: "DELETE", silent: true }).catch((e) => console.warn("The original take was not binned:", e.message));
    return clean;
  }

  // --- after saving (UI_MODERNISATION V7) --------------------------------------
  //
  // A save no longer drops the dialog on whatever was behind it: it shows what
  // was kept, the transcript's first lines, with Open and Record another.

  const MEETING_DONE_LINES = 3;

  function meetingShowSaved(text, label, open, said = "Saved. The audio is kept in Recordings.") {
    const lines = String(text).split(/\n+|(?<=[.?])\s+/).map((line) => line.trim()).filter(Boolean);
    const shown = lines.slice(0, MEETING_DONE_LINES).join(" ");
    $("meeting-done-lines").textContent = lines.length > MEETING_DONE_LINES ? `${shown} …` : shown;
    setLabel($("meeting-done-open"), `ph:arrow-square-out ${label}`);
    $("meeting-done").openSaved = open;
    setMeetingState("done");
    meetingSay(said);
    $("meeting-done-open").focus();
  }

  //: The dialog's Stop while transcribing.
  async function stopMeetingTranscription() {
    if (meetingTake.id) await kit.stopRecordingTranscription(meetingTake.id);
  }

  //: Closed while recording: what was sent goes to the bin, not nowhere, so
  //: the close is undoable (the bin takes deletes).
  async function meetingTakeDiscard() {
    const id = meetingTake.id;
    if (!id) return;
    //: An empty take is removed by its finish; nothing is left to bin.
    try {
      await meetingTakeFinish();
    } catch (error) {
      toast(voiceLine("failed", "finish the discarded recording", `${error.message || "the request failed"}. It is still in Library, Recordings.`), true);
      return;
    }
    await meetingTakeBin(id);
  }

  //: The bin's half, apart so a failure is said and can be tried again (audit
  //: 1031 Z12: a failed delete closed the dialog and left the recording in the
  //: Library with no word). The dialog is gone by now, so the way back is the
  //: toast's own action.
  async function meetingTakeBin(id) {
    try {
      await apiJson(`/recordings/${id}`, { method: "DELETE" });
    } catch (error) {
      toastAction(voiceLine("failed", "discard the recording", `${error.message || "the request failed"}. It is still in Library, Recordings.`), "Try again", () => meetingTakeBin(id), { sticky: true });
      return;
    }
    pushBinPairUndo("Discarded a recording", `/recordings/${id}`, `/recordings/${id}/restore`, false, () => (typeof loadLibrary === "function" ? loadLibrary() : null));
  }

  // Pause and resume, which a MediaRecorder supports directly, the chunks
  // simply stop arriving and the recording continues where it left off. Asked
  // for as part of "expanded as a proper feature with more capabilities", and
  // it is the one a real meeting needs: someone leaves the room, a side
  // conversation starts, and the alternative today is stopping and starting a
  // second recording that transcribes as a separate transcript.
  //
  // The elapsed timer is corrected on resume rather than left running: it is
  // showing how long the *recording* is, and a paused stretch is not in it.
  let meetingPausedAt = 0;

  function toggleMeetingPause() {
    if (!meetingRecorder) return;
    const button = $("meeting-pause");
    if (meetingRecorder.state === "recording") {
      meetingRecorder.pause();
      //: The audio since the last slice is sent now, not lost if the tab dies while paused.
      meetingRecorder.requestData();
      if (meetingLive.on) holdLiveCaptions(true);
      meetingPausedAt = Date.now();
      stopMeetingTimer();
      setLabel(button, "ph:play Resume");
      setMeetingState("paused");
      meetingSay(meetingStatusLine());
    } else if (meetingRecorder.state === "paused") {
      meetingRecorder.resume();
      if (meetingLive.on) holdLiveCaptions(false);
      // Push the start forward by however long the pause lasted, so the timer
      // keeps reading as the length of the audio rather than of the sitting.
      meetingStartedAt += Date.now() - meetingPausedAt;
      secondTick.add(meetingTick);
      setLabel(button, "ph:pause Pause");
      setMeetingState("recording");
      meetingSay(meetingStatusLine());
    }
  }

  // An hour of transcript is not a note. In the Notes list it is one enormous
  // card nobody can scroll past; as a document it is something you can open,
  // edit, extract notes from and export, which is what the rest of this app
  // already does well with long text.
  async function saveMeetingDocument() {
    const content = $("meeting-transcript").value.trim();
    if (!content) return;
    const status = $("meeting-status");
    const button = $("meeting-save-doc");
    button.disabled = true;
    status.classList.remove("error");
    setLabel(status, "ph:spin Saving…");
    try {
      const title =
        ($("meeting-title")?.value || "").trim() ||
        `Recording: ${whenText()}`;
      const document_ = await apiJson("/documents", {
        method: "POST",
        body: JSON.stringify({ title, content }),
      });
      const binned = meetingBinPair("document", document_.id);
      pushUndo("Saved a transcript as a document", binned.undo, binned.redo);
      meetingShowSaved(content, "Open the document", () => {
        switchTab("documents");
        openDocument(document_.id);
      }, `Saved “${title}” to your documents.`);
    } catch (error) {
      status.textContent = error.message || "Couldn't save that document.";
      status.classList.add("error");
    } finally {
      button.disabled = false;
    }
  }

  //: The save itself is meetings.js's (`meetingSaveTranscript`, the lazy
  //: bundle the meeting page is in): a new meeting in the one shape, or the
  //: transcript under the Notes of the meeting it was opened from. The title,
  //: when one was typed, names the meeting (every list shows a note's first
  //: line as its name; without one a recording was named by its first word).
  async function saveMeetingNote() {
    const content = $("meeting-transcript").value.trim();
    if (content && $("meeting-overlay").classList.contains("voice-note")) return saveVoiceNoteText(content, ($("meeting-title")?.value || "").trim());
    if (content && (await ensureModule("meetings"))) await meetingSaveTranscript(content, ($("meeting-title")?.value || "").trim(), Number($("meeting-overlay").dataset.target) || null);
  }

  //: **Recording recovered** (row 5): a tab closed or killed mid-recording left
  //: every 10-second slice it sent; the server finished those recordings at
  //: this start (`POST /recordings/recover`) and this says so once, with the
  //: length kept. Called from `startApp` only when there is something to say,
  //: so the lazy bundle is fetched only then.
  function noteRecoveredRecordings(rows) {
    for (const row of rows || []) {
      toastAction(`Recording recovered: “${row.title || "Recording"}”, ${meetingClockText(row.duration_ms)} kept.`, "Open it", () => kit.openRecordings(row.id));
    }
  }

  //: A voice note's transcript as a plain note, its title on the first line.
  async function saveVoiceNoteText(text, title) {
    const button = $("meeting-save");
    button.disabled = true;
    try {
      const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: title ? `${title}\n\n${text}` : text, defer_filing: true }) });
      const binned = meetingBinPair("note", made.id);
      pushUndo("Saved a voice note", binned.undo, binned.redo);
      await refreshEntries([made.id]).catch(() => {});
      meetingShowSaved(text, "Open the note", () => flashEntry(made.id));
    } catch (error) {
      meetingSay(error.message || "Couldn't save that voice note.", true);
    } finally {
      button.disabled = false;
    }
  }

  //: **A marker while recording** (row 6): the button or M, a moment in the
  //: object (`markers`, milliseconds into the audio).
  function addMeetingMarker() {
    if (!meetingRecorder || meetingRecorder.state === "inactive") return;
    const at = Math.round(meetingElapsedMs());
    meetingTake.markers.push(at);
    meetingSay(`Marker ${meetingTake.markers.length} at ${meetingClockText(at)}.`);
  }

  //: The Recordings shelf's Record and search: the shelf is drawn by this
  //: bundle, so it is in before either can be pressed (and app.js's boot
  //: budget carries no stand-in for them).
  SURFACES.wire("recordings-record", "click", () => openVoiceNote());

  //: **Live captions from where a person looks for them** (V6): the voice
  //: note's Live captions and the Recordings bar's Captions. The dialog makes
  //: way for the floating bar; a recording in hand already writes its words.
  //: **A door that can only explain itself is not drawn** (audit 1031 Z14): with
  //: no caption engine installed, Live captions and Captions would open a toast.
  //: Asked fresh at each opening (installing the helper in Settings, Packages
  //: needs no reload); an unknown answer keeps the doors, as before. The reason
  //: is in the Guide's Live captions topic and each help popover.
  async function syncCaptionsDoors() {
    const status = await apiJson("/voice/status", { silent: true }).catch(() => null);
    const off = status?.captions?.available === false;
    for (const id of ["meeting-captions", "recordings-captions"]) $(id)?.classList.toggle("captions-off", off);
  }

  function openLiveCaptionsFrom() {
    if (meetingRecorder) return toast("This recording already writes its words in the dialog as you speak.", "info");
    if (!$("meeting-overlay").classList.contains("hidden")) closeMeetingRecorder();
    ensureModule("captions").then((ok) => ok && startLiveCaptions());
  }
  SURFACES.wire("meeting-captions", "click", openLiveCaptionsFrom);
  SURFACES.wire("meeting-done-open", "click", () => {
    const open = $("meeting-done").openSaved;
    closeMeetingRecorder();
    open?.();
  });
  SURFACES.wire("meeting-done-again", "click", () => {
    resetMeetingUI();
    $("meeting-record").focus();
  });
  SURFACES.wire("recordings-captions", "click", openLiveCaptionsFrom);
  SURFACES.wire("meeting-copy", "click", (event) =>
    copyToClipboard($("meeting-transcript").value, event.currentTarget)
  );
  $("meeting-transcript").addEventListener("input", () => autoGrow($("meeting-transcript")));
  let recordingsSearchTimer = 0;
  SURFACES.wire("recordings-search", "input", () => {
    clearTimeout(recordingsSearchTimer);
    recordingsSearchTimer = setTimeout(kit.renderRecordings, 200);
  });
  SURFACES.wire("meeting-save-doc", "click", saveMeetingDocument);
  SURFACES.wire("meeting-pause", "click", toggleMeetingPause);

  //: Wired when this bundle loads: the Marker button shows only while
  //: recording, which only this bundle starts. M anywhere in the recorder but
  //: its name field is the same; stopped here, because M is also the first key
  //: of the app's chords (m then s), and while recording it is the marker.
  SURFACES.wire("meeting-marker", "click", addMeetingMarker);
  SURFACES.wire("meeting-discard-take", "click", discardMeetingTake);
  SURFACES.wire("meeting-stop-transcribe", "click", stopMeetingTranscription);
  //: The dock (V1) is in the page from boot but shows only once this bundle
  //: has started a recording, so its handlers are this bundle's.
  SURFACES.wire("recording-dock-open", "click", showMeetingRecorder);
  SURFACES.wire("recording-dock-pause", "click", () => {
    toggleMeetingPause();
    syncRecordingDock();
  });
  SURFACES.wire("recording-dock-stop", "click", () => toggleMeetingRecording());
  SURFACES.wire("meeting-overlay", "keydown", (event) => {
    if (event.key.toLowerCase() !== "m" || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target.closest("input, textarea") || $("meeting-marker").classList.contains("hidden")) return;
    event.preventDefault();
    event.stopPropagation();
    addMeetingMarker();
  });

  //: The recorder overlay's buttons (§17), wired here since the overlay opens
  //: only once this file is in (they were in settings-wiring.js, at boot, until
  //: the boot scripts' gzip ratchet needed the bytes).
  $("meeting-close").addEventListener("click", closeMeetingRecorder);
  wireBackdropClose($("meeting-overlay"), () => closeMeetingRecorder());
  $("meeting-record").addEventListener("click", toggleMeetingRecording);
  $("meeting-save").addEventListener("click", saveMeetingNote);
  $("meeting-discard").addEventListener("click", resetMeetingUI);

  // --- the microphone, chosen and tested (UI_MODERNISATION V2, INBOX 828) -------
  //
  // One set of controls, drawn into the recorder's Microphone fold and into
  // Settings, General, Microphone: which input, the browser's noise
  // suppression, echo cancellation and automatic gain (each a switch, on by
  // default, kept on this computer and read by `micAudioConstraints`), a live
  // level and a three-second test that plays back what it heard. A device
  // list carries names only once the browser has been allowed the microphone,
  // so the test also fills them in.

  const MIC_SWITCHES = [
    ["micNoise", "Noise suppression", "Quietens steady background noise: fans, hum, traffic"],
    ["micEcho", "Echo cancellation", "Removes the speakers' sound coming back into the microphone"],
    ["micGain", "Automatic gain", "Evens out loud and quiet speech"],
    ["micEnhance", "Enhance on save", "Cuts rumble and evens the loudness; the original goes to the bin"],
    //: Off unless chosen, because it stores speech: the fourth element is the default (libr-1011 row 1226).
    ["captionsKeepAudio", "Keep the audio of live captions", "Stop saves a recording beside the note; off keeps only the note", false],
  ];
  const MIC_TEST_MS = 3000;

  function micControlsInto(host) {
    host.replaceChildren();
    host.classList.add("mic-controls");
    const tag = host.id || Math.random().toString(36).slice(2, 7);
    const id = `mic-device-${tag}`;
    const select = document.createElement("select");
    select.id = id;
    select.className = "mic-device";
    select.setAttribute("aria-label", "Microphone");
    select.addEventListener("change", () => {
      prefs.set("micDevice", select.value);
      syncMicSelects(select);
    });
    const deviceRow = document.createElement("div");
    deviceRow.className = "setting-row";
    const label = document.createElement("label");
    label.htmlFor = id;
    label.textContent = "Microphone";
    const labelBox = document.createElement("div");
    labelBox.className = "setting-label";
    const name = document.createElement("span");
    name.append(label);
    labelBox.append(name);
    select.classList.add("setting-control");
    deviceRow.append(labelBox, select);
    host.appendChild(deviceRow);
    for (const [key, name, hint, fallback = true] of MIC_SWITCHES) {
      const row = document.createElement("label");
      row.className = "setting-check";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.dataset.micPref = key;
      //: An id of its own, per host: found again as itself, not as the n-th checkbox (L-general-74).
      box.id = `mic-${tag}-${key}`;
      box.checked = prefs.bool(key, fallback);
      box.addEventListener("change", () => {
        prefs.set(key, box.checked ? "1" : "0");
        document.querySelectorAll(`input[data-mic-pref="${key}"]`).forEach((other) => (other.checked = box.checked));
      });
      const words = document.createElement("span");
      //: Said under the name, not in a title: a tooltip is nothing on a touch screen.
      const line = document.createElement("small");
      line.className = "muted";
      line.textContent = hint;
      words.append(name, line);
      row.append(box, words);
      host.appendChild(row);
    }
    const test = document.createElement("div");
    test.className = "mic-test";
    const level = document.createElement("div");
    level.className = "mic-level";
    level.setAttribute("role", "meter");
    level.setAttribute("aria-label", "Microphone level");
    level.setAttribute("aria-valuemin", "0");
    level.setAttribute("aria-valuemax", "100");
    level.setAttribute("aria-valuenow", "0");
    const fill = document.createElement("span");
    fill.className = "mic-level-fill";
    level.appendChild(fill);
    const status = document.createElement("p");
    status.className = "muted mic-test-status";
    status.setAttribute("role", "status");
    status.textContent = "Test records three seconds and plays them back.";
    const button = smallButton("ph:microphone Test", "Record three seconds with these settings and play them back", () => testMicrophone(level, status, button));
    button.classList.add("mic-test-button");
    test.append(button, level);
    host.append(test, status);
    enhanceSelect(select);
    fillMicDevices(select);
  }

  async function fillMicDevices(select) {
    const chosen = prefs.get("micDevice", "");
    const all = (await navigator.mediaDevices?.enumerateDevices?.().catch(() => [])) || [];
    const inputs = all.filter((d) => d.kind === "audioinput" && d.deviceId !== "default" && d.deviceId !== "communications");
    const options = [new Option("The system default", "", !chosen, !chosen)];
    inputs.forEach((d, i) => options.push(new Option(d.label || `Microphone ${i + 1}`, d.deviceId, false, d.deviceId === chosen)));
    //: Remembered but not plugged in now: kept, said so, still chosen.
    if (chosen && !inputs.some((d) => d.deviceId === chosen)) options.push(new Option("The last microphone chosen (not connected)", chosen, true, true));
    select.replaceChildren(...options);
  }

  //: Every other copy of the controls follows a change made in one.
  function syncMicSelects(from) {
    document.querySelectorAll("select.mic-device").forEach((other) => {
      if (other === from) return;
      other.value = from.value;
    });
  }

  //: Three seconds through the chosen settings: the level moves while it
  //: listens, then it plays back. Names the device it used.
  async function testMicrophone(level, status, button) {
    if (typeof MediaRecorder === "undefined") {
      status.textContent = "This browser cannot record audio.";
      return;
    }
    let stream = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: micAudioConstraints() });
    } catch {
      status.textContent = "Microphone access was blocked. Allow it in your browser.";
      return;
    }
    button.disabled = true;
    const used = stream.getAudioTracks()[0]?.label || "the microphone";
    document.querySelectorAll("select.mic-device").forEach(fillMicDevices);
    const stopLevel = micLevelInto(stream, level);
    const chunks = [];
    const recorder = new MediaRecorder(stream);
    recorder.addEventListener("dataavailable", (e) => e.data.size && chunks.push(e.data));
    const stopped = new Promise((resolve) => recorder.addEventListener("stop", resolve, { once: true }));
    recorder.start();
    status.textContent = `Listening on ${used}: say something…`;
    await new Promise((r) => setTimeout(r, MIC_TEST_MS));
    recorder.stop();
    await stopped;
    stopLevel();
    stream.getTracks().forEach((t) => t.stop());
    const peak = Number(level.dataset.peak || 0);
    const audio = document.createElement("audio");
    audio.src = URL.createObjectURL(new Blob(chunks, { type: recorder.mimeType }));
    status.textContent = peak < 4 ? `Heard almost nothing on ${used}. Check it is not muted, or choose another microphone.` : `Playing back what ${used} heard.`;
    audio.addEventListener("ended", () => {
      URL.revokeObjectURL(audio.src);
      button.disabled = false;
      if (peak >= 4) status.textContent = `${used} works. Its loudest moment reached ${peak}%.`;
    });
    audio.play().catch(() => (button.disabled = false));
  }

  //: The live level as a bar (the evidence track's recipe: a track and a fill
  //: whose width is set): RMS, square-rooted as the recorder's line is so
  //: ordinary speech sits mid-bar. With reduced motion it steps four times a
  //: second rather than every frame.
  function micLevelInto(stream, level) {
    let ctx = null;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch {
      return () => {};
    }
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const samples = new Uint8Array(analyser.fftSize);
    const fill = level.querySelector(".mic-level-fill");
    const still = reducedMotionWanted();
    level.dataset.peak = "0";
    let stopped = false;
    let last = 0;
    const tick = (now) => {
      if (stopped) return;
      if (!still || now - last > 250) {
        last = now;
        analyser.getByteTimeDomainData(samples);
        let sum = 0;
        for (const v of samples) sum += ((v - 128) / 128) ** 2;
        const pct = Math.round(Math.min(1, Math.sqrt(Math.sqrt(sum / samples.length)) * 1.6) * 100);
        fill.style.width = `${pct}%`;
        level.setAttribute("aria-valuenow", String(pct));
        level.dataset.peak = String(Math.max(pct, Number(level.dataset.peak)));
      }
      requestAnimationFrame(tick);
    };
    ctx.resume().then(() => requestAnimationFrame(tick), () => requestAnimationFrame(tick));
    return () => {
      stopped = true;
      fill.style.width = "0%";
      level.setAttribute("aria-valuenow", "0");
      ctx.close().catch(() => {});
    };
  }

  //: The recorder's Microphone fold, drawn when first opened; its summary
  //: names the input in use, so a wrong microphone is seen before recording.
  async function nameMeetingMic() {
    const chosen = prefs.get("micDevice", "");
    let name = "the system default";
    if (chosen) {
      const all = (await navigator.mediaDevices?.enumerateDevices?.().catch(() => [])) || [];
      name = all.find((d) => d.deviceId === chosen)?.label || "the one chosen";
    }
    if ($("meeting-mic-name")) $("meeting-mic-name").textContent = `Microphone: ${name}`;
  }

  SURFACES.wire("meeting-mic", "toggle", () => {
    const host = $("meeting-mic-controls");
    if ($("meeting-mic").open && !host.childElementCount) micControlsInto(host);
  });
  SURFACES.wire("meeting-mic", "change", (event) => {
    if (event.target.matches("select.mic-device")) nameMeetingMic();
  });

  // --- a note names a recording (L579) -----------------------------------------
  //
  // `![[Sync call]]` and `[[Sync call]]` in a note, by the name the Library
  // shows. The boot files only call these through their stand-ins, so the
  // Library's recordings are fetched here, when a name is not a note, a board
  // or a document.

  async function noteRecordingByName(name) {
    const wanted = String(typeof wikiLinkTarget === "function" ? wikiLinkTarget(name) : name || "").trim().toLowerCase();
    if (!wanted) return null;
    const body = await apiJson(`/recordings?q=${encodeURIComponent(wanted)}&limit=50`, { silent: true }).catch(() => null);
    return (body?.recordings || []).find((row) => String(row.title || "").trim().toLowerCase() === wanted) || null;
  }

  //: A note's `![[Name]]` (a host to fill) or `[[Name]]` (no host): the take's player where the embed's "Nothing called
  //: that yet" stood, or the take opened in Library, Recordings. False when the name is no recording, so a link
  //: goes on to offer a note. One export, because the shared scope's names are counted.
  async function noteRecording(host, name) {
    const take = await noteRecordingByName(name);
    if (!take) return false;
    if (!host) {
      await kit.openRecordings(take.id);
      return true;
    }
    if (!host.isConnected) return false;
    const audio = document.createElement("audio");
    audio.controls = true;
    audio.preload = "none";
    audio.src = `/media/recordings/${take.id}`;
    audio.setAttribute("aria-label", `Recording: ${take.title || name}`);
    host.replaceChildren(audio);
    return true;
  }
  Object.assign(kit, { meetingBinPair, meetingClockText, meetingContainerName, meetingFormRow, meetingRecordInto, meetingRemind });
  Object.assign(kit, { meetingSummarise, meetingWhenText, noteRecoveredRecordings, openVoiceNote, syncCaptionsDoors });
  Object.assign(window, { closeMeetingRecorder, meetingRecordingLive, micControlsInto, noteRecording, noteRecoveredRecordings, openMeetingRecorder, openNewMeeting, openVoiceNote });
})();
