// screensaver-art.js: an animated background's builder at work inside a screensaver scene (owner, 2026-12-22): the hills,
// the grass, the drops, the water and the nib of bg-art-nature.js, each run on a canvas of its own at the pace it was
// made for, and given to the scene's stage as one more picture. Fetched with the scenes that have one (`from`, screensaver-list.js).
(() => {
  const P = screensaverPaint;
  const { BG_ART_BUILDERS, bgArtFrameRate, state } = window.BgArtKit;
  //: In the scene's own colours. The background running behind the app has a rule for the words over it (`bgHolds`), and
  //: every ink of a scene came out under it: Koi pond's water, Pen strokes, and white paper that was grey (2026-12-26).
  const free = (fn) => {
    const held = state.bgHolds;
    state.bgHolds = null;
    try { return fn(); } finally { state.bgHolds = held; }
  };

  //: A background's builder at work: a unit of its own is a unit of the scene, `fine` how many pixels one gets, `wide` how
  //: far it goes when that is not the view (a thing with a place of its own in the scene), `turn` which of them this is,
  //: `begun`: one that moves has settled in its own `init`.
  screensaverPaint.art = function (kit, name, { hue, dark = true, density = 0.8, fine, wide = 0, turn = 0, begun = false }) {
    const at = { shown: null };
    const open = () => free(() => {
      const p = { width: wide || kit.size[0], height: 1000, frameCount: 0 };
      const style = BG_ART_BUILDERS[name](p, { dark, baseHue: hue, density, seedText: "", start: (kit.seed + turn * 7919) % 1e6, still: kit.run.quiet, bare: true });
      const share = Math.min(fine || style.pixelDensity, Math.max(0.2, kit.unit * 1.5));
      p.canvas = P.cloth(1, 1).canvas;
      [p.canvas.width, p.canvas.height] = [Math.round(p.width * share), Math.round(1000 * share)];
      p.drawingContext = p.canvas.getContext("2d");
      p.drawingContext.setTransform(share, 0, 0, share, 0, 0);
      Object.assign(at, { p, style, wide: kit.size[0], late: 0, fresh: true, share });
      style.init();
      if (kit.run.quiet || !begun) style.settle?.();
    });
    at.step = (dt) => {
      if (at.wide !== kit.size[0]) open();
      const { p, style } = at;
      const gap = 1 / Math.min(style.fps, bgArtFrameRate());
      at.late = Math.min(at.late + dt, gap * 2);
      while (at.late >= gap || at.fresh) {
        at.late = Math.max(0, at.late - gap);
        at.fresh = false;
        p.frameCount += 1;
        if (style.background === "clear") p.drawingContext.clearRect(0, 0, p.width, p.height);
        free(() => style.frame(p.frameCount));
        at.shown = null;
      }
    };
    at.draw = (stage, box = [0, 0, kit.size[0], 1000], look = {}) => {
      //: Sent to the stage when it has changed, or when the stage has lost what it had.
      if (!at.shown || !kit.pictures[name]) at.shown = kit.pictures[name] = stage.picture(at.p.canvas, kit.pictures[name]);
      stage.copy(kit.pictures[name], box, look);
    };
    at.again = open;
    return at;
  };
})();
