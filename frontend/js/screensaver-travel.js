// screensaver-travel.js: ground that goes on (L-general-5600). A scene that travels has no end to its land: what stands at
// a place along the way is worked out from the scene's seed and that place's number, so it is there again on the way back,
// and it is made well outside the view, so nothing comes or goes on screen. Every row of things has one depth, `far` (1 is
// the ground the companion walks on, less is further off, more is nearer), and moves with the camera by that much.
(() => {
  const { dice, clamp, ease } = screensaverPaint;
  const stir = (a, b) => {
    let h = Math.imul(a ^ b, 0x9e3779b1);
    h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
    return (h ^ (h >>> 13)) >>> 0;
  };
  const word = (name) => [...name].reduce((h, c) => (Math.imul(h, 31) + c.charCodeAt(0)) | 0, 7);
  //: The half of a view that is 1600 wide: a far row and the ground agree on their place at the middle of it.
  const HALF = 800;
  //: What was made for a number, kept while it is near; made again, the same, when it is asked for later.
  function kept(make, most = 90) {
    const have = new Map();
    return (i) => {
      if (!have.has(i)) {
        if (have.size >= most) have.delete(have.keys().next().value);
        have.set(i, make(i));
      }
      return have.get(i);
    };
  }

  //: `kinds` are the stretches of country along the way (a wood, a clearing, a stream), each `long` units; all of them pass
  //: before one comes again, in another order each time. `first` is the one the place opens on (a small picture's); `home`,
  //: `[kind, n]`, is a kind it opens on and comes back to at every n-th.
  screensaverPaint.travel = (kit, { kinds = ["plain"], long = [1600, 2600], first = "", home = null } = {}) => {
    const rolls = (key, i = 0) => dice(stir(stir(kit.seed | 0, word(key)), i) || 1);
    const mean = (long[0] + long[1]) / 2;
    const edge = (i) => i * mean + rolls("edge", i).of(-1, 1) * (long[1] - long[0]) / 4;
    const shuffled = (b) => {
      const roll = rolls("order", b);
      const bag = [...kinds];
      for (let i = bag.length - 1; i > 0; i -= 1) {
        const j = Math.floor(roll() * (i + 1));
        [bag[i], bag[j]] = [bag[j], bag[i]];
      }
      return bag;
    };
    const order = kept((b) => {
      const bag = shuffled(b);
      if (!b && first) return [first, ...bag.filter((kind) => kind !== first)];
      if (bag.length > 1 && bag[0] === shuffled(b - 1).at(-1)) bag.push(bag.shift());
      return bag;
    });
    const stretch = kept((i) => {
      const at = home ? i - Math.floor(i / home[1]) - 1 : i;
      const b = Math.floor(at / kinds.length);
      const [from, to] = [edge(i), edge(i + 1)];
      const kind = home && i % home[1] === 0 ? home[0] : order(b)[at - b * kinds.length];
      return { i, kind, from, to, mid: (from + to) / 2 };
    });
    //: The stretch of country at a place on the ground, or at one of a further row (what is seen with it).
    const country = (x, far = 1) => {
      const at = (x - HALF) / far + HALF;
      let i = Math.floor(at / mean);
      while (at < stretch(i).from) i -= 1;
      while (at >= stretch(i).to) i += 1;
      return stretch(i);
    };

    //: Things at one depth: `make(roll, x, stretch, i)` lists those of the `step` units from `x`, each with its own `x` in the
    //: row's measure; `reach` is how far one may stick out past its place.
    function row(key, { far = 1, step = 400, reach = 800, make }) {
      const chunk = kept((i) => {
        const x = i * step;
        const own = (make(rolls(key, i), x, country(x + step / 2, far), i) || []).filter(Boolean);
        own.forEach((one, n) => { one.id = `${key} ${i} ${n}`; });
        return own;
      });
      const over = (from, to) => {
        const out = [];
        for (let i = Math.floor((from - reach) / step); i <= Math.floor((to + reach) / step); i += 1) out.push(...chunk(i));
        return out;
      };
      return {
        far,
        near: (from, to) => over(from, to).filter((one) => one.x >= from && one.x <= to),
        each(draw) {
          const s = kit.cam.x * far;
          for (const one of over(s, s + kit.size[0])) draw(one, one.x - s);
        },
      };
    }

    //: What a stretch of country has one of (a wreck, a camp, a stream): `make(roll, stretch)` lists it.
    function marks(key, make, reach = 1200) {
      const chunk = kept((i) => {
        const own = (make(rolls(key, i), stretch(i)) || []).filter(Boolean);
        own.forEach((one, n) => { one.id = `${key} ${i} ${n}`; });
        return own;
      });
      const over = (from, to) => {
        const out = [];
        for (let i = country(from - reach).i; i <= country(to + reach).i; i += 1) out.push(...chunk(i));
        return out;
      };
      return {
        far: 1,
        near: (from, to) => over(from, to).filter((one) => one.x >= from && one.x <= to),
        each(draw) { for (const one of over(kit.cam.x, kit.cam.x + kit.size[0])) draw(one, one.x - kit.cam.x); },
      };
    }

    //: Ground, in painted pieces that run into each other: every piece starts and ends at the same height, and its last
    //: `lap` units fade (`feather`) over the next one. `rise(kind, u)` is how high it stands at `u` along the picture;
    //: `turned: false` for pieces that may not be seen in a mirror.
    function land(key, { far = 1, wide, lap = 160, kinds: pieces, pick, turned = true, rise = () => 0 }) {
      const step = wide - lap;
      const chosen = (i) => {
        const roll = rolls(key, i);
        const kind = pick?.(roll, country(i * step + wide / 2, far), i) || roll.pick(pieces);
        return { i, kind, flip: turned && roll() < 0.5, x: i * step };
      };
      const piece = kept(chosen);
      return {
        far,
        piece,
        each(draw) {
          const s = kit.cam.x * far;
          for (let i = Math.floor((s - wide) / step); i <= Math.floor((s + kit.size[0]) / step); i += 1) {
            const sx = i * step - s;
            if (sx < kit.size[0] && sx + wide > 0) draw(piece(i), sx);
          }
        },
        at(x) {
          const one = piece(Math.floor(x / step));
          const u = x - one.x;
          return rise(one.kind, one.flip ? wide - u : u);
        },
      };
    }

    //: What goes by on its own business: it comes in at an edge and is gone past one, at its own speed in its own row, so
    //: the camera's going is not its going. `draw(paint)` gives its place on the screen, which way it goes and its age.
    function passer({ far = 1, gap, speed, room = 300, when = () => true, start = () => ({}) }) {
      const { roll } = kit;
      let [next, own] = [kit.t + roll.of(gap[0] * 0.3, gap[1]), null];
      const begin = () => {
        const s = kit.cam.x * far;
        const v = roll.of(...speed) * (roll() < 0.5 ? 1 : -1);
        const left = v > (kit.cam.v || 0) * far; // it has to come into the view, not fall behind it
        return { v, way: Math.sign(v), at: kit.t, x: left ? s - room : s + kit.size[0] + room, ...start(kit) };
      };
      return {
        get on() { return Boolean(own); },
        soon() { next = kit.t; },
        draw(paint) {
          if (!own && kit.t >= next) {
            if (!when(kit)) return void (next = kit.t + 6);
            own = begin();
          }
          if (!own) return;
          const age = kit.t - own.at;
          const x = own.x + own.v * age - kit.cam.x * far;
          if (x < -room - 2 || x > kit.size[0] + room + 2 || age > 400) {
            own = null;
            next = kit.t + roll.of(...gap);
          } else paint(x, own, age);
        },
      };
    }

    //: What there is to do near the companion now: `find(from, to)` lists it (the same things for the same places).
    const spots = (place, find) => Object.defineProperty(place, "spots", {
      enumerable: true,
      get() {
        const x = kit.guest?.x ?? kit.cam.x + HALF;
        return find(x - 420, x + 1500);
      },
    });
    return { rolls, country, row, marks, land, passer, spots };
  };

  //: A picture's two sides let go, so the next piece of ground takes over from it.
  screensaverPaint.feather = (ctx, w, h, wide = 80) => {
    ctx.globalCompositeOperation = "destination-out";
    for (const [from, to] of [[0, wide], [w, w - wide]]) {
      const g = ctx.createLinearGradient(from, 0, to, 0);
      g.addColorStop(0, "#000");
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.fillRect(Math.min(from, to) - 1, -4, wide + 2, h + 8);
    }
    ctx.globalCompositeOperation = "source-over";
  };
  //: 1 in the middle of a piece and 0 over its last `lap` units, so its ends meet the next one's.
  screensaverPaint.inner = (u, wide, lap = 160, soft = 320) => ease(lap, lap + soft, u) * ease(wide - lap, wide - lap - soft, u);
  //: Where a picture goes, turned over sideways if the thing is.
  screensaverPaint.box = (flip, x, y, w, h) => (flip ? [x + w, y, -w, h] : [x, y, w, h]);
  //: What hangs: the whole picture, stiff, turned by `a` about the middle of its top, which stays at (`x`, `y`).
  screensaverPaint.hang = (stage, pic, name, x, y, w, h, a, tint, alpha = 1) => stage.sprite({ picture: pic, name }, [0, 0, 1, 1], x - Math.sin(a) * h / 2, y + Math.cos(a) * h / 2, w, h, a, tint, alpha);
  //: Going on for good (`place.endless`), or up and down a long place (`place.strolls`): alone at a walk's pace that comes and
  //: goes a little, or after the companion.
  screensaverPaint.onward = (kit, dt) => {
    const { cam, guest, place, size } = kit;
    const goal = guest && guest.x + guest.facing * size[0] * 0.05 - size[0] * (place.keep || 0.5) + Math.sin(kit.t * 0.05) * Math.min(40, size[0] * 0.03);
    const room = place.endless ? Infinity : Math.max(0, kit.wide - size[0]);
    const inside = (x) => (place.endless ? x : clamp(x, 0, room));
    if (cam.fresh === undefined) cam.x = inside(guest ? goal : place.from || 0);
    cam.fresh = false;
    if (cam.x > room - 60) cam.way = -1;
    else if (!place.endless && cam.x < 60) cam.way = 1;
    const near = Math.max(1, 1600 / size[0]);
    const want = guest ? (inside(goal) - cam.x) * 0.16 * near ** 1.5 : (cam.way || 1) * (place.going || 15) * kit.speed * (0.85 + 0.15 * Math.sin(kit.t * 0.031));
    cam.v = (cam.v || 0) + (want - (cam.v || 0)) * clamp(dt * 0.9 * (guest ? near : 1));
    cam.x = inside(cam.x + cam.v * dt);
    cam.y = Math.sin(kit.t * 0.037) * 4;
  };
})();
