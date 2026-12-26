// contact-page.js: what a contact's page holds (contacts.js opens it): how to reach them, their facts, and what is between
// you, from the notes: promises, events and reminders, the notes naming them, who they are named with, and the log. One
// builder for the pane beside the list and the sheet, so the two never say different things. A part with nothing in it is
// left out unless you can add to it from here. In the contacts bundle, before contacts.js, which wires `call`, `log` and
// `leave`.

(() => {
  const CONTACT_DETAIL_KINDS = {
    phone: { word: "Phone", icon: "ph-phone", href: (v) => `tel:${v.replace(/[^\d+]/g, "")}` },
    email: { word: "Email", icon: "ph-envelope-simple", href: (v) => `mailto:${v}` },
    address: { word: "Address", icon: "ph-map-pin", href: null },
    link: { word: "Link", icon: "ph-link", href: (raw) => (/^https?:\/\//i.test(raw) ? raw : `https://${raw}`) },
  };
  const on = {};
  const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];

  function contactIcon(name) {
    const icon = document.createElement("i");
    icon.className = `ph ${name} ph-lead`;
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  function contactWhen(iso) {
    return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
  }

  /** "In 12 days, turning 37" for a field named as a birthday whose value says a day and a month, else "". A date in
      figures alone (4/5/1990) is two days, so it is left as written. */
  function nextBirthday({ label, value }) {
    if (!/birth|born|bday/i.test(label)) return "";
    const iso = /^\s*(\d{4}|-)-(\d{1,2})-(\d{1,2})\s*$/.exec(value);
    const named = /(\d{1,2})?(?:st|nd|rd|th)?\s*(?:of\s+)?\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*(\d{1,2}(?!\d))?/i.exec(value);
    const month = iso ? iso[2] - 1 : named ? MONTHS.indexOf(named[2].toLowerCase()) : -1;
    const day = Number(iso ? iso[3] : named?.[1] || named?.[3]);
    if (month < 0 || month > 11 || !day || day > 31) return "";
    const year = Number(/\b(1[89]|20)\d\d\b/.exec(value)?.[0]);
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    let next = new Date(today.getFullYear(), month, day);
    if (next < today) next = new Date(today.getFullYear() + 1, month, day);
    const days = Math.round((next - today) / 86400000);
    const when = days === 0 ? "Today" : days === 1 ? "Tomorrow" : `In ${days} days`;
    const age = year ? next.getFullYear() - year : 0;
    return age > 0 ? `${when}, turning ${age}` : when;
  }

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

  function contactDetailRow(d) {
    const kind = d.kind === "birthday" ? { icon: "ph-cake", word: "Every year" } : CONTACT_DETAIL_KINDS[d.kind] || CONTACT_DETAIL_KINDS.link;
    const row = document.createElement("div");
    row.className = `inbox-row contact-detail${d.kind === "birthday" ? " contact-born" : ""}`;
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
    const next = nextBirthday(f);
    if (next) value.append(Object.assign(document.createElement("span"), { className: "muted contact-field-next", textContent: next }));
    row.append(label, value);
    return row;
  }

  // NAMED-PARTS-BEGIN
  //: A passage cut at the contact's names, each a whole word, and `place`: the few words from the first one, which
  //: the note is opened at (its own text has no "…" and may be marked up further on).
  function namedParts(passage, names) {
    const alternatives = names.filter(Boolean).sort((a, b) => b.length - a.length).map((n) => escapeForFind(n));
    const found = alternatives.length ? [...passage.matchAll(new RegExp(`(?<![\\p{L}\\p{N}])(?:${alternatives.join("|")})(?![\\p{L}\\p{N}])`, "giu"))] : [];
    const parts = [];
    let at = 0;
    for (const m of found) {
      if (m.index > at) parts.push({ text: passage.slice(at, m.index), hit: false });
      parts.push({ text: m[0], hit: true });
      at = m.index + m[0].length;
    }
    if (at < passage.length) parts.push({ text: passage.slice(at), hit: false });
    let place = found.length ? passage.slice(found[0].index).replace(/…$/, "") : "";
    if (place.length > 60) place = place.slice(0, 61).replace(/\s+\S*$/, "");
    return { parts, place: place.trim() };
  }
  // NAMED-PARTS-END

  function contactNoteLink(note, onRemove = null, place = "") {
    const wrap = document.createElement("span");
    wrap.className = "contact-note";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike";
    open.append(contactIcon("ph-note"), noteNamePlain(note.title) || "Untitled note");
    open.title = "Open this note";
    open.addEventListener("click", () => {
      on.leave();
      if (place) openNoteAtPassage(note.id, place);
      else flashEntry(note.id);
    });
    wrap.appendChild(open);
    if (onRemove) {
      const x = smallButton("ph:x", "Unlink this note", onRemove);
      x.classList.add("icon-only", "quiet");
      wrap.appendChild(x);
    }
    return wrap;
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
        if (await on.call(`${base}/notes/${n.id}`, "DELETE", null, "Note unlinked.")) openContact(page.id);
      }));
    }
    const actions = rowActions([
      {
        label: "ph:link Link a note",
        title: "Join a note to this line",
        run: async () => {
          const entry = await pickEntryDialog("Link a note to this line");
          if (entry && (await on.call(`${base}/notes/${entry.id}`, "POST", null, "Note linked."))) openContact(page.id);
        },
      },
      { label: "ph:pencil-simple Edit", title: "Change the day, the words or the notes", run: () => on.log(page, item) },
      {
        label: "ph:trash Remove",
        title: "Take this line out of the log",
        danger: true,
        run: async () => {
          if (!(await confirmDialog("Remove this line from the log?", { confirmLabel: "Remove" }))) return;
          if (await on.call(base, "DELETE", null, "Removed from the log.")) openContact(page.id);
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
      on.leave();
      flashReminder(e.id);
    });
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    when.textContent = [contactWhen(e.due_at), e.location].filter(Boolean).join(", ");
    row.append(what, when);
    return row;
  }

  function contactNamedRow(n, names) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const { parts, place } = namedParts(n.passage || "", names);
    row.appendChild(contactNoteLink(n, null, place));
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    when.textContent = contactWhen(n.at);
    row.appendChild(when);
    if (n.passage) {
      const words = Object.assign(document.createElement("p"), { className: "contact-passage muted" });
      words.append(...parts.map((p) => (p.hit ? Object.assign(document.createElement("mark"), { textContent: p.text }) : p.text)));
      row.appendChild(words);
    }
    return row;
  }

  /** A meeting with them, by the day it is or was held; its name opens the meeting's sheet. */
  function contactMeetingRow(meeting) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const what = document.createElement("button");
    what.type = "button";
    what.className = "linklike inbox-row-title";
    what.title = "Open this meeting";
    what.append(contactIcon("ph-users-three"), noteNamePlain(meeting.title) || "Meeting");
    what.addEventListener("click", () => {
      on.leave();
      openMeetingSheet(meeting.id);
    });
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    when.textContent = `${meeting.coming ? "Next: " : ""}${meetingDay(meeting)}`;
    row.append(what, when);
    return row;
  }

  //: "Mon 28 Dec 2026, 14:00": the meeting's own clock, which has no zone.
  function meetingDay({ at }) {
    const [day, time] = at.split(/[T ]/);
    const when = new Date(`${day}T${time || "00:00"}`);
    const words = when.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
    return time ? `${words}, ${when.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", ...clockOptions() })}` : words;
  }

  /** A promise still open with them: its words open the note it was made in. */
  function contactPromiseRow(promise) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const what = document.createElement("button");
    what.type = "button";
    what.className = "linklike inbox-row-title";
    what.title = `Open “${noteNamePlain(promise.note_title) || "the note"}”`;
    what.append(contactIcon("ph-handshake"), promise.what);
    what.addEventListener("click", () => {
      on.leave();
      flashEntry(promise.entry_id);
    });
    const when = document.createElement("span");
    when.className = "muted entity-row-sub";
    const due = promise.due && `${promise.overdue ? "was due" : "due"} ${contactWhen(promise.due)}`;
    when.textContent = [promise.side === "mine" ? "You said you would" : "They said they would", due].filter(Boolean).join(", ");
    row.append(what, when);
    return row;
  }

  function contactNamedWithRow(other) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const name = document.createElement("button");
    name.type = "button";
    name.className = "linklike inbox-row-title";
    name.title = `Every note that names ${other.name}`;
    name.append(contactIcon("ph-user"), other.name);
    name.addEventListener("click", () => {
      on.leave();
      openEntityPage(other.id);
    });
    const count = document.createElement("span");
    count.className = "muted entity-row-sub";
    count.textContent = `in ${nounCount(other.notes, "note")} together`;
    row.append(name, count);
    return row;
  }

  //: "Company Harbour Ltd: Ada, Sam": the contacts who share a detail with this one, each a press away.
  function contactInCommonRow(shared) {
    const row = document.createElement("div");
    row.className = "inbox-row";
    const what = document.createElement("span");
    what.className = "muted entity-row-sub";
    what.textContent = `${shared.label} ${shared.value}`;
    const people = document.createElement("span");
    people.className = "inbox-row-title contact-shared";
    shared.contacts.forEach((other, i) => {
      const name = document.createElement("button");
      name.type = "button";
      name.className = "linklike";
      name.textContent = other.name;
      name.title = `Open ${other.name}`;
      name.addEventListener("click", () => openContact(other.id));
      people.append(i ? ", " : "", name);
    });
    if (shared.total > shared.contacts.length) people.append(` and ${shared.total - shared.contacts.length} more`);
    row.append(people, what);
    return row;
  }

  /** Write to them (their email, else their phone) and Add a note about them; `null` for a locked one. */
  function contactPageActs(page) {
    if (page.locked) return null;
    const acts = document.createElement("div");
    acts.className = "file-pane-acts";
    const way = ["email", "phone"].map((kind) => page.details.find((d) => d.kind === kind)).find(Boolean);
    if (way) {
      const write = way.kind === "email";
      acts.append(smallButton(write ? "ph:paper-plane-tilt Write to them" : "ph:phone Call them", `${write ? "Write to" : "Call"} ${way.value}`, () => {
        window.location.href = CONTACT_DETAIL_KINDS[way.kind].href(way.value);
      }, false));
    }
    acts.append(smallButton("ph:note Add a note about them", `Start a note that names ${page.name}`, () => {
      on.leave();
      openQuickNote();
      setTimeout(() => {
        const box = $("quick-note-text");
        //: A draft already in the box is left as it is.
        if (!box || box.value.trim()) return;
        box.value = `@${page.name} `;
        box.dispatchEvent(new Event("input", { bubbles: true }));
        box.focus();
      }, 60);
    }));
    //: A private contact is never drawn on the map.
    if (!page.is_private) {
      acts.append(smallButton("ph:graph See the web", "How they are linked to others", () => {
        on.leave();
        ensureModule("graph").then(() => graphPeople.show(page.id));
      }));
    }
    return acts;
  }

  /** "Contact · 3 interactions, last 4 Dec 2026 · last mentioned 9 Dec 2026" */
  function contactFacts(page) {
    const facts = [page.is_private ? "Private" : "Contact"];
    if (page.interactions) facts.push(`${nounCount(page.interactions, "interaction")}, last ${contactWhen(page.last_at)}`);
    const [met, next] = [page.meetings.find((m) => !m.coming), page.meetings.find((m) => m.coming)];
    if (met) facts.push(`last met ${contactWhen(met.at.slice(0, 10))}`);
    if (next) facts.push(`next meeting ${contactWhen(next.at.slice(0, 10))}`);
    const named = page.named_in.map((note) => note.at).filter(Boolean).sort().pop();
    if (named) facts.push(`last mentioned ${contactWhen(named)}`);
    if (page.entity_name && page.entity_name !== page.name) facts.push(`named ${page.entity_name} in notes`);
    return facts.join(" · ");
  }

  //: A link set by hand (L-general-6352): who, what they are to this one, and the cross that takes it off.
  function contactRelationRow(page, relation) {
    const row = document.createElement("div");
    row.className = "inbox-row contact-relation-row";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "linklike";
    open.append(contactIcon("ph-user"), relation.name);
    open.title = `Open ${relation.name}`;
    open.addEventListener("click", () => openContact(relation.id));
    const kind = Object.assign(document.createElement("span"), { className: "muted", textContent: relation.label });
    const x = smallButton("ph:x", `Take off the link with ${relation.name}`, () => on.unlink(page, relation));
    x.classList.add("icon-only", "quiet");
    row.append(open, kind, x);
    return row;
  }

  //: The kind first, then who: the server's own list of kinds.
  function contactRelationAdd(page) {
    const wrap = document.createElement("span");
    wrap.className = "contact-relation-add";
    const kind = document.createElement("select");
    kind.id = "contact-relation-kind";
    kind.setAttribute("aria-label", "Kind of link");
    kind.append(...page.relation_kinds.map((k) => new Option(k.label, k.kind)));
    const add = smallButton("ph:plus Link a contact", "Choose who they are to this contact", () => on.relate(page, kind.value));
    add.id = "contact-relation-add";
    wrap.append(kind, add);
    return wrap;
  }

  function contactPageBody(page) {
    const body = document.createElement("div");
    body.className = "contact-page-body";
    if (page.locked) {
      const p = document.createElement("p");
      p.className = "muted inbox-empty";
      p.textContent = "A private contact. Unlock to read it.";
      const unlock = smallButton("ph:lock-simple-open Unlock", "Unlock private notes and contacts", async () => {
        if (await ensureVaultOpen()) openContact(page.id);
      }, false);
      body.append(p, unlock);
      return body;
    }
    const side = (...sections) => {
      const div = document.createElement("div");
      div.className = "contact-page-side";
      div.append(...sections.filter(Boolean));
      return div;
    };
    const about = [];
    if (page.description) {
      const p = document.createElement("p");
      p.className = "contact-description";
      p.textContent = page.description;
      about.push(p);
    }
    const adding = (id, label, title, run) => {
      const button = smallButton(label, title, run);
      button.id = id;
      return button;
    };
    const reach = adding("contact-detail-add", "ph:plus Add a phone or email", "A phone, an email, an address or a link", () => openContactEditor(page, "detail"));
    const field = adding("contact-field-add", "ph:plus Add a field", "A name and value of your own", () => openContactEditor(page, "field"));
    const born = page.birthday && window.birthdays ? [contactDetailRow({ kind: "birthday", value: birthdays.words(page.birthday), label: nextBirthday({ label: "Birthday", value: page.birthday }) })] : [];
    const log = adding("contact-log-add", "ph:plus Log", "Log what happened, with the day and its notes", () => on.log(page, null));
    const mention = (row) => referencedBy.row(row, () => on.leave());
    const [reminders, places] = [true, false].map((asked) => page.mentioned_in.filter((row) => (row.kind === "reminder") === asked));
    const listed = new Set(page.events.map((event) => event.id));
    const events = [...page.events.map(contactEventRow), ...reminders.filter((row) => !listed.has(row.id)).map(mention)];
    //: A meeting is said once, by its own day, not again as a note that names them.
    const met = new Set(page.meetings.map((meeting) => meeting.id));
    const naming = [...page.named_in.filter((note) => !met.has(note.id)).map((note) => contactNamedRow(note, [page.name, ...(page.also_called || [])])), ...places.map(mention)];
    const known = (title, rows) => (rows.length ? contactSection(title, rows, "") : null);
    body.append(
      side(
        contactSection("Contact details", page.details.map(contactDetailRow), "No phone, email, address or link yet.", reach),
        known("Birthday", born),
        known("About", about),
        //: The names they also go by, matched wherever their name is (other-names.js).
        contactSection("Also called", [alsoCalled(page, `/contacts/${page.id}`)], ""),
        contactSection("Fields", page.fields.map(contactFieldRow), "No fields yet: a company, or where you met.", field),
      ),
      side(
        known("Meetings", page.meetings.map(contactMeetingRow)),
        contactSection("Linked contacts", page.relations.map((r) => contactRelationRow(page, r)), "Nobody yet: a partner, a parent, a colleague.", contactRelationAdd(page)),
        known("Promises", page.promises.map(contactPromiseRow)),
        known("Events", events),
        contactSection("Interactions", page.log.map((item) => contactLogRow(page, item)), "Nothing logged yet.", log),
        known("Named with", page.named_with.map(contactNamedWithRow)),
        known("In common", page.in_common.map(contactInCommonRow)),
      ),
    );
    //: Last and the full width: the one that can run to a hundred rows, each with the words that name them (L-general-6554).
    const namedIn = contactSection("Named in", naming, `${met.size ? "Nothing else" : "Nothing"} names them yet. Type @ and their name in a note.`);
    namedIn.classList.add("contact-named-in");
    body.append(namedIn);
    return body;
  }

  window.ContactPage = { on, CONTACT_DETAIL_KINDS, contactIcon, contactWhen, contactSection, contactNoteLink, contactPageActs, contactFacts, contactPageBody };
})();
