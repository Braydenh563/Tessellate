// contact-brief.js: what to know before you meet somebody (L-general-8508). `ContactPage.brief.says` is the sentence a contact's
// page opens with, `owed` its rows of what is open between you, and `openContact(id, "before")` the page itself: what you owe
// them and they owe you, the last time, what is worth raising, and Start meeting with those points as its agenda. All of it
// is the server's `brief` (api/contact_brief.py), read from the notes with no model. In the contacts bundle, before
// contact-page.js; contacts.js wires `redraw`.

(() => {
  const { el, on } = ContactPage.lines;
  const COUNTS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
  const count = (n, one, many = `${one}s`) => `${COUNTS[n] || n} ${n === 1 ? one : many}`;

  //: "Dr Adeyemi" and "The Bakery" are not on first-name terms.
  const first = (page) => (/^(?:dr|mr|mrs|ms|miss|mx|prof|professor|sir|dame|rev|the)\b/i.test(page.name) ? page.name : page.name.split(/\s+/)[0]);

  /** The moment a row is about: a meeting's is on the person's own clock, the rest are the server's. */
  function moment({ kind, at }) {
    if (!at) return null;
    if (kind !== "meeting") return parseServerTime(at);
    const [y, m, d, h = 12, min = 0] = at.split(/\D/).map(Number);
    return new Date(y, m - 1, d, h, min);
  }
  const hasTime = (row) => row.kind !== "meeting" || row.at.length > 10;

  /** "Today", "Tomorrow", "Thursday" within the week either way, else "19 December", with its year when that is another. */
  function day(date) {
    const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
    const now = new Date();
    const away = Math.round((midnight(date) - midnight(now)) / 86400000);
    if (away >= -1 && away <= 1) return ["Yesterday", "Today", "Tomorrow"][away + 1];
    if (away > 0 && away < 7) return date.toLocaleDateString(undefined, { weekday: "long" });
    return date.toLocaleDateString(undefined, { day: "numeric", month: "long", ...(date.getFullYear() === now.getFullYear() ? {} : { year: "numeric" }) });
  }
  /** The same for a narrow column of days: "4 Dec". */
  function shortDay(date) {
    const near = day(date);
    if (/^(Yesterday|Today|Tomorrow)$/.test(near)) return near;
    return date.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(date.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) });
  }
  const clock = (date) => date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });
  /** The same inside a sentence: "today at 18:00", "on Thursday", "on 19 December". */
  function said(row) {
    const when = day(moment(row));
    const near = /^(Yesterday|Today|Tomorrow)$/.test(when);
    return `${near ? when.toLowerCase() : `on ${when}`}${hasTime(row) && row.kind !== "log" ? ` at ${clock(moment(row))}` : ""}`;
  }

  let shown = null;

  function open(row) {
    shown?.close();
    on.leave();
    if (row.kind === "meeting") return flashEntry(row.id);
    if (row.kind === "event" || row.kind === "reminder") return flashReminder(row.id);
    return row.quote ? openNoteAtPassage(row.entry_id, row.quote) : flashEntry(row.entry_id ?? row.id);
  }

  function link(words, title, run) {
    const button = Object.assign(el("button", "linklike", words), { type: "button", title });
    button.addEventListener("click", run);
    return button;
  }

  // ---- the opening sentence ---------------------------------------------------------------------------------

  /** The page's first words: when you meet, what is open between you, what you have to say; null when nothing is known. */
  function says(page) {
    const { next, last, owe, owed, raise, lately } = page.brief;
    const brief = (words) => link(words, `Before you meet ${first(page)}`, () => openBrief(page.id));
    const parts = [];
    if (next?.on) parts.push(["You are seeing ", first(page), " now, since ", link(clock(moment(next)), `Open “${next.text}”`, () => open(next)), "."]);
    else if (next) parts.push(["You see ", first(page), " ", link(said(next), `Open “${next.text}”`, () => open(next)), "."]);
    else if (last && last.kind !== "log") parts.push(["You last met ", link(said({ ...last, at: last.at.slice(0, 10), kind: "meeting" }), `Open “${last.title}”`, () => open(last)), "."]);
    if (owe.length && owed.length) parts.push(["You owe them ", brief(count(owe.length, "thing")), " and they owe you ", brief(COUNTS[owed.length] || String(owed.length)), "."]);
    else if (owe.length) parts.push(["You owe them ", brief(count(owe.length, "thing")), "."]);
    else if (owed.length) parts.push(["They owe you ", brief(count(owed.length, "thing")), "."]);
    if (raise.length) parts.push(["You have ", brief(count(raise.length, "thing")), " to bring up."]);
    if (!parts.length && lately.length) parts.push(["You last wrote about them in ", link(noteNamePlain(lately[0].title) || "a note", "Open this note", () => open(lately[0])), "."]);
    if (!parts.length) return null;
    const line = el("p", "contact-says", ...parts.flatMap((part, i) => (i ? [" ", ...part] : part)));
    line.querySelectorAll("button").forEach((button) => button.classList.add("in-words"));
    return line;
  }

  // ---- what is open between you -----------------------------------------------------------------------------

  /** Saying one of them is done, and taking it back; `again` is a redo, which is not a second deed. */
  function settle(row) {
    const send = (path, method, body) => apiJson(path, { method, body: JSON.stringify(body) });
    if (row.kind === "promise") return (done) => send(`/promises/${row.id}`, "POST", { state: done ? "done" : "open" });
    if (row.kind === "reminder") return (done, again) => send(`/reminders/${row.id}`, "PUT", { done, ...((again || !done) && { restore: true }) });
    return (done) => send(`/note-tasks/${row.entry_id}/tick?tz_offset_minutes=${-new Date().getTimezoneOffset()}`, "POST", { line: row.line, text: row.raw, done });
  }

  function dueWords(row) {
    if (row.due) {
      const due = row.due.length > 10 ? parseServerTime(row.due) : moment({ kind: "meeting", at: row.due });
      const words = day(due).replace(/^(Today|Tomorrow|Yesterday)/, (word) => word.toLowerCase());
      return `${due < new Date(new Date().toDateString()) ? "was due" : "due"} ${words}`;
    }
    return row.kind === "action" ? `from ${noteNamePlain(row.title) || "a meeting"}, ${day(moment({ kind: "meeting", at: row.at }))}` : row.note_title ? `from ${noteNamePlain(row.note_title)}` : "";
  }

  /** A thing owed: its words open where it was said, Done settles it with Undo. */
  function owedRow(page, row) {
    const words = link(row.text, "Open where this was said", () => open(row));
    const what = el("div", "contact-story-what", words, el("p", "muted", dueWords(row)));
    const done = smallButton("Done", `Done: ${row.text}`, async () => {
      const put = settle(row);
      const go = (state, again) => async () => {
        await put(state, again);
        await refresh(page.id);
      };
      done.disabled = true;
      try {
        await go(true)();
      } catch (error) {
        done.disabled = false;
        return toast(error.message, true);
      }
      offerUndo("Marked it done", "Marked it done.", go(false), go(true, true));
    });
    return el("div", "contact-owed", what, done);
  }

  /** The two lists, each only when it holds something. */
  const owed = (page) => [["You owe them", page.brief.owe], ["They owe you", page.brief.owed]]
    .filter(([, rows]) => rows.length)
    .map(([title, rows]) => part(title, ...rows.map((row) => owedRow(page, row))));

  const part = (title, ...held) => el("section", "contact-part", el("h3", "contact-part-title", title), ...held);

  // ---- the page before you meet -----------------------------------------------------------------------------

  /** Everything on screen about them, read again: this page, and theirs under it. */
  async function refresh(id) {
    const page = await on.redraw(id);
    if (shown?.id === id && page) shown.draw(page);
  }

  function lastTime(page) {
    const { last, meeting } = page.brief;
    const rows = [last, meeting].filter(Boolean).map((row) => {
      const what = el("div", "contact-story-what");
      if (row.title) what.append(link(noteNamePlain(row.title), "Open it", () => open(row)));
      if (row.said) what.append(el("p", "", row.said));
      for (const [word, list] of [["Decided", row.decided], ["Still open", row.left]]) {
        if (list.length) what.append(el("p", "muted", `${word}:`), el("ul", "contact-list", ...list.map((text) => el("li", "", text))));
      }
      return el("div", "contact-story-row", el("span", "contact-story-day", shortDay(moment(row))), what);
    });
    return rows.length ? part("Last time", ...rows) : null;
  }

  function raising(page, off) {
    const rows = page.brief.raise.map((point) => {
      const box = Object.assign(document.createElement("input"), { type: "checkbox", checked: !off.has(point.text) });
      box.addEventListener("change", () => off[box.checked ? "delete" : "add"](point.text));
      const words = el("label", "contact-point", box, el("span", "", point.text));
      const row = el("div", "contact-owed", words);
      if (!point.own) row.append(link(`from ${noteNamePlain(point.title) || "a note"}`, "Open this note", () => open({ entry_id: point.entry_id })));
      else {
        const x = smallButton("ph:x", `Take off “${point.text}”`, () => dropPoint(page, point));
        x.classList.add("icon-only", "quiet");
        row.append(x);
      }
      return row;
    });
    const hint = rows.length ? el("p", "muted", "The ticked ones become the agenda.") : null;
    return part("Worth raising", ...(hint ? [hint] : []), ...rows, ...(page.brief.keeps ? [addPoint(page)] : []));
  }

  const point = (id, method, body) => apiJson(`/contacts/${id}/raise`, { method, body: JSON.stringify(body) });

  async function keepPoint(page, text) {
    let made = null;
    const add = async () => {
      //: Once undone, the note that went with its only point comes back rather than a new one.
      made = await point(page.id, "POST", { text, entry_id: made?.entry_id });
      await refresh(page.id);
    };
    const drop = async () => {
      await point(page.id, "DELETE", { text: made.text, entry_id: made.entry_id });
      await refresh(page.id);
    };
    await add();
    if (!made.added) return toast("It is on the list already.");
    offerUndo("Added something to raise", `Kept in your note “${made.title}”.`, drop, add);
  }

  async function dropPoint(page, { text, entry_id }) {
    let line = null;
    const drop = async () => {
      //: The line as it was written, its link too, and where: what Undo puts back.
      ({ text, line } = await point(page.id, "DELETE", { text, entry_id }));
      await refresh(page.id);
    };
    const add = async () => {
      ({ entry_id } = await point(page.id, "POST", { text, line, entry_id }));
      await refresh(page.id);
    };
    try {
      await drop();
    } catch (error) {
      return toast(error.message, true);
    }
    offerUndo("Took off something to raise", "Taken off.", add, drop);
  }

  function addPoint(page) {
    const input = Object.assign(el("textarea", "prop-value sentence"), { rows: 1, maxLength: 500, placeholder: "Something else to bring up", id: "contact-raise" });
    input.setAttribute("aria-label", input.placeholder);
    const add = smallButton("Add", "Add it to the list", () => {});
    add.type = "submit";
    const form = el("form", "contact-quick", input, add);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (!text) return input.focus();
      add.disabled = true;
      try {
        await keepPoint(page, text);
        $("contact-raise")?.focus();
      } catch (error) {
        toast(error.message, true);
      }
      add.disabled = false;
    });
    return form;
  }

  const knownWords = (page) => page.fields.filter((f) => f.value).map(({ label, value }) => (label ? `${label}: ${value}` : value));

  function aboutThem(page) {
    const rows = [];
    //: First what is a fact to have in mind in the room: an allergy, a company, who their children are.
    for (const words of knownWords(page)) rows.push(el("p", "contact-words", words));
    if (page.description) rows.push(el("p", "contact-words", page.description));
    for (const note of page.brief.lately) {
      const what = el("div", "contact-story-what", link(noteNamePlain(note.title) || "Untitled note", "Open this note", () => open(note)));
      if (note.passage) what.append(el("p", "muted", note.passage));
      rows.push(el("div", "contact-story-row", el("span", "contact-story-day", shortDay(parseServerTime(note.at))), what));
    }
    return rows.length ? part("About them", ...rows) : null;
  }

  const forMeeting = (page) => {
    const { next } = page.brief;
    return next ? [next.text, said(next).replace(/^on /, ""), next.location].filter(Boolean).join(", ") : "Nothing planned yet";
  };

  /** The points still ticked, as the agenda of the meeting it is for: one already written is added to and opened. */
  async function startMeeting(page, off, close) {
    const agenda = page.brief.raise.map((row) => row.text).filter((text) => !off.has(text));
    const { next } = page.brief;
    if (next?.kind === "meeting") {
      const lines = agenda.map((text) => `- ${text}`);
      if (lines.length) {
        try {
          const { content: before } = await apiJson(`/entries/${next.id}`);
          const { content: after } = await apiJson(`/entries/${next.id}/meeting/append`, { method: "POST", body: JSON.stringify({ section: "Agenda", lines }) });
          pushEntryPutUndo(next.id, `Added ${nounCount(lines.length, "point")} to the agenda`, { content: before }, { content: after });
        } catch (error) {
          return toast(error.message, true);
        }
      }
      close();
      on.leave();
      return openMeetingSheet(next.id);
    }
    close();
    on.leave();
    openNewMeeting({ title: next?.text || "", people: [page.name], agenda, when: next ? toLocalInputValue(moment(next)) : "" });
  }

  /** The same page as plain headings and lists, for paper. */
  async function printBrief(page, off) {
    if (!(await ensureModule("printer"))) return lazyLoadFailed("Printing");
    const title = `Before you meet ${page.name}`;
    const list = (rows) => el("ul", "", ...rows.map((text) => el("li", "", text)));
    const paper = el("article", "", el("h1", "", title), el("p", "", forMeeting(page)));
    const { owe, owed: theirs, last, meeting, raise } = page.brief;
    const held = [last, meeting].filter(Boolean);
    const add = (name, rows) => rows.length && paper.append(el("h2", "", name), list(rows));
    add("You owe them", owe.map((row) => row.text));
    add("They owe you", theirs.map((row) => row.text));
    add("Last time", held.flatMap((row) => [[day(moment(row)), row.title && noteNamePlain(row.title), row.said].filter(Boolean).join(": "), ...row.decided.map((text) => `Decided: ${text}`), ...row.left.map((text) => `Still open: ${text}`)]));
    add("Worth raising", raise.map((row) => row.text).filter((text) => !off.has(text)));
    add("About them", [...knownWords(page), page.description, ...page.brief.lately.map((note) => [noteNamePlain(note.title), note.passage].filter(Boolean).join(": "))].filter(Boolean));
    return printDialog({ heading: "Print one page", without: ["comments", "suggestions", "tasks", "links"], live: () => paper, facts: () => ({ title }) });
  }

  async function openBrief(id) {
    const page = await apiJson(`/contacts/${id}`).catch((error) => void toast(error.message, true));
    if (!page || shown) return;
    const off = new Set();
    let now = page;
    openSheet({
      label: `Before you meet ${first(page)}`,
      sub: forMeeting(page),
      name: "contact-brief",
      onClose: () => (shown = null),
      build: (card, close) => {
        card.classList.add("inbox-card", "contact-card", "contact-brief");
        const body = el("div", "inbox-body");
        body.setAttribute("data-holds-notebook", "");
        const draw = (fresh) => {
          now = fresh;
          card.querySelector(".sheet-sub").textContent = forMeeting(now);
          const nothing = Object.values(now.brief).every((held) => !held || !held.length) && !now.brief.last;
          body.replaceChildren(...[
            nothing ? el("p", "muted", `Nothing is waiting between you and ${first(now)}. What you add below becomes the agenda.`) : null,
            ...owed(now), raising(now, off), lastTime(now), aboutThem(now),
          ].filter(Boolean));
        };
        shown = { id, draw, close };
        draw(page);
        const print = smallButton("Print one page", "On paper, or as a PDF", () => printBrief(now, off));
        const start = smallButton(page.brief.next?.kind === "meeting" ? "Open the meeting" : "Start meeting", "With the ticked points as its agenda", () => startMeeting(now, off, close), false);
        start.classList.add("accent");
        start.id = "contact-brief-start";
        card.append(body, el("div", "row right space-dialog-actions", print, start));
      },
    });
  }

  ContactPage.brief = { first, moment, shortDay, clock, link, part, says, owed, open: openBrief };
})();
