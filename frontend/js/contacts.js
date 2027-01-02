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
  const { CONTACT_DETAIL_KINDS, contactIcon, contactWhen, contactSection, contactNoteLink, contactFacts, contactAbout, contactPageBody } = ContactPage;
  let contactClose = null;
  //: The open sheet, drawn again where it stands: `{ id, draw }`.
  let contactSheet = null;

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
    make.className = "ghost small";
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

  // ---- grouping and filtering (the list's own; the sort is the server's) -----------------------------------

  let contactsFilter = ""; // "company:harbour" or "tag:chess", for this visit

  const CONTACT_GROUPS = {
    company: (c) => c.company || "No company",
    tag: (c) => c.tags?.[0] || "No tag",
    initial: (c) => (/^\p{L}/u.test(c.name.trim()) ? c.name.trim()[0].toUpperCase() : "#"),
  };

  //: What a contact can be filtered by, as `[key, kind, words]`.
  const contactTraits = (c) =>
    [...(c.company ? [["company", c.company]] : []), ...(c.tags || []).map((tag) => ["tag", tag])].map(([kind, words]) => [`${kind}:${words.toLowerCase()}`, kind, words]);

  function contactFilterChip(key, words, count, icon) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "library-chip";
    chip.classList.toggle("active", contactsFilter === key);
    chip.setAttribute("aria-pressed", String(contactsFilter === key));
    chip.dataset.chip = key || "all";
    const label = document.createElement("span");
    label.append(...(icon ? [contactIcon(icon), " "] : []), words);
    const badge = document.createElement("span");
    badge.className = "library-chip-count";
    badge.textContent = String(count);
    chip.append(label, badge);
    chip.addEventListener("click", () => {
      contactsFilter = contactsFilter === key ? "" : key;
      renderContacts();
    });
    return chip;
  }

  //: A chip for each company and tag the list holds, the fullest first; none, and there is no row.
  function contactFilters(rows) {
    const box = $("contacts-filters");
    if (!box) return rows;
    const found = new Map();
    for (const c of rows) {
      for (const [key, kind, words] of contactTraits(c)) {
        const row = found.get(key) || { kind, words, n: 0 };
        row.n += 1;
        found.set(key, row);
      }
    }
    if (!found.has(contactsFilter)) contactsFilter = "";
    //: The Library.s own helper: not there when a contact was opened before the Library ever was.
    const refocus = nounCount.keepChip?.(box);
    box.classList.toggle("hidden", !found.size);
    const byCount = [...found].sort((a, b) => b[1].n - a[1].n || a[1].words.localeCompare(b[1].words));
    box.replaceChildren(
      contactFilterChip("", "Everyone", rows.length),
      ...byCount.map(([key, row]) => contactFilterChip(key, row.words, row.n, row.kind === "tag" ? "ph-tag" : "ph-buildings")),
    );
    refocus?.();
    return contactsFilter ? rows.filter((c) => contactTraits(c).some(([key]) => key === contactsFilter)) : rows;
  }

  //: The rows under their headings, "No company" and its like last; `order` is the people as they are drawn.
  function contactItems(rows) {
    const groupOf = CONTACT_GROUPS[prefs.get("contacts-group", "")];
    if (!groupOf) return { nodes: rows.map(contactListRow), order: rows };
    const groups = new Map();
    for (const c of rows) {
      const words = groupOf(c);
      const key = words.toLowerCase();
      if (!groups.has(key)) groups.set(key, { words, rows: [] });
      groups.get(key).rows.push(c);
    }
    const last = (words) => words.startsWith("No ") || words === "#";
    const sorted = [...groups.values()].sort((a, b) => last(a.words) - last(b.words) || a.words.localeCompare(b.words));
    const nodes = sorted.flatMap((group) => {
      const head = document.createElement("li");
      head.className = "contacts-group";
      const title = document.createElement("h3");
      title.textContent = `${group.words} (${group.rows.length})`;
      head.appendChild(title);
      return [head, ...group.rows.map(contactListRow)];
    });
    return { nodes, order: sorted.flatMap((group) => group.rows) };
  }

  //: What the chosen order is by, said on the row, so the order can be read.
  function contactSortSays(c) {
    const sort = prefs.get("contacts-sort", "az");
    if (sort === "connected") return c.connections ? nounCount(c.connections, "connection") : "No connections";
    if (sort === "mentioned") return c.mentioned_at ? `Last named ${contactWhen(c.mentioned_at)}` : "Not named yet";
    return "";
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
    const about = [also, c.description?.trim().replace(/\s*\n\s*/g, " · ") || (c.locked ? "Unlock to read it" : "")].filter(Boolean).join(" · ");
    //: Every row is a name over one line, in the order it is missed: when you last spoke, who they are, how to reach them.
    const says = [contactSortSays(c), c.interactions ? `Last contact ${contactWhen(c.last_at)}` : "", c.company, about, c.first_detail?.value].filter(Boolean).join(" · ");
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

  //: A contact saved, joined or removed is a different web, if that is what the map is showing.
  function contactsWebStale() {
    if (window.graphPeople?.on && !$("tab-graph")?.classList.contains("hidden")) renderGraph();
  }

  async function renderContacts() {
    contactsWebStale();
    const list = $("contacts-list");
    if (!list) return;
    const q = ($("contacts-search")?.value || "").trim();
    for (const [id, usual] of [["contacts-sort", "az"], ["contacts-group", ""]]) if ($(id)) $(id).value = prefs.get(id, usual);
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
    const all = body.contacts || [];
    const rows = contactFilters(all);
    nounCount.dock?.("library-contacts", rows.length, "contact", undefined, body.total || all.length);
    //: No web to see until someone is in it.
    if (!q) $("contacts-web")?.classList.toggle("hidden", !(body.total || all.length));
    const { nodes, order } = contactItems(rows);
    list.replaceChildren(...(rows.length ? nodes : [q && body.total ? contactsNoMatch(q) : contactsEmpty()]));
    renderContacts.drawn?.(order, body.total || all.length, q);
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
      //: A private contact is never drawn on the map.
      !page.is_private && { label: "ph:graph See the web", title: "How they are linked to others", run: () => (contactClose?.(), ensureModule("graph").then(() => graphPeople.show(page.id))) },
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
      { label: "ph:trash Move to bin", title: "To the bin with its log; notes stay", danger: true, run: () => deleteContact(page) },
    ].filter(Boolean);
  }

  //: To the bin with its log and its person, so a locked one comes back too (L-general-3330).
  async function deleteContact(page) {
    const gone = () => contactCall(`/contacts/${page.id}`, "DELETE", null, null);
    if (!(await gone())) return;
    contactClose?.();
    offerUndo("Deleted a contact", `Moved ${page.locked ? "the locked contact" : toastName(page.name, "the contact")} to the bin.`, () => contactCall(`/bin/contact/${page.id}/restore`, "POST", null, null), gone, { also: GO_TO_BIN });
  }

  /** The page as the server has it now, with what drawing it needs; null when it is gone. */
  async function readContact(id, options) {
    const page = await apiJson(`/contacts/${id}`, options).catch((e) => (options?.silent ? null : void toast(e.message, true)));
    if (!page) return null;
    await ensureModule("things"); // `openThing`
    if (page.birthday) await lazyScript("/js/birthdays.js");
    return page;
  }

  /** Drawn again wherever it is on screen, and opened nowhere else: an Undo pressed on another page opens nothing. */
  async function redrawContact(id) {
    if (document.getElementById("contacts-list")?.offsetParent) renderContacts();
    const page = await readContact(id);
    if (page && contactSheet?.id === id) contactSheet.draw(page);
    if (page) contactPane.again(page);
    return page;
  }

  /** The mark beside a name: their letters, or a lock. */
  function contactMark(row) {
    const mark = document.createElement("span");
    mark.className = "contacts-avatar";
    mark.setAttribute("aria-hidden", "true");
    mark.append(row.is_private ? contactIcon("ph-lock-simple") : initials(row.name));
    return mark;
  }

  /** Name, who they are, the menu: the top of the page, beside the list and in the sheet alike. */
  function contactHead(row, page, name) {
    const head = document.createElement("div");
    head.className = "file-pane-head contact-pane-head";
    head.append(contactMark(row), name);
    const facts = page ? contactFacts(page) : row.is_private ? "Private" : "";
    const about = page && contactAbout(page);
    if (about) head.append(about);
    if (facts) head.append(Object.assign(document.createElement("p"), { className: "muted contact-pane-facts", textContent: facts }));
    return head;
  }

  /** A contact's page: beside the list when that is what is on screen, else a sheet, the open one where there is one. */
  //: `how` "before" is the page to read before you meet them (contact-brief.js).
  async function openContact(id, how = "") {
    if (how === "before") return ContactPage.brief.open(id);
    const page = await readContact(id);
    if (!page) return;
    if (contactSheet) return contactSheet.draw(page);
    if (contactPane.showing()) return contactPane.put(page);
    contactClose = openSheet({
      label: page.name,
      name: "contact",
      onClose: () => {
        contactClose = null;
        contactSheet = null;
      },
      build: (card) => {
        card.classList.add("inbox-card", "entity-card", "contact-card");
        const head = card.querySelector(".sheet-head");
        const title = head.querySelector(".sheet-title");
        const actions = document.createElement("span");
        actions.className = "dialog-head-actions";
        const closeButton = head.querySelector(".sheet-close");
        head.appendChild(actions);
        const body = document.createElement("div");
        body.className = "inbox-body";
        body.setAttribute("data-holds-notebook", "");
        card.appendChild(body);
        const draw = (now) => {
          const other = contactSheet.id !== now.id;
          contactSheet.id = now.id;
          title.textContent = now.name;
          const menu = kebabMenu(contactMenuItems(now), `Actions for ${now.name}`);
          menu.querySelector("button")?.classList.add("dialog-head-btn");
          actions.replaceChildren(menu, ...(closeButton ? [closeButton] : []));
          const at = other ? 0 : body.scrollTop;
          //: The sheet's own title is the name; the mark stands beside what the page says of them, where it says something.
          const top = contactHead(now, now, "");
          body.replaceChildren(...(top.children.length > 1 ? [top] : []), contactPageBody(now));
          body.scrollTop = at;
        };
        contactSheet = { id: page.id, draw };
        draw(page);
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
      const head = contactHead(row, page, Object.assign(document.createElement("h3"), { textContent: page ? page.name : row.name }));
      if (!page) return [head];
      head.append(kebabMenu(contactMenuItems(page), `Actions for ${page.name}`));
      return [head, contactPageBody(page)];
    }

    //: Words being typed on the page stay: nothing draws over them. An empty "What happened?" is no work.
    const typing = () => [...pane.root.querySelectorAll("input:focus, textarea:focus")].some((field) => field.value || !field.closest(".contact-quick"));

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
      hold: () => typing(),
    });

    function ask(row) {
      clearTimeout(resting);
      resting = setTimeout(async () => {
        const page = await readContact(row.id, { silent: true });
        if (!page || pane.root.dataset.shows !== String(row.id) || JSON.stringify(page) === JSON.stringify(held)) return;
        held = page;
        pane.show(row, draw);
      }, held ? 120 : 0);
    }

    return {
      drawn(rows) {
        pane.drawn(rows);
        //: A note written since names them: the list's row is the same, so the page itself is read again.
        const shown = rows.find((row) => String(row.id) === pane.root.dataset.shows);
        if (shown && !typing()) ask(shown);
      },
      showing: () => pane.isOpen() && pane.root.offsetParent !== null && !document.querySelector(".sheet-overlay:not(.sheet-leaving)"),
      //: A page just read: a contact made or changed a moment ago may not be in the list yet.
      put(page) {
        clearTimeout(resting);
        held = page;
        pane.show(pane.find(String(page.id)) || page, draw);
        //: A form that closed gave the focus back to a button this drawing replaced.
        if (document.activeElement === document.body) pane.root.querySelector("button")?.focus({ preventScroll: true });
      },
      /** The same page read again, while it is the one shown. */
      again(page) {
        if (pane.root.dataset.shows === String(page.id) && pane.isOpen()) this.put(page);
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
      const { id } = await apiJson("/contacts", { method: "POST", body: JSON.stringify({ name, entity_id }) });
      const drop = async () => (await apiJson(`/contacts/${id}`, { method: "DELETE" }), renderContacts());
      pushUndo(`Kept ${name} as a contact`, drop, async () => (await apiJson(`/bin/contact/${id}/restore`, { method: "POST" }), renderContacts()));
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
      if ([...document.querySelectorAll(".sheet-overlay:not(.sheet-leaving):not(.hidden)")].pop() !== sheet) return;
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

  /** A new contact (`seed` may carry `name` and the entity it records) or a change to one (`page`). */
  async function openContactEditor(page = null) {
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
          if (payload.birthday === null) {
            toast(birthdays.UNREAD, "info");
            born.row.querySelector("input").focus();
            return;
          }
          if (!payload.name) {
            toast("A contact needs a name.", "info");
            name.setAttribute("aria-invalid", "true");
            name.addEventListener("input", () => name.removeAttribute("aria-invalid"), { once: true });
            name.focus();
            return;
          }
          if (!editing) {
            payload.is_private = Boolean(privateBox?.checked);
            if (seed.entity_id) payload.entity_id = seed.entity_id;
            if (payload.is_private && !(await ensureVaultOpen())) return;
          }
          if (!(await same.mayKeep())) return;
          //: A change sends only what this form changed (edit-merge.js): Chat or another window may have written since it opened.
          const saved = editing ? await saveContact(seed, payload) : null;
          if (editing && !saved) return;
          const done = saved ? saved.made : await contactCall("/contacts", "POST", payload, null);
          if (!done) return;
          dirty = false;
          close();
          if (saved) await renderContacts();
          openContact(done.id);
          if (saved && !Object.keys(saved.after).length) return;
          offerContactUndo(editing, saved?.before, saved?.after || payload, done.id);
          offerWikiRename(null, done, `/contacts/${done.id}`);
        };
        body.append(
          nameRow,
          same.line,
          descRow,
          born.row,
          contactSection("Contact details", [details.list, addDetail], ""),
          contactSection("Fields", [fields.list, addField], ""),
          ...extra,
        );
        //: The buttons stand under the scroller, never in it (the owner, 2026-12-22: Keep contact opened cut in half).
        card.append(body, contactFormActions(leave, save, keepWords));
        setTimeout(() => name.focus(), 0);
      },
    });
  }

  /** `payload`'s changes to `seed`, kept: `editMerge.save`'s answer, or null with the reason said. */
  const saveContact = (seed, payload) => editMerge.save(`/contacts/${seed.id}`, "PATCH", seed, payload, ContactPage.fieldNames).then((saved) => {
    if (saved) window.mentionStale?.();
    return saved;
  }, (error) => void toast(error.message, true));

  /** Undo and redo for the editor's save: a change puts back the words it changed and no others, a new one is unmade. */
  function offerContactUndo(editing, before, after, id) {
    const turn = async (from, to) => {
      await editMerge.turn(`/contacts/${id}`, "PATCH", from, to);
      await redrawContact(id);
    };
    offerUndo(editing ? "Changed contact" : "Kept contact", editing ? "Contact saved." : "Contact kept.", async () => {
      if (editing) return turn(after, before);
      await apiJson(`/contacts/${id}?unmade=true`, { method: "DELETE" });
      renderContacts();
      contactClose?.();
    }, async () => {
      if (editing) return turn(before, after);
      id = (await apiJson("/contacts", { method: "POST", body: JSON.stringify(after) })).id;
      renderContacts();
    });
  }

  function dayValue(iso) {
    const d = iso ? new Date(iso) : new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  }

  /** Log a line (`item` null, `typed` the words so far) or change one: the day, what happened, the notes it links. */
  function openInteractionEditor(page, item, typed = "") {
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
        text.value = item?.text || typed;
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
          redrawContact(page.id);
        };
        body.append(dayRow, text, contactSection("Linked notes", [linked], "", link));
        card.append(body, contactFormActions(leave, save, item ? "Save" : "Log it"));
        setTimeout(() => text.focus(), 0);
      },
    });
  }

  //: A link between two contacts (L-general-6352), made and taken off with Undo. A link made again has a new number.
  async function relateContact(page, kind) {
    const other = await joinContact.pick({ title: "Link a contact", about: `Who they are to “${page.name}”.`, but: page.id, none: "A second contact shows up here." });
    if (!other) return;
    const base = `/contacts/${page.id}/relations`;
    let id = null;
    const add = async () => {
      id = (await apiJson(base, { method: "POST", body: JSON.stringify({ other_id: other.id, kind }) })).relation_id;
      await redrawContact(page.id);
    };
    const drop = async () => {
      await apiJson(`${base}/${id}`, { method: "DELETE" });
      await redrawContact(page.id);
    };
    try {
      await add();
    } catch (error) {
      return toast(error.message, true);
    }
    offerUndo(`Linked “${other.name}” and “${page.name}”`, "Linked.", drop, add);
  }

  async function unrelateContact(page, relation) {
    const base = `/contacts/${page.id}/relations`;
    let id = relation.relation_id;
    const add = async () => {
      id = (await apiJson(base, { method: "POST", body: JSON.stringify({ other_id: relation.id, kind: relation.kind }) })).relation_id;
      await redrawContact(page.id);
    };
    const drop = async () => {
      await apiJson(`${base}/${id}`, { method: "DELETE" });
      await redrawContact(page.id);
    };
    try {
      await drop();
    } catch (error) {
      return toast(error.message, true);
    }
    offerUndo(`Took off the link with “${relation.name}”`, "Link taken off.", add, drop);
  }

  Object.assign(ContactPage.on, { call: contactCall, log: openInteractionEditor, redraw: redrawContact, leave: () => contactClose?.() });
  Object.assign(ContactPage.on, { relate: relateContact, unlink: unrelateContact });

  //: The file's whole surface: what other files and the stand-ins call.
  SURFACES.wire("contacts-sort", "change", (event) => {
    prefs.set("contacts-sort", event.target.value);
    renderContacts();
  });

  SURFACES.wire("contacts-group", "change", (event) => {
    prefs.set("contacts-group", event.target.value);
    renderContacts();
  });
  SURFACES.wire("contacts-web", "click", () => ensureModule("graph").then(() => graphPeople.show()));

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
