// whiteboard-thumbs.js: the board on screen kept as a small picture for its card (board-picture.js shows it).
// Loaded with the board code after whiteboard-interchange.js; it draws through whiteboard-export.js.

(() => {
  //: **Board thumbnails (INBOX 1317).** When edits settle (3 s) or the person
  //: clicks away from the board, the board is drawn through the export path to a
  //: ~480px WebP (JPEG where WebP cannot be encoded) and PUT to the server, which
  //: keeps it as a file and serves it to every card and widget as a cached
  //: <img>. The server's fingerprint decides whether a redraw is needed at all,
  //: so panning or selecting (which also mutate the DOM) costs one small GET.
  //: The SVG is built synchronously, before any await, because the click that
  //: leaves the board hides it and the export reads live sizes.
  const WB_THUMB = Object.freeze({ width: 480, maxHeight: 960, quality: 0.6, delayMs: 3000, maxBytes: 60 * 1024 });
  const wbThumbState = { timer: null, pending: null, busy: false, drawn: null, held: false };

  //: The default board has no note and no id; the server keeps its thumbnail
  //: under 0 (the owner, 2026-10-26: "the default board doesnt get a thumbnail":
  //: a falsy id was skipped here, so it only ever drew the schematic fallback).
  function wbThumbBoardId() {
    return window.currentBoardId ?? 0;
  }

  //: The look on screen: the server keeps a picture per look (L-whiteboard-2503).
  const wbThumbLook = () => (document.documentElement.dataset.mode === "dark" ? "dark" : "light");

  function wbThumbMark() {
    wbThumbState.pending = wbThumbBoardId();
    clearTimeout(wbThumbState.timer);
    wbThumbState.timer = setTimeout(() => wbThumbFlush(true), WB_THUMB.delayMs);
  }

  //: What the thumbnail is drawn from, as one string; null when it cannot be written (then it draws).
  //: A card's words are its note's title, which no row holds, so they are read off the cards.
  function wbThumbRows(id) {
    try {
      const cards = wbState.nodes?.length ? [...wbInstances.queryAll("#wb-html-layer .node-card .wb-card-content")].map((el) => el.textContent) : [];
      const settings = [wbMapTheme(), wbState.background, wbState.layers, wbIsMap() && wbMapLayout()];
      return JSON.stringify([id, wbThumbLook(), ...settings, wbState.nodes, wbState.sketches, wbState.objects, cards]);
    } catch {
      return null;
    }
  }

  //: **What the server cannot measure** (L-mindmap-6650): each topic as wide as its words, marks and date came
  //: out. It draws the card's picture itself until this page's is stored, and its lines crossed the words. Read
  //: now, before the await: leaving the board hides it. A culled topic is not measured; its last size is kept.
  function wbThumbSizes() {
    const sizes = {};
    if (!wbMapLevelLooks.calm()) return sizes;
    for (const el of wbInstances.queryAll("#wb-html-layer .wb-map-node:not(.wb-culled)")) {
      if (el.offsetHeight) sizes[el.dataset.id] = [el.offsetWidth, el.offsetHeight];
    }
    return sizes;
  }

  //: The drawing as a small picture, or null when even the lower quality is over the server's limit.
  async function wbThumbBlob(built) {
    const w = Math.max(1, Math.min(WB_THUMB.width, Math.round(built.width)));
    const h = Math.max(1, Math.min(WB_THUMB.maxHeight, Math.round((built.height * w) / built.width)));
    for (const quality of [WB_THUMB.quality, 0.4]) {
      let blob = await wbRasterizeSvg(built.svg, w, h, "image/webp", quality);
      if (blob.type !== "image/webp") blob = await wbRasterizeSvg(built.svg, w, h, "image/jpeg", quality);
      if (blob.size <= WB_THUMB.maxBytes) return blob;
    }
    return null;
  }

  //: Reads the items' styles, then says whether this board, in this look, is still the one to draw.
  //: **Never under a gesture**: a drag begun while the styles were read had the drawing land in it
  //: (852 ms of a branch drag at 4x, 500 topics, 2026-12-24). A change marks its own next flush.
  async function wbThumbStillDue(container, id, look) {
    await wbExportPaint.warm(container);
    if (wbThumbState.held && wbThumbState.pending === null) wbThumbMark();
    if (wbThumbState.pending !== null || container.offsetParent === null) return false;
    return String(wbThumbBoardId()) === String(id) && wbThumbLook() === look;
  }

  async function wbThumbFlush(settled = false) {
    clearTimeout(wbThumbState.timer);
    const id = wbThumbState.pending;
    wbThumbState.pending = null;
    const container = wbInstances.container();
    if (id === null || wbThumbState.busy || String(wbThumbBoardId()) !== String(id)) return;
    if (!container || container.offsetParent === null) return;
    if (!(wbState.nodes?.length || wbState.sketches?.length || wbState.objects?.length)) return;
    //: **Drawn only when the board changed** (L-general-496): a selection or a pan marks the
    //: thumbnail too, and each such flush drew the whole board for export (265-524 ms on 300
    //: cards) before the server could say its picture was current. The rows, as text, say it first.
    const rows = wbThumbRows(id);
    if (rows !== null && rows === wbThumbState.drawn) return;
    const sizes = wbThumbSizes();
    //: Refused (a binned board), the server keeps its estimate, as it keeps its own picture below.
    if (Object.keys(sizes).length) {
      apiJson(`/whiteboard/boards/${id}/thumbnail/sizes`, { method: "PUT", body: JSON.stringify({ sizes }), silent: true }).catch(() => {});
    }
    let built;
    let state = null;
    const look = wbThumbLook();
    const asked = () => apiJson(`/whiteboard/boards/${id}/thumbnail/state?look=${look}`);
    wbThumbState.busy = true;
    try {
      //: **Settled edits ask the server before drawing** (L-general-521: 117 to 291 ms frame, 4x, 3.6 to 4.4 s after
      //: a map opens whose picture was current). A click away or a hidden page still draws first: it hides the board.
      if (settled) {
        state = await asked();
        if (state.stored === state.fp) return void (wbThumbState.drawn = rows);
        if (!(await wbThumbStillDue(container, id, look))) return;
      }
      built = wbBuildExportSvg("board");
      state ||= await asked();
      if (state.stored === state.fp) return void (wbThumbState.drawn = rows);
      const blob = await wbThumbBlob(built);
      if (!blob) return;
      await api(`/whiteboard/boards/${id}/thumbnail?fp=${state.fp}&look=${look}`, {
        method: "PUT",
        headers: { "Content-Type": blob.type },
        body: blob,
        silent: true,
      });
      wbThumbState.drawn = rows;
    } catch {
      // A thumbnail is a convenience: the SVG preview stays the fallback.
    } finally {
      wbThumbState.busy = false;
    }
  }

  //: It watches the board canvas, built when a board first opens (row 21).
  onSurface("board", function wbThumbWatch() {
    const container = document.getElementById("whiteboard-container"); // page wiring, at load (L-whiteboard-53)
    if (!container) return;
    new MutationObserver(wbThumbMark).observe(container, { childList: true, subtree: true, attributes: true });
    document.addEventListener(
      "pointerdown",
      (event) => {
        wbThumbState.held = container.contains(event.target);
        if (wbThumbState.pending !== null && !wbThumbState.held) wbThumbFlush();
      },
      true
    );
    for (const type of ["pointerup", "pointercancel"]) document.addEventListener(type, () => (wbThumbState.held = false), true);
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden" && wbThumbState.pending !== null) wbThumbFlush();
    });
  });
})();
