// graph-popup.js: search, node popup and link peek panels.
// Split out of graph.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **Walking the matches** (audit 1029 G11). Enter goes to the next match and
//: pans to it, Shift+Enter to the one before, both wrapping; the match is ringed
//: and named whatever else is dimmed (`gcHighlight`'s `current`), and said in
//: the page's polite region. Escape clears the search and the "similar notes"
//: highlight; on an empty box it is left alone, for whatever else listens.
function graphSearchStepIndex(at, dir, n) {
  if (!n) return -1;
  if (at < 0) return dir < 0 ? n - 1 : 0;
  return (at + dir + n) % n;
}

function graphPanToNode(node) {
  if (!graphSvg || !graphZoom || !graphMinimapFinite(graphDims.w, graphDims.h, node.x, node.y)) return;
  const k = d3.zoomTransform(graphSvg.node()).k;
  const target = d3.zoomIdentity.translate(graphDims.w / 2, graphDims.h / 2).scale(k).translate(-node.x, -node.y);
  //: Moved by hand as far as the settle fit is concerned (INBOX 792).
  if (typeof gcTab !== "undefined" && gcTab.svg === graphSvg) gcTab.userZoomed = true;
  graphGlide(graphSvg, graphZoom, "transform", [target], 300);
}

function graphSearchGo(dir) {
  const box = $("graph-search");
  const found = graphSearchRefresh(box.value.trim().toLowerCase());
  const at = graphSearchStepIndex(found.at, dir, found.list.length);
  if (at < 0) {
    announce("No matches.");
    return;
  }
  const node = found.list[at];
  found.at = at;
  found.current = node.id;
  //: The suggestions list sits over the map's left side; a jump is the end of typing.
  if (typeof searchSuggestHold === "function" && searchSuggestHold(box)) fillSearchSuggest();
  graphSearchRefresh(box.value.trim().toLowerCase());
  announce(`Match ${at + 1} of ${found.list.length}: ${node.preview}`);
  graphPanToNode(node);
  gcRequestDraw(gcTab, true);
  pickTraceEnd.searched(found.list);
}

function graphSearchClear() {
  //: A spotlight is part of the scene the canvas painted, so lifting one is a
  //: whole frame; a search alone is not.
  const spotlit = Boolean(graphHighlightIds);
  $("graph-search").value = "";
  graphHighlightIds = null;
  applyGraphHighlight(!spotlit);
  announce("Search cleared.");
}

function graphSearchKey(event) {
  if (event.isComposing) return;
  const box = $("graph-search");
  if (event.key === "Enter" && box.value.trim()) {
    event.preventDefault();
    graphSearchGo(event.shiftKey ? -1 : 1);
  } else if (event.key === "Escape" && (box.value || graphHighlightIds)) {
    event.preventDefault();
    event.stopPropagation();
    graphSearchClear();
  }
}

$("graph-search").addEventListener("keydown", graphSearchKey);

//: The header's identity line, the muted meta line under it, and the Save
//: gate all read the same entry, so they are filled from one place.
function renderGraphPopupHeader(entry, node) {
  const titleEl = $("graph-popup-title");
  //: The title used to be the *category*, with the category also sitting in
  //: the chip row below it: the note's own name was nowhere on a panel about
  //: that note. `entry.title` when the AI (or the owner) gave it one, the
  //: first line otherwise, which is what every other note surface shows.
  const firstLine = noteNamePlain(entry.content);
  //: A heading's own colon ("Ice Breakers:") is the note's punctuation, not its name (owner, 2026-11-10).
  titleEl.textContent =
    (entry.title || firstLine.slice(0, 80).trim()).replace(/[\s:;,.–-]+$/, "") || node.category || "Note";
  //: The title is ellipsised to one line now, so the whole of it has to be
  //: reachable some other way: hover is the cheapest, and it is what every
  //: other truncated label in this app already does.
  titleEl.title = titleEl.textContent;
  $("graph-popup")?.setAttribute("aria-label", `Note: ${titleEl.textContent}`);

  //: The card's one rule (L-general-3201): a sure filing says nothing, an unsure one asks here too.
  const check = $("graph-popup-check");
  check.classList.toggle("hidden", !entry.filing_check);
  check.onclick = () => openFilingCheckMenu(check, entry, async () => renderGraphPopupHeader(await apiJson(`/entries/${entry.id}`), node));

  const category = $("graph-popup-category");
  const name = entry.category || node.category || "";
  category.classList.toggle("hidden", !name);
  if (name) paintCategoryDot(Object.assign(category, { textContent: name }), name);
}

//: INBOX 1471: the same note's second click closes its panel (a click on
//: another note still switches it; Esc and the empty canvas close as before).
function graphPopupShows(node) {
  return graphPopupId === node.id && !$("graph-popup").classList.contains("hidden");
}

async function openGraphPopup(event, node) {
  event.stopPropagation();
  if (graphPopupId !== node.id && !(await graphPopupMayLeave())) return;
  graphPopupId = $("graph-popup").dataset.noteId = node.id;
  graphLate.popupDragged = false;
  //: The open note wears the focus ring (graph-canvas.js `openId`).
  if (typeof gcTab !== "undefined" && gcTab.canvas) gcRequestDraw(gcTab);
  const popup = $("graph-popup");
  const status = $("graph-popup-status");
  status.textContent = "";
  status.classList.remove("error");
  //: The node's own preview while the note is on its way, not its category:
  //: "Uncategorised" for the length of a fetch is a wrong answer to what this
  //: note is. The canvas paints the same string beside the node (`gcLabelText`).
  const mapTitle = $("graph-popup-title");
  mapTitle.textContent = node.preview || node.category || "Note";
  mapTitle.title = mapTitle.textContent;
  popup.setAttribute("aria-label", `Note: ${mapTitle.textContent}`);
  $("graph-popup-check").classList.add("hidden");
  $("graph-popup-category").classList.add("hidden");
  $("graph-popup-info").textContent = "";
  $("graph-popup-content").value = "";
  $("graph-popup-content").placeholder = "Loading the note…";
  $("graph-popup-tags").value = "";
  graphPopupClean = { content: "", tags: "", loading: true };
  syncGraphPopupSave();
  popup.classList.remove("hidden");

  // Remember where the click was: the popup has to be placed again once the
  // note arrives, because the info chips and action buttons render afterwards
  // and grow it. Positioning only on open is what let a tall note hang off
  // the bottom of the map.
  graphPopupAnchor = { x: event.clientX, y: event.clientY };
  placeGraphPopup();

  const entry = await apiJson(`/entries/${node.id}?open=1`).catch(() => null);
  if (!entry || graphPopupId !== node.id) {
    if (graphPopupId === node.id) {
      $("graph-popup-content").placeholder = "";
      status.textContent = "Couldn't load this note.";
      status.classList.add("error");
    }
    return;
  }
  //: Before the words: the editor hides their first heading when it is the title (`graphPopupTitleLine`).
  renderGraphPopupHeader(entry, node);
  $("graph-popup-content").value = entry.content;
  $("graph-popup-content").placeholder = "";
  $("graph-popup-tags").value = (entry.tags || []).join(", ");
  //: `hash`: the text this popup opened on, sent back as `base_hash` on Save (L-graph-33).
  graphPopupClean = { content: entry.content, tags: (entry.tags || []).join(", "), hash: entry.content_hash };
  syncGraphPopupSave();
  renderGraphPopupInfo(entry);
  renderGraphPopupTopic(entry);
  renderGraphPopupProps(entry);
  renderGraphPopupMedia(entry);
  renderGraphPopupActions(entry);
  renderGraphPopupMentions(entry);
  //: The editor is sized to the note it just received, not to a fixed slot.
  //: `autoGrow` measures `scrollHeight`, so it has to run after the value is
  //: set and while the panel is visible, which it now is.
  if (typeof autoGrow === "function") autoGrow($("graph-popup-content"));
  placeGraphPopup(); // now that it's at its real height
  //: The body opens rendered, not as raw markdown waiting for a click: the
  //: editor used to mount on the box's first focus, and since the popup
  //: focuses the dialog rather than the box (INBOX 198) that focus never
  //: came. Mounting here also fetches the editor's bundle on the first
  //: popup of a session (app.js, `mountNoteSurfaceNow`). The view is taller
  //: than the textarea it replaces, so the popup is placed once more.
  if (typeof mountNoteSurfaceNow === "function") {
    mountNoteSurfaceNow($("graph-popup-content")).then(async () => {
      if (typeof noteSurfaceViews !== "undefined") await graphPopupTitleLine();
      if (graphPopupId === node.id) placeGraphPopup();
    });
  }
  //: The dialog takes focus, not the note's text box: focusing the box put
  //: its caret in the markdown, so the popup opened on raw `![...](...)`
  //: and only rendered once you clicked away (INBOX 198). Escape and Tab
  //: still work from the dialog itself.
  const dialog = $("graph-popup");
  if (dialog) {
    if (!dialog.hasAttribute("tabindex")) dialog.tabIndex = -1;
    dialog.focus({ preventScroll: true });
  }
}

//: Save appears when the content or the tags differ from what loaded, and
//: goes away again when they match. Called from the two fields' `input`
//: events (app.js wires them) and after every load or save.
function syncGraphPopupSave() {
  const save = $("graph-popup-save");
  if (!save) return;
  const dirty =
    $("graph-popup-content").value !== graphPopupClean.content ||
    $("graph-popup-tags").value !== graphPopupClean.tags;
  save.classList.toggle("hidden", !dirty);
}

//: Removes a link after asking, with an undo, and redraws. Shared by the
//: link's panel and its peek. Says whether it went.
async function graphRemoveLink(edge, sourceId) {
  if (!(await confirmDialog("Remove this connection entirely?\n\nThe two notes are untouched, only the link between them goes."))) return false;
  //: Captured before the delete, because after it there is nothing left to
  //: read the other end and the reason off.
  const targetId = edge.target?.id ?? edge.target;
  const body = { target_id: targetId, link_type: edge.link_type || null, reason: edge.reason || null, props: edge.props || null };
  //: **A link is the one thing in this notebook you cannot rebuild from
  //: memory.** Which two notes, in which direction, with what reason, a
  //: confirm dialog is not an undo, and this had only the dialog.
  try {
    await api(`/entries/${sourceId}/links/${edge.id}`, { method: "DELETE" });
  } catch (error) {
    toast(error.message, true);
    return false;
  }
  const was = { links: [{ entry_id: targetId, link_id: edge.id }] };
  pushLinkCreateUndo(sourceId, targetId, was, body, "Removed a link", renderGraph, true);
  toast("Link removed.");
  renderGraph();
  return true;
}

function closeGraphLinkPeek() {
  if (!graphLinkPeek) return;
  graphLinkPeek.panel.remove();
  graphLinkPeek.anchor.remove();
  graphLinkPeek = null;
}

function graphLinkKind(edge) {
  if (edge.kind === "contact") return edge.why;
  if (edge.kind === "similar") return `Similar in meaning${typeof edge.score === "number" ? `, ${Math.round(edge.score * 100)}%` : ""}`;
  if (edge.kind === "thread") return "Thread: one note continues the other";
  if (edge.kind === "map") return "Joined on a mind map";
  if (edge.kind === "comention") return `Named together in ${edge.weight} notes`;
  return edge.link_type && edge.link_type !== "related" ? `Link: ${edge.type_name || edge.link_type}${edge.type_inverse ? ` (${edge.type_inverse} the other way)` : ""}` : "Link";
}

function openGraphLinkPeek(edge, event, nodes) {
  closeGraphLinkPeek();
  const end = (e) => (typeof e === "object" ? e : nodes.find((n) => n.id === e));
  const ends = [end(edge.source), end(edge.target)].filter(Boolean);
  const anchor = document.createElement("span");
  anchor.className = "graph-link-peek-anchor";
  Object.assign(anchor.style, { left: `${event.clientX}px`, top: `${event.clientY}px` });
  document.body.appendChild(anchor);
  const panel = document.createElement("div");
  panel.className = "help-popover graph-link-peek";
  panel.id = "graph-link-peek";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "This connection");
  panel.tabIndex = -1;
  const kind = document.createElement("p");
  kind.className = "graph-link-peek-kind";
  kind.textContent = graphLinkKind(edge);
  const reason = document.createElement("p");
  reason.className = "graph-link-peek-reason";
  const also = edge.also?.length ? `Also: ${edge.also.join(". ")}` : "";
  reason.textContent = edge.reason ? edge.reason : edge.kind === "link" ? "No reason given yet." : also;
  reason.classList.toggle("muted", !edge.reason);
  const facts = document.createElement("p");
  facts.className = "library-file-meta graph-link-peek-meta";
  facts.textContent = edge.reason_confidence != null
    ? `Deduced, ${deducedStrength(edge.reason_confidence)}`
    : edge.reason ? "In your words" : "";
  const notes = document.createElement("div");
  notes.className = "graph-link-peek-notes";
  for (const node of ends) {
    //: A shared trait's hub opens nothing: its people are round it.
    if (node.type === "trait") continue;
    if (node.type === "contact") {
      const person = smallButton(`ph:user ${node.preview}`, "Open this person's page", () => {
        closeGraphLinkPeek();
        openContact(node.contact_id);
      });
      person.classList.add("ghost");
      notes.appendChild(person);
      continue;
    }
    const open = smallButton(`ph:note ${graphNodeLabel(node, node.id)}`, "Open this note", (click) => {
      closeGraphLinkPeek();
      openGraphPopup(click, node);
    });
    open.classList.add("ghost");
    notes.appendChild(open);
  }
  panel.append(kind, notes, ...[reason, facts].filter((el) => el.textContent));
  if (edge.kind === "link" && edge.id != null) {
    const sourceId = typeof edge.source === "object" ? edge.source.id : edge.source;
    const actions = document.createElement("div");
    actions.className = "graph-link-peek-actions";
    const editReason = smallButton("ph:pencil-simple Edit reason", "Write or change why these are linked", () => {
      closeGraphLinkPeek();
      openGraphLinkPanel(edge, nodes);
    });
    const remove = smallButton("ph:trash Remove", "Remove this link", async () => {
      closeGraphLinkPeek();
      await graphRemoveLink(edge, sourceId);
    });
    //: INBOX 693, the owner: "what if the user makes a link meaning for the
    //: note link to be omnidirectional and not a directional link??". One
    //: switch, pressed for a link that runs both ways; Arrows draws none on
    //: it (`gcDraw`). Saved on the link (PATCH two_way).
    const direction = smallButton("ph:arrows-left-right Two-way", "Two-way: this link runs both ways and is drawn with no arrow. One-way: from the note that made it", async () => {
      const next = !edge.two_way;
      try {
        await apiJson(`/entries/${sourceId}/links/${edge.id}`, { method: "PATCH", body: JSON.stringify({ two_way: next }) });
      } catch (error) {
        toast(error.message || voiceLine("failed", "change the link's direction"), true);
        return;
      }
      pushRequestUndo(
        next ? "Made a link two-way" : "Made a link one-way",
        `/entries/${sourceId}/links/${edge.id}`,
        "PATCH",
        { two_way: !next },
        { two_way: next },
        () => renderGraph()
      );
      for (const drawn of GraphCanvasKit.gcAllLines(gcTab)) if (drawn.id === edge.id && drawn.kind === "link") drawn.two_way = next;
      edge.two_way = next;
      direction.setAttribute("aria-pressed", String(next));
      gcRequestDraw();
      toast(next ? "This link now runs both ways." : "This link now runs one way.");
    });
    direction.id = "graph-link-two-way";
    direction.setAttribute("aria-pressed", String(Boolean(edge.two_way)));
    editReason.classList.add("ghost");
    direction.classList.add("ghost");
    remove.classList.add("ghost", "danger");
    actions.append(editReason, direction, remove);
    panel.appendChild(actions);
  }
  document.body.appendChild(panel);
  graphLinkPeek = { panel, anchor };
  placeHelpPopover(panel, anchor);
  panel.focus({ preventScroll: true });
}

//: A note's name for a one-line place: cut at the last whole word, with the
//: ellipsis only when something was cut ("This g" read as broken text).
function graphNodeLabel(n, id) {
  const text = n?.preview || `Note ${id}`;
  if (text.length <= 60) return text;
  const cut = text.slice(0, 60);
  return `${cut.slice(0, cut.lastIndexOf(" ") + 1 || 60).trimEnd()}…`;
}

// A link edge's own management panel, asked for directly: "a visual way
// to see the reasons for each connection and a way to manage/add/remove/
// edit them." Clicking a `kind: "link"` edge (see `renderGraph`'s own
// click handler) opens this rather than only ever showing the reason on
// hover. A dynamic overlay, the same `promptDialog`/`confirmDialog`
// pattern, rather than fixed markup, this is the one place in the app
// that edits a *connection* rather than a note or a whiteboard item, so it
// doesn't share a container with either.
function openGraphLinkPanel(edge, nodes) {
  const sourceId = typeof edge.source === "object" ? edge.source.id : edge.source;
  const targetId = typeof edge.target === "object" ? edge.target.id : edge.target;
  const sourceNode = nodes.find((n) => n.id === sourceId);
  const targetNode = nodes.find((n) => n.id === targetId);
  const label = graphNodeLabel;

  const overlay = document.createElement("div");
  overlay.className = "modal-overlay confirm-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", "Manage this connection");

  const card = document.createElement("div");
  card.className = "card modal-card confirm-card graph-link-panel";

  // Two notes on their own lines, not one run-on sentence joined by an
  // arrow: reported as unreadable once both previews ran long enough to
  // wrap, since nothing showed which half belonged to which note.
  card.appendChild(dialogHead("Manage this connection", () => close()));
  const title = document.createElement("div");
  title.className = "confirm-text graph-link-panel-title";
  const sourceLine = document.createElement("div");
  sourceLine.textContent = label(sourceNode, sourceId);
  const arrow = document.createElement("div");
  arrow.className = "muted graph-link-panel-arrow";
  //: Through `setLabel`, so the leading mark is a Phosphor icon rather than a
  //: typed arrow at the system face.
  setLabel(arrow, "ph:arrows-down-up connected to");
  const targetLine = document.createElement("div");
  targetLine.textContent = label(targetNode, targetId);
  title.append(sourceLine, arrow, targetLine);
  card.appendChild(title);

  if (edge.reason_confidence != null) {
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = `Deduced (${deducedStrength(edge.reason_confidence)}): editing replaces it with your own words.`;
    card.appendChild(note);
  }

  const textarea = document.createElement("textarea");
  textarea.className = "graph-link-panel-reason";
  textarea.placeholder = "Why are these connected? (optional)";
  textarea.value = edge.reason || "";
  textarea.rows = 3;
  card.appendChild(textarea);

  const { close, open } = dialogLife(overlay);

  const row = document.createElement("div");
  row.className = "row confirm-actions";

  const saveBtn = document.createElement("button");
  saveBtn.type = "button";
  saveBtn.textContent = "Save";

  const generateBtn = document.createElement("button");
  generateBtn.type = "button";
  generateBtn.className = "ghost";
  setLabel(generateBtn, "ph:sparkle Generate");
  //: Not offered with no model (L-general-124): the click could only end in the 503's plain line.
  if (typeof modelStatus !== "undefined" && modelStatus?.ollama_running === false) {
    generateBtn.disabled = true;
    generateBtn.title = "No model is connected";
  }
  generateBtn.addEventListener("click", async () => {
    setBusy(generateBtn, true, "Generating…");
    try {
      const res = await apiJson(`/entries/${sourceId}/links/${edge.id}/generate-reason`, { method: "POST" });
      textarea.value = res.reason;
    } catch (e) {
      toast(e.message, true);
    } finally {
      setBusy(generateBtn, false);
    }
  });

  saveBtn.addEventListener("click", async () => {
    await apiJson(`/entries/${sourceId}/links/${edge.id}/reason`, {
      method: "PUT",
      body: JSON.stringify({ reason: textarea.value.trim() || null }),
    }).catch((e) => toast(e.message, true));
    toast(voiceLine("done", "Saved"));
    close();
    renderGraph();
  });

  const removeBtn = document.createElement("button");
  removeBtn.type = "button";
  removeBtn.className = "ghost danger";
  setLabel(removeBtn, "ph:trash Remove link");
  removeBtn.addEventListener("click", async () => {
    if (await graphRemoveLink(edge, sourceId)) close();
  });

  const cancelBtn = document.createElement("button");
  cancelBtn.type = "button";
  cancelBtn.className = "ghost";
  cancelBtn.textContent = "Close";
  cancelBtn.addEventListener("click", close);

  row.append(saveBtn, generateBtn, removeBtn, cancelBtn);
  card.appendChild(row);
  overlay.appendChild(card);
  open();
  textarea.focus();
}

function graphPopupMediaRefs(entry) {
  const refs = [];
  const seen = new Set();
  //: An attachment's own url is `/files/<id>`, and a note can both carry the
  //: file and link to it in its text. Same url, one card.
  for (const attachment of entry.attachments || []) seen.add(`/files/${attachment.id}`);
  for (const [, bang, alt, url] of ownFileLinks(entry.content)) {
    if (seen.has(url)) continue;
    seen.add(url);
    refs.push({ image: !!bang, name: alt || url.split("/").pop(), url });
  }
  return refs;
}

//: The name of a file, then what it is and how big, which is what the Library
//: says about the same file (`.library-file-meta`: "one line of facts, dot
//: separated"). `fileCard` states the kind already; the size is the fact this
//: panel was missing, and it is the one that answers "is this the scan or the
//: thumbnail" without opening it. `formatFileSize` returns "" for an unknown
//: or zero size, which is why nothing is appended in that case rather than a
//: claim the panel cannot make.
function renderGraphPopupMedia(entry) {
  const box = $("graph-popup-media");
  box.replaceChildren();
  const all = entry.attachments || [];
  const images = all.filter((a) => a.is_image);
  const files = all.filter((a) => !a.is_image);
  const refs = graphPopupMediaRefs(entry);
  const refFiles = refs.filter((r) => !r.image);
  box.classList.toggle("hidden", all.length === 0 && refFiles.length === 0);
  if (!all.length && !refFiles.length) return;
  for (const attachment of files) {
    box.appendChild(
      fileCard(
        attachment.filename || attachment.name || "",
        attachment.url || `/files/${attachment.id}`,
        attachment.size
      )
    );
  }
  //: A file the note links to rather than carries. Its size is not on the
  //: note's payload, so the card states its kind and its name and stops there.
  for (const ref of refFiles) box.appendChild(fileCard(ref.name, ref.url));
  for (const attachment of images) {
    const img = document.createElement("img");
    img.className = "graph-popup-thumb";
    sayPictureName({ ...attachment, original_name: attachment.filename }, (called) => {
      img.alt = called;
      img.title = `${called}: click to view full size`;
    });
    // The bytes need the auth header, so they arrive as an object URL rather
    // than a plain src. Cached per attachment by attachmentObjectUrl.
    attachmentObjectUrl(attachment)
      .then((url) => {
        img.src = url;
        placeGraphPopup(); // the popup just got taller
      })
      .catch(() => img.remove());
    img.addEventListener("click", () => {
      openLightbox(
        images.map((a) => ({ filename: a.filename, getUrl: () => attachmentObjectUrl(a), openUrl: `/files/${a.id}` })),
        images.indexOf(attachment)
      );
    });
    box.appendChild(img);
  }
  //: A stored url carries the token in the query string (`mediaSrc`), which is
  //: how every other surface that renders note markdown draws these: no fetch,
  //: no object url, and the browser's own cache.
  //: Pictures the note's own markdown references are not repeated here: the
  //: body below renders them itself (the live surface, DOCUMENTS Phase 8b),
  //: so a thumbnail of the same picture drew it twice (INBOX 198). Files
  //: referenced in the text stay, since the body shows those as a link.
  placeGraphPopup();
}

//: **The room a graph panel has** (the owner, 2026-10-11: "the graph popups
//: get cut off now at the bottom", the action dock behind the status bar at
//: a 1000px window): the map's box, ending where the shell's status bar
//: starts if the box runs under it. Read from the bar's own box, which is
//: `--status-bar-h` tall (00-tokens-shell.css), so the bound follows the
//: shell's layout rather than a number copied here. Returns the box with
//: `room`, the usable height from the box's top.
function graphPanelRoom() {
  const box = $("graph-box").getBoundingClientRect();
  const bar = document.getElementById("status-bar");
  const barTop = bar && bar.offsetParent !== null ? bar.getBoundingClientRect().top : innerHeight;
  const bottom = Math.min(box.bottom, barTop, innerHeight);
  //: `floor` is the top of what can be seen: the map's box may start under the
  //: app's top bar (a scrolled page), and anything placed there is covered by
  //: it (INBOX 1630, "the graph popup gets covered by the top bar").
  //: The graph's own dock lies over the map's top too (the owner, 2026-11-08: "the top of popup
  //: cards can be cut off by the top bar in the graph on hover"): a hover card 25px under it at
  //: 1440 and 65px at 390, so the floor is the lower of the two bars' feet.
  let floor = 0;
  for (const bar of [document.getElementById("top-bar"), document.querySelector('.dock[data-dock-name="graph"]')]) {
    const at = bar && bar.offsetParent !== null ? bar.getBoundingClientRect() : null;
    if (at && at.top < box.top + box.height / 2) floor = Math.max(floor, at.bottom - box.top);
  }
  return { box, room: Math.max(0, bottom - box.top), floor };
}

//: Placed again whenever it changes size after it was placed (the body's
//: editor mounting, a picture arriving, the action row folding): placing
//: only at known moments is what let a panel that grew afterwards hang
//: past the map's bottom edge.
const graphLate = {
  newAt: null,
  popupResize: null,
  //: The one Discard changes card, while it is up (`graphPopupMayLeave`).
  leaveAsk: null,
  //: The popup's own placement (INBOX 1413): `popupDragged` once the head has
  //: moved it (it then stays where put until closed), `popupDrag` the live gesture.
  popupDragged: false,
  popupDrag: null, sheetFull: false, // sheetFull: a phone's sheet is a peek until its grow button opens it (L-graph-1810)
  //: An edge resize is under way (`placeGraphPopup` waits it out).
  sizing: false,
};
//: Ctrl+S or Ctrl+Enter (Cmd on a Mac), not mid-composition (L-graph-62).
graphLate.saveChord = (e) => {
  if (e.isComposing || e.altKey || e.shiftKey || !(e.ctrlKey || e.metaKey)) return false;
  return e.key === "Enter" || e.key.toLowerCase() === "s";
};

//: **The map of my notes** (L-graph-2): the Map layout places each note where
//: `/graph/projection` puts it (its meaning flattened to a plane), so notes
//: that mean alike sit together. The layout is synchronous, so the first call
//: starts the fetch and draws the notes in a row until it arrives; a note the
//: server has no point for (no vector yet, private) stays in that row below
//: the map. With no embedding model the server places notes by their shared
//: words and says so (`source: "words"`; the canvas names it). Faint lines
//: join each note to its nearest by meaning (`ties`) beside the person's own
//: links (`graphLate.mapLinks`), and `clusters` carry the names the canvas
//: draws over each group (`gcDrawMeaningNames`).
graphLate.projection = null;

graphLate.layoutMap = function (nodes, width, height) {
  const done = { nodes: [], links: [], radial: false, arc: false, vertical: false, map: true };
  //: Fresh for a minute, or for five seconds once a note has no point (written since): the
  //: row it waits in is the picture's weakest part, so it is asked about again soon.
  const held = graphLate.projection;
  const unplaced = held && nodes.some((n) => !held.points.has(n.id));
  const fresh = held && Date.now() - held.at < (unplaced ? 5000 : 60000);
  if (!graphLate.projection || (!fresh && !graphLate.projection.busy)) {
    graphLate.projection = { ...(held || { points: new Map(), ties: [], clusters: [], source: "model" }), at: held ? held.at : 0, busy: true };
    apiJson("/graph/projection")
      .then((data) => {
        const points = new Map(data.points.map((p) => [p.id, p]));
        graphLate.projection = { at: Date.now(), busy: false, points, ties: data.ties || [], clusters: data.clusters || [], source: data.source || "model" };
        if (graphLayout() === "map") {
          //: The camera framed the row the notes waited in; frame the map unless the person has moved it.
          if (!gcTab.userZoomed) graphAutoFitDone = false;
          renderGraph();
        }
      })
      .catch(() => {
        graphLate.projection.busy = false;
        graphLate.projection.at = Date.now();
      });
  }
  const points = graphLate.projection.points;
  const pad = 40;
  const side = Math.max(60, Math.min(width, height * 0.9) - pad * 2);
  const left = (width - side) / 2;
  const loose = [];
  const placed = [];
  for (const node of nodes) {
    const p = points.get(node.id);
    if (p) {
      node.x = left + p.x * side;
      node.y = pad + p.y * side;
      placed.push(node);
    } else loose.push(node);
  }
  graphLate.mapSpread?.(placed);
  loose.forEach((node, i) => {
    node.x = pad + ((i + 0.5) / loose.length) * (width - pad * 2);
    node.y = height - pad / 2;
  });
  for (const node of nodes) {
    node.fx = node.x;
    node.fy = node.y;
    node.depth = 2;
    node.isLeaf = true;
    node.shared = false;
    done.nodes.push(node);
  }
  done.clusters = graphLate.projection.clusters;
  done.source = graphLate.projection.source;
  return done;
};

//: The lines the map draws: the notes' own links as they are shown, and under
//: them each note's nearest two by meaning (a pair the map already draws is
//: not drawn twice). Ties are `similar` lines, so they wear the dotted accent
//: look; the canvas fades the whole set (`gcDrawEdges`, `s.tree.map`).
graphLate.mapLinks = function (shown, ids) {
  const links = shown.map((e) => ({ ...e }));
  const idOf = (end) => (end && end.id != null ? end.id : end);
  const pairs = new Set(shown.map((e) => [idOf(e.source), idOf(e.target)].sort().join("|")));
  for (const [a, b, score] of graphLate.projection?.ties || []) {
    if (!ids.has(a) || !ids.has(b) || pairs.has([a, b].sort().join("|"))) continue;
    links.push({ source: a, target: b, kind: "similar", score });
  }
  return links;
};

//: An optional `read` runs for every watched element before any `place` writes, so a
//: reader (the legend row's toast lift) never forces the layout a popup's place dirtied.
function watchGraphPopupSize(popup, place, read) {
  if (typeof ResizeObserver !== "function" || popup.dataset.placeWatch) return;
  popup.dataset.placeWatch = "1";
  let frame = 0;
  graphLate.popupResize = graphLate.popupResize || new ResizeObserver((entries) => {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      for (const e of entries) e.target.graphRead?.();
      for (const e of entries) e.target.graphPlace?.();
    });
  });
  popup.graphPlace = place;
  if (read) popup.graphRead = read;
  graphLate.popupResize.observe(popup);
}

// Clamp the popup inside the graph box. Called on open and again once the
// note has loaded, since the popup is taller by then.
//: **The popup keeps room to follow its node in y** (audit 1029 G25). A long
//: note took the map's whole height less 16 (517 of 533 at 1280x640), so its
//: slide was 16px: the node moved 280px and the popup 0, which read as
//: following in x only. An undragged popup is held to 60% of the room (never
//: under 280px; the body scrolls inside it and the dock stays pinned); one the
//: head has moved stays where put and keeps the whole room.
//: `whole`: the height that shows it all. A short note's card is not cut a line from its end when four fifths
//: of the room holds it (owner, 2026-12-22: the last row was sliced by the dock, 15px short at 1000x513).
//: And a longer note has 420px of any room that holds it: the 60% of a small map showed 127 of a note's 305px
//: (L-graph-2801, 1000x513).
function graphPopupCap(room, dragged, whole = 0) {
  const full = Math.max(120, room - 16);
  return dragged ? full : Math.min(full, Math.max(280, Math.round(room * 0.6), Math.min(whole, 420), whole <= room * 0.8 ? whole : 0));
}

//: The selection dock's ⋯ (`kebabMenu`): rows that act on the selected notes
//: and are too many for the dock itself. "Compose into a draft" makes one
//: document from them (`expandNoteIntoDocument` takes a list of ids).
graphLate.wireSelectionMore = function () {
  const slot = document.getElementById("graph-selection-more");
  if (!slot) return;
  //: On a phone the bar's rarer four are rows here, with their words: nine bare icons stood on two rows.
  const folded = window.matchMedia(PHONE_TABS).matches ? ["pin", "unpin", "link-one", "unlink"] : [];
  slot.replaceChildren(
    kebabMenu(
      [
        ...folded.map((id) => {
          const button = $(`graph-selection-${id}`);
          const icon = button.querySelector("i").className.match(/ph-(?!lead)[a-z-]+/)[0].slice(3);
          return { label: `ph:${icon} ${button.textContent.trim()}`, title: button.title, run: () => (button.disabled ? toast(button.title) : button.click()) };
        }),
        {
          label: "ph:file-text Compose into a draft",
          title: "Make one document from the notes", description: "Make one document from the selected notes, a section each; the notes stay as they are",
          run: () => {
            const ids = [...gcSelected].filter((id) => Number.isInteger(id));
            if (!ids.length) return toast("Select some notes first.");
            expandNoteIntoDocument(ids);
          },
        },
      ],
      "More actions for the selected notes"
    )
  );
};

graphLate.wireSelectionMore();
window.matchMedia(PHONE_TABS).addEventListener("change", graphLate.wireSelectionMore);

//: The slower click handlers of graphPopupActionList, split out of it (js_size_seed); one name, so the shared scope stays flat.
const graphPopupRuns = {
  async similar(entry) {
    const related = await apiJson(`/entries/${entry.id}/related`).catch(() => null);
    if (!related) return toast(voiceLine("failed", "look for similar notes"), "info");
    if (!related.length) {
      toast(meaningEngineMissing() ? "No similar notes found: search by meaning is not ready. Set it up in Settings, Search and index." : "No similar notes found.");
      return;
    }
    // Reuse the existing highlight pass by searching for these ids.
    graphHighlightIds = new Set(related.map((r) => r.id).concat(entry.id));
    applyGraphHighlight();
    if (!(await closeGraphPopup())) return;
    toast(`Highlighted ${related.length} similar note${related.length === 1 ? "" : "s"}.`);
  },
  async favourite(entry) {
    const was = Boolean(entry.pinned);
    const flipped = await apiJson(`/entries/${entry.id}`, {
      method: "PUT",
      body: JSON.stringify({ pinned: !was }),
    }).catch((e) => toast(e.message, true));
    if (flipped) pushEntryPutUndo(entry.id, was ? "Removed from Favourites" : "Added to Favourites", { pinned: was }, { pinned: !was });
    toast(entry.pinned ? "Removed from Favourites." : "Added to Favourites.");
    if (!(await closeGraphPopup())) return;
    await refreshEntries([entry.id]).catch(() => {});
    renderGraph();
  },
  async bin(entry) {
    if (!(await confirmDialog("Move this note to the bin?", { confirmLabel: "Move to bin" }))) return;
    if (!(await closeGraphPopup())) return;
    try {
      await binNoteWithUndo(entry);
    } catch (e) {
      toast(e.message, true);
    }
    renderGraph();
  },
  async linkto(entry) {
    if (!(await closeGraphPopup())) return;
    const picked = await pickEntryDialog("Link to which note?");
    if (!picked) return;
    if (picked.id === entry.id) {
      toast("A note can't be linked to itself.");
      return;
    }
    await linkByDrop(graphLinkEnd(entry), graphLinkEnd(picked));
  },
};
