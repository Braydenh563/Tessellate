(() => {
  // whiteboard-menus-keys.js: the second half of the board's keydown handler: edit keys and tool shortcuts (L-whiteboard-78 line caps).
  // Wrapped: it shares names only through `window`, each part receiving and returning what it uses; nothing here runs at load.

  //: Alt+Shift+Arrow is clone and connect when there is a shape to copy, or a map topic selected (L-mindmap-34);
  //: its own test, so the keydown part stays under its branch seed (tests/test_js_branch_count.py).
  function wbCloneKeyFor(e) {
    if (!e.altKey || !e.shiftKey || e.ctrlKey || e.metaKey || !e.key.startsWith("Arrow")) return false;
    return Boolean(wbCloneSource() || (wbIsMap() && (wbSelectedItem || wbMultiSelection.size)));
  }

  function wbMenusKeydownPart3({ e }) {
      //: **Undo and redo are not bound here any more.** Reported: "ctrl z undo
      //: and redo cont trigger in the whiteboard/mind map". Two listeners on
      //: `document` both matched the chord: the app's own global stack
      //: (`shortcuts.undo`) and this one. `preventDefault` does not stop another
      //: listener, so both ran, and which of the two stacks answered depended on
      //: which had something in it: press it with a deleted note in the app's
      //: stack and the board's move was left alone while a note came back
      //: somewhere else entirely. The app's handler hands the chord to
      //: `wbUndo`/`wbRedo` when a board is open, which is one owner for one
      //: shortcut, the same handoff Ctrl+F already uses. They stay on `window`
      //: below for it to call.
      //: Not `preventDefault`: the browser's copy, cut and paste events have to
      //: follow, so the board's items reach the system clipboard (`wbOnBoardCopy`)
      //: and a paste can bring text or a picture in from another app (FEAT-09).
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "c") {
        wbCopySelection();
        return null;
      }
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "x") {
        wbCutSelection();
        return null;
      }
      //: Ctrl+Alt+Shift+V: the board's copy without its comment threads (the
      //: owner: an option, never the default). Before Ctrl+Shift+V, which it contains.
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.altKey && e.key.toLowerCase() === "v" && wbClipboard) {
        e.preventDefault();
        wbPasteClipboard({ noComments: true });
        return null;
      }
      //: Ctrl+Shift+V: the board's copy again, exactly where it was. With
      //: nothing copied here the browser's own plain-text paste goes on.
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "v" && wbClipboard) {
        e.preventDefault();
        wbPasteClipboard({ inPlace: true });
        return null;
      }
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "v") {
        //: If no paste event arrives (a shell that keeps the clipboard to
        //: itself), the board's own clipboard is pasted as before.
        wbBoardState.pasteArrived = false;
        setTimeout(() => {
          if (!wbBoardState.pasteArrived && wbClipboard) wbPasteClipboard();
        }, 120);
        return null;
      }
      //: Ctrl/Cmd with +, -, 0 and 1 are `wbZoomKey`'s, taken before this.
      if (e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey && e.code === "Digit1") {
        e.preventDefault();
        wbZoomToFit();
        return null;
      }
      if (e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey && e.code === "Digit2") {
        e.preventDefault();
        wbZoomToSelection();
        return null;
      }
      //: Alt+1 to 9 on a map: show that many levels (`wbMapFoldToLevel`).
      if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && /^Digit[1-9]$/.test(e.code) && wbIsMap()) {
        e.preventDefault();
        wbMapFoldToLevel(Number(e.code.slice(5)));
        return null;
      }
      //: Alt+= and Alt+- on a map: one more or one less level (INBOX 1774). On
      //: the canvas only: in a writing box Alt+= stays the equation editor
      //: (this handler is the canvas's, after the editors have kept their keys),
      //: and never while presenting, when no key edits the map (decision 21).
      if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && (e.code === "Equal" || e.code === "Minus") && wbIsMap() && !wbPresent) {
        e.preventDefault();
        wbMapFoldToLevel({ by: e.code === "Equal" ? 1 : -1 });
        return null;
      }
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "g") {
        e.preventDefault();
        wbUngroupSelection();
        return null;
      }
      //: Lock what is selected; with nothing selected, unlock everything
      //: (decision 15). Not on a map, whose topics have their own keys.
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && e.key.toLowerCase() === "l" && !wbIsMap()) {
        e.preventDefault();
        if (wbMultiSelection.size || wbSelectedItem) wbLockSelection();
        else wbUnlockAll();
        return null;
      }
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "g") {
        e.preventDefault();
        wbGroupSelection();
        return null;
      }
      //: The Format panel (decision 19); the app's own Ctrl+Shift+P steps
      //: aside on a board (`wbOwnsChord`).
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && e.key.toLowerCase() === "p") {
        e.preventDefault();
        wbRunCommand("format-panel");
        return null;
      }
      //: Clone and connect: Alt+Shift+Arrow copies the shape that way and joins.
      //: On a map it says how a map grows instead of falling to the nudge (L-mindmap-34).
      if (wbCloneKeyFor(e)) {
        e.preventDefault();
        wbCloneConnect({ ArrowRight: "right", ArrowLeft: "left", ArrowDown: "down", ArrowUp: "up" }[e.key]);
        return null;
      }
      //: Save what is selected (or the topic's branch) to the library.
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && e.key.toLowerCase() === "s") {
        e.preventDefault();
        wbRunCommand(wbIsMap() ? "save-branch" : "save-selection");
        return null;
      }
      // Mind-mapping's keyboard-driven branch entry (item 25's second piece,
      // asked for directly): Tab adds a linked child of the selected card,
      // Enter adds a sibling. The actual ergonomic difference between "a
      // whiteboard you can draw a mind map on" and "a mind-mapping tool", 
      // dragging cards one at a time to fake this defeats the point of
      // having it. Guarded to a single selected *card*, a sketch or object
      // has no "branch" of its own to add one to.
      if (e.key === "Tab" && wbSelectedItem?.kind === "node") {
        e.preventDefault();
        wbMindMapAddChild(wbSelectedItem.id);
        return null;
      }
      //: F2 starts editing like Enter (draw.io's second key); a map topic's Enter and F2 differ below.
      //: Not on a focused button: Enter there is the button's own (the Format panel's Add point took the label edit instead).
      const editKey = (e.key === "Enter" || e.key === "F2") && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey
        && !(e.key === "Enter" && document.activeElement?.closest("button, [role='button'], a[href], summary"));
      if (editKey && !wbIsMap() && wbKeyboardEnter()) {
        e.preventDefault();
        return null;
      }
      return { editKey };
  }

  //: Shift+F10 and the Menu key open a board item's own menu, as the right-click does (L-whiteboard-96).
  function wbOpenItemMenuByKey(e) {
    if (!((e.key === "ContextMenu" || (e.key === "F10" && e.shiftKey)) && wbSelectedItem && !wbIsMap())) return false;
    const box = wbInstances.query(`[data-id="${wbSelectedItem.id}"]`)?.getBoundingClientRect();
    if (!box || box.width <= 0) return false;
    e.preventDefault();
    wbOpenContextMenuFor(wbSelectedItem.kind, wbSelectedItem.id, box.left + box.width / 2, box.bottom + 4);
    return true;
  }

  //: Shift+H and Shift+V flip what is selected (Figma's keys) when it can be
  //: flipped; with nothing flippable they pick the hand and Select as before.
  function wbFlipSelection(e, letter) {
    if (!e.shiftKey || (letter !== "h" && letter !== "v") || !wbCommandApplies(WB_COMMAND_BY_ID.get(`flip-${letter}`))) return false;
    e.preventDefault();
    wbRunCommand(`flip-${letter}`);
    return true;
  }

  //: **A letter on a selected shape types into it**, as on a map topic (`wbMapTypeKey`) and as the shape tools'
  //: tip says (audit b2: "Budget" switched to the text tool). Escape first, and the letters pick tools again.
  function wbTypeOnShape(e) {
    if (wbIsMap() || wbSelectedItem?.kind !== "sketch" || wbMultiSelection.size > 1 || !/^[\p{L}\p{N}]$/u.test(e.key)) return false;
    const sketch = (wbState.sketches || []).find((s) => s.id === wbSelectedItem.id);
    if (!sketch || wbIsLocked("sketch", sketch) || !wbShapeLabelKind(wbSketchParsedData(sketch))) return false;
    e.preventDefault();
    wbEditShapeLabel(sketch, e.key);
    return true;
  }

  function wbMenusKeydownPart4({ WB_ACTION_KEYS, WB_TOOL_KEYS, WB_TOOL_SHIFT_KEYS, e, editKey, selectWbTool }) {
      //: Enter on one selected shape types into it (decision 12; tldraw's key).
      if (editKey && wbSelectedItem?.kind === "sketch" && wbMultiSelection.size <= 1) {
        const sketch = (wbState.sketches || []).find((s) => s.id === wbSelectedItem.id);
        if (sketch && wbShapeLabelKind(wbSketchParsedData(sketch))) {
          e.preventDefault();
          wbEditShapeLabel(sketch);
          return null;
        }
        //: And on one selected connector, its label (decision 13).
        let linkParsed = null;
        try {
          linkParsed = sketch ? JSON.parse(sketch.data) : null;
        } catch {
          linkParsed = null;
        }
        if (sketch && wbLinkTakesLabel(sketch, linkParsed)) {
          e.preventDefault();
          wbEditLinkLabel(sketch);
          return null;
        }
      }
      if (wbOpenItemMenuByKey(e)) return null;
      if (e.key === "Enter" && wbSelectedItem?.kind === "node") {
        e.preventDefault();
        wbMindMapAddSibling(wbSelectedItem.id);
        return null;
      }
      //: **Ctrl+arrows resize** (draw.io's keys): right and down grow, left and
      //: up shrink, from the top-left corner. Ctrl alone is 1 px; with Shift a
      //: grid cell with snap on, else 10. A burst of presses is one Undo step.
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !wbIsMap()
        && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)
        && (wbSelectedItem || wbMultiSelection.size > 0)) {
        e.preventDefault();
        const step = e.shiftKey ? (wbSnapOn() ? WB_GRID_SPACING : 10) : 1;
        const dw = e.key === "ArrowRight" ? step : e.key === "ArrowLeft" ? -step : 0;
        const dh = e.key === "ArrowDown" ? step : e.key === "ArrowUp" ? -step : 0;
        wbResizeSelectionBy(dw, dh);
        return null;
      }
      // Arrow-key nudge, asked for directly. Grid step while snap is on (the
      // nudge should land on the same grid a drag would), else 1px/10px, 
      // Shift for the bigger jump, the same convention a slider's own arrow
      // keys use elsewhere in this app.
      if (
        ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key) &&
        (wbSelectedItem || wbMultiSelection.size > 0)
      ) {
        e.preventDefault();
        //: Shift is the big step whether or not snap is on (INBOX 175: "hold
        //: shift and use arrows ... move them further distance increments
        //: like in adobe software"): one grid cell or 1px plain, five cells or
        //: 10px with Shift, which is Illustrator's and Figma's convention.
        const base = wbSnapOn() ? WB_GRID_SPACING : 1;
        const step = e.shiftKey ? base * (wbSnapOn() ? 5 : 10) : base;
        const dx = e.key === "ArrowLeft" ? -step : e.key === "ArrowRight" ? step : 0;
        const dy = e.key === "ArrowUp" ? -step : e.key === "ArrowDown" ? step : 0;
        wbNudgeSelection(dx, dy);
        return null;
      }
      // Copy/paste style: Ctrl+Alt+C / Ctrl+Alt+V, the chord Excalidraw uses,
      // and checked before the modifier bail-out below since it *is* a chord.
      if ((e.ctrlKey || e.metaKey) && e.altKey && !e.shiftKey) {
        const key = e.key.toLowerCase();
        if (key === "c") { e.preventDefault(); wbCopySelectedStyle(); return null; }
        if (key === "v") { e.preventDefault(); wbPasteCopiedStyle(); return null; }
        if (key === "d") { e.preventDefault(); wbFmtState.board?.setDefault(); return null; }
      }
      // Ctrl+D duplicates the selection in place (PLAN.md W6): the chord
      // Figma, Miro and tldraw share. Implemented as copy+paste through the
      // clipboard the app already has, with the clipboard put back afterwards
      // so a duplicate never overwrites something you meant to paste later.
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "a") {
        e.preventDefault();
        wbSelectAllItems();
        return null;
      }
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "d") {
        e.preventDefault();
        wbDuplicateSelection();
        return null;
      }
      //: Ctrl+E: Edit style as text (draw.io's Edit Style), for the one selected item.
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "e" && wbSelectedItem) {
        e.preventDefault();
        wbFmtState.raw?.open();
        return null;
      }
      //: `]` and `[` are one step; Ctrl+] and Ctrl+[ go to the front and the
      //: back (FEAT-07: draw.io's, Figma's and PowerPoint's split). `e.code`
      //: as well, because Ctrl changes what some layouts report as the key.
      const bracket = e.key === "]" || e.code === "BracketRight" ? 1 : e.key === "[" || e.code === "BracketLeft" ? -1 : 0;
      if (bracket && !e.altKey && !e.shiftKey && !wbIsMap() && (wbSelectedItem || wbMultiSelection.size)) {
        e.preventDefault();
        if (e.ctrlKey || e.metaKey) wbSendSelectionZOrder(bracket > 0);
        else wbStepSelectionZOrder(bracket);
        return null;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return null; // leave browser/OS shortcuts alone
      if (
        wbAddGate.cardRetypeId != null && e.key.length === 1 && e.key !== " " && !wbIsMap()
        && wbSelectedItem?.kind === "node" && wbSelectedItem.id === wbAddGate.cardRetypeId && !wbMultiSelection.size
      ) {
        e.preventDefault();
        wbEditNodeText(wbAddGate.cardRetypeId, e.key);
        return null;
      }
      const letter = e.key.toLowerCase();
      if (wbFlipSelection(e, letter) || wbTypeOnShape(e)) return null;
      // Shift first: `e.key` for Shift+C is "C", which lower-cases onto the
      // unshifted tool, so reading the shift table second would make the two
      // connectors unreachable from each other.
      // A shifted letter with no pair still picks the unshifted tool, which is
      // what it did before this table existed: Shift+P has always been the pen.
      const mapped = (e.shiftKey && WB_TOOL_SHIFT_KEYS[letter]) || WB_TOOL_KEYS[letter];
      //: **A map's keys never pick a tool its rail does not show** (INBOX 445).
      //: R, P, M and the rest are hidden from a map's rail (`WB_BOARD_ONLY_TOOLS`)
      //: but their letters still chose them: measured, R on a map left the rect
      //: tool live, the board's stroke bar showing and the topic deselected, and
      //: a word typed on a map walked through a dozen hidden tools. The letter
      //: falls through instead, so M on a map is the app's quick-nav chord again.
      if (mapped && wbIsMap() && WB_BOARD_ONLY_TOOLS.has(mapped)) return null;
      if (mapped) {
        if (mapped !== "select") clearWbSelection(); // switching away from Select drops it
        selectWbTool(mapped);
        return null;
      }
      if (WB_ACTION_KEYS[letter]) {
        const btn = document.getElementById(WB_ACTION_KEYS[letter]);
        //: The same rule for the action keys: I's picture button lives in the
        //: rail's board-only Add section, so on a map it is not there to press.
        if (btn && btn.closest('[data-wb-surface="board"]') && wbIsMap()) return null;
        if (btn) {
          e.preventDefault();
          btn.click();
        }
      }
      return {};
  }

  //: The file's surface: what other files call (L634).
  window.wbMenusKeys = { part3: wbMenusKeydownPart3, part4: wbMenusKeydownPart4 };
})();
