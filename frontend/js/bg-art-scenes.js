// bg-art-scenes.js: places from the screensaver as animated backgrounds (INBOX 1926, the owner: "can you make some of
// these animated backgrounds as well haha??"). A scene marked `behind` in screensaver-list.js is a style here under the
// same id and name. It is drawn by the screensaver's own code with nobody in it and no clock, at a lower size and rate and
// in slow time, unless Settings says otherwise (`ctx.how`). A battery saver is drawn on the page itself (bg-art-quiet.js).
// Which one is up may change by the hour or the day (`turn`). The words of the page come first: quiet text is a shade
// stronger with a scene behind it, and the picture is shown at the strength asked for with its bright end brought down
// (its dark end up, on a light page) as far as leaves that text its contrast (`limit`, `curve`). The curve is drawn by the
// scene's own card in its own size, or baked into a saver as it is painted: never a filter over the window. Classic script,
// wrapped; loads after bg-art.js, whose table it adds to.
(() => {
  const { BG_ART_BUILDERS } = window.BgArtKit;
  const PROBE = [96, 54];
  const PASS = 4.5;
  const DEEPER = 0.6;
  const ROUNDED = 0.2; // colour is kept in whole steps, and faint strokes blended over and over drift by it

  //: The hour chosen, or by the page: "look" is the usual, "now" this device's own clock.
  const hourOf = (chosen, dark) => ({ now: "auto", look: "" }[chosen] ?? chosen) || hourFor(dark);
  //: A page in the light theme has a scene by day, one in the dark theme by night, and at its edges with the real hour.
  function hourFor(dark, hour = new Date().getHours()) {
    if (dark) return hour >= 16 && hour < 20 ? "dusk" : "night";
    return hour >= 5 && hour < 9 ? "dawn" : "day";
  }

  const probe = document.createElement("canvas");
  [probe.width, probe.height] = PROBE;
  const read = probe.getContext("2d", { willReadFrequently: true });
  const linear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const light = (r, g, b) => 0.2126 * linear(r / 255) + 0.7152 * linear(g / 255) + 0.0722 * linear(b / 255);
  //: The colours in a token: one, or every stop of a gradient (the page's own ground is one).
  //: Kept while what sets them stands, as the accent is (`currentAccentHex`): read afresh in a change of background it
  //: settled the whole page a second time (165ms at 4x).
  const known = new Map();
  function coloursOf(name) {
    const worn = currentAccentHex.worn("--page");
    if (known.worn !== worn) known.clear();
    known.worn = worn;
    if (!known.has(name)) known.set(name, colours(name));
    return known.get(name);
  }
  function colours(name) {
    const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return (value.match(/#[0-9a-f]{3,8}\b|\b(?:rgb|hsl|oklch|color)a?\([^()]*\)/gi) || [value || "#888"]).map((one) => {
      read.clearRect(0, 0, 1, 1);
      read.fillStyle = one;
      read.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = read.getImageData(0, 0, 1, 1).data;
      return Object.assign([r, g, b], { a: a / 255 });
    });
  }
  //: **The page is not only `--page`**: two soft lights of the accent lie over it (00-tokens-shell.css, `html`), and the
  //: picture stands on those too. Read without them, quiet text by a light fell under 4.5 to 1 (L-ui-modernisation-7100).
  //: So every stop of the page counts as it is, and as it is at the middle of each light.
  function grounds() {
    const lights = ["--blob-a", "--blob-b"].flatMap((name) => coloursOf(name)).filter((one) => one.a > 0 && one.a < 1);
    return coloursOf("--page").flatMap((page) => [page, ...lights.map((one) => page.map((v, i) => v + (one[i] - v) * one.a))]);
  }

  //: **The bright end of a picture is brought down, never the whole picture** (the owner, 2026-12-23: "you can still barely
  //: see through clear glass"): one lamp in a room had a scene shown at a third of the Intensity asked for, and most nights
  //: were the page's own shade. This is the brightest grey (or, on a light page, the darkest) that `text` still passes over
  //: with any of `pages` behind it at `most`. No channel of the picture gets past it, so a cloud that goes by, or the next hour, cannot either.
  //: **The one rule, for every background**: may this colour stand behind `text`, over each of `pages`, at `most`?
  function passer(pages, text, most) {
    const words = light(...text);
    const against = (lum) => (Math.max(words, lum) + 0.05) / (Math.min(words, lum) + 0.05);
    const dark = pages.every((page) => light(...page) < words);
    const passes = (colour) => pages.every((page) => against(light(...page.map((v, i) => v * (1 - most) + colour[i] * most))) >= PASS + ROUNDED);
    return Object.assign(passes, { dark });
  }
  function limit(pages, text, most) {
    const passes = passer(pages, text, most);
    let [good, bad] = passes.dark ? [0, 256] : [255, -1];
    while (Math.abs(good - bad) > 1) {
      const mid = Math.round((good + bad) / 2);
      if (passes([mid, mid, mid])) good = mid;
      else bad = mid;
    }
    return { dark: passes.dark, grey: good };
  }
  //: A canvas, small, as bytes.
  function bytesOf(canvas) {
    read.clearRect(0, 0, ...PROBE);
    read.drawImage(canvas, 0, 0, ...PROBE);
    return read.getImageData(0, 0, ...PROBE).data;
  }
  //: How dark and how bright a picture mostly is, and whether it is a drawing the page shows through: from small copies
  //: of what it is made of, each dot counted by how much of it there is.
  function rangeOf(pictures) {
    const count = new Float64Array(256);
    let [ink, dots] = [0, 0];
    for (const data of pictures) {
      dots += data.length / 4;
      for (let i = 0; i < data.length; i += 4) {
        const much = data[i + 3] / 255;
        ink += much;
        count[Math.round(0.3 * data[i] + 0.59 * data[i + 1] + 0.11 * data[i + 2])] += much;
      }
    }
    const under = (share) => {
      let sum = 0;
      for (let v = 0; v < 256; v += 1) if ((sum += count[v]) > ink * share) return Math.round(v / 6) * 6; // so a small change is none
      return 255;
    };
    const drawing = ink < dots * 0.95;
    return { drawing, from: under(drawing ? 0.02 : 0.05), to: under(drawing ? 0.98 : 0.95) }; // the lit windows of a town are few
  }
  //: The curve: most of the picture is spread over what there is from the page's shade to the limit, and what is brighter
  //: closes up under it, still in order, so a lamp is not a flat disc. On a light page the same, counted down from white.
  const [STOPS, MOST_GAIN] = [32, 2.2];
  function curve({ dark, grey }, { drawing, from, to }, page) {
    const flip = (v) => (dark ? v : 255 - v);
    const [end, ground] = [Math.max(1, flip(grey)), flip(page)];
    const [low, high] = dark ? [from, to] : [255 - to, 255 - from];
    //: The dim end of a drawing stands off the page, and one of a single ink is at the bright end; that of a place is the
    //: page's shade or a little under it.
    const [least, best] = [drawing ? ground + (end - ground) * 0.22 : Math.min(low * MOST_GAIN, end * 0.14), end * (drawing ? 0.94 : 0.86)];
    const gain = Math.min(MOST_GAIN, (best - least) / Math.max(1, high - low));
    const start = drawing ? best - gain * (high - low) : least;
    const top = start + gain * (high - low);
    const bend = (v) => {
      if (v <= low) return drawing ? start : (start * v) / Math.max(1, low);
      if (v <= high) return start + gain * (v - low);
      return end - (end - top) * Math.exp((-gain * (v - high)) / Math.max(1, end - top));
    };
    return Array.from({ length: STOPS + 1 }, (_, i) => flip(bend(flip((i / STOPS) * 255))) / 255);
  }

  //: The quiet text a shade nearer the full ink, while there is a background behind it (`up`); without one, its own again.
  //: Settings has a ground of its own and keeps the theme's: the background's switch stands in it, and does not restyle it.
  //: A mix of the theme's own two, not a colour worked out from them: it follows a new theme in the theme's own style pass. As
  //: a colour it was a frame late, and writing it restyled the page a second time (L-general-6850).
  const DEEPER_TEXT = `color-mix(in srgb, var(--muted-theme), var(--ink) ${DEEPER * 100}%)`;
  function quietText(up) {
    for (const [el, shade] of [[document.body, up && DEEPER_TEXT], [$("settings-modal"), up && "var(--muted-theme)"]]) {
      if (!shade) el?.style.removeProperty("--muted");
      else if (el && el.style.getPropertyValue("--muted") !== shade) el.style.setProperty("--muted", shade);
    }
  }

  function deeper() {
    const [[muted], [ink]] = [coloursOf("--muted"), coloursOf("--ink")];
    const words = muted.map((v, i) => Math.round(v + (ink[i] - v) * DEEPER));
    quietText(true);
    return words;
  }
  window.BgArtKit.words = (up) => void (up ? deeper() : quietText(false));
  const strength = () => Number(getComputedStyle(document.documentElement).getPropertyValue("--bg-art-opacity")) || 0.45;
  //: A place, or a battery saver, in the light theme covers more of the page than the Intensity says (the sheet has the same
  //: sum: screensaver-lazy.css): the pale page through a picture is a mist over it, where the dark one is only dusk.
  const covers = () => (document.documentElement.dataset.mode === "dark" ? strength() : 1 - (1 - strength()) ** 2);
  //: The rule as it stands now, for a canvas style, which makes its own colours: each is held to it as it is made
  //: (`bgCapRgb`, bg-art.js). `to` is where one that breaks it is taken: black on a dark page, white on a light one.
  window.BgArtKit.holds = (canvases = 1) => {
    const passes = passer(grounds(), deeper(), 1 - (1 - strength()) ** canvases);
    return Object.assign(passes, { to: passes.dark ? 0 : 255 });
  };

  //: The layer at the strength asked for: only once what it shows has been through its curve.
  function reveal(layer) {
    layer.style.removeProperty("opacity"); // the sheet's own
    layer.dataset.read = "1";
  }
  //: The curve for what a layer shows (`pictures`, as bytes).
  function toneFor(pictures) {
    const most = covers();
    const [words, pages] = [deeper(), grounds()];
    return curve(limit(pages, words, most), rangeOf(pictures), pages[0][0] * 0.3 + pages[0][1] * 0.59 + pages[0][2] * 0.11);
  }
  //: The curve as a filter, for what is not drawn on the card: `url(...)`, in the layer it is for.
  const SVG = "http://www.w3.org/2000/svg";
  const THICKER = 0.6;
  let tones = 0;
  function filterOf(layer, stops, drawing) {
    const make = (name, given) => {
      const el = document.createElementNS(SVG, name);
      for (const [key, value] of Object.entries(given)) el.setAttribute(key, value);
      return el;
    };
    const id = `bg-tone-${(tones += 1)}`;
    const filter = make("filter", { id, x: 0, y: 0, width: 1, height: 1, "color-interpolation-filters": "sRGB" });
    const each = make("feComponentTransfer", {});
    each.append(...["R", "G", "B"].map((one) => make(`feFunc${one}`, { type: "table", tableValues: stops.map((v) => v.toFixed(4)).join(" ") })));
    if (drawing) each.append(make("feFuncA", { type: "gamma", exponent: THICKER })); // a hair of a line is seen
    filter.append(each);
    const box = make("svg", { width: 0, height: 0, "aria-hidden": "true" });
    box.append(filter);
    layer.querySelector(":scope > svg")?.remove();
    layer.append(box);
    return `url(#${id})`;
  }
  //: "View background" shows it as it is painted: no words are over it then.
  const watched = (fn) => {
    const heard = (event) => fn(Boolean(event.detail));
    window.addEventListener("background-watched", heard);
    return () => window.removeEventListener("background-watched", heard);
  };

  //: Which style is up: the one chosen, or another each quarter hour, hour, day or time the app opens, from the ones ticked.
  //: Counted from the clock, so it is the same one after a reload, and each comes once before any comes again.
  const EVERY = { quarter: 900000, hour: 3600000, day: 86400000 };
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
    //: "Next background" moves the count on by one, and it stays moved.
    return turned(countNow(how) + (Number(prefs.get("bg-skip", "0")) || 0), ticked(all));
  }

  //: **"Shuffle" is another one, now** (the owner, 2026-12-25: it was an on and off switch for the timer, so a press could
  //: land on the background already up, and the next press only stopped it). `how` is `next`, the timer's own value
  //: (`bg-turn`), or `switch`: the timer on, at the pace it last had, or off.
  const KEPT = ["bg-turn", "bg-style", "bgArt", "bg-skip"];
  const cardName = (id) => [...document.querySelectorAll("[data-bg-style]")].find((card) => card.dataset.bgStyle === id)?.querySelector(".theme-name")?.textContent;
  const nameOf = (id) => cardName(id) || screensaverScenes.find((one) => one.id === id)?.name || id.charAt(0).toUpperCase() + id.slice(1);
  function shuffle(how) {
    const was = KEPT.map((key) => prefs.get(key, null));
    const put = (values) => {
      //: Said once, here, with its own Undo; the settings' own notice stays out of it.
      Object.assign(settingsLook, { quiet: Date.now() + 1500, quietWords: "Background" });
      for (const [key, value] of values) (value === null ? prefs.remove(key) : prefs.set(key, value));
      applyAppearance();
      startBgArt();
      window.renderAppearance?.();
    };
    const say = (words) => {
      toast.over("background");
      toast(words, false, { about: "background", action: ["Undo", () => put(KEPT.map((key, i) => [key, was[i]]))] });
    };
    const [timer, showing] = [appearancePref("bg-turn"), bgArtOn() ? startBgArt.style : ""];
    if (how === "next") {
      const among = ticked(BG_ART_STYLES).filter((id) => id !== showing);
      if (!among.length) return void toast("Only one background is ticked in Settings, Appearance. Tick more to shuffle.");
      let [skip, on] = [Number(was[3]) || 0, among[Math.floor(Math.random() * among.length)]];
      if (timer !== "never") {
        do on = turned(countNow(timer) + (skip += 1), ticked(BG_ART_STYLES)); while (on === showing);
        put([["bgArt", "on"], ["bg-skip", String(skip)]]);
      } else put([["bgArt", "on"], ["bg-style", on]]);
      return void say(`Background: ${nameOf(on)}.`);
    }
    const next = how === "switch" ? (timer === "never" || !showing ? "on" : "never") : how;
    //: Off, the one showing is the one kept, not the one picked before the shuffle began.
    if (next === "never") {
      if (timer !== "never") prefs.set("bg-turn-last", timer);
      put([["bg-turn", "never"], ["bg-style", showing || was[1]]]);
      return void say("The background stays as it is now.");
    }
    const pace = next !== "on" ? next : timer !== "never" ? timer : prefs.get("bg-turn-last", "hour");
    put([["bgArt", "on"], ["bg-turn", pace]]);
    say(`The background changes ${{ quarter: "every 15 minutes", hour: "every hour", day: "every day", open: "each time the app opens" }[pace]} now.`);
  }

  //: **A place is drawn in a thread of its own** where the browser can hand a canvas to one (screensaver-worker.js): on the
  //: page it was up to 476 ms at once while it was built, and 904 ms of every second while it moved, without a graphics card
  //: (L-general-5704, 5705). Else on the page, as it was. Both are the same handle; `ready` says false where it came to nothing.
  const HANDS = ["pointermove", "pointerdown", "wheel", "touchstart"];
  const HAND_MS = 10000; // the water slows when no hand has moved for 30 s: that one has is said this often
  async function apart(layer, rec, how, { seen, flat }) {
    if (!window.Worker || !HTMLCanvasElement.prototype.transferControlToOffscreen) return null;
    const files = await screensaverDo("files", rec.scene);
    const view = Object.assign(document.createElement("div"), { className: "screensaver-view", ariaHidden: "true" });
    const canvases = [Object.assign(document.createElement("canvas"), { className: "screensaver-back" })];
    view.append(...canvases);
    layer.prepend(view);
    layer.dataset.kind = rec.scene;
    const url = "/js/screensaver-worker.js";
    const worker = new Worker(url + lazyAssetStamp(url));
    const say = (act, value, given) => worker.postMessage({ act, value }, given);
    let done;
    const ready = new Promise((go) => { done = go; });
    //: The box's own size, after a layout and only when it changed: the window's event came twice for one resize, and once
    //: before there was a box, which had the picture drawn at 1 by 1.
    //: The first is the window's, which the layer covers: read off the box just made, it laid the page out in the press.
    const size = [innerWidth, innerHeight];
    let drawn = String(size);
    const sized = {
      read: ([entry]) => [Math.round(entry.contentRect.width), Math.round(entry.contentRect.height)],
      write(box) {
        if (!box[0] || String(box) === drawn) return;
        drawn = String(box);
        say("size", box);
      },
    };
    observeSize(view, sized);
    const hold = () => say("held");
    let told = 0;
    const hand = ({ timeStamp }) => {
      if (timeStamp - told < HAND_MS) return;
      told = timeStamp;
      say("hand");
    };
    const stop = () => {
      worker.terminate();
      observeSize.stop(view, sized);
      window.screensaverHeld?.delete(hold);
      HANDS.forEach((type) => window.removeEventListener(type, hand, true));
      done(true);
    };
    const heard = {
      set: ([key, value]) => { layer.dataset[key] = value; },
      seen: async (data) => say("curve", await seen(data)),
      flat,
      up: () => done(true),
      no() {
        done(false);
        stop();
        view.remove();
      },
    };
    worker.onmessage = ({ data }) => heard[data.act](data.value);
    //: Once it is up, a fault leaves the picture standing, as it does on the page.
    worker.onerror = () => layer.dataset.read || heard.no();
    const look = getComputedStyle(document.documentElement);
    const accent = rec.colours === "theme" ? look.getPropertyValue("--accent").trim() : "";
    const { flat: plain = false, seed = 0, hold: skies = null } = window.screensaverScene || {};
    const given = canvases.map((canvas) => canvas.transferControlToOffscreen());
    const kept = { "screensaver-sky": prefs.json("screensaver-sky", {}) };
    say("draw", { files, size, ratio: window.devicePixelRatio, accent, kept, rec, how, set: { flat: plain, seed, hold: skies }, canvases: given }, given);
    window.screensaverHeld?.add(hold);
    HANDS.forEach((type) => window.addEventListener(type, hand, { capture: true, passive: true }));
    return { ready, stop, alone: (on) => say("alone", on), lean: (to) => say("lean", to), wake: (on) => say("wake", on) };
  }
  async function here(layer, rec, how, hooks) {
    await screensaverDo("fetch", rec.scene);
    return screensaverScene.behind(layer, rec, how, hooks);
  }

  function mount(id, layer, ctx, quiet) {
    let [scene, gone, awake, alone] = [null, false, true, false];
    const deaf = watched((on) => {
      alone = on;
      scene?.alone(on);
    });
    const hooks = {
      seen: (data) => (gone ? null : toneFor([data])),
      flat: (stops) => { layer.style.filter = stops ? filterOf(layer, stops) : "none"; },
    };
    //: Where the mouse is, a dozen times a second at most: the scene eases to it by itself (`leaned`, screensaver.js).
    const { parallax } = BgArtKit;
    let [told, leaned] = [0, 0];
    const aim = (event) => {
      if (event.timeStamp - told < 80 || !awake || !scene) return;
      told = event.timeStamp;
      parallax.aim(event);
      if (Math.abs(parallax.toX - leaned) > 0.01 || (!parallax.toX && leaned)) scene.lean((leaned = parallax.toX));
    };
    const level = () => { if (leaned) scene?.lean((leaned = 0)); };
    if (!quiet) window.addEventListener("pointermove", aim, { capture: true, passive: true });
    if (!quiet) parallax.told = level;
    layer.style.opacity = "0";
    const { hour, pace: moves = "calm", colours = "look", sky, year } = ctx.how || {};
    const rec = { scene: id, hour: hourOf(hour, ctx.dark), colours, moves, sky, year, who: "none", time: false };
    //: True when it is up, or no longer wanted.
    const up = async (draw) => {
      const made = await draw(layer, rec, { quiet, asked: ctx.requested, alone }, hooks);
      if (gone) made?.stop();
      if (gone || !made) return gone;
      scene = made;
      if ((await made.ready) === false) return false;
      if (!gone) reveal(layer);
      return true;
    };
    const ready = (async () => {
      if (!(await up(apart))) await up(here);
      if (!awake && !gone) scene.wake(false);
    })();
    return {
      ready,
      wake(on) {
        if (on === awake) return;
        awake = on;
        if (layer.dataset.read) scene?.wake(on);
      },
      stop() {
        gone = true;
        deaf();
        window.removeEventListener("pointermove", aim, true);
        if (parallax.told === level) parallax.told = null;
        scene?.stop();
        delete layer.dataset.read;
        if (!document.querySelector(".bg-art-layer[data-read]")) quietText(false);
      },
    };
  }

  //: A battery saver behind the page: drawn at once, so there is nothing to wait for but its files.
  function mountQuiet(id, layer, ctx, still) {
    let [it, gone, awake, alone] = [null, false, true, false];
    //: What it has just painted, put through the curve once, there and then: nothing is left to do when it is shown.
    const tone = (canvases) => {
      const stops = toneFor(canvases.map(bytesOf));
      reveal(layer); // painted through it below, before the next frame
      if (alone) return "none";
      const filter = filterOf(layer, stops, true);
      for (const el of canvases) {
        const on = el.getContext("2d");
        on.save();
        on.setTransform(1, 0, 0, 1, 0, 0);
        on.globalCompositeOperation = "copy";
        on.filter = filter;
        on.drawImage(el, 0, 0);
        on.restore();
      }
      return filter;
    };
    const deaf = watched((on) => {
      alone = on;
      it?.retone();
    });
    layer.style.opacity = "0";
    const ready = (async () => {
      await screensaverDo("fetch", id);
      if (gone) return;
      it = BgArtKit.quiet.mount(id, layer, ctx, still, tone);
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
        deaf();
        it?.stop();
        delete layer.dataset.read;
        if (!document.querySelector(".bg-art-layer[data-read]")) quietText(false);
      },
      get pace() { return it?.pace; },
    };
  }

  //: The card's small picture, by the light the style itself would have.
  const preview = async (id, target, o) => {
    const chosen = (o.how || {}).hour;
    const hour = ["now", "passing", "look", undefined].includes(chosen) ? hourFor(o.dark, 12) : chosen;
    if (!BgArtKit.quiet.has(id) && (await screensaverDo("card", { canvas: target, id, hour }))) return;
    await screensaverDo("fetch", id);
    if (BgArtKit.quiet.has(id)) return BgArtKit.quiet.preview(id, target, o);
    await screensaverScene.picture(target, id, { hour, sky: "fair" });
  };

  for (const { id, behind } of screensaverScenes.filter((one) => one.behind)) {
    BG_ART_COST[id] = behind;
    BG_ART_BUILDERS[id] = {
      dom: true,
      mount: (layer, ctx, quiet) => (BgArtKit.quiet.has(id) ? mountQuiet : mount)(id, layer, ctx, quiet),
      preview: (target, o) => preview(id, target, o),
    };
  }
  Object.assign(window.BgArtKit, { sceneLimit: limit, scenePasser: passer, sceneHour: hourOf, turn, turned, ticked, shuffle });
})();
