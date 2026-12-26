// follow-along.js: a note or document with numbered steps, one step at a time (Follow along).
//
// Lazy (`LAZY_MODULES.followAlong`, lazy-entries.js), from a note card's steps chip, the ⋯ menus of a note and a
// document, and Tools and features. A recipe, a repair or a packing list is read at arm's length with busy hands: one
// step in large type, what it needs beside it, the times in its words as timers on the app's own Clock
// (utility-tools.js), the screen kept on. It reads the text and never writes it: the place, the ticks and the
// servings are kept on this device only (`follow-along`), by id, with none of the words. The times, the amounts and what
// each step uses are read by the server (ai/recognise_steps.py, the one reader): the steps show first, those follow.

(() => {
  const PLACES_KEPT = 30;

  //: --- Reading the text ----------------------------------------------------------------------------------------

  const ITEM = /^([ \t]*)(?:(\d{1,3})[.)]|[-*+])[ \t]+(\S.*)$/;
  const NEEDS_HEADING = /^(ingredients|what you need|you(?:'ll| will)? need|materials|tools|equipment|parts|kit|before you start)\b/i;
  const METHOD = /^(?:method|steps|instructions|directions|what to do|how to)\b/i;

  //: A heading typed as a plain or bold line, often straight under the last ingredient: "Method", "For the sauce:",
  //: "**Steps**". Read as part of the item above it, it was "1 egg Method".
  const PLAIN_HEADING = /^(?:ingredients|method|steps|instructions|directions|what you need|materials|tools|equipment|notes?)\s*:?$/i;
  function headingOf(line, inStep) {
    const marked = line.match(/^#{1,6}\s+(.+?)\s*#*$/) || line.match(/^(?:\*\*|__)([^*_]{2,60}?):?(?:\*\*|__):?\s*$/);
    if (marked) return marked[1];
    const plain = line.trimEnd();
    //: "When thick:" under a numbered step is part of the step.
    const named = PLAIN_HEADING.test(plain) || (!inStep && /^\p{Lu}[^.:]{1,40}:$/u.test(plain) && plain.split(/\s+/).length < 6);
    return named ? plain.replace(/\s*:$/, "") : "";
  }

  //: Every list item of the text, in order, each with the lines under it and the heading above it.
  function listItems(text) {
    const items = [];
    let heading = "";
    let item = null;
    let blank = false;
    let fenced = false;
    for (const line of stripFrontmatter(String(text || "")).replace(/\r\n?/g, "\n").split("\n")) {
      const fence = /^\s*(?:```|~~~)/.test(line);
      if (fenced || fence) {
        if (fence) fenced = !fenced;
        if (item) item.text += `\n${line.trim()}`;
        continue;
      }
      if (!line.trim()) {
        blank = true;
        continue;
      }
      const inner = item && /^(?: {2,}|\t)/.test(line);
      const found = line.match(ITEM);
      const title = headingOf(line, item?.kind === "number" && !blank);
      if (title) {
        heading = title;
        item = null;
      } else if (inner) {
        item.text += `${blank ? "\n" : ""}\n${line.replace(/^(?: {1,4}|\t)/, "")}`;
      } else if (found) {
        const box = found[2] ? null : mdList.box(found[3]);
        item = { kind: found[2] ? "number" : box ? "task" : "bullet", text: box ? box[2] : found[3], done: /x/i.test(box?.[1] || ""), heading };
        items.push(item);
      } else if (item && !blank) {
        item.text += `\n${line.trim()}`;
      } else {
        item = null;
      }
      blank = false;
    }
    return items;
  }

  //: The steps are the numbered lines; with none, the checklist. What is listed before them, or under a heading that
  //: says so ("Ingredients"), is what you need.
  function read(text) {
    const items = listItems(text);
    const of = (kind) => items.filter((item) => item.kind === kind);
    //: Ingredients numbered too: the steps are the numbers from "Method" on.
    const from = of("number").findIndex((item) => METHOD.test(item.heading));
    const numbers = from > 0 && of("number").length - from > 1 ? of("number").slice(from) : of("number");
    const steps = numbers.length > 1 ? numbers : of("task").length > 1 ? of("task") : [];
    const first = items.indexOf(steps[0]);
    const last = items.indexOf(steps.at(-1));
    //: A later part's list, "Sauce" above its own steps: bullets under a heading the step before them is not under.
    const nextPart = (item, i) => item.kind === "bullet" && i < last && item.heading !== steps.findLast((step) => items.indexOf(step) < i)?.heading;
    const needs = items.filter((item, i) => !steps.includes(item) && (i < first || NEEDS_HEADING.test(item.heading) || nextPart(item, i)));
    return { steps, needs: steps.length ? needs : [] };
  }

  function timeWords(seconds) {
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    return [h && `${h} h`, m && `${m} min`, s && `${s} s`].filter(Boolean).join(" ");
  }

  const lineOf = (text) => text.match(/^.*/)[0];

  //: --- What the server reads in them -----------------------------------------------------------------------------

  //: The route's caps (`StepsBody`, api/routes_utilities.py): what is past them has no timers and stays as written.
  const STEPS_MAX = 200;
  const STEP_CHARS = 4000;
  const TEXT_CHARS = 100000;

  //: Each step's times, the things it uses and whether it writes amounts, and each need for the number served. Asked
  //: on opening and at each change of that number; only the last answer is taken. It writes nothing (`readOnly`).
  function ask(page) {
    const mine = ++page.asked;
    const cut = (list) => list.slice(0, STEPS_MAX).map((item) => item.text.slice(0, STEP_CHARS));
    const body = { text: page.text.slice(0, TEXT_CHARS), steps: cut(page.steps), needs: cut(page.needs), n: page.state.n ?? null };
    apiJson("/utilities/steps", { method: "POST", readOnly: true, body: JSON.stringify(body) }).then(
      (read) => mine === page.asked && took(page, read, false),
      () => mine === page.asked && took(page, page.read, true));
  }

  //: An answer, or none: drawn into the page that is open, the timers once the Clock is there to run them.
  function took(page, read, failed) {
    Object.assign(page, { read, failed, serves: read?.serves });
    page.state.n ??= page.serves?.n;
    const timed = read?.times.some((times) => times.length);
    (timed ? ensureModule("utilities") : Promise.resolve()).then(() => {
      if (!page.ui.open) return;
      drawRead(page);
      if (!timed || page.ticking) return;
      page.ticking = true;
      page.tick();
      secondTick.add(page.tick);
    });
  }

  //: The number served as shown: with no answer for another, the amounts are as written.
  const served = ({ state, serves, failed }) => (failed ? serves?.n : state.n);

  //: The words of the step stay where they are: what was read goes under them and beside them.
  function drawRead(page) {
    const { state, ui, needs } = page;
    const why = page.failed ? "The times and amounts could not be worked out. Close these steps and open them again." : "";
    ui.why.textContent = why;
    if (needs.length) drawNeeds(page, state.at < 0 ? why : "");
    if (state.at < 0) return;
    drawUses(page, state.at);
    drawTimers(page);
  }

  //: --- The place, kept on this device ----------------------------------------------------------------------------

  const places = {
    all: () => prefs.json("follow-along", {}) || {},
    keep(key, place) {
      const all = places.all();
      delete all[key]; // put back last, so the oldest go first
      if (place) all[key] = place;
      prefs.setJSON("follow-along", Object.fromEntries(Object.entries(all).slice(-PLACES_KEPT)));
    },
  };

  //: --- The screen, kept on ---------------------------------------------------------------------------------------

  //: Held while the steps are open and asked for again when the tab comes back: a browser lets go of it when the tab is
  //: hidden, and one without it (or over plain http) dims as it always did.
  function keepScreenOn() {
    let lock = null;
    let over = false;
    const ask = async () => {
      if (over || document.visibilityState !== "visible") return;
      const got = await navigator.wakeLock?.request("screen").catch(() => null);
      if (over || (lock && !lock.released)) got?.release();
      else lock = got;
    };
    document.addEventListener("visibilitychange", ask);
    ask();
    return () => {
      over = true;
      document.removeEventListener("visibilitychange", ask);
      lock?.release();
    };
  }

  //: --- The sheet -------------------------------------------------------------------------------------------------

  const node = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });

  //: The steps on the page, or done a moment ago with "Go back" on offer: a private space that locks takes both.
  let live = null;
  //: How often the lock has been raised: a note still on its way when it was is not shown over the lock screen.
  let locks = 0;
  //: The app's own lock empties the card too (`purgeLockedContent`): the sheet closes, with its chime and its lit screen.
  for (const lock of ["private-spaces-closed", "notebook-purged"]) {
    document.addEventListener(lock, () => {
      locks++;
      live?.close();
      live = null;
    });
  }

  async function openFollowAlong(kind, id) {
    const before = locks;
    if (!id) {
      const without = { has: (entryId) => !noteIsMeeting.steps(allEntries.find((entry) => entry.id === entryId)) };
      const picked = await pickEntryDialog("Follow which note?", without);
      if (!picked) return;
      [kind, id] = ["note", picked.id];
    }
    const thing = await (kind === "note" ? fullEntry(id) : apiJson(`/documents/${id}`)).catch((error) => {
      toast(error.message || voiceLine("failed", "open those steps"), true);
    });
    if (!thing || locks !== before) return;
    const plan = read(thing.content);
    if (!plan.steps.length) {
      toast("There are no steps to follow here yet. Number its lines (1. 2. 3.) or make them a checklist.", "info");
      return;
    }
    const name = thing.title || noteNamePlain(thing.content, 80) || "Steps";
    show({ ...plan, text: thing.content, key: `${kind}:${id}`, name, timerName: (n) => (thing.is_private ? `Step ${n}` : `${clipText(name, 40)}, step ${n}`) });
  }

  //: Everything one open page of steps shares: the plan (`read`), where it is, and its parts on the page (`ui`).
  function show(plan) {
    const { steps, needs, key } = plan;
    const first = needs.length ? -1 : 0;
    const was = places.all()[key];
    const same = was?.of === steps.length;
    //: A checklist part ticked in the text opens at the first line still open.
    const open = Math.max(first, steps.some((step) => step.done) ? steps.findIndex((step) => !step.done) : first);
    const state = { at: same ? Math.min(was.at, steps.length - 1) : open, got: new Set(same ? was.got : []), n: (same && was.n) || undefined };
    const ui = { paints: [] };
    const page = { ...plan, first, state, ui, voice: stepVoice(ui), asked: 0, read: null };
    page.save = () => places.keep(key, { of: steps.length, at: state.at, got: [...state.got], n: state.n });
    page.last = () => state.at === steps.length - 1;
    page.go = (to) => {
      if (to >= steps.length) return finish();
      state.at = Math.max(first, to);
      page.voice.hush();
      page.save();
      drawPage(page);
    };

    function finish() {
      places.keep(key, null);
      ui.close();
      toastAction(`All ${steps.length} steps done.`, "Go back", () => {
        if (live !== ui) return;
        state.at = steps.length - 1;
        sheet();
      });
    }

    page.tick = () => {
      ringAgain(key);
      ui.paints.forEach((paint) => paint());
      drawOtherTimers(page);
    };

    function sheet() {
      live = ui;
      ui.open = true;
      openSheet({
        label: plan.name, name: "follow",
        build: (card, close) => buildPage(page, card, close),
        onClose() {
          ui.open = page.ticking = false;
          page.voice.hush();
          secondTick.remove(page.tick);
          letGo();
        },
      });
      const letGo = keepScreenOn();
      ui.next.focus();
      //: Come back to ("Go back"), what was read is still there.
      if (page.read && !page.failed) took(page, page.read, false);
      else ask(page);
    }
    sheet();
  }

  //: A step read aloud stops with its step, in the browser's voice or the natural one (studio.js); one still being
  //: fetched stops as it starts.
  function stepVoice(ui) {
    let reading = null;
    const stop = () => {
      if (window.speechSynthesis?.speaking) speechSynthesis.cancel();
      if (speakNatural.playing?.()) speakNatural("");
    };
    return {
      read() {
        const mine = (reading = {});
        const said = speakText(ui.words.innerText, ui.say);
        if (said) said.onstart = () => setTimeout(() => reading !== mine && stop());
      },
      hush() {
        if (reading) stop();
        reading = null;
      },
    };
  }

  //: --- What you need ---------------------------------------------------------------------------------------------

  function needRow(page, need, i) {
    const { state, save, read, failed } = page;
    const row = node("label", "follow-need");
    row.need = need;
    const box = Object.assign(document.createElement("input"), { type: "checkbox", checked: state.got.has(i) });
    box.addEventListener("change", () => {
      state.got[box.checked ? "add" : "delete"](i);
      save();
    });
    const words = node("span", "");
    const worked = !failed && need.text.length <= STEP_CHARS ? read?.rows[i] : undefined;
    renderInlineMarkdown(words, worked ?? need.text.replace(/\s*\n\s*/g, " "));
    row.append(box, words);
    return row;
  }

  //: "Serves − 4 +": the amounts below it for more or fewer.
  function servesLine(page) {
    const { state, serves, ui } = page;
    const n = served(page);
    const by = (step, icon, label) => {
      const button = smallButton(icon, label, () => {
        state.n = Math.min(99, Math.max(1, state.n + step));
        page.save();
        drawNeeds(page);
        if (state.at >= 0) drawUses(page, state.at);
        ask(page);
      });
      button.classList.add("icon-only", "ghost");
      button.setAttribute("aria-label", label);
      button.disabled = page.failed || n + step < 1 || n + step > 99;
      return button;
    };
    const line = node("div", "follow-serves");
    const count = node("strong", "", String(n));
    count.setAttribute("aria-live", "polite");
    line.append(node("span", "", serves.word), by(-1, "ph:minus", "Fewer"), count, by(1, "ph:plus", "More"));
    return line;
  }

  //: Drawn again when the number changes or is worked out, the keyboard left where it was.
  function drawNeeds(page, why = "") {
    const { needs, serves, ui } = page;
    const focused = ui.needs.contains(document.activeElement) ? document.activeElement : null;
    const label = focused?.getAttribute("aria-label");
    const ticked = [...ui.needs.querySelectorAll(".follow-need")].findIndex((row) => row.contains(focused));
    const rows = node("div", "follow-need-rows");
    let heading = null;
    needs.forEach((need, i) => {
      if (need.heading !== heading && need.heading && !NEEDS_HEADING.test(need.heading)) rows.append(node("h4", "", need.heading));
      heading = need.heading;
      rows.append(needRow(page, need, i));
    });
    ui.needs.replaceChildren(node("h3", "", "What you need"));
    if (serves) ui.needs.append(servesLine(page));
    if (serves && served(page) !== serves.n) ui.needs.append(node("p", "muted text-sm", `Written for ${serves.n}. Amounts written in the steps stay.`));
    if (why) ui.needs.append(node("p", "muted text-sm", why));
    ui.needs.append(rows);
    if (ticked >= 0) rows.querySelectorAll(".follow-need")[ticked]?.children[0].focus();
    else if (label) ui.needs.querySelector(`[aria-label="${label}"]`)?.focus();
  }

  //: --- Timers ----------------------------------------------------------------------------------------------------

  //: Those that ran out and nobody has pressed yet: a toast is gone in seconds, and the cook was at the sink.
  const rungOf = (key) => (window.utilityOps?.done || []).filter((clock) => clock.from?.startsWith(`${key}#`));
  const RING_AGAIN = 10; // seconds
  const RING_FOR = 60;

  //: The chime again, every ten seconds for a minute, until the button that says so is pressed.
  function ringAgain(key) {
    for (const clock of rungOf(key)) {
      if (Date.now() - clock.ended > RING_FOR * 1000) continue; // it ran out before the page was open
      clock.rang = (clock.rang || 0) + 1;
      if (clock.rang <= RING_FOR && clock.rang % RING_AGAIN === 0 && utilityOps.soundOn()) window.focusChime?.();
    }
  }

  const timersOf = (key) => (window.utilityOps?.clocks || []).filter((clock) => clock.from?.startsWith(`${key}#`));

  //: A time in the step's words, as a button: it starts a timer on the Clock, then shows what is left of it.
  function timerButton({ key, state, ui, timerName }, seconds) {
    const label = timeWords(seconds);
    //: The step and the length it was asked for, both in `from`: "1 min more" changes the clock's own length.
    const from = `${key}#${state.at}#${seconds}`;
    const name = timerName(state.at + 1);
    const running = () => timersOf(key).find((clock) => clock.from === from);
    const rung = () => rungOf(key).filter((clock) => clock.from === from);
    const button = smallButton(`Start ${label}`, "", () => {
      const clock = running();
      const over = rung();
      if (over.length) over.forEach((done) => utilityOps.dismiss(done.id));
      else if (clock) utilityOps.stop(clock);
      else utilityOps.named(name, seconds, from);
      paint();
    });
    function paint() {
      const clock = running();
      const left = clock && utilityOps.text(utilityOps.seconds(clock));
      const over = rung().length > 0;
      setLabel(button, over ? `ph:bell-ringing ${label} is up` : clock ? `ph:stop ${left}` : `ph:timer Start ${label}`);
      button.title = over ? `${label} is up: put it away` : clock ? `Stop the ${label} timer` : `Start a ${label} timer for this step`;
      button.setAttribute("aria-label", clock && !over ? `Stop the ${label} timer, ${left} left` : button.title);
      button.classList.toggle("is-running", Boolean(clock) && !over);
      button.classList.toggle("is-over", over);
    }
    paint();
    ui.paints.push(paint);
    return button;
  }

  //: The timers of other steps, at the foot: a press goes back to the step that started it. Rewritten only when a
  //: timer starts or ends, so the one the keyboard is on keeps it through each second.
  function drawOtherTimers({ key, state, steps, ui, go }) {
    const at = (clock) => parseInt(clock.from.slice(key.length + 1), 10);
    const rung = rungOf(key);
    const clocks = [...rung, ...timersOf(key)].filter((clock) => at(clock) !== state.at && at(clock) < steps.length);
    const ids = clocks.map((clock) => clock.id).join();
    if (ui.others.of !== ids) {
      ui.others.replaceChildren(...clocks.map((clock) => smallButton("ph:timer", `Go to step ${at(clock) + 1}`, () => go(at(clock)))));
      ui.others.of = ids;
    }
    clocks.forEach((clock, i) => {
      const over = rung.includes(clock);
      ui.others.children[i].classList.toggle("is-over", over);
      const says = over ? "time is up" : utilityOps.text(utilityOps.seconds(clock));
      setLabel(ui.others.children[i], `ph:${over ? "bell-ringing" : "timer"} Step ${at(clock) + 1} · ${says}`);
    });
  }

  //: --- The page --------------------------------------------------------------------------------------------------

  //: What the step uses, with its amounts for the number being served: on the list beside it, or on a line of its own
  //: where there is no room for the list.
  function drawUses(page, at) {
    const { needs, serves, ui, read } = page;
    const used = (read?.uses[at] || []).map((i) => ({ need: needs[i], i }));
    const n = served(page);
    const other = serves && n !== serves.n;
    const amounts = used.map(({ need, i }) => noteNamePlain((other && read.names[i]) || lineOf(need.text), 60));
    ui.uses.textContent = used.length ? `${other ? `For ${n}` : "You need"}: ${amounts.join(" · ")}` : "";
    ui.written.textContent = other && read.measured[at] ? `The amounts written in this step are for ${serves.n}.` : "";
    const marked = used.map((one) => one.need);
    for (const row of ui.needs.querySelectorAll(".follow-need")) row.classList.toggle("is-used", marked.includes(row.need));
  }

  function drawTimers(page) {
    const { state, ui, read } = page;
    ui.paints = [];
    ui.timers.replaceChildren(...(read?.times[state.at] || []).map((seconds) => timerButton(page, seconds)));
  }

  function drawStep(page) {
    const { steps, state, ui } = page;
    const step = steps[state.at];
    const next = steps[state.at + 1];
    ui.part.textContent = /^(?:method|steps|instructions|directions)$/i.test(step.heading) ? "" : step.heading;
    ui.words.replaceChildren();
    renderMarkdown(ui.words, step.text);
    drawUses(page, state.at);
    drawTimers(page);
    ui.after.textContent = next ? `Next: ${clipText(noteNamePlain(next.text), 120)}` : "";
  }

  function drawPage(page) {
    const { steps, state, ui, first } = page;
    const start = state.at < 0;
    const held = ui.card.contains(document.activeElement);
    ui.paints = [];
    ui.card.classList.toggle("is-start", start);
    ui.step.classList.toggle("hidden", start);
    if (!start) drawStep(page);
    ui.jump.value = String(state.at);
    ui.bar.replaceChildren(...steps.map((_, i) => node("i", i < state.at ? "is-done" : i === state.at ? "is-now" : "")));
    ui.back.disabled = state.at === first;
    setLabel(ui.next, start ? "ph:play Start" : page.last() ? "ph:check Finish" : "ph:arrow-right Next step");
    ui.say.classList.toggle("hidden", start);
    ui.main.scrollTop = 0;
    drawOtherTimers(page);
    //: Back at the first page, or a foot chip or a timer that went with its step: the keyboard moves to Next.
    if (held && (!ui.card.contains(document.activeElement) || document.activeElement.disabled)) ui.next.focus();
  }

  //: A key held down, or a finger drawn across, stops at the last step: only the button finishes.
  const turn = (page, by) => (by < 0 || !page.last()) && page.go(page.state.at + by);

  function onKeys(page, event) {
    if (event.target.closest("select, input") || event.altKey || event.ctrlKey || event.metaKey) return;
    const by = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[event.key];
    if (!by) return;
    event.preventDefault();
    turn(page, by);
  }

  //: A finger drawn across, mostly sideways: the next step, or the one before.
  function onSwipe(area, page) {
    let from = null;
    area.addEventListener("touchstart", (event) => {
      from = event.touches.length === 1 ? event.touches[0] : null;
    }, { passive: true });
    area.addEventListener("touchend", (event) => {
      const to = event.changedTouches[0];
      const x = from ? to.clientX - from.clientX : 0;
      if (Math.abs(x) > 60 && Math.abs(x) > 2 * Math.abs(to.clientY - from.clientY)) turn(page, x < 0 ? 1 : -1);
      from = null;
    }, { passive: true });
  }

  //: The way through: every step in a native select, and a line that fills.
  function buildTop({ steps, needs, ui, go }) {
    ui.jump = document.createElement("select");
    ui.jump.setAttribute("aria-label", "Go to a step");
    if (needs.length) ui.jump.add(new Option("What you need", "-1"));
    steps.forEach((step, i) => ui.jump.add(new Option(`Step ${i + 1} of ${steps.length}: ${clipText(noteNamePlain(step.text), 60)}`, String(i))));
    ui.jump.addEventListener("change", () => go(Number(ui.jump.value)));
    ui.bar = node("div", "follow-bar");
    ui.bar.setAttribute("aria-hidden", "true");
    const top = node("div", "follow-top");
    top.append(ui.jump, ui.bar);
    return top;
  }

  function buildMain({ needs, ui }) {
    ui.step = node("article", "follow-step");
    ui.part = node("p", "muted follow-part");
    ui.words = node("div", "follow-words");
    ui.words.setAttribute("aria-live", "polite"); // the words alone: a timer beside them changes each second
    ui.uses = node("p", "follow-uses");
    ui.written = node("p", "muted");
    ui.why = node("p", "muted");
    ui.timers = node("div", "follow-timers");
    ui.after = node("p", "muted follow-next");
    ui.step.append(ui.part, ui.words, ui.uses, ui.written, ui.timers, ui.why, ui.after);
    ui.needs = node("aside", "follow-needs");
    ui.needs.setAttribute("aria-label", "What you need");
    ui.main = node("div", "follow-main");
    ui.main.append(ui.step, ...(needs.length ? [ui.needs] : []));
    return ui.main;
  }

  function buildFoot({ state, ui, go, voice }) {
    ui.others = node("div", "follow-others");
    ui.back = smallButton("ph:arrow-left Back", "The step before (Left arrow)", () => go(state.at - 1));
    ui.say = smallButton("ph:speaker-high", "Read this step aloud", voice.read);
    ui.say.classList.add("icon-only", "ghost");
    ui.say.setAttribute("aria-label", "Read this step aloud");
    ui.next = Object.assign(document.createElement("button"), { type: "button", className: "follow-go", title: "The next step (Right arrow)" });
    ui.next.addEventListener("click", () => go(state.at + 1));
    const foot = node("div", "follow-foot");
    foot.append(ui.back, ui.say, ui.others, ui.next);
    return foot;
  }

  function buildPage(page, card, close) {
    Object.assign(page.ui, { card, close });
    card.classList.add("follow-card");
    card.dataset.holdsNotebook = "";
    card.append(buildTop(page), buildMain(page), buildFoot(page));
    card.addEventListener("keydown", (event) => onKeys(page, event));
    onSwipe(page.ui.main, page);
    if (page.needs.length) drawNeeds(page);
    drawPage(page);
  }

  ensureModule.follow.open = Object.assign(openFollowAlong, { read });
})();
