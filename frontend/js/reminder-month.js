// reminder-month.js: the month under the add form on the Reminders tab (DESIGN.md, "A page that adds one kind of
// thing to a list it shows"), from 1100, where the form is a rail. A dot on each day that has an open reminder, an
// open ring on one only a note names (dates-ahead.js); a day pressed is listed under the grid, with Add for that day. Only the open reminders already read
// (`appState`'s slice) are drawn: it asks the server for nothing. Lazy (`LAZY_MODULES.reminderMonth`), after the page.

(() => {
  const box = document.getElementById("reminder-month");
  if (!box) return;
  const dayKey = dateFieldWire.key;
  const wide = matchMedia("(min-width: 1100px)");
  //: The blended design shows the month after it too, until a day is pressed: then that day stands there.
  const blended = document.documentElement.dataset.design === "blend";
  const state = { month: "", picked: dayKey(new Date()), today: dayKey(new Date()), drawn: "" };
  state.month = `${state.picked.slice(0, 7)}-01`;

  //: Where the form is a rail on the page, the page's one filled button is New reminder, last in the bar as on every page
  //: (DESIGN.md, "One main action per view"); in the sheet the form's own Add is the sheet's, and filled.
  const dressAdds = () => ["reminder-magic-add", "reminder-add"].forEach((id) => $(id).classList.toggle("ghost", wide.matches));
  wide.addEventListener("change", dressAdds);
  dressAdds();

  const dayName = (key, options) => new Date(`${key}T00:00:00`).toLocaleDateString(undefined, options);
  //: The days the notes name with no reminder yet, as the list beside the month has them; a month is no day.
  const notedRows = () => (appState.get("datesNoted") || []).filter((date) => date.precision !== "month");
  const openRows = () => (appState.get("reminders") || []).filter((r) => !r.done && r.due_at);

  function byDay(rows, keyOf) {
    const days = new Map();
    for (const row of rows) {
      const key = keyOf(row);
      days.set(key, [...(days.get(key) || []), row]);
    }
    return days;
  }

  //: What a day with nothing on it says. Today also answers the next question, whether anything is coming.
  function quietWords(rows, noted) {
    if (state.picked < state.today) return "Nothing left open.";
    if (state.picked > state.today) return "Nothing due.";
    const now = Date.now();
    const soon = rows.some((r) => { const due = Date.parse(r.due_at); return due >= now && due <= now + 7 * 86400000; })
      || noted.some((date) => Date.parse(`${date.on}T00:00:00`) <= now + 7 * 86400000);
    return soon ? "Nothing due today." : "Nothing due in the next seven days.";
  }

  function dayLine(when, text, title, onPress) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "ghost small reminder-day-row";
    row.title = title;
    row.append(
      Object.assign(document.createElement("span"), { className: "reminder-day-time", textContent: when }),
      Object.assign(document.createElement("span"), { className: "reminder-day-words", textContent: text })
    );
    row.addEventListener("click", onPress);
    return row;
  }

  function dayRow(reminder) {
    const due = new Date(reminder.due_at);
    const whole = reminder.kind === "event" && reminder.end_at && reminderDueText.whole(due, new Date(reminder.end_at));
    const time = whole ? "All day" : due.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
    const row = dayLine(time, reminder.text, "Show in the list", () => {
      const listed = document.querySelector(`#reminder-groups li[data-id="${reminder.id}"]`);
      //: A search that hides it steps aside: the row was asked for by name.
      if (!listed) $("reminder-search").value = "";
      flashReminder(reminder.id, Boolean(listed));
    });
    row.dataset.reminder = reminder.id;
    row.classList.toggle("is-late", reminderDueText.over(reminder) < new Date());
    return row;
  }

  const notedRow = (date) => dayLine("In a note", date.text, `Open “${date.note_title}”`, () => openThing("note", date.entry_id));

  //: More options opens with the day in it; the time stays the person's to settle.
  function addFor(key) {
    revealReminderMore();
    setDue(key === state.today ? defaultDueValue() : `${key}T${presetDate.time()}`);
    $("reminder-compose").dataset.dueByHand = "1";
    $("reminder-text").focus();
  }

  function dayPanel(rows, mine, noted, mineNoted) {
    const panel = document.createElement("div");
    panel.className = "reminder-day";
    const name = document.createElement("h3");
    name.textContent = state.picked === state.today ? "Today" : dayName(state.picked, { weekday: "long", day: "numeric", month: "long" });
    panel.append(name);
    if (mine.length + mineNoted.length) panel.append(...mine.map(dayRow), ...mineNoted.map(notedRow));
    else panel.append(Object.assign(document.createElement("p"), { className: "muted", textContent: quietWords(rows, noted) }));
    if (state.picked >= state.today) {
      const add = document.createElement("button");
      add.type = "button";
      add.className = "ghost small reminder-day-add";
      setLabel(add, `ph:plus Add for ${state.picked === state.today ? "today" : dayName(state.picked, { weekday: "short", day: "numeric", month: "short" })}`);
      add.addEventListener("click", () => addFor(state.picked));
      //: The day by its hours, with the open tasks and late reminders waiting beside it (timeline-cal-fit.js).
      const plan = smallButton("ph:calendar-check Plan the day", "See this day by the hour and fit your open tasks into it", () => {
        switchTab("timeline");
        timelineCalendarCall("timelineCalendarPlan", state.picked);
      });
      const acts = document.createElement("div");
      acts.className = "reminder-day-acts";
      acts.append(add, plan);
      panel.append(acts);
    }
    return panel;
  }

  //: Where the focus is, as a selector the redrawn card can answer.
  function heldFocus() {
    const at = document.activeElement;
    if (!box.contains(at)) return "";
    if (at.dataset.key) return `[data-key="${at.dataset.key}"]`;
    if (at.dataset.reminder) return `[data-reminder="${at.dataset.reminder}"]`;
    return at.title ? `[title="${at.title}"]` : ".reminder-day-add";
  }

  function draw(focusKey = null) {
    if (!wide.matches) return;
    const now = dayKey(new Date());
    //: Past midnight "today" moves on, unless another day was picked.
    if (now !== state.today) {
      if (state.picked === state.today) Object.assign(state, { picked: now, month: `${now.slice(0, 7)}-01` });
      state.today = now;
    }
    const rows = openRows();
    const late = rows.filter((r) => new Date(r.due_at) < new Date()).length;
    const noted = notedRows();
    const sig = JSON.stringify([state.month, state.picked, state.shown, state.today, late, rows.map((r) => [r.id, r.due_at, r.text]), noted.map((date) => [date.key, date.on, date.text])]);
    if (sig === state.drawn && !focusKey) return;
    state.drawn = sig;
    const held = focusKey ? `[data-key="${focusKey}"]` : heldFocus();
    const days = byDay(rows, (row) => dayKey(new Date(row.due_at)));
    const notedDays = byDay(noted, (date) => date.on);
    const drawMonth = (month) => dateFieldWire.month(month, {
      focusKey,
      picked: blended && !state.shown ? "" : state.picked,
      onDay: (key) => { state.shown = !(state.shown && state.picked === key); state.picked = key; if (blended) state.month = `${key.slice(0, 7)}-01`; draw(key); },
      onMonth: (month) => { state.month = month; draw(); },
      mark: (day, key) => {
        const mine = days.get(key);
        day.classList.toggle("is-past", key < state.today);
        const said = notedDays.get(key);
        if (said) {
          day.classList.toggle("is-noted", !mine);
          day.setAttribute("aria-label", `${day.getAttribute("aria-label")}, ${nounCount(said.length, "date")} in your notes`);
        }
        if (!mine) return;
        day.classList.add("is-written");
        if (blended) blend.dots(day, mine);
        const over = mine.filter((r) => new Date(r.due_at) < new Date()).length;
        day.classList.toggle("is-late", over > 0);
        day.setAttribute("aria-label", `${day.getAttribute("aria-label")}, ${nounCount(mine.length, "reminder")}${over ? `, ${over} overdue` : ""}`);
      },
    });
    const after = blended && !state.shown
      ? drawMonth(dayKey(new Date(Number(state.month.slice(0, 4)), Number(state.month.slice(5, 7)), 1)))
      : [dayPanel(rows, days.get(state.picked) || [], noted, notedDays.get(state.picked) || [])];
    box.replaceChildren(...drawMonth(state.month), ...after);
    box.classList.remove("hidden");
    if (held) box.querySelector(held)?.focus({ preventScroll: true });
  }

  box.addEventListener("keydown", (event) => {
    if (event.key === "Escape") return;
    dateFieldWire.keydown(event, box, null, false, (month, key) => { state.month = month; draw(key); });
  });
  //: The time in the form's head is the way to the Clock (TIMELINE_PLAN decision 31).
  const openClock = () => ensureModule("utilities").then((ok) => (ok === false ? lazyLoadFailed("The clock") : openClockPanel("timer")));
  onSurface("reminders", () => ["reminder-clock", "reminders-open-clock"].forEach((id) => $(id).addEventListener("click", openClock)));
  appState.subscribe("reminders", () => draw());
  appState.subscribe("datesNoted", () => draw());
  wide.addEventListener("change", () => draw());
  draw();
})();
