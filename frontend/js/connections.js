// connections.js: the Connections sheet and the rows the Notes column shares
// with it. A lazy piece (lazy-entries.js LAZY_MODULES), moved out of menus.js on
// 2026-10-10 (INBOX 784) to keep the boot scripts under their gzip total when
// the rows became a list: boot code reaches `openConnections` through
// LAZY_ENTRY_POINTS, and the Notes column (notes-list.js) loads it before it
// draws. `docBacklinkContext` stays in menus.js, which a document's panel shares.

// The Connections block (REDESIGN.md §R7.3 item 1), for a note or a document.
// `kind` is the API prefix ("entries" or "documents"). Direction is kept: "this
// points at that" and "that points at this" are different facts.
async function openConnections(kind, id, subject) {
  const overlay = $("connections-overlay");
  const list = $("connections-list");
  const status = $("connections-status");
  status.classList.remove("error");
  setLabel(status, "ph:spin Loading connections…");
  list.replaceChildren();
  $("connections-subject").textContent = subject || "";
  overlay.classList.remove("hidden");
  //: "Open in the sidebar" is the same answer drawn as the Notes column, so it
  //: is offered where that column fits (a note, on a window wide enough).
  const dock = $("connections-dock");
  dock.dataset.id = kind === "entries" ? String(id) : "";
  dock.classList.toggle("hidden", !(kind === "entries" && typeof notesRailWide !== "undefined" && notesRailWide.matches));
  $("connections-close").focus();
  const mine = (openConnections.drawn = {});

  let data;
  try {
    data = kind === "entries" ? await buildConnectionGroups.read(id) : await apiJson(`/${kind}/${id}/connections`);
  } catch (error) {
    status.classList.add("error");
    status.textContent = error.message;
    return;
  }
  status.textContent = "";
  if (kind === "entries" && (await lazyScript("/js/note-again.js"))) {
    const again = await noteAgain(id, ({ id: other }) => (overlay.classList.add("hidden"), flashEntry(other)));
    if (again) list.append(again);
  }

  const beforeOpen = () => overlay.classList.add("hidden");
  const shown = buildConnectionGroups(list, kind, { ...data, similar: null }, beforeOpen);
  if (kind === "entries") {
    return buildConnectionGroups.addSimilar(list, data, { shown, beforeOpen, current: () => openConnections.drawn === mine });
  }
  if (!shown) {
    const empty = document.createElement("p");
    empty.className = "muted empty-line";
    empty.textContent = "Nothing is joined to this document yet. Attach a note or a reference to it.";
    list.appendChild(empty);
  }
}

//: Rows whose titles collide get a second cue: the category, else the day,
//: else day and time, else the note's number. Pure, tested in node
//: (tests/test_connection_row_cues.py).
function connectionRowCues(rows) {
  const byTitle = new Map();
  for (const r of rows) {
    const key = r.is_private ? "\u0000private" : String(r.preview || "").trim().toLowerCase();
    if (!byTitle.has(key)) byTitle.set(key, new Map());
    byTitle.get(key).set(r.id, r);
  }
  const when = (iso, withTime) => {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    //: The year only when it is not this one: a cue has to fit beside a
    //: title in a 17rem column.
    const thisYear = d.getFullYear() === new Date().getFullYear();
    const day = d.toLocaleDateString(undefined, thisYear
      ? { day: "numeric", month: "short" }
      : { day: "numeric", month: "short", year: "numeric" });
    return withTime ? `${day}, ${d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() })}` : day;
  };
  //: The first of these that tells every note in the clash apart wins; the
  //: note's own number is the last resort, because two notes written in the
  //: same minute in the same category are otherwise identical to a reader.
  const ladder = [
    (n) => n.category || "",
    (n) => when(n.created_at, false),
    (n) => when(n.created_at, true),
    (n) => [n.category, when(n.created_at, true), `note ${n.id}`].filter(Boolean).join(", "),
  ];
  const cues = new Map();
  for (const group of byTitle.values()) {
    if (group.size < 2) continue;
    const notes = [...group.values()];
    for (const cueOf of ladder) {
      const labels = notes.map(cueOf);
      if (labels.every(Boolean) && new Set(labels).size === notes.length) {
        notes.forEach((n, i) => cues.set(n.id, labels[i]));
        break;
      }
    }
  }
  return cues;
}

//: GRAPH_PLAN KG1: `/entries/{id}/backlinks` folded into a note's connections.
//: An incoming note row gains the sentence that links it; the text-only
//: "Mentions it" rows give way to the Unlinked mentions group, which says the
//: same with its sentence and a Link button.
function withBacklinks(data, back, id) {
  if (!data || !back) return data;
  const context = new Map();
  for (const row of back.links || []) if (row.kind === "note" && !context.has(row.id)) context.set(row.id, row);
  const incoming = (data.incoming || []).filter((r) => !(r.link_id == null && r.reason === "Mentions it"));
  return { ...data, incoming, mentions: back.mentions || [], backlinkContext: context, subjectId: id };
}

//: One click: the server checks the span still says the name, rewrites it to
//: [[the words]] and saves through the source's own route (409 if it moved).
async function linkNoteMention(subjectId, row, button) {
  button.disabled = true;
  try {
    //: The source's text is read before and after, because the server rewrites
    //: it in place and Undo puts the old words back (INBOX 898).
    const sourcePath = row.kind === "note" ? `/entries/${row.id}` : `/documents/${row.id}`;
    const textBefore = (await apiJson(sourcePath).catch(() => null))?.content;
    await apiJson(`/entries/${subjectId}/mentions/link`, {
      method: "POST",
      body: JSON.stringify({ kind: row.kind, id: row.id, start: row.start, end: row.end }),
    });
    const textAfter = (await apiJson(sourcePath).catch(() => null))?.content;
    const said = voiceLine("done", `Linked from ${row.title}`);
    if (typeof textBefore === "string" && typeof textAfter === "string" && textBefore !== textAfter) {
      const redraw = () => (row.kind === "note" ? refreshEntries([row.id]) : undefined);
      offerUndo.shown(await pushRequestUndo(`Linked a mention in ${row.title}`, sourcePath, "PUT", { content: textBefore }, { content: textAfter }, redraw), said);
    } else toast(said);
  } catch (error) {
    toast(error.message, true);
  }
  if (row.kind === "note") await refreshEntries([row.id]);
  renderNotesRail();
  if (!$("connections-overlay").classList.contains("hidden")) openConnections("entries", subjectId, $("connections-subject").textContent);
}

//: The Link on a similar note: the pair is joined, and the column or the sheet shows it under "This note links to".
buildConnectionGroups.linkSimilar = async function (subjectId, otherId, button) {
  button.disabled = true;
  const redraw = async () => {
    renderNotesRail();
    if ($("connections-overlay").classList.contains("hidden")) return;
    //: Drawn again where it was read: the list grew by the row just linked, and does not go back to its top.
    let pane = $("connections-list");
    while (pane.parentElement && pane.scrollHeight <= pane.clientHeight + 1) pane = pane.parentElement;
    const at = pane.scrollTop;
    await openConnections("entries", subjectId, $("connections-subject").textContent);
    pane.scrollTop = at;
  };
  try {
    const made = await apiJson(`/entries/${subjectId}/links`, { method: "POST", body: JSON.stringify({ target_id: otherId }) });
    offerUndo.shown(await pushLinkCreateUndo(subjectId, otherId, made, { target_id: otherId }, undefined, redraw), voiceLine("done", "Linked"));
    await refreshEntries([subjectId, otherId]);
    await redraw();
  } catch (error) {
    button.disabled = false;
    toast(error.message || voiceLine("failed", "link those notes"), true);
  }
};

//: What a note is joined to and what mentions it, as the one answer the sheet and the column draw. `similar` is a read of its own,
//: still on its way: the links are never kept waiting for it.
buildConnectionGroups.read = async function (id) {
  const quiet = (path) => apiJson(`/entries/${id}/${path}`, { silent: true }).catch(() => null);
  const similar = quiet("related");
  const [links, back] = await Promise.all([apiJson(`/entries/${id}/connections`, { silent: true }), quiet("backlinks")]);
  const data = { ...withBacklinks(links, back, id), subjectId: id };
  //: A note already in the answer (it says this one's name) is not offered a second time.
  const there = new Set([...(data.outgoing || []), ...(data.incoming || []), ...(data.mentions || []).filter((m) => m.kind === "note")].map((n) => n.id));
  return { ...data, similar: similar.then((rows) => (rows || []).filter((n) => !there.has(n.id))) };
};

//: The similar notes under everything else, or the empty line when there is nothing at all. `current` is false once the list is
//: another note's.
buildConnectionGroups.addSimilar = async function (list, data, { shown, beforeOpen, current }) {
  const similar = await data.similar;
  if (!current()) return;
  if (buildConnectionGroups(list, "entries", { similar, subjectId: data.subjectId, open: data.open }, beforeOpen) || shown) return;
  const empty = document.createElement("p");
  empty.className = "muted empty-line";
  empty.textContent = "Nothing is joined to this note yet. Link it to another note, attach it to a document, or drop it on a whiteboard.";
  list.appendChild(empty);
};

//: A note that says the same things (`/entries/{id}/related`): what the two share is its subline, and Link joins them.
buildConnectionGroups.similarRow = function (subjectId, other, row, open = flashEntry) {
  const name = noteNamePlain(stripFrontmatter(other.content)) || "A note";
  const item = row(`ph:note ${name}`, `Open this note${other.link_reason ? `\n${other.link_reason}` : ""}`, () => open(other.id), other.link_reason || "");
  const foot = document.createElement("div");
  foot.className = "doc-backlink-foot";
  const link = smallButton("ph:link Link", `Link this note to “${name}”`, () => buildConnectionGroups.linkSimilar(subjectId, other.id, link));
  link.classList.add("doc-backlink-action");
  foot.appendChild(link);
  const both = document.createDocumentFragment();
  both.append(item, foot);
  return both;
};

//: **One list row** (INBOX 784, the owner: "redesign Connections ... as a list
//: recipe"): a glyph, the title, and a muted subline (the kind, the category
//: or day, the reason it is listed) in one quiet button with a tint on hover,
//: never a bordered button per row. The sheet, the Notes rail and the rail's
//: forgotten notes all draw it here. `sub` is plain text, or
//: `{ fact, category, why }`: "Linked · Work", the category wearing its mark;
//: `why`, whole and right under the title, is what makes the link worth opening (`entry/link_worth.py`).
function connectionRowEl(icon, name, title, sub, onOpen) {
  const item = document.createElement("button");
  item.type = "button";
  item.className = "connection-row";
  item.title = title;
  const glyph = document.createElement("i");
  glyph.className = `ph ph-${icon.replace(/^ph:/, "")} connection-row-icon`;
  glyph.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "connection-row-text";
  const label = document.createElement("span");
  label.className = "connection-row-title";
  label.textContent = name;
  text.appendChild(label);
  const { fact, category: named, why } = typeof sub === "string" ? { fact: sub } : sub || {};
  const category = named === "Uncategorised" ? "" : named; //: no category is nothing to say on every row
  if (why) text.appendChild(Object.assign(document.createElement("span"), { className: "connection-row-why", textContent: why }));
  if (fact || category) {
    const line = document.createElement("span");
    line.className = "connection-row-cue";
    line.append(fact && category ? `${fact} · ` : fact || "", ...(category ? [categoryMark(category), category] : []));
    text.appendChild(line);
  }
  item.append(glyph, text);
  item.addEventListener("click", onOpen);
  return item;
}

//: The groups for the sheet and the Notes rail (one builder, so they agree);
//: `beforeOpen` is what leaving means; returns the rows drawn. Each group is
//: [heading, rows, row builder, tally word (a string, or [one, many])], as data so none loses its keyboard handling.
function buildConnectionGroups(list, kind, data, beforeOpen = () => {}) {
  const groups =
    kind === "entries"
      ? [
          ["ph:arrow-up-right This note links to", data.outgoing, noteRow, "out"],
          ["ph:arrow-down-left Notes that link here", data.incoming, (l) => withContext(noteRow(l), data.backlinkContext?.get(l.id)), "in"],
          ["ph:link-break Mentioned, not linked", data.mentions, mentionRow, "unlinked"],
          //: Says who: "Also about Priya", "Also about Priya and Sam".
          [`ph:user Also about ${[...new Set((data.same_person || []).map((r) => r.name))].join(" and ")}`, data.same_person, noteRow, ["same person", "same person"]],
          ["ph:file-text In these documents", data.documents, docRow, ["document", "documents"]],
          ["ph:squares-four On these boards and maps", data.boards, boardRow, ["board", "boards"]],
          ["ph:image Files it uses", data.files, fileRow, ["file", "files"]],
          ["ph:users People and projects it names", data.names, nameRow, ["name", "names"]],
          ["ph:hash Numbers you keep", data.numbers, numberRow, ["number", "numbers"]],
          ["ph:approximate-equals Similar, not linked", data.similar, (other) => buildConnectionGroups.similarRow(data.subjectId, other, row, data.open), "similar"], //: drawn after the rest (`addSimilar`)
        ]
      : [
          ["ph:note Notes attached", data.notes, noteRow, ["note", "notes"]],
          ["ph:bookmark-simple References", data.bookmarks, bookmarkRow, ["reference", "references"]],
          ["ph:image Files it uses", data.files, fileRow, ["file", "files"]],
        ];

  function row(label, title, onOpen, sub = "") {
    const [icon, ...words] = label.split(" ");
    return connectionRowEl(icon, words.join(" "), title, sub, () => {
      beforeOpen();
      onOpen();
    });
  }
  //: Two rows whose titles collide carry a quiet second cue
  //: (`connectionRowCues`); the rest carry none.
  const noteRows = kind === "entries"
    ? [...(data.outgoing || []), ...(data.incoming || [])]
    : [...(data.notes || [])];
  const cues = connectionRowCues(noteRows);
  function noteRow(link) {
    // A private note contributes the fact of the connection and not its
    // words: the server sends "Private note" as the preview, and the flag
    // is what lets this say so rather than showing a label that reads like
    // a real (empty-looking) note title.
    const label = link.is_private ? "ph:lock Private note" : `ph:note ${link.preview}`;
    const cue = cues.get(link.id);
    //: KG3: the link's kind, named from this end (an incoming row reads the
    //: inverse: "Has part").
    const kindName = link.link_label && link.link_type !== "related" ? link.link_label : "";
    //: The subline: the link's kind, then what tells this note apart (the
    //: category, or the day and time when two titles collide).
    const facts = [kindName, link.space_name ? `In ${link.space_name}` : "", cue].filter(Boolean).join(" · ");
    const sub = { fact: facts, category: cue ? "" : link.category, why: link.why };
    const tip = `Open this note${cue ? ` (${cue})` : ""}${kindName ? `\nKind: ${kindName}` : ""}`;
    return row(label, tip, () => (data.open || flashEntry)(link.id, { from: data.subjectId }), sub);
  }
  function withContext(item, context) {
    if (!context) return item;
    const both = document.createDocumentFragment();
    both.append(item, docBacklinkContext(context));
    return both;
  }
  function mentionRow(m) {
    const isDoc = m.kind === "document";
    const item = row(`${isDoc ? "ph:file-text" : "ph:note"} ${m.title}`, isDoc ? `Open “${m.title}”` : "Open this note", () =>
      isDoc ? openDocumentFromNote(m.id) : (data.open || flashEntry)(m.id, { from: data.subjectId }), isDoc ? "Document" : "Note"
    );
    const foot = document.createElement("div");
    foot.className = "doc-backlink-foot";
    const link = smallButton("ph:link Link", "Turn these words into a link to this note", () => linkNoteMention(data.subjectId, m, link));
    link.classList.add("doc-backlink-action");
    //: A name with a square bracket cannot be written as a [[link]] (the
    //: server says so per row): disabled with its reason on the title, as
    //: DESIGN.md asks of any disabled control, not a button that reports
    //: "Linked" and links nothing.
    if (m.linkable === false) {
      link.disabled = true;
      link.title = m.why || "Can't be written as a link";
    }
    foot.appendChild(link);
    const both = withContext(item, m);
    both.appendChild(foot);
    return both;
  }
  function docRow(doc) { return row(`ph:file-text ${doc.title}`, `Open “${doc.title}”`, () => openDocumentFromNote(doc.id), doc.file_type ? String(doc.file_type) : "Document"); }
  function boardRow(board) {
    // `kind` is "board" or "map" from the one reader the Referenced-by row
    // uses (INBOX 246): a map is a different surface and gets its own icon.
    const icon = board.kind === "map" ? "ph:tree-structure" : "ph:squares-four";
    return row(`${icon} ${board.title}`, `Open “${board.title}”`, () =>
      openWhiteboardBoard(board.id ?? null), board.kind === "map" ? "Mind map" : "Whiteboard"
    );
  }
  //: WORLD_CLASS B4: a name the note says opens its person or project page.
  function nameRow(entity) {
    const icon = { person: "ph:user", project: "ph:kanban", place: "ph:map-pin", organisation: "ph:buildings" }[entity.kind] || "ph:at";
    const kind = entity.kind ? entity.kind[0].toUpperCase() + entity.kind.slice(1) : "Name";
    return row(`${icon} ${entity.name}`, `Open the page for ${entity.name}`, () => openEntityPage(entity.id), kind);
  }
  //: A number written down again and again, with what this note says of it (kept-numbers.js).
  function numberRow(n) { return row(`ph:hash ${n.label}`, `Open every reading of ${n.label}`, () => ensureModule("inbox").then(() => openKeptNumbers(n.key)), `${n.said}, one of ${n.count}`); }
  function bookmarkRow(mark) {
    return row(`ph:bookmark-simple ${mark.title || mark.url}`, `Open ${mark.url}`, () =>
      window.open(safeHref(mark.url), "_blank", "noopener,noreferrer"), mark.url
    );
  }
  function fileRow(file) {
    const name = file.original_name || file.name;
    // `focusLibraryFile` (library.js) rather than the three steps this used
    // to take inline: the media view is two sub-tabs now, so which one to
    // click depends on whether the file is an image, and that decision
    // belongs in one place.
    const called = pictureName({ ...file, original_name: name });
    return row(`ph:image ${called}`, `Find “${called}” in the Library`, () =>
      focusLibraryFile(name, file.url || file.name), "File"
    );
  }

  let shown = 0;
  const counts = [];
  for (const [heading, rows, build, short] of groups) {
    if (!rows || !rows.length) continue;
    shown += rows.length;
    counts.push([heading, rows.length, short]);
    const section = document.createElement("div");
    section.className = "connection-group";
    const head = document.createElement("p");
    head.className = "connection-heading";
    setLabel(head, heading);
    const count = document.createElement("span");
    count.className = "connection-count";
    count.textContent = String(rows.length);
    head.appendChild(count);
    section.appendChild(head);
    const holder = document.createElement("div");
    holder.className = "connection-rows";
    for (const item of rows) holder.appendChild(build(item));
    section.appendChild(holder);
    list.appendChild(section);
  }
  //: The tally as chips at the top, from three kinds of thing up: each is the
  //: group's glyph and its count, and its name is the group's heading (so a
  //: screen reader hears "3 Files it uses"). Under three, "8 out, 1 in" sat
  //: right over two headings that end in 8 and 1.
  if (counts.length > 2) {
    list.prepend(buildConnectionGroups.stats(counts));
  }
  return shown;
}

//: The counts over the groups.
buildConnectionGroups.stats = (counts) => {
  const stats = document.createElement("div");
  stats.className = "connection-stats";
  for (const [heading, n, short] of counts) {
    const chip = document.createElement("span");
    chip.className = "chip chip-quiet";
    chip.title = heading.split(" ").slice(1).join(" ");
    //: A word that has a singular is a pair: "1 document", never "1 documents".
    setLabel(chip, `${heading.split(" ")[0]} ${n} ${Array.isArray(short) ? short[n === 1 ? 0 : 1] : short}`);
    stats.appendChild(chip);
  }
  return stats;
};


//: The Notes column's answer for one note, drawn.
async function drawNotesRail(entry, key) {
  const body = $("notes-rail-body");
  const seq = ++notesRailSeq;
  let answer = notesRailCache.get(key);
  if (!answer) {
    //: A note the scroll is only passing (the spy's pick, not a click) waits for the scroll to rest before its three routes are asked
    //: (L-general-508: 60 requests in a 30-step wheel): the newest draw bumps the sequence, so one that is not the newest afterwards never fetches.
    if (window.notesRailScrollPick === entry.id) {
      await new Promise((resolve) => setTimeout(resolve, 300));
      if (seq !== notesRailSeq) return;
    }
    answer = await drawNotesRail.joins(entry.id, flashEntry);
    if (answer.links) notesRailCache.set(key, answer);
  }
  if (notesRailWide.matches) await window.notesRailMark?.text(); // the note's own text, in the same frame
  if (seq !== notesRailSeq) return;
  body.removeAttribute("aria-busy");
  body.dataset.key = answer.links ? key : "";
  const pressed = document.activeElement?.closest(".note-again") && body.contains(document.activeElement) ? document.activeElement.title.split(":")[0] : "";
  body.replaceChildren();
  if (answer.again) {
    answer.again.again.show(entry.id);
    body.append(answer.again);
    //: An arrow pressed here opened this note: the same arrow of its own strip takes the focus back.
    if (pressed) [...answer.again.querySelectorAll("button")].find((button) => button.title.startsWith(pressed) && !button.disabled)?.focus({ preventScroll: true });
  }
  const count = $("notes-rail-count");
  if (!answer.links) {
    const failed = document.createElement("p");
    failed.className = "muted notes-rail-note";
    failed.textContent = "Couldn't read this note's connections.";
    body.appendChild(failed);
    count.textContent = "";
    count.hidden = true;
    return;
  }
  const shown = buildConnectionGroups(body, "entries", { ...answer.links, similar: null });
  //: One chip, the panel head's one fact: how many things this note is
  //: joined to.
  const linked = drawNotesRail.joined(answer.links, shown);
  count.textContent = linked === 1 ? "1 link" : `${linked} links`;
  //: "0 links" over a list of offers read as a contradiction; the
  //: empty line below says it once there is nothing at all (dog3-1026 row 14).
  count.hidden = !linked;
  await buildConnectionGroups.addSimilar(body, answer.links, { shown, current: () => seq === notesRailSeq });
}

//: How many things a note is joined to, of `shown` rows. Unlinked mentions are offers, not links, so they are not counted;
//: two notes that link to each other are one thing joined, as on the graph (87 here against its 69).
drawNotesRail.joined = function joinedCount(links, shown) {
  const to = new Set((links.outgoing || []).map((l) => l.id));
  const both = (links.incoming || []).filter((l) => to.has(l.id)).length;
  return shown - both - ["mentions", "numbers", "same_person"].reduce((sum, key) => sum + (links[key] || []).length, 0);
};

//: What one note is joined to, and its strip among notes of the same name: read for the Notes column and the phone's
//: note page. `open(id)` is where a turn of the strip goes.
drawNotesRail.joins = async (id, open) => {
  const [links, again] = await Promise.all([
    buildConnectionGroups.read(id).catch(() => null),
    lazyScript("/js/note-again.js").then((ok) => ok && noteAgain(id, (turn) => open(turn.id))),
  ]);
  return { links, again };
};

//: **On a phone the joined notes are under the note** (a blind tester, 2026-12-26: the other notes about one person were
//: four taps away, under a page mostly empty). Nothing joined draws nothing. `open(id)` shows another note in the page.
drawNotesRail.page = async (host, entry, leave, open) => {
  const { links, again } = await drawNotesRail.joins(entry.id, open);
  if (!host.isConnected || !(links || again)) return;
  if (again) host.append(again);
  if (!links) return;
  buildConnectionGroups(host, "entries", { ...links, similar: null, open }, leave);
  await buildConnectionGroups.addSimilar(host, { ...links, open }, { shown: true, beforeOpen: leave, current: () => host.isConnected });
};

