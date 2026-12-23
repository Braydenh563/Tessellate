// panel-edges.js: which edge or corner of a movable panel a point names, for the resize cursor and the press, and the head's position menu.
// Moved out of panel-movable.js for the file size cap (L624); loads right after it and hangs on its `panelAdopt`.
(() => {
  const {
    PANEL_SKIP, panelAdopt, panelDock, panelMovableOn, panelMoved, panelPinned, panelPushOn, panelPushToggle, panelReset, panelSave, panelScrimOf, panelSt, panelZoneFor,
  } = panelId.kit;
  //: **Every edge and corner resizes (INBOX 1536, the owner: "can you make the
  //: edges and corners of popups resizable??")**: the outer 6 pixels of
  //: a movable panel. The box is read once as the pointer comes in (`st.rim`,
  //: dropped on every save), so a hover reads no layout; `data-rim` names the
  //: edge for the cursor, and a press there resizes from it with the opposite
  //: edge held still. The right edge of a panel that scrolls is 3px, so its
  //: scrollbar keeps most of its width. The corner grip stays the keyboard route.
  //: A property, not a name: the shared scope is at its cap (test_global_scope_ratchet).
  //: The edge a point names: 6px on a side, 16px each way at a corner (INBOX
  //: 1552). The card's rounded corner clips hit testing, so the last few pixels
  //: of a corner belong to the backdrop; a corner reached from 16px in sits
  //: inside the curve, and a press on the backdrop inside the box still counts.
  //: A point outside the box names nothing: a select's list escaped into a dialog hangs past
  //: it as its DOM child, and a row above it read as "n" and resized (INBOX 2026-12-13).
  //: **The top edge is a wider catch** (the owner, 2026-12-22: "it is hard to adjust panel heights from the top edge
  //: on all panels"): 6px sat inside a head that drags the panel, so a near miss moved it. Now it is 12px down to the
  //: head's own controls, which keep 6 (`r.head`), and every edge also catches 8px out over the dimmed layer (`r.out`).
  panelAdopt.rimEdge = (r, x, y) => {
    const c = (a, b) => (a < 16 && b < 16);
    const [t, b, l, rt] = [y - r.top, r.bottom - y, x - r.left, r.right - x];
    if (Math.min(t, b, l, rt) < -(r.out || 0)) return "";
    const corner = c(t, l) ? "nw" : c(t, rt) ? "ne" : c(b, l) ? "sw" : c(b, rt) ? "se" : "";
    const v = t < (r.head || 6) ? "n" : b < 6 ? "s" : "";
    const h = l < 6 ? "w" : rt < (r.bar ? 3 : 6) ? "e" : "";
    return corner || v + h;
  };
  //: What the point is over decides how far the edges reach: the dimmed layer, a control, or the panel itself.
  panelAdopt.rimOver = (rim, panel, target) => {
    rim.out = target === panelScrimOf(panel) ? 8 : 0;
    rim.head = target.closest(PANEL_SKIP) ? 6 : 12;
    return rim;
  };
  panelAdopt.rimHover = (e) => {
    const scrim = e.currentTarget;
    const panel = scrim.classList.contains("panel-movable-on") ? scrim : scrim.querySelector(".panel-movable-on");
    if (!panel) return;
    //: Off the dimmed layer and into the panel: the layer's edge cursor goes, or everything in the panel with no
    //: cursor of its own inherits it (the owner, 2026-12-22: the up and down arrows over the enlarged companion).
    if (scrim !== panel && e.target !== scrim) return void (scrim.style.cursor &&= "");
    const st = panelSt(panel);
    if (e.buttons || panel.classList.contains("panel-moving") || !panelMovableOn()) return;
    if (!st.rim) {
      const r = panel.getBoundingClientRect();
      st.rim = { top: r.top, bottom: r.bottom, left: r.left, right: r.right, bar: panel.scrollHeight > panel.clientHeight };
    }
    panelAdopt.rimOver(st.rim, panel, e.target);
    const edge = scrim !== panel || e.target.closest(".panel-movable-on") === panel ? panelAdopt.rimEdge(st.rim, e.clientX, e.clientY) : "";
    if (scrim !== panel) scrim.style.cursor = { n: "ns-resize", s: "ns-resize", e: "ew-resize", w: "ew-resize", ne: "nesw-resize", sw: "nesw-resize", nw: "nwse-resize", se: "nwse-resize" }[edge] || "";
    if ((panel.dataset.rim || "") !== edge) {
      if (edge) panel.dataset.rim = edge;
      else delete panel.dataset.rim;
    }
  };
  //: **The edge is named again at the press** (INBOX 1630, "chooses the wrong
  //: edge resize like a corner for an edge"): the hover reads the box once, so a
  //: panel that moved or changed size under a still pointer (the graph's panel
  //: follows its note and grows as its body loads) kept naming the edge of its old
  //: box. A press is the one moment a layout read is free, so it names the edge
  //: from the box as it is now, and presses off every edge resize nothing.
  panelAdopt.rimFresh = (panel, e) => {
    const r = panel.getBoundingClientRect();
    const st = panelSt(panel);
    st.rim = { top: r.top, bottom: r.bottom, left: r.left, right: r.right, bar: panel.scrollHeight > panel.clientHeight };
    const edge = panelAdopt.rimEdge(panelAdopt.rimOver(st.rim, panel, e.target), e.clientX, e.clientY);
    if (edge) panel.dataset.rim = edge;
    else delete panel.dataset.rim;
    return edge;
  };
  //: The click that ends the drag lands on the backdrop, which may close the dialog.
  panelAdopt.eatClick = () => {
    const eat = (ev) => { ev.stopPropagation(); ev.preventDefault(); };
    document.addEventListener("click", eat, { capture: true, once: true });
    document.addEventListener("pointerup", () => setTimeout(() => document.removeEventListener("click", eat, true), 80), { capture: true, once: true });
  };
  //: The panel's own moves, and the dimmed layer's round it (`r.out`).
  panelAdopt.rimWatch = (panel) => {
    panel.addEventListener("pointermove", panelAdopt.rimHover);
    const scrim = panelScrimOf(panel);
    if (scrim && scrim !== panel) scrim.addEventListener("pointermove", panelAdopt.rimHover);
  };
  //: **One menu for where a panel sits** (the owner, 2026-12-22: "the dragging, resizing, docking and adjustment of
  //: panels needs a full refurbishment"). A dock was found only by dragging a head to a screen edge, and the head
  //: carried two glyphs, put back and move aside, that came and went. The menu names every place, marks the one the
  //: panel is in and holds both of those; the drag, the title's double-click and Home stay. A zone the panel does
  //: not allow (`data-panel-zones`) is left out. The rows are made at each press, so they read the panel as it is.
  const PANEL_PLACES = [
    ["left", "ph:square-half Dock to the left"],
    ["right", "ph:square-half Dock to the right"],
    ["bottom", "ph:square-half-bottom Dock to the bottom"],
    ["max", "ph:arrows-out Fill the window"],
  ];
  function panelPlaceRows(panel) {
    const st = panelSt(panel);
    const moved = panelMoved(st);
    const rows = PANEL_PLACES.filter(([zone]) => panelZoneFor(panel, zone)).map(([zone, label]) => ({
      label, group: "place", radio: true, current: st.dock === zone,
      run: () => { panelDock(panel, st, zone); panelSave(panel); },
    }));
    rows.push({
      label: "ph:arrow-counter-clockwise Put back in the middle", group: "place", radio: true, current: !moved,
      title: "The title bar's double-click does it too", run: () => panelReset(panel),
    });
    if (panelPinned(panel)) rows.push({
      label: "ph:columns Move the app aside", group: "app", current: panelPushOn(),
      title: "Beside a side dock, not under it", run: panelPushToggle,
    });
    //: The switch itself, not a door to it: Settings would open under the panel that asked.
    const kept = prefs.get("panel-pos", "on") !== "off";
    rows.push({
      label: "ph:push-pin Remember places and sizes", group: "app", current: kept, title: "Also in Settings, Appearance",
      run: () => {
        prefs.set("panel-pos", kept ? "off" : "on");
        const box = document.getElementById("panel-restore-toggle");
        if (box) box.checked = !kept;
      },
    });
    return rows;
  }
  //: One glyph for both sides, turned over for the left: the filled half is the side the panel takes.
  const panelPlaceFlip = (menu, panel) => {
    if (panelZoneFor(panel, "left")) menu.querySelector(".ph-square-half")?.classList.add("panel-place-flip");
  };
  panelAdopt.placeMenu = (panel) => {
    const wrap = kebabMenu(null, "Panel position");
    wrap.classList.add("panel-place");
    const opener = wrap.firstElementChild;
    setLabel(opener, "ph:layout");
    opener.classList.add("dialog-head-btn", "ghost");
    let menu = null;
    wrap.addEventListener("click", (e) => {
      if (!opener.contains(e.target)) return;
      if (menu) {
        menu.replaceChildren();
        kebabMenu.rows(menu, panelPlaceRows(panel));
        panelPlaceFlip(menu, panel);
        return;
      }
      e.stopPropagation();
      kebabMenu.fill(wrap, panelPlaceRows(panel), "Panel position");
      menu = wrap.lastElementChild; //: before the press: an open menu stands in `body`, and the wrap's last child is the button
      wrap.press();
      panelPlaceFlip(menu, panel);
    }, true);
    return wrap;
  };
  //: A panel opened while these files were still arriving was passed over (`panelAdopt`): the laid out ones now.
  if (typeof document !== "undefined" && document.querySelectorAll) {
    for (const head of document.querySelectorAll('dialog .dialog-head, [role="dialog"] .dialog-head')) {
      if (head.getClientRects().length) panelAdopt(panelId.sweep.panelOf(head));
    }
  }
})();
