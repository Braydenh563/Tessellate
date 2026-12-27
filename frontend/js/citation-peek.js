// citation-peek.js: the card that opens beside a citation mark or an attached
// file's name (hover, focus or press), moved out of capture-ask.js on
// 2026-11-01 for the gzip budget (tests/test_static_compression.py, boot diet 3).
//
// Every caller is a lazy file (answer-kit.js, ask-compose.js, reply-kit.js,
// attachment-peek.js), and each bundle that carries one lists this file first
// (LAZY_MODULES in lazy-entries.js, lazy-entries.js, chat-agent.js's attachment load).

(() => {
  const citationPeekState = { panel: null, link: null, pinned: false, openTimer: 0, closeTimer: 0, restoring: false };
  const CITATION_PEEK_CONTEXT = 90;

  function scheduleCitationPeekClose() {
    clearTimeout(citationPeekState.openTimer);
    clearTimeout(citationPeekState.closeTimer);
    if (citationPeekState.pinned) return;
    //: Long enough to cross the 10px between the mark and the card.
    citationPeekState.closeTimer = setTimeout(() => closeCitationPeek(), 220);
  }

  //: Where the note's words begin once its title line is said above them (audit
  //: 1031 N14, INBOX 1518): the heading or bold first line whose words are the
  //: card's title is not repeated as the first line of the body. 0 when the
  //: first line is not the title.
  function citationTitleEnd(text, title) {
    const at = text.indexOf("\n");
    const first = plainText(at < 0 ? text : text.slice(0, at));
    const named = plainText(String(title || "")).replace(/…$/, "");
    return at > 0 && first && named && (first === named || named.startsWith(first) || first.startsWith(named)) ? at + 1 : 0;
  }

  //: A cut the page chooses itself, moved back off the middle of an emoji.
  function wholeCut(text, at) {
    return at > 0 && at < text.length && text.codePointAt(at - 1) > 0xffff ? at - 1 : at;
  }

  function citationPeekText(content, start, end, title = "") {
    const text = String(content || "");
    const lead = citationTitleEnd(text, title);
    if (Number.isInteger(start) && Number.isInteger(end)) [start, end] = [textPlace(text, start), textPlace(text, end)];
    const hasPassage = Number.isInteger(start) && Number.isInteger(end) && end > start && end <= text.length;
    if (!hasPassage) {
      const opening = plainText(text.slice(lead));
      return { before: "", passage: "", after: opening.length > 280 ? `${opening.slice(0, wholeCut(opening, 279))}…` : opening };
    }
    //: A passage that opens with the title line starts under it (L-ui-modernisation-3106): the card has said the title.
    if (start < lead && end > lead) start = lead;
    const from = wholeCut(text, Math.max(start >= lead ? lead : 0, start - CITATION_PEEK_CONTEXT));
    const to = wholeCut(text, Math.min(text.length, end + CITATION_PEEK_CONTEXT));
    //: `plainText` trims, so the spacing at each join is put back from the
    //: note itself: a space where the note had one, none where the passage
    //: ends against its own full stop.
    const before = plainText(text.slice(from, start));
    const after = plainText(text.slice(end, to));
    const gapBefore = /\s/.test(text[start - 1] || "") ? " " : "";
    const gapAfter = /\s/.test(text[end] || "") ? " " : "";
    return {
      before: before ? `${from > lead ? "…" : ""}${before}${gapBefore}` : "",
      passage: plainText(text.slice(start, end)),
      after: after ? `${gapAfter}${after}${to < text.length ? "…" : ""}` : "",
    };
  }

  //: When, said as which date it is: a thing made on one day and edited on another names both ("made 4 days
  //: ago · edited 2h ago"), so a peek never reads an edit as the day it was made (the owner, 2026-12-13).
  function citationPeekWhen(entry) {
    const made = entry?.created_at;
    const edited = entry?.edited_at;
    if (!edited) return [made ? relativeTime(made) : ""];
    const day = (iso) => parseServerTime(iso)?.toDateString();
    if (!made || day(made) === day(edited)) return [made ? `made ${relativeTime(made)}` : `edited ${relativeTime(edited)}`];
    return [`made ${relativeTime(made)}`, `edited ${relativeTime(edited)}`];
  }

  //: "Work · made 3 days ago", a note's category wearing its mark.
  function citationPeekFacts(entry, source) {
    const category = entry?.category;
    const meta = document.createElement("span");
    meta.className = "library-file-meta citation-peek-meta";
    meta.textContent = [category, ...citationPeekWhen(entry)].filter(Boolean).join(" · ");
    if (category && !source.what) paintCategoryDot(meta, category);
    return meta;
  }

  //: A goal's steps, one line each under the facts: the app's own tick box, named so a reader hears which are done.
  const checkLines = (checks = []) =>
    checks.flatMap((item) => [
      document.createElement("br"),
      Object.assign(document.createElement("i"), { className: `ph ${item.done ? "ph-check-square" : "ph-square"}`, role: "img", ariaLabel: item.done ? "Done:" : "To do:" }),
      ` ${plainText(item.text)}`,
    ]);

  //: Whether the thing cited is a note, whose row says what it holds.
  function citationPeekNote(source, entry) {
    return (source.what ?? "note") === "note" ? entry : null;
  }

  //: A note with no words of its own (a sketch, a recording) says what it holds, under its first picture.
  function citationPeekHeld(source, entry, content, title) {
    const held = citationPeekNote(source, entry)?.holds;
    return held && !noteSays(content, title) ? { before: "", passage: "", after: held } : null;
  }

  function citationPeekPicture(source, entry) {
    if (source.thumb) return [Object.assign(document.createElement("img"), { className: "citation-peek-thumb", src: mediaSrc(source.thumb), alt: "", loading: "lazy" })];
    const note = citationPeekNote(source, entry);
    const picture = note && noteThumb(note);
    return picture ? [Object.assign(picture, { className: "citation-peek-thumb" })] : [];
  }

  function openCitationPeek(link, source, { pinned }) {
    clearTimeout(citationPeekState.openTimer);
    clearTimeout(citationPeekState.closeTimer);
    if (!link.isConnected) return;
    if (citationPeekState.link === link && citationPeekState.panel) {
      citationPeekState.pinned ||= pinned;
      return;
    }
    closeCitationPeek();
    //: A source from another table, a document cited by number (the owner, 2026-12-13: "A note", a blank
    //: body and "Open note"), is read by its address first, as a link's peek reads it; its number stays.
    if (source.address && !source.what) return void kindPeekSource(source.address, source.label || "").then((said) => said && openCitationPeek(link, { ...source, ...kindPeekFields(said), glyph: source.glyph, ...citedDocumentDoor(source.address), ...(source.openAt ? { open: source.openAt } : {}) }, { pinned }), () => {});
    const entry = source.entry || allEntries.find((e) => e.id === source.noteId) || null;
    //: A clipped list row (INBOX 1525) cannot place a passage by offset: the whole note is fetched, then the peek opens.
    if (entry?.content_truncated) return void fullEntry(entry.id).then((whole) => openCitationPeek(link, { ...source, entry: whole }, { pinned }), () => {});
    const content = entry?.content || source.label || "";
    const panel = document.createElement("div");
    panel.className = "help-popover citation-peek";
    panel.id = "citation-peek";
    panel.dataset.noteId = source.noteId; // `noteIdOf` reads anything but a number as none
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", `Source ${source.number}`);
    const go = () => {
      closeCitationPeek();
      if (source.open) return source.open();
      openBeside("note", source.noteId, citationPeekText(source.entry?.content, source.start, source.end).passage);
    };
    //: The whole preview is the way in (INBOX 80: "clicking the preview panel
    //: itself goes there"), as one button: one tab stop and one target, not a
    //: card with a click handler a keyboard cannot reach.
    const preview = document.createElement("button");
    preview.type = "button";
    preview.className = "citation-peek-preview";
    const head = document.createElement("span");
    head.className = "citation-peek-head";
    const number = document.createElement("span");
    number.className = "citation-peek-number";
    number.textContent = String(source.number);
    //: A note link has no citation number: the note's tile, as every other kind's peek has its own (the owner, 2026-12-13).
    const glyph = source.glyph || (source.number === "" && source.noteId ? KIND_PEEK.note[0] : "");
    if (glyph) number.replaceChildren(Object.assign(document.createElement("i"), { className: `ph ${glyph}` }));
    const title = document.createElement("span");
    title.className = "citation-peek-title";
    //: The note's title, or its first line: the whole content flattened ran title into body ("Uni is done!! :D Just finished...").
    title.textContent = source.title || entry?.title || noteNamePlain(content, 80) || "A note";
    head.append(number, title);
    const body = document.createElement("span");
    body.className = "citation-peek-body";
    const { before, passage, after } = citationPeekHeld(source, entry, content, title.textContent) || citationPeekText(content, source.start, source.end, title.textContent);
    const mark = document.createElement("mark");
    mark.textContent = passage;
    body.append(before, ...(passage ? [mark] : []), after, ...checkLines(source.checks));
    preview.append(head, ...citationPeekPicture(source, entry), body);
    //: The words the mark matched on (INBOX 76), so a number on the wrong
    //: note reads as the wrong words rather than looking as right as any other.
    if (Array.isArray(source.terms) && source.terms.length) {
      const terms = document.createElement("span");
      terms.className = "library-file-meta citation-peek-terms";
      terms.textContent = `Matched on ${source.terms.map((t) => `“${t}”`).join(", ")}`;
      preview.append(terms);
    }
    //: The verdict and the three signals (row 6).
    const evidence = evidenceBlock({ signals: source.signals, verdict: source.verdict });
    if (evidence) preview.append(evidence);
    preview.addEventListener("click", go);
    const foot = document.createElement("div");
    foot.className = "citation-peek-foot";
    foot.append(citationPeekFacts(entry, source), smallButton(`ph:arrow-square-out Open ${source.what || "note"}`, source.what ? `Open this ${source.what}` : "Read this note beside the answer", go));
    panel.append(preview, foot);
    ensureModule("askCompose").then(() => {
      const verdictRow = citationVerdictRow(source, content);
      if (verdictRow && foot.parentNode === panel) panel.insertBefore(verdictRow, foot);
    }).catch(() => {});
    panel.addEventListener("mouseenter", () => clearTimeout(citationPeekState.closeTimer));
    panel.addEventListener("mouseleave", () => scheduleCitationPeekClose());
    panel.addEventListener("focusout", (event) => {
      if (!panel.contains(event.relatedTarget) && event.relatedTarget !== link) scheduleCitationPeekClose();
    });
    //: The panel sits at the end of <body>, and a pinned peek ignores focusout,
    //: so Tab past Open note left it open at the end of the page until Escape.
    //: Tab off either end hands the page back at the mark, as Escape does.
    panel.addEventListener("keydown", (event) => {
      if (event.key !== "Tab") return;
      const stops = panel.querySelectorAll("button");
      if (document.activeElement !== stops[event.shiftKey ? 0 : stops.length - 1]) return;
      event.preventDefault();
      closeCitationPeek({ restoreFocus: true });
    });
    document.body.appendChild(panel);
    Object.assign(citationPeekState, { panel, link, pinned });
    link.setAttribute("aria-expanded", "true");
    link.setAttribute("aria-controls", panel.id);
    placeHelpPopover(panel, link);
  }

  function closeCitationPeek({ restoreFocus = false } = {}) {
    clearTimeout(citationPeekState.openTimer);
    clearTimeout(citationPeekState.closeTimer);
    const { panel, link } = citationPeekState;
    if (!panel) return;
    const hadFocus = panel.contains(document.activeElement);
    panel.remove();
    link?.setAttribute("aria-expanded", "false");
    link?.removeAttribute("aria-controls");
    Object.assign(citationPeekState, { panel: null, link: null, pinned: false });
    if ((restoreFocus || hadFocus) && link?.isConnected) {
      //: Marked while the focus is handed back, so the mark's own focus
      //: handler does not open the peek that is being closed.
      citationPeekState.restoring = true;
      try {
        link.focus({ preventScroll: true });
      } finally {
        citationPeekState.restoring = false;
      }
    }
  }

  //: Escape and a press anywhere else close a peek. Captured, and the Escape
  //: spent (`preventDefault`), because the chat's own Escape stops a streaming
  //: answer, and a reader closing a preview mid-answer did not ask for that.
  document.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Escape" || !citationPeekState.panel) return;
      event.preventDefault();
      event.stopPropagation();
      closeCitationPeek({ restoreFocus: true });
    },
    true
  );
  document.addEventListener("pointerdown", (event) => {
    const { panel, link } = citationPeekState;
    if (!panel || panel.contains(event.target) || link?.contains(event.target)) return;
    closeCitationPeek();
  });
  //: The peek is placed in window coordinates beside a digit inside a
  //: scrolling transcript. When the transcript moves the card follows the
  //: digit, and once the digit has left the scroller's visible box it closes,
  //: rather than pointing at nothing. Followed, not closed on the first
  //: event: focusing a mark by Tab scrolls it into view, which would
  //: otherwise close the peek the focus had just opened.
  document.addEventListener(
    "scroll",
    (event) => {
      const { panel, link } = citationPeekState;
      if (!panel || panel.contains(event.target)) return;
      requestAnimationFrame(() => {
        if (citationPeekState.panel !== panel) return;
        const at = link.getBoundingClientRect();
        const box = event.target instanceof Element ? event.target.getBoundingClientRect() : null;
        const gone = !link.isConnected || !at.height || at.bottom < 0 || at.top > window.innerHeight
          || (box && (at.bottom < box.top || at.top > box.bottom));
        if (gone) closeCitationPeek();
        else placeHelpPopover(panel, link);
      });
    },
    true
  );
  //: Why a source was chosen (I6, row 6): the row's `signals` as bars; an
  //: unmeasured one is left out, never drawn empty. DESIGN.md, "Why a thing was chosen".
  const EVIDENCE_SIGNALS = [
    ["bm25", "Words"],
    ["cosine", "Meaning"],
    ["graph", "Links"],
  ];
  const EVIDENCE_VERDICTS = {
    supported: "Supported by this passage",
    partly: "Partly supported by this passage",
  };


  function evidenceSignals(signals) {
    const list = evidenceSpan("evidence-signals");
    for (const [key, label] of EVIDENCE_SIGNALS) {
      const value = signals ? signals[key] : null;
      if (typeof value !== "number" || !Number.isFinite(value)) continue;
      const percent = `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%`;
      const track = evidenceSpan("evidence-signal-track");
      track.setAttribute("role", "img");
      track.setAttribute("aria-label", `${label} ${percent}`);
      const fill = evidenceSpan("evidence-signal-fill");
      fill.style.width = percent;
      track.append(fill);
      const number = evidenceSpan("evidence-signal-value", percent);
      number.setAttribute("aria-hidden", "true");
      const row = evidenceSpan("evidence-signal");
      row.append(evidenceSpan("evidence-signal-name", label), track, number);
      list.append(row);
    }
    return list.childElementCount ? list : null;
  }

  //: Verdict and bars as one block; null for a row saved before they existed.
  function evidenceBlock(source) {
    const verdict = EVIDENCE_VERDICTS[source?.verdict];
    const bars = evidenceSignals(source?.signals);
    if (!verdict && !bars) return null;
    const block = evidenceSpan("evidence-block");
    if (verdict) block.append(evidenceSpan(`evidence-verdict evidence-verdict-${source.verdict}`, verdict));
    if (bars) block.append(bars);
    return block;
  }
  //: **Every kind a reply links peeks as a note does** (lane P, the owner 2026-12-13: "when I hover over
  //: note hyperlinks in chats the popup for the note shows, but that doesnt happen for anything else").
  //: One wiring for every link: hover after the mark's wait, focus, and Escape (the panel's own). A note
  //: link passes its own `open` (reply-kit.js); any other address is read here, once, on first show.
  const KIND_PEEK = Object.fromEntries(
    ["note", "board", "map", "document", "diagram", "code", "image", "file", "recording", "reminder", "goal", "bookmark", "contact"].map((kind) => {
      const word = thingKind(kind).one;
      return [kind, [thingIcon.glyph(kind), word, word.charAt(0).toUpperCase() + word.slice(1)]];
    })
  );
  const PROSE_TYPES = ["", "md", "markdown", "txt", "csv", "html"];

  //: "minutes.pdf, page 3": the words of a link to one page of a file.
  const UPLOAD_PAGE = /, page (\d+)$/;

  //: The library item an address names: the Library's own search on the link's words, matched on kind and
  //: id (an attachment's picture is a file address, `#/library/file/N`, as the composer links it).
  async function kindLibraryItem(kind, id, title) {
    const fits = (item) => item.id === id && (kind === "board" ? ["board", "map"].includes(item.kind)
      : kind === "image" ? item.source === "media"
        : kind === "file" ? (item.kind === "file" && item.source !== "media") || (item.kind === "image" && item.source === "attachment") : item.kind === kind);
    for (const q of [(title || "").replace(UPLOAD_PAGE, ""), ""]) {
      const found = (await apiJson(`/library?q=${encodeURIComponent(q)}`).catch(() => null))?.items?.find(fits);
      if (found) return found;
    }
    if (kind === "recording") return apiJson(`/recordings/${id}`).then((r) => ({ ...r, kind, updated_at: r.created_at }), () => null);
    return null;
  }

  //: The list it was in, and why nothing opens over it.
  function itemGone(word) {
    openHistoryEntry(routeEntry(`#/library/${word}s`));
    toast(`That ${word === "image" ? "file" : word} is no longer in the Library.`, "info");
    return false;
  }

  //: An upload opens in the app, never as a bare file in another tab: beside its text when it is a document or has been
  //: read (the link a saved reading carries leads back to where it was read, at the page its words name), else in the viewer.
  async function openUpload(id, label) {
    await ensureModule("library");
    const files = await apiPagedList("/media", MEDIA_PAGE_SIZE, { silent: true }).catch(() => null);
    if (!files) return toast(voiceLine("failed", "load the Library"), true, { action: ["Try again", () => openUpload(id, label)] }); // not read is not gone
    const row = files.find((one) => one.id === id);
    if (!row) return itemGone("image");
    row._isImage = isImageUrl(row.url);
    if (row._isImage && !mediaHasBeenRead(row)) return openLightbox([{ filename: row.original_name, getUrl: () => mediaSrc(row.url), id }], 0);
    const page = UPLOAD_PAGE.exec(label || "");
    return openOcrWorkspace(row, [], page ? page[1] - 1 : undefined);
  }

  //: The topics of a mind map, joined: its opening words.
  async function mapWords(id) {
    const tree = await apiJson(`/whiteboard/boards/${id}/tree`).catch(() => null);
    const topics = [];
    const walk = (nodes) => nodes.forEach((n) => (n.text && topics.push(n.text), walk(n.children || [])));
    walk(tree?.roots || []);
    return topics.join(" · ");
  }

  const itemThumb = (item) => (item?.kind !== "image" ? "" : item.thumb_attachment_id ? `/files/${item.thumb_attachment_id}` : item.thumb_url);

  //: What pressing the card's Open does for an address in the Library.
  function itemDoor(word, id, label, item) {
    if (word === "image") return () => openUpload(id, label);
    //: A note's own file opens in the viewer. Through `openLibraryItem` it came straight back here (`openThing`, this
    //: card's door) and asked the Library for it without end, so nothing opened (L-general-10652).
    if (word === "file" && item) return () => openLightbox([{ filename: item.title || label, getUrl: () => mediaSrc(`/files/${id}`) }], 0);
    return item ? () => ensureModule("libraryList").then(() => openLibraryItem(item)) : () => itemGone(word);
  }

  //: A cited document is read beside its answer, as a cited note is; a link's own peek opens it (`kindPeekSource`).
  function citedDocumentDoor(address) {
    const id = Number(/^#\/docs\/(\d+)$/.exec(address)?.[1]);
    return id ? { open: () => openBeside("document", id) } : {};
  }

  //: Every address a card reads (`kindPeekSource`), and what a list without pages of its own holds.
  const PEEKED = /^#\/(docs|library\/(board|image|file|recording)|(reminders|notes\/goals|library\/links|library\/contacts))\/(\d+)$/;
  const ROW_KINDS = { reminders: "reminder", "notes/goals": "goal", "library/links": "bookmark", "library/contacts": "contact" };

  const dayWords = (value) => (value ? new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" }) : "");
  const joined = (mark, ...parts) => parts.filter(Boolean).join(mark);

  //: A reminder, a goal, a saved link and a contact have no page: the card reads the row, and its door opens the list at it.
  const ROW_READS = {
    async reminder(id) {
      const row = await apiJson(`/reminders/${id}`);
      const due = row.due_at ? `Due ${whenText(new Date(row.due_at))}` : "No date set";
      return { title: row.text, content: joined("\n\n", joined(" · ", row.done ? "Done" : due, row.repeat_words, row.location), row.description || row.entry_preview), made: row.created_at };
    },
    async goal(id) {
      const row = (await apiJson("/goals?state=all")).goals.find((one) => one.id === id);
      const steps = row.progress?.total ? `${row.progress.done} of ${row.progress.total} done` : "";
      const end = row.done_at ? `Finished ${dayWords(row.done_at)}` : row.target_date ? `By ${dayWords(row.target_date)}` : "";
      return { title: row.title, content: joined(" · ", steps, end) || "No steps yet", checks: (row.items || []).slice(0, 4), made: row.created_at };
    },
    async bookmark(id) {
      const row = (await apiJson("/bookmarks")).find((one) => one.id === id);
      return { title: row.title || row.url, content: joined("\n\n", row.url, row.note || row.excerpt), made: row.created_at };
    },
    async contact(id) {
      const row = await apiJson(`/contacts/${id}`);
      const facts = [...(row.details || []), ...(row.fields || [])].slice(0, 4).map((one) => joined(" · ", one.label || one.kind, one.value));
      return { title: row.name, content: joined("\n\n", row.description, facts.join("\n"), row.birthday && `Birthday ${row.birthday}`) || "No details yet", made: row.created_at };
    },
  };

  async function openOwnRow(kind, id) {
    await ensureModule("captureAskMore");
    return flashReminder.one(kind, id);
  }

  const rowPeekSource = (kind, id, label) =>
    ROW_READS[kind](id).then((row) => ({ kind, open: () => openOwnRow(kind, id), ...row, title: row.title || label }), () => null);

  async function documentPeekSource(id, label) {
    const doc = await apiJson(`/documents/${id}`).catch(() => null);
    const type = String(doc?.file_type || "").toLowerCase();
    const kind = type === "mmd" ? "diagram" : PROSE_TYPES.includes(type) ? "document" : "code";
    return { kind, title: doc?.title || label, content: doc?.content || "", made: doc?.created_at, edited: doc?.updated_at, open: () => openDocumentFromNote(id) };
  }

  //: What the card says for one address: its kind, title, opening words, date, picture and door.
  async function kindPeekSource(href, label) {
    const [, path, word, list, rawId] = PEEKED.exec(href) || [];
    if (!path) return null;
    const id = Number(rawId);
    if (list) return rowPeekSource(ROW_KINDS[list], id, label);
    if (path === "docs") return documentPeekSource(id, label);
    const item = await kindLibraryItem(word, id, label);
    const kind = item?.kind === "map" || item?.kind === "file" ? item.kind : word;
    let content = item?.preview || "";
    if (kind === "map") content = (await mapWords(id)) || content;
    return { kind, title: item?.title || label, content: content || item?.detail || "", when: item?.updated_at, thumb: itemThumb(item), open: itemDoor(word, id, label, item) };
  }

  //: A read address as the peek's own fields: its tile, title, words, facts and door.
  function kindPeekFields(said) {
    const [glyph, what, category] = KIND_PEEK[said.kind];
    return { glyph, checks: said.checks, title: said.title, entry: { content: said.content || category, category, created_at: said.made || said.when, edited_at: said.edited }, label: said.title, what, thumb: said.thumb, open: said.open };
  }

  //: Wires one reply link. `open` is a note link's own door; without it the address picks the card.
  function linkPeek(link, open = null) {
    if (link.dataset.peek) return;
    const href = link.getAttribute("href") || "";
    if (!open && !PEEKED.test(href)) return;
    link.dataset.peek = open ? "note" : "kind";
    link.setAttribute("aria-haspopup", "dialog");
    const name = () => link.textContent.trim();
    let read = null;
    //: `press` is a phone's tap: the card shows pinned, whatever the pointer's hover says.
    const show = async (press = false) => {
      if (open) {
        open();
        if (press && citationPeekState.link === link) citationPeekState.pinned = true;
        return;
      }
      const said = await (read ||= kindPeekSource(href, name()).catch(() => null));
      if (!said || !link.isConnected || (!press && document.activeElement !== link && !link.matches(":hover"))) return;
      const fields = kindPeekFields(said);
      openCitationPeek(link, { number: "", ...fields }, { pinned: press });
      if (citationPeekState.link === link) citationPeekState.panel?.setAttribute("aria-label", `Preview of ${name() || `the ${fields.what}`}`);
    };
    //: A phone has no hover: the first press shows the card, as a mark's press does; a second press, or
    //: the card's Open button, goes there.
    let touch = false;
    link.addEventListener("pointerdown", (event) => {
      touch = event.pointerType === "touch";
    });
    link.addEventListener("click", (event) => {
      if (!touch) return;
      if (citationPeekState.link === link && citationPeekState.pinned) return void closeCitationPeek();
      event.preventDefault();
      show(true);
    });
    //: `scheduleCitationPeekClose`'s wait, through its own timer so its close cancels it.
    link.addEventListener("mouseenter", () => {
      clearTimeout(citationPeekState.closeTimer);
      clearTimeout(citationPeekState.openTimer);
      if (citationPeekState.link !== link) citationPeekState.openTimer = setTimeout(() => show(), citationPeekState.panel ? 0 : 140);
    });
    link.addEventListener("mouseleave", () => scheduleCitationPeekClose());
    link.addEventListener("focus", () => {
      if (!citationPeekState.restoring && !touch) show();
    });
    link.addEventListener("blur", (event) => {
      if (!citationPeekState.panel?.contains(event.relatedTarget)) scheduleCitationPeekClose();
    });
  }
  //: The router's door for an address typed or pressed (`#/library/image/4`): the item opens as its card does.
  //: A reminder, a goal, a saved link or a contact has no page: its own list opens at it (`flashReminder.one`).
  //: A link just pressed still has the focus, and its words may name a page (`openUpload`).
  const linkPeekOpen = async (href) => {
    const own = /(reminder|goal|bookmark|contact)\/(\d+)$/.exec(href);
    const from = document.activeElement;
    if (!own) return (await kindPeekSource(href, from?.getAttribute("href") === href ? from.textContent.trim() : ""))?.open();
    return openOwnRow(own[1], own[2]);
  };
  //: The page opened at one item's address (a reload, a bookmark; router.js `routerRestore`): the Library list that
  //: holds it goes under it, where the Dashboard was, and the address stays the item's, so a second reload finds it
  //: too (L-general-3343). An item that is gone leaves the list's own address.
  const linkPeekRestore = async (kind, id) => {
    const address = `#/library/${kind}/${id}`;
    if (!["image", "file", "recording"].includes(kind)) return linkPeekOpen(address);
    const at = document.body.dataset.tab;
    const item = await kindLibraryItem(kind, Number(id), "");
    if (document.body.dataset.tab !== at) return; // a tab pressed meanwhile stays
    const list = kind === "recording" ? "recordings" : (item?.kind || kind) === "image" ? "images" : "files";
    await openHistoryEntry(routeEntry(`#/library/${list}`));
    if ((await linkPeekOpen(address)) !== false) history.replaceState(history.state, "", address);
  };
  //: On the peek's own name, not two more of the shared scope's (test_global_scope_ratchet).
  Object.assign(openCitationPeek, { forLink: linkPeek, openAddress: linkPeekOpen, restore: linkPeekRestore, kinds: KIND_PEEK, prose: PROSE_TYPES });
  Object.assign(window, { citationPeekState, closeCitationPeek, openCitationPeek, scheduleCitationPeekClose });
})();
