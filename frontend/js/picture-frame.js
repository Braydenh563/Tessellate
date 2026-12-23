// picture-frame.js: the one frame round a picture that leaves the app (L-general-5521, the owner: "sometimes saving
// charts or diagrams the images dont come with titles or other labels"). A chart, a diagram, a board, the graph, a
// sketch and the Statistics page each draw their own content; what goes round it is here and nowhere else: its title,
// a note under it, the key to its colours, a ground and margins of its own, twice the size in pixels, and a file name
// made from the title. Lazy (`LAZY_MODULES.pictureFrame`), a property of `saveFile`: one name in the shared scope.
//
// The drawing is put inside a larger SVG at its own coordinates, so its ids, its sheet and its embedded board are
// untouched, and nothing the drawing's own sheet says reaches the words of the frame.
(() => {
  const SIDE_MOST = 16000; //: the longest side a browser's canvas takes
  const PIXELS_MOST = 64e6;
  const DARK = "rgb(27, 30, 38)";

  const escape = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const face = () => getComputedStyle(document.body).fontFamily;
  //: The app's flat ground for a picture, a colour per theme: the page's own is a gradient and a translucent card.
  const ground = () => (document.documentElement.dataset.theme === "dark" ? DARK : "rgb(255, 255, 255)");

  const pen = () => (pen.ctx ||= Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d", { willReadFrequently: true }));

  //: The words' colour for a ground, read off the colour as painted, so any way of writing one is understood.
  function inkFor(colour) {
    const ctx = pen();
    ctx.fillStyle = "#fff";
    ctx.fillStyle = colour;
    ctx.fillRect(0, 0, 1, 1);
    const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 140 ? "#1f2430" : "#eceef4";
  }

  function widthOf(text, size, weight = 400) {
    const ctx = pen();
    ctx.font = `${weight} ${size}px ${face()}`;
    return ctx.measureText(text).width;
  }

  //: Text in lines no wider than `room`: broken at its spaces, and inside a word (or a line of Japanese) that has none.
  //: Every letter is kept: a title is never cut.
  function wrap(text, room, size, weight = 400) {
    const lines = [];
    let line = "";
    for (const word of String(text).trim().split(/\s+/)) {
      const joined = line ? `${line} ${word}` : word;
      if (widthOf(joined, size, weight) <= room) {
        line = joined;
        continue;
      }
      if (line) lines.push(line);
      line = "";
      for (const letter of word) {
        if (line && widthOf(line + letter, size, weight) > room) {
          lines.push(line);
          line = "";
        }
        line += letter;
      }
    }
    return line ? [...lines, line] : lines;
  }

  //: Where everything goes, in the drawing's own units: `room` is what the frame adds on each side. The title grows with
  //: the drawing, so it reads at the size the whole picture is seen at.
  function layout(box, { title = "", note = "", legend = [], pad = 20 } = {}) {
    const size = Math.max(18, Math.min(96, (box.width + pad * 2) / 50));
    const small = size * 0.72;
    const edge = Math.max(pad, size);
    const words = [title.trim(), note.trim()];
    //: A narrow drawing under a long title is given the room for it, up to a line of about forty letters.
    const wanted = Math.max(Math.min(widthOf(words[0], size, 600), size * 20), Math.min(widthOf(words[1], small), size * 20), ...legend.map((one) => widthOf(one.text, small) + small * 1.6));
    const width = Math.max(box.width + pad * 2, words.some(Boolean) || legend.length ? Math.ceil(wanted + edge * 2) : 0);
    const inner = width - edge * 2;
    const parts = [];
    let y = edge;
    const put = (text, tall, weight, quiet) => {
      for (const line of wrap(text, inner, tall, weight)) {
        y += tall * 1.25;
        parts.push({ text: line, x: edge, y: y - tall * 0.3, size: tall, weight, quiet });
      }
    };
    put(words[0], size, 600, false);
    if (words[1]) y += size * 0.15;
    put(words[1], small, 400, true);
    if (legend.length) {
      y += size * 0.35 + small * 1.5;
      let x = edge;
      for (const one of legend) {
        const wide = small * 1.6 + widthOf(one.text, small);
        if (x > edge && x + wide > width - edge) {
          x = edge;
          y += small * 1.6;
        }
        parts.push({ ...one, x: x + small * 1.6, y: y - small * 0.35, size: small, weight: 400, swatch: { x, y: y - small * 1.25, side: small } });
        x += wide + small * 1.6;
      }
    }
    const top = parts.length ? y + size * 0.6 : pad;
    return { parts, width: Math.ceil(width), height: Math.ceil(box.height + top + pad), at: { x: pad, y: top } };
  }

  const boxOf = (svg) => {
    const [x, y, width, height] = (/<svg\b[^>]*?\bviewBox="([^"]+)"/.exec(svg)?.[1] || "0 0 0 0").trim().split(/[\s,]+/).map(Number);
    return { x, y, width, height };
  };

  //: `svg` (text) in its frame. `ground` "none" is a transparent picture, whose words take `ink`.
  function frame(svg, options = {}) {
    const box = boxOf(svg);
    const made = layout(box, options);
    const paint = options.ground || ground();
    const ink = options.ink || inkFor(paint === "none" ? ground() : paint);
    const left = box.x - made.at.x, top = box.y - made.at.y;
    const n = (value) => +value.toFixed(2);
    const words = made.parts.map((part) => {
      const { swatch } = part;
      const mark = swatch ? `<rect x="${n(left + swatch.x)}" y="${n(top + swatch.y)}" width="${n(swatch.side)}" height="${n(swatch.side)}" rx="${n(swatch.side / 4)}" fill="${escape(part.colour)}"${part.opacity ? ` fill-opacity="${part.opacity}"` : ""} />` : "";
      return `${mark}<text x="${n(left + part.x)}" y="${n(top + part.y)}" font-family="${escape(face())}" font-size="${n(part.size)}" font-weight="${part.weight}" fill="${escape(ink)}"${part.quiet ? ' fill-opacity="0.75"' : ""}>${escape(part.text)}</text>`;
    }).join("");
    const drawing = svg.slice(svg.search(/<svg\b/)).replace(/<svg\b[^>]*>/, (open) =>
      `${open.replace(/\s(?:x|y|width|height)="[^"]*"/g, "").replace(/\/?>$/, "")} x="${box.x}" y="${box.y}" width="${box.width}" height="${box.height}"${open.endsWith("/>") ? "/>" : ">"}`);
    const { width, height } = made;
    const view = `x="${n(left)}" y="${n(top)}" width="${width}" height="${height}"`;
    return {
      svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${n(left)} ${n(top)} ${width} ${height}" width="${width}" height="${height}">`
        + `${options.title ? `<title>${escape(options.title)}</title>` : ""}${paint === "none" ? "" : `<rect ${view} fill="${escape(paint)}" />`}${words}${drawing}</svg>`,
      width,
      height,
      at: made.at,
    };
  }

  const dataUrl = (blob) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });

  //: **The face a picture's words are in goes with it** (L-general-4817): an SVG drawn through `<img>`, or opened elsewhere,
  //: has only the system's faces, so words fitted in Lexend were drawn in another. Each vendored face the picture names is
  //: read off the page's own sheets and written into it, only the files whose letters are in it.
  async function faceStyle(svg) {
    const words = new Set([...svg.replace(/<[^>]*>/g, "")].map((letter) => letter.codePointAt(0)));
    const drawn = (rule) => {
      const ranges = [...rule.style.getPropertyValue("unicode-range").matchAll(/U\+([0-9a-f]+)(?:-([0-9a-f]+))?/gi)].map(([, from, to]) => [parseInt(from, 16), parseInt(to || from, 16)]);
      return !ranges.length || [...words].some((at) => ranges.some(([from, to]) => at >= from && at <= to));
    };
    const slant = /font-style\W+italic/.test(svg);
    const faces = [...document.styleSheets]
      .filter((sheet) => !sheet.disabled && /\/css\/(00-tokens-shell|fonts-lazy)\.css/.test(sheet.href || ""))
      .flatMap((sheet) => [...sheet.cssRules].filter((rule) => rule instanceof CSSFontFaceRule).map((rule) => ({ rule, base: sheet.href })))
      .filter(({ rule }) => svg.includes(rule.style.fontFamily.replace(/["']/g, "")) && (slant || rule.style.fontStyle !== "italic") && drawn(rule));
    const written = await Promise.all(faces.map(async ({ rule, base }) => {
      const url = rule.style.getPropertyValue("src").match(/url\("?([^")]+)/)[1];
      const data = await dataUrl(await (await api(new URL(url, base).href.slice(location.origin.length), { silent: true })).blob());
      //: The rule as written, its file in place of its address: the range and any size adjustment go with it.
      return rule.cssText.replace(/url\([^)]*\)/, () => `url(${data})`);
    })).catch(() => null); // the picture without its face, never no picture
    return written?.length ? `<style>${written.join("")}</style>` : "";
  }

  //: The picture with its face written in, as a saved .svg holds it.
  async function faced(svg) {
    const style = await faceStyle(svg);
    //: A function, so a `$` in it is a `$`.
    return style ? svg.replace(/<svg\b[^>]*>/, (open) => open + style) : svg;
  }

  //: `width` by `height` of a picture as a blob, `scale` pixels to a unit: drawn at that size from its vectors, never
  //: stretched, and at the largest size a canvas takes when it is larger than one. `over(ctx, k)` paints on top.
  async function raster(svg, width, height, { scale = 2, mime = "image/png", quality, over = null } = {}) {
    const k = Math.min(scale, SIDE_MOST / Math.max(width, height), Math.sqrt(PIXELS_MOST / (width * height)));
    const canvas = Object.assign(document.createElement("canvas"), { width: Math.max(1, Math.round(width * k)), height: Math.max(1, Math.round(height * k)) });
    const sized = svg.replace(/<svg\b[^>]*>/, (open) => open.replace(/\swidth="[^"]*"/, ` width="${canvas.width}"`).replace(/\sheight="[^"]*"/, ` height="${canvas.height}"`));
    const url = URL.createObjectURL(new Blob([sized], { type: "image/svg+xml;charset=utf-8" }));
    try {
      const img = new Image();
      await new Promise((resolve, reject) => {
        img.onload = resolve;
        img.onerror = () => reject(new Error("Couldn't draw this picture."));
        img.src = url;
      });
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      over?.(ctx, k);
      //: A trusted SVG picture (L-whiteboard-202) can taint the canvas: a refusal, said once, never a promise that hangs.
      return await new Promise((resolve, reject) => canvas.toBlob((made) => (made ? resolve(made) : reject(new Error("Couldn't save this picture."))), mime, quality));
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  //: A framed picture as a PNG, its face written in.
  const png = async (made, scale = 2) => raster(await faced(made.svg), made.width, made.height, { scale });

  //: A picture already painted (the graph, a sketch), `scale` of its pixels to a unit, in the same frame.
  async function canvasPng(drawn, options = {}, scale = 2) {
    const [width, height] = [drawn.width / scale, drawn.height / scale];
    const made = frame(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}"></svg>`, options);
    return raster(await faced(made.svg), made.width, made.height, { scale, over: (ctx, k) => ctx.drawImage(drawn, made.at.x * k, made.at.y * k, width * k, height * k) });
  }

  //: **A file named after the thing** (FEAT-14): `Launch plan.png`, in the title's own letters whatever its language. What
  //: a file system refuses is dropped, a leading dot too (it would hide the file).
  function name(title, extension, fallback = "Picture") {
    const clean = [...String(title || "").replace(/[\\/:*?"<>|\u0000-\u001f]+/g, " ").replace(/\s+/g, " ").replace(/^[. ]+/, "")].slice(0, 80).join("").trim();
    return `${clean || fallback}.${extension}`;
  }

  //: The heading a block of a note, a document or a reply stands under, "" when none is over it. Only among the blocks one
  //: text was drawn into (each carries its source line), so it is never a heading of the page around it.
  function headingOver(block) {
    const HEADS = "h1, h2, h3, h4, h5, h6";
    for (let at = block?.closest("[data-src-line]"); at; at = at.parentElement?.closest("[data-src-line]")) {
      for (let over = at.previousElementSibling; over; over = over.previousElementSibling) {
        const head = over.matches(HEADS) ? over : [...over.querySelectorAll(HEADS)].at(-1);
        if (head?.textContent.trim()) return head.textContent.trim();
      }
    }
    return "";
  }

  saveFile.picture = { headingOver, frame, layout, faceStyle, faced, dataUrl, raster, png, canvasPng, name, ground, inkFor, widthOf, wrap };
})();
