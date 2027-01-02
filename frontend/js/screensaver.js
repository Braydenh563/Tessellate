// screensaver.js: runs one scene of the screensaver (L-general-4650; before it L-documents-264, 265 and 312). A scene is
// a place from `screensaverPlaces` (screensaver-lake.js and its like): what it paints, what it draws each frame, where
// the companion can go. `screensaverScene` puts one into a layer and hands back `rest` (nothing moves any more), `wake`
// (the window is seen again, or not) and `stop`; screensaver-control.js starts and ends it, and Settings draws the
// preview and the small pictures from the same record.
//
// Behind the companion is one canvas and before it another, so grass, rain and mist pass in front of it. Frames are the
// screen's own while they come in time; when they do not, the picture gets smaller, then fewer a second (`pace`). A
// hidden window has none at all. Reduced motion, the preview's small pictures and "still picture" (screensaver-savers.js) draw one frame.
(() => {
  const { dice, cloth, sheet, cells, clamp } = screensaverPaint;
  const still = () => AvatarKit.nameMarkMotionStill();
  const piece = (tag, name, words = "") => Object.assign(document.createElement(tag), { className: `screensaver-${name}`, textContent: words });
  const SPEEDS = { calm: 0.6, usual: 1, lively: 1.7 };

  // --- the time ----------------------------------------------------------------
  //: Painted on the minute over a scene, in the ink that reads there: the picture under it is measured, dark or light
  //: words chosen, and a shade put behind them as deep as 4.5 to 1 still asks for.
  const linear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const GRID = [32, 12]; // fine enough that a branch or a lit window behind the date is seen
  const INK = { light: [1, 1.05], dark: [0.011, 0.061] };
  function inkFor(pixels, wants, was) {
    let [low, high, tone] = [1, 0, 0];
    for (let i = 0; i < pixels.length; i += 4) {
      const lum = 0.2126 * linear(pixels[i] / 255) + 0.7152 * linear(pixels[i + 1] / 255) + 0.0722 * linear(pixels[i + 2] / 255);
      [low, high] = [Math.min(low, lum), Math.max(high, lum)];
      tone += (pixels[i] + pixels[i + 1] + pixels[i + 2]) / 765 / (pixels.length / 4);
    }
    const onDark = INK.light[1] / 4.9 - 0.05; // light words need no more than this under them
    const onLight = INK.dark[1] * 4.9 - 0.05; // dark ones no less
    //: A shade over a colour mixes in the screen's own values, not in light: found by trying.
    const veil = (from, to, enough) => {
      const s = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
      for (let a = 0; a < 0.95; a += 0.05) if (enough(linear(s(from) * (1 - a) + to * a))) return a;
      return 0.95;
    };
    const [dark, pale] = [veil(high, 0.03, (v) => v <= onDark), veil(low, 0.98, (v) => v >= onLight)];
    //: The shade that changes the picture least: one star in a night sky asks for a deep shade, and a pale one there is a fog.
    //: Of two that would do much the same the ink it has stays, so the time does not turn over with each tower that goes by.
    const stays = { dark: 1.7, light: 0.6 }[was] || 1;
    return (wants ? wants === "dark" : pale * (0.98 - tone) < dark * (tone - 0.03) * stays) ? { ink: "dark", veil: pale } : { ink: "light", veil: dark };
  }
  //: The app's own mark (phone-shell.js), as big as the view asks for; it settles in as the scene comes up.
  screensaverPaint.mark = (kit, share, arrive = true) => {
    const art = emblemArt(Math.max(18, Math.round(kit.view.clientHeight * share)), { arrive, still: still() || !arrive });
    art.classList.add("screensaver-mark");
    return art;
  };
  //: The ground goes by under the time, and what passes near the glass with it: both are looked at every few seconds, small,
  //: as bytes from the card that nothing waits for. A copy through a 2D canvas held the page, and once a minute was a street
  //: too late.
  const [PEEK, PEEK_S, AHEAD] = [[160, 90], 5, 0.06];
  function looking(kit, box, shaded) {
    let next = kit.t + PEEK_S;
    kit.peek = async () => {
      if (kit.t < next) return;
      next = kit.t + PEEK_S;
      const [back, front] = await Promise.all([kit.back.glimpse(...PEEK), kit.front.glimpse(...PEEK)]);
      const [vw, vh] = [kit.view.clientWidth, kit.view.clientHeight];
      if (!kit.run.on || !back || !front || !vw) return;
      const [w, h] = PEEK;
      const up = kit.back.kind === "gl"; // from the foot up, and its colours already thinned by how clear they are
      //: As far to each side as comes in under it before the next look.
      const from = Math.max(0, Math.floor((box.offsetLeft / vw - AHEAD) * w));
      const to = Math.min(w, Math.ceil(((box.offsetLeft + box.offsetWidth) / vw + AHEAD) * w));
      const seen = [];
      for (let y = Math.max(0, Math.floor(box.offsetTop / vh * h)); y < Math.min(h, Math.ceil((box.offsetTop + box.offsetHeight) / vh * h)); y += 1) {
        for (let x = from; x < to; x += 1) {
          const i = ((up ? h - 1 - y : y) * w + x) * 4;
          const a = front[i + 3] / 255;
          for (let c = 0; c < 3; c += 1) seen.push(back[i + c] * (1 - a) + front[i + c] * (up ? 1 : a));
          seen.push(255);
        }
      }
      if (seen.length) shaded(inkFor(seen, kit.place.ink, box.dataset.ink));
    };
  }
  function clock(kit) {
    const { view, rec, run } = kit;
    if (run.small || !(rec.time || rec.logo)) return;
    const box = piece("div", "time");
    if (rec.logo) box.append(screensaverPaint.mark(kit, 0.066));
    if (!rec.time) return void view.append(box);
    const [time, date] = [piece("span", "hours"), piece("span", "date")];
    const shade = piece("span", "shade"); // behind the time, as deep as 4.5 to 1 still asks for
    box.append(shade, time, date);
    view.append(box);
    const probe = cloth(...GRID, 1, { willReadFrequently: true });
    const shaded = ({ ink, veil }) => {
      box.dataset.ink = ink;
      shade.style.opacity = veil.toFixed(2);
    };
    const read = () => {
      const { canvas } = kit.back;
      const [vw, vh] = [view.clientWidth, view.clientHeight];
      if (!vw || kit.back.lost) return;
      const [kx, ky] = [canvas.width / vw, canvas.height / vh];
      //: What passes near the glass is on the front stage, clear but for that.
      const from = [Math.max(0, box.offsetLeft * kx), Math.max(0, box.offsetTop * ky), box.offsetWidth * kx, box.offsetHeight * ky];
      for (const stage of [kit.back, kit.front]) probe.ctx.drawImage(stage.canvas, ...from, 0, 0, ...GRID);
      shaded(inkFor(probe.ctx.getImageData(0, 0, ...GRID).data, kit.place.ink));
    };
    let first = true;
    const paint = () => {
      const now = new Date();
      time.textContent = now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
      date.textContent = now.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
      //: Read inside a frame, while the picture is still there to read.
      if (first || run.quiet) kit.read = read;
      first = false;
      if (run.quiet) kit.once?.();
      run.later("clock", 60000 - (now.getTime() % 60000) + 20, () => afterFrames(() => run.on && paint(), 1));
    };
    kit.readClock = read;
    paint();
    if (!run.quiet) looking(kit, box, shaded);
  }

  // --- the pace -----------------------------------------------------------------
  //: How big the picture is and how often it is drawn. It starts at what the screen has (a machine that draws in
  //: software starts at half), and takes one step down when frames have been late for a while; never back up, so it does
  //: not hunt between two.
  const SHARES = [1, 0.8, 0.65, 0.5];
  const LATE_MS = 24;
  //: Behind the notebook (bg-art-scenes.js) it starts at half the size and 24 frames a second, and goes further down.
  const GAPS = [0, 32, 60];
  const GAPS_BEHIND = [41, 66, 120, 250];
  function pacer(kit, most) {
    const soft = /swiftshader|llvmpipe|software|basic render/i.test(softName(kit.back));
    const low = soft || kit.run.behind;
    //: Drawn without a graphics card, a background that moves would take a core: one picture, unless movement was asked for.
    if (soft && kit.run.behind && !kit.run.asked) kit.run.quiet = true;
    kit.layer.dataset.drawn = soft ? "software" : "card";
    const gaps = kit.run.behind ? GAPS_BEHIND : GAPS;
    const pace = { share: low ? 0.5 : 1, gap: gaps[0], late: 0, seen: 0, sum: 0, frames: 0, ms: 0, step: low ? 3 : 0 };
    pace.full = Math.min(most, window.devicePixelRatio || 1);
    pace.note = (ms) => {
      if (ms > 250) return false;
      pace.seen += 1;
      pace.sum += ms;
      if (pace.seen < (kit.run.behind ? 12 : 45)) return false;
      const mean = pace.sum / pace.seen;
      pace.seen = pace.sum = 0;
      const slow = mean > Math.max(LATE_MS, pace.gap * 1.35);
      pace.late = slow ? pace.late + 1 : 0;
      if (pace.late < 2) return false;
      pace.late = 0;
      if (pace.step < SHARES.length - 1) pace.share = SHARES[(pace.step += 1)];
      else pace.gap = gaps[Math.min(gaps.length - 1, gaps.indexOf(pace.gap) + 1)];
      return true;
    };
    return pace;
  }
  function softName(stage) {
    const info = stage.gl?.getExtension("WEBGL_debug_renderer_info");
    return info ? String(stage.gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "";
  }

  // --- a scene -------------------------------------------------------------------
  //: The timers by name, so a scene at rest keeps the clock's and drops the others; a hidden window has none.
  //: While Settings is being scrolled every scene holds its picture: the preview and the background, both drawn under its
  //: glass, took the time the scrolling needed (the owner, 2026-12-23).
  const HOLD_MS = 160;
  let heldTill = 0;
  //: Heard in screensaver-control.js, and told to a scene in a thread of its own as well.
  window.screensaverHeld?.add(() => { heldTill = performance.now() + HOLD_MS; });

  //: `behind`: a background, whose own Movement setting has said whether it moves.
  function running({ preview = false, small = false, quiet = false, behind = false, asked = false } = {}) {
    return {
      on: true, preview, small, behind, asked, quiet: small || quiet || (!behind && still()), ends: [], rests: [], due: new Map(),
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

  //: "From my look": a scene's own strong colour becomes the accent's, at the same depth.
  function tintFor(rec) {
    if (rec.colours !== "theme") return (colour) => colour;
    const { ctx } = cloth(1, 1);
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#888";
    ctx.fillRect(0, 0, 1, 1);
    const accent = [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3);
    const weight = (c) => c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11;
    return (colour) => {
      const by = (weight(colour) + 12) / (weight(accent) + 12);
      return accent.map((v) => Math.min(255, v * by * 0.8 + weight(colour) * 0.2));
    };
  }

  //: What a place is given to work with. `view` is measured in units of a thousandth of its height.
  function kitFor(layer, view, rec, run, canvases) {
    const flat = Boolean(screensaverScene.flat);
    const seed = screensaverScene.seed || Math.floor(Math.random() * 1e9);
    const kit = { layer, view, rec, run, seed, roll: dice(seed ^ 0x5bd1), pictures: {}, cam: { x: 0, y: 0 }, t: 0, speed: SPEEDS[rec.moves] || 1, cells, unit: 1, wide: 1600 };
    kit.back = screensaverPaint.stage(canvases[0], { flat });
    //: **Behind the page nobody stands between the two, so they are one**: a second canvas the size of the window
    //: was half of what the card did for a moving background, and every press waited for it.
    kit.front = canvases[1] ? screensaverPaint.stage(canvases[1], { flat, clear: true }) : kit.back;
    kit.stages = [...new Set([kit.back, kit.front])];
    if (run.behind) for (const stage of kit.stages) stage.toning?.();
    kit.tint = tintFor(rec);
    //: Before the first measuring: a canvas was made at one size and thrown away for another in the same task.
    kit.pace = pacer(kit, run.small ? 1 : 1.5);
    kit.measure = () => {
      const [w, h] = [view.clientWidth || 1, view.clientHeight || 1];
      kit.unit = h / 1000;
      for (const stage of kit.stages) stage.size(w, h, kit.pace.share * kit.pace.full);
      kit.size = kit.back.view;
    };
    kit.measure();
    return kit;
  }

  const SLICE = { up: 60, behind: 12 }; // milliseconds of drawing in one turn: behind the page somebody is at work
  const HANDED = 4; // pictures given to the card in one turn, at the most: what they cost it, the page's clock cannot see
  //: The place's pictures, a few to a frame, so the page never waits long for paint: `[name, width, height, draw, share]`.
  //: Painted again, the same, when the context comes back.
  async function painted(kit) {
    const { run, place } = kit;
    //: A background is drawn at half the size at the most (`pacer`): pictures finer than that were paint nobody saw.
    const fine = clamp(kit.view.clientHeight * (kit.pace.full || 1) / 1000, 0.25, 1.35) * (run.behind ? 0.6 : 1);
    const small = { picture: kit.back.picture(sheet()), name: "small" };
    kit.sheet = small;
    kit.frontSheet = kit.front === kit.back ? small : { picture: kit.front.picture(sheet()), name: "small" };
    const jobs = place.paint(kit);
    //: A turn of the page's own between two. Behind the page, after the frame and never in one: somebody is at work in
    //: front of it; so the drawing and the handing over to the card are a turn each there.
    const turn = () => new Promise((go) => (run.small ? setTimeout(go) : afterFrames(run.behind ? () => setTimeout(go) : go, 1)));
    if (run.behind) await turn();
    //: A turn is given up when its share is spent, not at every picture: Paper hills has 47 ms of drawing in 47 pictures, and
    //: at two frames each it took 1.5 s to appear (the owner, 2026-12-23: the places "take a long time to switch over").
    const slice = run.behind ? SLICE.behind : SLICE.up;
    let [until, handed] = [performance.now() + slice, 0];
    //: A canvas keeps what is drawn on it and draws when the task is over, ten times as long as the calls took on Sky's
    //: clouds (half a second at a quarter of the speed). So every piece is a task of its own, and its drawing is on the clock.
    const { port1, port2 } = new MessageChannel();
    run.ends.push(() => port1.close());
    const over = () => new Promise((go) => { port1.onmessage = go; port2.postMessage(0); });
    const spent = async () => {
      await over();
      if (performance.now() < until && handed < HANDED) return;
      await turn();
      [until, handed] = [performance.now() + slice, 0];
    };
    for (const stage of kit.stages) {
      await stage.grained?.(() => spent().then(() => run.on));
      if (!run.on) return false;
    }
    for (let i = 0; i < jobs.length; i += 1) {
      const [name, width, height, draw, { front = false, share = 1 } = {}] = jobs[i];
      const at = cloth(width, height, fine * share);
      //: A wood of a hundred trees was one task of a second on a slow computer: a drawing that yields between them is
      //: stopped where its share of a turn ends, and goes on in the next (L-general-5704).
      const trees = draw(at.ctx, dice(kit.seed + i * 7919), width, height);
      while (trees?.next && !trees.next().done) {
        await spent();
        if (!run.on) return false;
      }
      await spent();
      if (!run.on) return false;
      const stage = front ? kit.front : kit.back;
      kit.pictures[name] = Object.assign(stage.picture(at.canvas, kit.pictures[name]), { w: width, h: height });
      handed += 1;
      await spent();
      if (!run.on) return false;
    }
    return true;
  }

  //: Behind the page the view leans from the mouse (`BgArtKit.parallax`, bg-art.js): the camera is a step to the side while a
  //: frame is drawn, so every plane moves by its own distance, and is put back after it.
  const LEAN = 44;
  function leaned({ lean, cam, place, wide, size }, dt) {
    lean.x += (lean.to - lean.x) * (1 - Math.exp(-dt * 2.2));
    const to = cam.x - lean.x * LEAN;
    return place.endless ? to : clamp(to, 0, Math.max(0, wide - size[0]));
  }
  function loop(kit) {
    const { run, pace, world, place } = kit;
    let [last, id, due, nap] = [0, 0, 0, 0];
    const draw = (dt) => {
      const began = performance.now();
      kit.t += dt * kit.speed;
      world?.step(kit.t, dt * kit.speed, kit.size, place.line);
      kit.dt = dt;
      place.camera(kit, dt);
      const level = kit.cam.x;
      if (kit.lean) kit.cam.x = leaned(kit, dt);
      kit.guest?.frame(kit.t, dt);
      const lit = () => [kit.t, place.light?.(kit) || world?.light, place.lamps?.(kit) || []];
      kit.back.begin(...lit());
      place.frame(kit, kit.t, dt * kit.speed);
      if (kit.front !== kit.back) kit.back.end();
      kit.back.flush();
      if (kit.front === kit.back) kit.back.lit(...lit());
      else kit.front.begin(...lit());
      place.fore?.(kit, kit.t, dt * kit.speed);
      kit.front.end();
      if (kit.read) {
        kit.read();
        kit.read = null;
      }
      kit.peek?.();
      kit.cam.x = level;
      pace.frames += 1;
      pace.ms += performance.now() - began;
    };
    const soon = () => {
      nap = 0;
      id = requestAnimationFrame(tick);
    };
    //: Slower than the screen, it sleeps until the next frame is nearly due and does not wake for the ones between.
    const next = () => {
      const sleep = pace.gap ? Math.floor(due - performance.now() - 12) : 0;
      if (sleep < 8) soon();
      else nap = setTimeout(soon, sleep);
    };
    const tick = (now) => {
      id = 0;
      if (!run.on || run.quiet || document.hidden) return;
      if (now < heldTill) {
        last = 0;
        nap = setTimeout(soon, heldTill - now);
        return;
      }
      frame(now);
      next();
    };
    const frame = (now) => {
      if (kit.back.lost || kit.front.lost || kit.remaking || (pace.gap && now < due)) return;
      due = now + pace.gap - 4;
      const ms = last ? now - last : 16;
      last = now;
      if (pace.note(ms)) kit.measure();
      draw(Math.min(0.1, ms / 1000));
    };
    kit.go = () => {
      last = 0;
      if (!id && !nap && run.on && !run.quiet && !document.hidden) soon();
    };
    kit.halt = () => {
      clearTimeout(nap);
      nap = 0;
      cancelAnimationFrame(id);
      id = 0;
    };
    //: Not while its pictures are painted again: `remake` draws it when they are all there.
    kit.once = (dt = 0) => { if (!kit.remaking) draw(dt); };
  }

  //: A place that has none of its own: it follows the companion a little late, and drifts by itself without one.
  function camera(kit, dt) {
    const { cam, guest, place, size, wide } = kit;
    if (place.endless || place.strolls) return screensaverPaint.onward(kit, dt);
    const room = Math.max(0, wide - size[0]);
    const drift = Math.sin(kit.t * 0.021 + kit.seed % 7) * 0.5 + 0.5;
    const goal = guest ? guest.x + guest.facing * size[0] * 0.05 - size[0] * (place.keep || 0.5) + Math.sin(kit.t * 0.05) * Math.min(40, size[0] * 0.03) : room * drift;
    const to = clamp(goal, 0, room);
    if (cam.x === null || cam.fresh === undefined) cam.x = to;
    cam.fresh = false;
    //: A narrow view follows closer: as late as on a wide one, a walk went off its edge.
    const near = Math.max(1, 1600 / size[0]);
    cam.v = (cam.v || 0) + ((to - cam.x) * 0.16 * near ** 1.5 - (cam.v || 0)) * Math.min(1, dt * 0.9 * near);
    cam.x = clamp(cam.x + cam.v * dt, 0, room);
    cam.y = Math.sin(kit.t * 0.037) * 4;
  }

  async function begin(kit) {
    const { run, rec, layer } = kit;
    const place = (kit.place = screensaverPlaces[kit.kind](kit));
    kit.wide = Math.max(place.wide || 0, kit.size[0]);
    place.camera ??= camera;
    if (place.world !== false) kit.world = screensaverPaint.world(rec, kit.seed, place.world || {});
    if (kit.world && screensaverScene.hold) kit.world.hold(...screensaverScene.hold);
    kit.world?.step(0, 0, kit.size, place.line);
    if (!(await painted(kit))) return;
    if (rec.who !== "none" && place.spots) kit.guest = screensaverPaint.guest(kit);
    loop(kit);
    //: A lost context is back: its pictures one by one, and no frame till the last is there. Both are lost together as a
    //: rule and come back one after the other, so the second one's return does it.
    let turn = 0;
    const remake = async () => {
      if (kit.stages.some((stage) => stage.lost)) return;
      const mine = (turn += 1);
      kit.remaking = true;
      kit.pictures = {};
      const drew = kit.stages.every((stage) => !stage.lost) && (await painted(kit));
      if (mine !== turn) return; // lost again meanwhile: the later one finishes
      kit.remaking = false;
      if (drew) {
        kit.guest?.again();
        if (run.quiet) kit.once(0.016);
      }
      kit.go();
    };
    kit.back.onback = kit.front.onback = remake;
    //: One pass asks the stages for all they draw with; the scene is ready when the driver has made it.
    for (const stage of kit.stages) await stage.drawn?.();
    if (!run.on) return;
    kit.once(0);
    for (const stage of kit.stages) await stage.caughtUp?.(() => kit.once(0));
    if (!run.on) return;
    layer.dataset.ready = "1";
    clock(kit);
    //: A still is the place a while in: things have had time to be somewhere.
    if (run.quiet) for (let i = 0; i < 40; i += 1) kit.world?.step((kit.t += 1), 1, kit.size, place.line);
    kit.once(run.quiet ? 0.016 : 0);
    if (run.quiet) kit.once(0.016);
    kit.go();
  }

  //: The browser's own hands on a scene: at rest, unseen, gone. `kit` has what is to be stopped.
  function handle(kit, begun, gone) {
    const { run } = kit;
    const halt = (keep) => {
      run.drop(keep);
      kit.halt?.();
      run.ends.splice(0).reverse().forEach((fn) => fn());
    };
    return {
      kit,
      ready: begun,
      rest() {
        run.quiet = true;
        halt("clock");
        run.rests.splice(0).forEach((fn) => fn());
      },
      wake(on) {
        if (!on) kit.halt?.();
        else kit.go?.();
        kit.woke?.(on);
        for (const [name, one] of [...run.due]) {
          clearTimeout(one.id);
          one.id = 0;
          if (on) run.later(name, 1000, one.fn);
        }
      },
      stop() {
        run.on = false;
        halt();
        gone();
        if (screensaverScene.now === kit) screensaverScene.now = null;
      },
    };
  }

  //: Answers what ends it.
  const watchSize = (view, fn) => {
    const seen = new ResizeObserver(fn);
    seen.observe(view);
    return () => seen.disconnect();
  };
  //: A battery saver is made for the size it starts at: a turned phone or another window gets a new one, once the size has
  //: settled. It had stayed as it was, its time off the side of a narrower window. `fits`: one that sees to it itself.
  const SETTLE_MS = 400;
  function saverStarts(kit, saver) {
    const { view, run, layer } = kit;
    const sizeNow = () => `${view.clientWidth} ${view.clientHeight}`;
    let made = sizeNow();
    const again = () => {
      if (!run.on || kit.fits || sizeNow() === made || !view.clientWidth || !view.clientHeight) return;
      made = sizeNow();
      run.drop("strength");
      kit.gone?.();
      Object.assign(kit, { gone: null, placed: null, fading: null, woke: null });
      view.replaceChildren();
      saver(kit);
    };
    const sized = watchSize(view, () => { if (sizeNow() !== made) run.later("sized", SETTLE_MS, again); });
    const begun = Promise.resolve(saver(kit)).then(() => { layer.dataset.ready = "1"; });
    return handle(kit, begun, () => { sized(); kit.gone?.(); });
  }

  function screensaverScene(layer, rec, how = {}) {
    const run = running(how);
    layer.dataset.kind = rec.scene;
    if (rec.size) layer.dataset.size = rec.size;
    const view = how.view || piece("div", "view");
    if (!how.view) {
      view.setAttribute("aria-hidden", "true");
      layer.prepend(view);
    }
    //: A battery saver has no canvas behind and before, no frames and no world: only what it puts there itself.
    const saver = screensaverPaint.savers?.[rec.scene];
    if (saver) {
      const kit = { layer, view, rec, run, pace: { frames: 0, ms: 0 }, tint: tintFor(rec) };
      screensaverScene.now = kit;
      return saverStarts(kit, saver);
    }
    const canvases = how.canvases || (run.behind ? ["back"] : ["back", "front"]).map((name) => piece("canvas", name));
    if (!how.canvases) view.append(...canvases);
    const kit = kitFor(layer, view, rec, run, canvases);
    kit.kind = rec.scene;
    const was = screensaverScene.now;
    const resized = () => {
      const before = String(kit.size);
      kit.measure();
      //: Its first call only says the size it was made at: a still place would be drawn again for nothing.
      if (kit.place && String(kit.size) === before) return;
      if (kit.place) kit.wide = Math.max(kit.place.wide || 0, kit.size[0]);
      if (run.quiet) kit.once?.();
      kit.read = kit.readClock;
    };
    screensaverScene.now = run.behind ? was : kit;
    const begun = begin(kit);
    //: A thread of its own has nothing to watch: the page says when its size is another (`resized`).
    const sized = how.view ? null : watchSize(view, resized);
    const made = handle(kit, begun, () => {
      sized?.();
      for (const stage of kit.stages) stage.stop();
    });
    return Object.assign(made, { resized });
  }

  //: **A place behind the page**, drawn there (bg-art-scenes.js) or in a thread of its own (screensaver-worker.js). `seen`
  //: is given the picture, small, as bytes, and says the curve it is shown through; `flat` is told the curve where the
  //: stage has none. Asked again now and then: the hour turns, and the page's own colours can change under it. It is ready
  //: when it has been drawn with the first. `alone`: nothing is over it, and it is shown as it is painted.
  const [LOOK_MS, PROBE] = [300000, [96, 54]];
  screensaverScene.behind = (layer, rec, how, { seen, flat }) => {
    const scene = screensaverScene(layer, rec, { ...how, behind: true });
    const { kit } = scene;
    const { run } = kit;
    kit.lean = { x: 0, to: 0 };
    let [curve, alone] = [null, Boolean(how.alone)];
    const tone = (to) => {
      if (kit.back.toned) kit.stages.forEach((stage) => stage.toned(to && new Float32Array(to)));
      else flat(to);
    };
    const look = () => new Promise((done) => {
      kit.read = async () => {
        const data = await kit.back.glimpse(...PROBE);
        const found = run.on && data && (await seen(data));
        if (!run.on || !found) return void done();
        curve = found;
        if (!alone) tone(curve);
        //: The first time the card has the curve to make: the scene is shown when it has been drawn with it.
        Promise.resolve(kit.back.caughtUp?.(() => kit.once())).then(done);
      };
      if (run.quiet || !curve) kit.once();
      run.later("strength", LOOK_MS, look);
    });
    return Object.assign(scene, {
      ready: scene.ready.then(() => (run.on ? look() : undefined)),
      lean(to) { kit.lean.to = to; },
      alone(on) {
        alone = on;
        if (!curve) return;
        tone(on ? null : curve);
        if (run.quiet) kit.once();
      },
    });
  };
  //: One picture of a place onto `canvas`, for a grid of them: drawn small, out of sight, nobody in it, and let go.
  screensaverScene.picture = async (canvas, scene, { hour = "auto", sky = "fair" } = {}) => {
    const layer = Object.assign(document.createElement("div"), { className: "screensaver screensaver-aside" });
    document.body.append(layer);
    const usual = { hour, colours: "look", moves: "usual", who: "none", time: false };
    const was = screensaverScene.now;
    Object.assign(screensaverScene, { hold: [sky], seed: 20261222 });
    const drawn = screensaverScene(layer, { ...usual, scene }, { small: true });
    Object.assign(screensaverScene, { hold: null, seed: 0, now: was });
    try {
      await drawn.ready;
      //: Read in the turn it is drawn in: the canvas is empty again after it.
      drawn.kit.once(0.016);
      const ctx = canvas.getContext("2d");
      for (const one of layer.querySelectorAll("canvas")) ctx.drawImage(one, 0, 0, canvas.width, canvas.height);
    } finally {
      drawn.stop();
      layer.remove();
    }
  };
  window.screensaverPlaces ??= {};
  Object.assign(window, { screensaverScene });
})();
