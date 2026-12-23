// contacts.js: the contact book (L-general-747).
//
// Lazy, its own bundle (lazy-entries.js, `LAZY_MODULES.contacts`): `renderContacts()`
// draws the Library's Contacts tab, `openContact(id)` a contact as a sheet
// (from that list, the entity page's Contact and, later, an @ mention), and
// `openContactEditor(page)` the form that makes or changes one. A contact is
// the stored form of a person the notes name (`entity_id`), so its page lists
// the notes naming them and the events they are in. Every change is the
// server's (`/contacts`), never browser state; a private contact is sealed
// there and reads as its placeholder while the key is not loaded.

(() => {
  const { CONTACT_DETAIL_KINDS, contactIcon, contactWhen, contactSection, contactNoteLink, contactPageActs, contactFacts, contactPageBody } = ContactPage;
  let contactClose = null;

  // ---- the Library tab ----------------------------------------------------------------------------------

  function contactsEmpty() {
    const copy = ["ph-address-book", "No contacts yet", "Keep a person's details and a log of what happened."];
    const li = document.createElement("li");
    li.className = "empty-state contacts-empty";
    const icon = document.createElement("span");
    icon.className = "empty-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.appendChild(contactIcon(copy[0]));
    const title = document.createElement("p");
    title.className = "empty-title";
    title.textContent = copy[1];
    const line = document.createElement("p");
    line.textContent = copy[2];
    li.append(icon, title, line);
    const actions = document.createElement("div");
    actions.className = "row empty-actions";
    const make = document.createElement("button");
    make.type = "button";
    make.className = "small";
    make.append(contactIcon("ph-plus"), " New contact");
    make.dataset.emptyAction = "new-contact";
    actions.appendChild(make);
    li.appendChild(actions);
    return li;
  }

  function initials(name) {
    const words = name.trim().split(/\s+/).filter((word) => /^[\p{L}\p{N}]/u.test(word));
    return [words[0], words.length > 1 ? words.at(-1) : ""].map((word) => [...(word || "")][0] || "").join("").toUpperCase() || "?";
  }

  function contactsNoMatch(q) {
    const li = document.createElement("li");
    li.className = "contacts-empty";
    return nounCount.noMatch(li, `No contacts match “${q}”`, "contacts-search");
  }

  function contactListRow(c) {
    const li = document.createElement("li");
    li.className = "contacts-row";
    li.dataset.contactId = c.id;
    const open = document.createElement("button");
    open.type = "button";
    open.className = "contacts-row-open";
    open.title = c.locked ? "A private contact: unlock to read it" : `Open ${c.name}`;
    const cell = (className, ...content) => {
      const span = document.createElement("span");
      span.className = className;
      span.append(...content);
      return span;
    };
    //: A mark of its own for each person (two letters of the name), the lock for one not readable yet.
    const mark = cell("contacts-avatar", c.is_private ? contactIcon("ph-lock-simple") : initials(c.name));
    mark.setAttribute("aria-hidden", "true");
    const who = cell("contacts-row-who", cell("contacts-row-name", c.name));
    const also = c.also_called?.length ? `Also called ${c.also_called.join(", ")}` : "";
    const about = [also, c.description || (c.locked ? "Unlock to read it" : "")].filter(Boolean).join(" · ");
    //: Every row is a name over one line, in the order it is missed: when you last spoke, who they are, how to reach them.
    const says = [c.interactions ? `Last contact ${contactWhen(c.last_at)}` : "", about, c.first_detail?.value].filter(Boolean).join(" · ");
    if (says) who.append(cell("muted contacts-row-sub", says));
    if (says) open.title += `, ${says}`; // the line cuts a long one
    open.append(mark, who);
    open.addEventListener("click", (event) => contactPane.choose(c, !event.detail) || openContact(c.id));
    li.appendChild(open);
    return li;
  }

  // Pages of 500 until the matching count is met (X-Total-Count), so a long list is never cut at the first page.
  async function contactPages(q) {
    const rows = [];
    let body = null;
    let want = Infinity;
    while (rows.length < want) {
      const res = await api(`/contacts?limit=500&sort=${prefs.get("contacts-sort", "az")}&offset=${rows.length}${q ? `&q=${encodeURIComponent(q)}` : ""}`, { silent: true });
      body = await res.json();
      const page = body.contacts || [];
      want = Number(res.headers.get("X-Total-Count")) || page.length;
      if (!page.length) break;
      rows.push(...page);
    }
    return { contacts: rows, total: body ? body.total : 0 };
  }

  async function renderContacts() {
    const list = $("contacts-list");
    if (!list) return;
    const q = ($("contacts-search")?.value || "").trim();
    if ($("contacts-sort")) $("contacts-sort").value = prefs.get("contacts-sort", "az");
    const turn = (renderContacts.turn = (renderContacts.turn || 0) + 1);
    const body = await contactPages(q).catch(() => null);
    //: A slower answer to an earlier search never replaces the later one's.
    if (turn !== renderContacts.turn) return;
    if (!body) {
      const failed = document.createElement("li");
      failed.className = "empty-state";
      list.replaceChildren(failed);
      return surfaceFailed(failed, "your contacts", renderContacts);
    }
    const rows = body.contacts || [];
    nounCount.dock?.("library-contacts", rows.length, "contact", undefined, body.total || rows.length);
    //: With none, the empty state's New contact is the one button (as on Documents and Images).
    if (!q) $("contacts-new")?.classList.toggle("hidden", !(body.total || rows.length));
    list.replaceChildren(...(rows.length ? rows.map(contactListRow) : [q && body.total ? contactsNoMatch(q) : contactsEmpty()]));
    renderContacts.drawn?.(rows, body.total || rows.length, q);
  }

  // ---- a contact's acts ---------------------------------------------------------------------------------

  async function contactCall(path, method, body, done) {
    const page = await apiJson(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) }).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!page) return null;
    if (done) toast(done);
    window.mentionStale?.();
    //: The list first: the page is shown beside it, and the first contact kept is what gives that its room.
    await renderContacts();
    return page;
  }

  function contactMenuItems(page) {
    return [
      !page.locked && { label: "ph:pencil-simple Edit", title: "Name, description, details and fields", run: () => openContactEditor(page) },
      !page.is_private && { label: "ph:arrows-merge Join with another contact", title: "Bring the other card into this one", run: () => joinContact(page) },
      //: The entity page lists only a name a visible note carries (sweep 1004), so no page to open before one does.
      page.entity_id && page.named_in?.length > 0 && {
        label: "ph:at Open their page",
        title: "Every note that names them",
        run: () => (contactClose?.(), openEntityPage(page.entity_id)),
      },
      {
        label: page.is_private ? "ph:lock-simple-open Make ordinary" : "ph:lock-simple Make private",
        title: page.is_private ? "Keep it unsealed again" : "Seal it with your password",
        run: async () => {
          if (!(await ensureVaultOpen())) return;
          const done = await contactCall(`/contacts/${page.id}/privacy`, "POST", { private: !page.is_private }, page.is_private ? "Contact made ordinary." : "Contact made private.");
          if (done) openContact(page.id);
        },
      },
      { label: "ph:stack Move to space…", title: "Move this contact to another space", run: () => moveThingsToSpace("contact", [page.id], () => (contactClose?.(), renderContacts())) },
      { label: "ph:trash Delete", title: "Delete it and its log; notes stay", danger: true, run: () => deleteContact(page) },
    ].filter(Boolean);
  }

  async function deleteContact(page) {
    //: Locked, its words are not here to make it again from: an Undo would bring back only the placeholder, so none is offered.
    const words = page.locked ? "Delete this locked contact and its log? It can’t be brought back. The notes stay." : `Delete “${page.name}” and its log? The notes stay.`;
    if (!(await confirmDialog(words, { confirmLabel: "Delete" }))) return;
    if (!(await contactCall(`/contacts/${page.id}`, "DELETE", null, null))) return;
    contactClose?.();
    if (page.locked) return toast("Contact deleted.");
    //: Undo makes it again with its log: the same words, days and visible notes, on the same person.
    let id = page.id;
    const remake = async () => {
      const made = await apiJson("/contacts", {
        method: "POST",
        body: JSON.stringify({ name: page.name, description: page.description, birthday: page.birthday, details: page.details, fields: page.fields, also_called: page.also_called, entity_id: page.entity_id, is_private: page.is_private }),
      });
      for (const item of [...page.log].reverse()) {
        await apiJson(`/contacts/${made.id}/interactions`, { method: "POST", body: JSON.stringify({ at: item.at, text: item.text, note_ids: item.notes.map((n) => n.id) }) });
      }
      id = made.id;
      renderContacts();
    };
    const again = async () => {
      await apiJson(`/contacts/${id}`, { method: "DELETE" });
      renderContacts();
    };
    const action = pushUndo(`Deleted contact “${page.name}”`, remake, again);
    toastAction(`Deleted “${page.name}”.`, "Undo", async () => {
      settleUndoFromToast(action);
      try {
        await remake();
        toast("Contact restored.");
      } catch (error) {
        toast(error.message, true);
      }
    });
  }

  /** A contact's page: beside the list when that is what is on screen, else a sheet. */
  async function openContact(id) {
    const page = await apiJson(`/contacts/${id}`).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!page) return;
    if (page.birthday) await lazyScript("/js/birthdays.js");
    contactClose?.();
    if (contactPane.showing()) return contactPane.put(page);
    contactClose = openSheet({
      label: page.name,
      sub: contactFacts(page),
      name: "contact",
      onClose: () => {
        contactClose = null;
      },
      build: (card) => {
        card.classList.add("inbox-card", "entity-card", "contact-card");
        const head = card.querySelector(".sheet-head");
        const actions = document.createElement("span");
        actions.className = "dialog-head-actions";
        const menu = kebabMenu(contactMenuItems(page), `Actions for ${page.name}`);
        menu.querySelector("button")?.classList.add("dialog-head-btn");
        const closeButton = head.querySelector(".sheet-close");
        actions.append(menu, ...(closeButton ? [closeButton] : []));
        head.appendChild(actions);
        const body = document.createElement("div");
        body.className = "inbox-body";
        body.setAttribute("data-holds-notebook", "");
        const acts = contactPageActs(page);
        body.append(...(acts ? [acts] : []), contactPageBody(page));
        card.appendChild(body);
      },
    });
  }

  // ---- the page beside the list -------------------------------------------------------------------------

  //: The list knows a row; the page is asked for when a row is chosen, after a rest so that walking down the list asks for
  //: the last one only. What was read is kept until the next answer, except across the lock.
  const contactPane = (() => {
    const list = $("contacts-list");
    let held = null;
    let resting = 0;

    function draw(row) {
      const page = held && held.id === row.id && held.locked === Boolean(row.locked) ? held : null;
      const head = document.createElement("div");
      head.className = "file-pane-head contact-pane-head";
      const mark = document.createElement("span");
      mark.className = "contacts-avatar";
      mark.setAttribute("aria-hidden", "true");
      mark.append(row.is_private ? contactIcon("ph-lock-simple") : initials(row.name));
      const name = document.createElement("h3");
      name.textContent = page ? page.name : row.name;
      const facts = document.createElement("p");
      facts.className = "muted contact-pane-facts";
      facts.textContent = page ? contactFacts(page) : row.is_private ? "Private" : "Contact";
      head.append(mark, name, facts);
      if (!page) return [head];
      const acts = contactPageActs(page) || Object.assign(document.createElement("div"), { className: "file-pane-acts" });
      acts.append(kebabMenu(contactMenuItems(page), `Actions for ${page.name}`));
      head.append(acts);
      return [head, contactPageBody(page)];
    }

    const pane = sidePane({
      after: list.parentElement,
      rows: list,
      id: "contacts-pane",
      label: "The chosen contact",
      wide: "(min-width: 820px)",
      refOf: (row) => String(row.id),
      refAt: (node) => node.closest(".contacts-row")?.dataset.contactId,
      rowOf: (ref) => list.querySelector(`.contacts-row[data-contact-id="${ref}"]`),
      sig: (row) => row,
      draw: (row) => (ask(row), draw(row)),
      //: A name being typed into "Also called" stays.
      hold: () => Boolean(pane.root.querySelector("input:focus")),
    });

    function ask(row) {
      clearTimeout(resting);
      resting = setTimeout(async () => {
        const page = await apiJson(`/contacts/${row.id}`, { silent: true }).catch(() => null);
        if (page?.birthday) await lazyScript("/js/birthdays.js");
        if (!page || pane.root.dataset.shows !== String(row.id) || JSON.stringify(page) === JSON.stringify(held)) return;
        held = page;
        pane.show(row, draw);
      }, held ? 120 : 0);
    }

    return {
      drawn: pane.drawn,
      showing: () => pane.isOpen() && pane.root.offsetParent !== null && !document.querySelector(".sheet-overlay:not(.sheet-leaving)"),
      //: A page just read: a contact made or changed a moment ago may not be in the list yet.
      put(page) {
        clearTimeout(resting);
        held = page;
        pane.show(pane.find(String(page.id)) || page, draw);
        //: A form that closed gave the focus back to a button this drawing replaced.
        if (document.activeElement === document.body) pane.root.querySelector("button")?.focus({ preventScroll: true });
      },
      /** A row pressed: true when its page is beside the list; the keyboard goes on into it. */
      choose(row, byKey) {
        if (!pane.isOpen()) return false;
        pane.show(row);
        if (byKey) pane.root.querySelector("button")?.focus();
        return true;
      },
    };
  })();

  const OFFERS = {
    base: "/contacts",
    heading: "Named in your notes, not kept here",
    say: ({ entity_id, name, notes }) => ({
      name,
      where: `in ${nounCount(notes, "note")}`,
      openTitle: `Every note that names ${name}`,
      open: () => openEntityPage(entity_id),
      addTitle: `Keep ${name} as a contact`,
    }),
    async add({ name, entity_id }) {
      const body = JSON.stringify({ name, entity_id });
      const make = () => apiJson("/contacts", { method: "POST", body });
      let id = (await make()).id;
      const drop = async () => (await apiJson(`/contacts/${id}`, { method: "DELETE" }), renderContacts());
      pushUndo(`Kept ${name} as a contact`, drop, async () => ((id = (await make()).id), renderContacts()));
      toast("Contact kept.");
      window.mentionStale?.();
      await renderContacts();
      if (contactPane.showing()) openContact(id);
    },
  };

  //: After every drawing of the list: the page beside it, and what the notes could add while it is short.
  renderContacts.drawn = (rows, total, q) => {
    const section = $("contacts-list").closest(".beside");
    section.classList.toggle("is-bare", !total);
    contactPane.drawn(rows);
    if (!q) sidePane.offers.draw(section, total, OFFERS);
  };

  // ---- the forms ----------------------------------------------------------------------------------------

  /** Escape, the X and Cancel ask before typed words go, as the note editor does; gives the guarded close. */
  function askBeforeLeaving(card, close, dirty, what) {
    let asking = false;
    const leave = async () => {
      if (asking) return;
      if (dirty()) {
        asking = true;
        const yes = await confirmDialog(`Discard your changes to ${what}?`, { confirmLabel: "Discard", cancelLabel: "Keep editing" });
        asking = false;
        if (!yes) return;
      }
      close();
    };
    //: On the window: the sheet's own Escape is on the document and was added after `build`.
    const onKey = (event) => {
      const sheet = card.closest(".sheet-overlay:not(.sheet-leaving)");
      if (!sheet) return window.removeEventListener("keydown", onKey, true);
      if (event.key !== "Escape" || !dirty() || document.querySelector(".confirm-overlay, .action-menu:not(.hidden)")) return;
      if ([...document.querySelectorAll(".sheet-overlay:not(.sheet-leaving)")].pop() !== sheet) return;
      event.preventDefault();
      event.stopPropagation();
      leave();
    };
    window.addEventListener("keydown", onKey, true);
    card.addEventListener("click", (event) => {
      if (!event.target.closest(".sheet-close") || !dirty()) return;
      event.stopPropagation();
      leave();
    }, true);
    return leave;
  }

  function contactFormActions(close, save, saveLabel) {
    const actions = document.createElement("div");
    actions.className = "row right space-dialog-actions";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "ghost small";
    cancel.textContent = "Cancel";
    cancel.addEventListener("click", close);
    const ok = document.createElement("button");
    ok.type = "button";
    ok.className = "accent small";
    ok.textContent = saveLabel;
    ok.addEventListener("click", async () => {
      ok.disabled = true;
      await save();
      ok.disabled = false;
    });
    actions.append(cancel, ok);
    //: Enter in a one-line field keeps the form, as in every other dialog.
    setTimeout(() => actions.closest("[role=dialog]")?.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.isComposing || event.defaultPrevented || !event.target.matches("input[type=text].prop-value, input[type=text].prop-key")) return;
      event.preventDefault();
      ok.click();
    }));
    return actions;
  }

  function contactInput(value, label, placeholder = "", className = "prop-value") {
    const input = document.createElement("input");
    input.type = "text";
    input.className = className;
    input.value = value || "";
    input.placeholder = placeholder;
    input.setAttribute("aria-label", label);
    return input;
  }

  function contactRemoveButton(row, rows, entry, title) {
    const remove = smallButton("ph:x", title, () => {
      const list = row.parentNode;
      const next = row.nextElementSibling || row.previousElementSibling;
      row.remove();
      rows.splice(rows.indexOf(entry), 1);
      //: A row taken out is work like a row typed in (a stray press outside keeps the form), and the focus goes to the next one.
      list.dispatchEvent(new Event("input", { bubbles: true }));
      (next?.querySelector("button.icon-only") || list.nextElementSibling?.querySelector("button"))?.focus();
    });
    remove.classList.add("icon-only");
    return remove;
  }

  /** The editor's contact details: a row per detail (kind, value, label); `add` makes one, `read` gives them all. */
  function contactDetailList(seeded) {
    const rows = [];
    const list = document.createElement("div");
    const add = (d = { kind: "phone", label: "", value: "" }) => {
      const row = document.createElement("div");
      row.className = "prop-row contact-form-detail";
      const kind = document.createElement("select");
      kind.className = "prop-key";
      kind.setAttribute("aria-label", "Kind of detail");
      for (const [key, k] of Object.entries(CONTACT_DETAIL_KINDS)) {
        const opt = document.createElement("option");
        opt.value = key;
        opt.textContent = k.word;
        kind.appendChild(opt);
      }
      kind.value = d.kind;
      const value = contactInput(d.value, "Detail", "Number, address or link");
      const label = contactInput(d.label, "Label", "Label", "prop-value contact-form-label");
      const entry = { read: () => ({ kind: kind.value, label: label.value.trim(), value: value.value.trim() }) };
      rows.push(entry);
      row.append(kind, value, label, contactRemoveButton(row, rows, entry, "Remove this detail"));
      list.appendChild(row);
      return value;
    };
    for (const d of seeded || []) add(d);
    return { list, add, read: () => rows.map((r) => r.read()) };
  }

  /** The editor's free fields: a name and a value each, named by the person. */
  function contactFieldList(seeded) {
    const rows = [];
    const list = document.createElement("div");
    const add = (f = { label: "", value: "" }) => {
      const row = document.createElement("div");
      row.className = "prop-row";
      const label = contactInput(f.label, "Field name", "Name", "prop-key");
      const value = contactInput(f.value, f.label ? `Value of ${f.label}` : "Value", "Value");
      const entry = { read: () => ({ label: label.value.trim(), value: value.value.trim() }) };
      rows.push(entry);
      row.append(label, value, contactRemoveButton(row, rows, entry, "Remove this field"));
      list.appendChild(row);
      return label;
    };
    for (const f of seeded || []) add(f);
    return { list, add, read: () => rows.map((r) => r.read()) };
  }

  /** A new contact (`seed` may carry `name` and the entity it records) or a change to one (`page`);
      `adding` ("field" or "detail") opens it with an empty one already added and focused. */
  async function openContactEditor(page = null, adding = "") {
    if (!(await lazyScript("/js/birthdays.js"))) return;
    const editing = Boolean(page && page.id);
    const seed = page || { name: listFilter.words($("contacts-search")) };
    let dirty = false;
    openSheet({
      label: editing ? `Edit ${seed.name}` : "New contact",
      sub: "Kept on this computer. Fields are yours to name: a company, how you met.",
      name: "contact-edit",
      hasWork: () => dirty,
      build: (card, close) => {
        card.classList.add("inbox-card", "contact-card");
        card.addEventListener("input", () => (dirty = true));
        const leave = askBeforeLeaving(card, close, () => dirty, "this contact");
        const keepWords = editing ? "Save" : "Keep contact";
        const body = document.createElement("div");
        body.className = "inbox-body contact-form";
        const nameRow = document.createElement("div");
        nameRow.className = "prop-row";
        const nameLabel = document.createElement("span");
        nameLabel.className = "prop-key muted";
        nameLabel.textContent = "Name";
        const name = contactInput(seed.name, "Name", "Their name");
        name.id = "contact-edit-name";
        name.maxLength = 200;
        nameRow.append(nameLabel, name);
        const descRow = document.createElement("div");
        descRow.className = "prop-row";
        const descLabel = document.createElement("span");
        descLabel.className = "prop-key muted";
        descLabel.textContent = "About";
        const desc = document.createElement("textarea");
        desc.className = "prop-value contact-form-about";
        desc.rows = 3;
        desc.value = seed.description || "";
        desc.placeholder = "Who they are, in a line or two";
        desc.setAttribute("aria-label", "Description");
        descRow.append(descLabel, desc);

        const born = birthdays.field(seed.birthday);

        const details = contactDetailList(seed.details);
        const fields = contactFieldList(seed.fields);
        const addButton = (label, title, list) => {
          const row = document.createElement("div");
          row.className = "row contact-form-add";
          row.appendChild(smallButton(label, title, () => {
            const input = list.add();
            nearestScrollParent.revealAdded(input.closest(".prop-row"), input);
          }));
          return row;
        };
        const addDetail = addButton("ph:plus Add a detail", "A phone, an email, an address or a link", details);
        const addField = addButton("ph:plus Add a field", "A name and value of your own", fields);
        let privateBox = null;
        const extra = [];
        if (!editing) {
          const label = document.createElement("label");
          label.className = "setting-check";
          privateBox = document.createElement("input");
          privateBox.type = "checkbox";
          privateBox.setAttribute("role", "switch");
          label.append(privateBox, " Private: sealed with your password, as a private note is");
          extra.push(label);
        }
        //: A name that is here already is said while it is typed; keeping both stays one press.
        const same = joinContact.sameName(name, seed, async (id) => {
          await leave();
          if (!card.closest(".sheet-overlay:not(.sheet-leaving)")) openContact(id);
        }, (found) => {
          const keep = card.querySelector(".space-dialog-actions .accent");
          if (keep) keep.textContent = found.length ? "Keep both" : keepWords;
        });
        const save = async () => {
          const payload = {
            name: name.value.trim(),
            description: desc.value.trim(),
            details: details.read().filter((d) => d.value),
            fields: fields.read().filter((f) => f.label || f.value),
            birthday: born.read(),
          };
          if (!payload.name) {
            toast("A contact needs a name.", "info");
            name.focus();
            return;
          }
          if (!editing) {
            payload.is_private = Boolean(privateBox?.checked);
            if (seed.entity_id) payload.entity_id = seed.entity_id;
            if (payload.is_private && !(await ensureVaultOpen())) return;
          }
          if (!(await same.mayKeep())) return;
          const done = await contactCall(editing ? `/contacts/${seed.id}` : "/contacts", editing ? "PATCH" : "POST", payload, null);
          if (!done) return;
          dirty = false;
          close();
          openContact(done.id);
          offerContactUndo(editing, seed, payload, done.id);
          offerWikiRename(null, done, `/contacts/${done.id}`);
        };
        body.append(
          nameRow,
          same.line,
          descRow,
          ...born.rows,
          contactSection("Contact details", [details.list, addDetail], ""),
          contactSection("Fields", [fields.list, addField], ""),
          ...extra,
        );
        //: The buttons stand under the scroller, never in it (the owner, 2026-12-22: Keep contact opened cut in half).
        card.append(body, contactFormActions(leave, save, keepWords));
        const first = adding === "field" ? fields.add() : adding === "detail" ? details.add() : name;
        setTimeout(() => first.focus(), 0);
      },
    });
  }

  /** Undo and redo for the editor's save: a change puts the old words back, a new one is unmade. */
  function offerContactUndo(editing, seed, payload, id) {
    const send = async (path, method, body) => {
      const made = await apiJson(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) });
      renderContacts();
      return made;
    };
    const before = { name: seed.name, description: seed.description, details: seed.details, fields: seed.fields, birthday: seed.birthday };
    offerUndo(editing ? "Changed contact" : "Kept contact", editing ? "Contact saved." : "Contact kept.", async () => {
      await send(`/contacts/${id}${editing ? "" : "?unmade=true"}`, editing ? "PATCH" : "DELETE", editing ? before : null);
      if (!editing) contactClose?.();
    }, async () => {
      const made = await send(editing ? `/contacts/${id}` : "/contacts", editing ? "PATCH" : "POST", payload);
      id = made.id;
    });
  }

  function dayValue(iso) {
    const d = iso ? new Date(iso) : new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  }

  /** Log a line (`item` null) or change one: the day, what happened, the notes it links. */
  function openInteractionEditor(page, item) {
    let dirty = false;
    const notes = [...(item?.notes || [])];
    openSheet({
      label: item ? "Edit this line" : `Log for ${page.name}`,
      sub: "What happened, the day it did and the notes it touches.",
      name: "contact-interaction",
      hasWork: () => dirty,
      build: (card, close) => {
        card.classList.add("inbox-card", "contact-card");
        card.addEventListener("input", () => (dirty = true));
        const leave = askBeforeLeaving(card, close, () => dirty, "this log line");
        const body = document.createElement("div");
        body.className = "inbox-body contact-form";
        const dayRow = document.createElement("div");
        dayRow.className = "prop-row";
        const dayLabel = document.createElement("span");
        dayLabel.className = "prop-key muted";
        dayLabel.textContent = "Day";
        const day = document.createElement("input");
        day.type = "date";
        day.className = "prop-value";
        day.id = "contact-log-day";
        day.value = dayValue(item?.at);
        day.setAttribute("aria-label", "Day");
        dayRow.append(dayLabel, day);
        const text = document.createElement("textarea");
        text.id = "contact-log-text";
        text.className = "contact-form-about";
        text.rows = 4;
        text.value = item?.text || "";
        text.placeholder = "What happened";
        text.setAttribute("aria-label", "What happened");
        const linked = document.createElement("div");
        linked.className = "row contact-log-notes";
        const drawNotes = () => linked.replaceChildren(...notes.map((n) => contactNoteLink(n, () => {
          notes.splice(notes.indexOf(n), 1);
          dirty = true;
          drawNotes();
        })));
        drawNotes();
        const link = smallButton("ph:link Link a note", "Join a note to this line", async () => {
          const entry = await pickEntryDialog("Link a note to this line");
          if (!entry || notes.some((n) => n.id === entry.id)) return;
          notes.push({ id: entry.id, title: entry.title || noteNamePlain(entry.content, 80) });
          dirty = true;
          drawNotes();
        });
        const save = async () => {
          if (!text.value.trim()) {
            toast("Say what happened.", "info");
            text.focus();
            return;
          }
          //: The day at noon where the person is, so it stays that day in any zone the server reads it in.
          const [y, m, d] = (day.value || dayValue()).split("-").map(Number);
          const keepTime = item && dayValue(item.at) === day.value;
          const at = keepTime ? item.at : new Date(y, m - 1, d, 12).toISOString();
          const payload = { at, text: text.value.trim(), note_ids: notes.map((n) => n.id) };
          const base = `/contacts/${page.id}/interactions`;
          const done = await contactCall(item ? `${base}/${item.id}` : base, item ? "PATCH" : "POST", payload, item ? "Line saved." : "Logged.");
          if (!done) return;
          dirty = false;
          close();
          openContact(page.id);
        };
        body.append(dayRow, text, contactSection("Linked notes", [linked], "", link));
        card.append(body, contactFormActions(leave, save, item ? "Save" : "Log it"));
        setTimeout(() => text.focus(), 0);
      },
    });
  }

  Object.assign(ContactPage.on, { call: contactCall, log: openInteractionEditor, leave: () => contactClose?.() });

  //: The file's whole surface: what other files and the stand-ins call.
  SURFACES.wire("contacts-sort", "change", (event) => {
    prefs.set("contacts-sort", event.target.value);
    renderContacts();
  });

  const moreRow = (id, run) =>
    SURFACES.wire(id, "click", () => {
      $("contacts-more-menu").removeAttribute("open");
      run();
    });
  moreRow("contacts-import-vcf", () => $("contacts-import-vcf-file").click());
  moreRow("contacts-export-vcf", () => downloadFromApi("/contacts/export.vcf", "tessellate-contacts.vcf"));
  SURFACES.wire("contacts-import-vcf-file", "change", (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) importContactsFile(file);
  });

  Object.assign(window, { openContact, openContactEditor, renderContacts });
})();
