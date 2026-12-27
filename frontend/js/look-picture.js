// look-picture.js: a look saved as a picture, and read back from one (L-ui-modernisation-8501).
// Fetched by the first press of Save as picture, or by Import look given a picture.
//
// The picture is a small card with the look's one line (`settingsLook.lookText`) under it, drawn as
// black and white squares, `COLS` to the width and read from the bottom edge up. The squares are
// measured from the width alone, so a resized or JPEG copy still reads; a cropped one does not.
settingsLook.picture = (() => {
  const COLS = 120;
  const WIDTH = 1200;
  const CARD = 480;
  const MAGIC = [0x54, 0x4c];

  function crc32(bytes) {
    let crc = 0xffffffff;
    for (const byte of bytes) {
      crc ^= byte;
      for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
    return (~crc) >>> 0;
  }

  const word = (n) => [24, 16, 8, 0].map((shift) => (n >>> shift) & 255);

  //: The bit rows of `text`, the bottom row first: magic, length, the UTF-8 text, its checksum.
  function rows(text) {
    const body = [...new TextEncoder().encode(text)];
    const bytes = [...MAGIC, body.length >> 8, body.length & 255, ...body, ...word(crc32(body))];
    const bits = bytes.flatMap((byte) => [7, 6, 5, 4, 3, 2, 1, 0].map((i) => (byte >> i) & 1));
    const out = [];
    for (let at = 0; at < bits.length; at += COLS) out.push(bits.slice(at, at + COLS));
    return out;
  }

  //: The text in a picture `width` by `height`, `light(x, y)` giving its brightness; null when there is none.
  function read(light, width, height) {
    const cell = width / COLS;
    const byte = (n) => {
      let value = 0;
      for (let bit = n * 8; bit < n * 8 + 8; bit++) {
        const x = Math.floor(((bit % COLS) + 0.5) * cell);
        const y = Math.floor(height - (Math.floor(bit / COLS) + 0.5) * cell);
        value = (value << 1) | (y >= 0 && light(x, y) < 128 ? 1 : 0);
      }
      return value;
    };
    if (byte(0) !== MAGIC[0] || byte(1) !== MAGIC[1]) return null;
    const length = (byte(2) << 8) | byte(3);
    if ((length + 8) * 8 > Math.floor(height / cell) * COLS) return null;
    const body = Array.from({ length }, (_, i) => byte(4 + i));
    const sum = word(crc32(body));
    if (sum.some((part, i) => byte(4 + length + i) !== part)) return null;
    return new TextDecoder().decode(new Uint8Array(body));
  }

  //: The card is painted in the colours showing now, so the picture looks like the look it holds.
  function draw(line) {
    const grid = rows(line);
    const cell = WIDTH / COLS;
    const canvas = document.createElement("canvas");
    canvas.width = WIDTH;
    canvas.height = CARD + grid.length * cell;
    const pen = canvas.getContext("2d");
    const style = getComputedStyle(document.body);
    //: A token may be a `color-mix()` or another token, which a canvas cannot read: the browser resolves it first.
    const probe = document.body.appendChild(document.createElement("span"));
    probe.style.transition = "none";
    const token = (name) => {
      probe.style.color = `var(${name})`;
      return getComputedStyle(probe).color;
    };
    //: The sheet's own ground, painted twice: it is 0.97 opaque.
    pen.fillStyle = token("--modal-bg");
    pen.fillRect(0, 0, WIDTH, CARD);
    pen.fillRect(0, 0, WIDTH, CARD);
    pen.fillStyle = token("--surface-2");
    pen.fillRect(60, 60, WIDTH - 120, CARD - 120);
    pen.fillStyle = token("--ink");
    pen.font = `600 56px ${style.fontFamily}`;
    pen.fillText("A Tessellate look", 110, 160);
    pen.font = `28px ${style.fontFamily}`;
    pen.fillStyle = token("--muted");
    pen.fillText("Settings, Appearance, Import look opens this picture.", 110, 210);
    ["--accent", "--ink", "--muted", "--surface-3", "--modal-bg"].forEach((name, i) => {
      pen.fillStyle = token(name);
      pen.fillRect(110 + i * 130, 260, 100, 100);
      pen.strokeStyle = token("--border");
      pen.strokeRect(110 + i * 130, 260, 100, 100);
    });
    pen.fillStyle = "#ffffff";
    pen.fillRect(0, CARD, WIDTH, grid.length * cell);
    pen.fillStyle = "#000000";
    probe.remove();
    grid.forEach((bits, r) => bits.forEach((bit, i) => bit && pen.fillRect(i * cell, canvas.height - (r + 1) * cell, cell, cell)));
    return canvas;
  }

  function save() {
    const canvas = draw(settingsLook.lookText.current());
    canvas.toBlob((blob) => (blob ? saveFile("tessellate-look.png", blob) : toast(voiceLine("failed", "make that picture"), "info")), "image/png");
  }

  async function lineFrom(file) {
    const bitmap = await createImageBitmap(file);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const pen = canvas.getContext("2d", { willReadFrequently: true });
    pen.drawImage(bitmap, 0, 0);
    bitmap.close();
    const { data } = pen.getImageData(0, 0, canvas.width, canvas.height);
    const light = (x, y) => {
      const at = (y * canvas.width + x) * 4;
      return (data[at] * 299 + data[at + 1] * 587 + data[at + 2] * 114) / 1000;
    };
    return read(light, canvas.width, canvas.height);
  }

  async function importPicture(file) {
    const line = await lineFrom(file).catch(() => null);
    const check = line === null ? null : settingsLook.lookText.parse(line);
    if (!check || check.error) return toast("No look found in that picture.", "info");
    settingsLook.lookFile.applyChecked(check, "Imported a look", "Applied the look from that picture.");
  }

  return { cols: COLS, rows, read, save, importPicture };
})();
