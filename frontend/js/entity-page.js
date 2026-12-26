// entity-page.js: a person, place, project, organisation or thing, as a page
// (GRAPH_PLAN KG5, INBOX 528).
//
// Lazy, in the suggestions inbox's bundle (lazy-entries.js, `LAZY_MODULES.inbox`):
// `openEntityPage(id)` from a graph's entity node and the inbox's Names rows,
// `openEntitiesSheet()` from the command palette, `openRoom(name)` for a name
// typed by hand. The page is a sheet that gathers everything about one name
// (L-general-8505): what is new since it was last opened, what is still open
// (ticked here), promises, questions, the notes that say it, and beside them
// its people, documents, boards and recordings. A part with nothing in it is
// not drawn. Also called holds its other names (other-names.js); its ⋯ holds
// Kind, Rename and Merge into. Every change is the server's (`/entities`),
// never browser state.

(() => {
  const ENTITY_KIND_WORDS = { person: "Person", place: "Place", project: "Project", organisation: "Organisation", thing: "Thing" };
  const ENTITY_KIND_ICONS = { person: "ph-user", place: "ph-map-pin", project: "ph-kanban", organisation: "ph-buildings", thing: "ph-cube", task: "ph-square", reminder: thingIcon.glyph("reminder"), revised: "ph-pencil-simple", new: "ph-plus", dropped: "ph-minus" };
  const ENTITY_CHANGE_WORDS = { revised: "Changed", new: "Added", dropped: "Dropped" };

  function entityIcon(kind) {
    const icon = document.createElement("i");
    icon.className = `ph ${ENTITY_KIND_ICONS[kind] || "ph-at"} ph-lead`;
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  //: The year is said only when it is not this one.
  function entityWhen(iso) {
    if (!iso) return "";
    const day = new Date(String(iso).length === 10 ? `${iso}T00:00:00` : iso);
    return day.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(day.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) });
  }

  //: B4's stamp, in the night shift's words (dash-night.js, the Tensions
  //: card): which model worked it out, or that none was needed, and when.
  //: A name found before models were kept says only when.
  function entityFoundBy(model, at) {
    const who = model === "local" ? "Found without a model" : model ? `Found by ${model}` : "Found";
    const when = entityWhen(at);
    return when ? `${who} on ${when}` : who;
  }

  let entityPageClose = null;

  //: INBOX 553(a), the owner's decision: an entity merge has Undo, in its toast
  //: and on the app's stack. Undo splits the two back exactly (the server kept
  //: both as they were, with every mention, `POST /entities/merges/{id}/undo`);
  //: Redo merges again, and the next Undo takes that merge's own snapshot.
  //: `after(merged)` redraws whatever the caller shows. Also used by the
  //: suggestions inbox (loaded with this file).
  function toastEntityMerge(done, mergeId, intoId, after, learned) {
    let undoId = done.undo_id;
    //: A merge accepted from the inbox also taught the learning loop; Undo takes
    //: that correction away and Redo teaches it again (`learned` is its request).
    let learnedId = done.correction_id;
    const undo = async () => {
      await apiJson(`/entities/merges/${undoId}/undo`, { method: "POST" });
      if (learnedId != null) await api(`/learned/corrections/${learnedId}`, { method: "DELETE" });
      if (after) await after(false);
    };
    const redo = async () => {
      const again = await apiJson(`/entities/${mergeId}/merge`, { method: "POST", body: JSON.stringify({ into_id: intoId }) });
      undoId = again.undo_id;
      if (learned) learnedId = (await apiJson("/learned/corrections", { method: "POST", body: JSON.stringify(learned) }))?.id ?? learnedId;
      if (after) await after(true);
    };
    const action = pushUndo(`Merged into “${done.name}”`, undo, redo);
    toastAction(`Merged into “${done.name}”.`, "Undo", async () => {
      settleUndoFromToast(action);
      try {
        await undo();
        toast("Merge undone.");
      } catch (error) {
        toast(error.message, true);
      }
    });
  }

  //: The page that is open: `{ id, page, body }`, so a tick or a new note redraws it where it stands. `seen` is each part's
  //: rows as first drawn, `touched` those ticked or unticked here, `just` the last of them, `shown` the parts unfolded.
  let entityRoom = null;

  async function openEntityPage(id) {
    const page = await apiJson(`/entities/${id}?look=true`).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!page) return;
    await ensureModule("things"); // `referencedBy.row`
    entityPageClose?.();
    entityPageClose = openSheet({
      label: page.name,
      sub: entityFacts(page),
      name: "entity",
      onClose: () => {
        entityPageClose = entityRoom = null;
      },
      build: (card) => {
        card.classList.add("inbox-card", "entity-card");
        const head = card.querySelector(".sheet-head");
        const actions = document.createElement("span");
        actions.className = "dialog-head-actions";
        const menu = kebabMenu(entityMenuItems(page), `Actions for ${page.name}`);
        menu.querySelector("button")?.classList.add("dialog-head-btn");
        const closeButton = head.querySelector(".sheet-close");
        //: L-general-747: a person kept as a contact opens it from their page, one press.
        if (page.contact) {
          const contact = smallButton("ph:address-book Contact", "Open their contact: details and the log of what happened", () => {
            entityPageClose?.();
            openContact(page.contact);
          });
          contact.classList.add("dialog-head-btn");
          actions.append(contact);
        }
        actions.append(menu, ...(closeButton ? [closeButton] : []));
        head.appendChild(actions);
        const body = document.createElement("div");
        body.className = "inbox-body room";
        body.tabIndex = -1;
        entityRoom = { id: page.id, page, body, seen: null, touched: new Set(), shown: new Set(), just: null };
        entityDrawRoom();
        card.append(entityAddLine(page), body);
      },
    });
    //: The page has the focus, not the field in it: a phone's keyboard would cover what was opened to be read.
    entityRoom.body.focus({ preventScroll: true });
  }

  function entityFacts(page) {
    const facts = [ENTITY_KIND_WORDS[page.kind], `named in ${nounCount(page.notes, "note")}`];
    const [first, last] = [entityWhen(page.first_seen), entityWhen(page.last_seen)];
    if (first) facts.push(first === last ? first : `${first} to ${last}`);
    if (page.found_by?.model) facts.push(entityFoundBy(page.found_by.model, page.found_by.at));
    const line = facts.filter(Boolean).join(" · ");
    return line[0].toUpperCase() + line.slice(1);
  }

  /** The page read again and redrawn in place. The row last ticked stays under the pointer and keeps the focus. `added` is
   *  a note just written here: it alone joins "New today", which otherwise stays as it was opened. */
  async function entityRoomAgain(added = null) {
    const room = entityRoom;
    if (!room) return;
    const page = await apiJson(`/entities/${room.id}`, { silent: true }).catch(() => null);
    if (!page || entityRoom !== room) return;
    const fresh = (page.new || []).filter((item) => item.id === added && !room.page.new.some((old) => old.id === added && old.kind === item.kind));
    Object.assign(page, { since: room.page.since || page.since, new: [...room.page.new, ...fresh] });
    room.page = page;
    const at = room.body.scrollTop;
    const was = room.body.querySelector(".is-just");
    const top = was?.getBoundingClientRect().top;
    const focused = was?.contains(document.activeElement);
    entityDrawRoom();
    room.body.scrollTop = at;
    const now = room.body.querySelector(".is-just");
    if (now && top !== undefined) room.body.scrollTop += now.getBoundingClientRect().top - top;
    if (focused) now?.querySelector("input")?.focus({ preventScroll: true });
    const sub = room.body.closest(".sheet-card")?.querySelector(".sheet-sub");
    if (sub) sub.textContent = entityFacts(page);
  }

  const entityKey = (part, item) => (part === "promises" || item.kind === "promise" ? `promise:${item.id}` : item.kind === "reminder" ? `reminder:${item.id}` : `task:${item.entry_id}:${item.line}:${item.text}`);

  //: **A tick changes a row, it does not move it** (d-30: the rows closed up and a double press ticked two). Each part keeps
  //: the rows it opened with, in their order, until the page is next opened; only what is new to the page is added.
  //: Answers `{ open, promises, done }`, each `[{ key, item, done }]`.
  function entityLayout(page) {
    const parts = { open: entityOpenItems(page), promises: page.parts.promises.items, done: page.done_lately || [] };
    const now = Object.fromEntries(Object.entries(parts).map(([part, items]) => [part, new Map(items.map((item) => [entityKey(part, item), item]))]));
    const seen = (entityRoom.seen ||= { open: new Map(), promises: new Map(), done: new Map() });
    for (const [part, items] of Object.entries(now)) {
      for (const [key, item] of items) {
        if (seen[part].has(key) || !Object.values(seen).some((other) => other.has(key))) seen[part].set(key, item);
      }
    }
    const open = (key) => now.open.has(key) || now.promises.has(key);
    //: One neither open, done lately nor ticked here has been deleted.
    const kept = (key) => open(key) || now.done.has(key) || entityRoom.touched.has(key);
    const rows = (part) => [...seen[part]].filter(([key]) => part === "done" || kept(key)).map(([key, item]) => ({ key, item, done: !open(key) }));
    return { open: rows("open"), promises: rows("promises"), done: rows("done") };
  }

  function entityDrawRoom() {
    const { page, body } = entityRoom;
    const parts = page.parts;
    const leave = () => entityPageClose?.();
    const rowsOf = (part) => part.items.map((row) => {
      const drawn = referencedBy.row(row, leave);
      drawn.querySelector("i")?.remove(); // the heading says what it is
      const day = drawn.querySelector(".entity-row-sub");
      day.textContent = row.at ? entityWhen(row.at) : "";
      if (!row.at) day.remove();
      return drawn;
    });
    const people = entityPeople(page);
    const others = page.related.filter((other) => other.kind !== "person");
    const layout = entityLayout(page);
    const unticked = (rows) => rows.filter((row) => !row.done).length;
    const linked = (page.links || []).map((n) => entityNoteButton(n.id, n.title, n.links > 1 ? `Linked to ${n.links} of its notes` : "Linked to one of its notes"));

    const main = document.createElement("div");
    main.className = "room-main";
    main.append(
      ...(page.shared ? [entityShared(page)] : []),
      ...entityNew(page),
      ...entitySection("Open items", layout.open.map(entityOpenRow), unticked(layout.open)),
      ...entityDone(layout.done),
      ...entitySection("Promises", layout.promises.map(entityPromiseRow), parts.promises.total),
      ...entitySection("Questions", parts.questions.items.map((q) => entityNoteButton(q.entry_id, q.display, `Asked in ${noteNamePlain(q.note_title) || "Untitled note"}`, q.text)), parts.questions.total),
      ...entitySection("Mentioned in", page.mentions.map(entityMentionRow), page.notes),
      //: B4: what its notes say about it, each claim cited to its note, and
      //: what those claims were before an edit changed them.
      ...entitySection("Claims", (page.claims || []).map(entityClaimRow), undefined, true),
      ...entitySection("What changed", (page.changes || []).map(entityChangeRow), undefined, true),
      ...entitySection("Timeline", (page.timeline || []).map(entityMonthRow), undefined, true),
    );
    const side = document.createElement("div");
    side.className = "room-side";
    side.append(
      ...entitySection("People", people.length ? [entityNames(people)] : []),
      ...entitySection("Documents", rowsOf(parts.documents), parts.documents.total),
      ...entitySection("Boards", rowsOf(parts.boards), parts.boards.total),
      ...entitySection("Recordings", rowsOf(parts.recordings), parts.recordings.total),
      ...entitySection("Goals and lists", rowsOf(parts.goals), parts.goals.total),
      ...entitySection("Bookmarks", rowsOf(parts.bookmarks), parts.bookmarks.total),
      ...entitySection("Named with", others.length ? [entityNames(others)] : []),
      ...entitySection("Linked notes", linked),
      ...entitySection("Dates", page.dates.map(entityDateRow)),
      //: Its other names, set here by hand (other-names.js).
      ...entitySection("Also called", [alsoCalled(page, `/entities/${page.id}`)]),
    );
    body.replaceChildren(main, side);
  }

  function entityShared(page) {
    const line = document.createElement("p");
    line.className = "muted room-shared";
    line.textContent = `Somebody else kept here has “${page.name}” in their name, so only @${page.name} and full names count.`;
    return line;
  }

  //: Rows a part shows before "Show all", so eight parts fit one screen.
  const ROOM_ROWS = 5;

  /** A part of the page under its heading, with how many there are; nothing at all when it has no rows. `folded` for one
   *  that says over again, in more words, what the parts above it do: its heading and the way to open it. */
  function entitySection(title, rows, total = rows.length, folded = false, first = ROOM_ROWS) {
    if (!rows.length) return [];
    const section = document.createElement("section");
    section.className = "entity-section";
    const h = document.createElement("h3");
    h.className = "entity-section-title";
    h.textContent = title;
    //: A part with rows ticked in it says how many are left, one or none included.
    if (total > 1 || (rows.length > 1 && total !== rows.length)) {
      const count = document.createElement("span");
      count.className = "muted room-count";
      count.textContent = String(total);
      h.append(" ", count);
    }
    section.append(h, ...rows);
    const shown = folded ? 0 : first;
    //: One more row than fits is drawn, not hidden behind a button that says so. A part once unfolded stays so.
    if ((folded || rows.length > shown + 1) && !entityRoom.shown.has(title)) {
      const hidden = rows.slice(shown);
      for (const row of hidden) row.hidden = true;
      const words = folded ? "Show" : total > rows.length ? `Show the newest ${rows.length}` : `Show all ${rows.length}`;
      const more = smallButton(`ph:caret-down ${words}`, `${words} under ${title}`, () => {
        for (const row of hidden) row.hidden = false;
        entityRoom.shown.add(title);
        section.classList.remove("room-folded");
        more.remove();
        (hidden[0].querySelector("button, input") || hidden[0]).focus();
      });
      more.classList.add("room-more");
      if (folded) more.setAttribute("aria-label", `Show ${title.toLowerCase()}`);
      section.classList.toggle("room-folded", folded);
      section.append(more);
    }
    return [section];
  }

  //: The people named in its notes, then whoever its promises are with: those are read with no model at all.
  function entityPeople(page) {
    const people = page.related.filter((other) => other.kind === "person");
    const have = new Set([page.name, ...page.aliases, ...page.related.flatMap((other) => [other.name, ...(other.aliases || [])])].map((name) => name.toLowerCase()));
    for (const { name } of page.parts.promises.items.flatMap((promise) => promise.people)) {
      if (have.has(name.toLowerCase())) continue;
      have.add(name.toLowerCase());
      people.push({ name, kind: "person" });
    }
    return people;
  }

  function entityNames(names) {
    const related = document.createElement("div");
    related.className = "row entity-related";
    for (const other of names) {
      const b = other.id
        ? smallButton(`${other.name} · ${other.notes}`, `Open ${other.name}: named together in ${nounCount(other.notes, "note")}`, () => openEntityPage(other.id))
        : smallButton(other.name, `Everything about ${other.name}`, () => openRoom(other.name, undefined, "person"));
      if (other.kind !== "person") b.prepend(entityIcon(other.kind));
      related.appendChild(b);
    }
    return related;
  }

  //: What was added or changed since the page was last opened. On a first look there is no "last", so nothing is said.
  function entityNew(page) {
    if (!page.since || !page.new.length) return [];
    const leave = () => entityPageClose?.();
    const rows = page.new.map((item) => {
      const row = referencedBy.row(item, leave);
      const when = row.querySelector(".entity-row-sub");
      when.textContent = `${item.what === "added" ? "New" : "Changed"} ${thingKind(item.kind).one}, ${entityWhen(item.at)}`;
      return row;
    });
    const today = parseServerTime(page.since).toDateString() === new Date().toDateString();
    const [section] = entitySection(today ? "New today" : `New since ${entityWhen(page.since)}`, rows, undefined, false, 3);
    section.classList.add("room-new");
    return [section];
  }

  /** The line under the name: a note about it, written here and saved with Enter, and the way to ask about it. */
  function entityAddLine(page) {
    const form = document.createElement("form");
    form.className = "row room-add";
    const box = document.createElement("input");
    box.type = "text";
    box.placeholder = `Add a note about ${page.name}`;
    box.setAttribute("aria-label", `Add a note about ${page.name}`);
    const save = smallButton("ph:plus Add", "Save it as a note (Enter)", null, false);
    save.type = "submit";
    save.disabled = true;
    box.addEventListener("input", () => (save.disabled = !box.value.trim()));
    const ask = smallButton("ph:chat-circle Ask about this", `Ask what your notebook says about ${page.name}`, async () => {
      entityPageClose?.();
      askAtlasAboutThing("", page.name, null, `What do I know about ${page.name}?`);
    });
    ask.type = "button";
    form.append(box, save, ask);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const said = box.value.trim();
      if (!said || save.disabled) return;
      save.disabled = true;
      const content = entityNoteWords(page, said);
      try {
        await ensureModule("quickNote");
        const done = await createNoteSafely({ content });
        box.value = "";
        if (done.queued) toast("Saved on this device. It goes into your notebook as soon as the app answers.", "info");
        else {
          pushEntryCreateUndo(done.saved, `Added a note about ${page.name}`);
          refreshEntries([done.saved.id]).catch(() => {});
          await entityRoomAgain(done.saved.id);
        }
      } catch (error) {
        toast(error.message, true);
      }
      save.disabled = !box.value.trim();
      box.focus();
    });
    return form;
  }

  //: A note written here is on this page whatever its words. A person's is named by their mention, which always counts
  //: ("Will", "Sam" among two Sams): in place of the name where it is written alone, else in front.
  function entityNoteWords(page, said) {
    const names = [page.name, ...page.aliases];
    if (!page.mark) {
      const named = names.some((name) => new RegExp(`(?<![\\w-])${escapeForFind(name)}(?![\\w-])`, "i").test(said));
      return named ? said : `${page.name}: ${said}`;
    }
    if (said.includes("@")) {
      const marked = names.some((name) => new RegExp(`@${escapeForFind(name)}(?![\\w-])`, "i").test(said));
      if (marked) return said;
    }
    for (const name of names) {
      const alone = new RegExp(`(?<![\\w@#\\[-])${escapeForFind(name)}(?![\\w-])(?! \\p{Lu})`, "u");
      if (alone.test(said)) return said.replace(alone, () => page.mark);
    }
    return `${page.mark}: ${said}`;
  }

  function entityMentionRow(m) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike inbox-row-title";
    open.title = "Open this note";
    open.addEventListener("click", () => {
      entityPageClose?.();
      flashEntry(m.id);
    });
    const context = docBacklinkContext(m);
    row.append(open);
    //: A note with no title is called by its first words: the sentence is said once, with the name marked in it.
    if ((m.context || "").startsWith(m.title)) {
      //: One box for the sentence: a button lays its children out apart, so the mark stood off its colon.
      const words = document.createElement("span");
      words.append(...context.childNodes);
      open.append(words);
    } else {
      open.textContent = noteNamePlain(m.title) || "Untitled note";
      row.append(context);
    }
    return row;
  }

  function entityNoteButton(id, title, sub = "", passage = "", reminder = null) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike inbox-row-title";
    open.textContent = noteNamePlain(title) || "Untitled note";
    open.title = reminder ? "Open this reminder" : passage ? "Open its note at this sentence" : "Open this note";
    open.addEventListener("click", () => {
      entityPageClose?.();
      if (reminder) flashReminder(reminder);
      else if (passage) openNoteAtPassage(id, passage);
      else flashEntry(id);
    });
    row.append(open);
    if (sub) {
      const meta = document.createElement("span");
      meta.className = "muted entity-row-sub";
      meta.textContent = sub;
      row.append(meta);
    }
    return row;
  }

  //: The tasks in its notes, the reminders on them, and every other reminder that says its name: soonest first, then the
  //: ones with no day. A finished one is not something open.
  function entityOpenItems(page) {
    const items = page.open_items || [];
    const have = new Set(items.map((item) => item.reminder_id ?? (item.kind === "reminder" ? item.id : null)));
    const named = page.parts.reminders.items.filter((r) => !r.done && !have.has(r.id)).map((r) => ({ kind: "reminder", id: r.id, text: r.title, due_at: r.at }));
    const day = (item) => (item.due_at ? parseServerTime(item.due_at).getTime() : Infinity);
    return [...items, ...named].sort((a, b) => day(a) - day(b));
  }

  //: Ticked here as it is on Tasks and Reminders, by the same two calls, so its Undo is the same too.
  //: Those calls redraw their own lists and know nothing of this page, so the act they put on the stack redraws it too.
  async function entityTick(item, box) {
    const was = !box.checked;
    const last = undoStack.at(-1);
    try {
      if (item.kind === "reminder") await loadReminders.tick(await apiJson(`/reminders/${item.id}`), box);
      else {
        await ensureModule("tasksView");
        await loadReminders.tickTask({ entry_id: item.entry_id }, item, box.checked);
      }
    } catch (error) {
      box.checked = was;
      toast(error.message, true);
      return;
    }
    const act = undoStack.at(-1);
    if (act && act !== last) {
      for (const way of ["undo", "redo"]) {
        const run = act[way];
        act[way] = async () => {
          await run();
          await entityRoomAgain();
        };
      }
    }
    await entityRoomAgain();
  }

  //: A task says the note it is in; one with a day says that first, and whether it has gone.
  function entityOpenRow({ key, item, done }) {
    const due = item.due_at && parseServerTime(item.due_at);
    const when = due && `${due < new Date() ? "Was due" : "Due"} ${entityWhen(due)}`;
    const where = item.kind === "task" ? `in ${noteNamePlain(item.title) || "Untitled note"}` : "reminder";
    const row = entityNoteButton(item.entry_id, item.text, when ? `${when}, ${where}` : where[0].toUpperCase() + where.slice(1), item.kind === "task" ? item.text : "", item.kind === "reminder" ? item.id : null);
    return entityTicked(row, key, `Done: ${item.text}`, done, (box) => entityTick(item, box), !done && due && due < new Date());
  }

  //: What was finished lately, folded to one line, each with its box ticked so it can be unticked.
  function entityDone(rows) {
    if (!rows.length) return [];
    const fold = document.createElement("details");
    fold.className = "entity-section room-done";
    fold.open = Boolean(entityRoom.doneOpen);
    fold.addEventListener("toggle", () => entityRoom && (entityRoom.doneOpen = fold.open));
    const line = document.createElement("summary");
    //: `fold-summary`: the app's one disclosure, not the browser's triangle on a filled bar (m-04).
    line.className = "entity-section-title fold-summary";
    const still = rows.filter((row) => row.done).length;
    line.textContent = still ? `Done lately ${still}` : "Done lately";
    fold.append(line, ...rows.map(entityDoneRow));
    return [fold];
  }

  function entityDoneRow({ key, item, done }) {
    const what = item.kind === "task" ? `in ${noteNamePlain(item.title) || "Untitled note"}` : item.kind;
    const row = entityNoteButton(item.entry_id, item.text, what[0].toUpperCase() + what.slice(1), item.kind === "task" ? item.text : "", item.kind === "reminder" ? item.id : null);
    const tick = (box) => (item.kind === "promise" ? entitySettle(item, box.checked ? "done" : "open", box) : entityTick(item, box));
    return entityTicked(row, key, `Not done: ${item.text}`, done, tick, false, false);
  }

  /** A promise marked done or open again from the page, with the toast's way back. */
  async function entitySettle(promise, state, box) {
    const settle = async (to) => {
      await apiJson(`/promises/${promise.id}`, { method: "POST", body: JSON.stringify({ state: to }) });
      await entityRoomAgain();
    };
    const other = state === "done" ? "open" : "done";
    try {
      await settle(state);
      offerUndo(`Marked a promise ${state}`, `Marked it ${state}.`, () => settle(other), () => settle(state));
    } catch (error) {
      box.checked = !box.checked;
      toast(error.message, true);
    }
  }

  //: `strike`: a row ticked where it stands is struck through; in "Done lately" all are done, so none is.
  function entityTicked(row, key, label, done, onTick, late = false, strike = true) {
    const words = document.createElement("div");
    words.className = "room-words";
    words.append(...row.childNodes);
    if (late) words.querySelector(".entity-row-sub")?.classList.add("is-late");
    row.classList.add("room-tick");
    row.classList.toggle("is-done", strike && done);
    row.classList.toggle("is-just", entityRoom.just === key);
    row.append(listCheck(done, label, (box) => {
      entityRoom.just = key;
      entityRoom.touched.add(key);
      //: Said on the row before the notice arrives: toast-place.js keeps clear of it.
      for (const other of entityRoom.body.querySelectorAll(".is-just")) other.classList.remove("is-just");
      row.classList.add("is-just");
      onTick(box);
    }), words);
    return row;
  }

  function entityPromiseRow({ key, item: promise, done }) {
    const said = promise.said[promise.said.length - 1];
    const due = promise.due && `${promise.overdue ? "was due" : "due"} ${entityWhen(promise.due)}`;
    const who = promise.side === "mine" ? `You owe ${promise.person.name}` : `${promise.person.name} owes you`;
    const row = entityNoteButton(said.entry_id, promise.what, [who, due, promise.state === "quiet" && "gone quiet"].filter(Boolean).join(", "), said.quote);
    return entityTicked(row, key, `Done: ${promise.what}`, done, (box) => entitySettle(promise, box.checked ? "done" : "open", box), !done && promise.overdue);
  }

  //: A claim opens its note with the sentence marked; its line says the note
  //: and who found it (the night shift's model, or none).
  function entityClaimRow(claim) {
    //: A model's finding says so; "without a model" on every row said nothing, and the name's own line says it once.
    const by = claim.model && claim.model !== "local" ? ` · ${entityFoundBy(claim.model, claim.computed_at)}` : "";
    const sub = `In ${noteNamePlain(claim.title) || "Untitled note"}${by}`;
    return entityNoteButton(claim.entry_id, claim.text, sub, claim.text);
  }

  //: A change says what it is now (or was, when dropped), the edit's day, and
  //: what a changed claim said before. A dropped sentence is not in the note
  //: any more, so it opens the note with nothing marked.
  function entityChangeRow(change) {
    const was = change.kind === "revised" ? `, was “${change.then}”` : "";
    const sub = `${ENTITY_CHANGE_WORDS[change.kind]} ${entityWhen(change.at)} in ${noteNamePlain(change.title) || "Untitled note"}${was}`;
    const row = entityNoteButton(change.entry_id, change.now || change.then, sub, change.now || "");
    row.querySelector("button").prepend(entityIcon(change.kind));
    return row;
  }

  function entityMonthRow(month) {
    const [year, m] = month.month.split("-").map(Number);
    const row = document.createElement("div");
    row.className = "entity-month";
    const head = document.createElement("p");
    head.className = "entity-date";
    const when = document.createElement("strong");
    when.textContent = new Date(year, m - 1, 1).toLocaleDateString(undefined, { month: "long", year: "numeric" });
    const count = document.createElement("span");
    count.className = "muted";
    count.textContent = ` ${nounCount(month.count, "note")}`;
    head.append(when, count);
    row.append(head, ...month.notes.map((n) => entityNoteButton(n.id, n.title)));
    return row;
  }

  function entityDateRow(d) {
    const row = document.createElement("p");
    row.className = "entity-date";
    const when = document.createElement("strong");
    when.textContent = entityWhen(d.at);
    const phrase = document.createElement("span");
    phrase.className = "muted";
    phrase.textContent = ` “${d.phrase}”`;
    row.append(when, phrase);
    return row;
  }

  async function entitySave(page, patch, done) {
    const saved = await apiJson(`/entities/${page.id}`, { method: "PATCH", body: JSON.stringify(patch) }).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!saved) return;
    const wasFields = Object.fromEntries(Object.keys(patch).map((key) => [key, page[key] ?? null]));
    pushRequestUndo("Changed a name's details", `/entities/${page.id}`, "PATCH", wasFields, patch, () => openEntityPage(page.id));
    toast(done);
    openEntityPage(page.id);
  }

  function entityMenuItems(page) {
    return [
      //: L-general-747: the contact is this name's stored form; one is made from the page with its name.
      page.contact
        ? { label: "ph:address-book Open contact", title: "Their details and what happened", run: () => (entityPageClose?.(), openContact(page.contact)) }
        : { label: "ph:address-book Make a contact", title: "Keep their details and a log", run: () => (entityPageClose?.(), openContactEditor({ name: page.name, entity_id: page.id })) },
      ...(page.contact ? [] : [{ label: "ph:user-plus Add to a contact…", title: "Another name for somebody you have", run: () => ensureModule("contacts").then(() => (entityPageClose?.(), personMenu.add(page.name, "name"))) }]),
      {
        label: "ph:tag Kind",
        items: [...Object.entries(ENTITY_KIND_WORDS), ["", "No kind"]].map(([key, word]) => ({
          label: word,
          radio: true,
          current: page.kind === key || (!key && !page.kind),
          title: `Mark it as ${word.toLowerCase()}`,
          run: () => entitySave(page, { kind: key || null }, key ? `Marked as ${word.toLowerCase()}.` : "Kind cleared."),
        })),
      },
      {
        label: "ph:pencil-simple Rename",
        title: "Change its name", description: "Change its name; the old one is kept as another name",
        run: async () => {
          const name = await promptDialog("Rename", page.name, { confirmLabel: "Rename", required: true });
          if (!name || !name.trim() || name.trim() === page.name) return;
          entitySave(page, { name: name.trim(), aliases: [...page.aliases, page.name] }, "Renamed.");
        },
      },
      {
        label: "ph:arrows-merge Merge into…",
        title: "Fold it into another name", description: "Fold it into another name: every mention moves",
        run: () => openEntitiesSheet({ mergeFrom: page }),
      },
    ];
  }

  /** The page of a name typed by hand, made if there is none. `close` shuts what it was typed in, once there is a page. */
  async function openRoom(name, close, kind) {
    const make = () => apiJson("/entities", { method: "POST", body: JSON.stringify({ name, kind }) });
    const room = await make().catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!room) return;
    close?.();
    await openEntityPage(room.id);
    if (!room.made) return;
    //: The page is one more name in People and things, so making it can be taken back; made again it may have a new number.
    let id = room.id;
    const unmake = async () => {
      await api(`/entities/${id}/unmake`, { method: "POST" });
      if (entityRoom?.id === id) entityPageClose?.();
    };
    offerUndo(`Made a page for ${name}`, `“${name}” has a page in People and things now.`, unmake, async () => ({ id } = await make()));
  }

  /** Every entity, most named first, with a filter; or, to merge one, the
   *  list of where it can go. */
  async function openEntitiesSheet({ mergeFrom = null } = {}) {
    const rows = await apiJson("/entities").catch(() => null);
    if (!rows) return toast(voiceLine("failed", "load the people and things in your notes"), true, { action: ["Try again", () => openEntitiesSheet({ mergeFrom })] });
    openSheet({
      label: mergeFrom ? `Merge “${mergeFrom.name}” into` : "People and things",
      sub: mergeFrom ? "Every mention moves; its names are kept as other names." : "Named in your notes, most named first.",
      name: "entities",
      build: (card, close) => {
        card.classList.add("inbox-card");
        const filter = document.createElement("input");
        filter.type = "search";
        filter.className = "search-field-input";
        filter.placeholder = "Filter names";
        if (!mergeFrom) filter.placeholder = "Find a name, or type any";
        filter.setAttribute("aria-label", "Filter names");
        const filterWell = document.createElement("div");
        filterWell.className = "search-field entity-filter";
        const filterLens = document.createElement("i");
        filterLens.className = "ph ph-magnifying-glass search-field-icon";
        filterLens.setAttribute("aria-hidden", "true");
        filterWell.append(filterLens, filter);
        const list = document.createElement("div");
        list.className = "sheet-list inbox-body";
        const draw = () => {
          const q = filter.value.trim().toLowerCase();
          list.replaceChildren();
          const shown = rows.filter((r) => (!mergeFrom || r.id !== mergeFrom.id) && (!q || r.name.toLowerCase().includes(q) || r.aliases.some((a) => a.toLowerCase().includes(q))));
          for (const r of shown.slice(0, 200)) {
            const row = sheetRow(`ph ${ENTITY_KIND_ICONS[r.kind] || "ph-at"}`, r.name, async () => {
              if (!mergeFrom) {
                close();
                openEntityPage(r.id);
                return;
              }
              const done = await apiJson(`/entities/${mergeFrom.id}/merge`, { method: "POST", body: JSON.stringify({ into_id: r.id }) }).catch((e) => {
                toast(e.message, true);
                return null;
              });
              if (!done) return;
              close();
              const from = mergeFrom.id;
              toastEntityMerge(done, from, r.id, (merged) => openEntityPage(merged ? done.kept : from));
              openEntityPage(done.kept);
            });
            const count = document.createElement("span");
            count.className = "muted entity-count";
            count.textContent = String(r.notes);
            row.appendChild(count);
            list.appendChild(row);
          }
          if (!shown.length) {
            const p = document.createElement("p");
            p.className = "muted inbox-empty";
            p.textContent = q ? "No name matches." : "No people or things yet. Type any name you write about, such as a project or a place.";
            list.appendChild(p);
          }
          //: Any words can have a page: nothing has to have read the notes for names first.
          if (q && !mergeFrom && !rows.some((r) => r.name.toLowerCase() === q)) {
            const name = filter.value.trim();
            list.appendChild(sheetRow("ph ph-stack", `Gather everything about “${name}”`, () => openRoom(name, close)));
          }
        };
        filter.addEventListener("input", draw);
        draw();
        card.append(filterWell, list);
      },
    });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { openEntitiesSheet, openEntityPage, openRoom, toastEntityMerge });
})();
