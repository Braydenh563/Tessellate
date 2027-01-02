// notes-list-late.js: functions of notes-list.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// "Why this result", in words rather than a number, from the three scores the
// engine returns with every hit (`search/engine.py`). Asked for by Brief 11
// directly: the list says *matched the title*, *similar meaning*, *linked to
// the open note*, and the exact percentages sit in the tooltip for anyone who
// disagrees with the order. The chip recipe is the one the chat results
// already use (`.chip.result-reason-chip`), not a new look.
function whyThisResultChip(entry) {
  const hit = noteSearchWhy.get(entry.id);
  const words = hit?.explain?.join(" · ");
  if (!words) return null;
  const badge = chip(`ph:sparkle ${words}`, "result-reason-chip result-reason-why");
  const percent = (value) => Math.round((value || 0) * 100);
  badge.title =
    `Why this result: words ${percent(hit.scores?.bm25)}%, ` +
    `meaning ${percent(hit.scores?.cosine)}%, ` +
    `links ${percent(hit.scores?.graph)}%.`;
  return badge;
}

//: The keyboard back on a note's row after a redraw, unless it went somewhere.
function focusNoteRow(id) {
  restoreFocusTo(() => {
    const row = noteRowFor(id);
    if (!row) return null;
    for (const other of document.querySelectorAll("#entry-list > li[tabindex='0']")) other.tabIndex = -1;
    row.tabIndex = 0;
    return row;
  });
}

//: One piece of a card's text, with the lines it was drawn from: with `noteText`, the text drawn, what its boxes are
//: paired by when the card is whole (read-tasks.js).
function notePiece(element, piece, from, to) {
  piece.dataset.noteLines = `${from} ${to}`;
  element.appendChild(piece);
}

//: Where a code fence or a pipe table that starts at line `i` ends (the line
//: after it), else 0. A note card hands such a block to `renderMarkdown`
//: whole, so it reads as it does in a document, Chat and the Read view; an
//: unclosed fence runs to the end, as that renderer reads it.
function mdBlockEnd(lines, i) {
  let j = i + 1;
  if (lines[i].trim().startsWith("```")) {
    while (j < lines.length && !lines[j].trim().startsWith("```")) j++;
    return j + 1;
  }
  if (!lines[i].includes("|") || j >= lines.length || !isTableSeparator(lines[j])) return 0;
  while (++j < lines.length && lines[j].includes("|") && lines[j].trim());
  return j;
}

//: One task line of a card: the box, its words, and its depth under the list lines above it.
renderNoteText.taskItem = function noteTaskItem(task, lines, i, terms) {
  const item = document.createElement("span");
  item.className = "entry-task";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.disabled = true;
  box.checked = task[1].toLowerCase() === "x";
  //: axe `label` (critical, 20 boxes): the box sat beside its words with no name of its own.
  box.setAttribute("aria-label", appendPlainText.taskName(box.checked, task[2]));
  //: A disabled control says why (vibecheck, "muted disabled"): a clamped card is
  //: a preview, and a note's tasks are ticked where it is drawn whole (`noteRowGlance`). The words
  //: carry it, not the box: a disabled box swallows the tap (no click, an
  //: 18px dead spot in a card that opens on tap), so the box lets it fall
  //: through (`pointer-events: none`) and the tooltip cannot live on it.
  item.title = "Open the note to tick this off";
  item.append(/^\s*(\d+[.)] )?/.exec(lines[i])[1] || "", box);
  renderNoteInline(item, task[2], terms);
  //: Its depth among the list lines above it: each shallower one on the way up is a level (L-documents-3289).
  let at = lines[i].search(/\S/);
  let depth = 0;
  for (let k = i - 1; at > 0 && /^\s*([-*+]|\d+[.)])\s/.test(lines[k] || ""); k--) {
    const above = lines[k].search(/\S/);
    if (above < at) (at = above), depth++;
  }
  if (depth) item.style.marginInlineStart = `${Math.min(depth, 4) * 1.5}em`;
  return item;
};

// A note card's text: block constructs first, then the inline pass.
// Not renderMarkdown: this pass keeps search-term highlighting. Block
// constructs are handled here; the rest is inline, appended to `element`.
function renderNoteText(element, text, terms, prose = (s) => s) {
  element.replaceChildren();
  const lines = (element.noteText = String(text ?? "")).replace(/\r\n/g, "\n").split("\n");
  let buffer = [];
  const flush = () => {
    if (!buffer.length) return;
    renderNoteInline(element, prose(buffer.join("\n")), terms);
    buffer = [];
  };

  let i = 0;
  while (i < lines.length) {
    const line = lines[i];

    const embedded = wikiLinks.embed(line);
    if (embedded !== undefined) {
      flush();
      element.appendChild(mdEmbedElement(embedded, 0));
      i++;
      continue;
    }

    //: The structural blocks the "/" menu writes (INBOX 421 b: they had to
    //: work "in documents and notes"), through the same builders the page
    //: renderer uses. A column is rendered by this function, so it keeps the
    //: card's search highlighting.
    const folds = mdColumnsElement.from(lines, i, 0, 0, (host, body) => renderNoteText(host, body, terms, prose));
    if (folds) {
      flush();
      notePiece(element, folds.el, i, folds.end);
      i = folds.end;
      continue;
    }
    //: **A table or a code fence draws as it does everywhere else** (audit
    //: 1029 N8: the card showed `| a | b |` and the fence's backticks as
    //: text). Search terms are not marked inside the block.
    const blockEnd = mdBlockEnd(lines, i);
    if (blockEnd) {
      flush();
      const box = document.createElement("div");
      box.className = "entry-md-block";
      renderMarkdown(box, lines.slice(i, blockEnd).join("\n"));
      notePiece(element, box, i, blockEnd);
      i = blockEnd;
      continue;
    }
    const maths = mdMathBlockFrom(lines, i);
    if (maths) {
      flush();
      element.appendChild(mdMathElement(maths.tex));
      i = maths.end;
      continue;
    }
    const rule = mdDividerKind(line);
    if (rule) {
      flush();
      element.appendChild(mdRuleElement(rule));
      i++;
      continue;
    }
    //: The contents block: the note's headings, indented by level.
    if (MD_TOC_LINE.test(line)) {
      flush();
      const toc = mdTocElement();
      const list = toc.querySelector(".md-toc-list");
      const entries = mdTocEntries(lines.join("\n"));
      const top = entries.length ? Math.min(...entries.map((e) => e.level)) : 1;
      for (const entry of entries) {
        const item = document.createElement("li");
        item.className = `md-toc-item md-toc-depth-${Math.min(3, entry.level - top)}`;
        renderInlineMarkdown(item, entry.text, terms);
        list.appendChild(item);
      }
      if (!entries.length) {
        const empty = document.createElement("li");
        empty.className = "md-toc-empty";
        empty.textContent = "Headings you add appear here.";
        list.appendChild(empty);
      }
      element.appendChild(toc);
      i++;
      continue;
    }

    if (/^\s*>\s?/.test(line)) {
      const quoted = [];
      let j = i;
      while (j < lines.length && /^\s*>\s?/.test(lines[j])) {
        quoted.push(lines[j].replace(/^\s*>\s?/, ""));
        j++;
      }
      const box = mdCalloutElement(quoted, 0);
      if (box) {
        flush();
        notePiece(element, box, i, j);
        i = j;
        continue;
      }
      //: A plain quote draws as one (audit 1031 N26); its body goes back through this
      //: function, so nested quotes nest and search words stay marked.
      flush();
      notePiece(element, mdQuoteElement(quoted, (host, body) => renderNoteText(host, body.join("\n"), terms, prose)), i, j);
      i = j;
      continue;
    }

    //: **A task reads as a task** (qa-1005): "- [x] Beta invite list" was the
    //: card's own text, dash and brackets included, where the note page and a
    //: document draw the same line as a box (`.md-task`, navigation.js).
    //: Inline, so the card stays one paragraph and its clamp and highlighting
    //: work as before; the line breaks either side stay in the text, and the
    //: empty buffer entry is the break after it (`flush` joins with "\n"). A numbered one keeps its number.
    const task = mdList.task(line);
    if (task) {
      flush();
      if (element.childNodes.length) element.append("\n");
      const item = renderNoteText.taskItem(task, lines, i, terms);
      notePiece(element, item, i, i + 1);
      buffer.push("");
      i++;
      continue;
    }

    //: A heading line is a span the Headings row of the ⋯ menu can scroll to
    //: (S74); drawn as the text it always was, hashes off.
    const heading = /^#{1,6}[ \t]+(\S.*?)(?:\s+#+)?\s*$/.exec(line);
    if (heading) {
      flush();
      if (element.childNodes.length) element.append("\n");
      renderNoteInline(element.appendChild(Object.assign(document.createElement("span"), { className: "note-heading" })), heading[1], terms);
      buffer.push("");
      i++;
      continue;
    }

    buffer.push(line);
    i++;
  }
  flush(); noteRowGlance(element); drawMentions(element, text);
}

//: The index nearly always names the notes the rows already matched: those are on screen, so nothing is drawn. Until this
//: file is in, `noteEngine.ask` draws the list instead.
noteEngine.bodyAnswered = () => {
  const { shown } = noteEngine;
  const corrected = noteSearchCorrectionShown;
  const rows = libraryVisibleRows();
  const same = shown?.length === rows.length && corrected === noteSearchCorrectionShown && rows.every((entry, i) => entry === shown[i]);
  if (!same || $("entry-list").dataset.stale) renderEntries.again();
  else if (!rows.length) noMatchHint($("no-match-message")); // it may have failed
};

//: The board index is in. Every page of a load asks for it, so one index is looked at once: each look was a whole draw.
//: Only a link on screen that turns out to name a board draws the list again. This file comes with the card's, so
//: before it is in no card is drawn, and the first draw reads the index itself.
ensureMapChipsFor.landed = (generation) => {
  if (generation !== _entriesLoadGeneration || ensureMapChipsFor.seen === mapBoardIndexCache) return;
  ensureMapChipsFor.seen = mapBoardIndexCache;
  const named = (link) => resolveWikiTarget(link.dataset.wiki)?.kind === "board";
  if ([...$("entry-list").querySelectorAll(".wiki-link")].some(named)) renderEntriesWhenShown();
};

//: **What a Notes row shows in place of a picture, a table and a code block, in one place** (the owner, 2026-12-13: a
//: sketch and a PDF showed none, and it sat before the text on one row and after the title on another). With `li` and
//: `entry` (the card, after every fill, which empties the text): the first picture in the text, else the first picture
//: attachment (a sketch is one), else a glyph tile for the first file, always first in the row's text cell: the title
//: when there is one, the text otherwise. Without them, called by `renderNoteText` for a card's own text: a block gets a
//: one-line brief ("Table, 3 columns") before it, drawn only by the row (`.entry-md-brief`, 01-forms-settings.css).
function noteRowGlance(content, li, entry) {
  if (li) {
    //: A note that can be changed from its card (one with a Bin swipe) and is drawn whole ticks where it stands.
    if (li.dataset.swipeLeft && !selectMode && content.querySelector("input[type=checkbox]")) {
      //: In this turn once the ticks are loaded: a redraw gives the keyboard back as soon as the rows are built,
      //: and a box still unwired then is disabled and unnamed, so the press after it did nothing (L-general-6362).
      const tick = () => renderMarkdown.tasks.card(content, entry);
      if (ensureModule.ready.has("readTasks")) tick();
      else ensureModule("readTasks").then((ok) => ok && tick());
    }
    li.querySelector(".entry-row-thumb")?.remove();
    const inline = content.querySelector(".thumb-wrap > img, img.entry-inline-image");
    const files = entry.attachments || [];
    const file = files.find((a) => a.is_image) || files[0];
    let thumb;
    if (inline || file?.is_image) {
      thumb = Object.assign(document.createElement("img"), { alt: "", loading: "lazy", className: "entry-row-thumb" });
      if (inline) thumb.src = inline.currentSrc || inline.src;
      else attachmentObjectUrl(file).then((src) => (thumb.src = src), () => thumb.remove());
    } else if (file) {
      thumb = Object.assign(document.createElement("span"), { className: "entry-row-thumb is-file" });
      thumb.setAttribute("aria-hidden", "true");
      thumb.append(Object.assign(document.createElement("i"), { className: `ph ${attachmentIconClass(`/files/${file.id}`, file.filename)}` }));
    } else return;
    (li.querySelector(":scope > .entry-title") || content).prepend(thumb);
    return;
  }
  if (!content.classList.contains("entry-content")) return;
  for (const block of content.querySelectorAll(":scope > .entry-md-block")) {
    const table = block.querySelector("table");
    const brief = document.createElement("span");
    brief.className = "entry-md-brief";
    const glyph = Object.assign(document.createElement("i"), { className: `ph ph-${table ? "table" : "code"}` });
    glyph.setAttribute("aria-hidden", "true");
    const lines = (block.querySelector("pre")?.textContent || "").replace(/\n$/, "").split("\n").length;
    brief.append(glyph, table ? ` Table, ${nounCount(table.rows[0]?.cells.length || 0, "column")}` : ` Code, ${nounCount(lines, "line")}`);
    block.before(brief);
  }
}

//: **An edit opens or closes by swapping its row** (L-ui-modernisation-335): the form is one `<li>`, so the
//: rows named are redrawn in place and the other few hundred are left alone (a whole redraw was 1.2 s at 221
//: notes, 1.5 s at 500, at 4x CPU). False when any of them is not on screen as a plain row (a windowed run, a
//: stale list, a held menu, a card not yet loaded): the caller then redraws the list, as before.
function swapNoteRows(...ids) {
  const list = document.getElementById("entry-list");
  if (!list || list.dataset.stale || window.notesSidebarOwed) return false;
  if (document.querySelector('#entry-list > li [aria-haspopup="menu"][aria-expanded="true"]')) return false;
  const swaps = [];
  for (const id of new Set(ids.filter((v) => v != null))) {
    const old = noteRowFor(id);
    const entry = allEntries.find((e) => String(e.id) === String(id));
    if (!old || !entry || old.parentElement !== list || entry.content_truncated && appState.get("note") === id) return false;
    swaps.push([old, entry]);
  }
  for (const [old, entry] of swaps) {
    const li = window.entryItem(entry, { actions: true, linksShown: notesViewMode !== "rows" ? (matchMedia("(max-width: 599.98px)").matches ? 1 : 2) : 0, host: list });
    if (old.classList.contains("thread-child")) {
      li.classList.add("thread-child");
      li.style.marginLeft = old.style.marginLeft;
    }
    old.replaceWith(li);
  }
  noteWindow.masonry?.changed();
  applyEntryListTabOrder(list);
  return true;
}

//: **A whiteboard or a mind map, living in a note as an object** (INBOX 309). One card, drawn by the one
//: preview renderer (`mapPreview`, MINDMAP_PLAN §5 item 12: "one `mapChip()` and one `mapPreview()`"), and the
//: whole card is one `<button>`: a picture with a separate "open" link is two tab stops for one action.
//:
//: **Filled twice when the index is not loaded yet.** `mapPreview` draws from `/whiteboard/boards`
//: (`loadMapBoardIndex`), which a document or transcript has usually never asked for, and this function is
//: synchronous inside a render pass. So an unloaded index draws the resting card, asks for the index, and
//: fills in place. It cannot loop: `loadMapBoardIndex` de-duplicates and caches for eight seconds.
//: The board ids a forced index refresh has been asked about: a promise while
//: that walk is in flight, `true` once it answered without finding the board.
//: See `fill` below: this is what keeps a dead reference from costing a
//: request per render, and what lets a second render of the same note wait on
//: the walk the first one started instead of calling its card a tombstone.
const boardEmbedForced = new Map();

function boardEmbedElement(ref) {
  const box = document.createElement("div");
  box.className = "note-embed board-embed";
  //: The id this card points at, so a sweep (and a reader with the inspector
  //: open) can tell which board a preview claims to be without reading the
  //: note's source.
  box.dataset.boardRef = String(ref.id || "");
  //: **A miss is not a tombstone until the index has been asked again.**
  //: `mapBoardIndexCache` is eight seconds old at most but is only *rebuilt*
  //: when something asks for it, so a board made after this session's index
  //: was built is missing from it: drawing "this board is no longer in your
  //: notebook" over a board somebody created a minute ago is the worst thing
  //: this card could say. So a miss asks once more, with the index refreshed,
  //: and only then writes the tombstone. `final` is what tells the two apart,
  //: and it cannot loop: the retry always passes true.
  const fill = (final) => {
    const found = window.boardEmbedFill?.(box, ref, final); //: there once `boardEmbed` is loaded, below
    if (found) {
      //: It is here after all, so a later deletion gets its own forced look
      //: rather than inheriting this one's answer.
      boardEmbedForced.delete(ref.id);
      return;
    }
    if (final) return;
    //: A reference a forced refresh has already failed to find is not asked
    //: about again: without this, every re-render of a note holding a dead
    //: object would walk `/whiteboard/boards` from the top.
    let walk = boardEmbedForced.get(ref.id);
    if (walk === true) {
      fill(true);
      return;
    }
    //: **A walk still in flight is waited on, not read as an answer.** The
    //: list re-renders a note a few milliseconds after drawing it (a second
    //: `loadEntries`, a poll), and that second card used to find the id
    //: already marked, skip the wait and write the tombstone while the
    //: walk that would have found the board was still on the wire; the first
    //: card, the one that was waiting, had already left the page. Measured
    //: (`noteobject.js`): a board made a second earlier drawn as "no longer
    //: in your notebook" in the note that holds it, every run.
    if (!walk) {
      walk = loadMapBoardIndex(true)
        .catch(() => null)
        .then(() => {
          boardEmbedForced.set(ref.id, true);
        });
      boardEmbedForced.set(ref.id, walk);
    }
    walk.then(() => fill(true));
  };
  //: The card's fill (`boardEmbedFill`, board-embed.js) is lazy, for the boot gzip.
  ensureModule("boardEmbed").then((ok) => ok && fill(false));
  return box;
}

//: The part of a note a link's `#` names: `^id` its one block (a list item is a block), a heading its section, "" all of it.
//: Null when the note has no such part.
function noteSection(text, part = "") {
  const words = stripFrontmatter(text);
  if (!part) return stripBlockIds(words);
  const lines = words.split("\n");
  const level = (line) => /^(#{1,6})\s/.exec(line)?.[1].length || 0;
  if (part.startsWith("^")) {
    const at = lines.findIndex((line) => line.trimEnd().endsWith(` ${part}`) || line.trim() === part);
    if (at < 0) return null;
    //: An id on a line of its own names what stands above it (a list, a table).
    let end = at;
    if (lines[at].trim() === part) {
      while (end > 0 && !lines[end - 1].trim()) end -= 1;
      end -= 1;
    }
    let from = end;
    const own = lines[at].trim() !== part && /^\s*(?:[-*+]|\d+[.)])\s/.test(lines[at]);
    while (!own && from > 0 && lines[from - 1].trim() && !level(lines[from - 1])) from -= 1;
    return stripBlockIds(lines.slice(Math.max(0, from), end + 1).join("\n"));
  }
  const wanted = part.split("#").pop().trim().toLowerCase();
  const at = lines.findIndex((line) => level(line) && line.replace(/^#+\s+/, "").trim().toLowerCase() === wanted);
  if (at < 0) return null;
  const next = lines.findIndex((line, i) => i > at && level(line) && level(line) <= level(lines[at]));
  return stripBlockIds(lines.slice(at, next < 0 ? undefined : next).join("\n").trim());
}

// A `.note-embed` element for `![[name]]`.
mdEmbedElement.draw = (name, depth) => {
  //: **A board or a map is not text to transclude, it is a picture** (INBOX
  //: 309). Everything else a note can embed is words, and the card below
  //: renders those words inline; a whiteboard has no words to inline, so
  //: this branch draws the same miniature the Library and the dashboard
  //: draw and makes it the way in.
  //:
  //: Both spellings land here, because both already exist in real notes:
  //: `![[board:12|House jobs]]`, which the "/" menu writes, and a plain
  //: `![[House jobs]]` that happens to name a board, which `resolveWikiTarget`
  //: has resolved to a board since the map chips were built and which this
  //: function then rendered as "Nothing called House jobs yet" (measured on
  //: 8793 before this change: the embed of a live board claimed it did not
  //: exist).
  const ref = boardEmbedRef(name);
  const named = ref ? null : resolveWikiTarget(name);
  if (ref) return boardEmbedElement(ref);
  const file = noteFileElement(name, true); // `![[plan.png]]` on a line of its own
  if (file) return file;
  if (named && named.kind === "board") {
    return boardEmbedElement({
      id: named.entry.id,
      title: named.entry.title || String(name || "").trim(),
      map: named.entry.type !== "board",
    });
  }

  const box = document.createElement("div");
  box.className = "note-embed";

  const head = document.createElement("p");
  head.className = "note-embed-head";
  const marker = document.createElement("i");
  marker.className = "ph ph-paperclip";
  marker.setAttribute("aria-hidden", "true");
  //: The note it came from is one press away; anything else is only named.
  if (named?.kind === "note") renderNoteInline(head.appendChild(marker).parentElement, ` [[${name}]]`, []);
  else head.append(marker, document.createTextNode(` Embedded: ${name}`));
  box.appendChild(head);

  const body = document.createElement("div");
  body.className = "note-embed-body";
  const target = named;
  if (depth >= MD_MAX_DEPTH) {
    // A embeds B embeds A. The cap is what stops that hanging the tab, and
    // saying so beats rendering nothing and looking like a bug.
    body.textContent = "…(embedded too deep to show)";
  } else if (target && target.kind === "note") {
    const draw = (content) => {
      const part = noteSection(content, target.heading);
      const outer = mdEmbedElement.depth;
      mdEmbedElement.depth = depth + 1;
      try {
        renderMarkdown(body, part ?? "", depth + 1);
        wikiLinks.layer?.(body);
      } finally {
        mdEmbedElement.depth = outer;
      }
      if (part === null) body.textContent = "That part is not in the note any more.";
    };
    //: A clipped row holds the first 300 characters: the block may be past them.
    if (!target.entry.content_truncated) draw(target.entry.content || "");
    else fullEntry(target.entry.id).then((whole) => draw(whole.content || ""), () => draw(target.entry.content || ""));
  } else if (target && target.kind === "document") {
    // Documents have no content in the list payload (routes_documents._summary),
    // so this is a way in rather than an inline copy. See renderMarkdown's own
    // note on why a fetch does not belong in this path.
    body.appendChild(mdDocumentCard(target.doc, name));
  } else {
    body.textContent = `Nothing called \u{201C}${name}\u{201D} yet.`;
    //: A recording or a file the index has not loaded yet is swapped in when it arrives (documents-embeds.js).
    (window.docEmbedFill || noteRecording)(body, name, { keep: true });
  }
  box.appendChild(body);
  return box;
};

//: The file on this note that `[[name]]` or `![[name]]` names, drawn in place or as a link, or null. A folder or a page
//: around the name (`files/plan.pdf#page=2`) is not the name.
function noteFileElement(name, shown, label = "") {
  const file = noteFileElement.find(name, renderNoteInline.files);
  if (!file) return null;
  if (!shown) {
    const link = document.createElement("button");
    link.type = "button";
    link.className = "wiki-link wiki-file";
    link.textContent = label || wikiLinkLabel(name);
    link.title = `Open “${file.filename}”`;
    link.addEventListener("click", (event) => {
      event.stopPropagation();
      attachmentAction("open", { name: file.filename, url: `/files/${file.id}`, size: file.size }, link);
    });
    return link;
  }
  if (!file.is_image) return fileCard(file.filename, `/files/${file.id}`, file.size);
  const img = Object.assign(document.createElement("img"), { className: "entry-inline-image", alt: file.filename });
  attachmentObjectUrl(file).then((src) => (img.src = src), () => img.replaceWith(file.filename));
  img.addEventListener("click", (event) => {
    event.stopPropagation();
    openLightbox([{ filename: file.filename, about: `/files/${file.id}`, getUrl: () => attachmentObjectUrl(file) }], 0);
  });
  return img;
}

noteFileElement.find = (name, files) => {
  const wanted = String(wikiLinkTarget(name)).split("#")[0].split("/").pop().trim().toLowerCase();
  return (wanted && files?.find((f) => f.filename.toLowerCase() === wanted)) || null;
};

//: The same for the address in `![The gate](pics/my%20gate.png "At dusk")`, a path beside the note in the app it came
//: from: the words stay as they were written, and the file on this note is what they show. Null for an address of any other kind.
noteFileElement.beside = (address, files) => {
  if (!address || !files) return null;
  const path = address.trim().replace(/^<([^<>]+)>.*$/, "$1").replace(/\s+(?:"[^"]*"|'[^']*')$/, "");
  if (/^(?:[a-z][a-z\d+.-]*:|\/|#)/i.test(path)) return null;
  let plain = path;
  try {
    plain = decodeURIComponent(path);
  } catch {
    //: a percent sign in a file's name
  }
  return noteFileElement.find(plain, files) || noteFileElement.find(path, files);
};

//: What a picture or a link in the words is when its address is a file of the note's own: the file's address in this
//: app for a picture, the element for anything else, or null.
noteFileElement.own = (picture, link, words) => {
  const file = noteFileElement.beside(picture || link, renderNoteInline.files);
  if (!file) return null;
  return picture && file.is_image ? `/files/${file.id}` : noteFileElement(file.filename, picture, words);
};

//: The files of `files` that a note's words draw where they are named, by id.
noteFileElement.drawn = (words, files) => {
  const named = [...words.matchAll(/!\[\[([^\]\n]+)\]\]/g)].map((m) => noteFileElement.find(m[1], files));
  const beside = [...words.matchAll(/!\[[^\]\n]*\]\(([^)\n]+)\)/g)].map((m) => files.find((f) => m[1].trim() === `/files/${f.id}`) || noteFileElement.beside(m[1], files));
  return new Set([...named, ...beside].filter(Boolean).map((f) => f.id));
};

// The inline half: [[wiki links]], emphasis, and search-term highlighting.
// Appends to `parent`; does not clear it.
function renderNoteInline(element, text, terms) {
  let cursor = 0;
  for (const match of text.matchAll(wikiLinks.pattern)) {
    const name = match[1].trim();
    //: `![[cell.png]]` names a file on this note: drawn in place, not offered as a note to create (L-general-4630).
    //: `[[quotes.csv]]` names one too, and opens it. Any other `![[name]]` is a note or a board, drawn in place.
    const shown = text[match.index - 1] === "!";
    const drawn = noteFileElement(name, shown) || (shown && mdEmbedElement(name, 0));
    const upTo = match.index - (shown ? 1 : 0);
    if (upTo > cursor) {
      const span = document.createElement("span");
      renderInlineMarkdown(span, text.slice(cursor, upTo), terms);
      element.appendChild(span);
    }
    if (drawn) {
      element.appendChild(drawn);
      cursor = match.index + match[0].length;
      continue;
    }
    //: **A link that names a map draws as a map chip** (MINDMAP_PLAN.md §5
    //: item 12: "note bodies"). Resolved here rather than on click, which is
    //: what every other kind still does, because the *shape* of the control
    //: depends on the answer: a chip carries the map's icon and node count,
    //: and neither can be decided after the element is already on screen.
    //: One `find` over `allEntries` per wiki link, on a list that is already
    //: in memory: the same lookup the click handler was doing anyway.
    const mapTarget = resolveWikiTarget(name);
    if (mapTarget && mapTarget.kind === "board") {
      const board = mapBoardById(mapTarget.entry.id) || {
        id: mapTarget.entry.id,
        title: name,
        type: "map",
      };
      element.appendChild(mapChip(board));
      cursor = match.index + match[0].length;
      continue;
    }
    const link = document.createElement("button");
    link.type = "button";
    link.className = "wiki-link";
    link.dataset.wiki = name;
    const label = wikiLinkLabel(name);
    link.textContent = label;
    link.title = mapTarget?.kind === "person" ? `Open ${label}` : mapTarget?.kind === "document" ? `Open the document “${label}”` : `Go to the note starting “${wikiLinkShown(wikiLinkTarget(name))}”`;
    const follow = (event) => {
      event.stopPropagation();
      const target = resolveWikiTarget(name);
      //: Ctrl+click and middle-click open it in a window of its own, to read two side by side (L-general-4638).
      const address = target?.kind === "note" ? `#/notes/${target.entry.id}` : target?.kind === "document" ? `#/docs/${target.doc.id}` : "";
      if (address && (event.ctrlKey || event.metaKey || event.button === 1)) {
        event.preventDefault();
        window.open(location.pathname + address, "_blank", "noopener");
        return;
      }
      if (event.button) return;
      const from = Number(event.target.closest?.("li[data-id]")?.dataset.id) || 0; //: the card the link sits on
      if (target && target.kind === "note") flashEntry(target.entry.id, { from }).then(() => target.heading && wikiLinks.showHeading(target));
      else if (target && target.kind === "board") openWhiteboardBoard(target.entry.id);
      else if (target && target.kind === "document") switchTab("documents").then(() => openDocument(target.doc.id)).then(() => target.heading && wikiLinks.showHeading(target));
      else if (target) openMention(name);
      // Nothing by that name yet, offer to make it rather than dead-ending.
      // A link you typed on purpose is the clearest possible statement that
      // the thing should exist; making the user go and create it by hand, then
      // come back, is the friction this removes.
      else offerToCreateWikiTarget(name);
    };
    link.addEventListener("click", follow);
    link.addEventListener("auxclick", follow);
    element.appendChild(link);
    //: A link to nothing says so and offers the note (audit 1029 N22).
    if (!mapTarget) appendMissingLinkChip(element, name);
    cursor = match.index + match[0].length;
  }
  if (cursor < text.length) {
    const span = document.createElement("span");
    renderInlineMarkdown(span, text.slice(cursor), terms);
    element.appendChild(span);
  }
}

//: **The note links of a text `renderMarkdown` drew**, which leaves `[[ ]]` as typed: a note opened on the Timeline, in the
//: bin or under a chat step showed the brackets where its card shows a link. `make` draws one (`renderNoteInline`); code keeps its own.
//: An embed's `!` goes with its link when this layer draws it: a picture inside a sentence was "!" and a link.
wikiLinks.layer = (container, make) => {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.nodeValue.search(wikiLinks.pattern) < 0 || node.parentElement?.closest("code, pre, a, button") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  const found = [];
  while (walker.nextNode()) found.push(walker.currentNode);
  for (const node of found) {
    const parts = document.createDocumentFragment();
    let cursor = 0;
    for (const match of node.nodeValue.matchAll(wikiLinks.pattern)) {
      const mark = !make && node.nodeValue[match.index - 1] === "!" ? "!" : "";
      parts.append(node.nodeValue.slice(cursor, match.index - mark.length));
      if (make) make(parts, match[0], match[1].trim());
      else renderNoteInline(parts, mark + match[0], []);
      cursor = match.index + match[0].length;
    }
    parts.append(node.nodeValue.slice(cursor));
    node.replaceWith(parts);
  }
};

//: **The Filter menu's pickers** (L-general-4602): each writes the word the box already reads, so the box shows what is
//: on, and Save this filter keeps the picks.
showNotesFilter.menu = () => {
  const box = $("note-search");
  const picks = {
    category: [/(?<!\S)(?:category|cat|in):("[^"]*"|\S*)/gi, (v) => `cat:"${v}"`],
    tag: [/(?<!\S)(?:tag:|#)("[^"]*"|\S*)/gi, (v) => (/\s/.test(v) ? `tag:"${v}"` : `tag:${v}`)],
    date: [/(?<!\S)after:(\S*)/gi, (v) => `after:${v}`],
    kind: [/(?<!\S)kind:(\S*)/gi, (v) => `kind:${v}`],
    file: [/(?<!\S)has:(file)(?!\S)/gi, () => "has:file"],
    favourite: [/(?<!\S)is:(favou?rites?|pinned|starred)(?!\S)/gi, () => "is:favourite"],
  };
  const listed = allEntries.filter(noteListed);
  const names = { category: listed.map((e) => e.category), tag: listed.flatMap((e) => e.tags || []) };
  for (const [key, [word, write]] of Object.entries(picks)) {
    const control = $(`filter-${key}`);
    if (names[key]) control.replaceChildren(control.options[0], ...[...new Set(names[key].filter(Boolean))].sort((a, b) => a.localeCompare(b)).map((n) => new Option(n, n)));
    const now = [...box.value.matchAll(word)][0]?.[1].replace(/"/g, "").toLowerCase();
    if (control.type === "checkbox") control.checked = now !== undefined;
    else control.value = [...control.options].find((o) => o.value.toLowerCase() === now)?.value || "";
    control.onchange = () => {
      const on = control.type === "checkbox" ? control.checked : control.value;
      const rest = box.value.replace(word, "").replace(/\s+/g, " ").trim();
      box.value = [rest, on ? write(control.value) : ""].filter(Boolean).join(" ");
      box.dispatchEvent(new Event("input"));
    };
  }
};

//: **A map as a chip**: its icon, its title and how many nodes it holds, and
//: pressing it opens the map. The one control every surface uses to refer to a
//: map in passing: a note body, the timeline, a dashboard row, the chat
//: transcript.
//:
//: A `<button>`, not a link: opening a map is a tab switch plus a board load
//: (`openWhiteboardBoard` does both), not a navigation this app has a URL for.
//: `.map-chip` sits on `.chip`, the app's own recipe, so it inherits the chip
//: height, radius and hover state rather than inventing a fourth pill shape.
//:
//: `board` may be as little as `{id, title}`, the chat transcript has an id
//: and a label and nothing else. The count line is simply omitted then, rather
//: than the chip refusing to draw or claiming "0 nodes".
//:
//: **`interactive: false` draws the same chip as a `<span>` with no handler**,
//: for the one context where the thing around it is already the control: the
//: dashboard's board rows are `role="button"` list items, and a `<button>`
//: inside one is a nested interactive control, two tab stops that do the same
//: thing, which is worse for a keyboard user than no chip at all. The chip is
//: identical to look at either way; only the element and the listener differ.
function mapChip(board, { onOpen = null, count = true, interactive = true } = {}) {
  const chip = document.createElement(interactive ? "button" : "span");
  if (interactive) chip.type = "button";
  chip.className = "chip map-chip";
  const isMap = board?.type !== "board";
  const title = board?.title || "Untitled map";
  setLabel(chip, `${isMap ? "ph:tree-structure" : "ph:squares-four"} ${title}`);
  const known = board && (board.object_count != null || board.node_count != null);
  if (count && known) {
    const meta = document.createElement("span");
    meta.className = "map-chip-count";
    meta.textContent = mapCountLabel(board);
    chip.appendChild(meta);
  }
  chip.title = known
    ? `${title}: ${mapCountLabel(board)}${interactive ? ". Press to open it." : ""}`
    : interactive
      ? `Open “${title}”`
      : title;
  if (interactive) {
    chip.addEventListener("click", (event) => {
      event.stopPropagation();
      if (onOpen) onOpen(board);
      else openWhiteboardBoard(board?.id ?? null);
    });
  }
  return chip;
}

// "" → null (AI decides); "__new__" → ask for a name; else the value.
// Returns undefined when the user cancels the prompt.
async function resolveCategoryChoice(select) {
  if (select.value === "") return null;
  if (select.value !== "__new__") return select.value;
  // promptDialog resolves to trimmed text, or "" for cancel: one shape for
  // both, so there is no null to check the way window.prompt needed.
  const name = await promptDialog("Name for the new category", "", { confirmLabel: "Create", check: categoryNameProblem });
  return name || undefined;
}

//: Swap every `staged:<key>` for the url its upload produced. A pure string
//: function on purpose: it is the step that decides what gets *saved*, so it
//: is the step worth being able to test on its own.
function rewriteStagedUrls(content, urlByKey) {
  let out = content;
  for (const [key, url] of Object.entries(urlByKey)) {
    out = out.split(stagedImageUrl(key)).join(url);
  }
  return out;
}

//: The chip beside a link that found nothing. While private notes are locked every such link says the same, whatever
//: its name, so the screen never says whether a private note has it (audit 1222 b1).
function appendMissingLinkChip(element, name) {
  if (!String(wikiLinkTarget(name)).trim() || wikiPrivateTarget(name)) return;
  const locked = offerToCreateWikiTarget.unread();
  element.appendChild(chip(locked ? "Unlock to check" : "Create", "", (event) => { event.stopPropagation(); offerToCreateWikiTarget(name); }));
}

//: A `[[Note#Heading]]`'s heading, brought into view once open. Here with its one caller, which keeps it out of boot.
wikiLinks.showHeading = ({ kind, entry, heading }) => {
  const same = (text) => text.trim().toLowerCase() === heading.toLowerCase();
  if (kind === "note") return [...document.querySelectorAll(`[data-id="${entry.id}"] :is(h1,h2,h3,h4,h5,h6)`)].find((h) => same(h.textContent))?.scrollIntoView({ block: "center" });
  const lines = window.docText().split("\n");
  const at = lines.findIndex((line) => /^#{1,6}\s/.test(line) && same(line.replace(/^#+\s+/, "")));
  if (at < 0) return;
  const offset = lines.slice(0, at).join("\n").length + (at ? 1 : 0);
  window.docSurface().focus(), window.docSurface().setSelectionRange(offset, offset);
};

//: The headings a `[TOC]` lists, outside code fences, as level and text.
function mdTocEntries(text) {
  const entries = [];
  let fenced = false;
  for (const line of String(text || "").split("\n")) {
    if (MD_CODE_FENCE.test(line)) fenced = !fenced;
    const heading = !fenced && /^(#{1,6})\s+(.*\S)/.exec(line);
    //: A comment, an index mark and a block's `^id` are not the heading's words.
    if (heading) entries.push({ level: heading[1].length, text: heading[2].replace(/%%.*?%%|(\s+(#+|\^[\w-]+))+$/g, "").trim() });
  }
  return entries;
}

// Mirrors manager.extract_title's own rule (the first non-blank line, and
// only that line) so the body shown under a title never repeats it, called
// only when the backend has already said this note has a title, so this
// never has to decide on its own whether a line "looks like" a heading.
function bodyWithoutTitleLine(content) {
  const lines = stripFrontmatter(content).split("\n");
  let i = 0;
  while (i < lines.length && lines[i].trim() === "") i++;
  if (i >= lines.length) return content;
  lines.splice(i, 1);
  //: Every blank line after the title, not one: a second left the clamped
  //: preview with nothing but its "..." (INBOX 458).
  while (lines[i] !== undefined && lines[i].trim() === "") lines.splice(i, 1);
  return lines.join("\n");
}

//: Said before the server would cut it (L-general-10303): every box that names a category asks here.
function categoryNameProblem(name) {
  const max = prefs.limits.category_name_max;
  //: Counted as the server keeps it (`clean_category_name`): code points, with spacing collapsed.
  const length = [...name.replace(/\s+/g, " ").trim()].length;
  return length > max ? `A category name is ${max} characters at most; this one is ${length}.` : "";
}
