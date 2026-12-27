// dates-ahead.js: the days your notes name that nobody will remind you of ("Passport expires 3 March 2027"): under the
// reminders, and on the Dashboard in their last week (`GET /reminders/noted`, ai/dates_ahead.py). One press makes the
// reminder the server worked out, "Not this one" is remembered, and with nothing to come nothing is drawn. Lazy.

(() => {
  const FEW = 5;
  const MOST = 200;
  let all = false;
  let turn = 0;
  let press = -1; // the button pressed, by its place: focus goes to the one now there

  const localDay = (iso) => {
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d);
  };

  const mark = () => Object.assign(document.createElement("i"), { className: "ph ph-calendar-dots date-ahead-mark", ariaHidden: "true" });

  /** "Thu, Jan 14 · in 3 weeks", with the clock where the note says one, and the month alone where it says no more. */
  function when(date, now = new Date()) {
    if (date.precision === "month") return clockOptions.day(localDay(date.on), { month: "long", year: "numeric" });
    const away = Math.round((localDay(date.on) - new Date(now.getFullYear(), now.getMonth(), now.getDate())) / 86400000);
    const far = relativeDays(away);
    const day = (iso) => clockOptions.day(localDay(iso), { weekday: "short", day: "numeric", month: "short" });
    const said = date.at ? reminderDueText(date.at) : date.until ? `${day(date.on)} to ${day(date.until)}` : day(date.on);
    if (!date.key.startsWith("repeat:")) return `${said} · ${far}`;
    return `${date.repeats[0].toUpperCase()}${date.repeats.slice(1)} · next ${said} · ${far}`;
  }

  /** What the button will do, said before it is pressed. */
  function rings({ remind, repeats }) {
    const early = remind.alert_minutes ? ", and an hour before" : "";
    return `Remind me ${reminderDueText(remind.due_at)}${early}${repeats && `, then ${repeats}`}`;
  }

  const buttons = () => [...($("dates-ahead")?.querySelectorAll(".entry-actions > button") || [])];

  async function remind(date, button) {
    button.disabled = true;
    press = buttons().indexOf(button);
    try {
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify(date.remind) });
      reminderMadeUndo(made);
      toast(`Reminder set: ${reminderDueText(made.due_at)}${date.repeats && `, then ${date.repeats}`}.`);
      loadReminders();
    } catch (error) {
      button.disabled = false;
      toast(error.message, true);
    }
  }

  async function notThis(date) {
    const send = (undo) => apiJson("/reminders/noted/not-now", { method: "POST", body: JSON.stringify({ key: date.key, undo }) }).then(() => onReminders(true));
    try {
      await send(false);
    } catch (error) {
      return toast(error.message, true);
    }
    offerUndo("Set a date aside", `${date.text} will not be listed again.`, () => send(true), () => send(false));
  }

  function row(date) {
    const li = document.createElement("li");
    const line = document.createElement("div");
    line.className = "entry-meta";
    const main = document.createElement("div");
    main.className = "reminder-main";
    const words = Object.assign(document.createElement("span"), { className: "reminder-text", textContent: date.text });
    const facts = document.createElement("div");
    facts.className = "entry-links reminder-facts";
    const open = () => openThing("note", date.entry_id);
    //: A one-line note is its own name: said twice it only made the row longer.
    const same = date.note_title.toLowerCase().includes(date.text.toLowerCase());
    const note = chip(same ? "Open the note" : `Note: ${date.note_title}`, "link", open);
    note.title = `Open “${date.note_title}”`;
    facts.append(Object.assign(document.createElement("span"), { className: "entry-date", textContent: when(date) }), note);
    main.append(words, facts);
    const actions = document.createElement("span");
    actions.className = "entry-actions";
    const ask = smallButton("ph:bell Remind me", rings(date), () => remind(date, ask));
    ask.setAttribute("aria-label", `Remind me: ${date.text}`);
    const menu = kebabMenu(
      [
        { label: `${thingIcon("note")} Open the note`, run: open },
        { label: "ph:x Not this one", title: "Do not list this date again", run: () => notThis(date) },
      ],
      `Actions for “${date.text}”`
    );
    actions.append(ask, menu);
    line.append(mark(), main, actions);
    li.append(line);
    return li;
  }

  function section(found) {
    const box = document.createElement("section");
    box.id = "dates-ahead";
    const head = document.createElement("h3");
    head.className = "reminder-group-head";
    head.append(
      Object.assign(document.createElement("span"), { textContent: "In your notes, no reminder yet" }),
      Object.assign(document.createElement("span"), { className: "group-count", textContent: found.total })
    );
    const list = document.createElement("ul");
    list.className = "entry-list";
    list.append(...found.dates.slice(0, all ? undefined : FEW).map(row));
    box.append(head, list);
    if (found.total > list.children.length) {
      box.append(smallButton(`Show all ${found.total}`, "Every date to come in your notes", () => {
        all = true;
        press = FEW; // the first of those it brings
        onReminders(true);
      }));
    }
    return box;
  }

  function place(box) {
    //: Under what is still to do, over what is done.
    const done = document.querySelector('#reminder-groups > ul[data-group="Done recently"]')?.previousElementSibling;
    if (done) done.before(box);
    else $("reminder-groups").append(box);
  }

  /** Draws the section on the Reminders page, or takes it away (`show` false: a search, or the done list). */
  async function onReminders(show, ticked) {
    //: The repeats ticked, under Done: called from here so the eager list pays for one lazy call, not two.
    if (ticked) lazyScript("/js/reminder-edit.js").then((ok) => ok && loadReminders.rolled(...ticked));
    const mine = ++turn;
    const shown = $("dates-ahead");
    if (!show) return shown?.remove();
    if (shown) place(shown);
    const found = await apiJson(`/reminders/noted?limit=${MOST}`, { silent: true }).catch(() => null);
    if (mine !== turn || !found) return;
    //: The month beside the list marks these days too (reminder-month.js).
    appState.set("datesNoted", found.dates);
    $("dates-ahead")?.remove();
    if (!found.total) return;
    place(section(found));
    if (press >= 0) buttons().at(Math.min(press, buttons().length - 1))?.focus();
    press = -1;
  }

  /** Those within a week, for the Dashboard's Reminders widget: not what repeats, which would stand there every week. */
  async function soon(days = 7) {
    const until = Date.now() + days * 86400000;
    const found = await apiJson(`/reminders/noted?limit=${FEW}&repeats=false`, { silent: true }).catch(() => null);
    return (found?.dates || []).filter((date) => date.precision !== "month" && localDay(date.on) <= until);
  }

  /** The widget's row, its day said as the rows above it say theirs, under the calendar mark a date has in place of a box. */
  function widgetRow(ul, date) {
    const day = date.at ? dashDueWords(date.at) : dashDueWords(localDay(date.on).toISOString()).split(",")[0];
    const open = () => openThing("note", date.entry_id);
    dashActionRow(ul, { title: date.text, meta: `${day}, no reminder yet`, hint: "Open the note", onOpen: open, thumb: mark() });
  }

  /** A day written again moved the reminder made from it: said, with the way back. */
  function followed({ id, text, was, due_at }) {
    const at = (due) => () => apiJson(`/reminders/${id}`, { method: "PUT", body: JSON.stringify({ due_at: due, restore: true }) }).then(() => loadReminders());
    const back = () => at(was)().then(() => pushUndo("Kept the old time", at(due_at), at(was))).catch((error) => toast(error.message, true));
    toastAction(`Its reminder moved too: ${text}, ${reminderDueText(due_at)}.`, "Keep the old time", back);
  }

  window.datesAhead = { when, widgetRow, rings, soon, onReminders, followed };
})();
