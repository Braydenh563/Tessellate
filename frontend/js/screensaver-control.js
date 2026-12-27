// screensaver-control.js: the screensaver's one record and its one way in, `screensaverDo` (L-general-3386; the owner,
// 2026-12-22: "more ways to be able to toggle and modify and manage it"). The shortcut, the palette, Find anything, the
// App menu, the lock screen, Settings, a sentence in the chat and the AI's own tool all call it. Lazy: fetched when the
// lock screen has stood a while, at the first start by hand, or soon after the app opens when something was chosen.
//
// The record is one object under the key `screensaver` on this device; only what differs from `USUAL` is kept, so the
// usual settings keep no key. The scenes themselves are screensaver.js.
(() => {
  const KEY = "screensaver";
  const SKY = "screensaver-sky";
  const NOW = "screensaver-now";
  const USUAL = { on: true, scene: "home", wait: 3, where: "lock", lock: false, time: true, logo: true, dim: 10, hour: "auto", who: "current", colours: "look", moves: "usual", sky: "any", year: "now", face: "any", size: "usual", saver: true, saverScene: "clock", shuffle: false, each: 5, mix: "" };
  const scenes = () => window.screensaverScenes;
  const CHOICES = {
    scene: scenes().map((scene) => scene.id),
    saverScene: scenes().filter((scene) => scene.group === "saver").map((scene) => scene.id),
    where: ["lock", "open"],
    hour: ["auto", "passing", "dawn", "day", "dusk", "night"],
    who: ["current", "atlas", "me", "none"],
    colours: ["look", "theme", "night"],
    moves: ["calm", "usual", "lively"],
    sky: ["any", "clear", "grey", "wet", "mist", "windy"],
    year: ["now", "spring", "summer", "autumn", "winter"],
    face: ["any", "hands", "dots", "words", "leaves", "day"],
    size: ["small", "usual", "large"],
  };
  //: Minutes: the wait before it starts (never 0), until it dims (0 is never), and between two scenes of the shuffle (0 is
  //: only at each start; usually 5, so one change is seen before it dims at 10).
  const MINUTES = { wait: [1, 60], dim: [0, 60], each: [0, 120] };

  const byId = (id) => document.getElementById(id);
  const lockMode = () => {
    const lock = byId("lock-overlay");
    return !lock || lock.classList.contains("hidden") ? "" : lock.dataset.mode;
  };
  const locked = () => lockMode() === "unlock";
  //: Lock is offered once a password exists, which is what shows the bar's own button.
  const canLock = () => byId("lock-btn")?.classList.contains("hidden") === false;

  function fits(key, value) {
    if (MINUTES[key]) return Number.isInteger(value) && value >= MINUTES[key][0] && value <= MINUTES[key][1];
    return CHOICES[key] ? CHOICES[key].includes(value) : typeof value === typeof USUAL[key];
  }
  const sound = (patch) => Object.fromEntries(Object.entries(patch || {}).filter(([key, value]) => key in USUAL && fits(key, value)));

  //: What is chosen, whole. "off" and "still" are how the one row there was before this kept its choice.
  function record() {
    const plain = { off: { on: false }, still: { scene: "still" } }[prefs.get(KEY, "")];
    return { ...USUAL, ...sound(plain || prefs.json(KEY, {})) };
  }

  function keep(next) {
    const own = Object.fromEntries(Object.entries(next).filter(([key, value]) => value !== USUAL[key]));
    if (Object.keys(own).length) prefs.set(KEY, JSON.stringify(own));
    else prefs.remove(KEY);
    if (!hasSky(next)) prefs.remove(SKY);
    arm();
    document.dispatchEvent(new CustomEvent("screensaver-changed"));
  }
  function change(patch) {
    const was = record();
    const now = { ...was, ...sound(patch) };
    keep(now);
    return { was, now };
  }

  // --- when it starts by itself ------------------------------------------------
  let last = Date.now();
  let timer = 0;
  let listening = false;
  let shown = null;
  const noted = () => { last = Date.now(); };
  const HANDS = ["keydown", "pointerdown", "pointermove", "wheel", "touchstart"];
  function listen(on) {
    if (on === listening) return;
    listening = on;
    for (const type of HANDS) document[on ? "addEventListener" : "removeEventListener"](type, noted, { capture: true, passive: true });
  }
  //: Asked again when the wait is over: the lock may have come or gone meanwhile, so nothing has to watch it.
  const mayStart = (rec) => rec.on && !shown && (locked() || (rec.where === "open" && !lockMode()));
  function arm(since = 0) {
    clearTimeout(timer);
    timer = 0;
    if (since) last = Date.now() - since;
    const rec = record();
    const waits = mayStart(rec);
    listen(waits);
    skyKeep(rec);
    if (!waits) return;
    timer = setTimeout(due, Math.max(1000, rec.wait * 60000 - (Date.now() - last)));
  }
  async function due() {
    timer = 0;
    const rec = record();
    if (mayStart(rec) && Date.now() - last >= rec.wait * 60000 - 50) {
      if (!(await busy())) return void start(false);
      noted(); //: the wait counts again from when what was going on is over
    }
    arm();
  }

  // --- what it never covers ----------------------------------------------------
  const seen = (sel) => [...document.querySelectorAll(sel)].some((el) => el.getClientRects().length > 0);
  const recording = () => recordingLive() || window.toggleLiveCaptions?.on?.() === true || window.toggleDictation?.on?.() === true;
  const presenting = () => seen(".wb-presenting");
  const playing = () => [...document.querySelectorAll("audio, video")].some((clip) => !clip.paused && !clip.ended) || window.speechSynthesis?.speaking === true || window.speakNatural?.playing?.() === true;
  const timing = () => window.utilityOps?.timing?.() === true || window.renderFocusTimerWidget?.running?.() === true || seen("#wb-timer-bar:not(.hidden)");
  const asking = () => Boolean(activeOverlay()) || seen("dialog[open]:not([data-panel-min]), .modal-overlay:not(.hidden):not([data-panel-min])");
  function writing() {
    const at = document.activeElement;
    const open = at?.matches?.("textarea, input:not([type]), input[type=text]") && at.id !== "doc-editor" && at.value !== at.defaultValue;
    return hasUnsavedWork() || chatMidStream() || open || seen(".row-editor.is-dirty");
  }
  //: A box with words in it on the page being looked at; a search is not writing.
  const typed = (el) => el.getClientRects().length > 0 && !/search|query|find/.test(el.id);
  //: Why it may not start by itself now, "" when it may. The lock screen has only its own window to ask about.
  async function busy() {
    if (document.hidden) return "hidden";
    if (locked()) return "";
    const why = Object.entries({ writing, recording, presenting, playing, timing, asking }).find(([, now]) => now());
    if (why) return why[0];
    return (await typedWords("typed")).some(typed) ? "writing" : "";
  }

  // --- which scene -----------------------------------------------------------------
  //: The files a scene is drawn by: the shared ones, the companion's, and its own.
  async function fetchScene(id) {
    const { files: own, from } = scenes().find((scene) => scene.id === id);
    //: It stands on the graph's own shapes, with none of the graph's drawing.
    LAZY_MODULES["screensaver-galaxy"] ??= ["/js/graph-3d-shape.js", "/js/screensaver-galaxy.js"];
    for (const name of own) LAZY_MODULES[`screensaver-${name}`] ??= [`/js/screensaver-${name}.js`];
    await Promise.all([ensureModule("companionMenu"), ensureModule("screensaverDraw"), from && ensureModule(from)]);
    for (const name of own) await ensureModule(`screensaver-${name}`); // one may read the one before it
    await window.screensaverPlaces?.[id]?.files?.(); // the pictures it reads, for one that has any
  }
  //: The same as addresses, for a scene drawn in a thread of its own (screensaver-worker.js): nobody is in it, and of the
  //: bundle one stands on it needs the one file its background is in (`builder` in the list).
  function filesOf(id) {
    const { files: own, builder } = scenes().find((scene) => scene.id === id);
    const shared = LAZY_MODULES.screensaverDraw.filter((file) => !file.endsWith("-companion.js"));
    const more = [...(builder ? ["bg-art", builder] : []), ...own.map((name) => `screensaver-${name}`)].map((name) => `/js/${name}.js`);
    return [...shared, ...more].map((file) => file + lazyAssetStamp(file));
  }
  //: While Settings is scrolled every scene holds its picture (screensaver.js): each adds what holds it.
  const held = (window.screensaverHeld = new Set());
  document.addEventListener("scroll", ({ target }) => {
    if (held.size && target.closest?.("#settings-modal, #appearance-panel")) held.forEach((hold) => hold());
  }, { capture: true, passive: true });
  //: The ones ticked for the shuffle; all but the battery savers until some are.
  const ticked = (rec) => {
    const own = rec.mix.split(" ").filter((id) => CHOICES.scene.includes(id));
    return own.length ? own : scenes().filter((scene) => scene.group !== "saver").map((scene) => scene.id);
  };
  //: "" where the browser does not say (Firefox, Safari), or how the device is powered.
  const battery = async () => {
    const at = await navigator.getBattery?.().catch(() => null);
    return at ? (at.charging ? "plugged" : "battery") : "";
  };
  //: The scene to show now: a battery saver on battery, else the next of the shuffle (never the one shown last), else the one chosen.
  let shuffled = "";
  async function sceneNow(rec) {
    const kind = (id) => scenes().find((scene) => scene.id === id).group;
    if (rec.saver && (await battery()) === "battery") return (shuffled = kind(rec.scene) === "saver" ? rec.scene : rec.saverScene);
    if (!rec.shuffle) return rec.scene;
    const all = ticked(rec);
    const open = all.filter((id) => id !== shuffled);
    return (shuffled = open[Math.floor(Math.random() * open.length)] || all[0]);
  }

  // --- starting and ending -----------------------------------------------------
  let opening = false;
  const refusal = () => (recording() ? "Not while something is being recorded." : presenting() ? "Not while you are presenting." : "");
  //: Locks first, when that is chosen: the lock starts the page afresh, and the lock screen then starts the scene at once.
  //: Nothing starts between the two: the lock screen asks at once, and the scene it got went with the page a moment later,
  //: its mark used up (the owner, 2026-12-24: "it just skips the screensaver"). Still here in 3 s: no reload is coming.
  let locking = false;
  async function lockFirst(scene) {
    locking = true;
    sessionStorage.setItem(NOW, scene || "1");
    await lockNow();
    setTimeout(() => { locking = false; screensaverDo("arm", 0); }, 3000);
    return true;
  }
  //: `scene`: a start that names one shows that one, and changes no choice.
  async function start(byHand = true, scene = "") {
    if (shown || opening || (lockMode() && !locked())) return Boolean(shown);
    const no = byHand && !locked() ? refusal() : "";
    if (no) return void toast(`The screensaver didn't start. ${no}`);
    const rec = record();
    if (rec.lock && canLock() && !lockMode()) return lockFirst(scene);
    opening = true;
    const from = last;
    const named = CHOICES.scene.includes(scene);
    //: The first time its files take a moment, and a press that shows nothing looks unheard (the owner, 2026-12-24).
    let said = null;
    const slow = byHand ? setTimeout(() => { said = toastProgress("Getting the screensaver ready…"); }, 300) : 0;
    try {
      rec.scene = named ? scene : await sceneNow(rec);
      await Promise.race([skyKeep(rec), new Promise((go) => setTimeout(go, 1500))]);
      await fetchScene(rec.scene);
    } finally {
      opening = false;
      clearTimeout(slow);
      said?.drop();
    }
    //: Somebody came back, or the lock went, while the scene's files were on their way.
    if ((!byHand && last !== from) || (lockMode() && !locked())) return void arm();
    show(rec, named);
    return true;
  }

  const tell = (on) => document.dispatchEvent(new CustomEvent("screensaver-shown", { detail: on }));
  //: One layer over the window and what ends it; `scene` puts something in it, and hands back `rest`, `wake` and `stop`.
  function raise(name, scene, view = false) {
    drop(); // the last one, if its own things are still waiting for their frame
    clearTimeout(timer);
    listen(false);
    const layer = document.createElement("div");
    layer.className = "screensaver";
    layer.tabIndex = -1;
    for (const [key, value] of [["role", "dialog"], ["aria-modal", String(!view)], ["aria-label", name]]) layer.setAttribute(key, value);
    const hint = document.createElement("p");
    hint.className = "screensaver-hint muted";
    hint.setAttribute("role", "status");
    layer.append(hint);
    const lock = locked() ? byId("lock-overlay") : null;
    const focus = document.activeElement;
    document.body.appendChild(layer);
    tell(true);
    //: Above an open dialog too: the browser's own top layer, where the page's stacking order does not reach.
    if (layer.showPopover) {
      layer.popover = "manual";
      layer.showPopover();
    }
    lock?.setAttribute("inert", "");
    layer.focus({ preventScroll: true });
    shown = { layer, lock, focus, view, at: Date.now(), scene: scene(layer) };
    //: Written once the line is on the page, so a screen reader hears it.
    afterFrames(() => { hint.textContent = `${matchMedia("(pointer: coarse)").matches ? "Touch" : "Press any key"} to go back`; });
    stir();
    letGo(); //: what was left of the press that ended the last one, or its timer would take these away
    for (const type of TAKEN) window.addEventListener(type, onInput, { capture: true, passive: false });
  }
  //: The words on it, the button and the pointer go when nothing has happened for a while.
  function stir() {
    clearTimeout(shown.quiet);
    shown.layer.classList.remove("is-quiet");
    shown.quiet = setTimeout(() => shown?.layer.classList.add("is-quiet"), 8000);
  }
  //: A ring and the scene's name while it is on its way, unseen for the first half second (screensaver-lazy.css).
  function loading(layer, id) {
    const line = document.createElement("p");
    line.className = "screensaver-loading";
    setLabel(line, `ph:spin Loading ${scenes().find((one) => one.id === id).name}…`);
    layer.append(line);
  }
  function show(rec, named) {
    raise("Screensaver", (layer) => {
      loading(layer, rec.scene);
      return screensaverScene(layer, rec);
    });
    if (rec.dim) shown.dim = setTimeout(rest, rec.dim * 60000);
    if (rec.shuffle && rec.each && !named) later(rec);
  }

  // --- another scene while it runs ----------------------------------------------
  const later = (rec, minutes = rec.each) => { shown.next = setTimeout(turn, minutes * 60000, rec); };
  //: Through dark: the one that is up goes out, everything it had is let go, and the next comes up. A window nobody
  //: sees keeps the one it has.
  async function turn(rec) {
    const mine = shown;
    const { layer } = mine;
    const up = () => shown === mine && !layer.classList.contains("is-dim");
    if (document.hidden) return later(rec, 1);
    const scene = await sceneNow(rec);
    const has = await fetchScene(scene).then(() => true, () => false); // the app is not there: again after the next wait
    if (!up()) return;
    if (has && scene !== rec.scene) {
      layer.dataset.turned = "1"; // slower than it first came up
      layer.classList.add("is-changing");
      const old = layer.querySelector(":scope > .screensaver-view");
      await new Promise((go) => setTimeout(go, parseFloat(getComputedStyle(old).transitionDuration) * 1000));
      if (up()) {
        mine.scene.stop();
        old.remove();
        delete layer.dataset.ready;
        rec.scene = scene;
        mine.scene = screensaverScene(layer, rec);
      }
      layer.classList.remove("is-changing");
      if (!up()) return;
    }
    later(rec);
  }

  // --- the background by itself --------------------------------------------------
  //: The bottom bar stays, and works (the owner, 2026-12-23: "hide all the ui except the bottom bar and have a button to exit").
  const BAR = "#status-bar";
  const BESIDES = `body > :not(.bg-art-canvas, .screensaver, ${BAR}, script, style, link, template)`;
  //: Every bar, card and window unseen and inert in its own place, so all of it is as it was when they come back. A
  //: notice that comes meanwhile is held, as one that is pointed at is (`toastHold`), and has its whole time after.
  function alone(layer) {
    const root = document.documentElement;
    const exit = document.createElement("button");
    exit.type = "button";
    exit.className = "screensaver-exit";
    exit.title = "Bring the app back";
    setLabel(exit, "ph:x Exit"); // it needs no hand of its own: any press on the layer ends it
    layer.append(exit);
    layer.style.bottom = `${byId("status-bar").offsetHeight}px`; // clear of the bar, so that a press there is the bar's
    const away = [...document.querySelectorAll(BESIDES)].filter((el) => !el.inert);
    //: They are in a box of their own, or in the window that is open (`toastHost`).
    //: Asked of `toastHold` itself: this view takes the pointer's own events, and no hand is at a place to look under.
    const hold = (on) => { for (const note of document.querySelectorAll(".toast")) toastHold({ target: note, pointerType: "touch" }, on); };
    //: Each at full strength, by its own element: the page's strength is what the words were read against, and stays.
    const strong = new Map();
    //: Said again when another background comes up: it rests when nobody touches the app (bg-art.js), and here somebody looks.
    const watched = (detail) => window.dispatchEvent(new CustomEvent("background-watched", { detail }));
    const raiseArt = () => {
      for (const art of document.querySelectorAll("body > .bg-art-canvas")) {
        if (strong.has(art)) continue;
        art.style.setProperty("--bg-art-opacity", "1");
        strong.set(art, art.matches(".bg-art-layer") ? art.animate([{ opacity: 1 }, { opacity: 1 }], { duration: 1, fill: "forwards" }) : null);
        watched(true);
      }
    };
    const watch = new MutationObserver(() => {
      hold(true);
      raiseArt();
    });
    for (const el of away) el.inert = true;
    root.classList.add("is-bg-alone");
    hold(true);
    raiseArt();
    watch.observe(document.body, { childList: true, subtree: true });
    return {
      rest() {},
      wake() {},
      stop() {
        watch.disconnect();
        watched(false);
        for (const [art, held] of strong) {
          held?.cancel();
          art.style.removeProperty("--bg-art-opacity");
        }
        root.classList.remove("is-bg-alone");
        for (const el of away) el.inert = false;
        hold(false);
      },
    };
  }
  //: A page with a colour chosen, or a picture from the person's own CSS, is a background too; the look's soft shades alone are not.
  const pageOwn = () => Boolean(prefs.get("page-bg", null)) || [document.documentElement, document.body].some((el) => getComputedStyle(el).backgroundImage.includes("url("));
  async function view() {
    if (shown || lockMode()) return Boolean(shown);
    if (bgArtOn() || pageOwn()) {
      raise("Background", alone, true);
      return true;
    }
    const turnOn = async () => {
      prefs.set("bgArt", "on"); // as Settings' own switch does, which is not fetched yet
      applyAppearance();
      window.renderAppearance?.();
      await view();
    };
    toast("The animated background is off.", false, { exempt: true, action: ["Turn it on", turnOn] });
    return false;
  }

  //: Dimmed, nothing moves any more: it may be left on all night.
  function rest() {
    clearTimeout(shown.next);
    shown.layer.classList.add("is-dim");
    shown.scene.rest();
  }

  //: Out of sight in the press's own frame; what letting a scene go costs (its timers, the card's contexts, its nodes,
  //: whatever redraws behind it) comes after that frame. On a slow computer all of it was in the press (the owner's log,
  //: 2026-12-23: 96 to 535 ms, once 2272). A new one asked for meanwhile drops the old first.
  let leaving = null;
  function drop() {
    const go = leaving;
    leaving = null;
    go?.();
  }
  function end() {
    if (!shown) return;
    const { layer, lock, focus, scene, quiet, dim, next, view: looking } = shown;
    shown = null;
    clearTimeout(quiet);
    clearTimeout(dim);
    clearTimeout(next);
    scene.wake(false); // no frame and no timer of it runs again
    //: Opacity alone, which the compositor does: `inert` or `pointer-events` would restyle every node of the scene in the press.
    Object.assign(layer.style, { animation: "none", transition: "none", opacity: "0" });
    const gone = () => {
      scene.stop(); // first: the page is let go here, and nothing under `inert` takes the focus back
      //: A lock that came down under the scene (idle too long) has its own field.
      const before = focus?.isConnected && focus !== document.body && (!locked() || byId("lock-overlay").contains(focus)) ? focus : null;
      const back = before || (locked() ? byId("lock-password") : null);
      if (back && document.activeElement !== back) back.focus({ preventScroll: true });
      layer.remove();
      //: The press that ended it is swallowed, so a figure that had dozed off in it was never woken: its wakers, run now that
      //: it is out of the page, let it go. Kept, each start left a figure's thousand nodes behind (L-general-7502).
      globalThis.atlasTailCalm?.rest.stir?.();
      tell(false);
    };
    if (looking) gone(); // the background is the app itself, which is wanted back in this frame
    else {
      leaving = gone;
      afterFrames(() => setTimeout(drop), 1);
      setTimeout(drop, 300); // a window nobody sees draws no frame
    }
    if (!hasSky(record())) prefs.remove(SKY); // started by name, not chosen: its shape is not kept
    lock?.removeAttribute("inert");
    noted();
    arm();
  }

  // --- any key, press or touch ends it, and does nothing else ------------------
  //: Taken at the window before anything under the scene hears of it. A press ends it when it is let go, so its click
  //: has nothing to land on; what is left of the press or the held key (`after`) goes the same way.
  const TAKEN = ["keydown", "keypress", "keyup", "beforeinput", "pointerdown", "pointermove", "pointerup", "pointercancel", "mousedown", "mouseup", "click", "auxclick", "dblclick", "contextmenu", "wheel", "touchstart", "touchmove", "touchend"];
  const STILL_MS = 1500; // the hand that started it is still on the mouse
  const NUDGE_PX = 12;
  let after = null;
  const letGo = () => {
    clearTimeout(after?.timer);
    after = null;
    for (const type of TAKEN) window.removeEventListener(type, onInput, { capture: true });
  };
  function finish(left) {
    end();
    after = { ...left, at: Date.now() };
    letGoSoon();
  }
  //: A held key goes on until it is let go; a spinning wheel has a second at most.
  function letGoSoon() {
    clearTimeout(after.timer);
    after.timer = setTimeout(letGo, after.key ? 1500 : Math.min(400, Math.max(0, 1200 - (Date.now() - after.at))));
  }
  //: Whether this event still belongs to the press or key that ended it.
  function leftOver(event) {
    //: A chord ends it by its first key (Alt); the rest of the chord is the same press, or the start's own keys would start it again.
    if (event.type.startsWith("key") || event.type === "beforeinput") return Boolean(after.key) && (event.repeat || event.type !== "keydown" || (/^(Alt|Shift|Control|Meta)$/.test(after.key) && event.getModifierState(after.key)));
    return !after.key && event.type !== "pointerdown";
  }
  function moved(event) {
    if (shown.view) return void stir(); // a look at the background is not ended by the hand that points at it
    if (shown.pressed) return;
    if (Date.now() - shown.at < STILL_MS || !shown.from) shown.from = [event.clientX, event.clientY];
    else if (Math.hypot(event.clientX - shown.from[0], event.clientY - shown.from[1]) >= NUDGE_PX) finish({});
  }
  //: What each event does while the scene is up; the ones not named are only taken.
  const ENDS = {
    keydown: (event) => event.repeat || finish({ key: event.key }),
    pointerdown: () => { shown.pressed = true; },
    pointerup: () => shown.pressed && finish({}),
    pointercancel: () => shown.pressed && finish({}),
    click: () => Date.now() - shown.at > 300 && finish({}), // pressed by an assistive tool: no pointer before it
    wheel: () => shown.view || finish({}),
    pointermove: moved,
  };
  //: What a look at the background leaves alone: Tab, a Shift or a Ctrl by itself, and the bottom bar's own presses. What
  //: a button there opens belongs to the app, so its click brings that back first.
  function leaves(event) {
    if (!shown?.view) return false;
    const inBar = Boolean(event.target.closest?.(BAR));
    if (event.type.startsWith("key") ? !/^(Tab|Shift|Control|Alt|Meta)$/.test(event.key) && !(inBar && /^(Enter| )$/.test(event.key)) : !inBar) return false;
    stir();
    if (event.type === "click") {
      end();
      letGo();
    }
    return true;
  }
  function onInput(event) {
    if (leaves(event)) return;
    if (!shown && !leftOver(event)) return void (event.type === "pointermove" || letGo());
    event.preventDefault();
    event.stopImmediatePropagation();
    if (shown) ENDS[event.type]?.(event);
    else if (event.type === "keyup" && event.key === after.key) letGo();
    else letGoSoon();
  }

  // --- the notebook constellation ----------------------------------------------
  //: The lock screen cannot ask for the notes, so the sky's shape is kept while a scene drawn from it is chosen: numbers only (how
  //: long, linked to which, each category's colour), never a word, a name or a date. Taken again twice a day.
  const OF_NOTES = ["sky", "galaxy"];
  const hasSky = (rec) => OF_NOTES.includes(rec.scene) || (rec.shuffle && ticked(rec).some((id) => OF_NOTES.includes(id)));
  async function skyKeep(rec) {
    if (!hasSky(rec) || lockMode() || Date.now() - (prefs.json(SKY, {}).at || 0) < 12 * 3600000) return;
    await ensureModule("dashArt");
    const notes = await apiJson("/insights/sky", { silent: true }).catch(() => null);
    if (!notes || !(hasSky(record()) || hasSky(rec))) return;
    const spot = new Map(notes.map((note, i) => [note.id, i]));
    const names = [...new Set(notes.map((note) => note.category))];
    prefs.set(SKY, JSON.stringify({
      at: Date.now(),
      hues: names.map((name) => ((Math.round(dashArtStill.hue(name)) % 360) + 360) % 360),
      stars: notes.map((note) => [names.indexOf(note.category), note.length, note.links.map((id) => spot.get(id)).filter((i) => i !== undefined)]),
    }));
    document.dispatchEvent(new CustomEvent("screensaver-changed"));
  }

  document.addEventListener("visibilitychange", () => {
    if (shown) shown.scene.wake(!document.hidden);
    else if (!document.hidden) noted();
  });

  const ACTS = {
    read: record,
    set: change,
    start: (scene) => start(true, scene),
    view,
    end: () => shown && finish({}), // as a press would: what is listening goes with it
    //: Everything as it was made, handing back what it was so the caller can offer it again.
    reset: () => change(USUAL).was,
    usual: () => ({ ...USUAL }),
    settings: () => revealFeature("set-screensaver"),
    //: What the chat's card or the AI's tool asked for: a start, or a patch. Hands back what those keys were and are.
    asked: (patch) => {
      if (patch?.start) return start(true, patch.start).then(() => [patch, patch]);
      const { was, now } = change(patch?.reset ? USUAL : patch);
      if (patch?.reset) return [was, now];
      const only = (rec) => Object.fromEntries(Object.keys(patch || {}).filter((key) => key in USUAL).map((key) => [key, rec[key]]));
      return [only(was), only(now)];
    },
    //: `since`: how long the lock screen has already stood. A start that locked first left its mark.
    arm: (since) => {
      if (locking) return false;
      const now = locked() && sessionStorage.getItem(NOW);
      if (now) sessionStorage.removeItem(NOW);
      return now ? start(true, now) : arm(since);
    },
    canLock,
    battery,
    ticked,
    fetch: fetchScene,
    files: filesOf,
    //: **A place's small picture is a file, not a drawing** (the owner, 2026-12-24): drawn live, each card cost the scene's
    //: code, its shaders and a frame, one after another. scripts/render_scene_cards.js makes them. True when it is there.
    card: async ({ canvas, id, hour }) => {
      const image = new Image();
      image.src = `/img/scenes/${id}-${hour}.webp`;
      const got = await image.decode().then(() => true, () => false);
      if (got) canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
      return got;
    },
    loading: ({ layer, id }) => loading(layer, id),
    //: Lock's own menu, at its button.
    menu: (at) => {
      const box = at.getBoundingClientRect();
      const rows = [
        { label: "ph:lock Lock now", run: lockNow },
        { label: "ph:moon-stars Start screensaver", run: () => start(true) },
        { label: "ph:images Start a scene", items: scenes().map((scene) => ({ label: scene.name, title: scene.about, run: () => start(true, scene.id) })) },
        { label: "ph:sliders-horizontal Screensaver settings", run: ACTS.settings },
      ];
      openMenuAtPoint(rows, "Lock and screensaver", box.right, box.bottom, at);
    },
  };
  Object.assign(window, { screensaverDo: (act, value) => ACTS[act](value) });
})();
