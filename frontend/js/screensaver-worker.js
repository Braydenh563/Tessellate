// screensaver-worker.js: a place behind the page, drawn in a thread of its own (L-general-5704, 5705). It runs the
// screensaver's own files on two canvases the page has handed over (bg-art-scenes.js, `apart`), so neither the drawing of a
// scene, nor the wait for its shaders, nor the handing of each frame to the screen is time the page is waiting for. What
// those files ask a page for is little, and stands here: a canvas to draw on, the accent, and what was kept under a key.
// What the page says is an `act` with its `value`; what is said back is `set` (a mark for the layer), `seen` (the picture,
// small: how strong it may be is the page's to say), `flat`, `up` and `no` (it cannot be done here, and the page draws it).
(() => {
  const say = (act, value) => self.postMessage({ act, value });
  const page = { hidden: false, accent: "", kept: {} };
  Object.assign(self, {
    window: self,
    document: {
      get hidden() { return page.hidden; },
      createElement: () => new OffscreenCanvas(1, 1),
      addEventListener() {},
    },
    getComputedStyle: () => ({ getPropertyValue: () => page.accent }),
    prefs: { json: (key, usual) => page.kept[key] ?? usual },
    //: The page's own frames are not in the way here.
    afterFrames: (fn) => fn(),
    onViewportResize() {},
    screensaverHeld: new Set(),
  });

  let [scene, answer] = [null, null];
  const view = { clientWidth: 1, clientHeight: 1 };
  const layer = { dataset: new Proxy({}, { set: (on, key, value) => (say("set", [key, value]), Reflect.set(on, key, value)) }) };
  const acts = {
    async draw({ files, size, ratio, accent, kept, rec, how, set, canvases }) {
      Object.assign(page, { accent, kept });
      self.devicePixelRatio = ratio;
      [view.clientWidth, view.clientHeight] = size;
      importScripts(...files);
      Object.assign(screensaverScene, set);
      //: A machine without WebGL2 has the plain stage at once: a canvas asked for one kind of context has no other.
      screensaverScene.flat ||= !new OffscreenCanvas(1, 1).getContext("webgl2");
      const seen = (data) => new Promise((done) => {
        answer = done;
        say("seen", data);
      });
      scene = screensaverScene.behind(layer, rec, { ...how, view, canvases }, { seen, flat: (curve) => say("flat", curve) });
      await scene.ready;
      say("up");
    },
    curve: (curve) => answer?.(curve),
    alone: (on) => scene?.alone(on),
    lean: (to) => scene?.lean(to),
    wake(on) {
      page.hidden = !on;
      scene?.wake(on);
    },
    size(size) {
      [view.clientWidth, view.clientHeight] = size;
      scene?.resized();
    },
    held: () => self.screensaverHeld.forEach((hold) => hold()),
    //: The water drops to fewer frames when no hand has moved for a while (bg-art.js): it hears of one here.
    hand: () => self.dispatchEvent(new Event("pointermove")),
  };
  self.onmessage = async ({ data: { act, value } }) => {
    try {
      await acts[act](value);
    } catch (error) {
      if (act !== "draw") throw error;
      say("no", String(error));
    }
  };
})();
