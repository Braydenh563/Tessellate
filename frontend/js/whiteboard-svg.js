(() => {
  // whiteboard-svg.js: an SVG dropped, pasted or chosen on a board (L-whiteboard-202, owner 2026-12-20). An SVG is
  // script-bearing markup, so the server cleans it (core/svg_clean.py) and the board shows it as a picture only. If
  // cleaning took something out, the owner may keep the original instead, still a picture under a sandbox policy. A file
  // the server cannot clean is drawn to a PNG here and placed as that. Joins `wbFmtState`; names app.js at run time only.
  const NOT_CLEANABLE = "That SVG could not be cleaned";

  async function toPng(file) {
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      const natural = Math.max(img.naturalWidth || 300, img.naturalHeight || 150);
      const scale = Math.min(4, 2048 / natural);
      const width = Math.max(1, Math.round((img.naturalWidth || 300) * scale));
      const height = Math.max(1, Math.round((img.naturalHeight || 150) * scale));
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

  function upload(file, trust) {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("board", "true");
    if (trust) formData.append("trust_svg", "true");
    return apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: formData });
  }

  async function chosen(file, uploaded) {
    if (!uploaded.removed?.length) return uploaded;
    const keep = await confirmDialog(
      `Keep the original ${file.name || "SVG"}?\n\nIt had ${uploaded.removed.join(", ")} taken out so it can only be a picture. The original is still shown only as a picture and never runs anything.`,
      { confirmLabel: "Keep the original", cancelLabel: "Use the cleaned copy", danger: false }
    );
    return keep ? upload(file, true) : uploaded;
  }

  //: `h` is what the placer in whiteboard-pointer-more.js hands over: the size rule, the alt words, how a picture address
  //: and a plain picture file are placed (the latter also keeps a file for later when there is no server).
  async function place(file, x, y, h) {
    if (file.size > h.cap) return h.tooBig();
    try {
      const uploaded = await chosen(file, await upload(file, false));
      return await h.placeUrl(uploaded.url, x, y, h.alt);
    } catch (err) {
      if (!(err instanceof TypeError) && !String(err.message || "").startsWith(NOT_CLEANABLE)) return toast(err.message || voiceLine("failed", "add that image"), true);
      const png = await toPng(file);
      if (!png) return toast("That SVG could not be placed. Save it as a PNG first.", "info");
      toast("That SVG could not be cleaned, so it is placed as a PNG.", "info");
      return h.placeFile(png, x, y);
    }
  }

  Object.assign((wbFmtState.svg ||= {}), { place, toPng });
})();
