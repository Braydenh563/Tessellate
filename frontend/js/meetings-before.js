// meetings-before.js: what the meeting page knows beside its own lines: for a meeting still
// to come, how the last one ended, what is open with each person coming and a birthday near it (`/meeting/before`, read
// from the notes, no model). Classic script, wrapped; loads after meetings.js, sharing `window.MeetingsKit`.
(() => {
  "use strict";
  const kit = window.MeetingsKit;

  //: One tick with its Undo: the note's text and the reminders the tick took with it, both ways.
  async function meetingTick(entryId, item, done, redraw) {
    const told = async () => {
      refreshEntries([entryId]).catch(() => {});
      loadReminders().catch(() => {});
      await redraw();
    };
    const saved = await apiJson(`/note-tasks/${entryId}/tick?tz_offset_minutes=${-new Date().getTimezoneOffset()}`, {
      method: "POST",
      body: JSON.stringify({ line: item.line, text: item.words, done }),
    });
    //: Over the text this tick left, or the server refuses it: a note edited since keeps that edit.
    const put = async (key, content, base_hash) => {
      if (saved.before !== saved.content) await apiJson(`/entries/${entryId}`, { method: "PUT", body: JSON.stringify({ content, base_hash }) });
      for (const r of saved.reminders) await apiJson(`/reminders/${r.id}`, { method: "PUT", body: JSON.stringify({ ...r[key], restore: true }) });
      await told();
    };
    await told();
    const label = `${done ? "Ticked" : "Unticked"} “${item.text}”`;
    //: A repeating one is never finished by its tick: its reminder rolls on, and the box stays open.
    const next = saved.next_due && clockOptions.day(parseServerTime(saved.next_due), { weekday: "short", day: "numeric", month: "short" });
    const undo = () => put("before", saved.before, saved.content_hash);
    offerUndo(label, next ? `Done, next on ${next}.` : `${label}.`, undo, () => put("after", saved.content, saved.before_hash));
  }

  const tickBox = (entryId, item, redraw) =>
    listCheck(item.done, `${item.text}, done`, async (box) => {
      box.disabled = true;
      try {
        await meetingTick(entryId, item, box.checked, redraw);
      } catch (error) {
        box.checked = item.done;
        toast(error.message || voiceLine("failed", "tick that"), true);
      }
      box.disabled = false;
    });

  //: An action item of the last meeting: the box (done or not), the task and its owner, and
  //: the reminder it has or a press to make one. The row recipe (DESIGN.md, "A
  //: row in a list"): mark, content, one actions cell centred on the row.
  function meetingActionRow(entryId, item, redraw) {
    const li = document.createElement("li");
    li.className = "meeting-action";
    if (item.done) li.classList.add("is-done");
    const mark = tickBox(entryId, item, redraw);
    const main = document.createElement("span");
    main.className = "meeting-action-main";
    const text = document.createElement("span");
    text.className = "meeting-action-text";
    text.textContent = item.text;
    main.appendChild(text);
    const facts = [];
    if (item.done) facts.push("Done");
    if (item.owner) facts.push(`Owner ${item.owner}`);
    if (item.reminder_due) {
      const due = parseServerTime(item.reminder_due) || new Date(item.reminder_due);
      facts.push(`Reminder ${clockOptions.day(due, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", ...clockOptions() })}`);
    }
    if (facts.length) {
      const line = document.createElement("span");
      line.className = "muted meeting-action-facts";
      line.textContent = facts.join(" · ");
      main.appendChild(line);
    }
    const act = document.createElement("span");
    act.className = "meeting-action-act";
    if (item.reminder_id) {
      act.appendChild(smallButton("ph:alarm Show", "Open this reminder in Reminders", () => flashReminder(item.reminder_id)));
    } else if (!item.done) {
      const remind = smallButton("ph:alarm Remind me", "Make this action item a reminder: when it says, or when you say", () => kit.meetingRemind(entryId, item, remind, redraw));
      remind.classList.add("meeting-remind");
      act.appendChild(remind);
    }
    li.append(mark, main, act);
    return li;
  }

  const day = (iso) => clockOptions.day(new Date(`${iso.slice(0, 10)}T00:00`), { weekday: "short", day: "numeric", month: "short" });

  function heading(words, ...more) {
    const h = document.createElement("h4");
    h.append(...words, ...more);
    return h;
  }

  //: "Send the tide tables" over "You said you would, due Fri 1 Jan": the words open the note they were said in.
  function promiseRow(promise) {
    const li = document.createElement("li");
    const due = promise.due ? `, ${promise.overdue ? "was due" : "due"} ${day(promise.due)}` : "";
    const how = Object.assign(document.createElement("span"), { className: "muted meeting-action-facts" });
    how.textContent = ` ${promise.side === "mine" ? "You said you would" : "They said they would"}${due}`;
    li.append(thingKind.link("note", promise.entry_id, promise.what), how);
    return li;
  }

  function list(rows, name = "meeting-decisions") {
    const ul = Object.assign(document.createElement("ul"), { className: name });
    ul.append(...rows);
    return ul;
  }

  const quiet = (words, name = "muted") => Object.assign(document.createElement("p"), { className: name, textContent: words });
  const plain = (words) => Object.assign(document.createElement("li"), { textContent: words });

  //: A point the last meeting never reached, and one press to talk about it at this one.
  function pointLeft(text, add) {
    const li = Object.assign(document.createElement("li"), { className: "meeting-action" });
    const press = smallButton("ph:plus Add it here", `Talk about ${text} at this meeting`, async () => {
      press.disabled = true;
      await add(text);
      li.remove();
    });
    li.append(Object.assign(document.createElement("span"), { className: "meeting-action-main", textContent: `Not reached: ${text}` }), press);
    return li;
  }

  function lastTime(last, redraw, { open, add, has }) {
    const left = last.points.filter((text) => !has(text));
    const link = Object.assign(document.createElement("button"), { type: "button", className: "link-button is-name", title: "Open that meeting" });
    link.textContent = last.title || "the last meeting";
    link.addEventListener("click", () => open(last.id));
    const parts = [heading(["Last time: "], link, `, ${kit.meetingWhenText(last.at)}`)];
    if (left.length) parts.push(list(left.map((text) => pointLeft(text, add))));
    if (last.decisions.length) parts.push(list(last.decisions.map((words) => plain(`Decided: ${words}`))));
    if (last.open.length) {
      parts.push(list(last.open.map((item) => meetingActionRow(last.id, item, redraw)), "meeting-actions-list"));
      if (last.open_total > last.open.length) parts.push(quiet(`And ${last.open_total - last.open.length} more still open there.`));
    } else if (!last.decisions.length && !left.length) parts.push(quiet("Nothing was decided or left open."));
    return parts;
  }

  function personPart(person, lastId, born) {
    const name = person.contact ? thingKind.link("contact", person.contact, person.name) : thingKind.link("person", person.name, person.name);
    const met = person.last_met && person.last_met.id !== lastId ? [`, last met ${kit.meetingWhenText(person.last_met.at)}`] : [];
    const rows = person.promises.map(promiseRow);
    if (person.known?.length) rows.unshift(plain(person.known.map(({ label, value }) => (label ? `${label}: ${value}` : value)).join(" · ")));
    if (person.more) rows.push(plain(`And ${person.more} more, on their page.`));
    if (born) rows.push(plain(born));
    return rows.length || met.length ? [heading([name, ...met]), list(rows)] : [];
  }

  const bornWords = (b) => `Birthday ${day(b.day)}${b.age ? `, turning ${b.age}` : ""}`;

  //: A reminder of the meeting itself (`entry/meeting_reminder.py`): made in one press, and it moves with the meeting.
  function remindLine(entryId, remind, redraw) {
    const line = document.createElement("div");
    line.className = "meeting-action";
    const ahead = nounCount(remind.minutes, "minute");
    const mark = document.createElement("i");
    mark.className = "ph ph-alarm meeting-action-mark";
    mark.setAttribute("aria-hidden", "true");
    line.append(mark);
    if (remind.id) {
      line.append(quiet(remind.minutes ? `You will be reminded ${ahead} before.` : "You will be reminded when it starts.", "meeting-action-main muted"));
      line.append(smallButton("ph:alarm Show", "Open this reminder in Reminders", () => flashReminder(remind.id)));
      return line;
    }
    const press = smallButton("ph:alarm Remind me", `A reminder ${ahead} before it starts`, async () => {
      press.disabled = true;
      try {
        const made = await apiJson(`/entries/${entryId}/meeting/remind-start`, { method: "POST" });
        const told = async () => {
          loadReminders().catch(() => {});
          await redraw();
        };
        await told();
        const take = () => apiJson(`/reminders/${made.id}`, { method: "DELETE" }).then(told);
        const back = () => apiJson(`/entries/${entryId}/meeting/remind-start`, { method: "POST" }).then(told);
        offerUndo("Reminder for the meeting", `Reminder set, ${ahead} before.`, take, back);
      } catch (error) {
        toast(error.message || voiceLine("failed", "make that reminder"), true);
        press.disabled = false;
      }
    });
    line.append(quiet("No reminder of it yet.", "meeting-action-main muted"), press);
    return line;
  }

  //: **Before you meet**: a part of the sheet that fills in when its answer comes, and stays away when there is nothing in it.
  kit.meetingBefore = (entryId, { open, add, has }) => {
    const part = document.createElement("section");
    part.className = "meeting-before hidden";
    const draw = async () => {
      const said = await apiJson(`/entries/${entryId}/meeting/before`, { silent: true }).catch(() => null);
      if (!said) return;
      const born = new Map(said.birthdays.map((b) => [b.contact_id, b]));
      const people = said.people.flatMap((person) => {
        const b = born.get(person.contact);
        born.delete(person.contact);
        return personPart(person, said.last?.id, b && bornWords(b));
      });
      for (const b of born.values()) people.push(...personPart({ name: b.name, contact: b.contact_id, promises: [] }, null, bornWords(b)));
      const parts = [...(said.remind ? [remindLine(entryId, said.remind, draw)] : []), ...(said.last ? lastTime(said.last, draw, { open, add, has }) : []), ...people];
      part.replaceChildren(...(parts.length ? [Object.assign(document.createElement("h3"), { textContent: "Before you meet" }), ...parts] : []));
      part.classList.toggle("hidden", !parts.length);
    };
    draw();
    return part;
  };
})();
