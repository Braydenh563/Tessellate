// answer-sources.js: an answer that can be checked, with its sources beside it (L-chat-8500). The words a
// sentence came from stand next to it: a list of the cited notes, each with its title, day and quoted line, beside
// the answer where there is room and under it where there is not; a sentence pressed lights its source. The one
// renderer for Chat and Ask (`renderAnswerGrounding` calls it). Shares the AnswerKit object with answer-kit.js.
(() => {
  const Kit = window.AnswerKit;
  const states = new Map(); // scope element -> what its answer drew
  let drawn = 0;

  // --- which line a sentence came from, from the words alone --------------------------------------------------

  const SOURCE_STOPWORDS = new Set(("the a an and or but of to in on at for from with by is are was were be been it its this that " +
    "these those you your yours i my me we our they their there here as so if then than not no yes do does did has have had " +
    "can will would could should about into out up down over also note notes noted").split(" "));
  //: The words and numbers that say something: a short word or a stopword matches any line at all.
  function sourceTerms(text) {
    return new Set((String(text || "").toLowerCase().match(/[\p{L}\p{N}]+/gu) || [])
      .filter((word) => /\p{N}/u.test(word) || (word.length > 2 && !SOURCE_STOPWORDS.has(word))));
  }

  //: Where sentences end, as the server splits them: punctuation, then space and a capital, figure or quote.
  function sourceSentences(text) {
    const out = [];
    const ends = /[.!?…]+["'”’)\]]*\s+(?=[\p{Lu}\p{N}"'“([])|[。！？]+\s*/gu;
    let from = 0;
    for (const end of text.matchAll(ends)) {
      out.push([from, end.index + end[0].trimEnd().length]);
      from = end.index + end[0].length;
    }
    if (from < text.length) out.push([from, text.length]);
    return out;
  }

  //: A note as its sentences, line by line, each with where it sits in the note's text and without the line's marker.
  function sourceUnits(content) {
    const units = [];
    let at = 0;
    let front = /^---\n/.test(content);
    for (const raw of String(content || "").split("\n")) {
      const here = at;
      at += raw.length + 1;
      if (front) {
        if (here && raw.trim() === "---") front = false;
        continue;
      }
      const lead = /^\s*(?:#{1,6}\s+|>\s*|[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+|\|)*/.exec(raw)[0].length;
      const body = raw.slice(lead);
      for (const [from, to] of sourceSentences(body)) {
        const text = body.slice(from, to).trim();
        if (text) units.push({ text, start: here + lead + from, end: here + lead + to });
      }
    }
    return units;
  }

  //: **Never guessed.** The line holding the most of the sentence's words, among those the server's own passage
  //: (`start`, `end`) touches first; under two words (one, for a one-word claim) or a quarter of them, none.
  function citedLine(content, sentence, start, end) {
    const want = sourceTerms(sentence);
    if (!want.size) return null;
    const units = sourceUnits(content);
    const near = Number.isInteger(start) && Number.isInteger(end) ? units.filter((u) => u.start < end && u.end > start) : [];
    const best = (list) => {
      let found = null;
      for (const unit of list) {
        const have = sourceTerms(unit.text);
        const shared = [...want].filter((word) => have.has(word));
        const figure = shared.some((word) => /\p{N}/u.test(word));
        const score = shared.length + (figure ? 0.5 : 0);
        if (shared.length >= Math.min(2, want.size) && shared.length / want.size >= 0.25 && (!found || score > found.score)) found = { ...unit, score };
      }
      return found;
    };
    return best(near) || best(units);
  }

  //: A greeting, a lead-in and a question claim nothing, so they are not counted or said to lack a source.
  function claimsSomething(sentence) {
    const text = String(sentence || "").trim();
    if (/[?？]["'”’)\]*_]*$/.test(text) || /[:：][*_]*$/.test(text)) return false;
    const greeting = /^(?:hi|hello|hey|good (?:morning|afternoon|evening)|sure|of course|certainly|absolutely|here(?:'|’)?s|here (?:is|are)|you(?:'|’)?re welcome|happy to help|no problem)\b/i;
    return !(greeting.test(text) && text.split(/\s+/).length <= 9);
  }

  //: The line at the foot: how much of the answer came from the notes. "" where the answer used none (the app
  //: says that once, in its own notice) or nothing was counted.
  function sourcesFootLine({ total, missing, sources, noun = "note", quoted = false }) {
    if (!sources) return "";
    const from = sources === 1 ? `this ${noun}` : `these ${sources} ${noun}s`;
    if (missing > 0) return `${missing} of ${total} sentences ${missing === 1 ? "has" : "have"} no source in your notes.`;
    return `Every ${quoted ? "quoted line" : "sentence"} came from ${from}.`;
  }

  //: The counts that line is made of, from the server's (`grounding.support`), less what claims nothing.
  function sourcesCounts(support) {
    if (!support || !Number.isInteger(support.sentences) || !support.supported) return null;
    const unclaimed = (support.unsupported || []).filter((sentence) => !claimsSomething(sentence)).length;
    return { total: support.sentences - unclaimed, missing: Math.max(0, support.sentences - support.supported - unclaimed) };
  }

  // --- the sentences of the drawn answer ----------------------------------------------------------------------

  const SENTENCE_BLOCKS = "p, li, td, th, blockquote, dd, h1, h2, h3, h4, h5, h6";
  const SENTENCE_SKIPS = "pre, .answer-citation, .typing-dots, .typing-label, .answer-figure, .code-bar, .answer-inline-source";
  //: What keeps its own action inside a sentence: its text is read with the sentence but never wrapped.
  const SENTENCE_KEEPS = "a, button, label, input, summary";

  function sentenceBlocks(target) {
    return [target, ...target.querySelectorAll(SENTENCE_BLOCKS)].map((block) => {
      const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
      const nodes = [];
      let text = "";
      while (walker.nextNode()) {
        const node = walker.currentNode;
        const parent = node.parentElement;
        const own = parent.closest(SENTENCE_BLOCKS);
        if (parent.closest(SENTENCE_SKIPS) || (own && target.contains(own) ? own : target) !== block) continue;
        nodes.push({ node, at: text.length });
        text += node.data;
      }
      return { nodes, text };
    });
  }

  function unwrapSentences(target) {
    for (const span of target.querySelectorAll(".answer-sentence")) span.replaceWith(...span.childNodes);
    for (const line of target.querySelectorAll(".answer-inline-source")) line.remove();
    target.normalize();
  }

  //: The same sentence on both sides, compared as the marks are (letters and figures only).
  const sameSentence = (a, b) => a === b || (b.length >= 12 && a.includes(b)) || (a.length >= 12 && b.includes(a));

  //: What the server said of a sentence on the page: the rows that back it, or that none does.
  function sentenceSaid(state, text) {
    const key = Kit.citationKey(text);
    if (!key) return null;
    const rows = state.keyed.filter((row) => sameSentence(key, row.key)).map((row) => row.g);
    const unique = [...new Map(rows.map((g) => [Kit.citeKey(g.kind, g.note_id), g])).values()];
    if (unique.length) return { rows: unique, text };
    return claimsSomething(text) && state.unbacked.some((other) => sameSentence(key, other)) ? { rows: [], text } : null;
  }

  function wrapSentences(state) {
    state.sentences = [];
    state.unmarked = 0;
    for (const target of state.answers()) {
      unwrapSentences(target);
      for (const { nodes, text } of sentenceBlocks(target)) {
        const found = [];
        for (const [from, to] of sourceSentences(text)) {
          const words = text.slice(from, to);
          const said = sentenceSaid(state, words);
          if (!said?.rows.length && claimsSomething(words) && sourceTerms(words).size >= 3) state.unmarked += 1;
          if (said) found.push({ from, to, said });
        }
        wrapRanges(state, nodes, found);
      }
    }
    const first = state.sentences.find((sentence) => sentence.els.length);
    if (first) first.els[0].tabIndex = 0;
  }

  //: Each sentence's part of each text node in its own span; from the last one back, so offsets hold.
  function wrapRanges(state, nodes, found) {
    const sids = found.map(({ said }) => state.sentences.push({ ...said, els: [] }) - 1);
    for (let i = nodes.length - 1; i >= 0; i -= 1) {
      const { node, at } = nodes[i];
      if (node.parentElement.closest(SENTENCE_KEEPS)) continue;
      const end = at + node.data.length;
      for (let j = found.length - 1; j >= 0; j -= 1) {
        const from = Math.max(found[j].from, at);
        const to = Math.min(found[j].to, end);
        if (from >= to || !node.data.slice(from - at, to - at).trim()) continue;
        const range = document.createRange();
        range.setStart(node, from - at);
        range.setEnd(node, to - at);
        const span = document.createElement("span");
        span.className = "answer-sentence";
        span.dataset.sentence = String(sids[j]);
        range.surroundContents(span);
        state.sentences[sids[j]].els.unshift(span);
      }
    }
    for (const sid of sids) describeSentence(state, sid);
  }

  //: The first part of a sentence is its control: one stop in the Tab order for the whole answer, arrows between.
  function describeSentence(state, sid) {
    const { els, rows } = state.sentences[sid];
    if (!els.length) return;
    els[0].tabIndex = -1;
    els[0].setAttribute("role", "button");
    els[0].setAttribute("aria-expanded", "false");
    const ids = rows.map((g) => state.rows.get(Kit.citeKey(g.kind, g.note_id))?.li.id).filter(Boolean);
    els[0].setAttribute("aria-describedby", ids.join(" ") || state.none.id);
  }

  // --- the list of sources ------------------------------------------------------------------------------------

  const sourceNode = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
  const sourceDay = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: new Date(iso).getFullYear() === new Date().getFullYear() ? undefined : "numeric" }) : "");

  function sourceRow(state, key, g, number) {
    const entry = state.snapshots.get(key);
    const li = sourceNode("li", "answer-source");
    li.id = `answer-source-${++drawn}`;
    li.dataset.cite = key;
    if (!Kit.isItemRow(g)) li.dataset.noteId = String(g.note_id);
    const open = sourceNode("button", "answer-source-open");
    open.type = "button";
    const title = g.title || noteNamePlain(entry?.content, 60) || g.label || "Untitled";
    const day = sourceNode("span", "answer-source-day", sourceDay(entry?.created_at));
    open.append(sourceNode("span", "answer-source-number", String(number)), sourceNode("span", "answer-source-title", title), day);
    const lines = sourceNode("span", "answer-source-lines");
    li.append(open);
    open.append(lines);
    open.addEventListener("click", () => openSource(state, g, li));
    return { li, lines, day, title, number, g, said: [] };
  }

  //: A cited note's pictures (INBOX 502), beside its line.
  function addThumbs(state, key, row, pictureAlts) {
    const entry = state.snapshots.get(key);
    const pictures = entry && !Kit.isItemRow(row.g) ? Kit.notePictures(entry) : [];
    const n = row.number;
    if (!pictures.length) return;
    ensureModule("replyKit");
    row.li.append(Kit.groundingThumbs(pictures, n, pictureAlts));
  }

  //: A source pressed opens the note at the line, read beside the answer (L-general-4801: the Notes list lost the
  //: place in a chat); a document, recording or board opens as itself.
  function openSource(state, g, li) {
    if (Kit.isItemRow(g) || g.kind === "board" || g.kind === "map") return void Kit.openRecordItem({ kind: g.kind, id: g.note_id, kind_source: g.kind_source, title: g.title, line: g.line });
    //: Opening a source after asking teaches the search, as it did from the chips this list replaced.
    if (state.question) {
      apiJson("/learned/corrections", { method: "POST", silent: true, body: JSON.stringify({ kind: "open_after_ask", subject: { question: state.question, entry_id: g.note_id } }) }).catch(() => {});
    }
    const lit = li.querySelector(".answer-source-line.is-lit") || li.querySelector(".answer-source-line");
    //: The words without the quote marks, so they are found in the note.
    openBeside("note", g.note_id, lit?.classList.contains("answer-source-why") ? "" : (lit?.textContent || "").slice(1, -1));
  }

  //: The note as it is now; null where it is in the bin or gone.
  function currentSource(g) {
    if (["document", "diagram", "code"].includes(g.kind)) return apiJson(`/documents/${g.note_id}`, { silent: true }).catch(() => null);
    if (Kit.isItemRow(g)) return Promise.resolve(undefined);
    return fullEntry(g.note_id).catch(() => null);
  }

  //: What one row shows for one sentence: the line, or in its place why there is none. A private note with the
  //: vault shut lends no word, the saved copy included; a line the note no longer holds is never shown.
  function quoteFor(g, said, was, now) {
    if (now === null) return { why: "This note is in the bin or gone." };
    if (now?.is_private && /^Private note: unlock|^This private note couldn/.test(now.content || "")) return { why: "Private note. Unlock to see the line." };
    const before = was ?? now?.content ?? "";
    const line = g.source ? { text: g.source } : citedLine(before, said, g.start, g.end);
    if (!line) return { why: "No single line of this note says it." };
    const fold = (text) => String(text).replace(/\s+/g, " ").toLowerCase();
    if (now && !fold(now.content).includes(fold(line.text))) return { why: "Edited since this answer. Open the note to check." };
    return { line: plainText(line.text) };
  }

  async function fillRow(state, row, key) {
    const now = await currentSource(row.g);
    if (states.get(state.scope) !== state) return;
    const was = state.snapshots.get(key);
    //: A clipped list row holds its first characters, not the note.
    const before = was?.content_truncated ? undefined : was?.content;
    row.content = now?.content ?? before;
    if (now?.created_at && !row.day.textContent) row.day.textContent = sourceDay(now.created_at);
    const shown = new Map();
    state.sentences.forEach((sentence, sid) => {
      const g = sentence.rows.find((r) => Kit.citeKey(r.kind, r.note_id) === key);
      if (!g) return;
      const quote = quoteFor(g, sentence.text, before, now);
      const text = quote.line || quote.why;
      if (!shown.has(text)) shown.set(text, { ...quote, text, sids: [] });
      shown.get(text).sids.push(sid);
    });
    //: A source no sentence on the page was matched to still says its line, from the row that cited it.
    if (!shown.size) {
      const quote = quoteFor(row.g, row.g.sentence, before, now);
      shown.set("", { ...quote, text: quote.line || quote.why, sids: [] });
    }
    row.said = [...shown.values()];
    row.lines.replaceChildren(...row.said.map((quote) => {
      const line = sourceNode("span", quote.why ? "answer-source-line answer-source-why" : "answer-source-line", quote.why ? quote.why : `“${quote.text}”`);
      quote.el = line;
      return line;
    }));
    if (state.lit !== null) light(state, state.lit);
    layoutSources(state);
  }

  //: **Is this line right?** (I7): the one verdict pair a cited line's peek sends, under the lit source and
  //: outside its button. A note's passage only; the pair's own builder is askCompose's.
  function askVerdict(row, g, said) {
    ensureModule("askCompose").then(() => {
      if (!row.li.classList.contains("is-lit") || row.li.querySelector(".citation-peek-verdicts")) return;
      const pair = citationVerdictRow({ ...g, noteId: g.note_id, line: plainText(said) }, row.content);
      if (pair) row.li.append(pair);
      relayout();
    }).catch(() => {});
  }

  //: The sentence's words, marked inside a quoted line.
  function markWords(holder, text, sentence) {
    const want = sourceTerms(sentence);
    const parts = `“${text}”`.split(/([\p{L}\p{N}]+)/u);
    holder.replaceChildren(...parts.map((part) => (want.has(part.toLowerCase()) ? sourceNode("mark", "", part) : part)));
  }

  function drawList(state, sentences, numberFor) {
    const section = sourceNode("section", "answer-sources");
    section.setAttribute("aria-label", "Sources of this answer");
    const list = sourceNode("ol", "answer-source-list");
    state.foot = sourceNode("p", "answer-sources-foot");
    //: Read by `aria-describedby`, never drawn.
    state.none = sourceNode("p", "", "No note says this.");
    state.none.hidden = true;
    state.none.id = `answer-source-none-${++drawn}`;
    const keys = [...new Set(sentences.map((g) => Kit.citeKey(g.kind, g.note_id)))].sort((a, b) => (numberFor.get(a) || 0) - (numberFor.get(b) || 0));
    for (const key of keys) {
      const g = sentences.find((row) => Kit.citeKey(row.kind, row.note_id) === key);
      const row = sourceRow(state, key, g, numberFor.get(key) || 0);
      state.rows.set(key, row);
      list.append(row.li);
    }
    section.append(list, state.foot, state.none);
    for (const name of ["pointerover", "focusin"]) section.addEventListener(name, (event) => soften(state, event.target.closest(".answer-source")?.dataset.cite));
    for (const name of ["pointerout", "focusout"]) section.addEventListener(name, () => soften(state, null));
    section.addEventListener("keydown", (event) => event.key === "Escape" && letGo(state, event));
    state.section = section;
  }

  //: The sentences that used the source under the pointer or the focus.
  function soften(state, key) {
    for (const sentence of state.sentences) {
      const on = Boolean(key) && sentence.rows.some((g) => Kit.citeKey(g.kind, g.note_id) === key);
      for (const el of sentence.els) el.classList.toggle("is-used", on);
    }
  }

  function sayFoot(state, support) {
    const counts = sourcesCounts(support);
    const nouns = [...state.rows.values()].every((row) => !Kit.isItemRow(row.g)) ? "note" : "source";
    //: An answer no model wrote counts only what it quotes; its joining words are the app's own.
    const quoted = support?.by_model === false && state.unmarked > 0;
    state.foot.textContent = counts ? sourcesFootLine({ ...counts, sources: state.rows.size, noun: nouns, quoted }) : "";
  }

  // --- beside, under, and lit ---------------------------------------------------------------------------------

  const SOURCES_WIDE = "(min-width: 1100px)";
  //: The narrowest a thread can be and still hold the answer and its sources side by side.
  const SOURCES_ROOM = 680;
  const roomBeside = (scope) => window.matchMedia(SOURCES_WIDE).matches && (!scope.matches(".msg") || scope.parentElement?.clientWidth >= SOURCES_ROOM);

  //: Beside: Ask keeps it at the head of the records column, Chat in a column of the answer's own box. No answer
  //: element moves (an iframe would reload). Under: after the answer's own holder.
  function layoutSources(state) {
    const { section, scope, target } = state;
    //: A dropped answer (another drawn over it, the switch off) is not put back by a late note fetch.
    if (!section || !scope.isConnected || states.get(scope) !== state) return;
    const beside = roomBeside(scope);
    const chat = scope.matches(".msg");
    const column = !chat && beside ? document.querySelector("#chat-results > .chat-half:not(.answer-half)") : null;
    if (column) {
      if (column.firstElementChild !== section) column.prepend(section);
    } else if (target.nextElementSibling !== section) target.after(section);
    section.classList.toggle("is-beside", beside);
    scope.classList.toggle("has-beside-sources", chat && beside);
    if (!chat) return;
    const top = scope.getElementsByClassName("bubble-answer")[0]?.closest(".msg > *")?.offsetTop || 0;
    section.style.top = beside ? `${top}px` : "";
    //: The column is out of the flow, so the box is held tall enough for it.
    scope.style.minHeight = beside ? `${top + section.offsetHeight + 16}px` : "";
  }

  function unlight(state) {
    for (const sentence of state.sentences) {
      for (const el of sentence.els) el.classList.remove("is-lit");
      sentence.els[0]?.setAttribute("aria-expanded", "false");
    }
    for (const row of state.rows.values()) {
      row.li.classList.remove("is-lit");
      row.li.querySelector(".citation-peek-verdicts")?.remove();
      for (const quote of row.said) {
        quote.el.classList.remove("is-lit");
        if (quote.line) quote.el.textContent = `“${quote.text}”`;
      }
    }
    for (const line of state.scope.querySelectorAll(".answer-inline-source")) line.remove();
  }

  function light(state, sid) {
    unlight(state);
    state.lit = sid;
    const sentence = state.sentences[sid];
    if (!sentence?.els.length) return;
    for (const el of sentence.els) el.classList.add("is-lit");
    sentence.els[0].setAttribute("aria-expanded", "true");
    const quotes = [];
    for (const g of sentence.rows) {
      const row = state.rows.get(Kit.citeKey(g.kind, g.note_id));
      if (!row) continue;
      row.li.classList.add("is-lit");
      const quote = row.said.find((one) => one.sids.includes(sid));
      if (!quote) continue;
      quote.el.classList.add("is-lit");
      if (quote.line) markWords(quote.el, quote.text, sentence.text);
      if (quote.line && !Kit.isItemRow(g)) askVerdict(row, g, sentence.text);
      quotes.push({ row, quote });
    }
    if (state.section.classList.contains("is-beside") && sentence.rows.length) {
      quotes[0]?.row.li.scrollIntoView({ block: "nearest" });
    } else {
      inlineSource(state, sentence, quotes);
    }
  }

  //: The source line in place, right under the sentence (narrow, or a sentence no note backs).
  function inlineSource(state, sentence, quotes) {
    const holder = sourceNode("span", "answer-inline-source");
    if (!sentence.rows.length) holder.append(sourceNode("span", "answer-source-why", "No note says this."));
    for (const { row, quote } of quotes) {
      const open = sourceNode("button", "answer-source-open");
      open.type = "button";
      const line = sourceNode("span", quote.why ? "answer-source-line answer-source-why" : "answer-source-line is-lit", quote.text);
      if (quote.line) markWords(line, quote.text, sentence.text);
      open.append(sourceNode("span", "answer-source-number", String(row.number)), sourceNode("span", "answer-source-title", row.title), line);
      open.addEventListener("click", () => openSource(state, row.g, row.li));
      holder.append(open);
    }
    //: After the sentence's own mark and closing punctuation, never between.
    let after = sentence.els.at(-1);
    while (after.nextSibling && (after.nextSibling.nodeType === 3 ? after.nextSibling.data.length < 3 : after.nextSibling.matches(".answer-citation"))) after = after.nextSibling;
    after.after(holder);
  }

  function letGo(state, event) {
    if (state.lit === null) return;
    event.preventDefault();
    event.stopPropagation();
    const at = state.sentences[state.lit]?.els[0];
    state.lit = null;
    unlight(state);
    if (!state.section.contains(document.activeElement)) at?.focus({ preventScroll: true });
  }

  function press(state, sid) {
    const sentence = state.sentences[sid];
    if (state.lit === sid) {
      state.lit = null;
      return unlight(state);
    }
    light(state, sid);
    const said = sentence.rows.length
      ? [...state.rows.values()].filter((row) => row.li.classList.contains("is-lit")).map((row) => `Source ${row.number}, ${row.title}: ${row.said.find((q) => q.sids.includes(sid))?.text || ""}`).join(" ")
      : "No note says this.";
    announce(said);
  }

  //: Arrows move between the sentences, carrying the one Tab stop with them.
  function step(state, sid, key) {
    const open = state.sentences.map((sentence, i) => (sentence.els.length ? i : -1)).filter((i) => i >= 0);
    const at = open.indexOf(sid);
    const to = { ArrowDown: at + 1, ArrowRight: at + 1, ArrowUp: at - 1, ArrowLeft: at - 1, Home: 0, End: open.length - 1 }[key];
    const next = state.sentences[open[Math.max(0, Math.min(open.length - 1, to))]]?.els[0];
    if (!next) return;
    for (const sentence of state.sentences) if (sentence.els[0]) sentence.els[0].tabIndex = -1;
    next.tabIndex = 0;
    next.focus();
  }

  const sentenceAt = (event) => {
    if (event.target.closest("a, button, input, label, summary, .answer-citation")) return null;
    return event.target.closest(".answer-sentence");
  };

  //: Heard once per answer box, whichever answer it holds now.
  function listen(scope) {
    scope.addEventListener("click", (event) => {
      const state = states.get(scope);
      const span = state && sentenceAt(event);
      //: Words being selected are not a press.
      if (!span || !window.getSelection().isCollapsed) return;
      press(state, Number(span.dataset.sentence));
      state.sentences[Number(span.dataset.sentence)].els[0].focus({ preventScroll: true });
    });
    scope.addEventListener("keydown", (event) => {
      const state = states.get(scope);
      if (!state) return;
      if (event.key === "Escape") return letGo(state, event);
      const span = event.target.closest(".answer-sentence");
      if (!span || span !== event.target) return;
      const sid = Number(span.dataset.sentence);
      if (event.key === "Enter" || event.key === " ") press(state, sid);
      else if (/^(Arrow(Up|Down|Left|Right)|Home|End)$/.test(event.key)) step(state, sid, event.key);
      else return;
      event.preventDefault();
    });
  }

  // --- in and out ---------------------------------------------------------------------------------------------

  const sourcesScope = (target) => target.closest(".msg") || target.closest(".answer-half") || target.parentElement;

  function dropSources(scope) {
    const state = states.get(scope);
    if (!state) return;
    for (const target of state.answers()) unwrapSentences(target);
    state.section.remove();
    scope.classList.remove("has-beside-sources");
    scope.style.minHeight = "";
    states.delete(scope);
  }

  //: `renderAnswerGrounding`'s own drawing: the list, the sentences made pressable, the foot line.
  function drawAnswerSources(target, { sentences, rawResults, answerEl, support, numberFor, question, pictureAlts, showPictures }) {
    const scope = sourcesScope(target);
    if (!scope) return;
    dropSources(scope);
    if (!scope.answerSourcesHeard) listen(scope);
    scope.answerSourcesHeard = true;
    for (const gone of states.keys()) if (!gone.isConnected) states.delete(gone);
    if (!sentences.length && !(support?.unsupported || []).some(claimsSomething)) return void scope.classList.remove("has-beside-sources");
    const fixed = answerEl && !answerEl.nodeType ? [...answerEl] : answerEl ? [answerEl] : [];
    const state = {
      scope, target, question, support, rows: new Map(), sentences: [], lit: null, unmarked: 0,
      //: A finished stream re-renders each step of a Chat answer, so its blocks are looked up again.
      answers: () => (scope.matches(".msg") ? [...scope.getElementsByClassName("bubble-answer")] : fixed),
      keyed: sentences.map((g) => ({ g, key: Kit.citationKey(g.sentence) })),
      unbacked: (support?.unsupported || []).map((text) => Kit.citationKey(text)),
      snapshots: new Map((rawResults || []).map((entry) => [Kit.citeKey(entry.kind, entry.id), entry])),
    };
    states.set(scope, state);
    drawList(state, sentences, numberFor);
    //: The items grid beside the answer already draws a note's pictures (`showPictures` false).
    if (showPictures) for (const [key, row] of state.rows) addThumbs(state, key, row, pictureAlts);
    state.section.classList.toggle("hidden", evidenceChecksKnown === false);
    wrapSentences(state);
    sayFoot(state, support);
    layoutSources(state);
    for (const [key, row] of state.rows) fillRow(state, row, key);
    //: Settings, What the notebook learned, Evidence checks (WORLD_CLASS I6): off, no sources column.
    drawAnswerSources.checks().then((on) => {
      if (on || states.get(scope) !== state) return;
      dropSources(scope);
      //: With no sources column the partial notice is the one place the count is said.
      if (!support?.digest) Kit.renderAnswerSupport(answerEl, support);
      //: And the sources fold, built while the notes were still to be listed here, takes them back.
      for (const fold of scope.querySelectorAll(".chat-sources")) {
        const whole = fold.again?.();
        if (whole) fold.replaceWith(whole);
      }
    });
  }

  //: `addInlineCitations` rewrites the marks: the spans come off first, so it reads plain text.
  drawAnswerSources.unwrap = (targets) => {
    for (const scope of states.keys()) for (const target of targets) if (scope.contains(target)) unwrapSentences(target);
  };
  //: Room changes when the person does something (the window, a side panel, a key that opens one), so it is
  //: looked at then, once, and never watched.
  let laying = 0;
  const relayout = () => {
    if (!states.size || laying) return;
    laying = setTimeout(() => {
      laying = 0;
      states.forEach(layoutSources);
    }, 320);
  };
  onViewportResize({ write: relayout }); // the one resize phase (prefs.js)
  for (const name of ["click", "keyup"]) document.addEventListener(name, relayout);
  //: After a final render threw the sentences away (`addInlineCitations` calls this).
  drawAnswerSources.rewrap = (targets) => {
    for (const [scope, state] of states) {
      if (!targets.some((target) => scope.contains(target))) continue;
      wrapSentences(state);
      sayFoot(state, state.support);
      for (const [key, row] of state.rows) fillRow(state, row, key);
      layoutSources(state);
    }
  };
  //: The column's width is taken when the notes are found, before a word is written, so nothing being read moves.
  drawAnswerSources.reserve = (scope) => scope.classList.toggle("has-beside-sources", evidenceChecksKnown !== false && roomBeside(scope));
  drawAnswerSources.settle = (scope) => {
    if (!states.has(scope)) scope.classList.remove("has-beside-sources");
  };
  drawAnswerSources.clear = (within) => {
    for (const scope of [...states.keys()]) if (within.contains(scope)) dropSources(scope);
  };
  //: The notes the list shows, so the sources fold below does not show them twice.
  drawAnswerSources.cited = (rows) => new Set(evidenceChecksKnown === false ? [] : (rows || []).map((g) => Kit.citeKey(g.kind, g.note_id)));
  drawAnswerSources.pure = { citedLine, claimsSomething, sourceSentences, sourcesCounts, sourcesFootLine, quoteFor };

  lazyScript("/css/answer-sources-lazy.css");
  Kit.answerSources = drawAnswerSources;
})();
