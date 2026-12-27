// blend-ask.js: Ask, and what an answer looks like, for the blended design (blend.js calls it; loaded with its first use).
//
// **Ask is one question and its answer.** The question is the page's heading. The answer says things in the app's letters
// and quotes you in yours, on the colour of their subject; the day you wrote each thing stands before it, the notes it came
// from stand beside it. The app's own controls do the work: they are moved here or pressed from here, never copied.
/* eslint-disable no-func-assign */
(() => {
  // --- whose words these are ----------------------------------------------------------------------------------------------
  const cut = (text) => [...text.matchAll(/[\p{L}\p{N}]+(?:['’.,:][\p{L}\p{N}]+)*/gu)].map((m) => ({ word: m[0].toLowerCase().replace(/’/g, "'"), from: m.index, to: m.index + m[0].length }));
  //: The longest run of words the two share: four at least, two of them long enough to mean something.
  const shared = (said, note) => {
    let best = null;
    let last = Array(note.length + 1).fill(0);
    for (let i = 0; i < said.length; i++) {
      const row = Array(note.length + 1).fill(0);
      for (let j = 0; j < note.length; j++) {
        if (said[i].word !== note[j].word) continue;
        row[j + 1] = last[j] + 1;
        if (row[j + 1] > (best?.long || 3)) best = { from: i - row[j + 1] + 1, long: row[j + 1] };
      }
      last = row;
    }
    const own = best && said.slice(best.from, best.from + best.long);
    return own?.filter((w) => w.word.length > 3).length > 1 ? { from: own[0].from, to: own.at(-1).to } : null;
  };
  const quote = (text, note, colour) => {
    const found = shared(cut(text.data), note);
    if (!found) return;
    const after = text.splitText(found.to);
    const mine = text.splitText(found.from);
    const mark = blend.el("span", "blend-said");
    mark.style.setProperty("--subject", colour);
    mine.replaceWith(mark);
    mark.append(mine);
    quote(text, note, colour);
    quote(after, note, colour);
  };
  const texts = (el) => {
    const all = [];
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) if (!walk.currentNode.parentElement.closest(".answer-citation, .answer-inline-source, .blend-froms, code, a, button")) all.push(walk.currentNode);
    return all;
  };

  // --- what it rests on ---------------------------------------------------------------------------------------------------
  const day = (at) => {
    const ago = blend.dayGap(at, new Date());
    if (ago <= 0) return "Today";
    if (ago < 7) return ago === 1 ? "Yesterday" : at.toLocaleDateString(undefined, { weekday: "long" });
    return at.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(at.getFullYear() === new Date().getFullYear() ? {} : { year: "2-digit" }) });
  };
  //: Each source by the number its mark wears, with its note, its colour and its day.
  const sources = async (scope) => {
    const { byId } = await blend.read();
    const map = new Map();
    for (const li of scope.querySelectorAll(".answer-source")) {
      const note = byId.get(Number(li.dataset.noteId));
      const colour = note?.subject ? categoryDotColour(note.subject) : "";
      if (colour) li.style.setProperty("--subject", colour);
      const said = li.querySelector(".answer-source-day");
      const title = li.querySelector(".answer-source-title").textContent.trim();
      for (const line of li.querySelectorAll(".answer-source-line")) line.classList.toggle("is-name", line.textContent.replace(/^“|”$/g, "").trim() === title);
      if (note && said.textContent) said.textContent = day(note.at);
      map.set(li.querySelector(".answer-source-number").textContent.trim(), { li, colour, day: said.textContent, words: cut(note?.text || li.querySelector(".answer-source-lines").textContent) });
    }
    return map;
  };
  const rest = (scope, all, used) => {
    const list = scope.querySelector(".answer-source-list");
    if (!list) return;
    //: Under the lines they back, the used ones are there already; beside, four make a column.
    const keep = new Set(list.parentElement.matches(".is-beside") || !used.length ? [...new Set([...used, ...all])].slice(0, Math.max(4, used.length)) : used);
    for (const s of all) s.li.classList.toggle("is-rest", !keep.has(s)), s.li.classList.toggle("is-used", used.includes(s));
    list.parentElement.querySelector(".blend-rest")?.remove();
    if (keep.size === all.length || list.classList.contains("is-whole")) return;
    const more = act(`${all.length - keep.size} more ${all.length - keep.size === 1 ? "note" : "notes"} read`, () => (list.classList.add("is-whole"), more.remove(), list.querySelector(".is-rest button")?.focus()), "blend-act blend-rest");
    list.after(more);
  };
  const BLOCKS = ":scope > :is(p, table, blockquote, h2, h3, h4), :scope > :is(ul, ol) > li";
  //: The note's own words under its name, unless the answer says them itself.
  const unsaid = (li, block) => {
    const plainly = (text) => text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    const above = plainly((block.closest("ul, ol") || block).parentElement.textContent);
    const line = [...li.querySelectorAll(".answer-source-line")].map((l) => l.textContent.replace(/^“|”$/g, "")).find((l) => !above.includes(plainly(l)));
    return line ? [blend.el("q", "", line)] : [];
  };
  //: Where there is no room beside, the note a line came from stands under the line: a press is its own row's press.
  const from = (block, own) => {
    const rows = own.map(({ li, colour }) => {
      const name = li.querySelector(".answer-source-title").textContent;
      const b = blend.el("button", "blend-from", blend.el("b", "", name), blend.el("small", "", li.querySelector(".answer-source-day").textContent), ...unsaid(li, block));
      b.type = "button";
      if (colour) b.style.setProperty("--subject", colour);
      b.addEventListener("click", () => li.querySelector(".answer-source-open").click());
      return b;
    });
    const box = blend.el("span", "blend-froms", ...rows.slice(0, 3));
    if (rows.length > 3) {
      const more = blend.el("button", "blend-from-more", `${rows.length - 3} more`);
      more.type = "button";
      more.addEventListener("click", () => more.replaceWith(...rows.slice(3)));
      box.append(more);
    }
    block.matches("li") ? block.append(box) : block.after(box);
  };
  //: **An answer, finished**: your words marked, each part dated, its notes under it where they cannot stand beside.
  const dress = async (answer, scope) => {
    const map = await sources(scope);
    const beside = Boolean(scope.querySelector(".answer-sources.is-beside"));
    const key = [beside, map.size, answer.querySelectorAll(".answer-sentence").length].join();
    if (answer.dataset.dressed === key && answer.dataset.said === String(answer.querySelectorAll("span.blend-said").length)) return;
    for (const old of answer.querySelectorAll("span.blend-said")) old.replaceWith(...old.childNodes);
    for (const old of answer.querySelectorAll(".blend-froms")) old.remove();
    answer.normalize();
    const shown = new Set();
    let before = "";
    for (const block of answer.querySelectorAll(BLOCKS)) {
      const own = [...new Set([...block.querySelectorAll(".answer-citation-link")].map((link) => map.get(link.textContent.trim())).filter(Boolean))];
      const days = new Set(own.map((s) => s.day));
      const said = days.size === 1 ? own[0].day : "";
      //: A line of a list is dated by what it says (a day it is due), so the day it was written stays with its note.
      const dated = block.matches("p") && said;
      if (dated && said !== before) block.dataset.day = said;
      else delete block.dataset.day;
      if (dated) before = said, own.forEach((s) => (s.li.dataset.dated = ""));
      for (const text of own.length ? texts(block) : []) for (const s of own) if (text.data.length > 12) quote(text, s.words, s.colour || "var(--muted)");
      //: A part that is all yours needs the letters alone; the colour is for telling yours from the app's.
      const mine = [...block.querySelectorAll("span.blend-said")];
      const yours = mine.reduce((n, el) => n + el.textContent.length, 0);
      const every = texts(block).reduce((n, t) => n + t.length, 0);
      for (const el of mine) el.classList.toggle("is-whole", yours > every * 0.8);
      const fresh = own.filter((s) => !shown.has(s));
      fresh.forEach((s) => shown.add(s));
      if (!beside && fresh.length) from(block, fresh);
    }
    //: One note needs no number; and what was read but not used waits behind a word.
    const used = [...map.values()].filter((s) => shown.has(s));
    scope.classList.toggle("has-one-source", used.length < 2);
    rest(scope, [...map.values()], used);
    answer.dataset.dressed = key;
    answer.dataset.said = String(answer.querySelectorAll("span.blend-said").length);
  };
  blend.dress = dress;
  //: The answer's words alone, for copying and reading aloud: no mark's number, no source's name.
  const plain = (answer) => {
    const copy = answer.cloneNode(true);
    for (const extra of copy.querySelectorAll(".answer-citation, .answer-inline-source, .blend-froms")) extra.remove();
    return [...copy.children].map((part) => part.textContent.trim()).filter(Boolean).join("\n\n");
  };

  // --- the page -----------------------------------------------------------------------------------------------------------
  const OPEN = "What do you want to know?";
  const who = () => {
    const ai = $("ask-use-ai");
    const length = $("ask-mode-select");
    const open = (at) => blend.menu(at, (row, rule) => {
      const pick = (on, word, act, disabled = false) => row(on ? "ph ph-check" : "", word, { disabled, click: act });
      pick(!ai.checked, "In your own words", () => ai.checked && ai.click());
      pick(ai.checked, ai.disabled ? "Written by AI (no model yet)" : "Written by AI", () => ai.checked || ai.click(), ai.disabled);
      rule();
      for (const o of length.options) pick(o.selected, `${o.textContent.trim()} answer`, () => ((length.value = o.value), length.dispatchEvent(new Event("change", { bubbles: true })), said()));
      rule();
      row("ph ph-calendar-blank", $("ask-as-of-row").classList.contains("hidden") ? "As your notes were on a past day" : "Back to your notes as they are now", $("ask-time-travel"));
      row("ph ph-sliders-horizontal", "How close a match must be", $("ask-search-tune"));
    }, "", inBox.title);
    const inBox = blend.button("caret-down", "", () => open(inBox), "blend-ask-who");
    //: A phone's box has room for the question alone, so there it is the first row of the page's own menu.
    const inMenu = blend.button("chat-text", "", () => ((inMenu.closest("details").open = false), open(inMenu.closest("details").querySelector("summary"))), "doc-dock-menu-item blend-ask-who-row");
    inBox.setAttribute("aria-haspopup", "menu");
    inBox.title = "Who answers, and how";
    const said = () => {
      const now = `${ai.checked ? "AI" : "Your words"}, ${length.selectedOptions[0]?.textContent.trim().toLowerCase() || "normal"}`;
      inBox.querySelector("span").textContent = now;
      inMenu.querySelector("span").textContent = `Answers: ${now.toLowerCase().replace(/^ai\b/, "AI")}`;
    };
    for (const el of [ai, length]) el.addEventListener("change", said);
    return { inBox, inMenu, said };
  };
  const act = (name, go, cls = "blend-act") => {
    const b = blend.el("button", cls, name);
    b.type = "button";
    b.addEventListener("click", go);
    return b;
  };
  //: What to do with an answer: three words, and the rest of the app's own ways behind the dots.
  const acts = () => {
    const kept = () => [...$("ask-answer-more").querySelectorAll(".menu-item")];
    const named = (word) => kept().find((item) => item.textContent.includes(word));
    const more = blend.button("dots-three", "More with this answer", () => blend.menu(more, (row, rule) => {
      row("ph ph-arrow-clockwise", "Ask it again", $("retry-btn"));
      row("ph ph-speaker-high", "Read it aloud", { click: () => speakText(plain($("ai-answer")), $("speak-btn")) });
      rule();
      for (const item of kept()) if (!/Remind me|as a note/.test(item.textContent)) row(item.querySelector("i")?.className || "", item.textContent.trim(), item);
    }), "ghost small icon-only");
    more.setAttribute("aria-haspopup", "menu");
    return blend.el("div", "blend-answer-acts", act("Remind me", () => named("Remind me")?.click()), act("Keep as a note", () => named("as a note")?.click()), act("Copy", copyAnswer), more);
  };
  blend.ask = () => {
    const page = $("ask");
    if (!page || page.dataset.blend === "") return;
    page.dataset.blend = "";
    copyAnswer = async () => {
      if (await copyToClipboard(plain($("ai-answer")), $("copy-btn"))) toast("Answer copied.");
    };
    const box = page.querySelector(".ask-composer");
    const field = $("question");
    const name = blend.el("h2", "blend-asked", OPEN);
    const all = act("Every question you have asked", () => $("ask-history-toggle").click(), "blend-act blend-ask-all");
    const { inBox, inMenu, said } = who();
    box.querySelector(".ask-controls").prepend(inBox);
    $("ask-history-toggle").before(inMenu);
    page.prepend(name);
    $("recent-questions").after(all);
    //: What the question will be asked of is said in the box it is asked in.
    box.prepend($("ask-scope"), $("ask-as-of-row"));
    page.append($("ask-status"), box);
    //: Who wrote it is said under the answer, with how it was made: first the answer, then its papers.
    const half = page.querySelector(".answer-half");
    $("ask-notes").after(acts(), half.querySelector(".answer-head"));
    const results = $("chat-results");
    const fold = $("ask-records-fold");
    let soon = 0;
    let shown = "";
    const settle = () => {
      soon = 0;
      if (!$("stop-btn").classList.contains("hidden") || results.classList.contains("hidden")) return;
      dress($("ai-answer"), results);
      blend.read().then(({ notes }) => {
        for (const row of results.querySelectorAll(".connection-row")) {
          const note = notes.find((n) => n.name === row.querySelector(".connection-row-title")?.textContent.trim());
          if (note?.subject) row.style.setProperty("--subject", categoryDotColour(note.subject));
        }
      });
      fold.hidden = !results.querySelector(".record-card");
      for (const mark of results.querySelectorAll(".record-card [data-category-dot]")) mark.closest(".record-card").style.setProperty("--subject", categoryDotColour(mark.dataset.categoryDot));
      //: What matched is behind its own word while the answer names its notes; with none named, it is what there is to read.
      if (shown === lastQuestion) return;
      shown = lastQuestion;
      setTimeout(() => fold.setAttribute("aria-expanded", String(!results.querySelector(".answer-source"))), 400);
    };
    const draw = () => {
      const done = !results.classList.contains("hidden");
      const past = !$("ask-history-panel").classList.contains("hidden");
      page.classList.toggle("is-answered", done && !past);
      if (page.classList.contains("is-past") !== past) page.classList.toggle("is-past", past), blend.shell.place();
      page.classList.toggle("is-asking", !$("stop-btn").classList.contains("hidden"));
      name.textContent = past ? "Every question you have asked" : (done && lastQuestion) || OPEN;
      field.placeholder = done ? "Ask the next thing" : "Ask your notes anything";
      all.hidden = $("ask-history-badge").classList.contains("hidden");
      said();
      soon ||= setTimeout(settle, 120);
    };
    blend.watch(page, { attributes: true, subtree: true, attributeFilter: ["class"] }, draw);
    //: A list's name stands over it, not before it on its line, so it needs no colon.
    const named = () => {
      for (const word of page.querySelectorAll(":scope > .recent > span:first-child, #ask-followups > span:first-child")) if (word.textContent.endsWith(":")) word.textContent = word.textContent.slice(0, -1);
    };
    for (const list of [$("suggested-questions"), $("recent-questions"), $("ask-followups")]) blend.watch(list, { childList: true }, named);
    named();
    blend.watch(results, { childList: true, subtree: true }, () => (soon ||= setTimeout(settle, 120)));
    //: The heading says the question, so the box is free for the next one.
    blend.watch($("ask-btn"), { attributes: true, attributeFilter: ["class"] }, () => {
      if (!$("ask-btn").classList.contains("hidden") && !$("ask-status").classList.contains("error") && field.value.trim() === lastQuestion) field.value = "", field.dispatchEvent(new Event("input", { bubbles: true }));
    });
    draw();
  };
})();
