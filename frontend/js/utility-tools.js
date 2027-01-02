(() => {
  // utility-tools.js: the small tools the palette runs (UI_MODERNISATION_PLAN
  // "Deepened 2026-10-10: utilities", rows 2 to 4; Brief 89; INBOX 1551).
  //
  // Lazy (`LAZY_MODULES.utilities`), reached from the palette's rows through
  // the stand-ins in app.js: **the clocks and alarms** (the list, their rules,
  // the status bar's `#status-timer` chip; clock-panel.js draws the Clock over
  // them, `openClockPanel`), the counts of a selection in any editor (`textCounts`, held to
  // `wc` by tests/test_text_utilities.py), and a template from Settings,
  // Templates put in at the caret. The dashboard's Focus timer was the seed; it
  // stays the widget's own ring, and reads these clocks on a line under it.

  //: Every clock that is running or paused: {id, kind, name, start, end, paused?,
  //: laps?}. A timer is its end time and nothing else (audit 1029 X14):
  //: remaining is the end minus the clock, so a throttled tab reads true, several
  //: can run, and the list is kept in `prefs` so a reload gets them back
  //: (`utilityRestore`). `paused` is the milliseconds a timer had left or a
  //: stopwatch had counted when it was paused (INBOX 1551); `laps` are the
  //: stopwatch's elapsed milliseconds at each lap. The one store: the panel, the
  //: chip and the dashboard line all read this list.
  const utilityClocks = [];
  const utilityTick = { on: false, end: 0 };

  function utilityTimeText(seconds) {
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    const mm = String(m).padStart(2, "0");
    const ss = String(s).padStart(2, "0");
    return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  }

  //: Seconds left (a timer) or gone (a stopwatch), from the clock; a paused one
  //: reads what it held. A running one is read 40ms generously: the shared second
  //: started with the clock, and a tick a few milliseconds early showed one
  //: figure twice and then skipped the next.
  function utilityClockSeconds(clock) {
    const now = Date.now();
    const slack = clock.paused != null ? 0 : 40;
    if (clock.kind === "timer") return Math.max(0, Math.ceil(((clock.paused ?? clock.end - now) - slack) / 1000));
    return Math.floor(((clock.paused ?? now - clock.start) + slack) / 1000);
  }

  //: The key is also what asks for this module at boot (spaces-find.js), so it stays, empty, while the
  //: lock screen's list is on (INBOX 1553).
  function utilitySave() {
    if (utilityClocks.length) prefs.set("utility-clocks", JSON.stringify(utilityClocks));
    else if (utilityOps.lockOn()) prefs.set("utility-clocks", "[]");
    else prefs.remove("utility-clocks");
  }

  //: The one on the bar: the running timer that ends first, then a running
  //: stopwatch, then a paused clock.
  function utilityShown() {
    const rank = (c) => (c.paused != null ? 2 : c.kind === "timer" ? 0 : 1);
    const end = (c) => (rank(c) === 0 ? c.end : 0);
    return [...utilityClocks].sort((x, y) => rank(x) - rank(y) || end(x) - end(y))[0];
  }

  function paintUtilityChip() {
    //: Behind the lock screen, or before the session is proven, a timer that ran out waits and speaks after the unlock (INBOX 1553).
    const due = utilityOps.open() ? utilityClocks.filter((c) => c.kind === "timer" && c.paused == null && c.end <= Date.now()) : [];
    for (const clock of due) utilityTimerDone(clock);
    const chip = $("status-timer");
    const clock = utilityShown();
    utilityOps.panel?.();
    utilityOps.summary();
    if (!clock) {
      chip.classList.add("hidden");
      return;
    }
    const time = utilityTimeText(utilityClockSeconds(clock));
    setLabel(chip, `${clock.paused != null ? "ph:pause" : "ph:timer"} ${time}`);
    const noun = utilityClocks.every((c) => c.kind === "timer") ? "timers" : "clocks";
    const more = utilityClocks.length > 1 ? `, ${utilityClocks.length} ${noun} running` : "";
    const held = clock.paused != null ? ", paused" : "";
    const what = (clock.kind === "timer" ? `${clock.name} timer, ${time} left` : `Stopwatch, ${time}`) + held + more;
    chip.title = `${what}. Press to open the clock`;
    chip.setAttribute("aria-label", `${what}. Open the clock`);
    chip.classList.remove("hidden");
  }

  function utilityClockRun(kind, name, seconds = 0) {
    const start = Date.now();
    let n = utilityClocks.length;
    while (utilityClocks.some((c) => c.id === `${start}-${n}`)) n++;
    const clock = { id: `${start}-${n}`, kind, name, start, end: start + seconds * 1000 };
    if (kind === "timer") clock.len = seconds * 1000;
    utilityClocks.push(clock);
    utilityOps.changed();
    return clock;
  }

  //: A second's tick while any clock is on the bar, on the shared `secondTick`
  //: (prefs.js, L-world-class-15 and 93), removed the moment none is.
  function utilityEnsureTick() {
    if (utilityClocks.length && !utilityTick.on) {
      utilityTick.on = true;
      secondTick.add(paintUtilityChip);
    }
    if (!utilityClocks.length && utilityTick.on) {
      utilityTick.on = false;
      secondTick.remove(paintUtilityChip);
    }
    //: A one-shot at the soonest end: a hidden tab runs the interval about
    //: once a minute after a while, so "Time is up" came up to a minute late;
    //: a lone timeout is not throttled that hard (audit 1030 Y6). A paused timer has no end.
    clearTimeout(utilityTick.end);
    const next = Math.min(...utilityClocks.filter((c) => c.kind === "timer" && c.paused == null).map((c) => c.end));
    if (Number.isFinite(next)) utilityTick.end = setTimeout(paintUtilityChip, Math.max(0, next - Date.now()) + 50);
  }

  function utilityDrop(clock) {
    utilityClocks.splice(utilityClocks.indexOf(clock), 1);
    utilitySave();
    utilityEnsureTick();
  }

  //: What was running when the page last closed. A timer that ran out in the
  //: meantime is announced now; one bad entry never blocks the rest.
  function utilityRestore() {
    for (const c of prefs.json("utility-clocks", [])) {
      const ok = c && (c.kind === "timer" || c.kind === "stopwatch") && Number.isFinite(c.start) && Number.isFinite(c.end);
      if (!ok || utilityClocks.some((x) => x.id === String(c.id))) continue;
      const back = { id: String(c.id), kind: c.kind, name: String(c.name), start: c.start, end: c.end };
      if (Number.isFinite(c.paused)) back.paused = c.paused;
      if (Number.isFinite(c.len)) back.len = c.len;
      if (typeof c.from === "string") back.from = c.from;
      const laps = Array.isArray(c.laps) ? c.laps.filter(Number.isFinite) : [];
      if (laps.length) back.laps = laps;
      utilityClocks.push(back);
    }
    utilityEnsureTick();
    paintUtilityChip();
  }

  //: A timer of `minutes` (to a day), put on the list; the Clock panel shows it.
  function startUtilityTimer(minutes = 25) {
    const span = Math.min(24 * 60, Math.max(1 / 60, Number(minutes) || 25));
    askNotificationPermission();
    return utilityClockRun("timer", utilityOps.minutesName(span), Math.round(span * 60));
  }

  function startStopwatch() {
    return utilityClockRun("stopwatch", "Stopwatch");
  }

  //: Removes a clock (the one the bar shows when none is named) and offers it
  //: back with the time it had: a stray press no longer costs a 25-minute focus
  //: timer (audit 1031 Z2). The removed clock is restored from what it had left
  //: (a timer) or had counted (a stopwatch), so the minutes spent deciding are not
  //: counted.
  function stopUtilityClock(clock = utilityShown()) {
    if (!clock) return;
    const seconds = utilityClockSeconds(clock);
    const time = utilityTimeText(seconds);
    utilityDrop(clock);
    paintUtilityChip();
    const message = clock.kind === "timer" ? `Timer stopped with ${time} left.` : `Stopwatch stopped at ${time}.`;
    offerUndo(clock.kind === "timer" ? "Stop timer" : "Stop stopwatch", message, () => utilityResume(clock, seconds), () => {
      const live = utilityClocks.find((c) => c.id === clock.id);
      if (live) utilityDrop(live);
      paintUtilityChip();
    });
  }

  //: A stopped clock back on the list, from the seconds it showed (a paused one as it was).
  function utilityResume(clock, seconds) {
    const now = Date.now();
    const back = clock.paused != null ? { ...clock } : clock.kind === "timer" ? { ...clock, end: now + seconds * 1000 } : { ...clock, start: now - seconds * 1000 };
    if (utilityClocks.some((c) => c.id === clock.id)) return;
    utilityClocks.push(back);
    utilityOps.changed();
  }

  function utilityTimerDone(clock) {
    //: Kept for the Clock to say so, with Restart, until it is dismissed (the newest twelve), with when it ran out.
    utilityOps.done.unshift({ id: clock.id, name: clock.name, len: clock.len ?? clock.end - clock.start, from: clock.from, ended: clock.end });
    utilityOps.done.splice(12);
    utilityDrop(clock);
    toast(`Time is up: the ${clock.name} timer has finished.`);
    notify("Tessellate", `Time is up: the ${clock.name} timer has finished.`);
    //: The chime itself catches a missing Web Audio; this catches a page where the dashboard's file is not in.
    if (utilityOps.soundOn()) {
      try {
        focusChime();
      } catch {
        // The message and the notification say it.
      }
    }
  }

  //: **The clock's helpers, in one object** (tests/test_global_scope_ratchet.py counts every top-level
  //: name): pause and play, laps, a typed length, the alarm, the sound pref and the dashboard's line.
  const utilityOps = (() => {
    //: One line for the dashboard's Focus timer widget (`#focus-clocks-text`):
    //: what is running now, from the same clocks.
    function clocksLine() {
      if (!utilityClocks.length) return "No clock running";
      const clock = utilityShown();
      const time = utilityTimeText(utilityClockSeconds(clock));
      const what = clock.kind === "timer" ? `${clock.name} timer ${time}` : `Stopwatch ${time}`;
      const paused = utilityClocks.filter((c) => c.paused != null).length;
      const many = utilityClocks.length > 1 ? `${utilityClocks.length} clocks running, next ${what}` : `1 clock running, ${what}`;
      return paused ? `${many} (${paused} paused)` : many;
    }

    function summary() {
      const line = document.getElementById?.("focus-clocks-text");
      if (line) line.textContent = clocksLine();
      paintLock();
    }

    //: **Behind the lock screen** (INBOX 1553). `covered`: the lock card is up (one borrowed for a
    //: password prompt is not). `open`: not covered, and the session is proven (the preferences are
    //: in; a token left from before a restart is stale, and `/auth/status` is still on its way at
    //: boot while the card is hidden), or 20 s have passed with no card to say otherwise.
    function covered() {
      const lock = $("lock-overlay");
      return Boolean(lock) && !lock.classList.contains("hidden") && lock.dataset.mode !== "prompt";
    }

    function open() {
      return !covered() && (Boolean(prefsCache) || performance.now() > 2e4);
    }

    //: Settings, Account: off unless the person turned it on, kept on this device.
    const noticesOn = () => prefs.get("lock-notices", null) === "on";

    //: What the lock card may list: each timer by name and time left, then up to five reminders by
    //: title and time, kept from the last time the notebook was open (`lockSave`). Never a note's text.
    function lockRows() {
      if (!noticesOn()) return [];
      const now = Date.now();
      const timers = utilityClocks
        .filter((c) => c.kind === "timer")
        .map((c) => `${c.name} timer, ${c.paused == null && c.end <= now ? "time is up" : `${utilityTimeText(utilityClockSeconds(c))} left${c.paused == null ? "" : ", paused"}`}`);
      const when = { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", ...clockOptions() };
      return [...timers, ...prefs.json("lock-digest", []).map((r) => `${r.t}, ${new Date(r.d).toLocaleString([], when)}`)];
    }

    //: Called with every list of open reminders the app reads. A reminder about a private note, a
    //: done one and every field but the title and the due time are left out; off keeps nothing.
    function lockSave(list) {
      if (!noticesOn()) return void prefs.remove("lock-digest");
      const rows = list.filter((r) => !r.done && !r.private).sort((a, b) => new Date(a.due_at) - new Date(b.due_at));
      prefs.set("lock-digest", JSON.stringify(rows.slice(0, 5).map((r) => ({ t: String(r.text).slice(0, 80), d: r.due_at }))));
    }

    //: The list on the lock card, under the Unlock button; gone once the app is open or the switch is off.
    function paintLock() {
      let list = document.getElementById?.("lock-notices");
      const lines = covered() && $("lock-overlay").dataset.mode === "unlock" ? lockRows() : [];
      if (!lines.length) return list?.remove();
      if (!list) {
        list = document.createElement("ul");
        list.id = "lock-notices";
        list.className = "lock-notices muted";
        list.setAttribute("aria-label", "Timers and reminders");
        document.getElementById("lock-forgot").after(list);
      }
      list.replaceChildren(...lines.map((line) => Object.assign(document.createElement("li"), { textContent: line })));
    }

    //: The switch was just changed in Settings: read the reminders once now, or forget them.
    function lockRefresh() {
      if (noticesOn()) openReminders().then(lockSave).catch(() => {});
      else lockSave([]);
      utilitySave();
    }

    //: Two eager functions take one more step each from here, so the boot scripts carry none of it
    //: (the gzip cap): every list of open reminders is kept for the lock card, and the card is drawn
    //: whenever the lock screen is raised. It comes down with the next tick, or with the overlay's `hidden`.
    for (const [name, step] of [["paintReminderList", lockSave], ["showLockScreen", paintLock]]) {
      const was = window[name];
      if (was) {
        window[name] = (...args) => {
          const result = was(...args);
          step(...args);
          return result;
        };
      }
    }
    window.lockNotices = { save: lockSave, rows: lockRows, paint: paintLock, refresh: lockRefresh };

    //: After any change to the list: saved, the tick re-armed, every view repainted.
    function changed() {
      utilitySave();
      utilityEnsureTick();
      paintUtilityChip();
    }

    //: The sound is the dashboard's chime (`focusChime`), on unless turned off in the Timer tab.
    function soundOn() {
      return prefs.json("utility-sound", 1) !== 0;
    }

    function minutesName(minutes) {
      if (minutes < 1) return `${Math.round(minutes * 60)} second`;
      if (minutes % 60 === 0) return `${minutes / 60} hour`;
      return `${Math.round(minutes * 10) / 10} minute`;
    }

    //: The Dashboard's Focus timer widget gets one line from the same list the status
    //: bar reads, and a button into the Clock panel; `summary` repaints it each second.
    function focusRow(body) {
      if (!body.isConnected || body.querySelector("#focus-clocks")) return;
      const row = document.createElement("div");
      row.id = "focus-clocks";
      row.className = "row focus-clocks";
      const text = document.createElement("span");
      text.id = "focus-clocks-text";
      text.className = "muted focus-clocks-text";
      text.textContent = clocksLine();
      row.append(text, smallButton("ph:timer Clock", "Open the Clock: timers, a stopwatch and an alarm", () => openClockPanel("timer")));
      body.appendChild(row);
    }

    return {
      open, lockOn: noticesOn, focusRow, minutesName, clocksLine, summary, changed, soundOn,
      //: For clock-panel.js, which draws these.
      clocks: utilityClocks, done: [], panel: null, seconds: utilityClockSeconds, text: utilityTimeText, stop: stopUtilityClock, stopwatch: startStopwatch,
    };
  })();

  //: What each press on a clock does.
  Object.assign(utilityOps, (() => {
    const { changed } = utilityOps;

    //: A lap's time, with the tenth that a whole second would hide.
    function lapText(ms) {
      return `${utilityTimeText(Math.floor(ms / 1000))}.${Math.floor((ms % 1000) / 100)}`;
    }

    //: Pause holds what was left or counted; play moves the end or the start so the
    //: held time is kept and the time paused is not counted.
    function pause(clock) {
      if (clock.paused != null) return;
      const now = Date.now();
      clock.paused = clock.kind === "timer" ? Math.max(0, clock.end - now) : now - clock.start;
      changed();
    }

    function play(clock) {
      if (clock.paused == null) return;
      const now = Date.now();
      if (clock.kind === "timer") clock.end = now + clock.paused;
      else clock.start = now - clock.paused;
      delete clock.paused;
      changed();
    }

    //: Back to zero (a stopwatch, its laps cleared) or to the length it was set to (a timer), held there until Resume.
    function reset(clock) {
      delete clock.laps;
      clock.paused = clock.kind === "timer" ? clock.len ?? clock.end - clock.start : 0;
      changed();
    }

    function lap(clock) {
      if (clock.kind !== "stopwatch") return;
      if (!clock.laps) clock.laps = [];
      clock.laps.push(clock.paused ?? Date.now() - clock.start);
      changed();
    }

    //: A length typed in the Timer tab, in minutes: "10", "10m", "90s", "2h",
    //: "1h30m", "1:30" (minutes and seconds) or "1:02:03"; null when it is not one.
    function parseLength(text) {
      const t = String(text ?? "").trim().toLowerCase();
      let minutes = null;
      const hms = t.match(/^(\d+):(\d{2}):(\d{2})$/);
      const ms = t.match(/^(\d+):(\d{2})$/);
      if (hms) minutes = Number(hms[1]) * 60 + Number(hms[2]) + Number(hms[3]) / 60;
      else if (ms) minutes = Number(ms[1]) + Number(ms[2]) / 60;
      else if (/^\d+(?:\.\d+)?$/.test(t)) minutes = Number(t);
      else {
        const part = (unit) => `(?:(\\d+(?:\\.\\d+)?)\\s*(?:${unit}))?\\s*`;
        const words = t.match(new RegExp(`^${part("h|hrs?|hours?")}${part("m|mins?|minutes?")}${part("s|secs?|seconds?")}$`));
        if (words && (words[1] || words[2] || words[3])) minutes = Number(words[1] || 0) * 60 + Number(words[2] || 0) + Number(words[3] || 0) / 60;
      }
      return Number.isFinite(minutes) && minutes > 0 ? minutes : null;
    }

    //: A running timer or a held one, a minute longer; Reset then goes back to the longer length.
    function addMinute(clock) {
      if (clock.paused != null) clock.paused += 60000;
      else clock.end += 60000;
      clock.len = (clock.len ?? 0) + 60000;
      changed();
    }

    //: The laps as a table's rows, newest first: number, split, total, and the
    //: fastest and slowest split, compared as they are shown (to a tenth).
    function lapRows(laps = []) {
      const splits = laps.map((at, i) => at - (laps[i - 1] || 0));
      const tenths = splits.map((ms) => Math.floor(ms / 100));
      const low = Math.min(...tenths);
      const high = Math.max(...tenths);
      const mark = (i) => (splits.length < 2 || low === high ? "" : i === tenths.indexOf(low) ? "Fastest" : i === tenths.indexOf(high) ? "Slowest" : "");
      return laps.map((total, i) => ({ n: i + 1, split: splits[i], total, mark: mark(i) })).reverse();
    }

    //: A finished timer the Clock is still showing, taken off.
    function dismiss(id) {
      const at = utilityOps.done.findIndex((d) => d.id === id);
      if (at >= 0) utilityOps.done.splice(at, 1);
      paintUtilityChip();
    }

    return { lapText, lapRows, pause, play, reset, lap, addMinute, dismiss, parseLength };
  })());

  //: **Alarms** (the owner, 2026-12-22: a list with a switch, days, snooze and
  //: dismiss). An alarm is still an ordinary reminder, which does the ringing;
  //: "utility-alarms" keeps which reminders are alarms, their time, days and space.
  //: Here: the times, the days and their words.
  utilityOps.alarm = (() => {
    const DAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
    const NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

    const pad = (n) => String(n).padStart(2, "0");
    const local = (at) => `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}T${pad(at.getHours())}:${pad(at.getMinutes())}`;
    const hhmm = (at) => `${pad(at.getHours())}:${pad(at.getMinutes())}`;
    //: Monday first, as the day buttons are.
    const inWeek = (days) => [...days].sort((a, b) => ((a + 6) % 7) - ((b + 6) % 7));
    const face = (at) => at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });

    //: The next time after `from` that is `time` ("07:30") on one of `days` (0 is Sunday; none means any day); null for no time.
    //: `date` ("2023-11-20") is the one day of an alarm with no days (L-timeline-3161); null once it has passed.
    function next(time, days = [], from = Date.now(), date = "") {
      const match = /^(\d{1,2}):(\d{2})$/.exec(String(time || "").trim());
      if (!match) return null;
      if (date && !days.length) {
        const on = new Date(`${date}T${match[1].padStart(2, "0")}:${match[2]}`);
        return on.getTime() > from ? on : null;
      }
      for (let add = 0; add <= 7; add++) {
        const at = new Date(from);
        at.setDate(at.getDate() + add);
        at.setHours(Number(match[1]), Number(match[2]), 0, 0);
        if (at.getTime() > from && (!days.length || days.includes(at.getDay()))) return at;
      }
      return null;
    }

    //: The reminder's repeat for those days, and back again (null for a rule this form has no days for).
    //: `rest` is what else the rule says (days left out, a last day), set in Reminders: kept when the alarm changes.
    function repeat(days, rest) {
      if (!days.length) return "none";
      return days.length === 7 && !rest ? "daily" : `FREQ=WEEKLY;BYDAY=${inWeek(days).map((d) => DAYS[d]).join(",")}${rest ?? ""}`;
    }

    function restOf(rule) {
      return (rule?.match(/;(?:BYMONTH|HOLIDAYS|NOTON|UNTIL)=[^;]*/g) || []).join("") || undefined;
    }

    function daysOf(full, at) {
      const rule = full?.replace(restOf(full) ?? "", "");
      if (!rule || rule === "none") return [];
      if (rule === "daily" || rule === "FREQ=DAILY") return [0, 1, 2, 3, 4, 5, 6];
      if (rule === "weekly" || rule === "FREQ=WEEKLY") return [at.getDay()];
      const by = /^FREQ=WEEKLY;BYDAY=([A-Z,]+)$/.exec(rule);
      return by ? by[1].split(",").map((code) => DAYS.indexOf(code)).filter((d) => d >= 0) : null;
    }

    function daysWords(days) {
      if (!days.length) return "Once";
      if (days.length === 7) return "Every day";
      const key = [...days].sort((a, b) => a - b).join("");
      if (key === "12345") return "Weekdays";
      return key === "06" ? "Weekends" : inWeek(days).map((d) => NAMES[d]).join(", ");
    }

    //: When the next ring is, in words: "today at 07:30, in 5 h 12 min", or
    //: `short` under a row's own large time: "Today, in 5 h 12 min".
    function when(at, now = Date.now(), short = false) {
      const midnight = (ms) => new Date(ms).setHours(0, 0, 0, 0);
      const gap = Math.round((midnight(at) - midnight(now)) / 86400000);
      const far = gap > 6 ? { day: "numeric", month: "short" } : {};
      const day = gap === 0 ? "today" : gap === 1 ? "tomorrow" : new Date(at).toLocaleDateString([], { weekday: "long", ...far });
      const mins = Math.max(1, Math.ceil((new Date(at).getTime() - now) / 60000));
      const [d, h, m] = [Math.floor(mins / 1440), Math.floor((mins % 1440) / 60), mins % 60];
      const left = d ? `${d} d ${h} h` : h ? `${h} h ${m} min` : `${m} min`;
      if (short) return `${day[0].toUpperCase()}${day.slice(1)}, in ${left}`;
      return `${day} at ${face(new Date(at))}, in ${left}`;
    }

    return { next, repeat, daysOf, restOf, daysWords, when, face, local, hhmm };
  })();

  //: And the list: what each press does to the reminder and the row.
  Object.assign(utilityOps.alarm, (() => {
    const { next, repeat, daysOf, restOf, local, hhmm } = utilityOps.alarm;
    //: Bumped by every write, so a read that started before one is taken again.
    let writes = 0;
    const space = () => String(activeSpaceId());

    const all = () =>
      prefs
        .json("utility-alarms", [])
        .filter((a) => a && Number.isInteger(a.id) && /^\d{2}:\d{2}$/.test(a.time))
        .map((a) => ({ ...a, days: Array.isArray(a.days) ? a.days : [], label: String(a.label || "") }));

    function keep(rows) {
      writes++;
      prefs.set("utility-alarms", JSON.stringify([...rows].sort((a, b) => a.time.localeCompare(b.time))));
      utilityOps.panel?.();
    }

    //: One row written, `old` (the id it replaces) taken out.
    function put(alarm, old = alarm.id) {
      const { due: _due, roll: _roll, ...row } = alarm;
      keep([...all().filter((a) => a.id !== old && a.id !== row.id), { space: space(), ...row }]);
    }

    const drop = (id) => keep(all().filter((a) => a.id !== id));

    //: A reminder that was deleted (404) or is in the bin (409): the alarm makes a new one.
    function gone(error) {
      if (error.status === 404 || error.status === 409) return null;
      throw error;
    }

    //: The reminder made to match a row: every change to an alarm, and its Undo and
    //: Redo, is this one write. False when the reminder is gone.
    async function match(row) {
      const until = row.snooze > Date.now() ? row.snooze : null;
      //: A day already gone rings at the next time instead: an alarm that is on must have one to ring at.
      const at = until ?? next(row.time, row.days, Date.now(), row.date) ?? next(row.time, row.days);
      const body = row.on
        ? { text: row.label || "Alarm", due_at: new Date(at).toISOString(), recurring: repeat(row.days, row.rest), done: false, kind: "alarm" }
        : { done: true, recurring: "none", restore: true }; // off is no deed: nothing was finished
      const there = await apiJson(`/reminders/${row.id}`, { method: "PUT", body: JSON.stringify(body) }).then(() => true, gone);
      loadReminders();
      if (there || !row.on) put(row);
      return Boolean(there);
    }

    //: One change, one step on the Undo stack; `before` is read when Undo is pressed.
    async function step(label, said, before, after) {
      await match(after);
      offerUndo(label, said, () => match(before()), () => match(after));
    }

    //: Set an alarm, or change `old`: the reminder first (it is what rings), then the row.
    async function set(time, label, days = [], old = null, date = "") {
      const dated = date && !days.length ? next(time, days, Date.now(), date) : null;
      const at = dated ?? next(time, days);
      if (!at) return null;
      const row = { time: hhmm(at), days, label, on: true, snooze: undefined, date: dated ? date : undefined };
      if (old && (await match({ ...old, ...row }))) {
        offerUndo("Change alarm", old.on ? "Alarm saved." : "Alarm on.", () => match(old), () => match({ ...old, ...row }));
        return at;
      }
      const text = label || "Alarm";
      const made = await addReminder(text, local(at), null, { recurring: repeat(days), detail: { kind: "alarm" } });
      if (!made) return null;
      put({ id: made.id, ...row }, old?.id ?? made.id);
      return at;
    }

    //: Off ticks the reminder off and stops its repeat (so it is not rolled on); on sets it again.
    async function turn(alarm, on) {
      if (on) return set(alarm.time, alarm.label, alarm.days, alarm, alarm.date);
      await step("Turn alarm off", "Alarm off.", () => alarm, { ...alarm, on: false, snooze: undefined });
    }

    async function snooze(alarm) {
      await step("Snooze alarm", `Snoozed for ${presetDate.snooze()} minutes.`, () => alarm, { ...alarm, on: true, snooze: Date.now() + presetDate.snooze() * 60000 });
    }

    //: A repeating one goes to its next day at its own time (a snooze moved the series);
    //: a one-off is done. A past time cannot be set again, so Undo rings it a minute on.
    async function dismiss(alarm) {
      const after = { ...alarm, on: alarm.days.length > 0, snooze: undefined };
      await step("Dismiss alarm", "Alarm dismissed.", () => ({ ...alarm, on: true, snooze: Date.now() + 60_000 }), after);
    }

    async function remove(alarm) {
      const del = async () => {
        await apiJson(`/reminders/${alarm.id}`, { method: "DELETE" }).catch(gone);
        drop(alarm.id);
        loadReminders();
      };
      await del();
      offerUndo("Delete alarm", "Alarm deleted.", async () => {
        await apiJson(`/reminders/${alarm.id}/restore`, { method: "POST" });
        put(alarm);
        loadReminders();
      }, del);
    }

    //: One row against its reminder `r`: ticked off or deleted in Reminders it is off; edited there, it
    //: moves with it. `roll` marks a repeating one that was ticked off while snoozed (to be put back to its time).
    function square(alarm, r) {
      if (!r) return alarm.on ? { ...alarm, on: false, snooze: undefined } : alarm;
      const due = new Date(r.due_at);
      const row = { ...alarm, on: true, label: r.text === "Alarm" ? "" : r.text, due };
      if (alarm.snooze) {
        if (Math.abs(due - alarm.snooze) < 60000) return row;
        row.snooze = undefined;
        if (alarm.days.length && due > Date.now()) return { ...row, roll: true };
      }
      const days = daysOf(r.recurring, due) ?? alarm.days;
      return { ...row, time: hhmm(due), days, rest: restOf(r.recurring), date: alarm.date && !days.length ? local(due).slice(0, 10) : undefined };
    }

    //: The rows of this space, squared with the open reminders; a reminder called "Alarm" made before this list is taken in.
    async function read() {
      const before = writes;
      const open = await openReminders(0);
      if (before !== writes) return read();
      const byId = new Map(open.map((r) => [r.id, r]));
      const here = space();
      const stored = all();
      const mine = stored.filter((a) => (a.space ?? here) === here).map((a) => square(a, byId.get(a.id)));
      for (const r of open) {
        if (r.text !== "Alarm" || stored.some((a) => a.id === r.id)) continue;
        const due = new Date(r.due_at);
        mine.push({ id: r.id, time: hhmm(due), days: daysOf(r.recurring, due) ?? [], rest: restOf(r.recurring), label: "", on: true, space: here, due });
      }
      const rows = [...stored.filter((a) => (a.space ?? here) !== here), ...mine.map(({ due: _due, roll: _roll, ...a }) => a)];
      rows.sort((a, b) => a.time.localeCompare(b.time));
      if (JSON.stringify(rows) !== JSON.stringify(stored)) prefs.set("utility-alarms", JSON.stringify(rows));
      for (const a of mine) if (a.roll) await dismiss(a);
      //: One made before alarms were marked: the mark is what rings it through quiet hours. Its time stays as it is.
      for (const a of mine) if (a.on && byId.get(a.id)?.kind === "reminder") await apiJson(`/reminders/${a.id}`, { method: "PUT", body: JSON.stringify({ kind: "alarm" }) }).catch(gone);
      return mine.filter((a) => !a.roll).sort((a, b) => a.time.localeCompare(b.time));
    }

    //: A new list of open reminders was drawn (`paintReminderList`): the rows may be out of date.
    let seenList = null;
    function seen(list) {
      if (list !== seenList) utilityOps.alarm.stale = true;
      seenList = list;
      utilityOps.panel?.();
    }

    return { stale: true, list: all, set, turn, snooze, dismiss, remove, read, seen };
  })());

  //: An alarm view squares itself when the reminders change.
  if (window.paintReminderList) {
    const painted = window.paintReminderList;
    window.paintReminderList = (list) => {
      const due = painted(list);
      utilityOps.alarm.seen(list);
      return due;
    };
  }

  //: A press is a way into the panel (pause, lap, reset and stop are there), never a stop (INBOX 1551).
  $("status-timer").addEventListener("click", () => openClockPanel(utilityShown()?.kind === "stopwatch" ? "stopwatch" : "timer"));
  //: A page that closes with a clock running gets it back when this loads (spaces-find.js asks for the module at boot).
  utilityRestore();

  //: The text a palette command acts on: what was selected when the palette
  //: opened (`paletteCaught`, app-palette.js), else the whole of the editor
  //: that had the focus.
  function utilitySelectedText({ target, selection, start, end }) {
    if (target && typeof target.value === "string" && end > start) return { text: target.value.slice(start, end), whole: false };
    if (selection) return { text: selection, whole: false };
    if (target && typeof target.value === "string") return { text: target.value, whole: true };
    if (target?.isContentEditable) return { text: target.innerText, whole: true };
    return { text: "", whole: true };
  }
  utilityOps.selectedText = utilitySelectedText; // translate.js reads it (a namespace member, not a global)

  function countSelection(caught) {
    const { text, whole } = utilitySelectedText(caught);
    if (!text.trim()) {
      toast("Select some text in an editor, then count it from the palette.");
      return;
    }
    const { words, chars, read } = textCounts(text);
    const noSpaces = text.replace(/\s/g, "").length;
    const what = whole ? "This editor" : "The selection";
    toast(`${what}: ${words.toLocaleString()} word${words === 1 ? "" : "s"}, ${chars.toLocaleString()} characters (${noSpaces.toLocaleString()} without spaces), ${read || "nothing to read"}.`);
  }

  //: A template's text (`noteTemplateForUse`: its date, time and clipboard
  //: filled) goes in where the caret was when the palette opened: a text box
  //: through `setRangeText` and an `input` event (so its draft, count and
  //: rendering follow), a rich editor through the browser's own insert at the
  //: range it held. With no editor in hand it goes at the end of Capture.
  async function insertTemplate(template, caught) {
    const filled = await noteTemplateForUse(template);
    if (!filled) return;
    const { text } = filled;
    let { target, start, end, range } = caught;
    if (!target?.isContentEditable && typeof target?.setRangeText !== "function") {
      await switchTab("notes");
      showNotesSection("capture");
      target = $("entry-content");
      start = end = target.value.length;
    }
    target.focus();
    if (target.isContentEditable) {
      if (range) {
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
      }
      document.execCommand("insertText", false, text);
    } else {
      target.setRangeText(text, start ?? target.selectionStart, end ?? target.selectionEnd, "end");
      target.dispatchEvent(new Event("input", { bubbles: true }));
    }
    toast(voiceLine("done", `Inserted the ${template.name} template`));
  }

  //: A timer with a name of its own, and what started it (Follow along's steps, follow-along.js).
  utilityOps.named = (name, seconds, from) => {
    askNotificationPermission();
    const clock = Object.assign(utilityClockRun("timer", name, seconds), { from });
    utilityOps.changed();
    return clock;
  };
  //: A clock taken off with nothing said: the Undo of one just started (chat's timer).
  utilityOps.drop = (clock) => {
    utilityDrop(clock);
    paintUtilityChip();
  };
  utilityOps.timing = () => utilityClocks.some((clock) => clock.paused == null); // the screensaver asks (screensaver-control.js)
  Object.assign(window, { countSelection, insertTemplate, startUtilityTimer, utilityOps });
})();
