(() => {
  // whiteboard-pan.js: middle-button pan, wheel and pinch zoom, the board settings controls (background, sticky fold, rough) and the export button; a section of initWhiteboard (L634).
  // Wrapped: initWhiteboard calls it once, passing the names it shares; nothing here runs at load.
  function wbInitPanPart1() {
    const container = d3.select("#whiteboard-container");
    //: **Middle button: the pan, and nothing else** (INBOX 167: "when I push
    //: down my middle scroll wheel on my mouse to pan the whiteboard, it is
    //: very glitch and jittery"). On Windows, Chromium and Edge start their
    //: own autoscroll on a middle-button press over anything scrollable unless
    //: the `mousedown` is default-prevented, so the page scrolled with the
    //: pointer while d3-zoom panned the board with it: two scrolls of one
    //: gesture, fighting. `mousedown`, not `pointerdown`: preventing the
    //: pointer event would also suppress the compatibility mouse event d3-zoom
    //: listens for and the pan would never start. Reasoned from the browser's
    //: documented behaviour; this sandbox has no autoscroll to observe.
    //: Registered in the capture phase and before the zoom behaviour: d3-zoom's
    //: own mousedown handler stops immediate propagation, so a bubbling
    //: listener added after it on the same element never runs at all
    //: (measured: the first version of this, added below `call(wbZoom)`,
    //: prevented nothing).
    //: On the window rather than the container: measured with a real press,
    //: the event's target was a layer over the board and the container's own
    //: capture listener never saw it, while a synthetic press on the container
    //: was prevented. Anything inside the boards view counts.
    //: The second half of the same report (INBOX 183: "panning ... by pressing
    //: down the scrollwheel with a mouse is horrible and doesnt work"). The
    //: autoscroll guard below was already here and is not enough on its own,
    //: because nothing else about the gesture said it was a pan: the cursor
    //: stayed an arrow over the board while the board moved under it, and the
    //: release fired an `auxclick`, which on Linux is also the primary-selection
    //: paste. A hand tool drag says "grabbing" the whole time; this now says the
    //: same thing through the same class the held-space pan uses, so the three
    //: ways to pan look identical while they run.
    //: A second finger on the board puts any drag in flight back and leaves the
    //: gesture to the zoom (INBOX 888; `wbIsSecondTouch` above). Capture, on the
    //: window, for the reason the middle-button listener below gives.
    //: **And the zoom has to be able to hear the first finger.** d3-drag listens
    //: for a touch's moves and ends on the element the touch began on, and ends
    //: each with `stopImmediatePropagation`, so with the first finger on a card
    //: its moves never reach d3-zoom on the container: measured, a pinch from a
    //: note moved the scale 1 to 1 (`wbpinch.js`) because the zoom only ever
    //: heard the second finger. For as long as two fingers are down the events
    //: are told not to stop, which leaves d3-drag's own bookkeeping to run its
    //: course (it ends its gesture on the finger's lift, and its handlers read
    //: the cancelled gesture and save nothing).
    wbTwoFingers(window);
    let wbPinching = false;
    window.addEventListener("touchstart", (event) => {
      if (event.touches.length < 2 || !event.target?.closest?.("#library-view-whiteboard")) return;
      wbPinching = true;
      wbCancelGesture();
    }, { capture: true, passive: true });
    for (const type of ["touchmove", "touchend", "touchcancel"]) {
      window.addEventListener(type, (event) => {
        if (!wbPinching) return;
        Object.defineProperty(event, "stopImmediatePropagation", { value() {}, configurable: true });
        if (type !== "touchmove" && event.touches.length === 0) wbPinching = false;
      }, { capture: true, passive: true });
    }
    const midPanClass = (on) => {
      wbMidPanHeld = on;
      wbInstances.container()?.classList.toggle("wb-mid-pan", on);
    };
    window.addEventListener("mousedown", (event) => {
      if (event.button === 1 && event.target?.closest?.("#library-view-whiteboard")) {
        event.preventDefault();
        midPanClass(true);
      }
    }, true);
    //: On the window, not the container: a pan that ends with the pointer over
    //: the top bar or off the window would otherwise leave the grabbing cursor
    //: on for good, which is exactly the shape the stray marquee had.
    for (const end of ["mouseup", "blur", "pointercancel"]) {
      window.addEventListener(end, (event) => {
        if (end !== "mouseup" || event.button === 1) midPanClass(false);
      }, true);
    }
    //: The middle release itself: an `auxclick` inside the board is the tail of
    //: a pan and never a command, and letting it through is what makes a pan
    //: paste on Linux or open a link in a card in a new tab.
    window.addEventListener("auxclick", (event) => {
      if (event.button === 1 && event.target?.closest?.("#library-view-whiteboard")) event.preventDefault();
    }, true);
    container.call(wbZoom).on("dblclick.zoom", null);
    //: Pan and zoom listeners: `view`, so a read-only embed gets them too.
    wbInstances.on("scroll", wbFoldNativeScroll, undefined, true);
    // Shift+wheel pans sideways; every other wheel is d3-zoom's, by
    // `wbZoomFilter`, which prevents the page scrolling too. `passive: false`
    // here so the page behind the board does not scroll on a shifted wheel.
    if (!container.node().dataset.wbWheelPan) {
      container.node().dataset.wbWheelPan = "1";
      wbInstances.on("wheel", (e) => {
        //: **A wheel held down is a pan, not a scroll** (the owner, 2026-09-24,
        //: from the desktop window: the middle-button pan "jerks repeatedly to
        //: the left side of the screen until i let go"). Pressing a wheel hard
        //: enough to click it rocks it on most Windows mice, and a rocked wheel
        //: is a horizontal wheel event, repeated for as long as it is held.
        //: Each one panned the board sideways on top of d3-zoom's own drag,
        //: which keeps the pressed point under the pointer from wherever the
        //: board then is: measured with a tilt between every move of a 300px
        //: drag, the board ran 3300 to 3600px sideways whichever way the hand
        //: went (`midpanwheel.js`). While the middle button is down the drag
        //: is the only thing that moves the board; the event is still
        //: prevented so the page behind cannot scroll either. `buttons` for
        //: the press the event itself reports, the flag for a driver whose
        //: synthetic wheel events carry no buttons at all.
        if ((e.buttons & 4) === 4 || wbMidPanHeld) {
          e.preventDefault();
          return;
        }
        if (e.ctrlKey || e.metaKey || !(e.shiftKey || wbTrackpadPan(e))) return;
        e.preventDefault();
        const el = d3.select(e.currentTarget);
        const k = d3.zoomTransform(el.node()).k || 1;
        const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1;
        let dx = e.deltaX * unit, dy = e.deltaY * unit;
        //: Shift+wheel on a mouse turns the notch sideways; a trackpad scroll
        //: already carries both axes and keeps them.
        if (!dx && !wbTrackpadPan(e)) { dx = dy; dy = 0; }
        el.call(wbZoom.translateBy, -dx / k, -dy / k);
      }, { passive: false }, true);
    }
    
    // Toolbar hooks
    document.getElementById("wb-zoom-in").addEventListener("click", () => wbZoomStep(1.2, { duration: 250, usePointer: false }));
    document.getElementById("wb-zoom-out").addEventListener("click", () => wbZoomStep(0.8, { duration: 250, usePointer: false }));
    // Was `wbZoom.transform(d3.zoomIdentity)`, a reset to 100% at the origin,
    // under a button labelled "Fit to Screen". See `wbZoomToFit`.
    document.getElementById("wb-zoom-fit").addEventListener("click", () => wbZoomToFit());
    //: The level is a typeable field (value-field.js); drawn now, since the markup holds only its host.
    wbShowZoomLevel(d3.zoomTransform(wbInstances.container()).k || 1);

    // **An arrow, not the function directly.** `addEventListener` passes the
    // click event as the first argument, which would land in
    // `toggleWhiteboardFullscreen`'s own `force` parameter: a `MouseEvent` is
    // truthy, so `force === undefined` was never true and the toggle could
    // only ever turn full screen *on*. Reported as "I cant exit full screen
    // mode in the whiteboard".
    document.getElementById("wb-fullscreen")?.addEventListener("click", () => toggleWhiteboardFullscreen());

    // --- Navigator ----------------------------------------------------------
    document.getElementById("wb-navigator-close")?.addEventListener("click", () => wbToggleNavigator(false));
    document.getElementById("wb-navigator-fit")?.addEventListener("click", () => wbZoomToFit());
    const navMap = document.getElementById("wb-navigator-map");
    return { navMap };
  }

  function wbInitPanPart2({ navMap }) {
    if (navMap) {
      // Pointer events rather than mouse events, so a pen or a touch drag on a
      // tablet moves the viewport too, this is a drawing app, and the board is
      // reachable from a touchscreen. The drag itself, and why it is shaped as
      // it is, is at `wbNavigatorDragStart`.
      navMap.addEventListener("pointerdown", wbNavigatorDragStart);
      navMap.addEventListener("pointermove", wbNavigatorDragMove);
      navMap.addEventListener("pointerup", wbNavigatorDragEnd);
      navMap.addEventListener("pointercancel", wbNavigatorDragEnd);
      navMap.addEventListener("lostpointercapture", wbNavigatorDragEnd);
    }
    try {
      if (prefs.get("wb-navigator-open", null) === "1") wbToggleNavigator(true);
    } catch {
      /* private mode: open it by hand */
    }

    // --- Find a card on this board ------------------------------------------
    document.getElementById("wb-search-close")?.addEventListener("click", wbCloseBoardSearch);
    document.getElementById("wb-search-prev")?.addEventListener("click", () => wbBoardSearchGo(-1));
    document.getElementById("wb-search-next")?.addEventListener("click", () => wbBoardSearchGo(1));
    const searchInput = document.getElementById("wb-search-input");
    if (searchInput) {
      //: Debounced 120 ms: a full search per keystroke cost 80 to 100 ms on 500 items (L-whiteboard-97).
      let findTimer = 0;
      const findNow = () => {
        clearTimeout(findTimer);
        findTimer = 0;
        wbBoardSearchRun(searchInput.value);
      };
      searchInput.addEventListener("input", () => {
        clearTimeout(findTimer);
        findTimer = setTimeout(findNow, 120);
      });
      searchInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          if (findTimer) findNow();
          // Enter re-runs nothing: the matches are already live from `input`.
          // It only steps, which is what every find bar in every editor does.
          wbBoardSearchGo(event.shiftKey ? -1 : 1);
        } else if (event.key === "Escape") {
          event.preventDefault();
          wbCloseBoardSearch();
        }
      });
    }
    
    //: The top bar's Sidebar button opens and closes the board's sidebar
    //: (decision 26, whiteboard-library.js) on the tab it was left on.
    $("wb-add-note").addEventListener("click", () => {
      const panel = $("wb-sidebar-panel");
      if (panel && !panel.classList.contains("hidden")) wbCloseSidebar();
      else wbOpenSidebar(null);
    });

    const btnAddSketch = document.getElementById("wb-add-sketch");
    if (btnAddSketch) {
      btnAddSketch.addEventListener("click", () => {
        openSketch();
      });
    }

    const boardSelect = document.getElementById("wb-board-select");
    if (boardSelect) {
      boardSelect.addEventListener("change", async (e) => {
        window.currentBoardId = e.target.value || null;
        await fetchWhiteboardState();
        wbScheduleRender();
        // The look is the board's, so switching boards redraws it.
        await wbMigrateBackground();
        wbApplyBackground();
      });
    }
    //: Not `createNewBoard` itself: passed as the listener it received the click
    //: event as `preset`, and an Event is truthy, so the dialog opened with a
    //: kind nothing in the segment could match (INBOX 197).
    $("wb-new-board")?.addEventListener("click", () => createNewBoard());
    $("wb-rename-board")?.addEventListener("click", renameCurrentBoard);
    //: L348: the model names the board from what is on it, else its first words do; renamed through Rename's undoable path.
    $("wb-suggest-board-name")?.addEventListener("click", async () => {
      const boardId = window.currentBoardId;
      if (!boardId) return;
      const current = document.getElementById("wb-board-select")?.selectedOptions?.[0]?.dataset.title || "";
      const got = await apiJson(`/whiteboard/boards/${boardId}/suggest-title`, { method: "POST" }).catch((e) => toast(e.message, true));
      if (!got?.title || window.currentBoardId !== boardId) return;
      if (got.title === current) return void toast("No better name found, so it keeps this one.");
      try {
        const board = await apiJson(`/whiteboard/boards/${boardId}`, { method: "PUT", body: JSON.stringify({ title: got.title }) });
        await refreshBoardList(board);
        wbBoardPutStep(`Renamed the board to \u201c${board.title}\u201d`, boardId, { title: current }, { title: board.title });
        offerWikiRename(boardId, { renamed_from: current });
      } catch (err) {
        toast(err.message || voiceLine("failed", "rename that board"), true);
      }
    });
    $("wb-map-layout")?.addEventListener("change", (e) => wbMapSetLayout(e.target.value));
    $("wb-map-link-style")?.addEventListener("change", (e) => wbMapSetLinkStyle(e.target.value));
    for (const type of ["pointerover", "focusin"]) {
      wbInstances.on(type, (e) => {
        const node = e.target.closest?.(".wb-map-node");
        if (node) wbMapCache.part(node, "grip");
      }, { passive: true });
    }
    //: Phase 5's controls (§5 items 18 to 21). Wired here with the rest of the
    //: board chrome rather than inside their own render functions, which is the
    //: shape `tests/test_frontend_handlers.py` exists to keep: a listener added
    //: where an element is drawn is a listener added again every time it is
    //: redrawn.
    $("wb-map-perspective")?.addEventListener("change", (e) => wbMapSetPerspective(e.target.value));
    $("wb-map-theme-item")?.addEventListener("click", wbMapThemeDialog);
    $("wb-map-numbered")?.addEventListener("change", (e) => wbMapSetNumbered(e.target.checked));
    $("wb-map-dim")?.addEventListener("change", (e) => wbMapSetDim(e.target.checked));
    $("wb-map-stats-item")?.addEventListener("click", wbShowMapStats);
    $("wb-map-expand-all")?.addEventListener("click", wbMapExpandAll);
    $("wb-map-fold-all")?.addEventListener("click", () => wbMapFoldToLevel(1));
    $("wb-map-focus-less")?.addEventListener("click", () => wbMapStepFocus(-1));
    $("wb-map-focus-more")?.addEventListener("click", () => wbMapStepFocus(1));
    $("wb-map-focus-clear")?.addEventListener("click", wbMapClearFocus);
    $("wb-map-templates-dismiss")?.addEventListener("click", wbDismissMapTemplates);
    //: A root, because there is nothing on the map to hang it off: `null` as the
    //: parent is exactly what `wbMapAddChild` already means by a top-level
    //: topic, and it opens the new node for typing like every other add does.
    $("wb-map-empty-add")?.addEventListener("click", () => wbMapAddChild(null));
    //: The map dock (MINDMAP_PLAN.md §12.1 item 1). Every one of these already
    //: existed as a key or a hover affordance and nothing else, which is the
    //: owner's complaint in one line: "the mindmap needs to be more separated
    //: with its own controls". No new behaviour is written here on purpose,
    //: these call the same functions Tab, Enter, F and the node's own chevron
    //: call, so the two routes cannot drift.
    $("wb-map-add-root")?.addEventListener("click", () => wbMapAddChild(null));
    //: The emoji and icon library, on the dock of both surfaces (the owner,
    //: 2026-10-10: "Idk where it is or how to use it"); the picker opens
    //: beside the button that asked.
    for (const id of ["wb-add-sticker", "wb-map-add-sticker"]) {
      $(id)?.addEventListener("click", (event) => wbOpenStickerPicker(event.currentTarget));
    }
    //: Focus is one key in both directions (see the F handler), so it is one
    //: button in both directions too.
    $("wb-map-focus-here")?.addEventListener("click", () => {
      const node = wbSelectedMapNode();
      if (!node) return;
      if (wbMapFocusState && wbMapFocusState.id === node.id) wbMapClearFocus();
      else wbMapSetFocus(node.id);
    });
    return {};
  }

  function wbInitPanPart5() {
    //: The bar on the node's edge (item 177). Same empty-is-the-default rule as
    //: the shape above it: solid is what a map has always drawn, so choosing it
    //: stores nothing rather than pinning the node to today's stylesheet.
    //: A topic's shadow or glow (MINDMAP_PLAN §14.4). Empty is no effect of
    //: its own; `none` (the row a level with an effect adds) keeps it plain.
    $("wb-map-effect")?.addEventListener("change", (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      if (node) wbMapSetNodeStyle(node, { effect: e.target.value || null });
    });
    $("wb-map-spine")?.addEventListener("change", (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      if (node) wbMapSetNodeStyle(node, { spine: e.target.value || null });
    });
    //: The fill. Re-renders the board rather than the one node, the way the
    //: colour does: "Fill with its branch" changes every topic under this one.
    $("wb-map-fill")?.addEventListener("change", async (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      if (!node) return;
      await wbMapSetNodeStyle(node, { fill: e.target.value || null });
      renderWhiteboardNow();
      wbSyncMapFill(node);
    });
    //: The line into the selected topic (item 177). All three re-render the
    //: board rather than only the node, the way the link ring's own slots do: an
    //: edge belongs to two nodes and is drawn in the shared `.wb-map-edges`
    //: layer, so repainting one node cannot redraw it.
    $("wb-map-edge-width")?.addEventListener("change", async (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      if (!node) return;
      await wbMapSetNodeStyle(node, { edge_width: e.target.value || null });
      renderWhiteboardNow();
    });
    $("wb-map-edge-dashed")?.addEventListener("click", async () => {
      const node = wbSelectedMapNode();
      if (!node) return;
      await wbMapSetNodeStyle(node, { edge_dashed: wbMapToggleValue(node, "edge_dashed") });
      renderWhiteboardNow();
    });
    //: The label's look on that line (the board connector's four: size, colour,
    //: bold, chip), written beside `edge_label` and painted by `wbRenderMapEdges`.
    const labelLook = async (patch) => {
      const node = wbSelectedMapNode();
      if (!node) return;
      await wbMapSetNodeStyle(node, patch);
      renderWhiteboardNow();
    };
    $("wb-map-label-size")?.addEventListener("change", (e) => {
      const size = Math.max(8, Math.min(72, Math.round(Number(e.target.value) || 0)));
      labelLook({ edge_label_size: size && size !== 12 ? size : null });
    });
    $("wb-map-label-color")?.addEventListener("change", (e) => labelLook({ edge_label_color: e.target.value }));
    for (const [id, key] of [["wb-map-label-bold", "edge_label_bold"], ["wb-map-label-chip", "edge_label_chip"]]) {
      $(id)?.addEventListener("click", (e) => labelLook({ [key]: e.currentTarget.getAttribute("aria-pressed") === "true" ? null : true }));
    }
    $("wb-map-edge-arrow")?.addEventListener("click", async () => {
      const node = wbSelectedMapNode();
      if (!node) return;
      //: Stored only when it differs from what this line would draw anyway, so
      //: a map does not fill up with fields pinning every branch to today's
      //: default: a ribbon has no head and a plain stroke has one.
      const want = !wbMapEdgeHasArrow(node);
      const fallback = !wbMapEdgeIsRibbon(node);
      await wbMapSetNodeStyle(node, {
        edge_arrow: want === fallback ? null : (want ? "on" : "off"),
      });
      renderWhiteboardNow();
    });
    //: The line's shape, from the link ring (§12.5). `curve` is stored as no
    //: value at all, the way the strip's "M" is: the default has to stay the
    //: default, or a map full of nodes pinned to "curve" would stop following a
    //: later change to how a map draws.
    $("wb-map-edge-shape")?.addEventListener("change", async (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      if (!node) return;
      await wbMapSetNodeStyle(node, { edge_style: e.target.value || null });
      renderWhiteboardNow();
    });
    //: Back to the branch, from the node ring (§12.5): it drops every choice the
    //: rest of this strip makes, so it is the last control in it.
    $("wb-map-reset")?.addEventListener("click", () => {
      const node = wbSelectedMapNode();
      if (node) wbMapResetToBranch(node.id);
    });
    $("wb-map-strip-color")?.addEventListener("change", async (e) => {
      const node = wbSelectedMapNode();
      if (!node) return;
      // A colour carries down the branch, so this one *does* redraw the board:
      // every descendant's card and every edge below it changes with it.
      wbPushUndo({ action: "move", kind: "object", id: node.id, before: WB_KIND_INFO.object.payload(node) });
      node.data = { ...node.data, color: e.target.value };
      await wbSaveObject(node);
      renderWhiteboardNow();
    });
    $("wb-map-tidy")?.addEventListener("click", async () => {
      const moved = await wbMapTidy({ quiet: true });
      toast(moved
        ? `Tidied ${nounCount(moved, "node")}.`
        : "Everything is already where this layout puts it.");
    });
    //: A card put away leaves its one line on the empty board (`#wb-empty-cue`, audit 1028 B34).
    $("wb-empty-hint-close")?.addEventListener("click", () => {
      $("wb-empty-hint")?.classList.add("hidden");
      $("wb-empty-cue")?.classList.remove("hidden");
    });
    $("wb-empty-hint-dismiss")?.addEventListener("click", () => {
      prefs.set("wbEmptyHintDismissed", "1");
      wbHintForcedOpen = false;
      $("wb-empty-hint")?.classList.add("hidden");
      $("wb-empty-cue")?.classList.remove("hidden");
    });
    //: The board's help is its own sheet now (INBOX 566): the Board menu's row
    //: and the empty board's card open it, as "?" does.
    $("wb-help-btn")?.addEventListener("click", () => wbOpenHelpSheet());
    //: The card dismissed with "Don't show on new boards" has a way back (1031
    //: BD11: only the Help sheet did); it also turns the preference off.
    $("wb-show-hints")?.addEventListener("click", () => {
      prefs.remove("wbEmptyHintDismissed");
      wbHintForcedOpen = true;
      $("wb-empty-hint")?.classList.remove("hidden");
      $("wb-empty-cue")?.classList.add("hidden");
    });
    $("wb-empty-hint-keys")?.addEventListener("click", () => wbOpenHelpSheet());
    //: The two ways a board starts. The card steps aside so the sticky can land under it.
    $("wb-empty-hint-sticky")?.addEventListener("click", () => {
      $("wb-empty-hint")?.classList.add("hidden");
      wbRunCommand("insert-sticky");
    });
    $("wb-empty-hint-template")?.addEventListener("click", () => wbOpenSidebar("library"));

    // Board background colour, asked for directly, the ambient generative-art
    // canvas showed straight through the board before this (`--wb-board-bg`,
    // declared in :root, is the fix for anyone who never touches the picker).
    // `input` previews live while dragging the swatch; `change` (fires once,
    // on release/close) is what actually persists, so dragging across ten
    // hues doesn't write ten times.
    //: The colour is the board's (decision 24): `input` previews while the
    //: swatch is dragged, `change` (once, on release) writes it to the board.
    const bgColorPicker = document.getElementById("wb-bg-color-picker");
    const bgColorReset = document.getElementById("wb-bg-color-reset");
    return { bgColorPicker, bgColorReset };
  }

  function wbInitPanPart6({ bgColorPicker, bgColorReset }) {
    if (bgColorPicker) {
      bgColorPicker.addEventListener("input", (e) => {
        wbInstances.container().style.setProperty("--wb-board-bg", e.target.value);
      });
      bgColorPicker.addEventListener("change", (e) => {
        wbSetBackground({ color: e.target.value });
      });
    }
    // Back to the theme's own board colour, still the current theme's after a
    // light/dark switch, not a hex remembered once.
    if (bgColorReset && bgColorPicker) {
      bgColorReset.addEventListener("click", async () => {
        if (await wbSetBackground({ color: null })) toast("Board background reset to the theme default.");
      });
    }

    // Draggable toolbar panels, asked for directly. Only the small ⠿ grip
    // starts a drag: the panels are almost entirely buttons and inputs, so
    // "grab anywhere on the panel" would fight every click they already
    // handle. Clamped to `#library-view-whiteboard`'s own box, which is the
    // visible window for this view (it fills the tab below the header), so a
    // dragged panel stops at the edge instead of sliding out under the tab bar
    // or off the side of the screen.
    function makeWbPanelDraggable(panel, storageKey) {
      const grip = panel.querySelector(".wb-panel-grip");
      const bounds = document.getElementById("library-view-whiteboard");
      if (!grip || !bounds) return;

      function clamp(left, top) {
        const boundsRect = bounds.getBoundingClientRect();
        const panelRect = panel.getBoundingClientRect();
        const maxLeft = Math.max(0, boundsRect.width - panelRect.width);
        const maxTop = Math.max(0, boundsRect.height - panelRect.height);
        return [Math.min(Math.max(0, left), maxLeft), Math.min(Math.max(0, top), maxTop)];
      }

      function place(left, top) {
        panel.style.left = `${left}px`;
        panel.style.top = `${top}px`;
        panel.style.right = "auto";
        panel.style.bottom = "auto";
        // The bottom-center panel is horizontally centred via `left: 50%` +
        // `transform: translateX(-50%)`, a centring trick, not a drag offset.
        // Left uncleared, an explicit `left` still renders shifted left by
        // half the panel's own width, so a drag ends up visibly ~200px from
        // wherever the pointer actually released it (found by measuring, not
        // by reading the CSS, the rendered box and the styled `left` disagreed
        // by exactly panelWidth / 2).
        panel.style.transform = "none";
      }

      const saved = prefs.get(storageKey, null);
      if (saved) {
        try {
          const { left, top } = JSON.parse(saved);
          const [cLeft, cTop] = clamp(left, top);
          place(cLeft, cTop);
        } catch {
          // A corrupt saved value is not worth failing over, the panel just
          // keeps its CSS-anchored corner instead.
        }
      }

      let dragging = false;
      let startX = 0;
      let startY = 0;
      let startLeft = 0;
      let startTop = 0;

      grip.addEventListener("pointerdown", (e) => {
        dragging = true;
        wbBoardState.capture(grip, e.pointerId);
        grip.classList.add("is-dragging");
        const panelRect = panel.getBoundingClientRect();
        const boundsRect = bounds.getBoundingClientRect();
        // Converts from whichever CSS corner (top-left/top-right/…) the panel
        // started anchored to into an explicit left/top box, so the first drag
        // of a session moves it from wherever it visually is rather than
        // snapping somewhere else first.
        startLeft = panelRect.left - boundsRect.left;
        startTop = panelRect.top - boundsRect.top;
        startX = e.clientX;
        startY = e.clientY;
        place(startLeft, startTop);
        e.preventDefault();
      });

      grip.addEventListener("pointermove", (e) => {
        if (!dragging) return;
        const [left, top] = clamp(startLeft + (e.clientX - startX), startTop + (e.clientY - startY));
        place(left, top);
      });

      function endDrag(e) {
        if (!dragging) return;
        dragging = false;
        grip.classList.remove("is-dragging");
        if (e?.pointerId != null) grip.releasePointerCapture?.(e.pointerId);
        prefs.set(
          storageKey,
          JSON.stringify({ left: parseFloat(panel.style.left) || 0, top: parseFloat(panel.style.top) || 0 })
        );
      }
      grip.addEventListener("pointerup", endDrag);
      grip.addEventListener("pointercancel", endDrag);

      // The box can resize (window resize, the library sidebar opening) after
      // a position was saved for a larger one, reclamp so a panel never ends
      // up partly or fully off-screen.
      new ResizeObserver(() => {
        if (!panel.style.left) return;
        const [left, top] = clamp(wbNum(panel.style.left), wbNum(panel.style.top));
        place(left, top);
      }).observe(bounds);
    }

    document.querySelectorAll(".whiteboard-floating-panel[data-panel-id]").forEach((panel) => {
      makeWbPanelDraggable(panel, `wb-panel-pos-${panel.dataset.panelId}`);
    });
    return {};
  }

  function wbInitGridControls() {
    // Grid, snap-to-grid and a board background image (all asked for
    // directly). Each is a per-browser display preference like the board
    // colour beside them, so all three live in localStorage rather than
    // costing the notebook a schema column the server would never read.
    const gridSelect = $("wb-grid-select");
    if (gridSelect) {
      gridSelect.value = wbGridType();
      gridSelect.addEventListener("change", (e) => {
        prefs.set("wb-grid", e.target.value);
        //: The pattern the View menu's Grid switch and Ctrl+' bring back.
        if (e.target.value !== "none") prefs.set("wb-grid-last", e.target.value);
        wbApplyGrid();
        // Snap only bites while a grid is visible, so the checkbox has to
        // follow the grid going away rather than silently staying "on".
        wbSyncSnapReason();
      });
    }
    $("wb-sticky-fold")?.addEventListener("change", (e) => wbSetBackground({ sticky_fold: e.target.checked }));
    $("wb-rough-toggle")?.addEventListener("change", (e) => wbSetBackground({ rough: e.target.checked }));
    //: A disabled switch says why (L-whiteboard-148): the row's title names the way out.
    const wbSyncSnapReason = () => {
      const toggle = $("wb-snap-toggle");
      if (!toggle) return;
      const off = wbGridType() === "none";
      toggle.disabled = off;
      const row = toggle.closest(".wb-snap-label");
      if (row) row.title = off ? "Choose a grid pattern first" : "Snap items to the grid while dragging";
    };
    const snapToggle = $("wb-snap-toggle");
    if (snapToggle) {
      snapToggle.checked = prefs.get("wb-snap", null) === "on";
      wbSyncSnapReason();
      snapToggle.addEventListener("change", (e) => {
        prefs.set("wb-snap", e.target.checked ? "on" : "off");
      });
    }
  }

  function wbInitPanPart7() {
    // **The panels clear each other by measurement, not by a tuned constant.**
    //
    // Reported a third time, as "the properties and top right panel overlap
    // each other... they need to be better and more responsive". The properties
    // panel sat at a hardcoded `top: 11rem`, which is a guess at how tall the
    // top-right panel happens to be, and the CSS comment on it records the
    // guess being bumped from 6rem, then from 10rem, after the same report each
    // time. It cannot be a constant: that panel wraps its eight controls onto
    // one, two or three rows depending on the board's width, so its height is a
    // function of the viewport. The same guessing shows up twice more, the
    // gesture strip's own `bottom`, and the narrow-window rule that lifts the
    // zoom cluster by `30vh` because, as its comment says, "CSS cannot measure
    // a sibling".
    //
    // A ResizeObserver can. Each panel that others have to clear publishes its
    // own height as a custom property on the view, and every rule that needs to
    // sit above or below one derives its offset from that, so the layout is
    // correct at every width, at every wrap count, and after any change to a
    // panel's contents, with no number left to re-tune.
    //
    // Deliberately *not* wired into the drag system: a panel the reader has
    // dragged carries inline `top`/`left`, which wins over these rules anyway,
    // so a custom position keeps working exactly as before.
    const wbPanelMetricsRoot = document.getElementById("library-view-whiteboard");
    if (wbPanelMetricsRoot && typeof ResizeObserver !== "undefined") {
      // "library" is gone (its controls are in the top bar now) but the token
      // stays declared for the one rule in 06-timeline-dialogs.css that the
      // later drawer rule overrides; "topbar" and "zoom" are what the drawer,
      // the sidebar, the search bar and the overview clear today.
      for (const [panelId, name] of [["topbar", "topbar"], ["tools", "tools"], ["zoom", "zoom"]]) {
        const panel = document.querySelector(`[data-panel-id="${panelId}"]`);
        if (!panel) continue;
        //: The observer's first report runs right after layout, so the panel
        //: is read there with no forced layout; a synchronous first measure
        //: forced the whole board's first layout inside `initWhiteboard`
        //: (78ms at 4x throttle, INBOX 1426 L5).
        //: **A job in the one resize phase** (prefs.js, L-ui-modernisation-401):
        //: as three observers of their own, each one's property on the board's
        //: section was restyled (7,254 elements) by the next one's read of the
        //: tools row, 520 of 574ms of observer time in eight resizes at 4x. Every
        //: panel is read first (the toast lift too, whiteboard-menus.js), then written.
        const panelRead = (entries) => {
          const size = entries && entries[0] && entries[0].borderBoxSize && entries[0].borderBoxSize[0];
          const box = size ? { width: size.inlineSize, height: size.blockSize } : panel.getBoundingClientRect();
          //: The tools row is a pill on one line and a card once wrapped: its
          //: first and last shown sections' rows.
          let wrapped = false;
          if (name === "tools") {
            const shown = [...(panel.querySelector(".wb-tool-group")?.children || [])].filter((el) => el.offsetParent);
            wrapped = shown.length > 1 && shown[shown.length - 1].offsetTop > shown[0].offsetTop + 4;
          }
          return { box, wrapped };
        };
        const panelWrite = ({ box, wrapped }) => {
          // A hidden panel measures 0, and a 0 here would collapse the offset
          // of whatever is clearing it right on top of the panel above. The
          // CSS fallbacks stay in charge until there is a real size to use.
          if (box.height > 0) observeSize.vars(wbPanelMetricsRoot, { [`--wb-h-${name}`]: `${Math.round(box.height)}px` });
          // The tools panel's width is read back by its own side-dock rule
          // (`width: var(--wb-w-tools)`), so a width taken while it lay along the
          // bottom (758px at 768) became the side column's width.
          if (box.width > 0 && (name !== "tools" || panel.dataset.dock === "side")) observeSize.vars(wbPanelMetricsRoot, { [`--wb-w-${name}`]: `${Math.round(box.width)}px` });
          if (name === "tools") panel.classList.toggle("wb-rail-wrapped", wrapped && panel.dataset.dock !== "side");
        };
        observeSize(panel, { read: panelRead, write: panelWrite });
      }
    }

    //: A panel opening or closing, or the window changing size, refits a view
    //: that is still where the last fit put it (INBOX 792). Settled for a
    //: moment first: the sidebar's width eases, and a refit per frame of it
    //: would chase it.
    if (typeof ResizeObserver !== "undefined") {
      let refitTimer = 0;
      const refit = () => {
        //: **A rect read while the canvas was hidden is dropped when it shows**
        //: (wb5): the origin cache is cleared by pointer events, and a canvas
        //: that appears, or a panel that opens beside it, sends none, so a
        //: paste chip or drop read the board 16px left and 60px high (the
        //: library's own padding and tab bar) until the pointer next moved.
        //: The canvas and the panels beside it are all watched here already.
        wbClearCanvasRectCache();
        clearTimeout(refitTimer);
        refitTimer = setTimeout(wbRefitIfFitted, 200);
      };
      for (const id of ["whiteboard-container", "wb-sidebar", "wb-format", "wb-tools-panel"]) {
        const el = document.getElementById(id);
        if (el) new ResizeObserver(refit).observe(el);
      }
    }

    // Asked for directly: once a panel's been dragged there was no way back to
    // its default corner short of clearing localStorage by hand. Clears every
    // panel's saved position and its drag-time inline styles (left/top/right/
    // bottom/transform, all set by `place()` above) so each panel's own
    // top-left/top-right/bottom-center CSS class: never removed, only ever
    // overridden by the inline styles, takes back over.
    const resetPanelsBtn = document.getElementById("wb-reset-panels");
    if (resetPanelsBtn) {
      resetPanelsBtn.addEventListener("click", () => {
        document.querySelectorAll(".whiteboard-floating-panel[data-panel-id]").forEach((panel) => {
          prefs.remove(`wb-panel-pos-${panel.dataset.panelId}`);
          panel.style.left = "";
          panel.style.top = "";
          panel.style.right = "";
          panel.style.bottom = "";
          panel.style.transform = "";
        });
        toast("Panel positions reset.");
      });
    }

    wbInitGridControls();
    const bgImageInput = $("wb-bg-image-input");
    return { bgImageInput };
  }

  function wbInitPanPart8({ bgImageInput }) {
    $("wb-bg-image")?.addEventListener("click", async () => {
      // A background already set means the button's job is to offer removing
      // it: a second "clear it" control for something most boards never use
      // would be permanent clutter on a panel that is already busy.
      if (wbBoardBackground().image) {
        if (await confirmDialog("Remove this board's background image?")) {
          if (await wbSetBackground({ image: null })) toast(`Background image removed. ${keysOr("undo", "Undo")} puts it back.`);
        }
        return;
      }
      bgImageInput?.click();
    });
    bgImageInput?.addEventListener("change", async () => {
      const file = bgImageInput.files?.[0];
      bgImageInput.value = "";
      if (!file) return;
      try {
        const formData = new FormData();
        formData.append("file", file);
        formData.append("board", "true");
        const uploaded = await apiJson("/media/upload", {
          method: "POST",
          headers: authHeaders(),
          body: formData,
        });
        if (await wbSetBackground({ image: uploaded.url })) toast("Background image set.");
      } catch (err) {
        toast(err.message || voiceLine("failed", "set that background image"), true);
      }
    });
    wbApplyGrid();
    wbApplyBackground();

    $("wb-clear-board")?.addEventListener("click", wbClearBoard);
    $("wb-delete-board")?.addEventListener("click", wbDeleteCurrentBoard);
    $("wb-add-to-note")?.addEventListener("click", wbAddBoardToNote);
    $("wb-map-to-doc")?.addEventListener("click", () => wbMapWriteDocument());
    $("wb-board-to-doc")?.addEventListener("click", () => wbMapWriteDocument());
    $("wb-map-study")?.addEventListener("click", () => wbMapStartStudy());
    $("wb-map-build")?.addEventListener("click", () => wbMapBuild.start());
    $("wb-copy-link")?.addEventListener("click", () => {
      const id = window.currentBoardId ?? null;
      if (id === null) return toast("The default board has no address. Make a board first.");
      copyObjectAddress(wbIsMap() ? "map" : "board", id);
    });
    $("wb-export")?.addEventListener("click", () => wbExportBoard());

    // Tool Selection
    window.currentTool = "pan";
    return {};
  }

  function wbInitPan({ selectWbTool }) {
    const { navMap } = wbInitPanPart1();
    wbInitPanPart2({ navMap });
    wbPanMore.part3({ selectWbTool });
    wbPanMore.part4();
    const { bgColorPicker, bgColorReset } = wbInitPanPart5();
    wbInitPanPart6({ bgColorPicker, bgColorReset });
    const { bgImageInput } = wbInitPanPart7();
    wbInitPanPart8({ bgImageInput });
  }

  //: The file's surface: what other files call (L634).
  Object.assign(window, { wbInitPan });
})();
