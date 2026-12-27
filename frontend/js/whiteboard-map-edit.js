// whiteboard-map-edit.js: map paste, outline export, palette commands, and adding, moving, revealing, editing and deleting topics.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **Text pasted onto a map becomes a branch** (audit FEAT-09, 2026-10-05:
//: a nested list pasted onto a selected topic did nothing, 4 topics before
//: and after). XMind, MindNode and SimpleMind all take an indented list this
//: way. Under the selected topic, or as new trunks with none; one line per
//: topic, nested by indentation, read by the server's outline reader (the
//: Markdown import's), made in one transaction and recorded as one Undo
//: step. Ctrl+V reaches here only when nothing was copied on the board
//: itself (the board's key handler lets the browser's paste through then).
async function wbMapPasteText(text) {
  const boardId = window.currentBoardId;
  if (!boardId || !text.trim()) return 0;
  const node = wbSelectedMapNode();
  let made;
  try {
    made = await apiJson(`/whiteboard/boards/${boardId}/nodes/outline`, {
      method: "POST",
      body: JSON.stringify({ parent_id: node ? node.id : null, text: text.slice(0, 200000) }),
    });
  } catch (err) {
    toast(err.message || voiceLine("failed", "paste that onto the map"), true);
    return 0;
  }
  wbState.objects = [...(wbState.objects || []), ...made];
  if (node?.data?.collapsed) {
    node.data = { ...node.data, collapsed: false };
    await wbSaveObject(node);
  }
  renderWhiteboardNow();
  if (wbMapLayout() !== "free") await wbMapTidy({ onlyBranch: wbMapTidyBranchScope(node ? node.id : null), quiet: true });
  if (made[0]) selectWbItem("object", made[0].id);
  const n = made.length;
  wbAnnounce(`Pasted ${nounCount(n, "topic")}`);
  return n;
}

// MAP-DOC-BEGIN
//: **A map written as a document** (audit brief M5, the first half: "Write
//: this map as a document"). The tree as the document's outline: one central
//: topic is the title, its branches are `##` headings and theirs `###`
//: (the document's own heading levels below its title), everything deeper is
//: a nested list, and a topic's note is the paragraph under it (decision 18:
//: a note is plain text, so it goes in as written). Several trunks keep the
//: map's name as the title and each trunk is a `##`. Pure, so node tests it
//: (tests/test_map_to_document.py).
function wbMapTreeMarkdown(roots, mapTitle) {
  const nodes = Array.isArray(roots) ? roots : [];
  const one = nodes.length === 1 ? nodes[0] : null;
  const title = ((one ? one.text : mapTitle) || "Untitled map").replace(/\s+/g, " ").trim();
  const out = [];
  const note = (n) => String(n?.style?.note || "").trim();
  if (one && note(one)) out.push(note(one), "");
  const walk = (list, depth) => {
    for (const n of list) {
      const text = String(n.text || "Untitled").replace(/\s+/g, " ").trim();
      const kids = n.children || [];
      if (depth < 2) {
        out.push(`${"#".repeat(depth + 2)} ${text}`, "");
        if (note(n)) out.push(note(n), "");
        walk(kids, depth + 1);
        if (depth === 1 && kids.length) out.push("");
      } else {
        const pad = "  ".repeat(depth - 2);
        out.push(`${pad}- ${text}`);
        for (const line of note(n) ? note(n).split("\n") : []) out.push(line.trim() ? `${pad}  ${line}` : "");
        walk(kids, depth + 1);
      }
    }
  };
  walk(one ? one.children || [] : nodes, 0);
  return { title, body: out.join("\n").replace(/\n{3,}/g, "\n\n").trim() };
}
// MAP-DOC-END

//: **One branch out of the map** (XMind's Copy as text, MindNode's export of
//: a selection): the topic and everything under it as the same Markdown
//: outline the whole map writes, the topic as its title. From the server's
//: tree, so the order and the notes are the ones the exports use.
async function wbMapCopyBranchOutline(id) {
  const boardId = window.currentBoardId;
  if (!boardId || id == null) return false;
  let tree;
  try {
    tree = await apiJson(`/whiteboard/boards/${boardId}/tree`);
  } catch (err) {
    toast(err.message || voiceLine("failed", "read this map"), true);
    return false;
  }
  const find = (list) => {
    for (const n of list || []) {
      if (n.id === id) return n;
      const hit = find(n.children);
      if (hit) return hit;
    }
    return null;
  };
  const node = find(tree.roots);
  if (!node) return false;
  const { title, body } = wbMapTreeMarkdown([node]);
  const copied = await copyToClipboard(body ? `# ${title}\n\n${body}\n` : `# ${title}\n`);
  if (copied) toast(voiceLine("done", `Copied “${title}” and its branch as an outline`));
  return copied;
}

//: The export dialog for this branch alone: the branch is the selection, so
//: the picture formats take only it (the outline formats are the whole map's).
function wbMapExportBranch(id) {
  const index = wbMapIndex();
  const hidden = wbMapConcealed(index);
  const branch = wbMapSubtree(index, id).filter((o) => !hidden.has(o.id));
  if (!branch.length) return;
  clearWbSelection();
  for (const o of branch) wbMultiSelection.add(wbMultiKey("object", o.id));
  wbApplySelectionHighlight();
  wbUpdateSelectionBar();
  wbExportBoard({ branch: true });
}

//: The menu row and the palette row: written, saved as a new document that
//: opens with a card of the map at its head (the board embed, so the
//: document leads back to its map), and opened.
async function wbMapWriteDocument() {
  const boardId = window.currentBoardId;
  if (!boardId) return null;
  //: A map is written from its tree; a board from its frames (L-documents-4, `POST /boards/{id}/draft`).
  const isMap = wbIsMap();
  let tree;
  let draft;
  try {
    if (isMap) tree = await apiJson(`/whiteboard/boards/${boardId}/tree`);
    else draft = await apiJson(`/whiteboard/boards/${boardId}/draft`, { method: "POST" });
  } catch (err) {
    toast(err.message || voiceLine("failed", isMap ? "read this map" : "read this board"), true);
    return null;
  }
  //: The index may predate a map made a moment ago; it is refreshed once.
  if (typeof mapBoardById === "function" && !mapBoardById(boardId) && typeof loadMapBoardIndex === "function") {
    await loadMapBoardIndex(true).catch(() => null);
  }
  const board = (typeof mapBoardById === "function" && mapBoardById(boardId)) || { id: boardId, type: isMap ? "map" : "board", title: "" };
  const { title, body } = isMap ? wbMapTreeMarkdown(tree.roots, board.title) : draft;
  let doc;
  try {
    doc = await apiJson("/documents", {
      method: "POST",
      body: JSON.stringify({ title: title.slice(0, 200), content: `${boardEmbedMarkdown(board)}\n\n${body}\n` }),
    });
  } catch (err) {
    toast(err.message || voiceLine("failed", "make that document"), true);
    return null;
  }
  pushBinPairUndo(`Wrote “${title}” as a document`, `/documents/${doc.id}`, `/documents/${doc.id}/restore`, true, () => (typeof loadDocuments === "function" ? loadDocuments() : null));
  switchTab("documents");
  await openDocument(doc.id);
  toast(voiceLine("done", `Wrote “${title}” as a document`));
  return doc;
}

//: **The open map's commands in the command palette** (audit FEAT-11,
//: 2026-10-05: the palette mentioned the board only as the AI's subject, so
//: on the most control-dense surface nothing could be found by typing its
//: name). Rows in the editor group's shape (`docPaletteCommands`): a group,
//: a label with its icon, the key when there is one, a `run`. Only while a
//: map is open on the canvas; the topic rows only with a topic selected.
//: Each `run` waits a task, for the reason `paletteLater` gives: the palette
//: runs a row on Enter's keydown.
function mapPaletteCommands() {
  const canvas = document.getElementById("library-view-whiteboard");
  //: Showing, not merely present: another tab hides the Library, not this.
  if (typeof wbIsMap !== "function" || !wbIsMap() || !canvas?.getClientRects().length) return [];
  const later = (fn) => () => wbMapCache.defer(fn);
  const rows = [];
  const node = wbSelectedMapNode();
  const row = (group, label, run, keys, about) => rows.push({ group, label, run: later(run), keys, about });
  if (node) {
    row("This topic", "ph:arrow-elbow-down-right Add a child topic", () => wbMapAddChild(node.id), "Tab");
    row("This topic", "ph:arrow-down Add a sibling topic", () => wbMapAddSibling(node.id), "Enter");
    //: The topic's grips by name (row 9): the library `+` and the corner.
    row("This topic", "ph:link-simple Add a child that points at anything you keep", () => wbMapAddReference(node.id));
    //: The fill and the canvas colour by name (INBOX 431(b)): both wells were wired but only a right-click or the View menu led to them, and a search for fill, colour or background found neither.
    row("This topic", "ph:paint-bucket Topic fill colour", () => document.getElementById("wb-map-strip-color")?.click(), "", "Colours this topic, and everything under it for a branch. Also found by topic colour, branch colour, color or background.");
    row("This topic", "ph:corners-in Resize this topic to the usual width", () => wbMapResetTopicSize(node.id));
    //: The line's mid `+` by name: a touch screen has no hover to find it.
    if (node.parent_id != null) row("This topic", "ph:arrow-elbow-left-up Put a topic between this and its parent", () => wbMapInsertBetween(node.parent_id, node.id));
    if (node.kind === "topic") row("This topic", "ph:pencil-simple Rename the topic", () => wbMapEditNode(node.id), "F2");
    row("This topic", "ph:caret-down Fold or unfold the branch", () => wbMapToggleCollapse(node.id), "C");
    row("This topic", "ph:crosshair Focus on this branch", () => wbMapSetFocus(node.id));
    row("This topic", "ph:flag Markers on this topic…", () => wbMapOpenMarkers(node.id));
    row("This topic", "ph:microphone Audio note: pick a recording…", () => wbMapLazy.pickAudio(node));
    row("This topic", "ph:waveform Topics from a recording's transcript…", () => wbMapLazy.topicsFromRecording(node));
    row("This topic", "ph:image Picture from a link…", () => wbMapLazy.imageFromLink(node));
    row("This topic", "ph:copy-simple Copy this topic's shape", () => wbMapLazy.copyShape(node));
    row("This topic", "ph:clipboard Paste the copied shape onto this topic", () => wbMapLazy.pasteShape(node));
    row("This topic", "ph:stack-plus Add a template branch…", () => wbMapLazy.pickTemplate(node));
    row("This topic", "ph:file-md Save this branch as Markdown", () => wbMapLazy.saveBranch(node));
    row("This topic", "ph:flow-arrow Add a second central topic joined to this one…", () => wbMapLazy.secondRoot(node));
    if (node.data?.recording) {
      row("This topic", "ph:play Play the audio note", () => wbMapLazy.playAudio(node.id, wbInstances.query(`.wb-object[data-id="${node.id}"] .wb-map-audio`) || wbInstances.container()));
      row("This topic", "ph:microphone-slash Remove the audio note", () => wbMapLazy.removeAudio(node));
    }
    row("This topic", "ph:eyedropper Copy this topic's style", () => wbCopySelectedStyle(), "Ctrl+Alt+C");
    row("This topic", "ph:paint-bucket Paste style onto this topic", () => wbPasteCopiedStyle(), "Ctrl+Alt+V");
    row("This topic", "ph:stack Use this look for its level", () => wbMapUseLookForLevel(node.id));
    row("This topic", "ph:eraser Reset branch styling", () => wbMapResetToBranch(node.id), "", "Drop this topic's own colour, size, weight, shape, icon, link and line.");
    row("This topic", "ph:thumbs-up Add a stamp to this topic…", () => wbStampPickTopic(node), "", "A vote, a heart, a star, agree, a question or hot.");
    //: Boundaries as frames and a sticky on a topic (L-mindmap-46).
    row("This topic", "ph:selection Box this branch", () => wbMapSetStructure(node, { boundary: node.data?.boundary || "rounded" }, "Branch boxed."));
    row("This topic", "ph:note Add a sticky note…", () => wbMapLazy.editSticky(node));
    row("This topic", "ph:text-align-left Summarise this branch", () => wbMapSummariseBranch(node));
    if (!(node.parent_id == null && wbMapLevels(wbMapIndex()).get(node.id) === 0)) row("This topic", "ph:arrow-bend-right-down Move under…", () => wbMapMoveUnder(node.id), "M");
    row("This topic", "ph:copy Copy this branch as an outline", () => wbMapCopyBranchOutline(node.id));
    row("This topic", "ph:export Export this branch…", () => wbMapExportBranch(node.id));
    row("This topic", "ph:trash Delete the topic and its branch", () => wbMapDeleteSubtree(node.id), "Delete");
  }
  row("This map", "ph:plus-circle Add a top-level topic", () => wbMapAddChild(null));
  row("This map", "ph:paint-bucket Map background colour", () => document.getElementById("wb-bg-color-picker")?.click(), "", "The canvas colour behind the map, also in the board settings. Also found by colour, color or fill.");
  row("This map", "ph:broom Tidy the map", () => wbMapTidy());
  row("This map", "ph:arrows-out-simple Open every folded branch", () => wbMapExpandAll());
  row("This map", "ph:arrows-in-line-vertical Fold every branch", () => wbMapFoldToLevel(1), "Alt+1");
  row("This map", "ph:list-dashes Show two levels", () => wbMapFoldToLevel(2), "Alt+2");
  {
    //: Only when they change something (INBOX 1774, the rule of 1773).
    const index = wbMapIndex();
    const folded = wbMapHidden(index);
    if (wbMapBuild.ring(index, folded, 1).ids.length) row("This map", "ph:plus-circle Show one more level", () => wbMapFoldToLevel({ by: 1 }), "Alt+=");
    if (wbMapBuild.ring(index, folded, -1).ids.length) row("This map", "ph:minus-circle Show one less level", () => wbMapFoldToLevel({ by: -1 }), "Alt+-");
  }
  if (wbMapFocusState) {
    row("This map", "ph:x-circle Show the whole map again", () => wbMapClearFocus());
  }
  row("This map", "ph:palette How this map looks", () => wbMapThemeDialog(), "", "Hierarchy, branch colours, font, spacing, topic boxes and lines, in the Format panel. Also found by theme, map settings or line style.");
  const numbered = Boolean(window.wbMapState?.numbered);
  row("This map", numbered ? "ph:list-bullets Stop numbering the topics" : "ph:list-numbers Number the topics", () => wbMapSetNumbered(!numbered));
  row("This map", "ph:chart-bar What this map is made of", () => wbShowMapStats());
  row("This map", "ph:presentation Present branches", () => wbStartPresenting());
  row("This map", "ph:steps Build up branch by branch", () => wbMapBuild.start());
  row("This map", "ph:student Study the map", () => wbMapStartStudy());
  row("This map", "ph:list-numbers Study the map in map order", () => wbMapStartStudy({ inOrder: true }));
  row("This map", "ph:chart-bar-horizontal Gantt chart of the dated topics", () => wbMapLazy.openGantt());
  row("This map", wbMapLazy.timerOn() ? "ph:timer Stop the brainstorm timer" : "ph:timer Start a five minute brainstorm timer", () => (wbMapLazy.timerOn() ? wbMapLazy.stopTimer() : wbMapLazy.startTimer(5)));
  row("This map", "ph:funnel Filter by marker…", () => wbMapChooseMarkerFilter());
  if (wbMarkerUi.filters.size) row("This map", "ph:x-circle Stop filtering by marker", () => wbMapSetMarkerFilter(null));
  row("This map", wbOutlineShowing() ? "ph:list-dashes Hide the outline" : "ph:list-dashes Show the map as an outline", () => wbOutlineToggle());
  row("This map", "ph:frame-corners Zoom to fit the map", () => wbZoomToFit());
  for (const [value, name] of WB_MAP_LAYOUT_NAMES) {
    if (value !== wbMapLayout()) row("Map layout", `ph:tree-structure Layout: ${name}`, () => wbMapSetLayout(value));
  }
  row("This map", "ph:file-text Write as a document", () => wbMapWriteDocument());
  //: A picture is what "export the map" means to most, and it was only under Board, Export.
  row("Export the map", "ph:image Export as a picture…", () => wbExportBoard(), "", "PNG, SVG or PDF.");
  for (const [format, name] of [["markdown", "Markdown outline"], ["opml", "OPML"], ["freemind", "FreeMind (.mm)"], ["xmind", "XMind (.xmind)"], ["text", "plain text"], ["mermaid", "Mermaid mindmap"]]) {
    row("Export the map", `ph:export Export as ${name}`, () => wbExportMapText(format));
  }
  return rows;
}

//: The resize grip's undo by name: the usual width again and the height its
//: words need, one Undo step.
function wbMapResetTopicSize(id) {
  const node = (wbState.objects || []).find((o) => o.id === id);
  if (!node) return;
  wbPushUndo({ action: "move", kind: "object", id: node.id, before: WB_KIND_INFO.object.payload(node) });
  node.width = WB_MAP_NODE_W;
  node.height = null;
  wbClearMapNodeSizeCache();
  wbSaveObject(node);
  renderWhiteboardNow();
  if (wbMapLayout() !== "free") wbMapTidy({ quiet: true });
}

//: Enter: a sibling, which is a child of *this* node's parent. A root has no
//: parent to be a sibling under, so Enter there adds another root, which is
//: the only reading of "a sibling of the root" that means anything.
//: **Right after the topic it was pressed on** (Shift+Enter: right before),
//: which is what XMind, MindNode and Coggle do and what this comment always
//: said Enter did; with siblings sorted by id it landed at the end of the
//: branch instead, measured on a middle topic (INBOX 445).
async function wbMapAddSibling(id, { above = false } = {}) {
  const index = wbMapIndex();
  const node = index.byId.get(id);
  if (!node) return null;
  // A dangling `parent_id` counts as no parent, exactly as `wbMapIndex` and
  // `_build_tree` already treat it: so a node under a stale pointer gets a
  // sibling at the top level rather than one hung off a parent that is not
  // on this board.
  const parentId = node.parent_id != null && index.byId.has(node.parent_id)
    ? node.parent_id
    : null;
  //: **The centre's Enter adds a main branch** (MINDMAP_PLAN.md decision
  //: 47; XMind and Coggle): a second centre is never what was meant. A
  //: floating topic (a root drawn at level 2) keeps adding one beside it.
  if (parentId === null && wbMapLevels(index).get(id) === 0) return wbMapAddChild(id);
  const siblings = wbMapSiblingsOf(index, node);
  const at = siblings.findIndex((s) => s.id === id);
  const neighbour = siblings[above ? at - 1 : at + 1];
  // The last place needs no key: a new id already sorts there.
  const order = !above && !neighbour
    ? null
    : above ? wbMapKeyBetween(neighbour, node) : wbMapKeyBetween(node, neighbour);
  return wbMapAddChild(parentId, { order });
}

//: **Move under…** (audit 1028 U4, WCAG 2.5.7): a branch has a way to a new
//: parent that is not a drag. A searchable list of every topic it may go under
//: (not itself or anything in its own branch, not the parent it already has),
//: then the same `wbMapTransplant` a drop uses, so the cycle check and the one
//: Undo step are the drag's own. Keys: M; the topic menu, palette and sheet.
function wbMapMoveUnder(id) {
  const index = wbMapIndex();
  const node = index.byId.get(id);
  if (!node) return;
  const own = new Set(wbMapSubtree(index, id).map((o) => o.id));
  const options = index.nodes.filter((n) => !own.has(n.id) && n.id !== node.parent_id);
  if (!options.length) {
    toast("There is nowhere else to put this topic.", "info");
    return;
  }
  const shell = pickerDialog({
    title: "Move under…",
    about: `Pick the topic that “${wbMapLabel(node) || "this topic"}” and its branch go under.`,
    placeholder: "Search topics…",
  });
  const paint = () => {
    const term = shell.search.value.trim().toLowerCase();
    const rows = options.filter((n) => !term || (wbMapLabel(n) || "").toLowerCase().includes(term)).slice(0, 80);
    if (!rows.length) {
      const none = document.createElement("li");
      none.className = "muted entry-pick-about empty-line";
      none.textContent = "No topic matches.";
      shell.list.replaceChildren(none);
      return;
    }
    shell.list.replaceChildren(...rows.map((n) => {
      const li = document.createElement("li");
      const button = richPickerRow({ tag: "button", role: null, icon: "ph:tree-structure", label: wbMapLabel(n) || "Untitled topic" });
      button.addEventListener("click", () => shell.close(n.id));
      li.appendChild(button);
      return li;
    }));
  };
  shell.search.addEventListener("input", paint);
  paint();
  new Promise((resolve) => shell.open(resolve)).then((targetId) => {
    if (targetId != null) wbMapTransplant(node, targetId, false, { via: "menu" });
  });
}

//: **Ctrl+Enter: a parent topic** (XMind's Insert parent topic, which the map
//: lacked): a new topic takes this one's place among its siblings and this
//: one, with its branch, goes under it. The centre has no place to give up.
//: One Undo step: the move, whatever the tidy shifted, and the create.
async function wbMapInsertParent(id) {
  const boardId = window.currentBoardId;
  const index = wbMapIndex();
  const node = index.byId.get(id);
  if (!boardId || !node) return null;
  const parentId = node.parent_id != null && index.byId.has(node.parent_id) ? node.parent_id : null;
  if (parentId === null && wbMapLevels(index).get(id) === 0) {
    toast("The centre has no parent: add a topic beside it instead.");
    return null;
  }
  const rows = new Map(index.nodes.map((n) => [n.id, WB_KIND_INFO.object.payload(n)]));
  const created = await wbMapCreateNode({ parentId });
  if (!created) return null;
  //: Folded into the batch below, so one Ctrl+Z takes both back.
  if (wbStacks.undo[wbStacks.undo.length - 1]?.action === "create") wbStacks.undo.pop();
  created.data = { ...created.data, order: wbMapOrderKey(node) };
  await wbSaveObject(created);
  try {
    const moved = await apiJson(`/whiteboard/boards/${boardId}/nodes/${id}/move`, {
      method: "PUT",
      body: JSON.stringify({ parent_id: created.id }),
    });
    Object.assign(node, moved);
  } catch (err) {
    toast(err.message || voiceLine("failed", "move that topic"), true);
  }
  await wbMapTidyBranch(parentId);
  //: Undo runs these in order: the topic goes back before its new parent goes.
  const history = [{ action: "reparent", kind: "object", id, parentId }];
  for (const now of wbMapIndex().nodes) {
    const row = rows.get(now.id);
    if (row && (row.x !== now.x || row.y !== now.y)) history.push({ action: "move", kind: "object", id: now.id, before: row });
  }
  history.push({ action: "create", kind: "object", id: created.id });
  wbPushUndo({ action: "batch", entries: history });
  selectWbItem("object", created.id);
  renderWhiteboardNow();
  wbMapEditNode(created.id);
  return created;
}

//: **Which box an arrow goes to: what is drawn that way** (tester, 2026-12-26:
//: from the centre Left, Up and Down did nothing, and on a left-hand branch Left
//: and Right were swapped, because the keys read the tree as if every map grew to
//: the right). A box counts when its middle is past this one's edge. The nearest
//: of `kin` (parent, children, siblings) wins, so a branch is walked in tree
//: order; with no kin that way, the nearest of `others` not far off to one side.
//: Pure: boxes in, one of them or null out (`tests/test_map_arrows_screen.py`).
wbMapNavigate.target = function wbMapArrowTarget(from, kin, others, key) {
  const [main, cross] = key === "ArrowLeft" || key === "ArrowRight" ? ["X", "Y"] : ["Y", "X"];
  const sign = key === "ArrowRight" || key === "ArrowDown" ? 1 : -1;
  const mid = (box, axis) => (box[`min${axis}`] + box[`max${axis}`]) / 2;
  const edge = sign > 0 ? from[`max${main}`] : from[`min${main}`];
  const nearest = (boxes, reach) => {
    let best = null, bestScore = Infinity;
    for (const box of boxes) {
      if ((mid(box, main) - edge) * sign <= 0) continue;
      const along = Math.abs(mid(box, main) - mid(from, main));
      const aside = Math.max(0, box[`min${cross}`] - from[`max${cross}`], from[`min${cross}`] - box[`max${cross}`]);
      if (aside > along * reach) continue;
      //: The middles break a tie between two boxes equally far out and level.
      const score = along + 2 * aside + Math.abs(mid(box, cross) - mid(from, cross)) / 1000;
      if (score < bestScore) [best, bestScore] = [box, score];
    }
    return best;
  };
  return nearest(kin, Infinity) || nearest(others, 2);
};

function wbMapNavigate(id, key) {
  const index = wbMapIndex();
  const node = index.byId.get(id);
  if (!node) return false;
  const hidden = wbMapConcealed(index);
  const boxOf = (topic) => ({ ...wbItemBBox("object", topic), topic });
  const parent = index.byId.get(node.parent_id);
  const kin = new Set([parent, ...(index.childrenOf.get(id) || []), ...(parent ? index.childrenOf.get(parent.id) : index.roots)]);
  const shown = index.nodes.filter((n) => n.id !== id && !hidden.has(n.id));
  const target = wbMapNavigate.target(boxOf(node), shown.filter((n) => kin.has(n)).map(boxOf), shown.filter((n) => !kin.has(n)).map(boxOf), key)?.topic;
  if (!target) return false;
  selectWbItem("object", target.id);
  //: Said aloud as well as drawn (INBOX 445): which topic, and where it sits.
  wbAnnounce(`${wbItemSpokenName("object", target)}${wbMapLevelOf.words(target, index)}`);
  wbApplySelectionHighlight();
  wbUpdateSelectionBar();
  // Bring it on screen, but **only when it is actually off screen**.
  // Navigating into a node past the edge of the viewport reads exactly like
  // the key having done nothing, so the scroll has to happen; recentring on
  // every arrow instead makes the whole map lurch under you while you are
  // simply walking a branch you can already see, which is worse than either.
  wbMapRevealTopic(target);
  return true;
}

//: Does a client rectangle reach outside the one it should sit in.
function wbRectEscapes(node, view) {
  return node.left < view.left || node.right > view.right || node.top < view.top || node.bottom > view.bottom;
}

//: **Bring a topic into view, only when it is out of it** (the arrow keys'
//: rule above, and a new topic's: dogfood 2026-10-25 item 12, where Tab put a
//: child at x~1265 past the window's edge and the view stayed). Measured
//: against the canvas the board's own chrome leaves free, not the whole
//: container, so a topic under the top bar or the dock counts as hidden.
function wbMapRevealTopic(item) {
  const el = wbInstances.query(`.wb-object[data-id="${item.id}"]`);
  const container = wbInstances.container();
  if (!el || !container) return false;
  const free = typeof wbVisibleCanvasRect === "function" ? wbVisibleCanvasRect() : container.getBoundingClientRect();
  //: **Inside the slide's own margin counts as at the edge** (audit 1028 U24:
  //: the newest topic stood 5px from the canvas edge, "in view" to a plain
  //: containment test, so the view never moved and it read as cut off).
  const m = 24;
  const inset = { left: free.left + m, top: free.top + m, right: free.right - m, bottom: free.bottom - m };
  if (!wbRectEscapes(el.getBoundingClientRect(), inset)) return false;
  const box = wbItemBBox("object", item);
  if (!box) return false;
  //: With its parent when the two fit side by side (dog2 item 12): centring
  //: the child alone slid the root under the left rail at 700, so the topic
  //: you branched from left the screen as its child arrived.
  const parentItem = item.parent_id != null ? (wbState.objects || []).find((o) => o.id === item.parent_id) : null;
  const pBox = parentItem ? wbItemBBox("object", parentItem) : null;
  const k = d3.zoomTransform(container).k || 1;
  const area = wbFreeArea(container);
  const both = pBox && {
    minX: Math.min(box.minX, pBox.minX), minY: Math.min(box.minY, pBox.minY),
    maxX: Math.max(box.maxX, pBox.maxX), maxY: Math.max(box.maxY, pBox.maxY),
  };
  const fits = both && (both.maxX - both.minX) * k <= area.right - area.left - 32 && (both.maxY - both.minY) * k <= area.bottom - area.top - 32;
  const want = fits ? both : box;
  //: **The least move that brings it in, not a recentre** (mapdog-1026: Tab
  //: three levels deep centred the new topic and the root was left 16px from
  //: the window's edge, a 627px pan). Each axis slides only as far as the
  //: topic (with its parent) needs, to a 24px margin inside the free area, so
  //: what was on screen mostly stays where it was. A view too small to read
  //: still eases up to a legible zoom, which is `wbCenterOn`'s job.
  if (k < 0.55) {
    wbCenterOn(want, { animate: true });
    return true;
  }
  const t = d3.zoomTransform(container);
  const slide = (lo, hi, a0, a1) => {
    let d = 0;
    if (hi > a1 - m) d = a1 - m - hi;
    if (lo + d < a0 + m) d = a0 + m - lo;
    return d;
  };
  const dx = slide(t.x + k * want.minX, t.x + k * want.maxX, area.left, area.right);
  const dy = slide(t.y + k * want.minY, t.y + k * want.maxY, area.top, area.bottom);
  if (!dx && !dy) return false;
  d3.select(container).transition().duration(300).call(wbZoom.transform, d3.zoomIdentity.translate(t.x + dx, t.y + dy).scale(t.k));
  return true;
}

//: F2 / double-click: rename in place, through the same two functions a text
//: box uses. A reference node has no text of its own: its label is the note's,
//: and editing it here would either lie or silently rename the note.
function wbMapEditNode(id, { now = false } = {}) {
  //: A topic the outline's Enter made is typed in the outline (decision 33).
  if (wbOutlineState.adding) {
    wbMapTypeahead = null;
    wbOutlineTakeNewTopic(id);
    return;
  }
  const node = (wbState.objects || []).find((o) => o.id === id);
  if (!node || node.kind !== "topic") wbMapTypeahead = null;
  if (!node) return;
  if (node.kind !== "topic") {
    wbMapEditCaption(node);
    return;
  }
  // The render that just ran replaced this element, so it is looked up fresh
  // rather than kept from before, the same trap `wbCreateTextBox` documents.
  //: `now` when the caller has just drawn it synchronously (the add path,
  //: FEAT-02's 100ms gate): waiting a frame was a frame of the gate spent on
  //: nothing, and the frame's own style pass is then the editor's.
  const open = () => {
    const typed = wbMapTypeahead?.text || "";
    const commit = Boolean(wbMapTypeahead?.commit);
    wbMapTypeahead = null;
    const el = wbInstances.query(`.wb-object[data-id="${id}"] .wb-map-text`);
    if (!el) return;
    wbBeginTextEdit(el);
    // Select the whole label so the first keystroke replaces it: a new node
    // arrives empty, and a renamed one is almost always being replaced rather
    // than edited. Keys typed before the editor opened replace it instead,
    // with the caret after them.
    if (typed) el.textContent = typed;
    const range = document.createRange();
    range.selectNodeContents(el);
    if (typed) range.collapse(false);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    //: The Enter typed ahead (`wbMapCatchTypeahead`): the blur is the same
    //: commit the editor's own Enter makes.
    if (commit) el.blur();
  };
  if (now) open();
  else wbMapCache.defer(open, 1);
}

//: **A reference node's own words** (B38). Its name is the item's, so a
//: rename here is a caption on the node: the item is untouched, the tree
//: still resolves the item's name, and typing the item's own name back (or
//: the caption cleared by the Reset row) returns the node to following it.
//: Escape answers "" like an empty field, so an empty answer changes nothing.
async function wbMapEditCaption(node) {
  const resolved = window.wbMapState?.labels?.get(node.id) || "";
  const current = node.data?.caption || resolved;
  const answer = String((await promptDialog("What should this topic say?", current, { confirmLabel: "Rename the topic" })) ?? "").trim();
  if (!answer || answer === current) return;
  await wbMapSetNodeStyle(node, { caption: answer === resolved ? null : answer.slice(0, 120) });
  renderWhiteboardNow();
}

//: **A map always keeps one topic** (MINDMAP_PLAN.md §12.0, decided after the
//: owner asked "should the user even be able to delete the primary core
//: node??").
//:
//: Not a taste call: every way of adding a node hangs off a node that is
//: already on the map (Tab on the selection, the hover +, the node's own
//: right-click menu), so the delete that empties a map is the delete that
//: removes the way to undo itself. The empty-state panel is the net under
//: this; the refusal is the rule.
//:
//: Refusing without an alternative would just be a wall, so the refusal
//: carries the action someone emptying a map actually wants: clear it and
//: start again from one blank topic.
function wbMapDeleteEmptiesMap(id) {
  if (!wbIsMap()) return false;
  const index = wbMapIndex();
  if (!index.byId.has(id)) return false;
  return index.nodes.length - wbMapSubtree(index, id).length <= 0;
}

function wbMapRefuseLastTopic() {
  toastAction(
    "A map keeps at least one topic, so this one stays.",
    "Clear the map",
    wbMapClearToOneTopic
  );
}

//: Delete: the subtree, with a real Undo rather than a confirm dialog.
//:
//: `DELETE /whiteboard/objects/{id}` returns the whole deleted subtree, rows
//: and positions included, precisely so this can put it back (§9.1). A confirm
//: dialog asks you to predict what you are about to lose; an undo shows you.
//: The re-create walks the returned list in order, it comes back parents
//: first: and maps each old id to its new one, so the tree comes back with
//: the shape it had rather than as a heap of roots.
async function wbMapDeleteSubtree(id) {
  const boardId = window.currentBoardId;
  const node = (wbState.objects || []).find((o) => o.id === id);
  if (!boardId || !node) return;
  if (wbMapDeleteEmptiesMap(id)) {
    wbMapRefuseLastTopic();
    return;
  }
  let deleted = [];
  //: The cross-links that went with the branch (the server drops them with
  //: their topics and now hands them back), kept on the entry so Undo draws
  //: them again between the restored topics (INBOX 445, second audit).
  let links = [];
  try {
    const res = await apiJson(`/whiteboard/objects/${id}`, { method: "DELETE" });
    deleted = Array.isArray(res.deleted) ? res.deleted : [];
    links = Array.isArray(res.links) ? res.links : [];
  } catch (err) {
    toast(err.message || voiceLine("failed", "delete that"), true);
    return;
  }
  const gone = new Set(deleted.map((row) => row.id));
  const goneLinks = new Set(links.map((link) => link.id));
  wbState.objects = (wbState.objects || []).filter((o) => !gone.has(o.id));
  wbState.sketches = (wbState.sketches || []).filter((k) => !goneLinks.has(k.id));
  clearWbSelection();
  wbScheduleRender();
  //: **On the board's own undo stack, so Ctrl+Z brings it back** (INBOX 445).
  //: The only way back used to be the toast's button: measured, Delete then
  //: Ctrl+Z restored nothing and took back whatever had been done *before*
  //: the delete instead. The toast's Undo is now the same entry, taken off
  //: the stack wherever it sits, so the two can never restore it twice.
  const entry = { action: "subtree", kind: "object", rows: deleted, links };
  const count = deleted.length;
  //: Inside a recorded gesture the gesture pushes the one step for the whole
  //: act; the toast's Undo is then the board's own.
  if (wbStacks.depth > 0) {
    toastAction(`Deleted ${nounCount(count, "topic")}.`, "Undo", () => wbUndo());
    return;
  }
  wbPushUndo(entry);
  toastAction(
    `Deleted ${nounCount(count, "topic")}.`,
    "Undo",
    async () => {
      const at = wbStacks.undo.lastIndexOf(entry);
      if (at === -1) return; // already taken back with Ctrl+Z
      if (at === wbStacks.undo.length - 1) {
        await wbUndo();
        return;
      }
      wbStacks.undo.splice(at, 1);
      wbUpdateUndoRedoButtons();
      await wbMapRestoreRows(deleted, links);
      await wbRefreshMapState();
      renderWhiteboardNow();
    }
  );
}
