(() => {
  // clock-panel.js: the Clock as drawn (INBOX 1551, the owner: "is there a
  // timer/stopwatch/alarm window"; redesigned 2026-12-22: "these buttons being
  // really thin is wierd with how they are layed out ... a good ui/ux redesign").
  // Lazy, after utility-tools.js, which keeps the clocks, the alarms and their
  // rules (`utilityOps`): this file only draws them and sends presses back.
  //
  // `openClockPanel(tab)` is a modeless `openSheet` (no scrim, the app stays
  // usable, `panelMovable` drags, resizes and docks it) with Timer, Stopwatch
  // and Alarm tabs; `openClockPanel.inline` draws the same into a dashboard
  // widget (INBOX 1558, 1617). Each tab holds its own clocks: the figure large,
  // one filled button with a word on it, the others beside it at the same size,
  // and removing kept in the corner, away from Pause. A repaint changes only
  // the text, the label or the arc that moved, on the shared second.
  const CLOCK_PRESETS = [5, 10, 15, 25, 45];
  const CLOCK_TABS = [["timer", "Timer"], ["stopwatch", "Stopwatch"], ["alarm", "Alarm"]];
  const CLOCK_DAYS = [[1, "Mon", "Monday"], [2, "Tue", "Tuesday"], [3, "Wed", "Wednesday"], [4, "Thu", "Thursday"], [5, "Fri", "Friday"], [6, "Sat", "Saturday"], [0, "Sun", "Sunday"]];
  //: Every drawn Clock: the popup and any dashboard widget, each with its own tabs over the one store.
  const mounts = new Set();
  const panel = { sheet: null, made: 0, minute: null };

  function openClockPanel(tab = "timer") {
    if (document.querySelector('[data-sheet="clock"]')) {
      panel.sheet?.select(tab);
      return;
    }
    openSheet({
      label: "Clock",
      name: "clock",
      variant: "corner",
      modal: false,
      build: (card) => clockPanelBuild(card, tab),
      onClose: () => {
        mounts.delete(panel.sheet);
        panel.sheet = null;
      },
    });
    //: Over Chat it stops above the message box, so Send stays pressable (L-general-4730).
    const composer = $("chat-input")?.closest(".chat-composer");
    const overlay = document.querySelector('[data-sheet="clock"]');
    const top = composer?.getBoundingClientRect().top;
    if (overlay && top && !composer.closest(".tab-page.hidden") && composer.checkVisibility() && matchMedia("(min-width: 600px)").matches) {
      overlay.style.paddingBottom = `${Math.round(window.innerHeight - top)}px`;
      overlay.querySelector(".sheet-card").style.maxHeight = `min(36rem, ${Math.round(top - 24)}px)`;
    }
  }

  function clockEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text) el.textContent = text;
    return el;
  }

  //: An icon-only button's name, as its title and its accessible name (WCAG 2.5.3).
  function clockName(button, words) {
    if (button.title === words) return;
    button.title = words;
    button.setAttribute("aria-label", words);
  }

  //: A button's face and name, written only when they change, so a second's repaint leaves focus and hover alone.
  function clockFace(button, label, name) {
    if (button.dataset.face !== label) {
      button.dataset.face = label;
      setLabel(button, label);
    }
    clockName(button, name);
  }

  function clockText(el, text) {
    if (el.textContent !== text) el.textContent = text;
  }

  //: What just happened, for a screen reader; the running figures are never announced.
  function say(message) {
    announce(message);
  }

  function clockIcon(name) {
    const icon = clockEl("i", `ph ${name}`);
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  //: The arc a lone timer drains: two circles, the arc's offset the only thing that changes.
  function clockRing() {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 100 100");
    svg.setAttribute("class", "clock-ring");
    svg.setAttribute("aria-hidden", "true");
    const circle = (cls) => {
      const c = document.createElementNS(ns, "circle");
      for (const [k, v] of [["cx", "50"], ["cy", "50"], ["r", "46"], ["pathLength", "100"], ["class", cls]]) c.setAttribute(k, v);
      svg.append(c);
      return c;
    };
    circle("clock-ring-track");
    return { svg, arc: circle("clock-ring-fill") };
  }

  //: A card's head: the clock's name, and the cross that removes it, away from Pause.
  function clockHead(onRemove) {
    const head = clockEl("div", "clock-item-head");
    const name = clockEl("h3", "clock-name");
    const remove = smallButton("ph:x", "Stop", onRemove);
    remove.classList.add("quiet", "clock-remove");
    head.append(name, remove);
    return { head, name, remove };
  }

  function clockActions(...buttons) {
    const row = clockEl("div", "clock-actions");
    row.append(...buttons);
    return row;
  }

  function toggleClock(clock, label) {
    if (clock.paused != null) {
      utilityOps.play(clock);
      say(`${label} resumed`);
    } else {
      utilityOps.pause(clock);
      say(`${label} paused at ${utilityOps.text(utilityOps.seconds(clock))}`);
    }
  }

  //: A stopwatch's laps and time are work: Reset offers them back.
  function resetClock(clock, label) {
    const held = utilityOps.seconds(clock);
    const laps = clock.laps ? [...clock.laps] : null;
    const at = clock.paused;
    utilityOps.reset(clock);
    say(`${label} reset`);
    if (clock.kind !== "stopwatch" || (!laps && !held)) return;
    const back = (to, kept) => () => {
      const live = utilityOps.clocks.find((c) => c.id === clock.id);
      if (!live) return;
      live.paused = to;
      if (kept) live.laps = [...kept];
      else delete live.laps;
      utilityOps.changed();
    };
    offerUndo("Reset stopwatch", "Stopwatch reset.", back(at, laps), back(0, null));
  }

  // --- timers ----------------------------------------------------------------------

  function timerItem(id) {
    const find = () => utilityOps.clocks.find((c) => c.id === id);
    const el = clockEl("li", "clock-item is-timer");
    el.dataset.clock = id;
    const { head, name, remove } = clockHead(() => utilityOps.stop(find()));
    const face = clockEl("div", "clock-face");
    const ring = clockRing();
    const figure = clockEl("div", "clock-figure");
    const time = clockEl("span", "clock-time");
    time.setAttribute("role", "timer");
    const sub = clockEl("span", "muted clock-sub");
    figure.append(time, sub);
    face.append(ring.svg, figure);
    const bar = clockEl("div", "clock-bar");
    bar.setAttribute("aria-hidden", "true");
    const fill = clockEl("span", "clock-bar-fill");
    bar.append(fill);
    //: The quiet button: another minute while it runs, back to its length while it is held.
    const side = smallButton("ph:plus 1 min", "Add a minute", () => {
      const clock = find();
      if (!clock) return;
      if (clock.paused != null) return resetClock(clock, `${clock.name} timer`);
      utilityOps.addMinute(clock);
      say(`A minute added to the ${clock.name} timer`);
    });
    side.classList.add("clock-side");
    const main = smallButton("ph:pause Pause", "Pause", () => {
      const clock = find();
      if (clock) toggleClock(clock, `${clock.name} timer`);
    }, false);
    main.classList.add("clock-main");
    el.append(head, face, bar, clockActions(side, main));
    //: `compact`: two or more in the list, so a short card with quiet buttons beside the time.
    const paint = (clock, ringed, compact) => {
      el.classList.toggle("is-compact", compact);
      main.classList.toggle("ghost", compact);
      const paused = clock.paused != null;
      const label = `${clock.name} timer`;
      //: A short card drops " timer": the tab says it, and the name was cut to "5 minute ti..." at 390.
      clockText(name, compact ? clock.name : label);
      if (name.title !== label) name.title = label;
      clockText(time, utilityOps.text(utilityOps.seconds(clock)));
      clockText(sub, paused ? "Paused" : `Ends ${new Date(clock.end).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() })}`);
      el.classList.toggle("is-paused", paused);
      face.classList.toggle("has-ring", ringed);
      bar.classList.toggle("hidden", ringed);
      const left = Math.max(0, Math.min(1, (utilityOps.seconds(clock) * 1000) / (clock.len || 1)));
      const offset = String(Math.round((1 - left) * 1000) / 10);
      if (ring.arc.getAttribute("stroke-dashoffset") !== offset) {
        ring.arc.setAttribute("stroke-dashoffset", offset);
        fill.style.transform = `scaleX(${left.toFixed(3)})`;
      }
      //: A short card's buttons are words alone: with icons they left a long time no room at 360.
      const run = compact ? (paused ? "Resume" : "Pause") : paused ? "ph:play Resume" : "ph:pause Pause";
      const spare = paused ? (compact ? "Reset" : "ph:arrow-counter-clockwise Reset") : compact ? "+1 min" : "ph:plus 1 min";
      clockFace(main, run, `${paused ? "Resume" : "Pause"} ${label}`);
      clockFace(side, spare, paused ? `Reset ${label}` : `1 min more on ${label}`);
      clockName(remove, `Stop ${label}`);
    };
    return { el, paint };
  }

  function doneItem(done) {
    const el = clockEl("li", "clock-item is-done");
    el.dataset.done = done.id;
    const name = clockEl("h3", "clock-name", `${done.name} timer`);
    const words = clockEl("p", "clock-done");
    words.append(clockIcon("ph-bell-ringing"), clockEl("span", "", "Time is up"));
    const again = (seconds) => {
      utilityOps.dismiss(done.id);
      const made = startUtilityTimer(seconds / 60);
      made.name = done.name;
      made.from = done.from; //: the step it is timing (follow-along.js)
      utilityOps.changed();
      say(`${done.name} timer started`);
    };
    const more = smallButton("ph:plus 1 min", `1 min more on ${done.name} timer`, () => again(60));
    const restart = smallButton("ph:arrow-counter-clockwise Restart", `Restart ${done.name} timer`, () => again(done.len / 1000));
    const off = smallButton("ph:check Dismiss", `Dismiss ${done.name} timer`, () => utilityOps.dismiss(done.id), false);
    off.classList.add("clock-main");
    el.append(name, words, clockActions(more, restart, off));
    return { el, paint: (compact) => el.classList.toggle("is-compact", compact) };
  }

  //: Keeps a list's items one per key, in place, so a focused button keeps its focus.
  function clockSync(list, items, wanted) {
    const keys = new Set(wanted.map(([key]) => key));
    for (const [key, item] of items) {
      if (keys.has(key)) continue;
      item.el.remove();
      items.delete(key);
    }
    wanted.forEach(([key, make], at) => {
      let item = items.get(key);
      if (!item) items.set(key, (item = make()));
      if (list.children[at] !== item.el) list.insertBefore(item.el, list.children[at] || null);
    });
  }

  //: The "New timer" block: the common lengths, then a typed one with a name.
  function timerForm() {
    const block = clockEl("section", "clock-new");
    block.append(clockEl("h3", "muted clock-heading", "New timer"));
    const name = clockEl("input", "clock-name-input");
    const start = (minutes) => {
      const clock = startUtilityTimer(minutes);
      const named = name.value.trim();
      if (named) {
        clock.name = named;
        name.value = "";
        utilityOps.changed();
      }
      say(`${clock.name} timer started`);
      //: The new card sits above this form: in a short window it would start out of sight.
      block.parentElement?.querySelector(`[data-clock="${clock.id}"]`)?.scrollIntoView({ block: "nearest" });
    };
    const presets = clockEl("div", "clock-presets");
    presets.setAttribute("role", "group");
    presets.setAttribute("aria-label", "Start a timer of");
    for (const minutes of CLOCK_PRESETS) presets.append(smallButton(`${minutes} min`, `Start a ${minutes} minute timer`, () => start(minutes)));
    const form = clockEl("form", "row field-row clock-length");
    name.type = "text";
    name.maxLength = 60;
    name.autocomplete = "off";
    name.placeholder = "Name (optional)";
    name.setAttribute("aria-label", "A name for the timer (optional)");
    const input = clockEl("input");
    input.type = "text";
    input.autocomplete = "off";
    input.placeholder = "10, 90s, 1h30m, 1:30";
    input.setAttribute("aria-label", "A length for the timer");
    input.dataset.clockFocus = "timer";
    const note = clockEl("p", "muted clock-note");
    note.setAttribute("role", "status");
    const go = smallButton("ph:play Start", "Start a timer of the typed length", () => {}, false);
    go.type = "submit";
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const minutes = utilityOps.parseLength(input.value);
      note.textContent = minutes ? "" : "Type a length such as 10, 90s, 1h30m or 1:30.";
      if (!minutes) return;
      start(minutes);
      input.value = "";
    });
    form.append(name, input, go);
    const sound = clockEl("label", "check-row clock-sound");
    const box = clockEl("input");
    box.type = "checkbox";
    box.setAttribute("role", "switch");
    box.checked = utilityOps.soundOn();
    box.addEventListener("change", () => prefs.set("utility-sound", box.checked ? "1" : "0"));
    sound.append(box, clockEl("span", "", "Sound at the end"));
    block.append(presets, form, note, sound);
    return block;
  }

  function timerPane(view) {
    const pane = clockEl("div", "clock-pane");
    const list = clockEl("ul", "clock-list");
    list.setAttribute("aria-label", "Timers");
    const empty = clockEl("p", "muted clock-empty", "No timer running. Pick a length below.");
    pane.append(list, empty, timerForm());
    const items = new Map();
    const paint = () => {
      const clocks = utilityOps.clocks.filter((c) => c.kind === "timer");
      const done = utilityOps.done;
      clockSync(list, items, [...done.map((d) => [`done:${d.id}`, () => doneItem(d)]), ...clocks.map((c) => [c.id, () => timerItem(c.id)])]);
      //: The ring is the popup's, for a timer on its own; several, or a widget, get the bar.
      const compact = items.size > 1;
      const ringed = !view.inline && clocks.length === 1 && !done.length;
      for (const clock of clocks) items.get(clock.id).paint(clock, ringed, compact);
      for (const d of done) items.get(`done:${d.id}`).paint(compact);
      empty.classList.toggle("hidden", items.size > 0);
      return clocks.length;
    };
    return { pane, paint };
  }

  // --- the stopwatch -----------------------------------------------------------------

  function lapsTable() {
    const wrap = clockEl("div", "clock-laps-wrap");
    const table = clockEl("table", "clock-laps");
    table.append(clockEl("caption", "visually-hidden", "Laps, newest first"));
    const head = clockEl("thead");
    const tr = clockEl("tr");
    for (const words of ["Lap", "Split", "Total"]) {
      const th = clockEl("th", "muted", words);
      th.scope = "col";
      tr.append(th);
    }
    head.append(tr);
    const body = clockEl("tbody");
    table.append(head, body);
    wrap.append(table);
    const paint = (laps = []) => {
      wrap.classList.toggle("hidden", !laps.length);
      const key = `${laps.length}:${laps[laps.length - 1] ?? ""}`;
      if (body.dataset.laps === key) return;
      body.dataset.laps = key;
      body.replaceChildren(
        ...utilityOps.lapRows(laps).map((lap) => {
          const row = clockEl("tr", lap.mark ? `is-${lap.mark.toLowerCase()}` : "");
          const n = clockEl("th", "", String(lap.n));
          n.scope = "row";
          if (lap.mark) {
            const mark = clockEl("span", "clock-lap-mark");
            mark.append(clockIcon(lap.mark === "Fastest" ? "ph-lightning" : "ph-hourglass"), clockEl("span", "", lap.mark));
            n.append(mark);
          }
          row.append(n, clockEl("td", "", utilityOps.lapText(lap.split)), clockEl("td", "", utilityOps.lapText(lap.total)));
          return row;
        })
      );
    };
    return { wrap, paint };
  }

  //: One stopwatch's card; with no id, the one at zero that Start makes real, the same shape so nothing moves.
  function watchItem(id) {
    const find = () => utilityOps.clocks.find((c) => c.id === id);
    const el = clockEl("li", "clock-item is-stopwatch");
    if (id) el.dataset.clock = id;
    const { head, name, remove } = clockHead(() => utilityOps.stop(find()));
    remove.classList.toggle("is-unused", !id);
    const figure = clockEl("div", "clock-figure");
    const time = clockEl("span", "clock-time", "00:00");
    time.setAttribute("role", "timer");
    const sub = clockEl("span", "muted clock-sub", "Ready");
    figure.append(time, sub);
    //: Lap while it runs, Reset while it is held; a lap is the quiet button, never a destructive one beside Pause.
    const side = smallButton("ph:flag Lap", "Lap", () => {
      const clock = find();
      if (!clock) return;
      if (clock.paused != null) return resetClock(clock, "Stopwatch");
      utilityOps.lap(clock);
      say(`Lap ${clock.laps.length}: ${utilityOps.lapText(clock.laps.at(-1) - (clock.laps.at(-2) || 0))}`);
    });
    side.classList.add("clock-side");
    side.disabled = !id;
    const main = smallButton("ph:play Start", "Start a stopwatch", () => {
      const clock = find();
      if (clock) return toggleClock(clock, "Stopwatch");
      utilityOps.stopwatch();
      say("Stopwatch started");
    }, false);
    main.classList.add("clock-main");
    if (!id) {
      name.textContent = "Stopwatch";
      main.dataset.clockFocus = "stopwatch";
    }
    const laps = lapsTable();
    laps.paint();
    el.append(head, figure, clockActions(side, main), laps.wrap);
    const paint = (clock, label) => {
      const paused = clock.paused != null;
      clockText(name, label);
      //: Held, it reads to the tenth; running, to the second the shared tick can keep.
      clockText(time, paused ? utilityOps.lapText(clock.paused) : utilityOps.text(utilityOps.seconds(clock)));
      clockText(sub, paused ? "Paused" : "Running");
      el.classList.toggle("is-paused", paused);
      clockFace(main, paused ? "ph:play Resume" : "ph:pause Pause", `${paused ? "Resume" : "Pause"} ${label}`);
      clockFace(side, paused ? "ph:arrow-counter-clockwise Reset" : "ph:flag Lap", `${paused ? "Reset" : "Lap"} ${label}`);
      clockName(remove, `Stop ${label}`);
      laps.paint(clock.laps);
    };
    return { el, paint };
  }

  function watchPane() {
    const pane = clockEl("div", "clock-pane");
    const list = clockEl("ul", "clock-list");
    list.setAttribute("aria-label", "Stopwatches");
    const more = smallButton("ph:plus Add another stopwatch", "Add another stopwatch", () => utilityOps.stopwatch());
    more.classList.add("quiet", "clock-more");
    const hint = clockEl("p", "muted clock-note clock-keys", "Space starts and pauses, L records a lap, R resets.");
    pane.append(list, more, hint);
    const items = new Map();
    const paint = () => {
      const clocks = utilityOps.clocks.filter((c) => c.kind === "stopwatch");
      const before = document.activeElement;
      const fromZero = items.get("zero")?.el.contains(before);
      clockSync(list, items, clocks.length ? clocks.map((c) => [c.id, () => watchItem(c.id)]) : [["zero", () => watchItem(null)]]);
      clocks.forEach((clock, i) => items.get(clock.id).paint(clock, clocks.length > 1 ? `Stopwatch ${i + 1}` : "Stopwatch"));
      //: Start turned the zero card into a running one: the focus goes with it.
      if (fromZero && clocks.length) items.get(clocks[0].id).el.querySelector(".clock-main").focus();
      more.classList.toggle("hidden", !clocks.length);
      return clocks.length;
    };
    return { pane, paint };
  }

  // --- alarms ------------------------------------------------------------------------

  //: One alarm: the time, its label and days, the next ring in words, a switch, and its menu.
  function alarmItem(form) {
    let alarm = null;
    const el = clockEl("li", "clock-alarm-row");
    const words = clockEl("div", "clock-alarm-text");
    const time = clockEl("span", "clock-alarm-time");
    const what = clockEl("span", "clock-alarm-what");
    const next = clockEl("span", "muted clock-alarm-next");
    words.append(time, what, next);
    const field = clockEl("label", "check-row clock-switch");
    const box = clockEl("input");
    box.type = "checkbox";
    box.setAttribute("role", "switch");
    field.append(box);
    const act = (fn) => async () => {
      try {
        await fn(alarm);
      } catch (error) {
        toast(error.message || voiceLine("failed", "change that alarm"), true);
        box.checked = alarm.on;
      }
    };
    box.addEventListener("change", () => act((a) => utilityOps.alarm.turn(a, box.checked))());
    const menu = kebabMenu(
      [
        { label: "ph:pencil-simple Edit", run: () => form.edit(alarm) },
        { label: "ph:alarm Open in Reminders", run: () => openThing("reminder", alarm.id) },
        { label: "ph:trash Delete", danger: true, run: act((a) => utilityOps.alarm.remove(a)) },
      ],
      "Alarm actions"
    );
    const snooze = smallButton(`ph:moon Snooze ${presetDate.snooze()} min`, `Snooze for ${presetDate.snooze()} minutes`, act((a) => utilityOps.alarm.snooze(a)));
    const off = smallButton("ph:check Dismiss", "Dismiss the alarm", act((a) => utilityOps.alarm.dismiss(a)), false);
    off.classList.add("clock-main");
    const ringing = clockActions(snooze, off);
    el.append(words, field, menu, ringing);
    const paint = (row) => {
      alarm = row;
      const now = Date.now();
      const rings = row.on && row.due && row.due.getTime() <= now;
      const [h, m] = row.time.split(":").map(Number);
      const shown = utilityOps.alarm.face(new Date(2000, 0, 1, h, m));
      clockText(time, shown);
      clockText(what, [row.label, utilityOps.alarm.daysWords(row.days)].filter(Boolean).join(" · "));
      const at = row.due && row.due.getTime() > now ? row.due : utilityOps.alarm.next(row.time, row.days);
      clockText(next, rings ? "Ringing now" : !row.on ? "Off" : `${row.snooze ? "Snoozed. " : ""}${utilityOps.alarm.when(at, now, true)}`);
      el.classList.toggle("is-off", !row.on);
      el.classList.toggle("is-ringing", Boolean(rings));
      ringing.classList.toggle("hidden", !rings);
      if (box.checked !== row.on) box.checked = row.on;
      box.setAttribute("aria-label", `Alarm ${shown}${row.label ? `, ${row.label}` : ""}`);
    };
    return { el, paint };
  }

  //: The form at the foot: a time, a label, the days; it also edits the alarm a row's menu sends it.
  function alarmForm(opener) {
    let editing = null;
    const form = clockEl("form", "clock-new clock-alarm");
    const heading = clockEl("h3", "muted clock-heading", "New alarm");
    const time = clockEl("input");
    time.type = "time";
    time.required = true;
    time.dataset.clockFocus = "alarm";
    time.setAttribute("aria-label", "Time");
    const label = clockEl("input");
    label.type = "text";
    label.maxLength = 200;
    label.autocomplete = "off";
    label.placeholder = "Label (optional)";
    label.setAttribute("aria-label", "Label (optional)");
    const fields = clockEl("div", "row field-row clock-alarm-fields");
    fields.append(time, label);
    const days = clockEl("div", "clock-days");
    days.setAttribute("role", "group");
    days.setAttribute("aria-label", "Repeat on");
    const picked = new Set();
    const buttons = CLOCK_DAYS.map(([day, short, long]) => {
      const button = smallButton(short, long, () => pick(day, !picked.has(day)));
      button.type = "button"; // in a form: a day must not set the alarm
      button.setAttribute("aria-label", long);
      button.setAttribute("aria-pressed", "false");
      days.append(button);
      return [day, button];
    });
    const repeats = clockEl("p", "muted clock-note", "Rings once. Pick days to repeat.");
    const pick = (day, on) => {
      if (on) picked.add(day);
      else picked.delete(day);
      for (const [d, button] of buttons) button.setAttribute("aria-pressed", String(picked.has(d)));
      repeats.textContent = picked.size ? `Repeats: ${utilityOps.alarm.daysWords([...picked])}.` : "Rings once. Pick days to repeat.";
      once.classList.toggle("hidden", picked.size > 0);
    };
    //: One day of its own, for "tomorrow" or a date: a weekday picked above repeats every week (L-timeline-3161).
    const date = clockEl("input");
    date.type = "date";
    date.setAttribute("aria-label", "Date (optional)");
    const once = clockEl("label", "clock-once");
    once.append(clockEl("span", "muted", "Date (optional)"), date);
    const note = clockEl("p", "muted clock-note");
    note.setAttribute("role", "status");
    const set = smallButton("ph:alarm Set alarm", "Set the alarm", () => {}, false);
    set.type = "submit";
    set.classList.add("clock-main");
    const cancel = smallButton("Cancel", "Stop editing", () => edit(null));
    cancel.type = "button";
    cancel.classList.add("hidden");
    //: A time to start from, so the field never reads empty: the next full hour.
    const suggest = () => (time.value = `${String((new Date(Date.now()).getHours() + 1) % 24).padStart(2, "0")}:00`);
    //: `open` is the widget's: with alarms listed the form is closed behind New alarm (L-ui-modernisation-2870).
    const edit = (alarm, open = Boolean(alarm)) => {
      const held = form.contains(document.activeElement);
      form.classList.toggle("is-open", open);
      editing = alarm;
      clockText(heading, alarm ? "Edit alarm" : "New alarm");
      clockFace(set, alarm ? "ph:check Save changes" : "ph:alarm Set alarm", alarm ? "Save the alarm" : "Set the alarm");
      cancel.classList.toggle("hidden", !open);
      if (alarm) time.value = alarm.time;
      else suggest();
      label.value = alarm?.label || "";
      date.value = alarm?.date || "";
      for (const [day] of buttons) pick(day, Boolean(alarm?.days.includes(day)));
      note.textContent = "";
      if (open) time.focus();
      else if (held) opener.focus();
    };
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const day = picked.size ? "" : date.value;
        if (day && time.value && !utilityOps.alarm.next(time.value, [], Date.now(), day)) {
          note.textContent = "That time has passed. Pick a later date or time.";
          return;
        }
        const at = await utilityOps.alarm.set(time.value, label.value.trim(), [...picked], editing, day);
        if (!at) {
          note.textContent = "Pick a time for the alarm.";
          return;
        }
        edit(null);
        note.textContent = `Alarm set. Rings ${utilityOps.alarm.when(at)}.`;
      } catch (error) {
        note.textContent = error.message || "Couldn't set that alarm.";
      }
    });
    form.append(heading, fields, days, repeats, once, clockActions(cancel, set), note);
    suggest();
    return { form, edit };
  }

  function alarmPane() {
    const pane = clockEl("div", "clock-pane");
    const list = clockEl("ul", "clock-list clock-alarms");
    list.setAttribute("aria-label", "Alarms");
    const empty = clockEl("p", "muted clock-empty", "No alarms yet. Set one below and it rings like a reminder.");
    const opener = smallButton("ph:plus New alarm", "Set a new alarm", () => form.edit(null, true));
    opener.classList.add("clock-alarm-new");
    const form = alarmForm(opener);
    pane.append(opener, list, empty, form.form);
    const items = new Map();
    let rows = null;
    let reading = false;
    const draw = () => {
      if (!rows) return;
      clockSync(list, items, rows.map((a) => [a.id, () => alarmItem(form)]));
      for (const row of rows) items.get(row.id).paint(row);
      empty.classList.toggle("hidden", rows.length > 0);
      pane.classList.toggle("has-alarms", rows.length > 0);
    };
    //: Read again only when something moved (a write here, or a new list of reminders).
    const paint = () => {
      const stored = JSON.stringify(utilityOps.alarm.list());
      if ((utilityOps.alarm.stale || stored !== pane.dataset.stored) && !reading) {
        reading = true;
        utilityOps.alarm.stale = false;
        utilityOps.alarm
          .read()
          .then((found) => {
            rows = found;
            pane.dataset.stored = JSON.stringify(utilityOps.alarm.list());
            draw();
          })
          .catch(() => {})
          .finally(() => (reading = false));
      }
      draw();
      return rows ? rows.filter((a) => a.on).length : 0;
    };
    return { pane, paint };
  }

  // --- the panel ---------------------------------------------------------------------

  //: Space, L and R act on the card that holds the focus, else the first on the open tab. A button keeps its own Space.
  function clockKeys(event) {
    if (event.ctrlKey || event.metaKey || event.altKey || event.target.closest("input, textarea, select, [contenteditable]")) return;
    const key = event.key.toLowerCase();
    if (![" ", "l", "r"].includes(key) || (key === " " && event.target.closest("button, a, [role='menu']"))) return;
    const root = event.currentTarget;
    const item = event.target.closest(".clock-item") || root.querySelector(".clock-pane:not(.hidden) .clock-item");
    if (!item) return;
    const paused = item.classList.contains("is-paused");
    const lapper = item.classList.contains("is-stopwatch") && !paused;
    const button = item.querySelector(key === " " ? ".clock-main" : ".clock-side");
    if (!button || button.disabled || (key === "l" && !lapper) || (key === "r" && !paused)) return;
    event.preventDefault();
    event.stopPropagation();
    button.click();
  }

  //: Draws the Clock into `card` (the popup's card, or a widget's body when `inline`). Ids carry the view's number so two can be on screen.
  //: `only` draws one tab's pane with no strip (the Stopwatch and Alarm widgets, INBOX 1617).
  function clockPanelBuild(card, tab, { inline = false, only = false } = {}) {
    const n = ++panel.made;
    const view = { select: null, card, inline, parts: {}, tabs: [], wasHere: false };
    mounts.add(view);
    if (inline) card.classList.add("clock-inline");
    else {
      card.classList.add("clock-card");
      panel.sheet = view;
    }
    const strip = clockEl("div", "tabs-line popup-kinds clock-tabs");
    strip.setAttribute("role", "tablist");
    strip.setAttribute("aria-label", "Clock tools");
    const made = { timer: timerPane, stopwatch: watchPane, alarm: alarmPane };
    view.parts = Object.fromEntries(Object.entries(made).filter(([key]) => !only || key === tab).map(([key, build]) => [key, build(view)]));
    const panes = Object.fromEntries(Object.entries(view.parts).map(([key, part]) => [key, part.pane]));
    const tabs = CLOCK_TABS.filter(([key]) => !only || key === tab).map(([key, words]) => {
      const button = clockEl("button");
      button.type = "button";
      button.setAttribute("role", "tab");
      button.dataset.tab = key;
      button.id = `clock-tab-${n}-${key}`;
      button.setAttribute("aria-controls", `clock-panel-${n}-${key}`);
      //: How many are running (alarms: how many are on), seen from any tab.
      const count = clockEl("span", "seg-count hidden");
      button.append(clockEl("span", "", words), count);
      view.tabs.push([key, count]);
      panes[key].setAttribute("role", "tabpanel");
      panes[key].id = `clock-panel-${n}-${key}`;
      panes[key].setAttribute("aria-labelledby", button.id);
      button.addEventListener("click", () => select(button.dataset.tab));
      return button;
    });
    const select = (key, { focus = true } = {}) => {
      if (!panes[key]) key = "timer";
      for (const button of tabs) {
        const on = button.dataset.tab === key;
        button.setAttribute("aria-selected", String(on));
        button.classList.toggle("active", on);
        button.tabIndex = on ? 0 : -1;
      }
      for (const [name, pane] of Object.entries(panes)) pane.classList.toggle("hidden", name !== key);
      //: The stopwatch's focus is its own button, so Space works at once; the others keep the field.
      if (focus) (panes[key].querySelector("[data-clock-focus]") || panes[key].querySelector(".clock-main"))?.focus({ preventScroll: true });
    };
    view.select = select;
    strip.addEventListener("keydown", (event) => {
      const at = tabs.indexOf(document.activeElement);
      const to = { ArrowRight: (at + 1) % tabs.length, ArrowLeft: (at + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }[event.key];
      if (at < 0 || to === undefined) return;
      event.preventDefault();
      select(tabs[to].dataset.tab, { focus: false });
      tabs[to].focus();
    });
    strip.append(...tabs);
    if (only) {
      card.classList.add("clock-only");
      const pane = panes[tab];
      pane.removeAttribute("aria-labelledby");
      pane.setAttribute("role", "group");
      pane.setAttribute("aria-label", tab === "alarm" ? "Alarm" : "Stopwatch");
    }
    card.addEventListener("keydown", clockKeys);
    card.append(...(only ? [] : [strip]), ...Object.values(panes));
    select(tab, { focus: false });
    utilityOps.alarm.stale = true;
    //: A widget is built before the page holds it: the first paint waits a turn.
    Promise.resolve().then(paintClockPanel);
    paintClockPanel();
    if (inline) return;
    clockPanelHelp(card);
    //: The popup takes focus after `openSheet` has attached the card and made its own focus pass (a microtask, not a frame).
    Promise.resolve().then(() => select(tab));
  }

  //: The head's '?' (DESIGN.md `data-help-for`): what each tab does, behind the title.
  function clockPanelHelp(card) {
    const head = card.querySelector(".sheet-head");
    if (!head) return;
    const help = clockEl("button", "icon-only ghost small dialog-head-btn");
    help.type = "button";
    help.setAttribute("data-help-for", "clock-help");
    help.setAttribute("aria-controls", "clock-help");
    help.setAttribute("aria-expanded", "false");
    clockName(help, "About the Clock");
    help.append(clockIcon("ph-question"));
    const group = clockEl("span", "dialog-head-actions");
    const closeButton = head.querySelector(".sheet-close");
    if (closeButton) group.append(closeButton);
    head.querySelector(".sheet-title")?.after(help);
    head.append(group);
    const body = helpCard("clock-help", "About the Clock", "A timer, a stopwatch and alarms.", [
      ["Timer", "Press a length, or type one, such as 1h30m."],
      ["Alarm", "It rings as a reminder, so you also see it there."],
      ["Close this", "They keep running. The status bar shows them."],
    ], "timer#Timer and stopwatch");
    head.after(body);
  }

  //: Repaints every drawn Clock in place (on the shared second, after any change, and on the minute while an
  //: alarm is in view, for its "in 5 h 12 min"). A view whose card was on the page and left it is dropped.
  function paintClockPanel() {
    let alarms = false;
    for (const view of mounts) {
      if (!view.card.isConnected) {
        if (view.wasHere) mounts.delete(view);
        continue;
      }
      view.wasHere = true;
      const counts = {};
      for (const [key, part] of Object.entries(view.parts)) counts[key] = part.paint();
      alarms ||= "alarm" in counts;
      for (const [key, badge] of view.tabs) {
        const count = counts[key] || 0;
        clockText(badge, count ? String(count) : "");
        badge.classList.toggle("hidden", !count);
      }
    }
    if (alarms && !panel.minute) panel.minute = startMinuteTicker(() => panel.minute && paintClockPanel());
    else if (!alarms && panel.minute) {
      panel.minute();
      panel.minute = null;
    }
  }

  //: A dashboard widget's body (INBOX 1558): the same Clock drawn into it, inline, through the popup's own build.
  openClockPanel.inline = (tab, host, { only = false } = {}) => clockPanelBuild(host, tab, { inline: true, only });
  window.openClockPanel = openClockPanel;
  utilityOps.panel = paintClockPanel;
})();
