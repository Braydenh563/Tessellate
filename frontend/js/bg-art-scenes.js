// bg-art-scenes.js: places from the screensaver as animated backgrounds (INBOX 1926, the owner: "can you make some of
// these animated backgrounds as well haha??"). A scene marked `behind` in screensaver-list.js is a style here under the
// same id and name. It is drawn by the screensaver's own code with nobody in it and no clock, at a lower size and rate and
// in slow time, unless Settings says otherwise (`ctx.how`). A battery saver is drawn on the page itself (bg-art-quiet.js).
// Which one is up may change by the hour or the day (`turn`). The words of the page come first: quiet text is a shade stronger with a scene behind it, and the
// picture is read as it is drawn and shown only as strongly as leaves that text its contrast. Classic script, wrapped;
// loads after bg-art.js, whose table it adds to.
(() => {
  const { BG_ART_BUILDERS } = window.BgArtKit;
  const READ_MS = 20000;
  const SETTLE_MS = 600;
  const [ACROSS, DOWN] = [64, 36];
  const [FINE_X, FINE_Y] = [96, 54]; // for a drawing of thin lines
  const PASS = 4.5;
  const DEEPER = 0.6;

  //: The hour chosen, or by the page: "look" is the usual, "now" this device's own clock.
  const hourOf = (chosen, dark) => ({ now: "auto", look: "" }[chosen] ?? chosen) || hourFor(dark);
  //: A page in the light theme has a scene by day, one in the dark theme by night, and at its edges with the real hour.
  function hourFor(dark, hour = new Date().getHours()) {
    if (dark) return hour >= 16 && hour < 20 ? "dusk" : "night";
    return hour >= 5 && hour < 9 ? "dawn" : "day";
  }

  const probe = document.createElement("canvas");
  [probe.width, probe.height] = [FINE_X, FINE_Y];
  const read = probe.getContext("2d", { willReadFrequently: true });
  //: **A read of the picture waits for everything the graphics card still has to draw**: 250ms of a page that answered
  //: nothing, every five seconds, on the owner's computer (their log, 2026-12-23; a brush dot stood still each time).
  //: So a later read takes a small copy on the card, large enough to stay there, and reads that once the card is done.
  const copy = document.createElement("canvas");
  [copy.width, copy.height] = [256, 144];
  const linear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const light = (r, g, b) => 0.2126 * linear(r / 255) + 0.7152 * linear(g / 255) + 0.0722 * linear(b / 255);
  //: The colours in a token: one, or every stop of a gradient (the page's own ground is one).
  function coloursOf(name) {
    const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return (value.match(/#[0-9a-f]{3,8}\b|\b(?:rgb|hsl|oklch|color)a?\([^()]*\)/gi) || [value || "#888"]).map((one) => {
      read.clearRect(0, 0, 1, 1);
      read.fillStyle = one;
      read.fillRect(0, 0, 1, 1);
      return [...read.getImageData(0, 0, 1, 1).data].slice(0, 3);
    });
  }

  //: How strongly a picture may show, 0 to 1: the most at which `text`, on any of `pages` with it between, still passes.
  function strength(pixels, pages, text, most) {
    const words = light(...text);
    const against = (lum) => (Math.max(words, lum) + 0.05) / (Math.min(words, lum) + 0.05);
    const passes = (a) => {
      for (let i = 0; i < pixels.length; i += 4) {
        const over = a * pixels[i + 3] / 255; // a drawing on the page lets it through between its lines
        if (over < 0.004) continue;
        for (const page of pages) if (against(light(...page.map((v, c) => v * (1 - over) + pixels[i + c] * over))) < PASS) return false;
      }
      return true;
    };
    let [low, high] = [0, most];
    if (passes(most)) return most;
    for (let i = 0; i < 7; i += 1) {
      const mid = (low + high) / 2;
      if (passes(mid)) low = mid;
      else high = mid;
    }
    return low;
  }

  //: The quiet text a shade nearer the full ink, while a scene is behind it; none given puts its own back.
  function quietText(colour) {
    const { style } = document.body;
    if (!colour) style.removeProperty("--muted");
    else if (style.getPropertyValue("--muted") !== colour) style.setProperty("--muted", colour);
  }

  //: `pictures` are canvases, each weighed by itself; the layer is as strong as the one that leaves the words least.
  function show(layer, pictures, [across, down] = [ACROSS, DOWN]) {
    const most = Number(getComputedStyle(document.documentElement).getPropertyValue("--bg-art-opacity")) || 0.45;
    const [[muted], [ink]] = [coloursOf("--muted"), coloursOf("--ink")];
    const words = muted.map((v, i) => Math.round(v + (ink[i] - v) * DEEPER));
    const pages = coloursOf("--page");
    const strong = pictures.map((one) => {
      read.clearRect(0, 0, across, down);
      read.drawImage(one, 0, 0, across, down);
      return strength(read.getImageData(0, 0, across, down).data, pages, words, most);
    });
    quietText(`rgb(${words.join(" ")})`);
    layer.style.opacity = Math.min(most, ...strong).toFixed(3);
    layer.dataset.read = "1";
  }

  //: Which style is up: the one chosen, or another each hour, each day or each time the app opens, from the ones ticked.
  //: Counted from the clock, so it is the same one after a reload, and each comes once before any comes again.
  const EVERY = { hour: 3600000, day: 86400000 };
  const opened = Math.floor(Math.random() * 1e6);
  function countNow(turn, now = new Date()) {
    return turn === "open" ? opened : Math.floor((now.getTime() - now.getTimezoneOffset() * 60000) / EVERY[turn]);
  }
  function turned(count, among) {
    const round = (n) => {
      const all = [...among];
      let seed = (n * 2654435761 + 97) >>> 0;
      for (let i = all.length - 1; i > 0; i -= 1) {
        seed = (Math.imul(seed ^ (seed >>> 15), 2246822507) + 0x9e3779b9) >>> 0;
        const k = seed % (i + 1);
        [all[i], all[k]] = [all[k], all[i]];
      }
      return all;
    };
    const [n, i] = [Math.floor(count / among.length), count % among.length];
    if (among.length < 3) return among[count % among.length];
    //: The first of a round is never the last of the one before, and moving it one along leaves the last where it was.
    const now = round(n);
    if (now[0] === round(n - 1).at(-1)) [now[0], now[1]] = [now[1], now[0]];
    return now[i];
  }
  const ticked = (all) => {
    const own = String(appearancePref("bg-mix") || "").split(" ").filter((id) => all.includes(id));
    return own.length ? own : [...all];
  };
  let nextTurn = 0;
  function turn(chosen, all, again) {
    clearTimeout(nextTurn);
    const how = appearancePref("bg-turn");
    if (!EVERY[how] && how !== "open") return chosen;
    if (EVERY[how]) {
      const now = new Date();
      nextTurn = setTimeout(again, EVERY[how] - ((now.getTime() - now.getTimezoneOffset() * 60000) % EVERY[how]) + 500);
    }
    return turned(countNow(how), ticked(all));
  }

  function mount(id, layer, ctx, quiet) {
    let scene = null;
    let [gone, awake] = [false, true];
    //: Read again now and then: the hour turns, a cloud goes by.
    const look = (first = false) => new Promise((done) => {
      const { kit } = scene;
      kit.read = () => {
        if (gone) return;
        if (first === true) show(layer, [kit.back.canvas]);
        else {
          copy.getContext("2d").drawImage(kit.back.canvas, 0, 0, copy.width, copy.height);
          setTimeout(() => gone || show(layer, [copy]), SETTLE_MS);
        }
        done();
      };
      if (kit.run.quiet) kit.once();
      else kit.run.later("strength", READ_MS, look);
    });
    layer.style.opacity = "0";
    const { hour, pace: moves = "calm", colours = "look", sky, year } = ctx.how || {};
    const rec = { scene: id, hour: hourOf(hour, ctx.dark), colours, moves, sky, year, who: "none", time: false };
    const ready = (async () => {
      await screensaverDo("fetch", id);
      if (gone) return;
      scene = screensaverScene(layer, rec, { quiet, behind: true, asked: ctx.requested });
      await scene.ready;
      if (gone) return;
      const first = look(true);
      if (!awake) scene.wake(false);
      await first;
    })();
    return {
      ready,
      wake(on) {
        if (on === awake) return;
        awake = on;
        if (layer.dataset.ready) scene.wake(on);
      },
      stop() {
        gone = true;
        scene?.stop();
        delete layer.dataset.read;
        if (!document.querySelector(".bg-art-layer[data-read]")) quietText("");
      },
    };
  }

  //: A battery saver behind the page: drawn at once, so there is nothing to wait for but its files.
  function mountQuiet(id, layer, ctx, still) {
    let [it, gone, awake] = [null, false, true];
    layer.style.opacity = "0";
    const ready = (async () => {
      await screensaverDo("fetch", id);
      if (gone) return;
      it = BgArtKit.quiet.mount(id, layer, ctx, still, (pictures) => show(layer, pictures, [FINE_X, FINE_Y]));
      if (!awake) it.wake(false);
    })();
    return {
      ready,
      wake(on) {
        if (on === awake) return;
        awake = on;
        it?.wake(on);
      },
      stop() {
        gone = true;
        it?.stop();
        delete layer.dataset.read;
        if (!document.querySelector(".bg-art-layer[data-read]")) quietText("");
      },
      get pace() { return it?.pace; },
    };
  }

  //: The card's small picture, by the light the style itself would have.
  const preview = async (id, target, o) => {
    await screensaverDo("fetch", id);
    if (BgArtKit.quiet.has(id)) return BgArtKit.quiet.preview(id, target, o);
    const { hour } = o.how || {};
    await screensaverScene.picture(target, id, { hour: ["now", "passing", "look", undefined].includes(hour) ? hourFor(o.dark, 12) : hour, sky: "fair" });
  };

  for (const { id, behind } of screensaverScenes.filter((one) => one.behind)) {
    BG_ART_COST[id] = behind;
    BG_ART_BUILDERS[id] = {
      dom: true,
      mount: (layer, ctx, quiet) => (BgArtKit.quiet.has(id) ? mountQuiet : mount)(id, layer, ctx, quiet),
      preview: (target, o) => preview(id, target, o),
    };
  }
  Object.assign(window.BgArtKit, { sceneStrength: strength, sceneHour: hourOf, turn, turned, ticked });
})();
