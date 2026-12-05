(() => {
  // whiteboard-map-crosslink.js: the recorded cross-link commands: turn one around, make it a branch, cut it.
  // Split out of whiteboard-map-record.js (LEDGER L624, the 800-line bar); loads right after it, wrapped, each command
  // bound once through `wbRecorded` (whiteboard-map.js); nothing here runs at load.
  //: Turn a cross-link around. The row's two ends swap, which is the whole of
  //: it: a cross-link is not stored on either topic, so nothing in the tree
  //: moves and nothing has to be tidied. The anchors swap with them, or a line
  //: turned around would leave from the edge its far end used to arrive at.
  //: One Undo step on the board's history (INBOX 898): the rows and the map's
  //: settings are compared before and after, whatever the act wrote.
  const wbMapReverseCrossLink = wbRecorded("wbMapReverseCrossLink",
  function wbMapReverseCrossLink(...args) {
    return wbMapReverseCrossLinkNow(...args);
  });

  async function wbMapReverseCrossLinkNow(sketchId) {
    const info = wbMapCrossLinkInfo(sketchId);
    if (!info) return;
    const data = {
      ...info.data,
      sourceId: info.data.targetId,
      targetId: info.data.sourceId,
      sourceKind: info.data.targetKind,
      targetKind: info.data.sourceKind,
      sourceAnchor: info.data.targetAnchor,
      targetAnchor: info.data.sourceAnchor,
    };
    const sketch = info.sketch;
    try {
      //: The whole row, not the one field: `PUT /sketches/{id}` takes a
      //: `WhiteboardSketchBase`, so a body of `{data}` alone is a 422 rather
      //: than a partial update.
      const saved = await apiJson(`/whiteboard/sketches/${sketchId}`, {
        method: "PUT",
        body: JSON.stringify({
          data: JSON.stringify(data), board_id: sketch.board_id,
          x: sketch.x, y: sketch.y, z: sketch.z, group_id: sketch.group_id ?? null,
        }),
      });
      Object.assign(info.sketch, saved);
    } catch (err) {
      toast(err.message || voiceLine("failed", "turn that cross-link around"), true);
      return;
    }
    renderWhiteboardNow();
    toast(voiceLine("done", "Turned the cross-link around"));
  }

  //: **A cross-link promoted to a branch** (§13c). The one action that teaches
  //: the difference between the map's two kinds of connection by undoing a
  //: choice the gesture made for you: `wbMapJoinByLink` decides between the two
  //: from whether the far end is already in the tree, which is invisible, so
  //: this is the way back for the case it guessed wrong. The far end moves
  //: under the near one, its own branch comes with it, and the cross-link row
  //: goes: keeping it would draw a dashed line over the branch it just became.
  //: One Undo step on the board's history (INBOX 898): the rows and the map's
  //: settings are compared before and after, whatever the act wrote.
  const wbMapCrossLinkToBranch = wbRecorded("wbMapCrossLinkToBranch",
  function wbMapCrossLinkToBranch(...args) {
    return wbMapCrossLinkToBranchNow(...args);
  });

  async function wbMapCrossLinkToBranchNow(sketchId) {
    const info = wbMapCrossLinkInfo(sketchId);
    if (!info) return;
    const { source, target, index } = info;
    const descendants = new Set(wbMapSubtree(index, target.id).map((o) => o.id));
    if (descendants.has(source.id)) {
      toast(`"${wbMapLabel(source)}" is already under "${wbMapLabel(target)}": turn the cross-link around first.`, "info");
      return;
    }
    if (!(await wbMapTransplant(target, source.id, false, { via: "link" }))) return;
    try {
      await apiJson(`/whiteboard/sketches/${sketchId}`, { method: "DELETE" });
      wbState.sketches = (wbState.sketches || []).filter((x) => x.id !== sketchId);
    } catch (err) {
      toast(err.message || "The branch was made, but the cross-link is still there.", true);
    }
    await wbRefreshMapState();
    renderWhiteboardNow();
  }

  //: Cut a cross-link: the row goes and neither topic is touched, which is the
  //: difference between this and cutting a branch (that one re-parents).
  //: One Undo step on the board's history (INBOX 898): the rows and the map's
  //: settings are compared before and after, whatever the act wrote.
  const wbMapCutCrossLink = wbRecorded("wbMapCutCrossLink",
  function wbMapCutCrossLink(...args) {
    return wbMapCutCrossLinkNow(...args);
  });

  async function wbMapCutCrossLinkNow(sketchId) {
    const info = wbMapCrossLinkInfo(sketchId);
    if (!info) return;
    try {
      await apiJson(`/whiteboard/sketches/${sketchId}`, { method: "DELETE" });
    } catch (err) {
      toast(err.message || voiceLine("failed", "cut that cross-link"), true);
      return;
    }
    wbState.sketches = (wbState.sketches || []).filter((x) => x.id !== sketchId);
    await wbRefreshMapState();
    renderWhiteboardNow();
    toast(voiceLine("done", "Cut the cross-link. Both topics kept their branches"));
  }
  Object.assign(window, { wbMapReverseCrossLink, wbMapCrossLinkToBranch, wbMapCutCrossLink });
})();
