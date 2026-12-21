(() => {
  // whiteboard-ink-replay.js: play a board's pen strokes back in the order they were drawn, and write that as a GIF
  // (L-whiteboard-4). A stroke is saved whole, without timing, so the order is the order they were saved in (a sketch's id only
  // grows) and each stroke appears at once; reduced motion skips straight to the finished board.
  const FRAME_CAP = 40;
  let timer = null, hidden = [];

  //: Pure: the pen and marker strokes among `sketches`, oldest first. `parse` reads a sketch's data (wbSketchParsedData).
  function order(sketches, parse) {
    return (sketches || [])
      .filter((s) => { const p = parse(s); return p && (p.shape === "draw" || p.shape === "highlighter"); })
      .sort((a, b) => a.id - b.id);
  }

  //: Pure: how many strokes each frame shows, at most `cap` frames: always one more than the last, ending on all of them.
  function plan(count, cap = FRAME_CAP) {
    if (count < 1) return [];
    const frames = Math.min(count, cap), out = [];
    for (let i = 1; i <= frames; i++) out.push(Math.round((count * i) / frames));
    return out;
  }

  const strokes = () => order(wbState.sketches, wbSketchParsedData);

  //: Put every hidden stroke back and stop.
  function stop() {
    if (timer) clearTimeout(timer);
    timer = null;
    for (const el of hidden) el.style.visibility = "";
    hidden = [];
  }

  //: **Replay ink** (the Edit menu and the palette): the strokes vanish, then come back one by one, about three seconds in all.
  //: Running it again, or leaving the board, ends it with everything shown.
  function start() {
    stop();
    const list = strokes();
    if (!list.length) { toast("There is no pen drawing on this board to replay."); return false; }
    if (reducedMotionWanted()) { toast("Replay skipped to the end: reduced motion is on."); return true; }
    hidden = list.map((s) => wbInstances.query(`.sketch-group[data-id="${s.id}"]`)).filter(Boolean);
    for (const el of hidden) el.style.visibility = "hidden";
    const gap = Math.max(60, Math.min(400, 3000 / list.length));
    let shown = 0;
    const tick = () => {
      if (shown < hidden.length) hidden[shown++].style.visibility = "";
      if (shown < hidden.length) timer = setTimeout(tick, gap);
      else stop();
    };
    timer = setTimeout(tick, 250);
    return true;
  }

  //: Decode a PNG blob to RGBA pixels.
  async function pixels(blob, width, height) {
    const bitmap = await createImageBitmap(blob);
    const canvas = document.createElement("canvas");
    canvas.width = width; canvas.height = height;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(bitmap, 0, 0, width, height);
    return ctx.getImageData(0, 0, width, height).data;
  }

  //: **GIF export**: the board drawn again for each step of `plan`, with the strokes not yet drawn left out, as one looping GIF.
  async function exportGif(scope) {
    const list = strokes();
    if (!list.length) { toast("There is no pen drawing on this board to make a GIF of."); return false; }
    const frames = [];
    let size = null;
    for (const count of plan(list.length)) {
      const skip = new Set(list.slice(count).map((s) => s.id));
      const { svg, width, height } = wbBuildExportSvg(scope, { skipSketches: skip });
      //: At most about 900 px on the long side, so a frame stays small; the first frame fixes the size of all.
      const scale = 1 / Math.max(1, Math.ceil(Math.max(width, height) / 900));
      size ||= { w: Math.max(1, Math.round(width * scale)), h: Math.max(1, Math.round(height * scale)) };
      frames.push(await pixels(await wbRasterizeSvg(svg, size.w, size.h, "image/png"), size.w, size.h));
    }
    const bytes = wbFmtState.gif.encode({ width: size.w, height: size.h, frames });
    await saveFile(wbExportFileName(scope, "gif"), new Blob([bytes], { type: "image/gif" }));
    return true;
  }

  Object.assign((wbFmtState.inkReplay ||= {}), { order, plan, start, stop, exportGif, strokes });
  //: Folded in from whiteboard-gif.js (the boards pack is one request per file); its own closure.
  (() => {
    // whiteboard-gif.js: a small animated-GIF writer (the GIF export of the ink replay, L-whiteboard-4). Written from the
    // GIF89a spec, offline and with no library: a fixed 256-colour palette (a 6x6x6 colour cube plus 40 greys, so a pen
    // drawing's anti-aliased greys stay grey), no dithering, the standard variable-width LZW. Pure; node-tested in
    // tests/test_wb_gif.py.
    const GREYS = 40;
    const ascii = (s) => [...s].map((c) => c.charCodeAt(0));

    //: The palette as a flat [r, g, b, ...] of 256 entries.
    function palette() {
      const out = [];
      for (let r = 0; r < 6; r++) for (let g = 0; g < 6; g++) for (let b = 0; b < 6; b++) out.push(r * 51, g * 51, b * 51);
      for (let i = 0; i < GREYS; i++) { const v = Math.round((i * 255) / (GREYS - 1)); out.push(v, v, v); }
      return out;
    }

    //: The palette index for one colour: a near-grey takes the grey ramp, anything else the nearest cube cell.
    function indexOf(r, g, b) {
      if (Math.abs(r - g) < 10 && Math.abs(g - b) < 10) return 216 + Math.round(((r + g + b) / 3 / 255) * (GREYS - 1));
      return 36 * Math.round(r / 51) + 6 * Math.round(g / 51) + Math.round(b / 51);
    }

    //: RGBA pixels as palette indexes (a transparent pixel is read as white, the ground of an export).
    function quantise(rgba) {
      const out = new Uint8Array(rgba.length / 4);
      for (let i = 0, j = 0; i < rgba.length; i += 4, j++) {
        const a = rgba[i + 3] / 255, back = 255 * (1 - a);
        out[j] = indexOf(Math.round(rgba[i] * a + back), Math.round(rgba[i + 1] * a + back), Math.round(rgba[i + 2] * a + back));
      }
      return out;
    }

    //: GIF's LZW over 8-bit indexes: clear 256, end 257, codes grow from 9 to 12 bits, the table is cleared when full.
    function lzw(indexes) {
      const bytes = [];
      let acc = 0, bits = 0, size = 9, next = 258;
      const put = (code) => {
        acc |= code << bits; bits += size;
        while (bits >= 8) { bytes.push(acc & 255); acc >>>= 8; bits -= 8; }
      };
      let table = new Map();
      put(256);
      let prefix = indexes[0];
      for (let i = 1; i < indexes.length; i++) {
        const k = indexes[i], key = prefix * 256 + k;
        if (table.has(key)) { prefix = table.get(key); continue; }
        put(prefix);
        if (next < 4096) {
          table.set(key, next++);
          if (next - 1 === 1 << size && size < 12) size++;
        } else { put(256); table = new Map(); next = 258; size = 9; }
        prefix = k;
      }
      put(prefix);
      put(257);
      if (bits) bytes.push(acc & 255);
      return bytes;
    }

    //: `frames`: RGBA arrays of width * height * 4. `delay` is the time on each frame in 1/100 s; the last frame waits
    //: `hold`. Returns the file's bytes. It loops forever.
    function encode({ width, height, frames, delay = 12, hold = 150 }) {
      const out = [];
      const u16 = (n) => out.push(n & 255, (n >> 8) & 255);
      out.push(...ascii("GIF89a"));
      u16(width); u16(height);
      out.push(0xf7, 0, 0, ...palette());
      out.push(0x21, 0xff, 11, ...ascii("NETSCAPE2.0"), 3, 1, 0, 0, 0);
      frames.forEach((rgba, n) => {
        out.push(0x21, 0xf9, 4, 4);
        u16(n === frames.length - 1 ? hold : delay);
        out.push(0, 0);
        out.push(0x2c); u16(0); u16(0); u16(width); u16(height); out.push(0);
        out.push(8);
        const data = lzw(quantise(rgba));
        for (let i = 0; i < data.length; i += 255) { const part = data.slice(i, i + 255); out.push(part.length, ...part); }
        out.push(0);
      });
      out.push(0x3b);
      return Uint8Array.from(out);
    }

    Object.assign((wbFmtState.gif ||= {}), { encode, palette, indexOf, quantise, lzw });
  })();
})();
