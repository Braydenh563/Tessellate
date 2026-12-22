// screensaver.js: the screensaver's scenes (L-documents-264, 265 and 312; L-general-562 and 3386). `screensaverScene`
// draws one into a layer and hands back `rest` (nothing moves any more), `wake` (the window is seen again, or not) and
// `stop`; screensaver-control.js starts and ends it, and Settings draws a small one from the same record.
//
// Companion home: a room on the page's own colours with the companion in it: the same element the large view borrows
// (`nameMarkBuddyVisit`, moved in and put back), walking between spots with its own stride and doing its idle acts
// there. Companion at rest is the same room with a figure that has no loops; reduced motion draws every scene so. The
// constellation and the clock are drawn once and again when the picture changes. No frame loop anywhere: what is timed
// draws inside `afterFrames`, which a hidden window or a sleeping display never answers.
(() => {
  const WALK_PX_S = 64; // the companion's own stride is unhurried
  //: How long it stays between two things, by how much is to move: it does the place's act for `ACT_MS` at most and is at
  //: rest for the remainder, when none of its loops run. That share is the scene's cost: walking or in an act the figure
  //: takes 40 to 50% of a core drawn in software, at rest 4%.
  const REST_MS = { calm: [60000, 110000], usual: [30000, 55000], lively: [10000, 18000] };
  const ACT_MS = 7000;
  const GLINT_MS = { calm: 14000, usual: 7000, lively: 3000 };
  const AGAIN_MS = 5 * 60 * 1000; // a new arrangement of the same stars, so no star burns in
  const still = () => AvatarKit.nameMarkMotionStill();
  const piece = (tag, name, words = "") => Object.assign(document.createElement(tag), { className: `screensaver-${name}`, textContent: words });

  //: The part of the day the room is drawn in: the chosen one, or the hour's.
  function dayPart(rec) {
    if (rec.hour !== "auto") return rec.hour;
    const hour = new Date().getHours();
    return hour < 6 || hour >= 21 ? "night" : hour < 9 ? "dawn" : hour < 18 ? "day" : "dusk";
  }
  //: Whose figure: "" is the companion chosen in Appearance.
  const seedOf = (rec) => ({ atlas: "Atlas", me: window.userMarkSeed?.() || "You" })[rec.who] || "";

  // --- the time ----------------------------------------------------------------
  //: Painted on the minute. In the clock scene it also moves a little each time, so its figures do not burn in.
  function clock(layer, rec, run) {
    const big = rec.scene === "clock";
    if (!big && !rec.time) return;
    const box = piece("div", big ? "clock" : "time");
    const time = piece("span", "hours");
    const date = piece("span", "date");
    box.append(time, date);
    layer.append(box);
    const paint = () => {
      const now = new Date();
      time.textContent = now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
      date.textContent = now.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
      const turn = now.getMinutes() / 60 * Math.PI * 2;
      if (big && !run.preview) box.style.translate = `${Math.round(Math.cos(turn) * 6)}cqw ${Math.round(Math.sin(turn * 2) * 8)}cqh`;
      layer.dataset.time = dayPart(rec);
      run.later("clock", 60000 - (now.getTime() % 60000) + 20, () => afterFrames(() => run.on && paint(), 1));
    };
    paint();
  }

  // --- the room ----------------------------------------------------------------
  //: What the companion does at each prop (L-general-562, the activity set): lies on the rug, reads by the lamp, looks out of the window. The acts are the app's own (avatars-acts.js), so their look, cooldown and ease-back are not remade here.
  const USES = { rug: "lie", lamp: "read", window: "look" };
  //: Where a prop's centre is from the figure's own centre (the figure's translate is from there), kept inside the walk's bounds.
  function propX(name, layer, bounds) {
    const box = layer.querySelector(`.screensaver-${name}`)?.getBoundingClientRect();
    return box ? Math.round(Math.min(bounds.max, Math.max(bounds.min, box.left + box.width / 2 - layer.clientWidth / 2))) : null;
  }

  //: Atlas's own rest, held whatever its setting is while the scene is up. Asked at each step: its file may come after the scene.
  function resting(run) {
    const rest = globalThis.atlasTailCalm?.rest;
    if (!rest || run.resting) return;
    const was = rest.shed;
    run.resting = rest.shed = true;
    run.ends.push(() => (rest.shed = was));
  }

  //: One step of the day: walk to a prop and use it (or to a free spot), stand there a while, again.
  function step(at) {
    const { layer, figure, buddy, bounds, run, stay } = at;
    resting(run);
    const from = Number(figure.dataset.x || 0);
    //: Two steps in three go to a prop other than the one it is at.
    const names = Object.keys(USES).filter((name) => name !== figure.dataset.use);
    const use = Math.random() < 0.67 ? names[Math.floor(Math.random() * names.length)] : "";
    const spot = use ? propX(use, layer, bounds) : null;
    const to = spot ?? Math.round(bounds.min + Math.random() * (bounds.max - bounds.min));
    const dx = to - from;
    if (Math.abs(dx) < 40) return run.later("step", 1500, () => step(at));
    AvatarKit.nameMarkBuddyWay(buddy, dx > 0 ? "1" : "-1");
    buddy.dataset.turn = dx > 0 ? "r" : "l";
    buddy.classList.add("nmb-walking");
    nmb.tempoNow?.();
    const walk = figure.animate([{ translate: `${from}px 0` }, { translate: `${to}px 0` }], { duration: Math.abs(dx) / WALK_PX_S * 1000, easing: "linear", fill: "forwards" });
    run.walk = walk;
    walk.onfinish = () => {
      figure.dataset.x = String(to);
      buddy.classList.remove("nmb-walking");
      delete buddy.dataset.turn;
      walk.commitStyles?.();
      walk.cancel();
      run.walk = null;
      const ms = stay[0] + Math.random() * (stay[1] - stay[0]);
      if (spot === null) delete figure.dataset.use;
      else {
        figure.dataset.use = use;
        nameMarkBuddyAct(USES[use], ACT_MS);
      }
      run.later("step", ms, () => step(at));
    };
  }

  //: The companion itself, brought in from its perch; `guest` is another figure than the one chosen in Appearance (or
  //: one for a screen that has none), drawn on the same element and gone with the scene.
  function borrow(figure, guest) {
    if (guest || !document.getElementById("nm-buddy")) {
      nmb.guest = guest || "Atlas";
      syncNameMarkBuddy();
    }
    const buddy = document.getElementById("nm-buddy");
    buddy?.classList.remove("nmb-away");
    const home = buddy && nameMarkBuddyVisit(figure);
    if (!home) return null;
    //: The scene says what it does and when: the large view's own beat (an act every 2.5 to 6 seconds) is off, and between
    //: acts it is at rest whatever "Motion at rest" says (`resting`), since this may run all night.
    nmb.visit.staged = true;
    clearTimeout(nmb.timer);
    //: The visit makes the lock no cover for the companion; its flag is read now, not on the next perch check.
    AvatarKit.nameMarkBuddyCoverCheck();
    //: Standing on the floor, in the stride's own pose (the large view floats it; here there is ground).
    nmb.pose = "stand";
    buddy.dataset.legs = nmb.legs = "";
    buddy.dataset.pose = "stand";
    return { buddy, home };
  }
  function giveBack(lent) {
    lent.buddy.classList.remove("nmb-walking");
    delete lent.buddy.dataset.turn;
    lent.home();
    if (nmb.guest) {
      nmb.guest = "";
      syncNameMarkBuddy();
    }
    //: The lock is a cover again the moment the companion is back on its perch.
    AvatarKit.nameMarkBuddyCoverCheck();
  }
  //: A figure of its own, for the scene at rest and the small one in Settings. At rest it has no loops: a figure's
  //: stylesheet ones are gated on `.nm-live` (characters-lazy.css, atlas-lazy.css), so that comes off, and Atlas's own by
  //: script (its rings, tail and blinks, 29 of them) ask `atlasMotionOK`, which `data-still` answers.
  function stand(figure, seed, run) {
    figure.replaceChildren(characterFor(seed).figure());
    if (!run.quiet) return;
    figure.querySelectorAll(".nm-live").forEach((el) => el.classList.remove("nm-live"));
    figure.querySelectorAll(".atl-figure-box").forEach((box) => (box.dataset.still = "1"));
  }

  function room(layer, rec, run) {
    //: A window whose sky follows the hour, a rug under the stride, a lamp that lights at dusk and night (L-documents-312).
    layer.dataset.time = dayPart(rec);
    const figure = document.createElement("span");
    figure.className = "nm-viewer-figure screensaver-figure";
    layer.append(...["floor", "window", "rug", "lamp"].map((name) => piece("div", name)), figure);
    const seed = seedOf(rec) || document.getElementById("nm-buddy")?.dataset.seed || "Atlas";
    //: Never past the edge: the figure is 140px wide and its trails reach a little further.
    const reach = Math.round(Math.max(0, Math.min(layer.clientWidth * 0.38, layer.clientWidth / 2 - 95)));
    const bounds = { min: -reach, max: reach };
    figure.dataset.x = String(run.preview ? 0 : Math.round((Math.random() * 2 - 1) * reach));
    figure.style.translate = `${figure.dataset.x}px 0`;
    const lent = run.quiet ? null : borrow(figure, seedOf(rec));
    if (!lent) return stand(figure, seed, run);
    run.later("step", 2500, () => step({ layer, figure, buddy: lent.buddy, bounds, run, stay: REST_MS[rec.moves] }));
    run.ends.push(() => giveBack(lent));
    run.rests.push(() => stand(figure, seed, run));
  }

  // --- the notebook constellation ------------------------------------------------
  //: The dashboard's own sky (dash-art-sky.js) from the numbers kept for it, no name on any of it; a made-up one while
  //: there are none. `p` is the little of p5 its layout asks for.
  function sums(seed) {
    let at = seed;
    const roll = () => (at = (at * 1664525 + 1013904223) % 4294967296) / 4294967296;
    return { TWO_PI: Math.PI * 2, random: (a = 1, b = null) => (b === null ? roll() * a : a + roll() * (b - a)) };
  }
  function madeUp() {
    const p = sums(7);
    return { hues: [225, 160, 35, 330], stars: Array.from({ length: 44 }, (_, i) => [i % 4, Math.round(p.random(40, 900)), i % 3 ? [Math.max(0, i - 4)] : []]) };
  }
  function drawSky(canvas, dark, seed) {
    const [width, height] = [canvas.clientWidth, canvas.clientHeight];
    if (!width || !height) return [];
    const art = dashArtStill.sky;
    const kept = prefs.json("screensaver-sky", {});
    const { hues, stars } = kept.stars?.length > 2 ? kept : madeUp();
    const notes = stars.map(([cat, length, links], id) => ({ id, cat, length, links, created_at: 0 }));
    const groups = hues.map((hue, cat) => ({ name: String(cat), hue, notes: notes.filter((note) => note.cat === cat) })).map((group) => ({ ...group, count: group.notes.length }));
    const p = sums(seed);
    const { clusters, stars: placed } = art.layout(p, groups.filter((group) => group.count), width, height);
    //: No star under the time.
    const time = canvas.parentElement.querySelector(".screensaver-time");
    const near = (at, start, size) => at > start - 24 && at < start + size + 24;
    const under = (star) => time && near(star.baseX, time.offsetLeft, time.offsetWidth) && near(star.baseY, time.offsetTop, time.offsetHeight);
    for (const star of placed) Object.assign(star, { x: star.baseX, y: star.baseY, vis: under(star) ? 0 : 1, lit: 1, drawSize: star.size });
    const scale = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.floor(width * scale);
    canvas.height = Math.floor(height * scale);
    const ctx = canvas.getContext("2d");
    ctx.drawImage(art.artGround(p, clusters, width, height, hues[0], dark, scale), 0, 0);
    ctx.scale(scale, scale);
    art.artDrawLines(ctx, placed, 1, dark);
    art.artDrawStars(ctx, placed, 0, dark);
    return placed;
  }
  function sky(layer, rec, run) {
    const canvas = piece("canvas", "sky");
    layer.append(canvas);
    const dark = rec.colours === "night" || document.documentElement.dataset.mode === "dark";
    let seed = Date.now() % 100000;
    let stars = drawSky(canvas, dark, seed);
    if (run.quiet) return;
    const again = () => run.later("sky", AGAIN_MS, () => afterFrames(() => {
      if (!run.on) return;
      stars = drawSky(canvas, dark, (seed += 1));
      again();
    }, 1));
    again();
    //: One star at a time brightens and fades: a small element, its opacity only.
    const glint = piece("span", "glint");
    layer.append(glint);
    const shine = () => run.later("glint", GLINT_MS[rec.moves], () => afterFrames(() => {
      const star = run.on && stars[Math.floor(Math.random() * stars.length)];
      if (!star) return;
      glint.style.translate = `${Math.round(star.x)}px ${Math.round(star.y)}px`;
      run.glint = glint.animate([{ opacity: 0 }, { opacity: 0.9 }, { opacity: 0 }], { duration: 2400, easing: "ease-in-out" });
      shine();
    }, 1));
    shine();
  }

  // --- one scene -------------------------------------------------------------------
  const SCENES = { home: room, still: room, sky, clock: () => {} };
  //: The timers by name, so a scene at rest keeps the clock's and drops the others; a hidden window has none.
  function running(rec, preview) {
    return {
      on: true, preview, quiet: preview || rec.scene === "still" || still(), ends: [], rests: [], walk: null, glint: null, due: new Map(),
      later(name, ms, fn) {
        clearTimeout(this.due.get(name)?.id);
        this.due.set(name, { fn, id: document.hidden || !this.on ? 0 : setTimeout(fn, ms) });
      },
      drop(keep = "") {
        for (const [name, one] of [...this.due].filter(([name]) => name !== keep)) {
          clearTimeout(one.id);
          this.due.delete(name);
        }
      },
    };
  }
  function screensaverScene(layer, rec, { preview = false } = {}) {
    const run = running(rec, preview);
    layer.dataset.kind = run.quiet && !preview && rec.scene === "home" ? "still" : rec.scene;
    if (rec.colours === "night") layer.dataset.colours = "night";
    const view = piece("div", "view");
    view.setAttribute("aria-hidden", "true");
    layer.prepend(view);
    clock(view, rec, run);
    SCENES[rec.scene](view, rec, run);
    const halt = (keep) => {
      run.drop(keep);
      run.walk?.cancel();
      run.glint?.cancel();
      run.ends.splice(0).forEach((fn) => fn());
    };
    return {
      rest() {
        run.quiet = true;
        halt("clock");
        run.rests.splice(0).forEach((fn) => fn());
      },
      wake(on) {
        if (on) run.walk?.play();
        else run.walk?.pause();
        for (const [name, one] of [...run.due]) {
          clearTimeout(one.id);
          one.id = 0;
          if (on) run.later(name, 1000, one.fn);
        }
      },
      stop() {
        run.on = false;
        halt();
      },
    };
  }
  //: What a scene needs fetched before it is drawn.
  screensaverScene.ready = (rec) => Promise.all([ensureModule("companionMenu"), rec.scene === "sky" && ensureModule("dashArt")]);
  Object.assign(window, { screensaverScene });
})();
