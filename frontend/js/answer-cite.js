// Ask answers, part 2: citations, source chips and the cite-check pass. Shares the AnswerKit object with answer-kit.js.
(() => {
  const Kit = window.AnswerKit;

  function askOpenContext() {
    const out = {};
    //: A document or board in front of the person is what "this" means, the
    //: subject the popup agent already names (`agentOpenSubject`, chat-agent-late.js).
    const subject = agentOpenSubject();
    const key = { document: "open_document_id", map: "open_board_id", board: "open_board_id" }[subject?.kind];
    if (key) {
      out[key] = subject.id;
      if (activeCategory) out.open_category = activeCategory;
      return out;
    }
    const notesShowing = !$("tab-notes")?.classList.contains("hidden");
    const note = appState.get("note") || (notesShowing && activeCategory ? null : lastOpenedEntryId);
    if (note) out.open_note_id = note;
    if (activeCategory) out.open_category = activeCategory;
    return out;
  }

  // A raw search result the user can click to open the note (Wave C).
  //: `facts: true`, not `actions: true`. Reported as INBOX 297, "make sure all
  //: the badges show", and measured rather than guessed: the same note drew
  //: five chips in Browse and two here, because this call passed **no options
  //: at all** and every chip in `entryItem` that is gated on `options.actions`
  //: is gated on the row being one you can act on. Two of the three missing
  //: ones deserve that gate ("Tag with Atlas" starts a model call, and the
  //: "No tags yet" flag opens the edit form in a list that is not on screen);
  //: the third, the reference count, is a plain fact about the note that
  //: happened to be behind the same flag. So a second option, meaning "this
  //: row is read-only, draw the facts anyway", rather than turning the actions
  //: on and getting an edit button in a search result.
  //: In the facts line, before the date (INBOX 510; the date ends the line).
  function placeResultBadge(row, badge) {
    const meta = row.querySelector(":scope > .entry-meta") || row;
    meta.insertBefore(badge, meta.querySelector(":scope > .entry-date"));
  }

  //: **Every kind, not only notes** (the owner, 2026-12-13: "documents and graphs and all items should appear in the
  //: matching records"). A row with a `kind` other than a board's or a map's is not a note: a document, a diagram, a
  //: recording, a file, a picture, a bookmark, a reminder or a goal (`api/chat_items.py`). Its id is its own table's.
  function isItemRow(entry) {
    return !!entry?.kind && !["note", "board", "map"].includes(entry.kind);
  }

  function openRecordItem(entry) {
    return openThing(entry.kind, entry.kind_ref ?? entry.id, { source: entry.kind_source, title: entry.title, snippet: entry.content, line: entry.line });
  }

  //: What the item is, with its kind's glyph (things.js).
  function kindChip(entry) {
    const label = document.createElement("span");
    label.className = "record-cat";
    const words = entry.category || entry.kind;
    setLabel(label, `${thingIcon(entry.kind)} ${words}`);
    return label;
  }

  //: An item's card: its title, the start of its text, its kind and its date, in the note card's classes so
  //: `replyRecordCards` lays it out the same. No match chip: `match_info` is keyed by note id.
  function itemResult(entry) {
    const li = document.createElement("li");
    li.dataset.id = entry.id;
    li.dataset.kind = entry.kind;
    const title = Object.assign(document.createElement("div"), { className: "entry-title", dir: "auto", textContent: entry.title || entry.category });
    //: Plain words: a document's or chat's text showed its `#`, `**` and `[..](..)` (2026-12-24).
    const text = plainText(entry.content || "");
    const body = Object.assign(document.createElement("div"), { className: "entry-content", dir: "auto", textContent: text });
    const meta = document.createElement("div");
    meta.className = "entry-meta";
    const date = Object.assign(document.createElement("span"), { className: "entry-date", textContent: relativeTime(entry.created_at) });
    meta.append(kindChip(entry), date);
    li.append(title, ...(text && text !== title.textContent ? [body] : []), meta);
    if (entry.kind === "reminder" && entry.state) reminderFacts(li, entry, date);
    return li;
  }

  //: **A reminder's one fact is when it is due, and its acts are the list's own** (owner, 2026-12-22: "there was
  //: no card or hyperlink to go to the reminder or do anything"): Done and Tomorrow, each undone from its toast.
  //: The card shows where the reminder stands, wherever it was ticked, undone or moved (reminder-follow.js).
  function reminderFacts(li, entry, date) {
    const actions = Object.assign(document.createElement("div"), { className: "row record-acts" });
    let stands = { done: entry.state === "done", due_at: entry.created_at };
    const draw = () => {
      date.textContent = stands.gone ? "In the bin" : stands.done ? "Done" : `Due ${reminderDueText(stands.due_at)}`;
      const held = actions.contains(document.activeElement);
      if (stands.gone || stands.done) actions.remove();
      else li.append(actions);
      if (held && !actions.isConnected) li.focus();
    };
    actions.append(
      smallButton("ph:check Done", "Mark this reminder done", () => followReminder.done(entry.id)),
      smallButton("ph:arrow-right Tomorrow", `Snooze to tomorrow ${presetDate.says()}`, () =>
        lazyScript("/js/reminder-edit.js").then(() => snoozeReminderTo({ id: entry.id, due_at: stands.due_at, done: false }, presetDate("tomorrow")))),
    );
    //: The card opens on a press; a press on an act is the act's own.
    actions.addEventListener("click", (event) => event.stopPropagation());
    draw();
    lazyScript("/js/reminder-follow.js").then(() => followReminder(entry.id, li, (now) => { stands = now; draw(); }, stands)).catch(() => {});
  }

  function clickableResult(entry) {
    if (isItemRow(entry)) {
      const li = itemResult(entry);
      li.classList.add("clickable-result");
      li.title = `Open this ${String(entry.category || entry.kind).toLowerCase()}`;
      return openable(li, () => openRecordItem(entry));
    }
    const li = entryItem(entry, { facts: true });
    li.classList.add("clickable-result");
    //: **The date in the card's corner** (INBOX 745 (a), the owner: "note dates
    //: arent in the corner like i asked"): measured in Ask's records, 107 px
    //: from the right, after the reason chip. It ends the facts line at the
    //: right edge, as in the Notes list; inline, as boot CSS is at its cap.
    const date = li.querySelector(":scope > .entry-meta > .entry-date");
    if (date) date.style.marginInlineStart = "auto";
    //: A board or a mind map opens as itself (INBOX 744: "clicking it takes me
    //: to the notes page"), through the Library's own opener.
    const open = entry.board_kind ? () => openWhiteboardBoard(entry.id) : () => openBeside("note", entry.id);
    li.title = entry.board_kind ? "Open it" : "Read this note beside the answer";
    return openable(li, open);
  }

  function openable(li, open) {
    li.addEventListener("click", open);
    //: Reachable and openable from the keyboard too (found by the density
    //: pass: a result opened on a click only, like the dashboard rows did).
    li.tabIndex = 0;
    li.addEventListener("keydown", (event) => {
      if (event.target !== li || (event.key !== "Enter" && event.key !== " ")) return;
      event.preventDefault();
      open();
    });
    return li;
  }

  //: **A reminder among a chat answer's sources is this same record card** (L-chat-2426): its due time, Done and
  //: Tomorrow come from `clickableResult`, and it wears its source number as Ask's cards do. `row`: the popup
  //: agent's one-line rows, which stay rows.
  clickableResult.amongSources = function (grid, sources, numbering, row) {
    for (const [index, source] of row ? [] : sources.entries()) {
      const record = source.record;
      if (!record || !record.state) continue;
      const list = Object.assign(document.createElement("ul"), { className: "entry-list records-cards" });
      const li = clickableResult(record);
      li.classList.add("is-numbered");
      li.prepend(Object.assign(document.createElement("span"), { className: "chat-source-index record-index", textContent: String(numbering.indexOf(source) + 1) }));
      list.append(li);
      ensureModule("replyKit").then(() => replyRecordCards(list, [record], {}, false)).catch(() => {});
      grid.children[index].replaceWith(list);
    }
  };

  // Which retrieved note backs which sentence of an answer (ROADMAP item 36,
  // INBOX 81): `ground_answer_sentences` (ai/grounding.py) gives {sentence,
  // note_id} pairs, shown as numbered markers in the prose, chips under it,
  // and the Sources panel. The rules each of these follows:
  //
  // * A marker goes only where a grounded sentence is found whole inside one
  //   text node: a citation on the wrong half of a sentence is worse than
  //   none, and the chips still list every source.
  // * `answerEl` is every prose block of the turn, latest first: a skill run
  //   writes each step into its own `.bubble-answer`, and the run's real
  //   answer is the last, so a sentence in both belongs on the summary.
  // * One numbering for markers, chips and the panel (`citationNumbers`),
  //   taken from the panel's own order (`orderedSources`) rather than
  //   recomputed: two loops that agree today disagree after the next edit.
  //   A note the panel did not list (it caps its rows) still gets a number,
  //   after the listed ones.
  //: **Keyed by kind and id** (`citeKey`): a document's id is another table's,
  //: so note 7 and document 7 cited in one answer took one number between them
  //: (INBOX 1357). A board or a map is an entry, so it keys as a note; a
  //: diagram and a code file are documents; a recording, a file or any other
  //: item in Matching records keys as its own kind.
  function citeKey(kind, id) {
    const key = !kind || kind === "note" || kind === "board" || kind === "map" ? "note" : ["document", "diagram", "code"].includes(kind) ? "document" : kind;
    return `${key}:${id}`;
  }

  function citationNumbers(sentences, orderedSources = null) {
    const numberFor = new Map();
    if (orderedSources?.length) {
      orderedSources.forEach((source, index) => {
        if (source && ["note", "document", "diagram", "code"].includes(source.kind)) numberFor.set(citeKey(source.kind, source.id), index + 1);
      });
      let next = orderedSources.length + 1;
      for (const g of sentences || []) {
        if (!numberFor.has(citeKey(g.kind, g.note_id))) numberFor.set(citeKey(g.kind, g.note_id), next++);
      }
    } else {
      for (const g of sentences || []) {
        if (!numberFor.has(citeKey(g.kind, g.note_id))) numberFor.set(citeKey(g.kind, g.note_id), numberFor.size + 1);
      }
    }
    return numberFor;
  }

  //: **What a sentence is matched on: its letters and digits, nothing else**
  //: (INBOX 318). The grounded sentence is the answer's markdown source and the
  //: page holds what the renderer made of it, and the two differ in exactly the
  //: characters that carry no words: `**` and `*` vanish, a list's `- ` is
  //: drawn as a bullet, a link keeps its text and loses its target, and
  //: emphasis cuts one sentence into three text nodes. Measured with an answer
  //: shaped the way a model writes (a lead-in, a list with bold labels, a
  //: closing sentence with one word in italics): the grounding named every note
  //: and not one marker was placed, because the old search looked for the raw
  //: sentence inside one text node at a time. Compared on letters and digits
  //: across the whole block, the formatting cannot make a sentence unfindable,
  //: and it cannot make one match in the wrong place either: a sentence of a
  //: dozen words is the same run of letters wherever it is drawn.
  const CITATION_WORD_CHAR = /[\p{L}\p{N}]/u;

  //: Where the marker goes once the sentence's last letter is found: after the
  //: punctuation that closes it, and outside any bold or italic the sentence
  //: ended inside, so the digit is not drawn bold because the last word was.
  const CITATION_CLOSING = /[.!?:;,)\]"'”’…。！？）」』】〕]/
  const CITATION_INLINE_TAGS = new Set(["STRONG", "EM", "B", "I", "A", "CODE", "MARK", "S", "DEL", "SPAN"]);
  //: **One mark per run, at its end** (the owner, 2026-09-24: "the amount of
  //: intext referencing like with the 1's is a little excessive"; a four-sentence
  //: paragraph from one guide carried four). Sentences of one paragraph backed by
  //: the same notes are one claim, so one mark where the run ends; it stays where
  //: the set of notes or the paragraph changes, and its hover passage moves to
  //: the run's last mark.
  const CITATION_BLOCK = "p, li, blockquote, td, th, h1, h2, h3, h4, h5, h6, dd";
  const GROUNDING_THUMBS = 3;

  function citationKey(sentence) {
    //: `plainText` first, for the one difference that *is* letters: a link's
    //: target and a wikilink's brackets are not on the page.
    const text = plainText(sentence || "");
    let key = "";
    for (let i = 0; i < text.length; i += 1) {
      if (CITATION_WORD_CHAR.test(text[i])) key += text[i].toLowerCase();
    }
    return key;
  }

  //: The answer's own letters, in order, each with the text node and offset it
  //: sits at. Rebuilt after every marker, because placing one splits a node and
  //: the offsets after the split point move to the new half.
  function citationTextIndex(targets) {
    let text = "";
    const at = [];
    for (const target of targets) {
      const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT, {
        //: A marker's own digit is not answer text, and neither is code: the
        //: backend never grounds a fenced block, so its letters could only
        //: produce a false match.
        acceptNode: (node) =>
          node.parentElement?.closest(".answer-citation, pre, .typing-dots, .typing-label")
            ? NodeFilter.FILTER_REJECT
            : NodeFilter.FILTER_ACCEPT,
      });
      while (walker.nextNode()) {
        const node = walker.currentNode;
        const data = node.data;
        for (let i = 0; i < data.length; i += 1) {
          if (!CITATION_WORD_CHAR.test(data[i])) continue;
          for (const low of data[i].toLowerCase()) {
            text += low;
            at.push([node, i]);
          }
        }
      }
    }
    return { text, at };
  }

  function citationInsertionPoint(node, offset, targets) {
    let end = offset + 1;
    //: A number is one word with its decimals and unit: "75[1]%" (audit a1).
    if (/\d/.test(node.data[offset])) end += /^(?:[.,:]?\d)*(?:%|‰|°[CF]?)?/.exec(node.data.slice(end))[0].length;
    while (end < node.data.length && CITATION_CLOSING.test(node.data[end])) end += 1;
    //: An emoticon ends its sentence with the words (INBOX 1420: "for a bit9 :(").
    end += (/^ ?[:;=]-?[()DPp]+/.exec(node.data.slice(end)) || [""])[0].length;
    if (end < node.data.length) {
      const tail = node.splitText(end);
      return { parent: tail.parentNode, before: tail };
    }
    let anchor = node;
    while (
      !anchor.nextSibling &&
      anchor.parentElement &&
      CITATION_INLINE_TAGS.has(anchor.parentElement.tagName) &&
      !targets.includes(anchor.parentElement)
    ) {
      anchor = anchor.parentElement;
    }
    const next = anchor.nextSibling;
    if (next?.nodeType === Node.TEXT_NODE) {
      let run = 0;
      while (run < next.data.length && CITATION_CLOSING.test(next.data[run])) run += 1;
      if (run) {
        const tail = next.splitText(run);
        return { parent: tail.parentNode, before: tail };
      }
    }
    return { parent: anchor.parentNode, before: anchor.nextSibling };
  }

  function addInlineCitations(answerEl, sentences, rawResults, orderedSources = null) {
    const targets = [
      ...(answerEl && !answerEl.nodeType ? [...answerEl] : answerEl ? [answerEl] : []),
    ];
    if (!targets.length) return;
    Kit.answerSources?.unwrap(targets);
    //: **Idempotent.** The Ask tab now calls this after every live paint as
    //: well as once at the end (INBOX 320), and a paint that happened not to
    //: rebuild the box would otherwise collect a second set of digits.
    for (const target of targets) {
      for (const old of target.querySelectorAll(".answer-citation")) old.remove();
      target.normalize();
    }
    if (!sentences || !sentences.length) return void Kit.answerSources?.rewrap(targets);
    //: Notes only: a document or recording in `rawResults` has its own table's id, and note 1 is not document 1.
    const byId = new Map((rawResults || []).filter((entry) => !isItemRow(entry)).map((entry) => [entry.id, entry]));
    // One number per note, in the order they are first cited, the numbering a
    // reader expects, rather than note ids, which mean nothing to anyone.
    const numberFor = citationNumbers(sentences, orderedSources);
    //: One place per sentence, holding every note it was grounded to: a
    //: sentence about two notes gets both digits side by side, in number order.
    const bySentence = new Map();
    for (const g of sentences) {
      //: `anchor`: the words the mark follows ("On 17 July[1] you bought").
      const key = citationKey(g.anchor || g.sentence);
      //: A dozen letters is about three words; below that a "sentence" is a
      //: fragment that could match anywhere, and the backend never grounds one.
      if (key.length < 12 && !g.anchor) continue;
      if (!bySentence.has(key)) bySentence.set(key, []);
      if (!bySentence.get(key).some((row) => citeKey(row.kind, row.note_id) === citeKey(g.kind, g.note_id))) bySentence.get(key).push(g);
    }
    //: Longest first, and a claimed stretch is never reused by a different
    //: sentence: when one grounded sentence is contained in another, the short
    //: one must find its own occurrence, not the middle of the long one.
    const claimed = [];
    const overlaps = (start, end) => claimed.some(([s, e]) => start < e && end > s);
    const wanted = [...bySentence.entries()].sort((a, b) => b[0].length - a[0].length);
    for (const [key, rows] of wanted) {
      const index = citationTextIndex(targets);
      let start = index.text.indexOf(key);
      while (start !== -1 && overlaps(start, start + key.length)) {
        start = index.text.indexOf(key, start + 1);
      }
      if (start === -1) continue;
      claimed.push([start, start + key.length]);
      const [node, offset] = index.at[start + key.length - 1];
      const { parent, before } = citationInsertionPoint(node, offset, targets);
      rows.sort((a, b) => (numberFor.get(citeKey(a.kind, a.note_id)) || 0) - (numberFor.get(citeKey(b.kind, b.note_id)) || 0));
      for (const g of rows) parent.insertBefore(citationMarker(g, byId, numberFor), before);
    }
    collapseCitationRuns(targets);
    //: A composed answer's quoted sentences take the quote style (`markSaidSentences`,
    //: ask-compose.js, lazy: the boot scripts are at their gzip cap). Citations are
    //: numbered marks only (Q1, D25): the bracketed title link is gone.
    if (sentences.some((g) => g.said)) {
      ensureModule("askCompose").then(() => markSaidSentences(targets, sentences));
    }
    //: The sentences are wrapped again over the fresh marks (answer-sources.js).
    Kit.answerSources?.rewrap(targets);
  }

  function collapseCitationRuns(targets) {
    for (const target of targets) {
      const groups = [];
      for (const marker of target.querySelectorAll(".answer-citation")) {
        const prev = marker.previousSibling;
        const last = groups.at(-1);
        if (last && prev === last.markers[last.markers.length - 1]) {
          last.markers.push(marker);
        } else {
          groups.push({ markers: [marker], block: marker.closest(CITATION_BLOCK) || target });
        }
      }
      for (const group of groups) {
        group.key = group.markers.map((m) => m.dataset.noteId).sort().join(",");
      }
      for (let i = 0; i < groups.length - 1; i += 1) {
        const here = groups[i];
        const next = groups[i + 1];
        if (here.block === next.block && here.key === next.key) {
          for (const marker of here.markers) marker.remove();
        }
      }
    }
  }

  //: What a mark is called aloud (audit 1029 C9): the first line as words, never its list markup.
  function citationName(content, length = 40) {
    const first = stripFrontmatter(content || "").split("\n").map((line) => line.trim()).find(Boolean) || "";
    const text = plainText(first.replace(/^(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s*)?/, ""));
    if (text.length <= length) return text || "(empty note)";
    const cut = text.slice(0, length - 1);
    const word = text[length - 1] === " " ? cut : cut.replace(/\s+\S*$/, "") || cut;
    return `${word.replace(/[\s,;:-]+$/, "")}…`;
  }

  //: Where a cited item's peek reads it (citation-peek.js `kindPeekSource`): a document by its own id, a
  //: picture, file or recording by its Library address, a board or map as the Library opens it; "" for a note
  //: or an item with neither (a board's peek opened the Notes tab, measured 2026-12-13).
  function citedAddress(g) {
    if (["document", "diagram", "code"].includes(g.kind)) return `#/docs/${g.note_id}`;
    if (g.kind === "board" || g.kind === "map") return `#/library/board/${g.note_id}`;
    return ["image", "file", "recording"].includes(g.kind) && g.kind_source ? routeHashFor(g.kind, g.note_id, g.kind_source) : "";
  }

  function citationMarker(g, byId, numberFor) {
    const marker = document.createElement("sup");
    marker.className = "answer-citation";
    //: Which note this digit stands for, on the element itself. The number
    //: was the only thing on screen tying a mark to a source, so nothing
    //: outside this function could check that the mark and the record row
    //: it points at agree (INBOX 299), and `showCitedPassage` already reads
    //: exactly this attribute off a source card.
    marker.dataset.noteId = String(g.note_id);
    //: Where in the note, so a source card opens at the quoted line (CHAT_PLAN 8 row 7).
    if (Number.isInteger(g.start) && Number.isInteger(g.end)) Object.assign(marker.dataset, { start: g.start, end: g.end });
    const link = document.createElement("button");
    link.type = "button";
    link.className = "answer-citation-link";
    //: A document, recording or other item is no row of the notes: its id is its own table's (L-chat-666).
    const item = isItemRow(g);
    const entry = item ? undefined : byId.get(g.note_id);
    const number = numberFor.get(citeKey(g.kind, g.note_id));
    // A note a tool read mid-turn is not in `rawResults`; the backend
    // sends its opening words on the entry itself for exactly this case.
    //: A document has no first line of its own to read: its label is raw markdown (L-chat-662), so say its title.
    const name = item && g.title ? citationName(g.title) : citationName(entry?.content || g.label || "");
    link.textContent = String(number);
    //: No `title`: the peek below is what a hover shows now, and a native
    //: tooltip would draw a second, plainer box over it a moment later.
    link.setAttribute("aria-label", `Source ${number}: ${name}`);
    link.setAttribute("aria-haspopup", "dialog");
    link.setAttribute("aria-expanded", "false");
    //: **A mark previews its note where it is; going there is a second,
    //: deliberate step** (INBOX 80, CHAT_PLAN). A press used to call
    //: `flashEntry`, which leaves the chat for the Notes tab: a reader checking
    //: one claim lost the conversation to do it, and on a phone, where a mark
    //: is the only way to see a source, every check cost a trip. Hover or focus
    //: shows the peek for as long as the pointer or the focus stays; a press
    //: keeps it open, and on touch a press is the only way to open it.
    //: A line made of several sentences of this note (B31) marks them all.
    const own = (g.parts || []).filter((part) => part.note_id === g.note_id);
    const start = own.length ? Math.min(...own.map((part) => part.start)) : g.start;
    const end = own.length ? Math.max(...own.map((part) => part.end)) : g.end;
    const describe = () => ({
      noteId: g.note_id, number, entry, label: g.label, start, end,
      signals: g.signals, verdict: g.verdict, terms: g.terms, line: g.sentence, parts: g.parts,
      //: A document is no row of the notes: its peek reads it by its address (citation-peek.js).
      address: citedAddress(g),
      ...(g.line ? { openAt: () => openRecordItem({ kind: g.kind, id: g.note_id, title: g.title, line: g.line }) } : {}),
      //: An item with no address (a bookmark, a goal) peeks as its own words and opens where Find anything opens it.
      ...(item && !citedAddress(g) ? { what: g.kind, entry: { content: g.sentence || g.label || "" }, title: g.title, open: () => openRecordItem({ kind: g.kind, id: g.note_id, kind_source: g.kind_source, title: g.title }) } : {}),
    });
    link.addEventListener("click", (event) => {
      event.stopPropagation();
      //: The press is what opens the sources (hover only previews).
      for (const card of document.querySelectorAll(`.chat-source-card[data-note-id="${g.note_id}"]`)) {
        card.closest("details")?.setAttribute("open", "");
      }
      openCitationPeek(link, describe(), { pinned: true });
      //: **From the keyboard, the peek is where the keyboard goes next.** The
      //: peek is lifted to `<body>`, so Tab from a mark reaches the next mark
      //: or the page, never the peek: its preview (the way to the note) and
      //: its Open note were unreachable in sequence (the review, 2026-09-27,
      //: `chatkeys.js`). Enter or Space is a click with no pointer (`detail`
      //: 0): the peek is pinned, as by a press, and the focus moves onto its
      //: preview; Escape brings it back to the mark (`closeCitationPeek`).
      if (event.detail === 0) citationPeekState.panel?.querySelector(".citation-peek-preview")?.focus({ preventScroll: true });
    });
    link.addEventListener("mouseenter", () => scheduleCitationPeek(link, describe));
    link.addEventListener("mouseleave", () => scheduleCitationPeekClose());
    link.addEventListener("focus", () => {
      //: Not the focus a closing peek hands back to its mark
      //: (`closeCitationPeek`): that focus opened the peek again, so Escape
      //: from inside the peek left it on the page (chatkeys.js).
      if (citationPeekState.restoring) return;
      openCitationPeek(link, describe(), { pinned: false });
    });
    link.addEventListener("blur", (event) => {
      if (!citationPeekState.panel?.contains(event.relatedTarget)) scheduleCitationPeekClose();
    });
    //: **Hover shows the passage, not the whole note** (CHAT_PLAN decision
    //: 2, the last step of `archive/agent-remaining/chat-timeline-skills.md` item
    //: 1). The span has been on every grounding row since the passage
    //: scorer landed and nothing on screen read it, so a mark said "note 4"
    //: where it could say which forty words of note 4. The card is the
    //: place for it rather than a tooltip: it is already the thing that
    //: says what this source is, and a tooltip cannot hold a paragraph.
    const held = entry?.content || "";
    const passage =
      Number.isInteger(g.start) && Number.isInteger(g.end) && g.end > g.start
        ? held.slice(textPlace(held, g.start), textPlace(held, g.end))
        : "";
    if (passage) {
      for (const name of ["mouseenter", "focus"]) {
        link.addEventListener(name, () => showCitedPassage(g.note_id, passage));
      }
      for (const name of ["mouseleave", "blur"]) {
        link.addEventListener(name, clearCitedPassage);
      }
    }
    marker.appendChild(link);
    return marker;
  }

  function scheduleCitationPeek(link, describe) {
    clearTimeout(citationPeekState.closeTimer);
    clearTimeout(citationPeekState.openTimer);
    if (citationPeekState.link === link && citationPeekState.panel) return;
    //: A short wait, so a pointer crossing an answer on its way somewhere else
    //: does not flash a card at every digit it passes; none once a peek is
    //: showing, so moving from one mark to the next is immediate.
    const wait = citationPeekState.panel ? 0 : 140;
    citationPeekState.openTimer = setTimeout(() => openCitationPeek(link, describe(), { pinned: false }), wait);
  }

  //: The passage a citation came from, shown on its own card while the mark is
  //: hovered or focused. Focus as well as hover, because a person moving
  //: through an answer with Tab reaches these markers and would otherwise get
  //: the one thing this adds only with a mouse.
  function showCitedPassage(noteId, passage) {
    clearCitedPassage();
    //: **Both places a cited note can be drawn.** The Chat tab holds its
    //: sources as cards under the answer; the Ask tab holds its notes in the
    //: Matching records column beside it and draws no cards for them (INBOX
    //: 274). A mark that only knew about the cards did nothing at all on Ask
    //: once the cards went, which is a feature quietly lost rather than a
    //: duplicate removed.
    const cards = [
      ...document.querySelectorAll(`.chat-source-card[data-note-id="${noteId}"]`),
      ...document.querySelectorAll(`#raw-results li[data-id="${noteId}"]`),
    ];
    for (const card of cards) {
      //: A closed disclosure stays closed on hover (the owner, 2026-10-10:
      //: "Hovering over an intext reference opens up the sources dropdown");
      //: the peek already shows the passage, and a press opens the sources.
      const fold = card.closest("details");
      if (fold && !fold.open) continue;
      card.classList.add("is-cited");
      const box = document.createElement("p");
      box.className = "chat-source-passage";
      const mark = document.createElement("mark");
      //: `textContent`, not the markdown renderer: this is a slice taken at
      //: character offsets, so it can begin mid-emphasis, and rendering half a
      //: `**` is how a highlight starts eating the rest of the card.
      mark.textContent = passage;
      box.appendChild(mark);
      card.appendChild(box);
    }
  }

  function clearCitedPassage() {
    for (const box of document.querySelectorAll(".chat-source-passage")) box.remove();
    for (const card of document.querySelectorAll(".is-cited")) card.classList.remove("is-cited");
  }

  //: The citation number, printed on the record it belongs to (INBOX 299).
  //:
  //: Guarded on the Ask tab's own grounding holder: the Chat tab calls
  //: `renderAnswerGrounding` with a bubble's holder and has no records column,
  //: so without this a chat turn would renumber a column left over from the
  //: last question asked on the other tab.
  //:
  //: `.chat-source-index` rather than a mark of its own: the Sources panel
  //: already draws "this is source n" that way, and one treatment learnt once
  //: is the whole point of the recipe index. An uncited row gets no number
  //: rather than a placeholder, because a digit that matches nothing in the
  //: answer is worse than a row with none.
  function numberMatchingRecords(target, numberFor) {
    if (!target || target.id !== "ai-answer-grounding") return;
    const list = $("raw-results");
    if (!list) return;
    for (const li of list.querySelectorAll("li[data-id]")) {
      li.querySelector(":scope > .record-index")?.remove();
      const n = numberFor.get(citeKey(li.dataset.kind, li.dataset.id));
      if (!n) {
        li.classList.remove("is-numbered");
        continue;
      }
      const mark = document.createElement("span");
      mark.className = "chat-source-index record-index";
      mark.textContent = String(n);
      //: Said aloud as well as shown: a screen reader reading "3" against a
      //: note has no way to know what the digit is counting.
      mark.setAttribute("aria-label", `Source ${n} in the answer`);
      mark.title = `The answer cites this note as ${n}`;
      li.classList.add("is-numbered");
      li.insertBefore(mark, li.firstChild);
    }
    //: In number order, the uncited after them (INBOX 1524: the search ranked
    //: source 2 between 11 and 12, so "2" read as missing); within each month
    //: when an as-of answer grouped them (`askAsOf.monthGroups`), so a row never
    //: leaves its month's head.
    const runs = [[]];
    for (const li of list.children) {
      if (li.classList.contains("as-of-month")) runs.push([]);
      else if (li.dataset.id) runs[runs.length - 1].push(li);
    }
    runs.forEach(numberMatchingRecords.sortRun);
  }

  //: One run of rows into number order (a property, not a new shared name).
  numberMatchingRecords.sortRun = (rows) => {
    if (!rows.length) return;
    const at = (li) => Number(li.querySelector(":scope > .record-index")?.textContent) || Infinity;
    const sorted = rows.map((li, i) => [at(li), i, li]).sort((x, y) => x[0] - y[0] || x[1] - y[1]);
    if (sorted.some(([, i], k) => i !== k)) rows[0].before(...sorted.map(([, , li]) => li));
  };

  //: How much of an answer the notebook backed, said out loud (CHAT_PLAN
  //: Phase 1, Brief 12): under half the sentences supported, the app says so,
  //: since one cited sentence in six read like six in six. The threshold is the
  //: backend's (`grounding.support` sends `low`), so the two cannot disagree.
  //: Above the answer, a thing to know before reading; `.notice-warn` is an
  //: edge, not a fill, because it is a thinner answer, not a failed one.
  function renderAnswerSupport(answerEl, support) {
    //: Every prose block of the turn may be passed (a skill run has one per
    //: step); the notice belongs above the first.
    const first = answerEl && answerEl.length ? answerEl[0] : answerEl;
    if (!first || !first.parentElement) return;
    const existing = first.parentElement.querySelector(":scope > .answer-support");
    if (existing) existing.remove();
    if (!support || !support.low) return;
    //: The sources' foot line counts a partly backed answer (answer-sources.js), so it is not said here too.
    if (support.by_model !== false && support.supported && evidenceChecksKnown !== false) return;
    const line = document.createElement("p");
    line.className = "notice notice-warn answer-support";
    //: Nothing backs it: the foot chip then says what was read, not "Sources" (answer-foot.js).
    if (support.by_model !== false && !support.supported) line.classList.add("answer-support-zero");
    line.setAttribute("role", "note");
    const { supported = 0, sentences = 0 } = support;
    //: No model wrote an answer composed from the notes (INBOX 724): the
    //: server marks it low only when most of it is the app's reading of
    //: pictures (INBOX 787), and this says so in one plain line.
    setLabel(
      line,
      support.by_model === false
        ? "ph:info Most of this is how the app read your pictures; no model wrote any of it."
        : !supported ? "ph:warning None of this comes from your notes. It is the model's own writing. Treat it as a draft."
        : `ph:warning Only ${supported} of ${sentences} sentences here ` +
            `${supported === 1 ? "comes" : "come"} from your notes. ` +
            "The rest is the model's own writing. Treat it as a draft."
    );
    first.parentElement.insertBefore(line, first);
  }

  function notePictures(entry) {
    const seen = new Map();
    for (const [, bang, alt, url] of ownFileLinks(entry?.content)) {
      if (bang && !seen.has(url)) seen.set(url, { url, alt });
    }
    for (const file of entry?.attachments || []) {
      const url = `/files/${file.id}`;
      if (file.is_image && !seen.has(url)) seen.set(url, { url, alt: file.filename || "" });
    }
    return [...seen.values()];
  }

  function groundingThumbs(pictures, n, alts) {
    const row = document.createElement("span");
    row.className = "answer-grounding-thumbs";
    const items = pictureItems(pictures);
    pictures.slice(0, GROUNDING_THUMBS).forEach((picture, i) => {
      const words = (alts && alts[picture.url]) || picture.alt || "";
      const name = `Picture ${i + 1} in note ${n}${words ? `: ${words}` : ""}`;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "answer-grounding-thumb";
      button.title = name;
      button.setAttribute("aria-label", `Open p${name.slice(1)}`);
      const img = document.createElement("img");
      img.src = mediaSrc(picture.url);
      img.alt = words || `Picture ${i + 1} in note ${n}`;
      img.loading = "lazy";
      img.decoding = "async";
      img.width = 32;
      img.height = 32;
      //: A picture that will not load is left out, never a broken box.
      img.addEventListener("error", () => button.remove());
      button.appendChild(img);
      button.addEventListener("click", () => openLightbox(items, i));
      row.appendChild(button);
    });
    if (pictures.length > GROUNDING_THUMBS) {
      const more = document.createElement("span");
      more.className = "muted answer-grounding-more";
      more.textContent = `+${pictures.length - GROUNDING_THUMBS}`;
      more.title = `${pictures.length - GROUNDING_THUMBS} more in note ${n}`;
      row.appendChild(more);
    }
    return row;
  }
  Object.assign(Kit, { addInlineCitations, askOpenContext, citationKey, citationMarker, citedAddress, citationNumbers, citationTextIndex, citeKey, groundingThumbs, isItemRow, notePictures, numberMatchingRecords, openRecordItem, renderAnswerSupport, showCitedPassage });
  Object.assign(window, { addInlineCitations, citationKey, citationNumbers, citationTextIndex, clickableResult, numberMatchingRecords, placeResultBadge });
})();
