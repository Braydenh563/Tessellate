// contact-page.js: what a contact's page holds (contacts.js opens it), beside the list and as a sheet alike (L-general-8508:
// a person, not a form). First what matters now, in a sentence (contact-brief.js); then what is open between you, what is
// coming, and one story, newest first, of what was logged and what the notes say; and at the side how to reach them and
// what you know, each a line you press to change (contact-lines.js). A part with nothing in it is left out, and "Add a
// detail" holds every kind there is. In the contacts bundle, before contacts.js, which wires `on`.

(() => {
  const CONTACT_DETAIL_KINDS = {
    phone: { word: "Phone", icon: "ph-phone", href: (v) => `tel:${v.replace(/[^\d+]/g, "")}` },
    email: { word: "Email", icon: "ph-envelope-simple", href: (v) => `mailto:${v}` },
    address: { word: "Address", icon: "ph-map-pin", href: null },
    link: { word: "Link", icon: "ph-link", href: (raw) => (/^https?:\/\//i.test(raw) ? raw : `https://${raw}`) },
  };
  const { on, el } = ContactPage.lines;
  const { shortDay, clock, moment, part, link } = ContactPage.brief;
  const STORY_FIRST = 12;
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

  // ---- one story --------------------------------------------------------------------------------------------

  const GLYPHS = { log: "ph-chat-text", note: "ph-note", event: "ph-calendar-blank", reminder: "ph-alarm" };

  /** One thing that happened, or will: its day, what it is, and a line of it. `more` stands at its end. */
  function storyRow({ at, kind, what, says = null, more = null }) {
    const when = el("span", "contact-story-day", at ? shortDay(at) : "");
    if (at) when.title = at.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const words = el("div", "contact-story-what", what);
    if (says) words.append(says);
    const row = el("div", `contact-story-row is-${kind}`, when, words);
    if (more) row.append(more);
    return row;
  }

  const named = (kind, words) => el("span", "contact-story-name", contactIcon(GLYPHS[kind] || thingIcon.glyph(kind)), words);

  /** A press that leaves the page for the thing itself. */
  function goes(kind, words, title, run) {
    return link(named(kind, words), title, () => (on.leave(), run()));
  }

  function logged(page, item) {
    const text = el("p", "contact-log-text", item.text);
    drawMentions(text);
    const base = `/contacts/${page.id}/interactions/${item.id}`;
    const again = () => on.redraw(page.id);
    const notes = item.notes.length
      ? el("div", "row contact-log-notes", ...item.notes.map((n) => contactNoteLink(n, async () => (await on.call(`${base}/notes/${n.id}`, "DELETE", null, "Note unlinked.")) && again())))
      : null;
    const more = rowActions([
      { label: "ph:pencil-simple Edit", title: "Change the day, the words or the notes", run: () => on.log(page, item) },
      {
        label: "ph:link Link a note",
        title: "Join a note to this line",
        run: async () => {
          const entry = await pickEntryDialog("Link a note to this line");
          if (entry && (await on.call(`${base}/notes/${entry.id}`, "POST", null, "Note linked."))) again();
        },
      },
      { label: "ph:trash Remove", title: "Take this line out of the log", danger: true, run: () => logStep(page, item, false).catch((error) => toast(error.message, true)) },
    ], `Actions for the line of ${contactWhen(item.at)}`);
    return storyRow({ at: new Date(item.at), kind: "log", what: text, says: notes, more });
  }

  /** A line of the log made (`adding`) or taken out, with the opposite as its Undo. */
  async function logStep(page, item, adding) {
    let id = item.id;
    const base = `/contacts/${page.id}/interactions`;
    const add = async () => {
      const made = await apiJson(base, { method: "POST", body: JSON.stringify({ at: item.at, text: item.text, note_ids: (item.notes || []).map((n) => n.id) }) });
      id = Math.max(...made.log.map((line) => line.id));
      await on.redraw(page.id);
    };
    const drop = async () => {
      await apiJson(`${base}/${id}`, { method: "DELETE" });
      await on.redraw(page.id);
    };
    await (adding ? add() : drop());
    if (adding) offerUndo(`Logged for ${toastName(page.name, "a contact")}`, "Logged.", drop, add);
    else offerUndo("Took a line out of the log", "Taken out of the log.", add, drop);
  }

  //: "What happened?" is answered where it is asked: Enter keeps it under today; another day or a note opens the form.
  function whatHappened(page) {
    const input = Object.assign(el("textarea", "prop-value sentence"), { rows: 1, id: "contact-happened", placeholder: "What happened?", maxLength: 2000 });
    input.dataset.lines = "";
    input.setAttribute("aria-label", `What happened with ${page.name}?`);
    const keep = smallButton("Log it", "Keep it under today (Enter)", () => {});
    keep.type = "submit";
    const more = smallButton("ph:calendar-blank Another day", "Choose the day, or link a note", () => on.log(page, null, input.value.trim()));
    Object.assign(more, { id: "contact-log-add", type: "button" });
    const form = el("form", "contact-quick", input, keep, more);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (!text) return input.focus();
      keep.disabled = true;
      input.value = "";
      try {
        await logStep(page, { at: new Date().toISOString(), text }, true);
        $("contact-happened")?.focus({ preventScroll: true });
      } catch (error) {
        input.value = text;
        toast(error.message, true);
      }
      keep.disabled = false;
    });
    return form;
  }

  /** A meeting they were at opens its page, with what its note says of them; any other note opens at their name. */
  function noted(n, names, meeting = null) {
    const { parts, place } = namedParts(n.passage || "", names);
    const says = n.passage ? el("p", "contact-passage muted", ...parts.map((p) => (p.hit ? el("mark", "", p.text) : p.text))) : null;
    const what = meeting
      ? goes("meeting", noteNamePlain(meeting.title) || "Meeting", "Open this meeting", () => openMeetingSheet(meeting.id))
      : goes("note", noteNamePlain(n.title) || "Untitled note", "Open this note", () => (place ? openNoteAtPassage(n.id, place) : flashEntry(n.id)));
    return storyRow({ at: noteDay(n, meeting), kind: meeting ? "meeting" : "note", what, says });
  }

  //: A meeting stands on the day it is held, any other note on the day it was written.
  const noteDay = (n, meeting) => (meeting || n.held ? moment({ kind: "meeting", at: meeting?.at || n.held }) : parseServerTime(n.at));

  function dated(event) {
    const at = parseServerTime(event.due_at);
    const what = goes(event.kind, event.text, event.kind === "event" ? "Open this event" : "Open this reminder", () => flashReminder(event.id));
    return storyRow({ at, kind: event.kind, what, says: el("p", "muted", [clock(at), event.location].filter(Boolean).join(", ")) });
  }

  function elsewhere(row) {
    const word = thingKind(row.kind).one;
    const at = row.at ? moment({ kind: "meeting", at: row.at }) : null;
    return storyRow({ at, kind: row.kind, what: goes(row.kind, row.title, `Open this ${word}`, () => openThing(row.kind, row.id)), says: el("p", "muted", `${word[0].toUpperCase()}${word.slice(1)}${row.done ? ", done" : ""}`) });
  }

  /** What is coming, soonest first, and what has been, newest first. */
  function timeline(page) {
    const names = [page.name, ...(page.also_called || [])];
    const listed = new Set(page.events.map((event) => event.id));
    const naming = new Map(page.named_in.map((n) => [n.id, n]));
    const met = new Set(page.meetings.map((meeting) => meeting.id));
    const rows = [
      ...page.events.filter((event) => event.due_at).map((event) => [parseServerTime(event.due_at), () => dated(event)]),
      ...page.meetings.map((meeting) => [noteDay({}, meeting), () => noted(naming.get(meeting.id) || {}, names, meeting), meeting.coming]),
      ...page.named_in.filter((n) => !met.has(n.id)).map((n) => [noteDay(n), () => noted(n, names)]),
      ...page.log.map((item) => [new Date(item.at), () => logged(page, item)]),
      ...page.mentioned_in.filter((row) => row.at && !(row.kind === "reminder" && listed.has(row.id))).map((row) => [moment({ kind: "meeting", at: row.at }), () => elsewhere(row)]),
    ].sort((a, b) => b[0] - a[0]);
    const now = new Date();
    const undated = [...page.events.filter((event) => !event.due_at).map((event) => ({ kind: event.kind, id: event.id, title: event.text })), ...page.mentioned_in.filter((row) => !row.at)];
    const ahead = ([at, , coming]) => coming ?? at > now; // a meeting with only a day is ahead until that day ends
    return { coming: rows.filter(ahead).reverse(), been: rows.filter((row) => !ahead(row)), undated };
  }

  /** The first dozen, and one press for the next: a page of a hundred notes opens as fast as one of ten. */
  function some(rows) {
    const box = el("div", "contact-story");
    let shown = 0;
    const more = smallButton("", "Further back", () => next(true));
    const next = (byHand = false) => {
      const batch = rows.slice(shown, shown + (byHand ? 50 : STORY_FIRST)).map(([, draw]) => draw());
      shown += batch.length;
      more.remove();
      box.append(...batch);
      if (shown < rows.length) {
        setLabel(more, `Show ${Math.min(50, rows.length - shown)} more`);
        box.append(more);
      }
      if (byHand) batch[0]?.querySelector("button")?.focus({ preventScroll: true });
    };
    next();
    return box;
  }

  function contactStory(page) {
    const { coming, been, undated } = timeline(page);
    const first = ContactPage.brief.first(page);
    const nothing = el("p", "muted", `Nothing yet. Write what happened above, or type @${first} in a note.`);
    return [
      ...(coming.length ? [part("Coming up", some(coming))] : []),
      part("What happened", whatHappened(page), been.length ? some(been) : nothing),
      ...(undated.length ? [part("Also in", el("div", "contact-story", ...undated.map(elsewhere)))] : []),
    ];
  }

  // ---- the person -------------------------------------------------------------------------------------------

  /** Add a note, write to them or call, and the page to read before you meet; `null` for a locked one. */
  function contactPageActs(page) {
    if (page.locked) return null;
    const meet = smallButton("Before you meet", `What to know before you meet ${page.name}`, () => ContactPage.brief.open(page.id), !page.brief.next);
    meet.id = "contact-before";
    const note = smallButton("ph:note Add a note", `Start a note that names ${page.name}`, () => {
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
    }, Boolean(page.brief.next));
    (page.brief.next ? meet : note).classList.add("accent");
    const way = ["email", "phone"].map((kind) => page.details.find((d) => d.kind === kind)).find(Boolean);
    const write = way && smallButton(way.kind === "email" ? "ph:paper-plane-tilt Write" : "ph:phone Call", `${way.kind === "email" ? "Write to" : "Call"} ${way.value}`, () => {
      window.location.href = CONTACT_DETAIL_KINDS[way.kind].href(way.value);
    });
    return el("div", "file-pane-acts", ...(page.brief.next ? [meet, note] : [note, meet]), ...(write ? [write] : []));
  }

  /** What the name alone does not say: that it is sealed, and the name the notes have for them. */
  const contactFacts = (page) => [page.is_private && "Private", page.entity_name && page.entity_name !== page.name && `Named ${page.entity_name} in notes`].filter(Boolean).join(", ");

  function contactNamedWithRow(other) {
    const row = el("div", "contact-line-pair");
    const name = document.createElement("button");
    name.type = "button";
    name.className = "linklike";
    name.title = `Every note that names ${other.name}`;
    name.append(contactIcon("ph-user"), other.name);
    name.addEventListener("click", () => {
      on.leave();
      openEntityPage(other.id);
    });
    const count = document.createElement("span");
    count.className = "muted";
    count.textContent = `in ${nounCount(other.notes, "note")} together`;
    row.append(name, count);
    return row;
  }

  //: "Company Harbour Ltd: Ada, Sam": the contacts who share a detail with this one, each a press away.
  function contactInCommonRow(shared) {
    const row = el("div", "contact-line-pair");
    const what = document.createElement("span");
    what.className = "muted";
    what.textContent = `${shared.label} ${shared.value}`;
    const people = document.createElement("span");
    people.className = "contact-shared";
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

  //: A link set by hand (L-general-6352): who, what they are to this one, and the cross that takes it off.
  function contactRelationRow(page, relation) {
    const row = document.createElement("div");
    row.className = "contact-line contact-relation-row";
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

  // ---- what you know of them --------------------------------------------------------------------------------

  /** How to reach them: a number or an address is pressed for what it is, and changed by its pencil. */
  function reachLine(page, d) {
    const kind = CONTACT_DETAIL_KINDS[d.kind] || CONTACT_DETAIL_KINDS.link;
    const value = el(kind.href ? "a" : "span", "contact-detail-value", contactIcon(kind.icon), el("span", "", d.value, ...(d.label ? [" ", el("span", "muted", d.label)] : [])));
    if (kind.href) value.href = kind.href(d.value);
    if (d.kind === "link") Object.assign(value, { target: "_blank", rel: "noopener noreferrer" });
    return ContactPage.lines.line({ key: `details-${page.details.indexOf(d)}`, shown: value, name: kind.word.toLowerCase(), link: Boolean(kind.href), edit: () => ContactPage.lines.editing(page, "details", d, kind.word) });
  }

  function fieldLine(page, f) {
    const next = nextBirthday(f);
    const shown = el("span", "", el("span", "muted contact-field-label", f.label), " ", f.value, ...(next ? [el("span", "muted contact-field-next", next)] : []));
    return ContactPage.lines.line({ key: `fields-${page.fields.indexOf(f)}`, shown, name: f.label || "this", edit: () => ContactPage.lines.editing(page, "fields", f, f.label || "It") });
  }

  function bornLine(page) {
    const next = nextBirthday({ label: "Birthday", value: page.birthday });
    const shown = el("span", "", contactIcon("ph-cake"), birthdays.words(page.birthday), ...(next ? [" ", el("span", "muted", next)] : []));
    return ContactPage.lines.line({ key: "birthday", shown, name: "birthday", edit: () => ContactPage.lines.born(page) });
  }

  /** The side of the page: only what is known, and one button for what is not. */
  function contactKnown(page) {
    const side = el("div", "contact-page-side");
    const place = el("div", "contact-adding");
    const box = (title, rows) => (rows.length ? [part(title, ...rows)] : []);
    const also = alsoCalled(page, `/contacts/${page.id}`);
    const names = part("Also called", also);
    names.classList.toggle("hidden", !page.also_called.length && !page.offered_names.length);
    const links = part("Linked contacts", ...page.relations.map((r) => contactRelationRow(page, r)));
    links.classList.toggle("hidden", !page.relations.length);
    const here = (title, form) => {
      place.replaceChildren(el("p", "contact-part-title", title), form);
      place.scrollIntoView({ block: "nearest" });
    };
    const kinds = Object.entries(CONTACT_DETAIL_KINDS).map(([kind, { word, icon }]) => ({
      label: `ph:${icon.slice(3)} ${word}`,
      run: () => here(word, ContactPage.lines.adding(page, "details", { kind, label: "", value: "" }, word)),
    }));
    const menu = kebabMenu([
      ...kinds,
      !page.birthday && { label: "ph:cake Birthday", run: async () => (await lazyScript("/js/birthdays.js")) && here("Birthday", ContactPage.lines.form({ ...ContactPage.lines.born(page), cancel: () => place.replaceChildren() })) },
      { label: "ph:at Another name", run: () => (names.classList.remove("hidden"), also.querySelector("form").show()) },
      { label: "ph:users Linked contact", run: () => (here("Linked contact", contactRelationAdd(page)), $("contact-relation-kind").focus()) },
      !page.description && { label: "ph:text-align-left Who they are", run: () => here("Who they are", ContactPage.lines.form({ ...ContactPage.lines.about(page), cancel: () => place.replaceChildren() })) },
      { label: "ph:plus Something else", run: () => here("Something else", ContactPage.lines.adding(page, "fields", { label: "", value: "" }, "It")) },
    ].filter(Boolean), "Add a detail");
    const add = menu.querySelector("button");
    add.classList.remove("icon-only", "kebab-opener");
    add.id = "contact-detail-add";
    setLabel(add, "ph:plus Add a detail");
    side.append(
      ...box("Reach", page.details.map((d) => reachLine(page, d))),
      ...(page.birthday && window.birthdays ? box("Birthday", [bornLine(page)]) : []),
      ...box("Details", page.fields.map((f) => fieldLine(page, f))),
      names,
      links,
      ...box("Often beside", page.named_with.map(contactNamedWithRow)),
      ...box("In common", page.in_common.map(contactInCommonRow)),
      place,
      menu,
    );
    return side;
  }

  /** Who they are, in their own line: pressed to change. */
  const contactAbout = (page) => (page.description ? ContactPage.lines.line({ key: "about", shown: page.description, name: "who they are", edit: () => ContactPage.lines.about(page) }) : null);

  function contactPageBody(page) {
    if (page.locked) {
      const unlock = smallButton("ph:lock-simple-open Unlock", "Unlock private notes and contacts", async () => {
        if (await ensureVaultOpen()) openContact(page.id);
      }, false);
      return el("div", "contact-page-body", el("p", "muted inbox-empty", "A private contact. Unlock to read it."), unlock);
    }
    const says = ContactPage.brief.says(page);
    const top = el("div", "contact-page-top", ...(says ? [says] : []), contactPageActs(page), ...ContactPage.brief.owed(page));
    return el("div", "contact-page-body is-open", top, contactKnown(page), el("div", "contact-page-story", ...contactStory(page)));
  }

  Object.assign(ContactPage, { on, CONTACT_DETAIL_KINDS, contactIcon, contactWhen, contactSection, contactNoteLink, contactFacts, contactAbout, contactPageBody });
})();
