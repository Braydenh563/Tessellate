// screensaver.js: after the lock screen has stood a while it gives way to the companion's home (L-documents-264,
// L-documents-265; the owner, 2026-12-13 and 2026-12-16). Lazy: `screensaverArm` (lazy-entries.js) fetches it three
// minutes after the lock. Any input puts the lock screen back with its field focused.
//
// The home is a scene on the page's own colours (the lock's wash, a floor line), with the companion in it: the same
// element the large view borrows (`nameMarkBuddyVisit`, moved in and put back), standing on the floor, walking
// between spots with its own stride and doing its idle acts there. The "still" kind draws it at rest; reduced motion
// and a hidden window do the same, so no timer or loop runs for them. The app only: the desk window does not take part.
(() => {
  const WALK_PX_S = 64; // the companion's own stride is unhurried
  const REST_MS = [6000, 13000];
  let layer = null;
  let home = null;
  let timer = 0;
  let walk = null;
  let pointer = null;
  const lockCovered = () => {
    const lock = document.getElementById("lock-overlay");
    return Boolean(lock) && !lock.classList.contains("hidden") && lock.dataset.mode === "unlock";
  };
  const still = () => AvatarKit.nameMarkMotionStill();

  //: What the companion does at each prop (L-general-562, the activity set): lies on the rug, reads by the lamp, looks out of the window. The acts are the app's own (avatars-acts.js), so their look, cooldown and ease-back are not remade here.
  const USES = { rug: "lie", lamp: "read", window: "look" };
  //: Where a prop's centre is from the figure's own centre (the figure's translate is from there), kept inside the walk's bounds.
  function propX(name, bounds) {
    const box = layer.querySelector(`.screensaver-${name}`)?.getBoundingClientRect();
    return box ? Math.round(Math.min(bounds.max, Math.max(bounds.min, box.left + box.width / 2 - layer.clientWidth / 2))) : null;
  }

  //: One step of the day: walk to a prop and use it (or to a free spot), stand there a while, again. Not while the window is hidden.
  function screensaverStep(figure, buddy, bounds) {
    timer = 0;
    if (!layer || document.hidden) return;
    const at = Number(figure.dataset.x || 0);
    //: Two steps in three go to a prop other than the one it is at.
    const names = Object.keys(USES).filter((name) => name !== figure.dataset.use);
    const use = Math.random() < 0.67 ? names[Math.floor(Math.random() * names.length)] : "";
    const spot = use ? propX(use, bounds) : null;
    const to = spot ?? Math.round(bounds.min + Math.random() * (bounds.max - bounds.min));
    const dx = to - at;
    if (Math.abs(dx) < 40) return void (timer = setTimeout(() => screensaverStep(figure, buddy, bounds), 1500));
    const way = dx > 0 ? "1" : "-1";
    AvatarKit.nameMarkBuddyWay(buddy, way);
    buddy.dataset.turn = dx > 0 ? "r" : "l";
    buddy.classList.add("nmb-walking");
    nmb.tempoNow?.();
    walk = figure.animate([{ translate: `${at}px 0` }, { translate: `${to}px 0` }], { duration: Math.abs(dx) / WALK_PX_S * 1000, easing: "linear", fill: "forwards" });
    walk.onfinish = () => {
      figure.dataset.x = String(to);
      buddy.classList.remove("nmb-walking");
      delete buddy.dataset.turn;
      walk.commitStyles?.();
      walk = null;
      const stay = REST_MS[0] + Math.random() * (REST_MS[1] - REST_MS[0]);
      if (spot === null) delete figure.dataset.use;
      else {
        figure.dataset.use = use;
        nameMarkBuddyAct(USES[use], stay - 800);
      }
      timer = setTimeout(() => screensaverStep(figure, buddy, bounds), stay);
    };
  }

  function screensaverHide(wake = true) {
    if (!layer) return;
    clearTimeout(timer);
    timer = 0;
    walk?.cancel();
    walk = null;
    document.removeEventListener("visibilitychange", onVisible);
    for (const type of ["keydown", "pointerdown", "pointermove", "wheel", "touchstart"]) document.removeEventListener(type, onInput, true);
    const buddy = document.getElementById("nm-buddy");
    buddy?.classList.remove("nmb-walking");
    if (buddy) delete buddy.dataset.turn;
    if (home) home();
    //: The lock is a cover again the moment the companion is back on its perch.
    if (home) AvatarKit.nameMarkBuddyCoverCheck();
    home = null;
    layer.remove();
    layer = null;
    pointer = null;
    const lock = document.getElementById("lock-overlay");
    lock?.removeAttribute("inert");
    //: Back to the lock screen with the field ready (INBOX 1914).
    if (wake && lockCovered()) document.getElementById("lock-password")?.focus({ preventScroll: true });
    screensaverArm();
  }

  //: A key, a press or a wheel wakes it at once; a pointer wake needs a few pixels, since the move that put the
  //: scene up (a button under the pointer) is not somebody coming back.
  function onInput(event) {
    if (event.type === "pointermove") {
      pointer ||= { x: event.clientX, y: event.clientY };
      if (Math.hypot(event.clientX - pointer.x, event.clientY - pointer.y) < 8) return;
    }
    screensaverHide();
  }
  function onVisible() {
    if (document.hidden) {
      clearTimeout(timer);
      timer = 0;
      walk?.pause();
    } else if (layer) walk ? walk.play() : (timer ||= setTimeout(() => layer && screensaverStep(...stepArgs), 1000));
  }
  let stepArgs = [];

  function screensaverShow() {
    if (layer || !lockCovered()) return;
    const kind = prefs.get("screensaver", "home");
    if (kind === "off") return;
    const rest = kind === "still" || still();
    layer = document.createElement("div");
    layer.className = "screensaver";
    layer.dataset.kind = rest ? "still" : "home";
    layer.setAttribute("aria-hidden", "true");
    const floor = document.createElement("div");
    floor.className = "screensaver-floor";
    const figure = document.createElement("span");
    figure.className = "nm-viewer-figure screensaver-figure";
    figure.dataset.x = "0";
    const hint = document.createElement("p");
    hint.className = "screensaver-hint muted";
    hint.textContent = "Press any key to unlock";
    //: The room (L-documents-312): a window whose sky follows the hour, a rug under the stride, a lamp that lights at dusk and night. Plain boxes on the page's own tokens; nothing animates.
    const hour = new Date().getHours();
    layer.dataset.time = hour < 6 || hour >= 21 ? "night" : hour < 9 ? "dawn" : hour < 18 ? "day" : "dusk";
    const props = ["window", "rug", "lamp"].map((name) => {
      const el = document.createElement("div");
      el.className = `screensaver-${name}`;
      return el;
    });
    layer.append(floor, ...props, figure, hint);
    document.body.appendChild(layer);
    document.getElementById("lock-overlay").setAttribute("inert", "");
    const buddy = document.getElementById("nm-buddy");
    const seed = buddy?.dataset.seed || "Atlas";
    if (!rest && buddy) home = nameMarkBuddyVisit(figure);
    //: The visit makes the lock no cover for the companion; its flag is read now, not on the next perch check.
    if (home) AvatarKit.nameMarkBuddyCoverCheck();
    if (!home) figure.appendChild(characterFor(seed).figure());
    //: The still kind has no loops: every loop of a figure is gated on `.nm-live` (characters-lazy.css, atlas-lazy.css), so taking it off stops them all without an `!important` (test_style_scale).
    if (rest) figure.querySelectorAll(".nm-live").forEach((el) => el.classList.remove("nm-live"));
    //: Standing on the floor, in the stride's own pose (the large view floats it; here there is ground).
    if (home && buddy) {
      nmb.pose = "stand";
      buddy.dataset.legs = nmb.legs = "";
      buddy.dataset.pose = "stand";
    }
    const width = layer.clientWidth;
    const bounds = { min: -Math.round(width * 0.38), max: Math.round(width * 0.38) };
    figure.dataset.x = String(Math.round(Math.random() * (bounds.max - bounds.min) + bounds.min));
    figure.style.translate = `${figure.dataset.x}px 0`;
    for (const type of ["keydown", "pointerdown", "pointermove", "wheel", "touchstart"]) document.addEventListener(type, onInput, { capture: true, passive: true });
    if (home && buddy) {
      stepArgs = [figure, buddy, bounds];
      document.addEventListener("visibilitychange", onVisible);
      timer = setTimeout(() => layer && screensaverStep(...stepArgs), 2500);
    }
  }
  Object.assign(globalThis, { screensaverShow });
})();
