// board-picture.js: a board's stored picture, or its drawing, in the place `mapPreview` (note-cards.js)
// made for it. Loaded with map-preview.js (module `mapPreview`), so a gallery drawn before either file is
// in gets its pictures all the same (L-whiteboard-2503).

(() => {
  // The server sets `thumb_v` only while the file is current for the board, and the URL carries it with the
  // look, so the browser caches each version for good (INBOX 1317).
  const look = () => (document.documentElement.dataset.mode === "dark" ? "dark" : "light");
  const shown = new WeakMap();
  const kept = (board) => Boolean(board?.thumb_v && board.thumb_looks?.includes(look()));

  function mapRaster(board, size) {
    const picture = Object.assign(new Image(), {
      className: `board-minimap board-minimap-${size}`,
      alt: "",
      loading: "lazy",
      decoding: "async",
      src: `/media/board-thumb/${board.id ?? 0}?v=${board.thumb_v}&look=${look()}`,
    });
    shown.set(picture, { board, size });
    return picture;
  }

  //: A picture is kept in each look the board was seen in. In the other look its drawing stands in, whose
  //: colours follow the theme; a crop (`mapPreview`) is always drawn.
  function mapPicture(svg, board, size) {
    if (svg.dataset.crop || !kept(board) || !svg.parentNode) {
      mapPreviewDraw(svg, board, size);
      if (!svg.dataset.crop) shown.set(svg, { board, size });
      return;
    }
    const picture = mapRaster(board, size);
    picture.setAttribute("class", svg.getAttribute("class"));
    svg.replaceWith(picture);
  }

  //: The look changed under pictures on screen: each is asked for again, its place and its classes kept.
  document.addEventListener("appearance-changed", () => {
    for (const old of document.querySelectorAll(".board-minimap")) {
      const was = shown.get(old);
      if (!was?.board.thumb_v || (old.matches("svg") && !kept(was.board))) continue;
      const now = mapPreview(was.board, { size: was.size });
      now.setAttribute("class", old.getAttribute("class"));
      old.replaceWith(now);
    }
  });

  Object.assign(window, { mapPicture, mapRaster: Object.assign(mapRaster, { kept }) });
})();
