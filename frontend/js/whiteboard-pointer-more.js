(() => {
  // whiteboard-pointer-more.js: lasso select and the picture paste and drop, the last two sections of initWhiteboard's pointer part (L-whiteboard-78 line caps).
  // Wrapped: it shares names only through `window`, each part receiving and returning what it uses; nothing here runs at load.

  function wbInitPointerPart9({ boardEl, getLogicalMouse, wbEndLassoDrag, wbInitPointerState, wbPointInPolygon }) {
    wbInstances.on("pointerdown", (e) => {
      // Unlike the marquee (`wbIsEmptyCanvasTarget`, above: empty canvas
      // only, since a drag starting *on* a card there means "move it"), a
      // lasso loop is drawn freeform and routinely starts right at the edge
      // of the first thing it means to circle, reported directly as "the
      // lasso tool doesn't work properly". Still excludes an actual handle,
      // which needs its own drag gesture to keep working.
      if (window.currentTool !== "lasso" || e.target.closest?.(".wb-resize-handle, .wb-rotate-handle, .wb-object-grip, .wb-link-endpoint-handle")) return;
      if (e.button !== 0 || !e.isPrimary) return;
      wbEndLassoDrag();
      const [x, y] = getLogicalMouse(e);
      wbInitPointerState.wbLassoPoints = [[x, y]];
      wbInitPointerState.wbLassoShift = e.shiftKey;
      wbInitPointerState.wbLassoEl = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
      wbInitPointerState.wbLassoEl.setAttribute("class", "wb-lasso");
      wbInitPointerState.wbLassoEl.setAttribute("points", `${x},${y}`);
      // The overlay layer, which paints above the HTML card layer, in the
      // base SVG the loop was drawn *under* every card and sticky (reported:
      // "the lasso select tool is behind everything").
      wbInstances.layer("wb-overlay-zoom-group").appendChild(wbInitPointerState.wbLassoEl);
      wbBoardState.capture(boardEl(), e.pointerId);
    });
    wbBoardState.onGestureLost(() => wbEndLassoDrag());
    window.addEventListener("pointermove", (e) => {
      if (!wbInitPointerState.wbLassoPoints) return;
      const [x, y] = getLogicalMouse(e);
      wbInitPointerState.wbLassoPoints.push([x, y]);
      wbInitPointerState.wbLassoEl.setAttribute("points", wbInitPointerState.wbLassoPoints.map(([px, py]) => `${px},${py}`).join(" "));
    });
    window.addEventListener("pointerup", () => {
      if (!wbInitPointerState.wbLassoPoints) return;
      const points = wbInitPointerState.wbLassoPoints, shiftKey = wbInitPointerState.wbLassoShift;
      wbEndLassoDrag();
      if (points.length < 3) return; // a tap, not a loop, nothing to select
      if (!shiftKey) wbMultiSelection.clear();
      //: The one item selected before a Shift-drag stays in: it lives in
      //: `wbSelectedItem`, not the set, and was dropped (the owner, 2026-10-07).
      else if (wbSelectedItem) wbMultiSelection.add(wbMultiKey(wbSelectedItem.kind, wbSelectedItem.id));
      for (const node of wbState.nodes) {
        if (node.locked || wbFmtState.isolate?.outside("node", node)) continue; // decision 15: out of reach until unlocked
        const el = document.querySelector(WB_SELECTOR_BY_KIND.node(node.id));
        const w = el?.offsetWidth || 250, h = el?.offsetHeight || 150;
        if (wbPointInPolygon(node.x + w / 2, node.y + h / 2, points)) {
          wbMultiSelection.add(wbMultiKey("node", node.id));
        }
      }
      for (const obj of wbState.objects || []) {
        if (wbIsLocked("object", obj) || wbFmtState.isolate?.outside("object", obj)) continue;
        if (wbPointInPolygon(obj.x + obj.width / 2, obj.y + obj.height / 2, points)) {
          wbMultiSelection.add(wbMultiKey("object", obj.id));
        }
      }
      for (const sketch of wbState.sketches) {
        const parsed = wbSketchParsedData(sketch);
        if (!parsed) continue; // a link sketch: nothing here to select as a shape
        if (parsed.locked || wbFmtState.isolate?.outside("sketch", sketch)) continue;
        const bbox = wbPathBBox(parsed.d);
        if (bbox && wbPointInPolygon(bbox.minX + bbox.width / 2, bbox.minY + bbox.height / 2, points)) {
          wbMultiSelection.add(wbMultiKey("sketch", sketch.id));
        }
      }
      //: **A sweep that caught one thing selects that thing properly.**
      //: Reported: "shapes like circles and lines dont visibly select and show
      //: anchor points when I highlight select over them". A drawn shape is a
      //: sketch, and a sketch's selection box and its eight anchors are drawn
      //: by `wbRenderSketchHandles`, which only ever runs for the *single*
      //: selection: a marquee cleared that and put the id in the multi set
      //: instead, where a sketch had no decoration of any kind. So sweeping
      //: over a circle really did select it and really did show nothing.
      //: Promoting a one-item sweep is the honest fix rather than a second
      //: decoration: one item selected by a sweep and the same item selected by
      //: a click are the same selection, and should look and behave the same.
      //: (A sweep over several still has no one box to hang anchors off, which
      //: is why the class also has a visible style of its own now.)
      wbSelectedItem = null;
      if (wbMultiSelection.size === 1) {
        const key = [...wbMultiSelection][0];
        const sep = key.indexOf(":");
        wbMultiSelection.clear();
        wbSelectedItem = { kind: key.slice(0, sep), id: Number(key.slice(sep + 1)) };
      }
      wbInitPointerState.wbMarqueeJustSelected = true;
      wbApplySelectionHighlight();
    });

    // Images: paste, drag-and-drop, or the upload button, asked for
    // directly, and all three funnel through the same upload+place path
    // `handleFileUpload` already established for notes (POST /media/upload,
    // then a placed reference, a board object here instead of markdown text).
    //: The most the notebook keeps of one upload (`routes_files.MAX_FILE_BYTES`), said before the
    //: upload starts and not after a 50 MB request fails (audit 1028 B28).
    const wbPictureCap = 50 * 1024 * 1024;
    function wbPictureTooBig() {
      toast("That picture is over 50 MB, the most the notebook keeps. Shrink it and try again.", "info");
    }

    //: A picture pasted as an address or as markup, not as a file (audit 1028 B28): `text/uri-list`
    //: naming a picture, or the first `<img>` of `text/html` when the plain text is empty or just
    //: that address (a paragraph with a picture in it is still a paragraph).
    function wbPastedPictureAddress(data, html) {
      const plain = (data?.getData("text/plain") || "").trim();
      const listed = (data?.getData("text/uri-list") || "").split(/\r?\n/).map((line) => line.trim()).find((line) => line && !line.startsWith("#"));
      if (listed && /^data:image\/|\.(?:png|jpe?g|gif|webp|avif|bmp|svg)(?:[?#]|$)/i.test(listed)) return listed;
      if (!html) return "";
      const src = new DOMParser().parseFromString(html, "text/html").querySelector("img[src]")?.getAttribute("src") || "";
      return src && (!plain || plain === src) ? src : "";
    }

    async function wbPlaceImageUrl(url, x, y, alt = "") {
      try {
        const img = new Image();
        const naturalSize = await new Promise((resolve) => {
          img.onload = () => resolve({ w: img.naturalWidth, h: img.naturalHeight });
          img.onerror = () => resolve({ w: 300, h: 200 });
          img.src = mediaSrc(url);
        });
        //: Its own size, shrunk only to sit inside the view (wbpaste-1026).
        const view = wbVisibleCanvasRect();
        const [vx0, vy0] = wbClientToBoard(view.left, view.top);
        const [vx1, vy1] = wbClientToBoard(view.right, view.bottom);
        const { width, height } = wbPasteImageSize(naturalSize.w, naturalSize.h, vx1 - vx0, vy1 - vy0);
        await wbCreateObject("image", alt ? { url, alt } : { url }, x - width / 2, y - height / 2, width, height);
      } catch (err) {
        toast(err.message || voiceLine("failed", "add that image"), true);
      }
    }
    return { wbPastedPictureAddress, wbPictureCap, wbPictureTooBig, wbPlaceImageUrl };
  }

  function wbInitPointerPart10({ getLogicalMouse, wbPastedPictureAddress, wbPictureCap, wbPictureTooBig, wbPlaceImageUrl }) {
    //: A dropped file's name as its alt text (L-whiteboard-181): "harbor-plan_v2.png" reads "harbor plan v2". A name
    //: the app made up for a paste says nothing, so it is not kept.
    function wbPictureAltFromName(name) {
      const words = String(name || "").replace(/\.[A-Za-z0-9]{1,5}$/, "").replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 120);
      return /^(pasted picture|image|untitled|blob)$/i.test(words) ? "" : words;
    }

    //: An SVG is script-bearing markup, so the server cleans it (`core/svg_clean.py`) and the board shows it as a picture only
    //: (L-whiteboard-202, owner 2026-12-20). If cleaning took something out, the owner may keep the original instead, which is
    //: still shown only as a picture under a sandbox policy. A file it cannot clean is drawn to a PNG here and sent as one.
    async function wbSvgFileToPng(file) {
      const url = URL.createObjectURL(file);
      try {
        const img = new Image();
        img.src = url;
        await img.decode();
        const natural = Math.max(img.naturalWidth || 300, img.naturalHeight || 150);
        const scale = Math.min(4, 2048 / natural);
        const width = Math.max(1, Math.round((img.naturalWidth || 300) * scale)), height = Math.max(1, Math.round((img.naturalHeight || 150) * scale));
        const canvas = Object.assign(document.createElement("canvas"), { width, height });
        canvas.getContext("2d").drawImage(img, 0, 0, width, height);
        const blob = await new Promise((done) => canvas.toBlob(done, "image/png"));
        return blob ? new File([blob], `${String(file.name || "picture").replace(/\.svg$/i, "")}.png`, { type: "image/png" }) : null;
      } catch {
        return null;
      } finally {
        URL.revokeObjectURL(url);
      }
    }

    async function wbSendBoardPicture(file, extra = {}) {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("board", "true");
      for (const [key, value] of Object.entries(extra)) formData.append(key, value);
      return apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: formData });
    }

    async function wbPlaceSvg(file, x, y) {
      if (file.size > wbPictureCap) return wbPictureTooBig();
      const alt = wbPictureAltFromName(file.name);
      try {
        let uploaded = await wbSendBoardPicture(file);
        if (uploaded.removed?.length) {
          const keep = await confirmDialog(
            `Keep the original ${file.name || "SVG"}?\n\nIt had ${uploaded.removed.join(", ")} taken out so it can only be a picture. The original is still shown only as a picture and never runs anything.`,
            { confirmLabel: "Keep the original", cancelLabel: "Use the cleaned copy", danger: false }
          );
          if (keep) uploaded = await wbSendBoardPicture(file, { trust_svg: "true" });
        }
        await wbPlaceImageUrl(uploaded.url, x, y, alt);
      } catch (err) {
        const offline = err instanceof TypeError;
        if (!offline && !String(err.message || "").includes("svg-not-cleanable")) return toast(err.message || voiceLine("failed", "add that image"), true);
        const png = await wbSvgFileToPng(file);
        if (!png) return toast("That SVG could not be placed. Save it as a PNG first.", true);
        try {
          toast("That SVG could not be cleaned, so it is placed as a PNG.", "info");
          const uploaded = await wbSendBoardPicture(png);
          await wbPlaceImageUrl(uploaded.url, x, y, alt);
        } catch (again) {
          if (again instanceof TypeError) return wbPlaceImageUrl(wbInstances.outbox.keepFile(png), x, y, alt);
          toast(again.message || voiceLine("failed", "add that image"), true);
        }
      }
    }

    //: Said, not dropped silently (L-whiteboard-36): a board takes pictures and PDFs.
    function wbPictureRefusal(file) {
      if (!file.type?.startsWith("image/") && !/\.svg$/i.test(file.name || "")) return `A board takes pictures and PDFs; ${file.name || "that file"} is neither.`;
      return "";
    }
    async function wbPlaceUploadedImage(file, x, y) {
      if (wbFmtState.pdf?.isPdf(file)) return wbFmtState.pdf.place(file, x, y);
      if (!file) return;
      //: An SVG goes its own way (L-whiteboard-202): cleaned by the server, a PNG when it cannot be.
      if (file.type === "image/svg+xml" || /\.svg$/i.test(file.name || "")) return wbPlaceSvg(file, x, y);
      const refusal = wbPictureRefusal(file);
      if (refusal) return toast(refusal, "info");
      if (file.size > wbPictureCap) return wbPictureTooBig();
      try {
        const formData = new FormData();
        formData.append("file", file);
        //: Board-only until Save to Library: not listed, not read, not captioned (K18).
        formData.append("board", "true");
        const uploaded = await apiJson("/media/upload", {
          method: "POST",
          headers: authHeaders(),
          body: formData,
        });
        await wbPlaceImageUrl(uploaded.url, x, y, wbPictureAltFromName(file.name));
      } catch (err) {
        //: No server (L-whiteboard-109): the bytes stay on this tab and go up with the picture's create.
        if (err instanceof TypeError) return wbPlaceImageUrl(wbInstances.outbox.keepFile(file), x, y, wbPictureAltFromName(file.name));
        toast(err.message || voiceLine("failed", "add that image"), true);
      }
    }

    //: A `data:` picture is decoded to a file; one already in the notebook is placed as it is; a web
    //: address is refused with the reason, since the page may not fetch the web (`connect-src 'self'`).
    async function wbPlacePastedAddress(src, x, y) {
      const inline = /^data:(image\/[\w.+-]+);base64,([\s\S]*)$/i.exec(src);
      if (inline) {
        if (inline[2].length * 0.75 > wbPictureCap) return wbPictureTooBig();
        const bytes = Uint8Array.from(atob(inline[2]), (char) => char.charCodeAt(0));
        //: The upload route reads the type from the name's extension.
        const ext = inline[1].slice(6).toLowerCase().replace("jpeg", "jpg").replace("svg+xml", "svg");
        return wbPlaceUploadedImage(new File([bytes], `pasted-picture.${ext}`, { type: inline[1] }), x, y);
      }
      const local = src.startsWith(`${location.origin}/media/`) ? src.slice(location.origin.length) : src;
      if (local.startsWith("/media/")) return wbPlaceImageUrl(local, x, y);
      toast("This notebook works offline, so a picture from the web is not fetched. Save the picture, then paste or drop the file.");
    }

    wbInstances.on("dragover", (e) => {
      if (e.dataTransfer?.types?.includes("Files")) e.preventDefault();
    });
    wbInstances.on("drop", (e) => {
      if (!e.dataTransfer?.files?.length) return;
      e.preventDefault();
      const [x, y] = getLogicalMouse(e);
      for (const file of e.dataTransfer.files) wbPlaceUploadedImage(file, x, y);
    });
    // Paste has no drop coordinate to place at, the centre of whatever's
    // currently in view reads better than always the same fixed board
    // position, which would stack every pasted image on top of the last one.
    //: On the document, not the canvas: a paste goes to whatever has the
    //: focus, which after a click on a rail tool is not the canvas. Taken only
    //: while a board is on screen and nothing that takes typing has the focus.
    document.addEventListener("paste", (e) => {
      if (!wbCommandsLive() || wbIsEditingTarget(e.target) || e.target.closest?.("input, textarea, select, .modal-overlay, .sheet-overlay")) return;
      wbBoardState.pasteArrived = true;
      const data = e.clipboardData;
      const html = data?.getData("text/html") || "";
      if (wbClipboard?.stamp && html.includes(`content="${wbClipboard.stamp}"`)) {
        e.preventDefault();
        wbPasteClipboard();
        return;
      }
      const files = [...(data?.items || [])].filter((i) => i.kind === "file").map((i) => i.getAsFile()).filter(Boolean);
      if (files.length) {
        e.preventDefault();
        const [x, y] = wbViewCentre();
        files.forEach((file, i) => wbPlaceUploadedImage(file, x + i * WB_GRID_SPACING, y + i * WB_GRID_SPACING));
        return;
      }
      const address = wbPastedPictureAddress(data, html);
      if (address) {
        e.preventDefault();
        const [x, y] = wbViewCentre();
        wbPlacePastedAddress(address, x, y);
        return;
      }
      const text = data?.getData("text/plain") || "";
      //: A map's paste of an outline under a topic is the map's own (MINDMAP
      //: §12.2, the map half of FEAT-09); here a map keeps its own clipboard.
      if (text.trim()) {
        //: Text on a map is the map's alone: falling through to the board's own
        //: clipboard pasted a stale copy beside the outline (wbpaste-1026 sweep).
        if (wbIsMap()) return;
        e.preventDefault();
        wbPasteText(text, wbPointerOnBoard());
        return;
      }
      if (wbClipboard) {
        e.preventDefault();
        wbPasteClipboard();
      }
    });
    document.addEventListener("copy", (e) => {
      if (wbCommandsLive() && !wbIsEditingTarget(e.target) && !e.target.closest?.("input, textarea, select")) wbOnBoardCopy(e);
    });
    document.addEventListener("cut", (e) => {
      if (wbCommandsLive() && !wbIsEditingTarget(e.target) && !e.target.closest?.("input, textarea, select")) wbOnBoardCopy(e);
    });
    const imageFileInput = document.getElementById("wb-image-file-input");
    document.getElementById("wb-add-image")?.addEventListener("click", () => imageFileInput?.click());
    //: The map topic's own picture input (§12.1 item 2's fourth), beside the
    //: board's: the same recipe, a different destination. `wbMapEditPicture`
    //: says which topic it was opened for.
    const mapPictureInput = document.getElementById("wb-map-picture-input");
    mapPictureInput?.addEventListener("change", async () => {
      const file = mapPictureInput.files && mapPictureInput.files[0];
      mapPictureInput.value = "";
      await wbMapTakePicture(file);
    });
    imageFileInput?.addEventListener("change", () => {
      const [x, y] = wbViewCentre();
      for (const file of imageFileInput.files) wbPlaceUploadedImage(file, x, y);
      imageFileInput.value = "";
    });
    return {};
  }

  //: The file's surface: what other files call (L634).
  window.wbPointerMore = { part9: wbInitPointerPart9, part10: wbInitPointerPart10 };
})();
