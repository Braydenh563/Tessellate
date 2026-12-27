// screensaver-stage-2d.js: the screensaver's stage on Canvas 2D, for a machine without WebGL2 (L-general-4650). It answers
// the calls of screensaver-stage.js: a layer is lit once, kept, and lit again when the light has moved on (`LIGHT_S`), so
// a frame is copies only. What it leaves out: bending grass, light by the pixel, the river of stars' dust.
(() => {
  const { css, mix, clamp, glow, cloth } = screensaverPaint;
  const LIGHT_S = 20;
  const LIT_MOST = 5; // one picture is seen at a few depths, and each is a canvas of its own
  const byte = (c) => c.map((v) => v * 255);

  class FlatStage {
    constructor(canvas, { clear = false } = {}) {
      Object.assign(this, { canvas, clear, kind: "flat", ctx: canvas.getContext("2d", { alpha: clear }), view: [1600, 1000], light: null, lamps: [], time: 0, tints: new Map(), lost: false });
    }
    size(width, height, share = 1) {
      const [w, h] = [Math.max(2, Math.round(width * share)), Math.max(2, Math.round(height * share))];
      if (this.canvas.width !== w) this.canvas.width = w;
      if (this.canvas.height !== h) this.canvas.height = h;
      this.view = [width / height * 1000, 1000];
      this.unit = h / 1000;
    }
    picture(source, into = null) {
      return Object.assign(into || {}, { source, width: source.width, height: source.height, lit: null });
    }
    drop() {}
    round(made) { return made; }
    async glimpse(width, height) {
      const small = Object.assign(document.createElement("canvas"), { width, height }).getContext("2d", { willReadFrequently: true });
      small.drawImage(this.canvas, 0, 0, width, height);
      return small.getImageData(0, 0, width, height).data;
    }
    lit(time, light, lamps = []) {
      Object.assign(this, { time, light, lamps });
    }
    begin(time, light, lamps) {
      this.lit(time, light, lamps);
      const { ctx, unit } = this;
      ctx.setTransform(unit, 0, 0, unit, 0, 0);
      ctx.globalAlpha = 1;
      if (this.clear) ctx.clearRect(0, 0, ...this.view);
    }
    end() {}
    flush() {}
    sky(sky, line) {
      const { ctx, view } = this;
      const g = ctx.createLinearGradient(0, 0, 0, line);
      [[0, sky.top], [0.6, sky.mid], [1, sky.low]].forEach(([at, colour]) => g.addColorStop(at, css(byte(colour))));
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, ...view);
      ctx.globalCompositeOperation = "lighter";
      if (sky.sun[2] > 0.01) glow(ctx, sky.sun[0], sky.sun[1], 420, byte(sky.glow), 0.8 * sky.sun[2]);
      ctx.globalCompositeOperation = "source-over";
      const many = Math.round(sky.cloud[0] * 16);
      const wide = view[0] + 700;
      for (let i = 0; i < many; i += 1) {
        const x = ((i * 397.3 + sky.time * (3 + i % 4)) % wide) - 350;
        const y = 60 + (i * 137) % (line * 0.62);
        ctx.globalAlpha = 0.5 * sky.cloud[3];
        for (let k = 0; k < 4; k += 1) glow(ctx, x + (k - 1.5) * 70, y + (k % 2) * 16, 120 - k * 9, byte(k % 2 ? sky.cloudL : mix(sky.cloudL, sky.cloudD, 0.5)), 0.7);
        ctx.globalAlpha = 1;
      }
    }
    low(name, size, draw) { draw(); }
    held(name, at, draw) { draw(); }
    turns(name, parts, start, strip, last) {
      start();
      strip();
      last();
    }
    copy(picture, box, { tone = [1, 1, 1, 1], flip = 0, skew = 0, add = 0 } = {}) {
      const { ctx } = this;
      ctx.save();
      ctx.globalAlpha = clamp(tone[3]);
      if (add) ctx.globalCompositeOperation = "lighter";
      if (skew) ctx.transform(1, 0, skew / box[3], 1, -skew * box[1] / box[3], 0);
      if (flip && picture.source !== this.canvas) {
        ctx.save();
        ctx.translate(0, box[1] * 2 + box[3]);
        ctx.scale(1, -1);
        ctx.drawImage(picture.source, ...box);
        ctx.restore();
      } else ctx.drawImage(picture.source, ...box);
      ctx.restore();
    }
    //: The layer in this hour's light, on a canvas of its own no wider than it is seen.
    //: One for each haze it is seen through: a balloon near by had the haze of the farthest one of its kind.
    litLayer(picture, fog, own, dim) {
      picture.lit ||= new Map();
      const key = [...fog, own, dim].map((v) => Math.round(v * 12)).join();
      if (!picture.lit.has(key) && picture.lit.size >= LIT_MOST) {
        const [old, spare] = [...picture.lit].reduce((a, b) => (b[1].at < a[1].at ? b : a));
        picture.lit.delete(old);
        picture.lit.set(key, { canvas: spare.canvas, at: Infinity });
      }
      const have = picture.lit.get(key);
      if (have && this.time - have.at < LIGHT_S && this.time >= have.at) return have.canvas;
      const { canvas } = have || cloth(picture.width, picture.height);
      const ctx = canvas.getContext("2d");
      const [w, h] = [picture.width, picture.height];
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalCompositeOperation = "source-over";
      ctx.globalAlpha = 1;
      ctx.clearRect(0, 0, w, h);
      ctx.drawImage(picture.source, 0, 0);
      if (own < 1) {
        //: Where it is half there the tint would show through as pale: it is made nearly whole first, and cut again after.
        for (let i = 0; i < 3; i += 1) ctx.drawImage(picture.source, 0, 0);
        const lit = this.light.amb.map((v, i) => (v + this.light.key[i] * 0.72) * dim * 255);
        ctx.globalCompositeOperation = "multiply";
        ctx.fillStyle = css(mix(lit, [255, 255, 255], own));
        ctx.fillRect(0, 0, w, h);
        ctx.globalCompositeOperation = "source-over";
        const air = byte(this.light.air);
        const g = ctx.createLinearGradient(0, 0, 0, h);
        for (const at of [0, 0.35, 0.7, 1]) g.addColorStop(at, css(air, clamp(fog[0] + fog[1] * at ** fog[2])));
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, w, h);
        ctx.globalCompositeOperation = "destination-in";
        ctx.drawImage(picture.source, 0, 0);
      }
      picture.lit.set(key, { canvas, at: this.time });
      return canvas;
    }
    layer(picture, box, { fog = [0, 0, 1], own = 0, alpha = 1, dim = 1, sway = null, flip = 0 } = {}) {
      if (!picture || Math.min(box[0], box[0] + box[2]) > this.view[0] || Math.max(box[0], box[0] + box[2]) < 0) return;
      const { ctx } = this;
      ctx.save();
      ctx.globalAlpha = clamp(alpha);
      const hung = sway && sway[3] < 0;
      ctx.translate(box[0], box[1] + (hung ? 0 : box[3]));
      if (sway) ctx.transform(1, 0, (hung ? 1 : -1) * sway[0] / box[3] * Math.sin(this.time * sway[2]), 1, 0, 0);
      if (hung) ctx.translate(0, box[3]);
      ctx.scale(box[2] < 0 ? -1 : 1, flip ? -1 : 1);
      ctx.drawImage(this.litLayer(picture, fog, own, dim), 0, flip ? 0 : -box[3], Math.abs(box[2]), box[3]);
      ctx.restore();
    }
    over(draw) { draw(); }
    //: What stands over the line, upside down, in slices that shift as the water moves.
    water({ line, foot = this.view[1], deep, near, glint, sun, rough = 1, rings = [] }) {
      const { ctx, view, unit, canvas, time } = this;
      const slices = 44;
      for (let i = 0; i < slices; i += 1) {
        const [d, high] = [i / slices, (foot - line) / slices];
        const from = Math.max(0, line - (d * (foot - line) + high) * (0.72 + 0.2 * d));
        const shift = Math.sin(i * 1.9 + time * 1.3) * rough * (2 + 14 * d);
        ctx.drawImage(canvas, 0, from * unit, canvas.width, Math.max(1, high * unit), shift - 16, line + i * high, view[0] + 32, high + 1);
      }
      const g = ctx.createLinearGradient(0, line, 0, foot);
      g.addColorStop(0, css(byte(deep), 0.2));
      g.addColorStop(1, css(byte(near), 0.72));
      ctx.fillStyle = g;
      ctx.fillRect(0, line, view[0], foot - line);
      for (let i = 0; i < 26 && sun[2] > 0.03; i += 1) {
        const d = i / 26;
        ctx.fillStyle = css(byte(glint), 0.5 * sun[2]);
        ctx.fillRect(sun[0] - (14 + 90 * d) * Math.abs(Math.sin(i * 7.3 + time)), line + d * (foot - line), (28 + 150 * d) * Math.abs(Math.sin(i * 3.1 + time * 0.7)), 1.6 + 2 * d);
      }
      ctx.lineWidth = 1.4;
      for (const [x, y, r, a] of rings) {
        ctx.strokeStyle = css(byte(glint), clamp(a * 0.35));
        ctx.beginPath();
        ctx.ellipse(x, y, r, r * 0.3, 0, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    //: A picture of a scene's own; it says how it is drawn here (`flat`), or is left out.
    draw(name, fs, values, box = [0, 0, ...this.view], pictures = {}, flat = null) {
      if (!flat) return;
      this.ctx.save();
      flat(this.ctx, values, box, this);
      this.ctx.restore();
    }
    //: One cell of a sheet in one of 6 by 6 by 6 colours, kept.
    tinted(sheet, cell, tint) {
      const step = tint.map((v) => Math.round(clamp(v, 0, 1) * 5) / 5);
      const key = `${sheet.name}|${cell[0]}|${cell[1]}|${step}`;
      if (this.tints.has(key)) return this.tints.get(key);
      const { source, width, height } = sheet.picture;
      const [x, y, w, h] = [cell[0] * width, cell[1] * height, (cell[2] - cell[0]) * width, (cell[3] - cell[1]) * height];
      const { canvas, ctx } = cloth(w, h);
      ctx.drawImage(source, x, y, w, h, 0, 0, w, h);
      ctx.globalCompositeOperation = "multiply";
      ctx.fillStyle = css(byte(step));
      ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = "destination-in";
      ctx.drawImage(source, x, y, w, h, 0, 0, w, h);
      if (this.tints.size > 400) this.tints.clear();
      this.tints.set(key, canvas);
      return canvas;
    }
    sprite(sheet, cell, x, y, w, h, turn = 0, tint = [1, 1, 1], alpha = 1, add = 0) {
      if (alpha <= 0.02 || x + Math.abs(w) < 0 || x - Math.abs(w) > this.view[0]) return;
      const { ctx } = this;
      ctx.globalAlpha = clamp(alpha);
      ctx.globalCompositeOperation = add > 0.5 ? "lighter" : "source-over";
      const small = this.tinted(sheet, cell, tint);
      if (!turn && w > 0) ctx.drawImage(small, x - w / 2, y - h / 2, w, h);
      else {
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(turn);
        if (w < 0) ctx.scale(-1, 1);
        ctx.drawImage(small, -Math.abs(w) / 2, -h / 2, Math.abs(w), h);
        ctx.restore();
      }
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";
    }
    stop() { this.tints.clear(); }
  }
  screensaverPaint.FlatStage = FlatStage;
})();
