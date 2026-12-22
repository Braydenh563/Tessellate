// entity-page.js: a person, place, project, organisation or thing, as a page
// (GRAPH_PLAN KG5, INBOX 528).
//
// Lazy, in the suggestions inbox's bundle (app.js, `LAZY_MODULES.inbox`):
// `openEntityPage(id)` from a graph's entity node and the inbox's Names rows,
// `openEntitiesSheet()` from the command palette. The page is a sheet: where
// the name is said (each note's sentence, the name marked), what it is named
// with, the dates its notes resolve; its ⋯ holds Kind, Rename, Other names and
// Merge into. Every change is the server's (`/entities`), never browser state.

(() => {
  const ENTITY_KIND_WORDS = { person: "Person", place: "Place", project: "Project", organisation: "Organisation", thing: "Thing" };
  const ENTITY_KIND_ICONS = { person: "ph-user", place: "ph-map-pin", project: "ph-kanban", organisation: "ph-buildings", thing: "ph-cube", task: "ph-square", reminder: "ph-alarm", revised: "ph-pencil-simple", new: "ph-plus", dropped: "ph-minus" };
  const ENTITY_CHANGE_WORDS = { revised: "Changed", new: "Added", dropped: "Dropped" };

  function entityIcon(kind) {
    const icon = document.createElement("i");
    icon.className = `ph ${ENTITY_KIND_ICONS[kind] || "ph-at"} ph-lead`;
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  function entityWhen(iso) {
    return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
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

  async function openEntityPage(id) {
    const page = await apiJson(`/entities/${id}`).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!page) return;
    entityPageClose?.();
    const facts = [ENTITY_KIND_WORDS[page.kind] || "No kind yet", `named in ${nounCount(page.notes, "note")}`];
    const [first, last] = [entityWhen(page.first_seen), entityWhen(page.last_seen)];
    if (first) facts.push(first === last ? first : `${first} to ${last}`);
    if (page.aliases.length) facts.push(`also ${page.aliases.join(", ")}`);
    if (page.found_by) facts.push(entityFoundBy(page.found_by.model, page.found_by.at));
    entityPageClose = openSheet({
      label: page.name,
      sub: facts.join(" · "),
      name: "entity",
      onClose: () => {
        entityPageClose = null;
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
        body.className = "inbox-body";
        //: B4: what makes it a person's or a project's page: what is still
        //: open, when it came up, and the notes joined to its notes.
        const open = page.open_items || [];
        body.append(entitySection("Open items", open.map(entityOpenRow), page.kind === "person" ? "No open task names them." : "Its notes hold no open tasks or reminders."));
        //: B4: what its notes say about it, each claim cited to its note, and
        //: what those claims were before an edit changed them.
        body.append(entitySection("Claims", (page.claims || []).map(entityClaimRow), "No sentence in its notes names it."));
        body.append(entitySection("What changed", (page.changes || []).map(entityChangeRow), "No edit has changed what its notes say about it."));
        body.append(entitySection("Timeline",(page.timeline || []).map(entityMonthRow), "Its notes have no dates."));
        body.append(entitySection("Mentioned in", [...page.mentions.map(entityMentionRow), ...page.mentioned_in.map((row) => mentionedInRow(row, () => entityPageClose?.()))], "No visible note names it."));
        const linked = (page.links || []).map((n) => entityNoteButton(n.id, n.title, n.links > 1 ? `Linked to ${n.links} of its notes` : "Linked to one of its notes"));
        body.append(entitySection("Linked notes", linked, "No other note is linked to its notes."));
        const related = document.createElement("div");
        related.className = "row entity-related";
        for (const other of page.related) {
          const b = smallButton(`${other.name} · ${other.notes}`, `Open ${other.name}: named together in ${nounCount(other.notes, "note")}`, () => openEntityPage(other.id));
          b.prepend(entityIcon(other.kind));
          related.appendChild(b);
        }
        body.append(entitySection("Named with", page.related.length ? [related] : [], "Nothing else is named in its notes."));
        body.append(entitySection("Dates", page.dates.map(entityDateRow), "Its notes name no dates."));
        card.appendChild(body);
      },
    });
  }

  function entitySection(title, rows, empty) {
    const section = document.createElement("section");
    section.className = "entity-section";
    const h = document.createElement("h3");
    h.className = "entity-section-title";
    h.textContent = title;
    section.appendChild(h);
    if (rows.length) section.append(...rows);
    else {
      const p = document.createElement("p");
      p.className = "muted inbox-empty";
      p.textContent = empty;
      section.appendChild(p);
    }
    return section;
  }

  function entityMentionRow(m) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike inbox-row-title";
    open.textContent = noteNamePlain(m.title) || "Untitled note";
    open.title = "Open this note";
    open.addEventListener("click", () => {
      entityPageClose?.();
      flashEntry(m.id);
    });
    row.append(open, docBacklinkContext(m));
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

  //: An open task says its words and the note it is in; a reminder its day.
  function entityOpenRow(item) {
    const due = item.kind === "reminder" ? `Reminder, ${entityWhen(item.due_at)}` : `To do, in ${noteNamePlain(item.title) || "Untitled note"}`;
    const row = entityNoteButton(item.entry_id, item.text, due, "", item.kind === "reminder" ? item.id : null);
    row.querySelector("button").prepend(entityIcon(item.kind === "reminder" ? "reminder" : "task"));
    return row;
  }

  //: A claim opens its note with the sentence marked; its line says the note
  //: and who found it (the night shift's model, or none).
  function entityClaimRow(claim) {
    const sub = `In ${noteNamePlain(claim.title) || "Untitled note"} · ${entityFoundBy(claim.model, claim.computed_at)}`;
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
      {
        label: "ph:tag Kind",
        items: [...Object.entries(ENTITY_KIND_WORDS), ["", "No kind"]].map(([key, word]) => ({
          label: `${page.kind === key || (!key && !page.kind) ? "ph:check" : "ph:circle"} ${word}`,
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
        label: "ph:list-plus Other names",
        title: "Names it also goes by", description: "Names it also goes by, separated by commas; extraction lands them here",
        run: async () => {
          const text = await promptDialog("Other names, separated by commas", page.aliases.join(", "));
          if (text === null || text === undefined) return;
          entitySave(page, { aliases: text.split(",").map((a) => a.trim()).filter(Boolean) }, "Other names saved.");
        },
      },
      {
        label: "ph:arrows-merge Merge into…",
        title: "Fold it into another name", description: "Fold it into another name: every mention moves",
        run: () => openEntitiesSheet({ mergeFrom: page }),
      },
    ];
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
            p.textContent = rows.length ? "No name matches." : "No people or things yet. Atlas finds them as it reads your notes.";
            list.appendChild(p);
          }
        };
        filter.addEventListener("input", draw);
        draw();
        card.append(filterWell, list);
      },
    });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { openEntitiesSheet, openEntityPage, toastEntityMerge });
})();
