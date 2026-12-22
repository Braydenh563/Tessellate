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
  const CONTACT_DETAIL_KINDS = {
    phone: { word: "Phone", icon: "ph-phone", href: (v) => `tel:${v.replace(/[^\d+]/g, "")}` },
    email: { word: "Email", icon: "ph-envelope-simple", href: (v) => `mailto:${v}` },
    address: { word: "Address", icon: "ph-map-pin", href: null },
    link: { word: "Link", icon: "ph-link", href: (raw) => (/^https?:\/\//i.test(raw) ? raw : `https://${raw}`) },
  };
  let contactClose = null;

  function contactIcon(name) {
    const icon = document.createElement("i");
    icon.className = `ph ${name} ph-lead`;
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  function contactWhen(iso) {
    return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
  }

  // ---- the Library tab ----------------------------------------------------------------------------------

  function contactsEmpty(kind) {
    const copy = {
      none: ["ph-address-book", "No contacts yet", "Keep a person's details and a log of what happened."],
      failed: ["ph-warning", "Contacts did not load", "Try again in a moment."],
    }[kind];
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
    if (kind === "none") {
      const actions = document.createElement("div");
      actions.className = "row empty-actions";
      const make = document.createElement("button");
      make.type = "button";
      make.className = "ghost small";
      make.append(contactIcon("ph-plus"), " New contact");
      make.dataset.emptyAction = "new-contact";
      actions.appendChild(make);
      li.appendChild(actions);
    }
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
    if (about) who.append(cell("muted contacts-row-sub", about));
    open.append(mark, who);
    const first = c.first_detail;
    if (first) open.title += `, ${first.value}`; // the column cuts a long one
    if (first) open.append(cell("contacts-row-detail", contactIcon((CONTACT_DETAIL_KINDS[first.kind] || CONTACT_DETAIL_KINDS.link).icon), first.value));
    if (c.interactions) open.append(cell("muted contacts-row-meta", `Last contact ${contactWhen(c.last_at)}`));
    open.addEventListener("click", () => openContact(c.id));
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
      list.replaceChildren(contactsEmpty("failed"));
      return;
    }
    const rows = body.contacts || [];
    nounCount.dock?.("library-contacts", rows.length, "contact", undefined, body.total || rows.length);
    //: With none, the empty state's New contact is the one button (as on Documents and Images).
    if (!q) $("contacts-new")?.classList.toggle("hidden", !(body.total || rows.length));
    list.replaceChildren(...(rows.length ? rows.map(contactListRow) : [q && body.total ? contactsNoMatch(q) : contactsEmpty("none")]));
  }

  // ---- a contact's sheet --------------------------------------------------------------------------------

  function contactSection(title, rows, empty, extra = null) {
    const section = document.createElement("section");
    section.className = "entity-section contact-section";
    const head = document.createElement("div");
    head.className = "contact-section-head";
    const h = document.createElement("h3");
    h.className = "entity-section-title";
    h.textContent = title;
    head.appendChild(h);
    if (extra) head.appendChild(extra);
    section.appendChild(head);
    if (rows.length) section.append(...rows);
    else {
      const p = document.createElement("p");
      p.className = "muted inbox-empty";
      p.textContent = empty;
      section.appendChild(p);
    }
    return section;
  }

  /** "28 December", with the year when one is kept; `--MM-DD` has none. */
  function birthdayWords(iso) {
    const [y, m, d] = iso.startsWith("--") ? [0, +iso.slice(2, 4), +iso.slice(5)] : iso.split("-").map(Number);
    return new Date(y || 2000, m - 1, d).toLocaleDateString(undefined, { day: "numeric", month: "long", ...(y ? { year: "numeric" } : {}) });
  }

  function contactDetailRow(d) {
    const kind = d.kind === "birthday" ? { icon: "ph-cake", word: "Every year" } : CONTACT_DETAIL_KINDS[d.kind] || CONTACT_DETAIL_KINDS.link;
    const row = document.createElement("div");
    row.className = "inbox-row contact-detail";
    const value = kind.href ? document.createElement("a") : document.createElement("span");
    value.className = "contact-detail-value";
    if (kind.href) {
      value.href = kind.href(d.value);
      if (d.kind === "link") {
        value.target = "_blank";
        value.rel = "noopener noreferrer";
      }
    }
    value.append(contactIcon(kind.icon), d.value);
    const label = document.createElement("span");
    label.className = "muted entity-row-sub";
    label.textContent = d.label || kind.word;
    row.append(value, label);
    return row;
  }

  function contactFieldRow(f) {
    const row = document.createElement("div");
    row.className = "inbox-row contact-field";
    const label = document.createElement("span");
    label.className = "muted contact-field-label";
    label.textContent = f.label;
    const value = document.createElement("span");
    value.className = "contact-field-value";
    value.textContent = f.value;
    row.append(label, value);
    return row;
  }

  function contactNoteLink(note, onRemove = null) {
    const wrap = document.createElement("span");
    wrap.className = "contact-note";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike";
    open.append(contactIcon("ph-note"), noteNamePlain(note.title) || "Untitled note");
    open.title = "Open this note";
    open.addEventListener("click", () => {
      contactClose?.();
      flashEntry(note.id);
    });
    wrap.appendChild(open);
    if (onRemove) {
      const x = smallButton("ph:x", "Unlink this note", onRemove);
      x.classList.add("icon-only", "quiet");
      wrap.appendChild(x);
    }
    return wrap;
  }

  async function contactCall(path, method, body, done) {
    const page = await apiJson(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) }).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!page) return null;
    if (done) toast(done);
    window.mentionStale?.();
    renderContacts();
    return page;
  }

  function contactLogRow(page, item) {
    const row = document.createElement("div");
    row.className = "inbox-row contact-log-row";
    const head = document.createElement("p");
    head.className = "entity-date";
    const when = document.createElement("strong");
    when.textContent = contactWhen(item.at);
    head.appendChild(when);
    const text = document.createElement("p");
    text.className = "contact-log-text";
    text.textContent = item.text;
    drawMentions(text);
    const base = `/contacts/${page.id}/interactions/${item.id}`;
    const notes = document.createElement("div");
    notes.className = "row contact-log-notes";
    for (const n of item.notes) {
      notes.appendChild(contactNoteLink(n, async () => {
        if (await contactCall(`${base}/notes/${n.id}`, "DELETE", null, "Note unlinked.")) openContact(page.id);
      }));
    }
    const actions = rowActions([
      {
        label: "ph:link Link a note",
        title: "Join a note to this line",
        run: async () => {
          const entry = await pickEntryDialog("Link a note to this line");
          if (entry && (await contactCall(`${base}/notes/${entry.id}`, "POST", null, "Note linked."))) openContact(page.id);
        },
      },
      { label: "ph:pencil-simple Edit", title: "Change the day, the words or the notes", run: () => openInteractionEditor(page, item) },
      {
        label: "ph:trash Remove",
        title: "Take this line out of the log",
        danger: true,
        run: async () => {
          if (!(await confirmDialog("Remove this line from the log?", { confirmLabel: "Remove" }))) return;
          if (await contactCall(base, "DELETE", null, "Removed from the log.")) openContact(page.id);
        },
      },
    ], `Actions for the line of ${contactWhen(item.at)}`);
    head.appendChild(actions);
    row.append(head, text);
    if (item.notes.length) row.appendChild(notes);
    return row;
  }

  function contactEventRow(e) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    //: Pressable, as the notes naming them are: the event or reminder in Reminders.
    const what = document.createElement("button");
    what.type = "button";
    what.className = "linklike inbox-row-title";
    what.title = e.kind === "event" ? "Open this event" : "Open this reminder";
    what.append(contactIcon(e.kind === "event" ? "ph-calendar-blank" : "ph-alarm"), e.text);
    what.addEventListener("click", () => {
      contactClose?.();
      flashReminder(e.id);
    });
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    when.textContent = [contactWhen(e.due_at), e.location].filter(Boolean).join(", ");
    row.append(what, when);
    return row;
  }

  function contactNamedRow(n) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    row.appendChild(contactNoteLink(n));
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    when.textContent = contactWhen(n.at);
    row.appendChild(when);
    return row;
  }

  function contactMenuItems(page) {
    return [
      !page.locked && { label: "ph:pencil-simple Edit", title: "Name, description, details and fields", run: () => openContactEditor(page) },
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

  async function openContact(id) {
    const page = await apiJson(`/contacts/${id}`).catch((e) => {
      toast(e.message, true);
      return null;
    });
    if (!page) return;
    contactClose?.();
    const facts = [page.is_private ? "Private" : "Contact"];
    if (page.interactions) facts.push(`${nounCount(page.interactions, "interaction")}, last ${contactWhen(page.last_at)}`);
    if (page.entity_name && page.entity_name !== page.name) facts.push(`named ${page.entity_name} in notes`);
    contactClose = openSheet({
      label: page.name,
      sub: facts.join(" · "),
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
        if (page.locked) {
          const p = document.createElement("p");
          p.className = "muted inbox-empty";
          p.textContent = "A private contact. Unlock to read it.";
          const unlock = smallButton("ph:lock-simple-open Unlock", "Unlock private notes and contacts", async () => {
            if (await ensureVaultOpen()) openContact(page.id);
          }, false);
          body.append(p, unlock);
          card.appendChild(body);
          return;
        }
        const about = [];
        if (page.description) {
          const p = document.createElement("p");
          p.className = "contact-description";
          p.textContent = page.description;
          about.push(p);
        }
        body.append(contactSection("About", about, "No description yet."));
        //: The names they also go by, matched wherever their name is (other-names.js).
        body.append(contactSection("Also called", [alsoCalled(page, `/contacts/${page.id}`)], ""));
        if (page.birthday) body.append(contactSection("Birthday", [contactDetailRow({ kind: "birthday", value: birthdayWords(page.birthday) })], ""));
        const reach = smallButton("ph:plus Add a phone or email", "A phone, an email, an address or a link", () => openContactEditor(page, "detail"));
        reach.id = "contact-detail-add";
        body.append(contactSection("Contact details", page.details.map(contactDetailRow), "No phone, email, address or link yet.", reach));
        const field = smallButton("ph:plus Add a field", "A name and value of your own", () => openContactEditor(page, "field"));
        field.id = "contact-field-add";
        body.append(contactSection("Fields", page.fields.map(contactFieldRow), "No fields yet: a company, or where you met.", field));
        const log = smallButton("ph:plus Log", "Log what happened, with the day and its notes", () => openInteractionEditor(page, null));
        log.id = "contact-log-add";
        body.append(contactSection("Interactions", page.log.map((item) => contactLogRow(page, item)), "Nothing logged yet.", log));
        const mention = (row) => mentionedInRow(row, () => contactClose?.());
        const [reminders, places] = [true, false].map((asked) => page.mentioned_in.filter((row) => (row.kind === "reminder") === asked));
        const listed = new Set(page.events.map((event) => event.id));
        body.append(contactSection("Events", [...page.events.map(contactEventRow), ...reminders.filter((row) => !listed.has(row.id)).map(mention)], "No event or reminder names them."));
        body.append(contactSection("Named in", [...page.named_in.map(contactNamedRow), ...places.map(mention)], "No visible note, document or board names them."));
        card.appendChild(body);
      },
    });
  }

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
  function openContactEditor(page = null, adding = "") {
    const editing = Boolean(page && page.id);
    const seed = page || {};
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

        //: A date field; a day with no year shows this year's, with "Year not known" ticked.
        const bornRow = document.createElement("div");
        bornRow.className = "prop-row";
        const bornLabel = document.createElement("span");
        bornLabel.className = "prop-key muted";
        bornLabel.textContent = "Birthday";
        const born = document.createElement("input");
        born.type = "date";
        born.className = "prop-value";
        born.id = "contact-edit-birthday";
        born.setAttribute("aria-label", "Birthday");
        const yearless = (seed.birthday || "").startsWith("--");
        born.value = yearless ? `${new Date().getFullYear()}-${seed.birthday.slice(2)}` : seed.birthday || "";
        const noYearLabel = document.createElement("label");
        noYearLabel.className = "setting-check";
        const noYear = document.createElement("input");
        noYear.type = "checkbox";
        noYear.checked = yearless;
        noYearLabel.append(noYear, " Year not known");
        bornRow.append(bornLabel, born);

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
        const save = async () => {
          const payload = {
            name: name.value.trim(),
            description: desc.value.trim(),
            details: details.read().filter((d) => d.value),
            fields: fields.read().filter((f) => f.label || f.value),
            birthday: born.value && noYear.checked ? `--${born.value.slice(5)}` : born.value,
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
          descRow,
          bornRow,
          noYearLabel,
          contactSection("Contact details", [details.list, addDetail], ""),
          contactSection("Fields", [fields.list, addField], ""),
          ...extra,
        );
        //: The buttons stand under the scroller, never in it (the owner, 2026-12-22: Keep contact opened cut in half).
        card.append(body, contactFormActions(leave, save, editing ? "Save" : "Keep contact"));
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

  //: The file's whole surface: what other files and the stand-ins call.
  SURFACES.wire("contacts-sort", "change", (event) => {
    prefs.set("contacts-sort", event.target.value);
    renderContacts();
  });

  SURFACES.wire("contacts-import-vcf", "click", () => {
    $("contacts-more-menu").removeAttribute("open");
    $("contacts-import-vcf-file").click();
  });
  SURFACES.wire("contacts-import-vcf-file", "change", (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) importContactsFile(file);
  });
  SURFACES.wire("contacts-export-vcf", "click", () => {
    $("contacts-more-menu").removeAttribute("open");
    downloadFromApi("/contacts/export.vcf", "tessellate-contacts.vcf");
  });

  Object.assign(window, { openContact, openContactEditor, renderContacts });
})();
