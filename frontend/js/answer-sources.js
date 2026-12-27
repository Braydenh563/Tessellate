// answer-sources.js: an answer that can be checked, with its sources beside it (L-chat-8500). The words a
// sentence came from stand next to it: a list of the cited notes, each with its title, day and quoted line, beside
// the answer where there is room and under it where there is not; a sentence pressed lights its source. The one
// renderer for Chat and Ask (`renderAnswerGrounding` calls it). Shares the AnswerKit object with answer-kit.js.
(() => {
  const Kit = window.AnswerKit;
  const states = new Map(); // scope element -> what its answer drew
  const foundFor = new WeakMap(); // an answer's cited rows -> the notes found for its other sentences
  let drawn = 0;

  // --- which line a sentence came from, from the words alone ---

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
      //: Quote, heading, table and list marks come off; a task's box is read by the page's one reader of it.
      const marks = /^\s*(?:#{1,6}\s+|>\s*|\|\s*)*/.exec(raw)[0].length;
      const task = mdList.task(raw.slice(marks));
      const lead = task ? raw.trimEnd().length - task[2].length : marks + /^(?:(?:[-*+]|\d+[.)])\s+)?/.exec(raw.slice(marks))[0].length;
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
    const [from, to] = [start, end].map((place) => (Number.isInteger(place) ? textPlace(String(content || ""), place) : null));
    const near = from !== null && to !== null ? units.filter((u) => u.start < to && u.end > from) : [];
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

  //: A greeting, a lead-in, a question, a bracketed aside and the app's own remark about the notes claim nothing, so
  //: they are not counted or said to lack a source: "1 of 2 sentences" stood under an answer of one.
  const APP_REMARK = /^(?:there is nothing in (?:these|your) notes about|you were talking about|did you mean)\b/i;
  function claimsSomething(sentence) {
    const text = String(sentence || "").trim();
    if (/[?？]["'”’)\]*_]*$/.test(text) || /[:：][*_]*$/.test(text) || /^\([^()]*\)[.]?$/.test(text) || APP_REMARK.test(text)) return false;
    const greeting = /^(?:hi|hello|hey|good (?:morning|afternoon|evening)|sure|of course|certainly|absolutely|here(?:'|’)?s|here (?:is|are)|thanks|thank you|you(?:'|’)?re welcome|happy to help|no problem)\b/i;
    return !(greeting.test(text) && text.split(/\s+/).length <= 9);
  }

  //: The line at the foot: how much of the answer came from the notes. "" where the answer used none (the app
  //: says that once, in its own notice) or nothing was counted.
  function sourcesFootLine({ total, missing, sources, noun = "note", linked = false }) {
    if (!sources) return "";
    if (missing > 0) return `${missing} of ${total} sentences ${missing === 1 ? "has" : "have"} no source in your notes.`;
    //: A sentence that links the thing itself has no row, so a count of sources would not be the rows listed.
    if (linked) return "Every sentence has a source.";
    return `Every sentence came from ${sources === 1 ? `this ${noun}` : `these ${sources} ${noun}s`}.`;
  }

  // --- a sentence the server cited nothing for ---

  const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const MONTH = "(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\\.?";
  const DATES = new RegExp(`\\b(\\d{4})-(\\d\\d)-(\\d\\d)\\b|\\b${MONTH} (\\d{1,2})(?:st|nd|rd|th)?\\b(?:,? (\\d{4}))?|\\b(\\d{1,2})(?:st|nd|rd|th)? ${MONTH}(?![a-z])(?:,? (\\d{4}))?`, "g");
  const datesIn = (text) => [...String(text).matchAll(DATES)].map((m) => {
    if (m[1]) return { y: +m[1], m: +m[2], d: +m[3] };
    const month = MONTHS.indexOf((m[4] || m[8]).slice(0, 3).toLowerCase()) + 1;
    return { y: Number(m[6] || m[9]) || null, m: month, d: +(m[5] || m[7]) };
  });
  const sameDay = (a, b) => a.m === b.m && a.d === b.d && (!a.y || !b.y || a.y === b.y);
  //: The words an answer says a note in, which the note's own line has no reason to hold.
  const SOURCE_FRAME = new Set("earlier later also noted wrote saved said mentioned recorded added note notes entry you your".split(" "));
  const denies = (text) => /\b(?:not|no|never|without)\b|n['’]t\b/i.test(text);

  //: How much of the sentence one line says: nearly all its own words, every figure, and no "not" of difference.
  function lineSupport(want, sentence, line) {
    const have = sourceTerms(line);
    const shared = [...want].filter((word) => have.has(word));
    const figures = [...want].every((word) => !/\p{N}/u.test(word) || have.has(word));
    const ratio = shared.length / want.size;
    return shared.length >= 2 && ratio >= 0.8 && figures && denies(sentence) === denies(line) ? ratio : 0;
  }

  //: One note's best line for the sentence, where its dates agree with the note's day or are written in the line.
  function noteSupport(note, want, sentence, dates) {
    const made = note.created ? new Date(note.created) : null;
    const day = made && { y: made.getFullYear(), m: made.getMonth() + 1, d: made.getDate() };
    let best = null;
    for (const unit of sourceUnits(note.content)) {
      const written = datesIn(unit.text);
      if (!dates.every((date) => (day && sameDay(date, day)) || written.some((other) => sameDay(date, other)))) continue;
      const score = lineSupport(want, sentence, unit.text);
      if (score && (!best || score > best.score)) best = { key: note.key, unit, score, said: `${day?.y} ${day?.m} ${day?.d} ${unit.text.toLowerCase()}` };
    }
    return best;
  }

  //: **Never guessed**: two notes that fit alike are not chosen between, and a locked private note lends nothing.
  function supportedLine(pool, sentence) {
    const dates = datesIn(sentence);
    const want = new Set([...sourceTerms(String(sentence).replace(DATES, " "))].filter((word) => !SOURCE_FRAME.has(word)));
    if (want.size < 2) return null;
    const hits = pool.filter((note) => !note.private).map((note) => noteSupport(note, want, sentence, dates)).filter(Boolean);
    const top = Math.max(0, ...hits.map((hit) => hit.score));
    const winners = hits.filter((hit) => hit.score === top);
    //: The same words written the same day (a note saved twice) are one line, not a choice.
    return new Set(winners.map((hit) => hit.said)).size === 1 ? winners[0] : null;
  }

  // --- the sentences of the drawn answer ---

  const SENTENCE_BLOCKS = "p, li, td, th, blockquote, dd, h1, h2, h3, h4, h5, h6";
  //: The cards under an answer are not its sentences: their heads and boxes were counted, and one "had no source".
  const SENTENCE_SKIPS = "pre, .answer-citation, .typing-dots, .typing-label, .answer-figure, .code-bar, .answer-inline-source, .reply-panel";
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
      return { block, nodes, text };
    });
  }

  function unwrapSentences(target) {
    for (const span of target.querySelectorAll(".answer-sentence")) span.replaceWith(...span.childNodes);
    for (const line of target.querySelectorAll(".answer-inline-source")) line.remove();
    target.normalize();
  }

  //: The same sentence on both sides, compared as the marks are (letters and figures only).
  //: A link to something of the app's own is that sentence's source.
  const APP_LINK = 'a[href^="#/"]';

  const sameSentence = (a, b) => a === b || (b.length >= 12 && a.includes(b)) || (a.length >= 12 && b.includes(a));

  //: The rows behind a sentence on the page: the server's, else the one line among the answer's notes that says
  //: it. Null is a sentence that claims nothing, or one not yet looked up (the notes are still on their way).
  function sentenceSaid(state, text, block) {
    const key = Kit.citationKey(text);
    if (!key) return null;
    const rows = state.keyed.filter((row) => sameSentence(key, row.key)).map((row) => row.g);
    const unique = [...new Map(rows.map((g) => [Kit.citeKey(g.kind, g.note_id), g])).values()];
    if (unique.length) return { rows: unique, text };
    //: A heading claims nothing of its own, and one word in a table cell is a label.
    if (block.matches("h1, h2, h3, h4, h5, h6, th") || !claimsSomething(text) || sourceTerms(text).size < (block.matches("td") ? 2 : 1)) return null;
    //: What a model wrote and the server judged unsupported is not argued with.
    if (state.support?.by_model !== false && state.unbacked.some((other) => sameSentence(key, other))) return { rows: [], text };
    return state.pool ? { rows: foundRows(state, text), text } : null;
  }

  function foundRows(state, sentence) {
    const hit = supportedLine(state.pool, sentence);
    if (!hit) return [];
    const note = state.snapshots.get(hit.key);
    return [{ kind: note.kind, note_id: note.id, sentence, source: hit.unit.text, start: hit.unit.start, end: hit.unit.end, found: true }];
  }

  const appLink = (nodes, from, to) => nodes
    .filter(({ node, at }) => at < to && at + node.data.length > from)
    .map(({ node }) => node.parentElement.closest(APP_LINK))
    .find(Boolean);

  function wrapSentences(state) {
    state.sentences = [];
    state.links = [];
    for (const target of state.answers()) {
      unwrapSentences(target);
      for (const { block, nodes, text } of sentenceBlocks(target)) {
        const found = [];
        for (const [from, to] of sourceSentences(text)) {
          const link = appLink(nodes, from, to);
          if (link) state.links.push(link.getAttribute("href"));
          else {
            const said = sentenceSaid(state, text.slice(from, to), block);
            if (said) found.push({ from, to, said });
          }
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

  //: A sentence matched by its words wears its row's number as a cited one does, after its last word.
  function markFound(state) {
    for (const target of state.answers()) for (const old of target.querySelectorAll(".answer-citation.is-found")) old.remove();
    const byId = new Map([...state.snapshots.values()].filter((entry) => !Kit.isItemRow(entry)).map((entry) => [entry.id, entry]));
    for (const { els, rows } of state.sentences) {
      if (!els.length || !rows.every((g) => g.found)) continue;
      const marks = rows.map((g) => Object.assign(Kit.citationMarker(g, byId, state.numberFor), { className: "answer-citation is-found" }));
      els.at(-1).after(...marks);
    }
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
    const name = sourceNode("span", "answer-source-title", title);
    open.append(sourceNode("span", "answer-source-number", String(number)), name, day);
    const lines = sourceNode("span", "answer-source-lines");
    li.append(open);
    open.append(lines);
    open.addEventListener("click", () => openSource(state, g, li));
    return { li, lines, name, day, title, number, g, said: [] };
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
      tellQuietly("/learned/corrections", { kind: "open_after_ask", subject: { question: state.question, entry_id: g.note_id } }).catch(() => {});
    }
    const lit = li.querySelector(".answer-source-line.is-lit") || li.querySelector(".answer-source-line");
    //: The words without the quote marks, so they are found in the note.
    openBeside("note", g.note_id, lit?.classList.contains("answer-source-why") ? "" : (lit?.textContent || "").slice(1, -1));
  }

  const isBoard = (g) => g.kind === "board" || g.kind === "map";

  //: A board's words are its objects', not its own entry's: laid out as the server read them for the answer
  //: (`chat_attach._outline_into`, `chat_pool._board_rows`), so its places and lines are found in it.
  function boardOutline(tree) {
    const lines = [];
    const walk = (nodes, indent) => nodes.forEach((node) => {
      const mark = node.kind === "topic" || node.kind === "text" ? "" : ` [${node.kind}]`;
      lines.push(`${indent}- ${node.text || "(untitled)"}${mark}`);
      walk(node.children || [], `${indent}  `);
    });
    walk(tree.roots || [], "");
    return lines.length ? `# ${tree.title}\n\n${lines.join("\n")}` : tree.title;
  }

  async function boardNow(g) {
    const note = await fullEntry(g.note_id).catch(() => null);
    if (!note || locked(note)) return note;
    const tree = await apiJson(`/whiteboard/boards/${g.note_id}/tree`, { silent: true }).catch(() => null);
    return tree ? { ...note, content: boardOutline(tree) } : note;
  }

  //: The note as it is now; null where it is in the bin or gone.
  function currentSource(g) {
    if (isBoard(g)) return boardNow(g);
    if (["document", "diagram", "code"].includes(g.kind)) return apiJson(`/documents/${g.note_id}`, { silent: true }).catch(() => null);
    if (Kit.isItemRow(g)) return Promise.resolve(undefined);
    return fullEntry(g.note_id).catch(() => null);
  }

  //: A private note with the vault shut: the server answers with its placeholder, never its words.
  const locked = (note) => Boolean(note?.is_private) && /^Private note: unlock|^This private note couldn/.test(note.content || "");

  //: The name over the line is the note's as it is now: a saved chat's copy of it must not outlast a lock.
  function nameRow(row, now) {
    if (now === undefined || !now) return;
    if (locked(now)) {
      row.title = "Private note";
      row.li.querySelector(".answer-grounding-thumbs")?.remove();
    } else row.title = noteNamePlain(now.content, 60) || row.title;
    row.name.textContent = row.title;
  }

  //: What one row shows for one sentence: the line, or in its place why there is none. A private note with the
  //: vault shut lends no word, the saved copy included; a line the note no longer holds is never shown.
  function quoteFor(g, said, was, now) {
    if (now === null) return { why: "This note is in the bin or gone." };
    if (locked(now)) return { why: "Private note. Unlock to see the line." };
    const before = was ?? now?.content ?? "";
    const line = g.source ? { text: g.source } : citedLine(before, said, g.start, g.end);
    if (!line) return { why: "No single line of this note says it." };
    //: Marks are not words: the server's line has some of them off, the note has them all.
    const fold = (text) => String(text).replace(/!?\[([^[\]]*)\]\([^()\s]*\)/g, "$1").replace(/\[\[(?:[^\]|]*\|)?([^\]]*)\]\]/g, "$1")
      .replace(/[*_`~]+/g, "").replace(/\s+/g, " ").toLowerCase();
    if (now && !fold(now.content).includes(fold(line.text))) return { why: "Edited since this answer. Open the note to check." };
    return { line: plainText(line.text) };
  }

  async function fillRow(state, row, key) {
    const now = await currentSource(row.g);
    if (states.get(state.scope) !== state) return;
    //: A board's entry holds none of its words, so what was snapshotted is not its text.
    const was = isBoard(row.g) ? undefined : state.snapshots.get(key);
    //: A clipped list row holds its first characters, not the note.
    const before = was?.content_truncated ? undefined : was?.content;
    row.content = now?.content ?? before;
    //: Documents and items keep the name their row came with; a note is renamed from what it says today.
    if (!row.g.title && !Kit.isItemRow(row.g)) nameRow(row, now);
    else if (locked(now)) nameRow(row, now);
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

  //: Under the answer (a phone, a narrow pane) the first sources stand and the rest wait behind one row: ten of
  //: them made an answer 2,000 pixels tall. One more than the rest shown is drawn, never folded behind a row as tall.
  const SOURCES_FIRST = 2;

  function moreSources(state) {
    state.more = sourceNode("button", "ghost small disclosure-row answer-sources-more");
    state.more.type = "button";
    state.more.addEventListener("click", () => {
      state.unfolded = !state.unfolded;
      foldSources(state);
    });
    return state.more;
  }

  function foldSources(state) {
    const rows = [...state.list.children];
    const rest = rows.length - SOURCES_FIRST;
    const folds = rest > 1 && !state.section.classList.contains("is-beside");
    rows.forEach((li, i) => (li.hidden = folds && !state.unfolded && i >= SOURCES_FIRST));
    state.more.hidden = !folds;
    state.more.setAttribute("aria-expanded", String(Boolean(state.unfolded)));
    state.more.replaceChildren(sourceNode("i", "ph ph-caret-right"), sourceNode("span", "", state.unfolded ? "Fewer sources" : `${rest} more sources`));
    state.more.firstElementChild.setAttribute("aria-hidden", "true");
  }

  function drawList(state) {
    const section = sourceNode("section", "answer-sources");
    section.setAttribute("aria-label", "Sources of this answer");
    const list = sourceNode("ol", "answer-source-list");
    state.foot = sourceNode("p", "answer-sources-foot");
    //: Read by `aria-describedby`, never drawn.
    state.none = sourceNode("p", "", "No note says this.");
    state.none.hidden = true;
    state.none.id = `answer-source-none-${++drawn}`;
    state.list = list;
    section.append(list, moreSources(state), state.foot, state.none);
    for (const name of ["pointerover", "focusin"]) section.addEventListener(name, (event) => soften(state, event.target.closest(".answer-source")?.dataset.cite));
    for (const name of ["pointerout", "focusout"]) section.addEventListener(name, () => soften(state, null));
    section.addEventListener("keydown", (event) => event.key === "Escape" && letGo(state, event));
    state.section = section;
  }

  //: A row for each note a sentence came from, in the order of the answer's own numbers; one found by its words
  //: and never marked takes the next number.
  function addRows(state, rows) {
    const number = (g) => state.numberFor.get(Kit.citeKey(g.kind, g.note_id)) || Infinity;
    const fresh = [];
    for (const g of [...rows].sort((a, b) => number(a) - number(b))) {
      const key = Kit.citeKey(g.kind, g.note_id);
      if (state.rows.has(key)) continue;
      const next = number(g) < Infinity ? number(g) : Math.max(0, ...state.numberFor.values()) + 1;
      state.numberFor.set(key, next);
      const row = sourceRow(state, key, g, next);
      state.rows.set(key, row);
      state.list.append(row.li);
      fresh.push(key);
    }
    return fresh;
  }

  //: The sentences that used the source under the pointer or the focus.
  function soften(state, key) {
    for (const sentence of state.sentences) {
      const on = Boolean(key) && sentence.rows.some((g) => Kit.citeKey(g.kind, g.note_id) === key);
      for (const el of sentence.els) el.classList.toggle("is-used", on);
    }
  }

  //: Counted on the page: every sentence that claims something is pressable or a link, and has a source or has none.
  function sayFoot(state) {
    const drawnSentences = state.sentences.filter((sentence) => sentence.els.length);
    const sources = state.rows.size;
    const nouns = !state.links.length && [...state.rows.values()].every((row) => !Kit.isItemRow(row.g)) ? "note" : "source";
    //: Until the notes are read, a count would be of a half-looked-up answer.
    state.foot.textContent = state.pool ? sourcesFootLine({ total: drawnSentences.length + state.links.length, missing: drawnSentences.filter((s) => !s.rows.length).length, sources, noun: nouns, linked: state.links.length > 0 }) : "";
  }

  //: The answer's notes as they are now, readable ones only: a saved copy never lends a word.
  async function readPool(state) {
    const notes = [...state.snapshots].filter(([, entry]) => !Kit.isItemRow(entry) && Number.isInteger(entry.id));
    const read = await Promise.all(notes.map(async ([key, entry]) => {
      const now = await currentSource({ kind: entry.kind, note_id: entry.id });
      return { key, content: now?.content, created: now?.created_at, private: !now || locked(now) };
    }));
    return read.filter((note) => !note.private);
  }

  //: Sentences marked, rows for what they came from, the foot; again after a re-render threw the spans away.
  function mark(state) {
    state.lit = null;
    if (state.section.isConnected) unlight(state);
    wrapSentences(state);
    const fresh = addRows(state, state.sentences.flatMap((sentence) => sentence.rows));
    markFound(state);
    sayFoot(state);
    return fresh;
  }

  //: The sources fold lists what the column does not, so it is built again when the column's notes change.
  function refold(scope) {
    for (const fold of scope.querySelectorAll(".chat-sources")) {
      const whole = fold.again?.();
      if (whole) fold.replaceWith(whole);
    }
  }

  //: The notes are in: the sentences the server cited nothing for are looked up in them.
  async function findSources(state) {
    const pool = await readPool(state);
    if (states.get(state.scope) !== state) return;
    state.pool = pool;
    const fresh = mark(state);
    //: An answer no note or link is behind is the app's own notice's to speak of, once.
    if (!state.rows.size && !state.links.length && !state.unbacked.some(claimsSomething)) return dropSources(state.scope);
    for (const [key, row] of state.rows) fillRow(state, row, key);
    layoutSources(state);
    if (!fresh.length) return;
    foundFor.set(state.given, new Set(fresh));
    refold(state.scope);
  }

  // --- beside, under, and lit ---------------------------------------------------------------------------------

  const SOURCES_WIDE = "(min-width: 1100px)";
  //: The narrowest a thread (or Ask's pane) can be and still hold the answer and its sources side by side.
  const SOURCES_ROOM = 680;
  const roomBeside = (scope) => window.matchMedia(SOURCES_WIDE).matches && (scope.matches(".msg") ? scope.parentElement : $("chat-results"))?.clientWidth >= SOURCES_ROOM;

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
    foldSources(state);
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
    const fixed = answerEl && !answerEl.nodeType ? [...answerEl] : answerEl ? [answerEl] : [];
    const state = {
      scope, target, question, support, rows: new Map(), sentences: [], links: [], lit: null, pool: null, numberFor: new Map(numberFor), given: sentences,
      //: A finished stream re-renders each step of a Chat answer, so its blocks are looked up again.
      answers: () => (scope.matches(".msg") ? [...scope.getElementsByClassName("bubble-answer")] : fixed),
      keyed: sentences.map((g) => ({ g, key: Kit.citationKey(g.sentence) })),
      unbacked: (support?.unsupported || []).map((text) => Kit.citationKey(text)),
      snapshots: new Map((rawResults || []).map((entry) => [Kit.citeKey(entry.kind, entry.id), entry])),
    };
    const nothing = !sentences.length && !(support?.unsupported || []).some(claimsSomething) && !(rawResults || []).length;
    if (nothing && !state.answers().some((answer) => answer.querySelector(APP_LINK))) return void scope.classList.remove("has-beside-sources");
    states.set(scope, state);
    drawList(state);
    addRows(state, sentences);
    //: The items grid beside the answer already draws a note's pictures (`showPictures` false).
    if (showPictures) for (const [key, row] of state.rows) addThumbs(state, key, row, pictureAlts);
    state.section.classList.toggle("hidden", evidenceChecksKnown === false);
    mark(state);
    layoutSources(state);
    for (const [key, row] of state.rows) fillRow(state, row, key);
    findSources(state);
    //: Settings, What the notebook learned, Evidence checks (WORLD_CLASS I6): off, no sources column.
    drawAnswerSources.checks().then((on) => {
      if (on || states.get(scope) !== state) return;
      dropSources(scope);
      //: With no sources column the partial notice is the one place the count is said.
      if (!support?.digest) Kit.renderAnswerSupport(answerEl, support);
      //: And the sources fold, built while the notes were still to be listed here, takes them back.
      refold(scope);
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
      mark(state);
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
  drawAnswerSources.cited = (rows) => new Set(evidenceChecksKnown === false ? [] : [...(rows || []).map((g) => Kit.citeKey(g.kind, g.note_id)), ...(foundFor.get(rows) || [])]);
  drawAnswerSources.pure = { boardOutline, citedLine, claimsSomething, sourceSentences, supportedLine, sourcesFootLine, quoteFor };

  lazyScript("/css/answer-sources-lazy.css");
  Kit.answerSources = drawAnswerSources;
})();
