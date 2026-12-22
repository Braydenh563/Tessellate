(() => {
  // whiteboard-pan-more.js: the map radial ring and the map node controls, two sections of initWhiteboard's pan part (L-whiteboard-78 line caps).
  // Wrapped: it shares names only through `window`, each part receiving and returning what it uses; nothing here runs at load.

  function wbInitPanPart3({ selectWbTool }) {
    //: **The ring names what is under the pointer.** See the caption's own rule
    //: in 07-whiteboard-misc.css: eight icon-only circles are eight guesses
    //: otherwise, and a tooltip arrives late and lands over the slot it
    //: describes. Delegated on each ring rather than wired per slot, so the two
    //: rings and every slot added to either are covered by the same four
    //: listeners; `aria-label` is the source, so the caption and the screen
    //: reader cannot say different things.
    for (const ring of document.querySelectorAll(".wb-map-radial")) {
      const caption = ring.querySelector(".wb-map-radial-caption");
      if (!caption) continue;
      const say = (target) => {
        const slot = target?.closest?.(".wb-map-radial-slot");
        if (!slot) return;
        const label = slot.getAttribute("aria-label") || "";
        const hint = slot.dataset.altHint;
        caption.textContent = hint ? `${label} · ${hint}` : label;
      };
      //: **At rest the caption says the keys** (§12.5, and the brief's "show them
      //: in the ring's caption"): every slot in the ring is also a key, and the
      //: ring is meant to be a shortcut rather than the only way in. So the
      //: caption is never empty on the node ring: it names the slot under the
      //: pointer, and the key set when nothing is under it. `data-rest` is on the
      //: markup so the copy sits with the rest of the ring's words.
      const clear = () => { caption.textContent = caption.dataset.rest || ""; };
      caption.textContent = caption.dataset.rest || "";
      ring.addEventListener("pointerover", (event) => say(event.target));
      ring.addEventListener("pointerout", clear);
      ring.addEventListener("focusin", (event) => {
        say(event.target);
        const slot = event.target?.closest?.(".wb-map-radial-slot");
        if (slot?.matches(":focus-visible")) wbMarkMapRadialSector(ring, slot);
      });
      ring.addEventListener("focusout", () => {
        clear();
        wbMarkMapRadialSector(ring, null);
      });
      //: **The ring's own keys** (the pie menu, 2026-09-24): the arrows walk
      //: the sectors, Enter or Space runs the one in hand, Escape closes the
      //: ring and puts the focus back on the board. Handled here and stopped
      //: here, because every one of these keys means something else to the
      //: board's own handler on the document: Enter adds a topic beside,
      //: Escape drops the selection, the arrows walk the tree, and Tab adds a
      //: child, so Tab is only stopped (the browser still moves the focus on,
      //: out of the toolbar, which is what Tab does in one).
      ring.addEventListener("keydown", (event) => {
        const slot = event.target?.closest?.(".wb-map-radial-slot");
        if (!slot) return;
        const to = {
          ArrowRight: () => wbMapRadialStep(ring, slot, 1),
          ArrowDown: () => wbMapRadialStep(ring, slot, 1),
          ArrowLeft: () => wbMapRadialStep(ring, slot, -1),
          ArrowUp: () => wbMapRadialStep(ring, slot, -1),
          Home: () => wbMapRadialStep(ring, slot, "first"),
          End: () => wbMapRadialStep(ring, slot, "last"),
        }[event.key];
        if (event.key === "Tab") {
          event.stopPropagation();
          return;
        }
        if (to) {
          to()?.focus();
        } else if (event.key === "Enter" || event.key === " ") {
          //: A click the slot's own handler reads exactly as a pointer's,
          //: Alt included: Alt+Enter on Add child removes the branch, as
          //: Alt+click does.
          slot.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, altKey: event.altKey }));
        } else if (event.key === "Escape") {
          if (ring.id === "wb-map-radial") wbCloseMapRadial();
          else wbCloseMapLinkRadial();
          wbInstances.container()?.focus({ preventScroll: true });
        } else {
          return;
        }
        event.preventDefault();
        event.stopPropagation();
      });
    }
    //: The node radial (§12.1 item 3). Each slot reads the node the ring was
    //: opened for, acts, and closes: a ring that stayed open over a map that has
    //: just been re-laid-out would be pointing at empty canvas.
    const radialSlot = (id, run) => {
      $(id)?.addEventListener("click", async (event) => {
        const node = wbMapRadialNode();
        wbCloseMapRadial();
        if (node) await run(node, event);
      });
    };
    radialSlot("wb-radial-child", (node, event) => (
      // Alt swaps the adds for the removes, which is Coggle's gesture. Read
      // from the event rather than from a flag the ring kept, so a keyboard
      // activation with Alt held is the same as a click with Alt held.
      event.altKey ? wbMapDeleteSubtree(node.id) : wbMapAddChild(node.id)
    ));
    radialSlot("wb-radial-sibling", (node, event) => (
      event.altKey ? wbMapRemoveKeepingBranch(node.id) : wbMapAddSibling(node.id)
    ));
    radialSlot("wb-radial-collapse", (node) => wbMapToggleCollapse(node.id));
    radialSlot("wb-radial-delete", (node) => wbMapDeleteSubtree(node.id));
    //: **Connect, from the topic in hand** (§12.5, INBOX 180: "I cant properly
    //: reconnect things that are disconnected"). The connector was a tool in the
    //: dock and nothing on the node, so joining a loose topic to the tree meant
    //: knowing that the tool existed and that `wbMapJoinByLink` reads a line
    //: between a loose node and a tree node as "attach it". This slot picks that
    //: tool and says what to do with it, which is the whole of the discovery
    //: problem; the drag itself is the tool's, unchanged.
    radialSlot("wb-radial-connect", () => {
      selectWbTool("link-straight");
      toast("Drag from this topic to the one it should join.");
    });
    //: **More: the node's own menu** (§12.5). A right-click on a map node opens
    //: the ring, which means the flat menu it used to open was unreachable: the
    //: audit found all eight of its items dead on a map node. The ring keeps six
    //: slots and this is the door to the rest, so nothing is ring-only and the
    //: menu is a list of words rather than a ring of icons for the actions that
    //: are easier to read than to aim at.
    //: **The sector's box is read when it is pressed** (INBOX 421 a). What the
    //: person pressed is where the menu belongs, and the press is the one
    //: moment the sector is certainly on screen: between it and the click the
    //: board polls, renders and may pan, and a ring that was re-placed or
    //: hidden in between gave a box of zeroes at click time. Kept for the one
    //: click that follows (a few seconds at most), and copied, so nothing later
    //: can change it under the menu.
    window.addEventListener("pointerdown", (event) => {
      const slot = $("wb-radial-more");
      if (slot) slot._menuWasOpen = event.target.closest?.("#wb-radial-more") ? Boolean(wbCtxMenuEl && !wbCtxMenuEl.classList.contains("hidden")) : undefined;
    }, true);
    $("wb-radial-more")?.addEventListener("pointerdown", (event) => {
      const slot = event.currentTarget;
      const rect = wbMapRadialSectorRect(slot);
      slot._pressed = {
        rect: wbMenuAnchorOk(rect) ? { ...rect } : null,
        x: event.clientX,
        y: event.clientY,
        at: Date.now(),
      };
    });
    return {};
  }

  function wbInitPanPart4() {
    $("wb-radial-more")?.addEventListener("click", (event) => {
      event.stopPropagation();
      const slot = event.currentTarget;
      const pressed = slot._pressed && Date.now() - slot._pressed.at < 4000 ? slot._pressed : null;
      slot._pressed = null;
      const node = wbMapRadialNode();
      const ring = document.getElementById("wb-map-radial");
      const box = ring?.getBoundingClientRect();
      if (!node) return;
      //: **A second press on More closes its menu** (INBOX 1626: "if I click a
      //: button ... and a popup menu shows, if I click that button again, I
      //: expect the popup menu to close"). This handler stops the click, so the
      //: page's outside-click close never sees it. The ring stays, and the
      //: focus stays on More.
      //: Read at the press, in the window's capture phase, because the page's
      //: outside-press close has already hidden the menu by the time this
      //: click arrives (a keyboard Enter has no press, so its live state).
      const wasOpen = slot._menuWasOpen ?? (wbCtxMenuEl && !wbCtxMenuEl.classList.contains("hidden"));
      slot._menuWasOpen = undefined;
      if (wasOpen) {
        wbCloseContextMenu();
        slot.focus({ preventScroll: true });
        return;
      }
      //: **The ring stays while its menu is open** (owner: "the referring
      //: radial menu closes when I open the more menu"): the menu is the ring's
      //: own overflow, and the ring is what says which topic it is about. The
      //: menu opens beside its More button rather than over the ring (see
      //: `wbOpenMapNodeMenu`); picking anything, or Escape, or a click
      //: elsewhere, closes both.
      //: The ring's own box is a zero-sized point at its centre, so "laid out"
      //: is a position, not a size; a hidden ring reads 0,0, which is no point
      //: at all (see `wbOpenMapNodeMenu`'s fallback).
      const laid = box && (box.left || box.top);
      const x = laid ? box.right + 8 : event.clientX || pressed?.x || 0;
      const y = laid ? box.top : event.clientY || pressed?.y || 0;
      //: The More *sector's* box, not the button's: every sector is a button
      //: the size of the whole ring, clipped to its wedge, so the button's own
      //: rect is the ring's square and a menu hung from it hung from the ring.
      //: In order: the box read at the press, the box now (a keyboard Enter has
      //: no press), and then nothing, which `wbOpenMapNodeMenu` answers with
      //: the point or the topic's own box. Never the button itself: its rect
      //: is the ring's whole square, or zeroes once hidden.
      const live = wbMapRadialSectorRect(slot);
      wbOpenMapNodeMenu(node, x, y, pressed?.rect || (wbMenuAnchorOk(live) ? live : null));
    });

    //: The link ring (§12.1 item 4). Same shape as the node ring's slots, one
    //: difference: the colour well is an `<input>`, so it listens for `change`
    //: and closes the ring itself rather than on the click that opened the
    //: browser's own picker.
    const linkNode = () => {
      if (wbMapLinkRadialFor == null) return null;
      const node = (wbState.objects || []).find((o) => o.id === wbMapLinkRadialFor);
      if (!node) wbCloseMapLinkRadial();
      return node || null;
    };
    const linkSlot = (id, run) => {
      $(id)?.addEventListener("click", async () => {
        const node = linkNode();
        wbCloseMapLinkRadial();
        if (node) await run(node);
      });
    };
    //: Each slot is two actions, one per kind of line, chosen from the subject
    //: the ring was opened on rather than from what the slot last said: the
    //: words are re-written by `wbSyncMapLinkRadial` on open, and a handler that
    //: read them back would be reading its own label.
    const crossSlot = (id, onBranch, onCross) => {
      $(id)?.addEventListener("click", async () => {
        const sketchId = wbMapLinkRadialCross;
        const node = sketchId == null ? linkNode() : null;
        wbCloseMapLinkRadial();
        if (sketchId != null) await onCross(sketchId);
        else if (node) await onBranch(node);
      });
    };
    crossSlot("wb-link-reverse", (node) => wbMapReverseEdge(node.id), (id) => wbMapReverseCrossLink(id));
    crossSlot("wb-link-label", (node) => wbMapLabelEdge(node.id), (id) => wbMapCrossLinkToBranch(id));
    crossSlot("wb-link-cut", (node) => wbMapSever(node.id), (id) => wbMapCutCrossLink(id));

    wbWireMapChoices();
    wbWireMapMulti();
    //: The node edit strip (§12.1 item 2). Every handler reads the selection at
    //: the moment it fires rather than closing over a node: the strip is one set
    //: of controls that moves between nodes, so a captured node is a control
    //: that keeps editing whatever was selected when the page loaded.
    //: **Three-state against the map's theme** (§13e), which is the rule
    //: `edge_arrow` below has always followed: store the choice only when it
    //: differs from what this topic would draw anyway. On an unthemed map that
    //: is the behaviour these two have always had, `true` or nothing; on a map
    //: whose theme says bold, pressing the button off has to store an explicit
    //: `false`, because `null` there means "follow the map" and would leave the
    //: topic bold. A person pressing a toggle and watching nothing happen is
    //: the one outcome a toggle must never have.
    for (const [id, field] of [["wb-map-bold", "bold"], ["wb-map-italic", "italic"]]) {
      $(id)?.addEventListener("click", () => {
        const node = wbSelectedMapNode();
        if (node) wbMapSetNodeStyle.look(node, { [field]: wbMapToggleValue(node, field) });
      });
    }
    //: **A core idea, stored as nothing at all when it is off.** `|| null`
    //: rather than `false` for the same reason "M" stores no font size: a map
    //: made before core nodes existed and one whose node was marked and then
    //: unmarked are the same map, and neither should carry the field into an
    //: export.
    $("wb-map-core")?.addEventListener("click", () => {
      const node = wbSelectedMapNode();
      if (node) wbMapSetNodeStyle.look(node, { core: !node.data?.core || null });
    });
    $("wb-map-text-size")?.addEventListener("change", (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      //: "0" is the pin to the app's own size (decision 9), offered only while
      //: the map themes the size; any other empty or zero is no size at all.
      const raw = e.target.value;
      if (node) wbMapSetNodeStyle.look(node, { font_size: raw === "0" ? 0 : (Number(raw) || null) });
    });
    $("wb-map-align")?.addEventListener("change", (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      // Empty means "auto", which is no stored alignment at all rather than
      // `left`: a node that has never been aligned and one aligned left read
      // the same on screen and must not read the same in an export.
      if (node) wbMapSetNodeStyle(node, { align: e.target.value || null });
    });
    $("wb-map-strip-icon")?.addEventListener("change", (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      if (node) wbMapSetNodeStyle.look(node, { icon: e.target.value || null });
    });
    $("wb-map-shape")?.addEventListener("change", (e) => {
      if (wbMapStripSyncing) return;
      const node = wbSelectedMapNode();
      // Empty is rounded, stored as nothing at all, for the same reason "M"
      // stores no font size: a map made before shapes existed and one somebody
      // set back to rounded are the same map, and neither should carry a field.
      if (node) wbMapSetNodeStyle.look(node, { shape: e.target.value || null });
    });
    return {};
  }

  //: The file's surface: what other files call (L634).
  window.wbPanMore = { part3: wbInitPanPart3, part4: wbInitPanPart4 };
})();
