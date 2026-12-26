// dash-hero.js: the Dashboard hero's own control (write the greeting again, its
// voice) and the look of its clock and text. Lazy (`LAZY_MODULES.dashHero`);
// `renderDashboardGreeting` loads it. Its entry points are properties of
// `refreshAiGreeting`, not globals (tests/test_global_scope_ratchet.py).
(() => {
  //: Every choice the look panel offers. The first of each is today's look and
  //: is stored as no key at all, so an unchosen hero is untouched and Reset is
  //: an empty map. `routes_settings` keeps the same keys and values
  //: (`settings_apply._HERO_LOOK`).
  const LOOK = [
    { key: "style", label: "Clock style", options: [["", "Digits"], ["tiles", "Tiles"], ["dial", "Dial"]] },
    { key: "face", label: "Typeface", options: [["", "App font"], ["atkinson", "Atkinson Hyperlegible"], ["mono", "Monospace"]] },
    { key: "size", label: "Clock size", options: [["", "Follows the view"], ["s", "Small"], ["m", "Medium"], ["l", "Large"], ["xl", "Extra large"]] },
    { key: "weight", label: "Clock weight", options: [["", "Bold"], ["regular", "Regular"]] },
    { key: "colour", label: "Clock colour", options: [["", "Ink"], ["accent", "Accent"], ["muted", "Muted"]] },
    { key: "place", label: "Clock position", options: [["", "Right"], ["left", "Left"], ["below", "Below the greeting"]] },
    { key: "date", label: "Date", options: [["", "Follows the view"], ["long", "Weekday, day and month"], ["short", "Short"], ["numeric", "Numbers"], ["none", "Hidden"]] },
    { key: "seconds", label: "Seconds", options: [["", "Off"], ["on", "On"]] },
    { key: "next", label: "What is next today", options: [["", "Shown"], ["none", "Hidden"]] },
  ];
  const DATE_WORDS = {
    long: { weekday: "long", day: "numeric", month: "long" },
    short: { weekday: "short", day: "numeric", month: "short" },
    numeric: { day: "2-digit", month: "2-digit", year: "numeric" },
  };

  const lookNow = () => prefsCache?.dashboard_hero || {};

  // --- the clock -----------------------------------------------------------

  function timeParts(now, seconds) {
    return new Intl.DateTimeFormat([], { hour: "numeric", minute: "2-digit", ...(seconds ? { second: "2-digit" } : {}), ...clockOptions() }).formatToParts(now);
  }

  function paintTiles(el, now, seconds) {
    el.replaceChildren(
      ...timeParts(now, seconds)
        .filter((part) => part.type !== "literal" || part.value.trim())
        .map((part) => {
          const span = document.createElement("span");
          span.className = `dash-clock-${part.type === "literal" ? "gap" : part.type === "dayPeriod" ? "period" : "tile"}`;
          span.textContent = part.value;
          return span;
        })
    );
  }

  //: An analogue face in SVG, hands turned by their `transform` attribute (the
  //: CSP refuses an inline style, not an attribute). Built once per element.
  function paintDial(el, now, seconds) {
    let dial = el.querySelector("svg");
    if (!dial) {
      const make = (tag, attrs) => {
        const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
        for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
        return node;
      };
      dial = make("svg", { viewBox: "0 0 100 100", class: "dash-dial", "aria-hidden": "true" });
      dial.append(make("circle", { cx: 50, cy: 50, r: 47, class: "dash-dial-rim" }));
      for (let i = 0; i < 12; i += 1) {
        dial.append(make("line", { x1: 50, y1: 7, x2: 50, y2: i % 3 ? 11 : 16, class: "dash-dial-mark", transform: `rotate(${i * 30} 50 50)` }));
      }
      for (const [name, length, tail] of [["hour", 25, 6], ["minute", 37, 8], ["second", 40, 10]]) {
        dial.append(make("line", { x1: 50, y1: 50 + tail, x2: 50, y2: 50 - length, class: `dash-dial-${name}` }));
      }
      dial.append(make("circle", { cx: 50, cy: 50, r: 3.5, class: "dash-dial-pin" }));
      el.replaceChildren(dial);
    }
    const s = now.getSeconds();
    const m = now.getMinutes();
    const turn = (name, degrees) => dial.querySelector(`.dash-dial-${name}`).setAttribute("transform", `rotate(${degrees} 50 50)`);
    turn("hour", (now.getHours() % 12) * 30 + m / 2);
    turn("minute", m * 6 + (seconds ? s / 10 : 0));
    turn("second", s * 6);
    dial.classList.toggle("dash-dial-still", !seconds);
  }

  function dateWords(now, choice) {
    const order = prefsCache?.date_order;
    const locale = choice === "numeric" && order === "day" ? "en-GB" : choice === "numeric" && order === "month" ? "en-US" : [];
    return now.toLocaleDateString(locale, DATE_WORDS[choice] || DATE_WORDS.long);
  }

  function paint(timeEl, dateEl, now) {
    const look = lookNow();
    const seconds = look.seconds === "on";
    if (look.style === "dial") paintDial(timeEl, now, seconds);
    else if (look.style === "tiles") paintTiles(timeEl, now, seconds);
    else timeEl.textContent = now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...(seconds ? { second: "2-digit" } : {}), ...clockOptions() });
    dateEl.textContent = dateWords(now, look.date);
  }

  //: Seconds only when asked for, on the second, and never while the tab is
  //: hidden (`startDashClock` returns first) or another page is up: a tick
  //: that finds the dashboard hidden is the last one, and coming back redraws
  //: the greeting, which starts the clock again.
  function secondTicker(tick) {
    let timer = null;
    const arm = () => {
      timer = setTimeout(() => {
        if ($("tab-dashboard")?.classList.contains("hidden")) return;
        tick();
        arm();
      }, 1005 - (Date.now() % 1000));
    };
    tick();
    arm();
    return () => clearTimeout(timer);
  }

  //: The look as data attributes on the hero; the rules are in
  //: css/dash-hero-lazy.css. With nothing chosen the painter is unset, so the
  //: clock is `paintDashClock`'s own, as before.
  function dress() {
    const hero = $("dash-hero");
    if (!hero) return;
    const look = lookNow();
    for (const { key } of LOOK) {
      if (look[key]) hero.dataset[key] = look[key];
      else delete hero.dataset[key];
    }
    paintDashClock.look = Object.keys(look).length ? { paint, seconds: look.seconds === "on" ? secondTicker : null } : null;
    paintDashClock();
    startDashClock();
  }

  //: What the server holds, for a choice drawn before it is stored: a refused write goes back to that and not to
  //: the choice before it, which may have been refused too or have a later one, stored, on top of it.
  function writes(now) {
    let waiting = 0;
    let stored;
    return {
      begin() {
        if (!waiting) stored = now();
        waiting += 1;
      },
      end(saved, value) {
        const before = stored;
        if (saved) stored = value;
        waiting -= 1;
        return { before, last: !waiting };
      },
    };
  }

  // --- what is next today --------------------------------------------------

  //: **The one thing in the banner's middle** (L-general-4815, the owner: "should it be somewhat filled or not"): the
  //: next reminder or meeting of today, beside the clock it is read against, and nothing on a day with nothing left.
  //: Pure (tests/test_hero_next_4815.py). First what is still to come, by its time; then a goal due today, which has
  //: no time; then a reminder of today whose time has passed and is still open.
  function nextToday({ reminders = [], goals = [], entries = [], now = new Date() } = {}) {
    const day = (at) => at.getFullYear() === now.getFullYear() && at.getMonth() === now.getMonth() && at.getDate() === now.getDate();
    const clock = (at) => at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
    const due = (reminders || [])
      .filter((r) => r && !r.done && day(new Date(r.due_at)))
      .map((r) => ({ kind: "reminder", id: r.id, label: r.text, at: new Date(r.due_at) }));
    const met = (entries || [])
      .map((entry) => ({ entry, at: dashMeetingWhen(entry, now) }))
      .filter((m) => m.at && m.at >= now)
      .map(({ entry, at }) => ({ kind: "meeting", id: entry.id, label: (entry.title || "").trim() || "A meeting", at }));
    const pad = (n) => String(n).padStart(2, "0");
    const today = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    const aims = (goals || []).filter((g) => g && g.kind !== "list" && !g.done_at && g.target_date === today).map((g) => ({ kind: "goal", id: g.id, label: g.title }));
    const byTime = (a, b) => a.at - b.at;
    const ahead = [...due.filter((r) => r.at >= now), ...met].sort(byTime);
    const missed = due.filter((r) => r.at < now).sort(byTime).reverse();
    const all = [...ahead, ...aims, ...missed];
    const first = all[0];
    if (!first) return null;
    const minutes = first.at ? Math.max(0, Math.ceil((first.at - now) / 60000)) : 0;
    const away = minutes < 1 ? "now" : minutes < 60 ? `in ${nounCount(minutes, "minute")}` : `in ${nounCount(Math.round(minutes / 60), "hour")}`;
    const when = first.kind === "goal" ? "Goal due today" : first.at < now ? `Was due at ${clock(first.at)}` : `${first.kind === "meeting" ? "Starts" : "Due"} at ${clock(first.at)}, ${away}`;
    return { ...first, hint: all.length > 1 ? `${when} · ${all.length - 1} more today` : when, icon: { reminder: "ph:alarm", meeting: "ph:users-three", goal: "ph:target" }[first.kind] };
  }

  //: Drawn from the glance's own reads (`renderDashGlance.data`), and again each minute with the clock; the tile is made
  //: again only when it says something else, and keeps the focus it held.
  function paintNext() {
    const hero = $("dash-hero");
    if (!hero) return;
    const data = renderDashGlance.data;
    //: A clock with seconds asks sixty times a minute; the answer changes with the minute, the reads, the fact or the look.
    const asked = [Math.floor(Date.now() / 60000), data, $("dash-fact")?.textContent, lookNow().next, $("dash-clock-time")?.isConnected];
    if (paintNext.asked?.every((was, i) => was === asked[i])) return;
    paintNext.asked = asked;
    const next = data && lookNow().next !== "none" ? nextToday(data) : null;
    const old = hero.querySelector(":scope > .dash-next");
    const says = next ? `${next.kind} ${next.id} ${next.label} ${next.hint}` : "";
    //: What the tile says the lines under the greeting leave out: the fact when it names the same thing, and the count
    //: of what is due when the tile's own "more today" is all of it.
    const fact = $("dash-fact");
    const counted = next ? dashGlanceFacts(data).find((f) => f.id === "due") : null;
    const same = Boolean(next && fact?.dataset.about === "due" && fact.textContent.includes(next.label.slice(0, 24)));
    hero.toggleAttribute("data-ahead", Boolean(next));
    fact?.classList.toggle("is-next", same);
    hero.toggleAttribute("data-ahead-all", Boolean(counted?.today && !counted.overdue));
    if ((old?.dataset.says || "") === says) return;
    if (!next) return void old.remove();
    const run = { reminder: () => switchTab("reminders"), meeting: () => openThing("meeting", next.id), goal: () => openThing("goal", next.id) }[next.kind];
    const tile = quickLinkButton({ icon: next.icon, label: next.label, hint: next.hint, run });
    tile.classList.replace("quick-action", "dash-next");
    tile.dataset.says = says;
    tile.title = `${next.label}. ${next.hint}`;
    if (!old) return void hero.querySelector(".dash-clock").before(tile);
    const held = document.activeElement === old;
    old.replaceWith(tile);
    if (held) tile.focus({ preventScroll: true });
  }

  // --- the greeting's menu -------------------------------------------------

  //: **The greeting's voice, set from Settings and from the hero's menu**: one
  //: stored preference (`dashboard_persona`, "" is "as Chat"), and the line is
  //: written again in it at once. Answers false when the save failed.
  const voices = writes(() => prefsCache?.dashboard_persona || "");
  async function setVoice(persona) {
    voices.begin();
    //: Set before the save, not after it: the mark and the dashboard's face
    //: read it, and a second change while the first save was in flight was
    //: drawn from the old value (the owner: "when I changed the persona
    //: again, it didnt change again").
    const show = (value) => {
      if (prefsCache) prefsCache.dashboard_persona = value;
      const select = document.getElementById("dashboard-persona-select");
      if (select) {
        select.value = value;
        select.dispatchEvent(new Event("sync"));
        paintDashboardPersonaMark();
      }
      paintDashEmblem();
    };
    show(persona);
    const saved = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ dashboard_persona: persona }) }).then(Boolean, () => false);
    const { before, last } = voices.end(saved, persona);
    if (!saved) {
      if (!last) return false; // a later choice is still being stored
      show(before);
      toast("The dashboard greeting was not saved. Try again.", true, { about: "greeting", action: ["Try again", () => setVoice(persona)] });
      return false;
    }
    toast.over("greeting");
    //: Named here: the automatic step's toast read "empty to Coach".
    pushRequestUndo("Greeting voice", "/preferences", "PUT", { dashboard_persona: before }, { dashboard_persona: persona }, async () => {
      prefsCache = await apiJson("/preferences").catch(() => prefsCache);
      show(prefsCache?.dashboard_persona || "");
      await refreshAiGreeting(true);
      mount();
    });
    await writeAgain();
    mount();
    return true;
  }

  const voiceNames = () => [...new Set([...Object.keys(builtinPersonas()), ...(prefsCache?.personas || []).map((p) => p.name)])];

  async function writeAgain() {
    const line = $("dash-greeting");
    const button = opener();
    if (!line || line.getAttribute("aria-busy") === "true") return;
    const before = line.textContent;
    line.setAttribute("aria-busy", "true");
    setBusy(button, true, "");
    let written = await refreshAiGreeting(true).catch(() => false);
    //: The composer's step is counted from the page's load, so the first press
    //: after one can land on the line already there: take the next.
    if (written && line.textContent === before) written = await refreshAiGreeting(true).catch(() => false);
    await renderDashSubmessage().catch(() => {});
    setBusy(button, false);
    line.removeAttribute("aria-busy");
    if (!written) toast(voiceLine("failed", "write a new greeting", "the old one stays"), true, { action: ["Try again", writeAgain] });
  }

  const opener = () => document.querySelector("#dash-hero .dash-hero-menu .kebab-opener");

  //: One row that says the voice in use, the list behind it (the owner, 2026-12-22: the menu of sixteen rows "feels
  //: overloaded"). "Same as Chat" follows whoever Chat has, so it wears Chat's glyph: with that persona's face it and
  //: the persona's own row were one face twice.
  function voiceRow() {
    const off = prefsCache?.personas_off ? "personas are off" : prefsCache?.personal_wording === false ? "lines from your notes are off" : "";
    if (off) return { label: `ph:mask-happy Voice: ${off}`, title: "Open Persona settings", run: () => openSettingsModal("personas") };
    const current = prefsCache?.dashboard_persona || "";
    const row = (value, label, more) => ({
      label,
      radio: true,
      current: value === current,
      ...more,
      run: async () => {
        if (value === current) return;
        await setVoice(value);
        //: The menu was drawn again under the row that was pressed.
        if (document.activeElement === document.body) opener()?.focus({ preventScroll: true });
      },
    });
    const face = (name) => () => {
      const mark = document.createElement("span");
      mark.className = "persona-mark";
      mark.setAttribute("aria-hidden", "true");
      fillPersonaMark(mark, name, 18);
      return mark;
    };
    const chat = personaDisplayName(prefsCache?.active_persona);
    return {
      label: `ph:mask-happy Voice: ${current || "Same as Chat"}`,
      title: "Whose voice the greeting is written in",
      items: [
        row("", "ph:chat-circle Same as Chat", { group: "chat", title: `Chat speaks as ${chat} now` }),
        ...voiceNames().map((name) => row(name, name, { group: "voice", lead: face(name) })),
      ],
    };
  }

  //: The ⋯ after the greeting's last word. Drawn again with every greeting and after a change, so its ticked voice is
  //: the stored one; focus stays on it.
  function mount() {
    const line = $("dash-greeting");
    if (!line) return;
    const old = line.parentElement.querySelector(":scope > .dash-hero-menu");
    const focused = old?.contains(document.activeElement);
    const menu = kebabMenu(
      [
        { label: "ph:arrows-clockwise Write it again", title: "A new greeting line in this voice", run: writeAgain },
        voiceRow(),
        { label: "ph:clock Clock and text look…", run: () => openLook() },
      ],
      "Greeting and clock"
    );
    menu.classList.add("dash-hero-menu");
    if (old) old.replaceWith(menu);
    else line.after(menu);
    line.parentElement.classList.add("with-menu");
    if (focused) menu.querySelector(".kebab-opener").focus();
    observeSize(line.parentElement, sizeMark, true);
  }

  //: The mark is as tall as the words beside it, from the title's capitals to the last line (01-forms-settings.css,
  //: which holds it between two sizes).
  const sizeMark = {
    read: () => $("dash-greeting")?.parentElement.offsetHeight,
    write: (tall) => tall && observeSize.vars($("dash-hero"), { "--dash-block": `${tall}px` }),
  };

  // --- the look panel ------------------------------------------------------

  let saving = Promise.resolve();
  const looks = writes(() => lookNow());

  //: Live: drawn first, then stored, one write at a time in press order. Each
  //: change is one step on the undo stack, as a layout save is (L696).
  function save(look) {
    looks.begin();
    const show = (next) => {
      prefsCache &&= { ...prefsCache, dashboard_hero: next };
      dress();
      syncPanel();
    };
    show(look);
    saving = saving.then(async () => {
      const saved = await apiJson("/preferences", { method: "PUT", noHistory: true, body: JSON.stringify({ dashboard_hero: look }) }).then(Boolean, () => false);
      const { before, last } = looks.end(saved, look);
      if (!saved) {
        if (!last) return; // a later choice carries this one with it and is still to be stored
        show(before);
        toast("The clock's look was not saved. Try again.", true, { about: "clock-look", action: ["Try again", () => save(look)] });
        return;
      }
      toast.over("clock-look");
      pushRequestUndo("Dashboard clock look", "/preferences", "PUT", { dashboard_hero: before }, { dashboard_hero: look }, async () => {
        prefsCache = await apiJson("/preferences").catch(() => prefsCache);
        dress();
        syncPanel();
      });
    });
  }

  function choose(key, value) {
    const look = { ...lookNow() };
    if (value) look[key] = value;
    else delete look[key];
    save(look);
  }

  function control({ key, label, options }) {
    const select = document.createElement("select");
    select.setAttribute("aria-label", label);
    for (const [value, words] of options) select.add(new Option(words, value));
    select.addEventListener("change", () => choose(key, select.value));
    return select;
  }

  function field(key, label, node, note) {
    const row = document.createElement("div");
    row.className = "dash-look-row";
    row.dataset.look = key;
    const name = document.createElement("span");
    name.className = "dash-look-name";
    name.textContent = label;
    row.append(name, node);
    if (note) {
      const words = document.createElement("p");
      words.className = "dash-look-note muted";
      words.textContent = note;
      row.append(words);
    }
    return row;
  }

  //: The 12 or 24 hour row is Settings' own `time_format`, not a second one.
  function hoursSelect() {
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Hours");
    for (const [value, words] of [["auto", "From my region"], ["12", "12 hour"], ["24", "24 hour"]]) select.add(new Option(words, value));
    select.addEventListener("change", async () => {
      prefsCache &&= { ...prefsCache, time_format: select.value };
      paintDashClock();
      //: Behind any look still being written: `setPreference` takes its answer as
      //: the whole of the preferences, and an earlier one lacks that look.
      await saving;
      await setPreference("time_format", select.value);
      paintDashClock();
      refreshAiGreeting.paintFact?.();
    });
    return select;
  }

  function syncPanel() {
    const panel = $("dash-look");
    if (!panel) return;
    const look = lookNow();
    for (const { key } of LOOK) {
      const select = panel.querySelector(`[data-look="${key}"] select`);
      const value = look[key] || "";
      if (select.value !== value) {
        select.value = value;
        select.dispatchEvent(new Event("sync"));
      }
    }
    const hours = panel.querySelector('[data-look="hours"] select');
    const choice = clockOptions.choice();
    if (hours.value !== choice) hours.value = choice;
    //: Focused keeps the clock on its one line over the greeting.
    const focused = $("tab-dashboard")?.dataset.density === "focused";
    panel.querySelector('[data-look="place"]').classList.toggle("hidden", focused);
    panel.querySelector('[data-action="reset"]').disabled = !Object.keys(look).length;
  }

  //: `switchTab` calls it too, with the page it goes to: off the dashboard the
  //: hero it previews is gone.
  function closeLook(name) {
    const panel = $("dash-look");
    if (!panel || name === "dashboard") return;
    const focused = panel.contains(document.activeElement);
    panel.remove();
    if (focused) opener()?.focus();
  }

  function buildLook() {
    const panel = document.createElement("div");
    panel.id = "dash-look";
    panel.className = "card dash-look";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-labelledby", "dash-look-title");
    const head = document.createElement("div");
    head.className = "dialog-head";
    const title = document.createElement("h2");
    title.id = "dash-look-title";
    title.textContent = "Clock and text look";
    const close = smallButton("ph:x", "Close", () => closeLook());
    close.classList.add("dialog-head-btn", "icon-only");
    head.append(title, close);
    const body = document.createElement("div");
    body.className = "dash-look-body";
    for (const spec of LOOK) body.append(field(spec.key, spec.label, control(spec), spec.key === "face" ? "The greeting takes it too." : ""));
    body.append(field("hours", "Hours", hoursSelect(), "The same setting as Settings, General. It changes times everywhere."));
    if (window.matchMedia("(max-width: 599.98px)").matches) {
      const note = document.createElement("p");
      note.className = "dash-look-note muted";
      note.textContent = "A phone shows the clock when it is below the greeting.";
      //: The one choice that shows the clock here leads; sixth, the rest seemed to do nothing.
      body.prepend(body.querySelector('[data-look="place"]'), note);
    }
    const foot = document.createElement("div");
    foot.className = "dash-look-foot";
    //: Reset turns itself off, which would drop focus to the page and take Escape with it.
    const reset = smallButton("ph:arrow-counter-clockwise Reset", "Back to the look the dashboard came with", async () => {
      const was = lookNow() || {};
      const items = LOOK.filter(({ key }) => was[key]).map(({ key, label, options }) => {
        const first = options.find(([value]) => !value)?.[1];
        return { key, label, detail: first ? `Back to ${first}` : "" };
      });
      const picked = await askReset("Reset the clock and text look", items, { same: "The look is already as it came." });
      if (!picked) return;
      const next = Object.fromEntries(Object.entries(was).filter(([key]) => !picked.includes(key)));
      done.focus();
      save(next);
    });
    reset.dataset.action = "reset";
    const done = smallButton("Done", "Close this panel", () => closeLook(), false);
    foot.append(reset, done);
    panel.append(head, body, foot);
    panel.addEventListener("keydown", (event) => {
      //: An open list takes the first Escape; a closed select, where the panel opens, does not.
      if (event.key === "Escape" && !event.defaultPrevented && !event.target.closest(".select-shell")?.querySelector('[aria-expanded="true"]')) {
        event.preventDefault();
        event.stopPropagation();
        closeLook();
      }
      //: The panel is last in the page, so Tab off either end goes back to the ⋯ that opened it, not to the top.
      if (event.key === "Tab") {
        const stops = [...panel.querySelectorAll("button, select, [tabindex='0']")].filter((el) => el.offsetParent && !el.disabled && el.tabIndex >= 0);
        if (event.target !== stops.at(event.shiftKey ? 0 : -1)) return;
        event.preventDefault();
        opener()?.focus();
      }
    });
    return panel;
  }

  //: Not modal: the hero behind it is the preview.
  async function openLook() {
    if (!$("dash-look")) {
      document.body.append(buildLook());
      ensureModule("panelMovable");
    }
    syncPanel();
    $("tab-dashboard").scrollTop = 0;
    //: A turn later: the menu that asked returns focus to its own ⋯ first.
    setTimeout(() => $("dash-look")?.querySelector(".select-opener, select")?.focus(), 0);
  }

  refreshAiGreeting.writeAgain = writeAgain;
  refreshAiGreeting.setVoice = setVoice;
  refreshAiGreeting.closeLook = closeLook;
  refreshAiGreeting.openLook = openLook;
  refreshAiGreeting.nextToday = nextToday;
  refreshAiGreeting.paintNext = paintNext;
  refreshAiGreeting.openMenu = () => opener()?.click();
  refreshAiGreeting.dressHero = () => {
    mount();
    dress();
  };
})();
