// whiteboard-render-more.js: the card nodes' enter and update passes of renderWhiteboard (L-whiteboard-78 line caps).
// Plain functions in the shared scope, called at run time by the host; nothing here runs at load.

function renderWhiteboardPart7({ nodeSelection, stackRank }) {
  //: Rotation: asked for directly, more than once ("rotations", "anchor
  //: points, rotations, resizing, cropping"). A single handle above the
  //: item's own top-centre, the same convention every drawing app uses;
  //: `getBoundingClientRect()`'s centre stays correct even mid-rotation
  //: (an axis-aligned box's centre coincides with the true rotation centre
  //: regardless of how far the box itself has turned), so this needs no
  //: zoom/pan math the way position drags do, only the *angle* to the
  //: cursor matters, and angle is unaffected by uniform scale/pan.
  function nodeRotateDrag() {
    return d3.drag()
      .on("start", (event, d) => {
        event.sourceEvent.stopPropagation();
        d._rotateUndoBefore = WB_KIND_INFO.node.payload(d);
        //: The links touching it, found once: a turn moves their endpoints
        //: as much as a move does, and without this they stayed where the
        //: unturned box had them until the next move (INBOX 647).
        d._linkedSketches = wbLinkedSketchesFor(d.id, "node");
        d._gesture = wbBeginGesture(() => wbRestoreBox("node", d, d._rotateUndoBefore));
      })
      .on("drag", (event, d) => {
        if (d._gesture?.cancelled) return;
        const el = wbInstances.query(`.node-card[data-id="${d.id}"]`);
        if (!el) return;
        const rect = el.getBoundingClientRect();
        d.rotation = wbAngleFromCenterDeg(
          rect.left + rect.width / 2, rect.top + rect.height / 2,
          event.sourceEvent.clientX, event.sourceEvent.clientY,
          event.sourceEvent.shiftKey
        );
        el.style.transform = wbItemTransform(d);
        if (d._linkedSketches?.length) wbUpdateLinkedSketches(d.id, d._linkedSketches);
        wbQueueSelectionBar();
      })
      .on("end", async (event, d) => {
        const before = d._rotateUndoBefore;
        delete d._rotateUndoBefore;
        delete d._linkedSketches;
        const cancelled = wbEndGesture(d._gesture);
        delete d._gesture;
        //: A press that turned nothing (each half of a double-click is one)
        //: saves nothing and leaves no undo step to press through.
        if (cancelled || (before && (before.rotation || 0) === (d.rotation || 0))) return;
        await wbSaveNode(d);
        if (before) wbPushUndo({ action: "move", kind: "node", id: d.id, before });
      });
  }

  const nodeEnter = nodeSelection.enter()
    .append("div")
    .attr("class", "wb-card node-card")
    .attr("data-id", (d) => d.id)
    .style("transform", wbItemTransform)
    .style("width", (d) => (d.width ? `${d.width}px` : ""))
    .style("height", (d) => (d.height ? `${d.height}px` : ""))
    .style("z-index", (d) => stackRank.get(`node:${d.id}`))
    .call(d3.drag()
      .clickDistance(WB_CLICK_SLOP)
      // Reported directly: drawing over a note "just moves the note
      // instead" of drawing on it. Cards sit in `#wb-html-layer`, a sibling
      // painted on top of `#wb-svg-layer`, a pointerdown that lands on a
      // card never reaches the SVG layer's own draw listener at all, and
      // this drag (bound directly to the card) intercepted it first
      // regardless of which tool was active. Filtering it out here, rather
      // than only inside the start/drag handlers below, stops d3 from
      // capturing the gesture in the first place, so the same pointerdown
      // is free to bubble to `containerEl`'s brush listener instead.
      // A resize handle (below) owns its own drag, same reasoning as
      // `objDrag`'s own filter, and a real bug this filter's absence caused:
      // without the exclusion, this card-level drag also engaged for the
      // exact same pointerdown, and whichever one's gesture-tracking the
      // browser resolved first silently won, so a resize handle drag never
      // visibly resized anything.
      // `currentTool !== "lasso"`: reported directly ("the lasso tool
      // doesn't work properly"), a lasso loop is meant to start from
      // anywhere, including right at a card's own edge, but this filter
      // (unlike the lasso's own pointerdown listener) never excluded the
      // lasso tool the way it already excludes the brush tools, so a lasso
      // gesture begun on top of a card silently moved the card instead of
      // ever reaching the lasso's own draw logic.
      // `.wb-card-more`: the Show more/less toggle added below, without this
      // exclusion its pointerdown started a card drag the same way a resize
      // handle's did before it was excluded (see that comment above), so the
      // click never registered and the toggle silently did nothing.
      .filter((event) => !wbIsSecondTouch(event) && !WB_BRUSH_TOOLS.has(window.currentTool) && window.currentTool !== "lasso" && !event.ctrlKey && !event.button && !event.target.closest(".wb-resize-handle, .wb-rotate-handle, .wb-card-more"))
      .on("start", dragStart)
      .on("drag", dragging)
      .on("end", dragEndNode))
    .on("click", (event, d) => {
      // ROADMAP row 0(b), asked for directly: with the Hand active, a plain
      // click on something switches to Select and selects it. A pan is a
      // drag; a click that moved nothing is a choice of *this*, and every
      // whiteboard app (Miro, FigJam, tldraw) reads it that way.
      if (window.currentTool === "select" || window.currentTool === "pan") {
        event.stopPropagation();
        if (window.currentTool === "pan") wbSelectToolRef?.("select");
        wbHandleItemClick("node", d.id, event);
        return;
      }
      // Same fix as the sketch group above: a single eraser click, no drag,
      // now erases the one card clicked instead of needing movement to
      // trigger a mouseenter.
      if (window.currentTool === "delete" || window.currentTool === "eraser") wbDeleteNode(d);
    })
    .on("pointerenter", (event, d) => {
      if (window.currentTool === "eraser" && wbErasing) wbDeleteNode(d);
    });
      
  // Reported directly: "when I attach notes to a whiteboard I want to see
  // the WHOLE note, not a cut-off version". This used to hard-truncate to
  // 100 plain-text characters with no way back to the rest, worse than the
  // Notes list's own long-note handling, which this now matches: render the
  // full note through the app's real markdown renderer (not textContent: 
  // a note can have headings, code, links), clamp it only past a height cap,
  // and give it the same "Show more"/"Show less" control and wording as
  // `.entry-more`, keyed by this whiteboard node's id in `wbExpandedNodes`
  // (not the note's own id: the same note can sit on the board twice).
  //: A card that is showing its whole note sizes to the note, with the stored
  //: height kept as a floor so collapsing puts the box back exactly where the
  //: person left it and an expanded card never becomes *smaller* than the one
  //: they sized by hand. `height: ""` rather than `auto` so the element falls
  //: back to the stylesheet's own rule rather than to a second hard value.
  function wbCardExpandHeight(el, d) {
    if (!el) return;
    const stored = d.height ? `${d.height}px` : "";
    if (wbExpandedNodes.has(d.id)) {
      el.style.height = "";
      el.style.minHeight = stored;
    } else {
      el.style.height = stored;
      el.style.minHeight = "";
    }
  }
  return { nodeEnter, nodeRotateDrag, wbCardExpandHeight };
}

function renderWhiteboardPart8({ canvas, entriesById, nodeEnter, nodeResizeDrag, nodeRotateDrag, nodeSelection, stackRank, wbCardExpandHeight }) {
  nodeEnter.each(function (d) {
    const card = d3.select(this);
    const entry = entriesById.get(String(d.entry_id));
    if (!entry) {
      // **"Loading…" with nothing loading.** `entriesById` is built from
      // `allEntries`, the app's in-memory note list, so a card whose note
      // was created *after* the last `loadEntries()` said "Loading…"
      // forever, because nothing here ever fetched it. Every path that
      // creates a note and immediately places it now refreshes that list
      // first (`wbMindMapAddCard`), which is the real
      // fix; this branch is the honest fallback for the case that remains:
      // a card pointing at a note that has actually been deleted.
      card.append("div").attr("class", "wb-card-content muted").node().textContent =
        "This note is no longer here";
      return;
    }
    // A sketch's actual content is a file attachment, not text, never
    // reflected here before (§89 item 10): thumb_attachment_id/thumb_url
    // covers that, entry.attachments covers a note with a real attached
    // image. Same priority libraryCard() (library.js) already uses. A
    // pasted/dropped image living as inline markdown in entry.content is
    // NOT handled here: that already renders through renderMarkdown below,
    // and would be shown twice if it were.
    const firstImageAttachment = (entry.attachments || []).find((a) => a.is_image);
    const thumbSrc = entry.thumb_attachment_id
      ? mediaSrc(`/files/${entry.thumb_attachment_id}`)
      : entry.thumb_url && !isRemoteImage(entry.thumb_url)
      ? mediaSrc(entry.thumb_url)
      : firstImageAttachment
      ? mediaSrc(`/files/${firstImageAttachment.id}`)
      : null;
    if (thumbSrc) {
      card.append("img").attr("class", "wb-card-thumb").attr("src", thumbSrc).attr("alt", "").attr("loading", "lazy");
    }
    const contentEl = card.append("div").attr("class", "wb-card-content").node();
    const text = entry.content || entry.preview || "";
    if (!text) {
      // The thumbnail above IS the content for a sketch/image-only note, 
      // "Empty note" next to a picture would read as a bug, not a note.
      if (!thumbSrc) contentEl.textContent = "Empty note";
      return;
    }
    renderMarkdown(contentEl, text);
    //: A clipped row (first 300 characters) is drawn again with the whole note once it arrives.
    if (entry.content_truncated) fullEntry(entry.id).then((whole) => {
      if (!contentEl.isConnected || contentEl.querySelector("textarea")) return;
      contentEl.replaceChildren();
      renderMarkdown(contentEl, whole.content);
      wbScheduleCardClampSync();
    }, () => {});
    //: **Whether a note needs a "Show more" is a question about the box, not
    //: about the note.** This used to ask `text.length > LONG_NOTE_CHARS ||
    //: lines > LONG_NOTE_LINES`, the Notes list's own rule, and returned
    //: early for anything under it. But the Notes list shows a note in a
    //: column as tall as the page, while a board card is exactly as tall as
    //: the person dragged it to, so the two questions have different
    //: answers: measured, a 324-character note (well under the 500-character
    //: threshold) in a 320x120 card laid out 215px of text, 112px of it
    //: below the card's own bottom edge, with no clamp and no way to ask for
    //: the rest. That is INBOX 238's "the text goes out of the panel
    //: border".
    //:
    //: So the toggle is built for every note that has text, and
    //: `wbSyncCardClamps` below hides it again on the cards where everything
    //: already fits. Hidden rather than absent because the answer changes
    //: whenever the card is resized, and a button that has to be created on
    //: a resize is a button that will be missing after one.
    const expanded = () => wbExpandedNodes.has(d.id);
    contentEl.classList.toggle("wb-card-content-clamped", !expanded());
    const toggle = card.append("button")
      .attr("type", "button")
      .attr("class", "entry-more wb-card-more")
      .attr("hidden", "")
      .text(expanded() ? "Show less" : "Show more");
    toggle.on("click", (event) => {
      event.stopPropagation();
      if (expanded()) wbExpandedNodes.delete(d.id);
      else wbExpandedNodes.add(d.id);
      contentEl.classList.toggle("wb-card-content-clamped", !expanded());
      toggle.text(expanded() ? "Show less" : "Show more");
      //: The box has to grow with what is now inside it. Reported with a
      //: screenshot of a poem running three paragraphs out through the
      //: bottom edge of its own card: a placed note carries a stored
      //: `height`, written below as an inline style, and "Show more" only
      //: ever unclamped the text, so the extra lines were laid out beyond a
      //: box that still measured what it did when the text was clipped.
      //: Applied to this card directly as well as in the merge below,
      //: because nothing redraws the board on a toggle.
      wbCardExpandHeight(this.closest(".wb-node") || card.node(), d);
      //: Collapsing brings the clip back, which can make the toggle itself
      //: unnecessary (a note that fits the box it was collapsed into), so
      //: the answer is recomputed rather than assumed to still hold.
      wbSyncCardClamps();
      wbSaveExpandedNodes();
    });
  });

  nodeEnter.each(function () {
    const card = d3.select(this);
    wbArmHandles(this, () => {
      for (const handle of ["nw", "n", "ne", "e", "se", "s", "sw", "w"]) {
        card.append("div")
          .attr("class", "wb-resize-handle")
          .attr("data-handle", handle)
          //: The same title the object handles carry, for the same reason: the
          //: double-click-to-fit gesture had nothing on screen saying it existed.
          .attr("title", "Drag to resize: Shift keeps the proportions, double-click fits the card to its note")
          .call(nodeResizeDrag(handle));
      }
      card.append("div")
        .attr("class", "wb-rotate-handle")
        .attr("title", "Drag to rotate: Shift snaps to 15°, double-click stands it upright")
        .call(nodeRotateDrag());
    });
  });

  wbWireContextMenu(nodeEnter, "node");

  nodeSelection.merge(nodeEnter)
    .style("transform", wbItemTransform)
    .style("width", (d) => (d.width ? `${d.width}px` : ""))
    //: An expanded card is sized by its text, not by the height it was saved
    //: at (see `wbCardExpandHeight`), so a redraw does not clip it again.
    .style("height", (d) => (d.height && !wbExpandedNodes.has(d.id) ? `${d.height}px` : ""))
    .style("min-height", (d) => (d.height && wbExpandedNodes.has(d.id) ? `${d.height}px` : ""))
    .style("z-index", (d) => stackRank.get(`node:${d.id}`))
    //: The eight-line cap is for the card that has never been resized and so
    //: has no height of its own to clip against. A card with a stored height
    //: does, and applying both would clamp a 700px card to eight lines and
    //: leave the rest of it empty under a "Show more" hiding nothing.
    .each(function (d) {
      this.querySelector(".wb-card-content")
        ?.classList.toggle("wb-card-content-capped", !d.height);
    });

  nodeSelection.exit().remove();

  //: After the heights above are on the elements, not before: the question
  //: each card is being asked is whether its text fits the box this render
  //: just gave it.
  wbScheduleCardClampSync();

  renderWbObjects(canvas, stackRank);
  return {};
}
