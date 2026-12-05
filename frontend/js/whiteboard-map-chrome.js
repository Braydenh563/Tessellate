// whiteboard-map-chrome.js: the map's chrome kept in step with the selection: which lines show their waypoint
// handles, and the strip, dock and view controls (`wbSyncMapChrome`). Split out of whiteboard-map-radial.js
// (LEDGER L624, the 800-line bar); loads right after it, plain top-level functions called at run time only.

//: **Which lines show their waypoint handle without being pointed at.**
//:
//: Two routes, and the second is not a luxury. Hover (the `<g>` wrapper, in
//: the stylesheet) is the one that always works, because it needs nothing
//: selected and so never has the map strip over it. This one is the other
//: half: the lines of the topic you have selected show their handles while it
//: is selected, which is the route a keyboard selection reaches and the one
//: that says the control exists at all. A cheap attribute toggle over elements
//: the render already built, so it can run on every selection change rather
//: than forcing a re-render.
//: **Only the handles that change are touched** (FEAT-02's 100ms gate): this
//: walked every handle on the map twice per add and toggled each one (12ms
//: at 301 topics). The handles shown are the selected topic's own lines, so
//: the ones to show are found by their ends, and the ones to hide are the
//: ones showing now.
function wbSyncMapEdgeHandles() {
  const group = wbInstances.query("#wb-zoom-group .wb-map-edges");
  if (!group) return;
  const selected = wbIsMap() && wbMultiSelection.size <= 1 ? wbSelectedMapNode() : null;
  const id = selected ? String(selected.id) : null;
  const want = new Set();
  const cache = group._wbMapEdges;
  if (id && cache instanceof Map) {
    for (const [key, held] of cache) {
      const cut = key.indexOf(":");
      if (key.slice(0, cut) !== id && key.slice(cut + 1) !== id) continue;
      const handle = held.wrap.querySelector(".wb-map-edge-handle") || wbRenderMapEdges.grips(held.wrap);
      if (handle) want.add(handle);
    }
  }
  //: The line's own `<g>` carries the class too: the two end grips are shown by
  //: it, where a `:has()` on the handle made every class write on the board
  //: re-match two hundred lines (OPEN 813).
  for (const handle of group.querySelectorAll(".wb-map-edge-handle.is-shown")) {
    if (!want.has(handle)) wbMapEdgeShown(handle, false);
  }
  for (const handle of want) if (!handle.classList.contains("is-shown")) wbMapEdgeShown(handle, true);
  //: **The selected topic's lines are drawn last** (K31): SVG takes the
  //: pointer in paint order, and a sibling line sharing a leg (an elbow's
  //: trunk, a stack of topics under one another) lay over this line's end
  //: grips, so they could be seen and not pressed. Moved only when not
  //: already at the end; the next render puts the tree order back first.
  const wraps = new Set([...want].map((handle) => handle.parentNode).filter(Boolean));
  let at = group.lastElementChild;
  let last = 0;
  while (at && wraps.has(at)) {
    last += 1;
    at = at.previousElementSibling;
  }
  if (last < wraps.size) for (const wrap of wraps) group.appendChild(wrap);
  //: **The selected topic's own lines lend their middle to its grips**
  //: (MINDMAP_PLAN 15, row 3): their mid-line `+` sat under the add row and
  //: the waypoint handle (`deepen72a.js`, 4 overlaps at 1440, 8 at 390), so a
  //: press there was a guess between three controls. Hover still finds it
  //: on every other line.
  const layer = wbInstances.query("#wb-html-layer .wb-map-plus-layer");
  if (!layer) return;
  const aside = new Set(id ? layer.querySelectorAll(`.wb-map-edge-plus[data-parent="${id}"], .wb-map-edge-plus[data-child="${id}"]`) : []);
  for (const plus of layer.querySelectorAll(".wb-map-edge-plus.is-aside")) {
    if (!aside.has(plus)) plus.classList.remove("is-aside");
  }
  for (const plus of aside) plus.classList.add("is-aside");
}

function wbSyncMapChrome() {
  wbApplyMapFont();
  //: A note open on the board being left goes with it (decision 18).
  if (wbMapNoteState && !wbInstances.query(`.wb-object[data-id="${wbMapNoteState.id}"]`)) wbMapCloseNote();
  //: The map's line style can change here, and the cross-link tool draws it.
  if (wbIsMap()) wbSyncConnectWords(true);
  const isMap = wbIsMap();
  wbSyncToolSurfaces(isMap);
  wbSyncMapToolState();
  // A map that grows downward puts the branch spine on the node's top edge and
  // its chevron underneath: decided once here as a class on the view rather
  // than per node, since it is a property of the layout, not of any one node.
  document.getElementById("library-view-whiteboard")
    ?.classList.toggle("wb-map-down", isMap && wbMapLayout() === "tree-down");
  //: The switch says what it will do, not what the board is: a button whose
  //: label is the current state reads as a toggle that is already on, and this
  //: one changes the board rather than reporting it.
  const kind = document.getElementById("wb-board-kind-label");
  if (kind) kind.textContent = isMap ? "Turn into a whiteboard" : "Turn into a mind map";
  //: **The board menus a map has no use for** (MINDMAP_PLAN §12.5, INBOX 200:
  //: "what controls and tools are available and where"). The dock already
  //: hides thirteen board-only tools on a map (`wbSyncToolSurfaces`); the top
  //: bar was still offering the same things again as menus. Insert places a
  //: sticky, a text box, a shape or a bare note card, none of which a tree can
  //: hold (everything on a map is a node with a parent, which is what the map
  //: strip's own "Add from the library" makes). Arrange aligns, distributes
  //: and re-orders by hand, which is the layout's job on a map. Measured on a
  //: map of twelve topics before this: 60 controls reachable from the top bar,
  //: 21 of them board-only.
  //:
  //: Hidden, not disabled, for the reason the chip and the layout picker
  //: already are: a whole menu that can never apply here is not something to
  //: read past on every map.
  //:
  //: **Kept in the markup, and found through its button** (MINDMAP_PLAN
  //: decision 16). The two menus are not dead: the one top bar serves both
  //: kinds, and a board needs all 20 of their controls. And the wrap is
  //: found from the toggle, never from the menu, because an open menu that
  //: `escapeAndCapMenu` has moved to <body> is no longer inside its wrap:
  //: measured at 1280x520, Insert open on a board and a map opened without a
  //: click elsewhere (a view address, a keyboard path) left both toggles
  //: drawn on the map. The menu is closed and put home first, so the next
  //: board opens it from where it was built.
  for (const id of ["wb-insert-menu", "wb-arrange-menu"]) {
    const menu = document.getElementById(id);
    const toggle = document.querySelector(`.wb-topbar [aria-controls="${id}"]`);
    const wrap = toggle?.closest(".wb-board-menu-wrap");
    if (wrap) wrap.hidden = isMap;
    if (isMap && menu) {
      menu.classList.add("hidden");
      toggle?.setAttribute("aria-expanded", "false");
      restoreEscapedMenu(menu);
      menu.style.maxHeight = "";
    }
  }
  const chip = document.getElementById("wb-map-chip");
  const picker = document.getElementById("wb-map-layout");
  const tidy = document.getElementById("wb-map-tidy");
  if (chip) chip.hidden = !isMap;
  if (tidy) tidy.hidden = !isMap;
  if (picker) {
    picker.hidden = !isMap;
    picker.value = wbMapLayout();
  }
  wbSyncMapLinkStyle(isMap);
  //: Phase 5's own chrome. All of it is a *view* of the map, so it is synced
  //: from the same place the layout picker is rather than from wherever each
  //: happened to be changed: the failure this avoids is a control that reports
  //: a state the canvas disagrees with.
  const perspective = document.getElementById("wb-map-perspective");
  if (perspective) {
    perspective.value = wbMapPerspective();
    const row = perspective.closest(".wb-menu-row");
    if (row) row.hidden = !isMap;
  }
  const statsRow = document.getElementById("wb-map-stats-item");
  if (statsRow) statsRow.hidden = !isMap;
  const expandRow = document.getElementById("wb-map-expand-all");
  if (expandRow) expandRow.hidden = !isMap;
  const foldRow = document.getElementById("wb-map-fold-all");
  if (foldRow) foldRow.hidden = !isMap;
  const themeRow = document.getElementById("wb-map-theme-item");
  if (themeRow) themeRow.hidden = !isMap;
  //: The numbering switch (decision 17) says what the map does now.
  const numbered = document.getElementById("wb-map-numbered");
  if (numbered) {
    numbered.checked = Boolean(isMap && window.wbMapState?.numbered);
    const row = numbered.closest(".wb-menu-row");
    if (row) row.hidden = !isMap;
  }
  const dim = document.getElementById("wb-map-dim");
  if (dim) {
    dim.checked = Boolean(isMap && wbMapDim.on);
    const row = dim.closest(".wb-menu-row");
    if (row) row.hidden = !isMap;
  }
  //: The group itself as well as its rows: on a board it held nothing but
  //: its own heading, a group of zero rows drawn between two that have some.
  const mapSection = document.getElementById("wb-view-map-section");
  if (mapSection) mapSection.hidden = !isMap;
  if (!isMap && wbMapFocusState) wbMapFocusState = null;
  wbSyncMapViews();
}
