// meetings-before.js: what the meeting sheet knows beside its own lines: a tick on an action item, and, for a meeting still
// to come, how the last one ended, what is open with each person coming and a birthday near it (`/meeting/before`, read
// from the notes, no model). Classic script, wrapped; loads after meetings.js, sharing `window.MeetingsKit`.
"use strict";
(() => {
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
    const put = async (key, content) => {
      if (saved.before !== saved.content) await apiJson(`/entries/${entryId}`, { method: "PUT", body: JSON.stringify({ content }) });
      for (const r of saved.reminders) await apiJson(`/reminders/${r.id}`, { method: "PUT", body: JSON.stringify({ ...r[key], restore: true }) });
      await told();
    };
    await told();
    const label = `${done ? "Ticked" : "Unticked"} “${item.text}”`;
    //: A repeating one is never finished by its tick: its reminder rolls on, and the box stays open.
    const next = saved.next_due && parseServerTime(saved.next_due).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    offerUndo(label, next ? `Done, next on ${next}.` : `${label}.`, () => put("before", saved.before), () => put("after", saved.content));
  }

  //: An action item's box, for its row in the sheet.
  kit.meetingTickBox = (entryId, item, redraw) =>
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

  const day = (iso) => new Date(`${iso.slice(0, 10)}T00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });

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

  const plain = (words) => Object.assign(document.createElement("li"), { textContent: words });

  function lastTime(last, redraw, open) {
    const link = Object.assign(document.createElement("button"), { type: "button", className: "link-button is-name", textContent: last.title || "the last meeting", title: "Open that meeting's sheet" });
    link.addEventListener("click", () => open(last.id));
    const parts = [heading(["Last time: "], link, `, ${kit.meetingWhenText(last.at)}`)];
    if (last.decisions.length) parts.push(list(last.decisions.map((words) => plain(`Decided: ${words}`))));
    if (last.open.length) {
      parts.push(list(last.open.map((item) => kit.meetingActionRow(last.id, item, redraw)), "meeting-actions-list"));
      if (last.open_total > last.open.length) parts.push(Object.assign(document.createElement("p"), { className: "muted", textContent: `And ${last.open_total - last.open.length} more still open there.` }));
    } else if (!last.decisions.length) parts.push(Object.assign(document.createElement("p"), { className: "muted", textContent: "Nothing was decided or left open." }));
    return parts;
  }

  function personPart(person, lastId, born) {
    const name = person.contact ? thingKind.link("contact", person.contact, person.name) : thingKind.link("person", person.name, person.name);
    const met = person.last_met && person.last_met.id !== lastId ? [`, last met ${kit.meetingWhenText(person.last_met.at)}`] : [];
    const rows = person.promises.map(promiseRow);
    if (person.more) rows.push(plain(`And ${person.more} more, on their page.`));
    if (born) rows.push(plain(born));
    return rows.length || met.length ? [heading([name, ...met]), list(rows)] : [];
  }

  const bornWords = (b) => `Birthday ${day(b.day)}${b.age ? `, turning ${b.age}` : ""}`;

  //: **Before you meet**: a part of the sheet that fills in when its answer comes, and stays away when there is nothing in it.
  kit.meetingBefore = (entryId, open) => {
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
      const parts = [...(said.last ? lastTime(said.last, draw, open) : []), ...people];
      part.replaceChildren(...(parts.length ? [Object.assign(document.createElement("h3"), { textContent: "Before you meet" }), ...parts] : []));
      part.classList.toggle("hidden", !parts.length);
    };
    draw();
    return part;
  };
})();
