// diagram-touch.js: the block pane on a phone (1546 P2 leftovers). Lazy: `LAZY_MODULES.diagramTouch`,
// asked for by diagram-builder.js's `show` on a narrow window or a touch screen, so a desktop never loads it.
//
// One thing: the palette becomes one "Add" button that opens a menu of the shapes (the tiles stay in the
// page, hidden, and the menu presses them, so there is one way a block is added). The picture's pinch, pan
// and fit are diagram-view.js's now (1614), for every window.
(() => {
  const COMPACT = "(max-width: 599.98px), (pointer: coarse)";
  //: The Add menu (L-documents-137: a kind's Add was a modal sheet at every width while the flowchart's is a dropdown): the Add library's
  //: groups as the same `openMenuAtPoint` rows, each with the tile's own glyph. A row presses the tile, so a block is added one way only.
  function addMenu(root, opener) {
    if (opener.getAttribute("aria-expanded") === "true") return closeActionMenus();
    const rows = [...root.querySelectorAll(".dgm-palette .dgm-lib-group")].flatMap((group) =>
      [...group.querySelectorAll(".dgm-tile")].map((tile) => ({
        label: tile.querySelector(".dgm-tile-name").textContent,
        group: group.querySelector(".dgm-lib-head").textContent,
        title: tile.dataset.hint,
        run: () => tile.click(),
        lead: () => {
          const slot = document.createElement("span");
          slot.className = "dgm-menu-glyph swatch";
          slot.append(tile.querySelector(":scope > :not(.dgm-tile-name)").cloneNode(true));
          return slot;
        },
      }))
    );
    const r = opener.getBoundingClientRect();
    const menu = openMenuAtPoint(rows, "Add to the diagram", r.right, r.bottom, opener);
    if (menu) {
      menu._escapedOpener = opener;
      opener.setAttribute("aria-expanded", "true");
    }
  }

  //: The blocks list on a phone (1679, slice 11): the pane moves into a sheet and home again, so the picture keeps the page once the diagram has an arrow.
  function listSheet(S, opener) {
    const home = S.pane.parentElement;
    const before = S.pane.nextSibling;
    openSheet({
      label: "Blocks",
      name: "diagram-blocks",
      returnFocus: opener,
      build: (card) => card.append(S.pane),
      onClose: () => home.insertBefore(S.pane, before),
    });
  }

  //: Wires one pane, once. `root` is `.dgm`, `fig` the picture; the kinds' panes have the same two.
  function wire(S) {
    if (!S?.root || S.root.dataset.touch) return;
    S.root.dataset.touch = "1";
    //: Wide, a kind's dock only swaps its palette for the Add menu (`dgm-addlist`); the rest of `dgm-compact` is the phone's.
    S.root.classList.add(matchMedia(COMPACT).matches ? "dgm-compact" : "dgm-addlist");
    const actions = S.root.querySelector(".dgm-dock .dock-actions");
    //: The flowchart's toolbar has its own Add split (diagram-bar.js); the kinds' palettes open this menu.
    //: A kind's list is the same sheet once it has a block (1661 m: its list stacked under a 96 px picture at 390;
    //: diagram-kinds.js `sync` says when, with `dgm-listless`).
    if ((S.steps || S.k) && S.pane && actions && matchMedia("(max-width: 599.98px)").matches) {
      const list = smallButton("ph:list-bullets", "Blocks list", () => listSheet(S, list.returnTo || list));
      list.classList.add("dgm-listbtn");
      list.setAttribute("aria-haspopup", "dialog");
      actions.prepend(list);
      S.root.classList.add("dgm-phonelist");
      //: Ask sat only inside the Blocks sheet (dgai-1110 left): its own button opens that sheet with the question box in hand.
      if (S.pane.querySelector(".dgm-ai-form")) {
        const ask = smallButton("ph:sparkle", "Ask for a change", () => (listSheet(S, ask), S.pane.querySelector(".dgm-ai-form input")?.focus()));
        ask.classList.add("dgm-askbtn");
        ask.setAttribute("aria-haspopup", "dialog");
        list.after(ask);
      }
    }
    if (actions && !S.root.querySelector(".dgm-addsplit")) {
      const add = smallButton("ph:plus Add", "Choose a shape to add as a block (N, or ? for every key)", () => addMenu(S.root, add), false);
      add.classList.add("dgm-add");
      add.setAttribute("aria-haspopup", "menu");
      add.setAttribute("aria-expanded", "false");
      actions.prepend(add);
    }
  }

  diagramModel.touch = { wire };
})();
