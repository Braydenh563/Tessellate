(() => {
  // whiteboard-ctxmenu-wire.js: the right-click and long-press gesture wired onto each item type, and the test for
  // text being typed into. Split out of whiteboard-ctxmenu.js (LEDGER L624, the 800-line bar); loads right after it,
  // wrapped; nothing here runs at load.
  
  //: Wires the gesture onto one item type's `enter()` selection: called
  //: right after that type's own `.on("click", ...)` is set up, so it only
  //: needs binding once per element the same way click already is (d3 keeps
  //: the same DOM node across a keyed re-render, so a handler bound on enter
  //: persists without needing to be re-applied on every update/merge).
  //: Is this pointer target inside something that is *actually* being typed
  //: into? One place, because the attribute-versus-element mistake below has
  //: now been made twice in this file for two different gestures.
  function wbIsEditingTarget(target) {
    const editable = target?.closest?.("[contenteditable]");
    return Boolean(editable && editable.isContentEditable);
  }

  function wbWireContextMenu(selection, kind) {
    let holdTimer = null;
    const cancelHold = () => {
      if (holdTimer) {
        clearTimeout(holdTimer);
        holdTimer = null;
      }
    };
    selection
      .on("contextmenu.wbctx", (event, d) => {
        // A text object's own editable body needs its native context menu
        // (cut/copy/paste, spellcheck): hijacking it here would make the
        // text box's contenteditable unusable with the mouse.
        //
        // **Asked of the element, not of the attribute.** `closest(
        // "[contenteditable]")` matches `contenteditable="false"` too, because
        // an attribute selector tests that the attribute is *there*. Every text
        // box and every map node on this board carries exactly that attribute
        // while it is not being edited (`wbBuildMapNode`, and the object render
        // below), so this guard fired on all of them and a right-click on a
        // topic opened nothing at all: found by opening the node radial's own
        // sweep and watching the ring never appear. Same lesson `objDrag`'s own
        // filter records a hundred lines further down, in the same words: ask
        // whether it *is* editable.
        if (wbIsEditingTarget(event.target)) return;
        event.preventDefault();
        event.stopPropagation();
        wbOpenContextMenuFor(kind, d.id, event.clientX, event.clientY);
      })
      // Touch has no right-click, so a hold stands in for it, same 500ms
      // threshold and cancel-on-release/move shape as the toolbar toggle's own
      // long-press (wbWireToggleGestures, a few hundred lines up).
      .on("pointerdown.wbctx", (event, d) => {
        if (event.pointerType !== "touch") return;
        if (wbIsEditingTarget(event.target)) return;
        cancelHold();
        holdTimer = setTimeout(() => {
          holdTimer = null;
          wbOpenContextMenuFor(kind, d.id, event.clientX, event.clientY);
        }, 500);
      })
      .on("pointerup.wbctx pointercancel.wbctx pointermove.wbctx", cancelHold);
  }
  Object.assign(window, { wbIsEditingTarget, wbWireContextMenu });
})();
