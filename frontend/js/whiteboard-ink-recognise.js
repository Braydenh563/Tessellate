(() => {
  // whiteboard-ink-recognise.js: the board's Clean up, a rough pen stroke turned into the clean shape it was drawn as
  // (L-whiteboard-3). Reading the stroke is ink-shapes.js's `InkShapes`, which the quick sketch uses too; the command
  // that applies the answer is `wbFmtState.inkRecognise.cleanup`. It reads the stroke's own points (`pts` in the
  // sketch's data, kept by the pen). Anything it is not sure of is `null`: a scribble stays a scribble.
  const { recognise, corners } = window.InkShapes;

  //: The sketch kinds the board draws each answer as (the tool names `wbClosedShapeD` and the saved `shape` use).
  const SHAPE_OF = { line: "line", arrow: "arrow", rect: "rect", ellipse: "circle", triangle: "triangle", diamond: "diamond" };

  //: The selected pen stroke, if it is solid ink that kept its points (a marker stroke keeps its look, so it is left out).
  function target() {
    const sketch = wbCommandOneSketch();
    const parsed = sketch && wbSketchParsedData(sketch);
    return parsed?.ink && parsed.shape === "draw" && Array.isArray(parsed.pts) ? { sketch, parsed } : null;
  }

  //: **Clean up** (the Edit menu and the palette): the selected pen stroke becomes the line, arrow, rectangle, ellipse,
  //: triangle or diamond it was drawn as, in the same colour and width, as one Undo step. A stroke that is not one of those is
  //: left alone and the board says so.
  async function cleanup() {
    const got = target();
    if (!got) return false;
    const { sketch, parsed } = got;
    const pts = wbFmtState.inkMore.placePoints(parsed.pts, parsed.pbox, wbPathBBox(parsed.d));
    const found = recognise(pts);
    if (!found) {
      toast("That does not look like a line or a simple shape.");
      return false;
    }
    const width = parsed.width || 3;
    const patch = { d: found.d, shape: SHAPE_OF[found.kind], ink: undefined, pts: undefined, pbox: undefined, prs: undefined };
    if (found.kind === "line") Object.assign(patch, { startCap: "none", endCap: "none" });
    if (found.kind === "arrow") {
      Object.assign(patch, { startCap: "none", endCap: "arrow", d: wbRegenerateShapeCaps(found.d, "none", "arrow", width * 4 + 6) });
    }
    wbPushUndo({ action: "move", kind: "sketch", id: sketch.id, before: WB_KIND_INFO.sketch.payload(sketch) });
    await wbSaveSketchProps(sketch, patch);
    wbScheduleRender();
    return true;
  }

  Object.assign(wbFmtState.inkRecognise ||= {}, { recognise, corners, cleanup, target });
})();
