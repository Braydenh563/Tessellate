// screensaver-companion.js: the companion in a screensaver's place (L-general-4650): the app's own figure, borrowed from
// its perch as the large view borrows it, with a day of its own. The place says where it can go and what there is to do
// (`spots`); a small planner picks the next by the hour, the weather and what it did last, walks there with its own
// stride and does the app's own acts (avatars-acts.js). It is lit by the place's light, throws a shadow, and its picture
// is what the water gives back. Nothing here draws a character.
(() => {
  const { clamp, ease } = screensaverPaint;
  //: The figure's own box (`.nm-viewer-figure`): 141 by 229 with its feet, or its seat, 224 down.
  const [BOX_W, FEET] = [141, 224];
  const STRIDE = 62; // units a second at full size
  //: How long it stays with nothing to do between two things, by how much is to move.
  const PAUSE_S = { calm: [30, 70], usual: [9, 26], lively: [3, 9] };
  //: Whose figure: "" is the companion chosen in Appearance.
  const seedOf = (rec) => ({ atlas: "Atlas", me: window.userMarkSeed?.() || "You" })[rec.who] || "";
  const buddyNow = () => document.getElementById("nm-buddy");

  //: The companion itself, brought in from its perch; `guest` is another figure than the one chosen in Appearance (or
  //: one for a screen that has none), drawn on the same element and gone with the scene.
  function borrow(figure, guest) {
    if (guest || !buddyNow()) {
      nmb.guest = guest || "Atlas";
      syncNameMarkBuddy();
    }
    const buddy = buddyNow();
    buddy?.classList.remove("nmb-away");
    const home = buddy && nameMarkBuddyVisit(figure);
    if (!home) return null;
    //: Still on its way in to its perch (just unlocked, or out of sight on this page): that entrance climbs out from
    //: behind the window's bar, cut at the bar's line, and played here it cut the figure itself. It is here already;
    //: the way in is owed for when it goes back.
    const owed = nmb.away && !nmb.guest;
    nmb.away = false;
    if (nmb.anim?.playState === "running") nmb.anim.finish();
    //: The scene says what it does and when, so the large view's own beat is off; `room` is what a lie-down asks for.
    Object.assign(nmb.visit, { staged: true, room: true });
    clearTimeout(nmb.timer);
    //: The visit makes the lock no cover for the companion; its flag is read now, not on the next perch check.
    AvatarKit.nameMarkBuddyCoverCheck();
    settle(buddy, "stand");
    return { buddy, home, owed };
  }
  function giveBack({ buddy, home, owed }) {
    buddy.classList.remove("nmb-walking");
    delete buddy.dataset.turn;
    home();
    if (owed) {
      nmb.away = true;
      buddy.classList.add("nmb-away");
      if (!nmb.absent) AvatarKit.nameMarkBuddyAppear(buddy);
    }
    if (nmb.guest) {
      nmb.guest = "";
      syncNameMarkBuddy();
    }
    //: The lock is a cover again the moment the companion is back on its perch.
    AvatarKit.nameMarkBuddyCoverCheck();
  }
  function settle(buddy, pose, legs = "") {
    if (nmb.pose === pose && nmb.legs === legs) return;
    nmb.pose = pose;
    buddy.dataset.legs = nmb.legs = legs;
    buddy.dataset.pose = pose;
  }
  //: A figure of its own for a scene at rest and the pictures in Settings: no loops. A figure's stylesheet ones are gated
  //: on `.nm-live` (characters-lazy.css, atlas-lazy.css); Atlas's own by script ask `atlasMotionOK`, which `data-still` answers.
  function stand(figure, seed) {
    figure.replaceChildren(characterFor(seed).figure());
    figure.querySelectorAll(".nm-live").forEach((el) => el.classList.remove("nm-live"));
    figure.querySelectorAll(".atl-figure-box").forEach((box) => (box.dataset.still = "1"));
  }

  //: **Its picture**, for the water: the figure's parts with their own computed paint, in an SVG the browser draws. In
  //: slices between frames; a pose that has moved on meanwhile is only a little late.
  const PAINT = ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "opacity", "transform", "transform-origin", "transform-box", "translate", "rotate", "scale", "display", "visibility", "clip-path", "mask", "d", "stop-color", "stop-opacity"];
  const BOXES = ["position", "left", "top", "right", "bottom", "width", "height", "background", "border-radius", "z-index", "overflow", "margin"];
  async function picture(figure, on) {
    const copy = figure.cloneNode(true);
    const [from, to] = [figure, copy].map((el) => [el, ...el.querySelectorAll("*")]);
    const rules = [];
    let t = performance.now();
    for (let i = 1; i < from.length; i += 1) {
      if (performance.now() - t > 3) {
        await new Promise((go) => afterFrames(go, 1));
        if (!on()) return null;
        t = performance.now();
      }
      const cs = getComputedStyle(from[i]);
      const own = from[i] instanceof SVGElement && from[i].localName !== "svg" ? PAINT : [...PAINT, ...BOXES];
      to[i].removeAttribute("style");
      to[i].setAttribute("data-f", i);
      rules.push(`[data-f="${i}"]{${own.map((name) => `${name}:${cs.getPropertyValue(name)}`).join(";")}}`);
    }
    copy.removeAttribute("style");
    copy.setAttribute("data-f", "0");
    rules.push(`[data-f="0"]{position:absolute;left:${BOX_W / 2}px;top:0;width:${BOX_W}px;height:229px}`);
    copy.querySelectorAll("title, button").forEach((el) => el.remove());
    const words = new XMLSerializer().serializeToString(copy);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${BOX_W * 2}" height="240"><style>${rules.join("").replace(/&/g, "&amp;").replace(/</g, "&lt;")}</style><foreignObject width="100%" height="100%">${words}</foreignObject></svg>`;
    const image = new Image();
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
    await image.decode();
    const canvas = Object.assign(document.createElement("canvas"), { width: BOX_W * 2, height: 240 });
    canvas.getContext("2d").drawImage(image, 0, 0);
    return canvas;
  }

  //: One figure's colours by the light where it stands: the same sums the painted layers get, each colour by its own.
  function lamp(view, figure, name) {
    const box = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    box.setAttribute("class", "screensaver-light");
    box.innerHTML = '<filter x="-100%" y="-100%" width="300%" height="300%" color-interpolation-filters="sRGB"><feColorMatrix type="matrix"/></filter>';
    view.append(box);
    const matrix = box.querySelector("feColorMatrix");
    box.firstChild.id = name;
    figure.style.filter = `url("#${name}")`;
    let was = [];
    return (lit) => {
      if (lit.every((v, i) => Math.abs(v - (was[i] ?? 9)) < 0.02)) return;
      was = lit;
      const [r, g, b] = lit.map((v) => v.toFixed(3));
      matrix.setAttribute("values", `${r} 0 0 0 0 0 ${g} 0 0 0 0 0 ${b} 0 0 0 0 0 1 0`);
    };
  }

  //: Whose figure stands there: the companion itself, brought in, or one of its own where nothing may move.
  function lend(kit, figure) {
    const { rec, run } = kit;
    const seed = seedOf(rec) || buddyNow()?.dataset.seed || "Atlas";
    const lent = run.quiet || run.preview ? null : borrow(figure, seedOf(rec));
    if (!lent) stand(figure, seed);
    else {
      run.ends.push(() => {
        nameMarkBuddyAct("", 0);
        giveBack(lent);
      });
      run.rests.push(() => stand(figure, seed));
      //: Atlas's own rest is held whatever its setting while the scene is up; its file may come later.
      const rest = globalThis.atlasTailCalm?.rest;
      if (rest) {
        const was = rest.shed;
        rest.shed = true;
        run.ends.push(() => {
          rest.shed = was;
          //: What ends a scene is an input that no other part of the page hears: said here, or each start's figure was kept
          //: in memory by its tail's waker (963 nodes) until the next one.
          rest.stir?.();
        });
      }
    }
    return lent?.buddy;
  }

  //: What the place can ask of it (`act`, `look`, `again`); returned: its picture for the water, taken in a moment.
  function hands(kit, guest, buddy) {
    const { run, view, place } = kit;
    const { figure } = guest;
    const can = (act) => {
      const spec = AvatarKit.NAME_MARK_BUDDY_ACTS[act];
      return Boolean(spec) && !AvatarKit.nameMarkBuddyActOff?.(act) && (!spec.atlas || nameMarkBuddyHasAtlas(buddy));
    };
    guest.act = (names, secs = 7) => {
      const act = [].concat(names).find(can);
      if (!act || !buddy) return "";
      nameMarkBuddyAct(act, secs * 1000);
      guest.doing = act;
      snap(900);
      return act;
    };
    //: Its eyes on something in the scene, in units.
    guest.look = (x, y) => {
      if (!buddy || guest.walking || ["nap", "lie"].includes(nmb.act)) return;
      const unit = kit.unit;
      const box = view.getBoundingClientRect();
      nameMarkBuddyAim([box.left + x * unit, box.top + y * unit]);
      clearTimeout(guest.gaze);
      guest.gaze = setTimeout(() => nameMarkBuddyRelease(), 4000);
    };
    function snap(ms) {
      if (!place.mirror || !buddy) return;
      run.later("shot", ms, async () => {
        if (guest.taking) return;
        guest.taking = true;
        const canvas = await picture(figure, () => run.on).catch(() => null);
        guest.taking = false;
        if (canvas && run.on) guest.shot = kit.back.picture(canvas, guest.shot);
      });
    }
    guest.again = () => {
      guest.shot = null;
      snap(200);
    };
    return snap;
  }

  //: Its day; returned: a frame of it.
  function planner(kit, guest, buddy, snap) {
    const { rec, place, world, roll } = kit;
    let [to, wait, wake, asked] = [null, roll.of(2, 5), 0, 0];

    //: **What next**: every spot that suits the hour and the weather has a weight; the one it is at has none, the last
    //: few little. What it did first tonight is as likely as anything to be what it does last.
    function choose() {
      const open = place.spots.map((spot) => {
        const suits = typeof spot.when === "function" ? spot.when(world, guest) : 1;
        const ago = guest.done.lastIndexOf(spot.id);
        const fresh = spot === guest.spot ? 0 : ago < 0 ? 1.6 : clamp((guest.done.length - ago) / 5, 0.12, 1);
        const on = place.endless && spot.x < guest.x ? 0.3 : 1; // a road that goes on is for going on along
        return Math.max(0, suits) * fresh * on * roll.of(0.7, 1.3);
      });
      let left = roll() * open.reduce((a, b) => a + b, 0);
      return place.spots[open.findIndex((one) => (left -= one) <= 0 && one > 0)] || null;
    }
    function leave() {
      guest.spot?.off?.(kit, guest);
      if (nmb.act) nameMarkBuddyAct("", 0);
      settle(buddy, "stand");
      guest.doing = "";
    }
    function go(spot) {
      leave();
      to = spot;
      guest.walking = Math.abs(spot.x - guest.x) > 6;
      if (!guest.walking) return arrive();
      guest.facing = spot.x > guest.x ? 1 : -1;
      AvatarKit.nameMarkBuddyWay(buddy, guest.facing > 0 ? "1" : "-1");
      buddy.dataset.turn = guest.facing > 0 ? "r" : "l";
      buddy.classList.add("nmb-walking");
      nmb.tempoNow?.();
      snap(700);
    }
    function arrive() {
      const spot = to;
      guest.walking = false;
      buddy.classList.remove("nmb-walking");
      delete buddy.dataset.turn;
      guest.spot = spot;
      to = null;
      guest.done.push(spot.id);
      if (guest.done.length > 24) guest.done.shift();
      const secs = roll.of(...(spot.secs || [8, 16]));
      if (spot.pose) settle(buddy, spot.pose, spot.legs || "");
      if (spot.face) AvatarKit.nameMarkBuddyWay(buddy, spot.face > 0 ? "1" : "-1");
      if (spot.acts) guest.act(typeof spot.acts === "function" ? spot.acts(world) : spot.acts, secs);
      spot.on?.(kit, guest, secs);
      snap(900);
      wake = world.time + secs;
      wait = secs + roll.of(...PAUSE_S[rec.moves]);
      guest.since = world.time;
    }
    //: Rain on a spot in the open sends it to one under cover, now rather than when it is done.
    function weatherwise() {
      if (world.rain + world.snow * 0.5 < 0.25 || !guest.spot || guest.spot.dry || to) return;
      const dry = place.spots.filter((spot) => spot.dry);
      if (dry.length) go(roll.pick(dry));
    }

    return (t, dt) => {
      if (guest.walking) {
        const goal = to.x;
        const pace = STRIDE * guest.size * 1.15 * (world.rain > 0.3 ? 1.35 : 1);
        const by = Math.sign(goal - guest.x) * pace * dt;
        if (Math.abs(goal - guest.x) <= Math.abs(by)) {
          guest.x = goal;
          arrive();
        } else guest.x += by;
      } else {
        wait -= dt;
        if (guest.spot?.live) guest.spot.live(kit, guest, t, dt);
        if (wake && t > wake) {
          wake = 0;
          if (nmb.act) nameMarkBuddyAct("", 0);
          guest.doing = "";
        }
        if (wait <= 0) {
          const spot = choose();
          if (spot) go(spot);
          else wait = 8;
        }
      }
      if (t - asked > 4) {
        asked = t;
        weatherwise();
      }
    };
  }

  function shades(kit, guest) {
    const { world } = kit;
    //: On the ground under it: a soft dark where it stands, and a longer one away from a low sun.
    guest.shadow = (stage, { alpha = 0.42, lean = true } = {}) => {
      if (guest.hidden) return;
      const [x, y] = [guest.x - kit.cam.x, guest.y - kit.cam.y];
      const s = guest.size;
      const lying = ["lie"].includes(nmb.act) ? 1.7 : 1;
      stage.sprite(kit.sheet, kit.cells.glow, x, y - 1, 118 * s * lying, 24 * s, 0, [0.02, 0.03, 0.06], alpha);
      stage.sprite(kit.sheet, kit.cells.glow, x, y - 1, 62 * s * lying, 11 * s, 0, [0.02, 0.03, 0.06], alpha);
      const lampAt = world.night > 0.6 ? world.moon : world.sun;
      const strong = world.sky.sun[2] * ease(0, 0.1, lampAt.up);
      if (!lean || strong < 0.05) return;
      const side = x > lampAt.x ? 1 : -1;
      const long = clamp(0.35 / Math.max(0.12, lampAt.up), 0.5, 2.6);
      stage.sprite(kit.sheet, kit.cells.glow, x + side * 58 * s * long, y + 3 * s, 190 * s * long, 22 * s, side * 0.03, [0.02, 0.03, 0.08], alpha * strong * 0.8);
    };
    //: Upside down under its feet: drawn by the place over its water, broken by the same wind.
    guest.reflect = (stage, { alpha = 0.6, dim = 0.8, drop = 0 } = {}) => {
      if (!guest.shot || guest.hidden) return;
      const s = guest.size;
      const [w, h] = [BOX_W * 2 * s, 240 * s];
      stage.layer(guest.shot, [guest.x - kit.cam.x - w / 2, guest.y - kit.cam.y + drop - (240 - FEET) * s, w, h], { flip: 1, alpha, dim, ripple: [0.05, 0, 0.05], season: false });
    };
  }

  //: `kit` is the scene's own (screensaver.js): the view, the world, the camera, the place.
  screensaverPaint.guest = function (kit) {
    const { run, view, place, world } = kit;
    const figure = Object.assign(document.createElement("span"), { className: "nm-viewer-figure screensaver-figure" });
    const at = place.start?.() || { x: kit.wide * 0.5 };
    const guest = { figure, x: at.x, y: 0, size: 1, spot: null, walking: false, doing: "", facing: 1, shot: null, since: 0, done: [], hidden: false };
    kit.front.canvas.before(figure);
    const light = lamp(view, figure, `screensaver-light-${kit.seed}`);
    const buddy = lend(kit, figure);
    const snap = hands(kit, guest, buddy);
    const day = planner(kit, guest, buddy, snap);
    shades(kit, guest);
    guest.frame = (t, dt) => {
      if (buddy && !run.quiet) day(t, dt);
      const ground = place.ground(guest.x, guest);
      const spot = !guest.walking && guest.spot;
      const seat = spot && spot.y !== undefined ? (typeof spot.y === "function" ? spot.y() : spot.y) : ground.y;
      guest.y += (seat - guest.y) * (guest.y ? Math.min(1, dt * 7) : 1);
      guest.size = ground.size;
      guest.tilt = ground.tilt || 0;
      const lit = place.lightOn?.(guest) || world.lit([1, 1, 1], 0.72);
      light(lit.map((v) => clamp(0.16 + v * 0.86, 0.3, 1.12)));
      const { unit, cam } = kit;
      const k = guest.size * unit;
      const [px, py] = [(guest.x - cam.x) * unit, (guest.y - cam.y) * unit];
      figure.style.transform = `translate(${(px - BOX_W / 2).toFixed(2)}px, ${(py - FEET).toFixed(2)}px) rotate(${guest.tilt.toFixed(4)}rad) scale(${k.toFixed(4)})`;
    };
    return guest;
  };
})();
