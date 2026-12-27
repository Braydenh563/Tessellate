// date-field.js: the panel of a date or time field (UI_MODERNISATION_PLAN
// Phase 12 decision 5; DESIGN.md, "A date or a time in a form"). A lazy piece
// (lazy-entries.js `LAZY_MODULES.dateField`): `enhanceDateField` in sheets-selects.js
// draws the face at boot and loads this on the first press. The panel is the
// help popover shell with the Timeline month pop's grid, or the day's times
// every 15 minutes in the person's clock; a typed phrase is read by
// `ai/when` (`POST /reminders/when`); Today or Now, and Clear.

(() => {
  const DATE_FIELD_DAY = 86400000;
  const dateFieldKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const dateFieldShift = (key, days) => dateFieldKey(new Date(new Date(`${key}T12:00:00`).getTime() + days * DATE_FIELD_DAY));

  //: The open panel's keys: Escape back to the opener; arrows, Home, End and Page keys move by day, week and month over
  //: the month grid, and by one or a row of four over the times. Out of dateFieldWire so it stays inside its size seed.
  function dateFieldKeydown(event, panel, opener, isTime, render) {
    if (event.key === "Escape") { opener.focus(); return; }
    //: Tab off either end goes back to the field's face; the panel is drawn on the page, so the body came next.
    //: A month on the page itself (beside the Reminders list) has no face to go back to: Tab goes on through the page.
    if (event.key === "Tab") {
      if (!opener) return;
      const stops = [...panel.querySelectorAll("input, button")].filter((el) => !el.disabled && el.tabIndex >= 0);
      if (event.target !== stops.at(event.shiftKey ? 0 : -1)) return;
      event.preventDefault();
      closeHelpPopovers();
      opener.focus();
      return;
    }
    const current = document.activeElement?.closest?.(".timeline-monthday");
    const times = isTime || current?.classList.contains("dt-time");
    if (!current || !panel.contains(current)) return;
    const key = current.dataset.key;
    if (times) {
      const all = [...panel.querySelectorAll(".dt-time")];
      const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -4, ArrowDown: 4 };
      if (!(event.key in moves)) return;
      event.preventDefault();
      const next = all[Math.max(0, Math.min(all.length - 1, all.indexOf(current) + moves[event.key]))];
      for (const time of all) time.tabIndex = time === next ? 0 : -1;
      next.focus();
      return;
    }
    const weekday = (new Date(`${key}T00:00:00`).getDay() + 6) % 7;
    const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -weekday, End: 6 - weekday };
    let target = null;
    if (event.key in moves) target = dateFieldShift(key, moves[event.key]);
    else if (event.key === "PageUp" || event.key === "PageDown") {
      const d = new Date(`${key}T12:00:00`);
      d.setMonth(d.getMonth() + (event.key === "PageUp" ? -1 : 1));
      target = dateFieldKey(d);
    }
    if (!target) return;
    event.preventDefault();
    if (target.slice(0, 7) === key.slice(0, 7)) {
      for (const day of panel.querySelectorAll(".timeline-monthday")) day.tabIndex = day.dataset.key === target ? 0 : -1;
      panel.querySelector(`[data-key="${target}"]`)?.focus();
    } else render(`${target.slice(0, 7)}-01`, target);
  }

  const dateFieldButton = (text, title, run, cls = "ghost small") => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = cls;
    setLabel(b, text);
    if (title) { b.title = title; b.setAttribute("aria-label", title); }
    b.addEventListener("click", run);
    return b;
  };

  //: **One month**: its head (earlier, the name, later) and its grid of days, for the field's panel and for the month
  //: beside the Reminders list (reminder-month.js). `mark(button, key)` dresses a day; `onDay` and `onMonth` say what was pressed.
  function dateFieldMonth(month, { focusKey = null, picked = "", min = "", max = "", onDay, onMonth, mark = null }) {
    const today = dateFieldKey(new Date());
    const first = new Date(`${month}T00:00:00`);
    const count = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
    const title = document.createElement("span");
    title.className = "timeline-monthpop-title";
    title.setAttribute("role", "status");
    title.textContent = first.toLocaleDateString(undefined, { month: "long", year: "numeric" });
    const step = (n) => dateFieldKey(new Date(first.getFullYear(), first.getMonth() + n, 1));
    const head = document.createElement("div");
    head.className = "timeline-monthpop-head";
    head.append(
      dateFieldButton("ph:caret-left", "Earlier month", () => onMonth(step(-1)), "ghost small icon-only"),
      title,
      dateFieldButton("ph:caret-right", "Later month", () => onMonth(step(1)), "ghost small icon-only"),
    );
    const grid = document.createElement("div");
    grid.className = "timeline-monthpop-grid";
    grid.setAttribute("role", "group");
    grid.setAttribute("aria-label", title.textContent);
    for (let i = 0; i < 7; i += 1) {
      const name = document.createElement("span");
      name.className = "timeline-monthpop-dow";
      name.setAttribute("aria-hidden", "true");
      name.textContent = new Date(2024, 0, 1 + i).toLocaleDateString(undefined, { weekday: "narrow" });
      grid.appendChild(name);
    }
    for (let i = (first.getDay() + 6) % 7; i > 0; i -= 1) grid.appendChild(document.createElement("span"));
    const ym = month.slice(0, 7);
    const stop = focusKey?.startsWith(ym) ? focusKey : picked.startsWith(ym) ? picked : today.startsWith(ym) ? today : `${ym}-01`;
    for (let n = 0; n < count; n += 1) {
      const key = dateFieldShift(month, n);
      const day = dateFieldButton(String(n + 1), "", () => onDay(key), "ghost small timeline-monthday");
      day.dataset.key = key;
      day.disabled = Boolean((min && key < min) || (max && key > max));
      day.classList.toggle("is-today", key === today);
      day.classList.toggle("is-in-strip", key === picked);
      day.setAttribute("aria-pressed", key === picked ? "true" : "false");
      day.setAttribute("aria-label", new Date(`${key}T00:00:00`).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" }));
      day.tabIndex = key === stop ? 0 : -1;
      mark?.(day, key);
      grid.appendChild(day);
    }
    return [head, grid];
  }

  //: The days asked for most, one press each; "Next week" is its Monday.
  function dateFieldPresets(input, pick) {
    const now = new Date();
    const today = dateFieldKey(now);
    const row = document.createElement("div");
    row.className = "date-presets";
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", "Quick days");
    const days = input.max && input.max.slice(0, 10) <= today
      ? [["Today", today], ["Yesterday", dateFieldShift(today, -1)], ["A week ago", dateFieldShift(today, -7)]]
      : [["Today", today], ["Tomorrow", dateFieldShift(today, 1)], ["Next week", dateFieldShift(today, 7 - ((now.getDay() + 6) % 7))]];
    for (const [words, key] of days) {
      const b = dateFieldButton(words, "", () => pick(key));
      b.disabled = !!((input.min && key < input.min.slice(0, 10)) || (input.max && key > input.max.slice(0, 10)));
      row.append(b);
    }
    return row;
  }

  //: The one reader of typed dates and times: `{date, time}`, or a 422 with the words to say.
  function dateFieldRead(text, past = false, options = {}, day = null) {
    return apiJson("/reminders/when", {
      method: "POST",
      body: JSON.stringify({ text, tz_offset_minutes: -new Date().getTimezoneOffset(), past, day }),
      ...options,
    });
  }

  //: The typed field on top: Enter has `ai/when` read the words and `take` set what it found. `shown` gives the day the
  //: field holds, which a clock typed alone keeps.
  function dateFieldTyped(placeholder, take, past, shown) {
    const typed = document.createElement("input");
    typed.type = "text";
    typed.placeholder = placeholder;
    typed.setAttribute("aria-label", placeholder);
    const status = document.createElement("p");
    status.className = "status";
    status.setAttribute("role", "status");
    typed.addEventListener("keydown", async (event) => {
      if (event.key !== "Enter" || !typed.value.trim()) return;
      event.preventDefault();
      try {
        take(await dateFieldRead(typed.value.trim(), past, {}, shown() || null));
      } catch (error) {
        status.textContent = error.message || "I couldn't read a date or time from that.";
      }
    });
    const wrap = document.createElement("div");
    wrap.append(typed, status);
    return wrap;
  }

  function dateFieldWire(input, opener, panel, label, isTime) {
    //: A `datetime-local` field (the meeting dialog's When, a reminder's due) is this same panel: the month grid, then the
    //: day's times. A day sets the date and keeps the time; a time sets the time and closes. Value stays `YYYY-MM-DDTHH:MM`.
    const both = input.type === "datetime-local";
    const hhmm = (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
    //: A day picked before any time: the hour to come today, nine o'clock on another day, never this minute of the clock.
    const ownTime = (day) => (day && day !== dateFieldKey(new Date()) ? "09:00" : hhmm(new Date(Math.min(Date.now() + 3600000, new Date().setHours(23, 0)))).replace(/..$/, "00"));
    const stamp = (day, time) => `${day || dateFieldKey(new Date())}T${time || input.value.slice(11, 16) || ownTime(day)}`;
    const commit = (value) => {
      input.value = value;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      closeHelpPopovers();
      opener.focus();
    };
    const pickDay = (key) => {
      input.value = stamp(key);
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      render(`${key.slice(0, 7)}-01`, key);
      showTimes(true);
    };
    //: The times stand at the chosen one, and once a day is picked in sight: the time is what is asked next.
    const showTimes = (inSight = false) => {
      const times = panel.querySelector(".dt-times");
      const chosen = times?.querySelector('[tabindex="0"]');
      if (chosen) times.scrollTop = chosen.offsetTop - times.firstElementChild.offsetTop;
      if (inSight) times?.scrollIntoView({ block: "nearest" });
    };
    //: A field that ends today or before is of days gone by: "1 june" is the last one, and no day in it looks over and done.
    const gone = () => input.type === "date" && Boolean(input.max) && input.max <= dateFieldKey(new Date());
    const typedRow = () => dateFieldTyped(
      both ? "Type a day and time, like friday 3pm" : isTime ? "Type a time, like 3pm" : gone() ? "Type a day, like last friday" : "Type a day, like next friday",
      (at) => commit(both ? stamp(at.date, at.time) : isTime ? at.time : at.date),
      gone(),
      () => both && input.value.slice(0, 10),
    );
    const render = (month, focusKey) => {
      const parts = dateFieldMonth(month, {
        focusKey,
        picked: input.value.slice(0, 10),
        min: input.min.slice(0, 10),
        max: input.max.slice(0, 10),
        onDay: (key) => (both ? pickDay(key) : commit(key)),
        onMonth: (first) => render(first, null),
        mark: (day, key) => day.classList.toggle("is-past", !gone() && key < dateFieldKey(new Date())),
      });
      panel.replaceChildren(typedRow(), dateFieldPresets(input, both ? pickDay : commit), ...parts, ...(both ? [timeGrid()] : []), foot());
      if (focusKey) panel.querySelector(`[data-key="${focusKey}"]`)?.focus({ preventScroll: true });
    };
    const timeGrid = () => {
      const grid = document.createElement("div");
      grid.className = "timeline-monthpop-grid dt-times";
      grid.setAttribute("role", "group");
      grid.setAttribute("aria-label", both ? `${label} time` : label);
      const picked = input.value.slice(both ? 11 : 0, both ? 16 : 5);
      for (let minutes = 0; minutes < 1440; minutes += 15) {
        const value = `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
        const b = dateFieldButton(dateFieldFace(value, true), "", () => commit(both ? stamp(input.value.slice(0, 10), value) : value), "ghost small timeline-monthday dt-time");
        b.dataset.key = value;
        b.classList.toggle("is-in-strip", value === picked);
        b.setAttribute("aria-pressed", value === picked ? "true" : "false");
        b.tabIndex = -1;
        grid.appendChild(b);
      }
      //: One Tab stop among the 96: the chosen time, or nine o'clock.
      (grid.querySelector('[aria-pressed="true"]') || grid.querySelector('[data-key="09:00"]')).tabIndex = 0;
      return grid;
    };
    const renderTimes = () => panel.replaceChildren(typedRow(), timeGrid(), foot());
    const foot = () => {
      const row = document.createElement("div");
      row.className = "timeline-monthpop-head date-foot";
      const now = new Date();
      //: A day field's Today is a preset above; a time's Now is here.
      if (isTime || both) row.append(dateFieldButton("Now", "", () => commit(both ? stamp(dateFieldKey(now), hhmm(now)) : hhmm(now))));
      if (!input.required) row.append(dateFieldButton("Clear", "", () => commit("")));
      return row;
    };
    panel.classList.add("date-pop");
    wireHelpPopover(opener, panel);
    //: Filled as it opens, from wireHelpPopover's `_beforeOpen` (INBOX 1742): a click listener on the opener never ran
    //: once every popover trigger's press was read by one capture listener on the document (perf audit 1108 P4).
    panel._beforeOpen = () => {
      if (isTime) renderTimes();
      else render(`${(input.value || dateFieldKey(new Date())).slice(0, 7)}-01`, null);
      showTimes();
      setTimeout(() => {
        const at = panel.querySelector('.timeline-monthday[tabindex="0"], .timeline-monthday[aria-pressed="true"]');
        if (at) { at.focus({ preventScroll: true }); at.scrollIntoView?.({ block: "nearest" }); }
        else panel.querySelector(".timeline-monthday")?.focus({ preventScroll: true });
      }, 0);
    };
    panel.addEventListener("keydown", (event) => dateFieldKeydown(event, panel, opener, isTime, render));
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { dateFieldWire });
  //: The month beside the Reminders list is the same grid with the same keys, and no shared name of its own.
  Object.assign(dateFieldWire, { month: dateFieldMonth, keydown: dateFieldKeydown, key: dateFieldKey, read: dateFieldRead });
})();
