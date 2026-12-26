// follow-along.js: a note or document with numbered steps, one step at a time (Follow along).
//
// Lazy (`LAZY_MODULES.followAlong`, lazy-entries.js), from a note card's steps chip, the ⋯ menus of a note and a
// document, and Tools and features. A recipe, a repair or a packing list is read at arm's length with busy hands: one
// step in large type, what it needs beside it, the times in its words as timers on the app's own Clock
// (utility-tools.js), the screen kept on. It reads the text and never writes it: the place, the ticks and the
// servings are kept on this device only (`follow-along`), by id, with none of the words.

(() => {
  const PLACES_KEPT = 30;

  //: --- Reading the text ----------------------------------------------------------------------------------------

  const ITEM = /^([ \t]*)(?:(\d{1,3})[.)]|[-*+](?:[ \t]+\[([ xX])\])?)[ \t]+(\S.*)$/;
  const NEEDS_HEADING = /^(ingredients|what you need|you(?:'ll| will)? need|materials|tools|equipment|parts|kit|before you start)\b/i;
  const METHOD = /^(?:method|steps|instructions|directions|what to do|how to)\b/i;
  const SERVES = /\b(serves|makes|feeds|servings|yields?)\b\s*:?\s*(?:about\s+)?(\d{1,3})\b(?!\s*(?:min|hour|h\b|g\b|kg|ml|°|%))/i;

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
        item = { kind: found[2] ? "number" : found[3] ? "task" : "bullet", text: found[4], done: /x/i.test(found[3] || ""), heading };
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
    const [, word = "", n = 0] = String(text || "").match(SERVES) || [];
    return {
      steps, needs: steps.length ? needs : [],
      serves: Number(n) && needs.length ? { word: word[0].toUpperCase() + word.slice(1).toLowerCase(), n: Number(n) } : null,
    };
  }

  const WORDS = {
    a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, twelve: 12,
    fifteen: 15, twenty: 20, thirty: 30, forty: 40, "forty-five": 45, fifty: 50, sixty: 60, ninety: 90, "half an": 0.5, "half a": 0.5,
  };
  const N = `[1-3]/[2-4]|\\d+(?:\\.\\d+)?|half an?|${Object.keys(WORDS).filter((w) => !/ /.test(w)).sort((a, b) => b.length - a.length).join("|")}`;
  const HALF = "(?:\\s*(½)|\\s+(1/2)|\\s+and\\s+a\\s+(half))?";
  const SPAN = `(${N})${HALF}(?:\\s*(?:-|–|to|or)\\s*(?:${N}))?[\\s-]*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\\b`;
  //: One length in two or three parts, "1 hour 30 minutes" or "1 minute 30 seconds": minutes follow only hours, and
  //: seconds only minutes, so "5 minutes, 10 minutes" stays two.
  const LENGTH = `${SPAN}(\\s+and\\s+a\\s+half)?`
    + `(?:(?<=(?:hours?|hrs?|half))\\s*(?:,|and)?\\s*(${N})[\\s-]*(?:minutes?|mins?)\\b)?`
    + `(?:(?<=(?:minutes?|mins?))\\s*(?:,|and)?\\s*(${N})[\\s-]*(?:seconds?|secs?)\\b)?`;
  const EVERY = new RegExp(`\\b(?:every|per|each)\\s+${LENGTH}`, "gi"); // how often, not how long
  const TIME = new RegExp(`(?<![\\w./])${LENGTH}(?!\\s+(?:ago|earlier|a day))`, "gi");

  //: "30m" is as often metres as minutes, so h, m and s written against a number are a time only after a word that
  //: leads to one (for, another, wait, rest, leave, or a cooking verb, with "about" and the like between), and not
  //: before "of", "long", "away" and the like. Lower case only: "5M" is a size.
  const LEAD = "(?:for|another|wait|rest|leave|bake|cook|simmer|boil|roast|fry|chill|prove|proof|soak|steep|microwave)";
  const SHORT = new RegExp(
    `\\b(${LEAD}\\s+(?:(?:about|around|roughly|another|a further)\\s+)?(?:\\d{1,3}\\s?[-–]\\s?)?)`
    + "((?:\\d{1,3}[hms]\\b\\s?)+)(?!\\s*(?:of|long|wide|high|deep|away|apart|from)\\b)", "gi");
  const UNITS = { h: "hours", m: "minutes", s: "seconds" };
  const longUnits = (_, lead, short) => lead + short.replace(/(\d+)([hms])/g, (all, n, unit) => `${n} ${UNITS[unit] || all}`);

  //: Quarters of an hour and "2h 30m", as hours and minutes. A typed 1/4 or 3/4 before hours is its glyph first:
  //: "1 1/4 hours" read as 1/4 of an hour.
  const plainTimes = (text) => text
    .replace(/\b(\d{1,2})(?:h|hrs?)(\d{2})\b/gi, "$1 hours $2 minutes")
    .replace(SHORT, longUnits)
    .replace(/(?<![\d/])([13])\/4(?=\s*(?:of an\s+)?(?:hours?|hrs?)\b)/gi, (_, n) => (n === "1" ? "¼" : "¾"))
    .replace(/\b(\d{1,2})(?:\s+and)?\s?([¼¾])\s?(?:hours?|hrs?)\b/gi, (_, n, q) => `${n} hour ${q === "¼" ? 15 : 45} minutes`)
    .replace(/\bthree[\s-]quarters of an\s+hour\b|¾\s*(?:of an\s+)?hours?\b/gi, " 45 minutes")
    .replace(/\b(\d{1,2}|an?|one|two|three) hours? and (a|three) quarters?\b/gi, (_, n, q) => `${n} hour ${q === "a" ? 15 : 45} minutes`)
    .replace(/\b(?:a )?quarter (?:of an )?hour\b|¼\s*(?:of an\s+)?hours?\b/gi, "15 minutes")
    .replace(/\b(\d{1,2})\s?h(?:rs?|ours?)?\s?(\d{1,2})\s?(?:m|mins?|minutes?)\b/gi, "$1 hours $2 minutes");

  //: The times a step names, in seconds, each once; the shorter end of a range, so it is looked at in time.
  function times(text) {
    const out = [];
    const value = (word) => WORDS[word.toLowerCase()] ?? (word[1] === "/" ? word[0] / word[2] : Number(word));
    for (const m of plainTimes(String(text)).replace(EVERY, ";").matchAll(TIME)) {
      const unit = /^h/i.test(m[5]) ? 3600 : /^m/i.test(m[5]) ? 60 : 1;
      if (unit === 1 && /^(?:an?|one)$/i.test(m[1])) continue; // "wait a second"
      const half = m[2] || m[3] || m[4] || m[6] ? 0.5 : 0;
      const seconds = Math.round((value(m[1]) + half) * unit + (m[7] ? value(m[7]) * 60 : 0) + (m[8] ? value(m[8]) : 0));
      if (seconds >= 5 && seconds <= 86400 && !out.includes(seconds)) out.push(seconds);
    }
    return out;
  }

  function timeWords(seconds) {
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    return [h && `${h} h`, m && `${m} min`, s && `${s} s`].filter(Boolean).join(" ");
  }

  const GLYPHS = { "¼": 1 / 4, "½": 1 / 2, "¾": 3 / 4, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 1 / 8 };
  //: One amount as written: "1 1/2", "3/4", "1½", "1,000", "1.5".
  const AMOUNT = "(?:\\d+(?:\\s+|-)\\d/\\d|\\d/\\d|(?:\\d+\\s?)?[¼½¾⅓⅔⅛]|(?!0\\d)(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:[.,]\\d{1,2})?))";
  //: And the far end of a range, with its unit said at both ends or once: "100g-150g", "½ to ¾".
  const RANGE = `(?:(\\s?(?:k?g|mg|[mc]?l|oz|lbs?|cups?|tbsp|tsp)\\b)?(\\s*[-–]\\s*|\\s+to\\s+)(${AMOUNT}))?`;
  const NOT_AN_AMOUNT = "(?!\\s*-?\\s*(?:°|[CFWVA]\\b|(?:st|nd|rd|th|Ah|mAh|amps?|volts?|watts?|bar|psi)\\b|cm\\b|mm\\b|inch|in\\.|\"|%|/|:))"
    + "(?!\\s*(?:[-–]|to\\b)\\s*[\\d¼½¾⅓⅔⅛])(?![\\d]|[.,]\\d)";
  const LEADING = new RegExp(`^(\\W{0,3}?)(${AMOUNT})${RANGE}${NOT_AN_AMOUNT}`);
  const MEASURED = new RegExp(
    `((?:^|[\\s(,:]))(${AMOUNT})${RANGE}(?=\\s?(?:k?g|mg|[mc]?l|litres?|liters?|tbsp|tsp|cups?|oz|lbs?|pints?|cloves?|tins?|cans?)\\b)`);
  //: "two 400g tins": how many is the word, and the size of each stays.
  const COUNTS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
  const COUNTED = new RegExp(`^(\\W{0,3}?)(${COUNTS.join("|")})(?=\\s)`, "i");

  //: One amount said two ways, "225g/8oz" or "500g (1lb 2oz)": both are worked out. "1 tin (400g)" is one tin, and two are.
  const UNIT = "(?:k?g|mg|[mc]?l|fl\\.? ?oz|oz|lbs?|litres?|liters?|pints?|cups?|tbsp|tsp)\\b\\.?";
  const SAID = `(?:\\d+ )?[\\d.,/¼½¾⅓⅔⅛–-]+ ?${UNIT}`;
  const PAIRED = new RegExp(`^\\W{0,3}${SAID}(?: ?[/(,+] ?| )${SAID}(?: ${SAID})?`, "i");
  const EACH = new RegExp(`(^|[^\\d.,/]\\/|[^\\d.,/])(${AMOUNT})${RANGE}(?=\\s?${UNIT})`, "gi");

  //: "1,000" is a thousand and "1,5" is one and a half.
  const amount = (words) => Number(/,\d{3}/.test(words) ? words.replaceAll(",", "") : words.replace(",", "."));

  //: An `AMOUNT` as a number: the whole, then the fraction written after it.
  function valueOf(words) {
    const [, whole, top, bottom] = words.match(/^(?:(\d+)(?:\s+|-))?(\d)\/(\d)$/) || [];
    if (top) return Number(whole || 0) + top / bottom;
    const glyph = GLYPHS[words.at(-1)];
    return glyph ? Number(words.slice(0, -1)) + glyph : amount(words);
  }

  function amountWords(n) {
    if (n >= 100) return String(Math.round(n / 5) * 5);
    if (n >= 20) return String(Math.round(n));
    const whole = Math.floor(n + 0.04);
    const rest = n - whole;
    if (Math.abs(rest) < 0.05) return String(whole);
    const glyph = Object.keys(GLYPHS).find((g) => Math.abs(GLYPHS[g] - rest) < 0.04);
    return glyph ? `${whole || ""}${glyph}` : String(Math.round(n * 10) / 10);
  }

  //: An ingredient for more or fewer people: its first amount, "500g", "1 ½ cups", "2-3 cloves" or "Flour, 500g". An
  //: oven's heat or a tin's width is not one.
  function scaled(text, by) {
    if (by === 1) return text;
    const times = (words) => amountWords(valueOf(words) * by);
    const swap = (whole, before, first, unit = "", dash, end) => `${before}${times(first)}${dash ? `${unit}${dash}${times(end)}` : ""}`;
    const counted = (whole, before, word) => {
      const n = (COUNTS.indexOf(word.toLowerCase()) + 1) * by;
      const said = COUNTS[n - 1] || amountWords(n);
      return before + (word[0] === word[0].toUpperCase() ? said[0].toUpperCase() + said.slice(1) : said);
    };
    if (COUNTED.test(text)) return text.replace(COUNTED, counted);
    const pair = text.match(PAIRED)?.[0];
    if (pair) return pair.replace(EACH, swap) + text.slice(pair.length);
    return LEADING.test(text) ? text.replace(LEADING, swap) : text.replace(MEASURED, swap);
  }

  //: The things listed as needed that a step names, by the last word of each: "200g strong flour" in "Mix the flour".
  //: Of two that share it, icing sugar and caster sugar, the one the step names in full.
  const NOT_A_THING = new RegExp("^(?:.*\\p{L}{3}ed|large|small|medium|fresh|fine|finely|roughly|warm|cold|hot|optional|each|more|extra"
    + "|taste|serve|tbsp|tsp|cups?|grams?|pinch|handful|packs?|packets?)$", "u");
  const lineOf = (text) => text.match(/^.*/)[0];
  const stem = (word) => word.replace(/ies$/, "y").replace(/oes$/, "o").replace(/s$/, "");
  const wordsIn = (text) => (text.toLowerCase().match(/\p{L}{3,}/gu) || []);

  function uses(needs, text) {
    const said = new Set(wordsIn(text).map(stem));
    const found = needs.flatMap((need) => {
      const name = lineOf(need.text).replace(/\([^)]*\)/g, " ").split(/[,;:]| (?:-|–|for|to) /i)[0];
      const things = name.split(/\band\b|\bor\b|&/i).map((part) => wordsIn(part).filter((w) => !NOT_A_THING.test(w)).map(stem));
      const thing = things.find((words) => words.length && said.has(words.at(-1)));
      return thing ? [{ need, last: thing.at(-1), full: thing.every((word) => said.has(word)) }] : [];
    });
    return found.filter((one) => one.full || !found.some((other) => other.full && other.last === one.last)).map((one) => one.need);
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
    show({ ...plan, key: `${kind}:${id}`, name, timerName: (n) => (thing.is_private ? `Step ${n}` : `${clipText(name, 40)}, step ${n}`) });
  }

  //: Everything one open page of steps shares: the plan (`read`), where it is, and its parts on the page (`ui`).
  function show(plan) {
    const { steps, needs, serves, key } = plan;
    const first = needs.length ? -1 : 0;
    const was = places.all()[key];
    const same = was?.of === steps.length;
    //: A checklist part ticked in the text opens at the first line still open.
    const open = Math.max(first, steps.some((step) => step.done) ? steps.findIndex((step) => !step.done) : first);
    const state = { at: same ? Math.min(was.at, steps.length - 1) : open, got: new Set(same ? was.got : []), n: (same && was.n) || serves?.n };
    const ui = { paints: [] };
    const page = { ...plan, first, state, ui, voice: stepVoice(ui) };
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

    function tick() {
      ringAgain(key);
      ui.paints.forEach((paint) => paint());
      drawOtherTimers(page);
    }

    function sheet() {
      let shut = false;
      live = ui;
      openSheet({
        label: plan.name, name: "follow",
        build: (card, close) => buildPage(page, card, close),
        onClose() {
          shut = true;
          page.voice.hush();
          secondTick.remove(tick);
          letGo();
        },
      });
      const letGo = keepScreenOn();
      ui.next.focus();
      if (steps.some((step) => times(step.text).length)) {
        ensureModule("utilities").then(() => {
          if (shut) return;
          tick();
          secondTick.add(tick);
        });
      }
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

  function needRow({ state, serves, save }, need, i) {
    const row = node("label", "follow-need");
    row.need = need;
    const box = Object.assign(document.createElement("input"), { type: "checkbox", checked: state.got.has(i) });
    box.addEventListener("change", () => {
      state.got[box.checked ? "add" : "delete"](i);
      save();
    });
    const words = node("span", "");
    renderInlineMarkdown(words, scaled(need.text.replace(/\s*\n\s*/g, " "), serves ? state.n / serves.n : 1));
    row.append(box, words);
    return row;
  }

  //: "Serves − 4 +": the amounts below it for more or fewer.
  function servesLine(page) {
    const { state, serves, ui } = page;
    const by = (step, icon, label) => {
      const button = smallButton(icon, label, () => {
        state.n = Math.min(99, Math.max(1, state.n + step));
        page.save();
        drawNeeds(page);
        if (state.at >= 0) drawUses(page, page.steps[state.at]);
        ui.needs.querySelector(`[aria-label="${label}"]`)?.focus();
      });
      button.classList.add("icon-only", "ghost");
      button.setAttribute("aria-label", label);
      button.disabled = state.n + step < 1 || state.n + step > 99;
      return button;
    };
    const line = node("div", "follow-serves");
    const count = node("strong", "", String(state.n));
    count.setAttribute("aria-live", "polite");
    line.append(node("span", "", serves.word), by(-1, "ph:minus", "Fewer"), count, by(1, "ph:plus", "More"));
    return line;
  }

  function drawNeeds(page) {
    const { needs, serves, state, ui } = page;
    const rows = node("div", "follow-need-rows");
    let heading = null;
    needs.forEach((need, i) => {
      if (need.heading !== heading && need.heading && !NEEDS_HEADING.test(need.heading)) rows.append(node("h4", "", need.heading));
      heading = need.heading;
      rows.append(needRow(page, need, i));
    });
    ui.needs.replaceChildren(node("h3", "", "What you need"));
    if (serves) ui.needs.append(servesLine(page));
    if (serves && state.n !== serves.n) ui.needs.append(node("p", "muted text-sm", `Written for ${serves.n}. Amounts written in the steps stay.`));
    ui.needs.append(rows);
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
  function drawUses({ needs, serves, state, ui }, step) {
    const used = uses(needs, step.text);
    const other = serves && state.n !== serves.n;
    const amounts = used.map((need) => noteNamePlain(scaled(lineOf(need.text), other ? state.n / serves.n : 1), 60));
    ui.uses.textContent = used.length ? `${other ? `For ${state.n}` : "You need"}: ${amounts.join(" · ")}` : "";
    ui.written.textContent = other && MEASURED.test(step.text) ? `The amounts written in this step are for ${serves.n}.` : "";
    for (const row of ui.needs.querySelectorAll(".follow-need")) row.classList.toggle("is-used", used.includes(row.need));
  }

  function drawStep(page) {
    const { steps, state, ui } = page;
    const step = steps[state.at];
    const next = steps[state.at + 1];
    ui.part.textContent = /^(?:method|steps|instructions|directions)$/i.test(step.heading) ? "" : step.heading;
    ui.words.replaceChildren();
    renderMarkdown(ui.words, step.text);
    drawUses(page, step);
    ui.timers.replaceChildren(...times(step.text).map((seconds) => timerButton(page, seconds)));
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
    ui.timers = node("div", "follow-timers");
    ui.after = node("p", "muted follow-next");
    ui.step.append(ui.part, ui.words, ui.uses, ui.written, ui.timers, ui.after);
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

  ensureModule.follow.open = Object.assign(openFollowAlong, { read, times, scaled, timeWords, uses });
})();
