//: **Thrown, and what can happen on the way** (INBOX 1301 D6, the owner:
//: "If I flick the companion near the top bar or top screen elements, I
//: want there to be the chance that the compainon an datlas will land up
//: there or catch the rop elements and/or climb on to them, or maybe eve
//: splat on the edge of the screen and slide down to land on a platform,
//: maybe even the chance to go off one side and come back on the other").
//: A lazy file (`companionThrow` in lazy-entries.js's LAZY_MODULES), fetched on the
//: first carry, so boot pays nothing for it; a let-go before it arrives is
//: a drop. The flight's physics (`nameMarkBuddyFlightStep`, INBOX 882, with its
//: feel, its landing spot and its settling) came here from avatars.js on
//: 2026-11-01 (audit AI23): only this file calls them. `companionThrowStep`
//: wraps each step and, the first time the
//: flight meets the top bar, a side of the window or a panel's top edge from
//: below, rolls once for what happens there:
//: - the top bar's underside, met going up: caught, it hangs there (`hang`);
//: - a panel's top edge, passed going up or reached at the top of the arc:
//:   caught by the hands, it hangs a moment, dips and climbs on (`climb`);
//: - a side, met fast: it splats flat against it, holds, and slides down to
//:   the first ledge under it or the floor (`splat`); faster still, it may go
//:   off that side and come back on the other (`wrap`);
//: - coming down just past a panel's end, a hand may catch its edge
//:   (`grab`); sliding off the end of one it landed on, it may catch the
//:   edge as it goes (`slip`): either way it hangs a moment and pulls itself
//:   up on to it (K12, the owner: "catch a higher or lower ui element and
//:   perch on that ... or nearly slip off a ui element but manage to grab on
//:   and pull itself up");
//: - otherwise the bounce it always had, and its landing on the first ledge
//:   or the floor under its path.
//: How long it hangs before pulling up is rolled too (`fate.ms`), so no two
//: catches are timed alike.
//: Then it settles into one of the postures its perch allows
//: (`companionThrowSettle`: sitting with its legs dangling or kicking,
//: lying down, a stretch, a swing from the bar). Every place it ends is the
//: drop's (`nameMarkBuddyThrowSpot`), so it never ends over a control.
//: Pure apart from `nameMarkBuddyThrow` and the three DOM helpers under it;
//: the rolls come from `rand`, seeded by `companionThrowSeed` (`nameMarkBuddyThrow.sweep` outside) in the sweep
//: (scratchpad/ui-sweeps/throwfates.js) and in tests/test_companion_throw_fates.py.
(() => {
  const COMPANION_THROW_ODDS = { hang: 0.55, climb: 0.45, wrap: 0.3, splat: 0.4, grab: 0.5, slip: 0.6 };
  //: The speed, px per ms, each needs where it meets the edge: a lob that
  //: barely reaches the bar is not caught, a nudge into a side does not splat.
  //: The bar was 0.35 and 0.4 odds: most throws to it bounced off (K12, the
  //: owner: "every time I throw the companion to the roof it just bounces off").
  const COMPANION_THROW_NEEDS = { hang: 0.2, splat: 0.9, wrap: 1.4, bonk: 0.45 };
  //: How far under an edge its hands still catch it at the top of the arc.
  const COMPANION_THROW_REACH = 26;
  //: How far past a panel's end a falling hand still catches its edge.
  const COMPANION_THROW_GRAB = 22;
  //: Flat against a side this long before it slides, at most this fast.
  const COMPANION_THROW_HOLD = 240;
  const COMPANION_THROW_SLIDE = 0.32;
  //: Hanging from the edge it caught before it pulls itself up: this, times
  //: 0.8 to 1.6 by a roll.
  const COMPANION_THROW_CLIMB_MS = 520;
  //: The catches it hangs from by its hands and pulls itself up out of.
  const COMPANION_THROW_PULLS = ["climb", "grab", "slip"];
  //: A seed for the rolls (0: `Math.random`); the sweep sets it.
  //: The sweep sets `.seed`; 0 is Math.random.
  const companionThrowSeed = { seed: 0 };

  //: Mulberry32: the same rolls for the same seed, in node and the browser.
  function companionThrowRng(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  //: One step of a throw, pure: `base` is the flight's own step, `world` its
  //: room plus `w` (its width, for going off a side), `hang` (its corner's y
  //: hanging under the top bar, null with no bar) and `climb` (from standing
  //: on a ledge down to hanging from that ledge's edge). `s.tried` keeps each
  //: contact rolled once; `s.fate` is what happened; `s.aim`, the release's
  //: choice (`companionThrowAim`), decides the contacts the rolls do without it.
  function companionThrowStep(s, dt, world, k, base, rand) {
    if (s.rest) return s;
    if (s.splat) return companionThrowSlide(s, dt, world, k);
    if (s.wrap) return companionThrowWrapOn(base(s, dt, { ...world, left: -Infinity, right: Infinity }, k), world, dt);
    const [p, room] = companionThrowLedges(s, dt, world, k, rand);
    const kk = p.sky && p.vy < 0 && k.lift ? { ...k, g: k.lift } : k;
    const n = companionThrowDown(p, companionThrowUp(p, companionThrowSide(p, base(p, dt, room, kk), world, rand), world, rand), world, rand);
    //: Gone up off the top: the bar is a bar again once it falls back past it.
    if (n.sky && n.vy > 0 && n.y > world.top) n.sky = false;
    companionThrowArrive(p, n, dt, world);
    if (n.rest && !n.fate) n.fate = { kind: n.on === "floor" ? "floor" : n.on ? "ledge" : "air" };
    if (n.rest && n.arrived) n.fate.arrive = n.arrived;
    return n;
  }

  //: **A ledge catches it only when it comes down slowly** (the owner: "I dont
  //: want it to always get caught ... on exactly what is above or below it").
  //: Falling on to one under `CATCH[0]` px per ms it lands; over `CATCH[1]` it
  //: passes in front of it; between, rolled once a ledge. Passing within
  //: `CATCH[2]` px of an end, it glances off outwards, slowed. The base step sees
  //: only the ledges that caught it. Gone up off the top: no top bar.
  const COMPANION_THROW_CATCH = [0.9, 1.6, 28];
  function companionThrowLedges(s, dt, world, k, rand) {
    const room = s.sky ? { ...world, top: -Infinity } : world;
    if (s.on || s.vy <= 0 || !world.ledges?.length) return [s, room];
    const vy = s.vy + k.g * dt;
    const foot = s.y + companionThrowLand.low(s.rot, world.of);
    const x = s.x + s.vx * dt;
    const [lo, hi, glance] = COMPANION_THROW_CATCH;
    let m = s;
    const keep = [];
    for (const l of world.ledges) {
      const key = `p${Math.round(l.left)},${Math.round(l.y)}`;
      const over = x >= l.left - glance && x <= l.right + glance;
      if (foot >= l.y || foot + vy * dt < l.y || !over || m.tried?.[key] === "catch") {
        keep.push(l);
        continue;
      }
      if (m.tried?.[key] === "pass") continue;
      const caught = vy <= lo || (vy < hi && rand() < (hi - vy) / (hi - lo));
      m = { ...m, tried: { ...m.tried, [key]: caught ? "catch" : "pass" } };
      if (caught) {
        keep.push(l);
        continue;
      }
      const left = x - l.left < l.right - x;
      if ((left ? x - l.left : l.right - x) < glance) m = { ...m, vx: m.vx + (left ? -0.5 : 0.5), vy: m.vy * 0.55 };
    }
    return [m, keep.length === world.ledges.length ? room : { ...room, ledges: keep }];
  }

  //: **How it comes down**, the release's roll (`s.arrive`): caught where it
  //: lands, a slide (off the end of a ledge, or a long skid),
  //: or a tumble: it trips over itself and goes down on its side the way it is going (`companionThrowLand.meet`), never a
  //: turn head over heels on the floor (L-general-3301: 360 degrees about its feet went through it). Writes `n` in place.
  function companionThrowArrive(s, n, dt, world) {
    //: Caught by a fate this step (hands on an edge, the bar, a corner): that holds.
    if (n.rest && n.fate) {
      n.skid = 0;
      return;
    }
    if (!n.on) n.skid = 0;
    if (n.arrive && !n.arrived && n.on && !s.on) {
      n.arrived = n.arrive;
      const l = n.on;
      //: The ledge's nearer end, if inside the window (past its side the wall held it there till the cap); else as on the floor.
      const end = l === "floor" ? 0 : n.x - l.left < l.right - n.x ? -(l.left > world.left) : +(l.right < world.right);
      const dir = end || Math.sign(n.vx) || 1;
      if (n.arrive === "slide") n.skid = { dir, left: end ? Infinity : 260 };
      if (n.arrive === "tumble") Object.assign(n, { trip: true, vx: dir * Math.max(Math.abs(n.vx), 0.22) });
    }
    if (n.skid && n.on) {
      n.vx = n.skid.dir * Math.max(Math.abs(n.vx), n.on === "floor" ? 0.3 : 0.42);
      n.skid = n.skid.left > dt ? { ...n.skid, left: n.skid.left - dt } : 0;
      n.rest = false;
    }
  }

  //: Met a side: off it and round to the other, flat against it, or the bounce.
  function companionThrowSide(s, n, world, rand) {
    const side = n.x <= world.left && s.x > world.left ? "l" : n.x >= world.right && s.x < world.right ? "r" : "";
    if (!side || s.tried?.side) return n;
    const tried = { ...s.tried, side: true };
    const speed = Math.abs(s.vx);
    const x = side === "l" ? world.left : world.right;
    //: Aimed into the corner: high up, wedged under the bar there; lower, flat
    //: against the side and down it into the bottom corner.
    if (s.aim === "corner" && n.y < world.top + 200 && Number.isFinite(world.hang) && world.wedge?.[side] !== false) return { ...n, tried, x, y: world.hang, vx: 0, vy: 0, rot: 0, rest: true, fate: { kind: "corner", side } };
    const aimed = { wrap: [1, 0], splat: [0, 1], corner: [0, 1] }[s.aim] || (s.aim ? [0, 0] : null);
    const [wrap, splat] = aimed || [speed >= COMPANION_THROW_NEEDS.wrap ? COMPANION_THROW_ODDS.wrap : 0, speed >= COMPANION_THROW_NEEDS.splat ? COMPANION_THROW_ODDS.splat : 0];
    const r = aimed ? 0.5 : rand();
    if (r < wrap) return { ...n, tried, x: side === "l" ? world.left - 1 : world.right + 1, vx: s.vx, wrap: side, fate: { kind: "wrap", side } };
    if (r < wrap + splat && !n.on) return { ...n, tried, x, vx: 0, vy: 0, rot: 0, splat: { side, hold: COMPANION_THROW_HOLD }, fate: { kind: s.aim === "corner" ? "corner" : "splat", side } };
    return { ...n, tried };
  }

  //: Going off a side: once wholly out of the window it is gone a moment
  //: (`COMPANION_THROW_GONE`, so at least two frames show it neither side),
  //: comes in at the other side, and flies on as before once wholly back in.
  //: Come to rest outside (a floor's grip, the flight's time), it is put back
  //: just inside.
  const COMPANION_THROW_GONE = 60;
  function companionThrowWrapOn(n, world, dt) {
    const m = { ...n };
    if ((m.wrap === "l" && m.x < world.left - world.w) || (m.wrap === "r" && m.x > world.right + world.w)) {
      m.gone = { from: m.wrap, left: COMPANION_THROW_GONE };
      m.wrap = "gone";
    } else if (m.wrap === "gone") {
      m.gone = { ...m.gone, left: m.gone.left - dt };
      if (m.gone.left <= 0) Object.assign(m, { x: m.gone.from === "l" ? world.right + world.w : world.left - world.w, wrap: "in" });
    } else if (m.wrap === "in" && m.x >= world.left && m.x <= world.right) m.wrap = null;
    if (m.rest) {
      m.x = Math.min(Math.max(m.x, world.left), world.right);
      m.wrap = null;
    }
    return m;
  }

  //: Flat against a side: held, then sliding down at no more than
  //: `COMPANION_THROW_SLIDE` until the first ledge under it or the floor.
  function companionThrowSlide(s, dt, world, k) {
    const n = { ...s, t: s.t + dt, hit: 0, bump: 0 };
    if (n.splat.hold > 0) return { ...n, splat: { ...n.splat, hold: n.splat.hold - dt } };
    const py = n.y;
    n.vy = Math.min(COMPANION_THROW_SLIDE, Math.max(0, n.vy) + k.g * 0.3 * dt);
    n.y += n.vy * dt;
    let land = null;
    for (const l of world.ledges || []) {
      if (py < l.y && n.y >= l.y && n.x >= l.left && n.x <= l.right && (!land || l.y < land.y)) land = l;
    }
    if (land || n.y >= world.floor) {
      n.y = land ? land.y : world.floor;
      n.on = land || "floor";
      n.hit = n.vy;
      n.rest = true;
    }
    return n;
  }

  //: Going up: the top bar caught, or a panel's top edge caught by the hands.
  function companionThrowUp(s, n, world, rand) {
    if (n.rest || n.splat || n.wrap || s.vy >= 0) return n;
    if (world.hang !== null && world.hang !== undefined && n.y <= world.top && s.y > world.top && !n.tried?.roof && !s.sky) {
      const tried = { ...n.tried, roof: true };
      const odds = s.aim ? +(s.aim === "hang") : COMPANION_THROW_ODDS.hang;
      if (-s.vy >= COMPANION_THROW_NEEDS.hang && (odds === 1 || rand() < odds)) return { ...n, tried, y: world.hang, vx: 0, vy: 0, rot: 0, rest: true, fate: { kind: "hang" } };
      //: Not caught, and thrown hard enough: the bar bonks it (INBOX 1696 v, `int.ceiling_bonk`; the desk's `BONK_FOR`):
      //: `bonk` is set for the step that met it, shown once by `nmb.throwBonk`.
      return -s.vy >= COMPANION_THROW_NEEDS.bonk ? { ...n, tried, bonk: true } : { ...n, tried };
    }
    let m = n;
    //: Going past an edge fast, its hands miss it.
    if (Math.hypot(s.vx, s.vy) > COMPANION_THROW_CATCH[1]) return m;
    for (const l of world.ledges || []) {
      const grip = l.y + world.climb;
      const key = `l${Math.round(l.left)},${Math.round(l.y)}`;
      if (m.x < l.left || m.x > l.right || m.tried?.[key]) continue;
      const passes = s.y >= grip && m.y < grip;
      const reaches = m.vy >= 0 && m.y >= grip && m.y - grip <= COMPANION_THROW_REACH;
      if (!passes && !reaches) continue;
      const tried = { ...m.tried, [key]: true };
      if (rand() < COMPANION_THROW_ODDS.climb) return companionThrowHold({ ...m, tried }, l, world, "climb", rand);
      m = { ...m, tried };
    }
    return m;
  }

  //: Coming down: off the end of the ledge it slid along (`slip`), or
  //: falling just past a ledge's end as its hands pass the edge (`grab`).
  function companionThrowDown(s, n, world, rand) {
    if (n.rest || n.splat || n.wrap) return n;
    const slid = s.on && s.on !== "floor" && !n.on ? s.on : null;
    if (slid) return rand() < COMPANION_THROW_ODDS.slip ? companionThrowHold(n, slid, world, "slip", rand) : n;
    if (n.on || s.vy <= 0 || Math.hypot(s.vx, s.vy) > COMPANION_THROW_CATCH[1]) return n;
    let m = n;
    for (const l of world.ledges || []) {
      const grip = l.y + world.climb;
      const key = `g${Math.round(l.left)},${Math.round(l.y)}`;
      const past = Math.max(l.left - m.x, m.x - l.right);
      if (past <= 0 || past > COMPANION_THROW_GRAB || m.tried?.[key] || s.y >= grip || m.y < grip) continue;
      const tried = { ...m.tried, [key]: true };
      if (rand() < COMPANION_THROW_ODDS.grab) return companionThrowHold({ ...m, tried }, l, world, "grab", rand);
      m = { ...m, tried };
    }
    return m;
  }

  //: Hanging by its hands from ledge `l`'s edge, at the end nearest, to pull itself up on to it after a rolled while.
  function companionThrowHold(n, l, world, kind, rand) {
    const x = Math.min(Math.max(n.x, l.left), l.right);
    const ms = Math.round(COMPANION_THROW_CLIMB_MS * (0.8 + rand() * 0.8));
    return { ...n, x, y: l.y + world.climb, vx: 0, vy: 0, rot: 0, rest: true, on: null, sink: 0, fate: { kind, at: [Math.round(x), l.y], ms } };
  }

  //: Where the drop looks for its place: a climb's is the top of the edge it
  //: caught, everything else's where it stopped.
  function companionThrowAt(s) {
    return s.fate?.at ? { ...s, x: s.fate.at[0], y: s.fate.at[1] } : s;
  }

  //: **What it does once it is down**, by the pose its place gave it and a
  //: roll: more than one way to sit, lie, hang and stand (the owner: "more
  //: variety in body posture like sitting down, lying down, in different
  //: ways, leaning"). Off a side it is dazed first. Each is one of the
  //: companion's own acts (avatars.js, NAME_MARK_BUDDY_ACTS).
  const COMPANION_THROW_SETTLE = {
    hang: ["swing", "onehand", "feet", "sloth"],
    sit: ["dangle", "kick", "dangle", "shrug"],
    stand: ["lie", "stretch", "shrug", "scratch"],
    lean: ["shrug", "scratch", "wave"],
    float: ["shrug", "wave"],
  };
  function companionThrowSettle(kind, pose, roll) {
    if ((kind === "splat" || kind === "slip" || kind === "corner" || kind === "tumble") && pose !== "hang") return roll < 0.6 ? "scratch" : "shrug";
    const list = COMPANION_THROW_SETTLE[pose] || [];
    return list[Math.min(list.length - 1, Math.floor(roll * list.length))] || "";
  }

  //: **Where it is going, by how it was thrown** (the owner, 2026-10-27:
  //: "sometimes i want it to go far, or into the corner, ro even off one edge
  //: and onto the other, or maybe even to go off the top of the screen and fall
  //: back down. it needs ot be mroe biological, natural and varied"). Soft, it
  //: comes down near (`near`). Hard and mostly up: off the top and back down
  //: (`sky`, if the throw would carry it its height past the top), caught by
  //: the bar (`hang`) or off it (`bounce`). Hard and mostly sideways: far
  //: (`far`), off that side and in at the other (`wrap`), into the corner
  //: (`corner`, likelier thrown upwards) or flat against the side (`splat`).
  //: Weighted rolls, and never the aim the last throw alike had
  //: (`companionThrowMemo`, by direction): the next one along instead.
  const COMPANION_THROW_AIMS = {
    up: [["sky", 0.75], ["hang", 0.15], ["bounce", 0.1]],
    low: [["hang", 0.6], ["bounce", 0.4]],
    side: [["far", 0.3], ["wrap", 0.3], ["corner", 0.22], ["splat", 0.15]],
  };
  //: How it comes down, the same way: soft mostly caught, hard more often a slide or a tumble.
  const COMPANION_THROW_ARRIVE = {
    soft: [["catch", 0.55], ["slide", 0.3], ["tumble", 0.15]],
    hard: [["catch", 0.2], ["slide", 0.4], ["tumble", 0.4]],
  };
  const companionThrowMemo = { aim: {}, arrive: "" };
  function companionThrowPick(list, rand, last) {
    const w = list.map(([name, odds]) => [name, name === "corner" && last === "up" ? odds * 1.5 : odds]);
    let r = rand() * w.reduce((a, [, odds]) => a + odds, 0);
    let i = 0;
    while (i < w.length - 1 && (r -= w[i][1]) >= 0) i += 1;
    const prev = last === "arrive" ? companionThrowMemo.arrive : null;
    return w[prev === w[i][0] ? (i + 1) % w.length : i][0];
  }
  function companionThrowAim(y, vx, vy, rand) {
    if (companionThrowLand.leave.leaves(vx, vy)) return "sky";
    const memo = companionThrowMemo.aim;
    const up = vy < -1.2 && -vy >= Math.abs(vx);
    if (!up && Math.abs(vx) < 1.2) return "near";
    //: Hard and steep, it goes up off the top from anywhere (its climb is
    //: carried, `companionThrowLift`); a moderate one hangs or bounces.
    const sky = vy <= -1.8 && -vy >= 1.5 * Math.abs(vx);
    const key = up ? (sky ? "up" : "low") : vx > 0 ? "r" : "l";
    const list = up ? COMPANION_THROW_AIMS[sky ? "up" : "low"] : COMPANION_THROW_AIMS.side;
    let aim = companionThrowPick(list, rand, vy < -0.3 ? "up" : "");
    if (aim === memo[key]) aim = list[(list.findIndex(([name]) => name === aim) + 1) % list.length][0];
    memo[key] = aim;
    return aim;
  }

  //: **Past the line it always leaves through the top** (INBOX 1719 a, the owner: "if I throw the companion up hard is it
  //: possible for it to keep flying up and eventually fall down based on how hard the throw was"; the desk's
  //: `CEIL_LEAVE`): a throw faster than `leave.at[0]` px per ms and steep goes off the top, no hang, no bounce, and stays out
  //: of view from `at[1][0]` ms at the line to `at[1][1]` at the hardest throw (`leave.away`).
  //: `[3]` stretches the aim for the air's drag; `[4]` is the body's height (`NMB_H`): hidden once its corner is that far above the top.
  //: Kept on `companionThrowLand.leave` (below) so the shared scope's name count does not grow.
  //: Gravity on the way up for a throw that leaves the top: light enough that
  //: from `y` its arc clears the top by `COMPANION_THROW_CLEAR` (the thinner
  //: air leaves about four fifths of the drag-free climb), never heavier than
  //: its own, never under `[1]` (a float, not a throw).
  const COMPANION_THROW_CLEAR = [180, 0.0012];
  function companionThrowLift(y, vy, g) {
    return Math.min(g, Math.max(COMPANION_THROW_CLEAR[1], (vy * vy * 0.75) / (2 * (y + COMPANION_THROW_CLEAR[0]))));
  }

  //: **The whole flight is worked out when it is let go** (the owner,
  //: 2026-10-27: "throwing the companion is now framey, not clean or smooth
  //: and glitchy"). Its path, 16ms steps from (`x`, `y`) at `vx`, `vy` (px
  //: per ms) to rest, and where it comes down (`nameMarkBuddyThrowSpot`, the
  //: page measured once) are fixed here, in the release, before it writes
  //: anything; the frames only draw the path. Measured (throw5.js, Atlas,
  //: 1440x900): the landing was worked out in the frame it came to rest, 11
  //: to 40ms at 1x CPU and 217ms (122 of it forced layout) at 4x, in a frame
  //: the drawing had already dirtied. Reduced motion: the plain flight, no fates.
  function companionThrowPlan(x, y, vx, vy, world, shaken = false) {
    const rand = companionThrowSeed.seed ? companionThrowRng(companionThrowSeed.seed) : Math.random;
    const speed = Math.hypot(vx, vy);
    const feel = nameMarkBuddyThrowFeel([rand(), rand(), rand()], speed);
    feel.shaken = shaken;
    const room = { ...world, w: NMB_W, hang: world.top > 0 ? world.top - NMB_GRIP : null, climb: NMB_FEET - 1 - NMB_GRIP };
    const still = nameMarkBuddyNoTravel();
    const aim = still ? "" : companionThrowAim(y, vx, vy, rand);
    const arrive = still ? "" : companionThrowPick(speed < 0.9 ? COMPANION_THROW_ARRIVE.soft : COMPANION_THROW_ARRIVE.hard, rand, "arrive");
    //: Far, round the side or up off the top: through thinner air, and longer.
    if (aim === "far" || aim === "wrap" || aim === "sky") feel.air *= 0.45;
    if (aim === "far") feel.ground *= 0.5;
    const leaves = !still && aim === "sky" && companionThrowLand.leave.leaves(vx, vy);
    const away = leaves ? companionThrowLand.leave.away(vy) : 0;
    if (!still) feel.ms = aim === "sky" ? 3600 + away : 2000;
    if (aim === "sky") feel.lift = leaves ? companionThrowLand.leave.lift(y - world.top + companionThrowLand.leave.at[4], -vy, feel.g, away * companionThrowLand.leave.at[3]) : companionThrowLift(y, vy, feel.g);
    let s = { x, y, vx, vy, rot: 0, t: 0, on: null, rest: false, tried: {}, ...(still ? {} : { aim, arrive, sky: aim === "sky" }) };
    const path = [s];
    //: A cap past any flight's own (1.2 s, a splat's slide): it always ends.
    while (!s.rest && path.length < 900) {
      s = still ? nameMarkBuddyFlightStep(s, 16, world, feel) : companionThrowStep(s, 16, room, feel, nameMarkBuddyFlightStep, rand);
      path.push(s);
    }
    if (!s.rest) path[path.length - 1] = s = { ...s, rest: true };
    if (s.arrived) companionThrowMemo.arrive = s.arrived;
    //: Caught by its hands from a slide or a fall, it drops to hang over a few
    //: steps, not one 81px one.
    const a = path[path.length - 2];
    const drop = a && COMPANION_THROW_PULLS.includes(s.fate?.kind) ? Math.ceil(Math.hypot(s.x - a.x, s.y - a.y) / 30) : 0;
    for (let i = 1; i < drop; i += 1) path.splice(-1, 0, { ...a, x: a.x + ((s.x - a.x) * i) / drop, y: a.y + ((s.y - a.y) * i) / drop, t: a.t + 16 * i, rest: false });
    if (drop > 1) path[path.length - 1] = s = { ...s, t: a.t + 16 * drop };
    //: The landing is worked out after the first frame (`land`, below), on the
    //: path's end, from the surfaces taken here.
    //: Its surfaces are read now, with the page clean: the landing itself reads nothing (INBOX 1667).
    const taken = nameMarkBuddyTakeSurfaces();
    return { path, still, rand, aim, shaken, v: [vx, vy], land: () => nameMarkBuddyMeasureOnce(() => nameMarkBuddyThrowSpot(companionThrowAt(s)), taken) };
  }

  //: Where the path has it `ms` into the flight: between its two steps, so
  //: a frame that is not a multiple of 16ms is drawn where it is, not where
  //: the last step left it. A step that moves it far (round to the other
  //: side, on to a ledge's end) is taken as it is, never swept across.
  function companionThrowAtTime(path, ms) {
    const i = Math.min(path.length - 1, Math.max(0, Math.floor(ms / 16)));
    const a = path[i];
    const b = path[i + 1];
    if (!b || Math.hypot(b.x - a.x, b.y - a.y) > 60 || Math.abs(b.rot - a.rot) > 90) return a;
    const f = Math.min(1, Math.max(0, (ms - a.t) / Math.max(1, b.t - a.t)));
    return { ...a, x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, rot: a.rot + (b.rot - a.rot) * f, sink: (a.sink || 0) + ((b.sink || 0) - (a.sink || 0)) * f };
  }

  //: **It lands by outcome, never a held tilt or a snap** (INBOX 1683 k, the owner: "I want it to either land on its feet,
  //: land on its back or stomach and like skid or smth or fall off, can it flail??"). A body meeting the ground settles to a
  //: stable angle, on its feet or a quarter turn over, in one eased turn the short way; on its side it keeps the slide it
  //: landed with, lies `k.lieMs` and gets up in one more. Numbers: tests/test_companion_landing_1683k.py.
  const companionThrowLand = {
    feet: 40,
    //: **It stays on the ground it meets** (L-general-3301): turned about its middle (its box's own, `tall` over the floor
    //: upright), its lowest drawn point is on the line at every angle. `reach` is how much further down than upright the
    //: drawn figure goes at 0, 20 ... 340 degrees (px, read off its pixels). Turned about its feet it went up to 92 px under.
    tall: 46,
    reach: {
      me: [0, 0, -4, -12, -11, -3, 8, 16, 17, 12, 17, 16, 8, -3, -11, -12, -4, 0],
      atlas: [0, 4, 1, 3, -2, -8, -1, 2, 4, 0, 5, 3, -5, -13, -6, 0, 2, -1],
    },
    low(rot, of) {
      const r = companionThrowLand.reach[of] || companionThrowLand.reach.me;
      const at = (((rot % 360) + 360) % 360) / 20;
      const i = Math.floor(at) % r.length;
      return r[i] + (r[(i + 1) % r.length] - r[i]) * (at - Math.floor(at));
    },
    //: Every turn on the ground is one eased move this long (ms): onto its feet, down onto its side, up from it (the desk's
    //: `FEET_FOR`, `TOPPLE_FOR`, `GETUP_FOR`). The lean it will have `ahead` ms on picks the side, so it never turns back.
    turns: { feet: 500, down: 420, up: 600, small: 30, ahead: 150 },
    //: The turn a drawn frame may make, degrees per ms: a tumble's own top rate, so no catch or contact that sets the lean
    //: in one step shows as a snap.
    slew: 0.85,
    //: A fall that has gone on this long (ms) with no tumble in it flails, up to this many degrees either side.
    flail: [450, 22],
    turn(a) {
      return (((a + 180) % 360) + 360) % 360 - 180;
    },
    //: The lean to draw: `to` approached from `from` by the shorter way, no faster than `slew`.
    ease(from, to, dt) {
      const d = companionThrowLand.turn(to - from);
      const cap = companionThrowLand.slew * Math.max(1, dt);
      return Math.abs(d) <= cap ? to : from + Math.sign(d) * cap;
    },
    //: E6, the touch on the feet by how hard it came down (`came`, px/ms; the desk's line in `landing.py`, here at this
    //: world's gravity: about a 190 px drop): soft, or a stumble (a lean forward and a shuffle on).
    touch: { soft: 1.1, lean: 5, leanMs: 260, shuffle: 0.4 },
    //: E6, a soft touch of a side (a bounce, not a stick): pressed flat for `ms`, no more than `max` of its width, narrower and a
    //: little taller, kept against the wall by a shift (an origin at the wall would swing a turned body), by how fast it came
    //: (`full` px/ms is the whole of it).
    edge: { max: 0.16, full: 0.7, ms: 180 },
    edgeFrames(side, v) {
      const E = companionThrowLand.edge;
      const a = E.max * Math.min(1, Math.abs(v) / E.full);
      const at = { scale: "1 1", translate: "0px 0px" };
      const flat = { scale: `${(1 - a).toFixed(3)} ${(1 + a / 2).toFixed(3)}`, translate: `${(Math.sign(side) * a * 32).toFixed(1)}px 0px`, offset: 0.35 };
      return { frames: [at, flat, at], ms: E.ms };
    },
    //: Squashed by how hard it came down (`hit`), across the way it lies, its lowest point kept on the ground.
    squash(rot, hit, of) {
      const a = Math.min(0.22, hit * 0.09);
      const flat = Math.abs(Math.sin((rot * Math.PI) / 180)) > 0.7 ? `${1 - a} ${1 + a}` : `${1 + a} ${1 - a}`;
      const down = (a * (companionThrowLand.tall + companionThrowLand.low(rot, of))).toFixed(1);
      return { scale: ["1 1", flat, "1 1"], translate: ["0px 0px", `0px ${down}px`, "0px 0px"] };
    },
    touchOf(came) {
      return came < companionThrowLand.touch.soft ? "soft" : "stumble";
    },
    //: The eased move from the angle and rate it has to `goal` and still, the short way (a cubic Hermite, `landing.hermite`):
    //: only the part of its turn that goes there is kept, and no more than arrives without passing it.
    turnTo(n, goal, ms) {
      const L = companionThrowLand;
      const off = L.turn(n.base - goal);
      const d = ms * Math.min(1, Math.abs(off) / L.turns.small);
      const way = -Math.sign(off);
      const rate = way * Math.min(Math.max(0, way * (n.rate || 0)), (3 * Math.abs(off)) / Math.max(1, d));
      Object.assign(n, { rate: 0, base: goal, turn: d >= 16 ? { goal, off, rate, d, t: 0, at: goal + off } : null });
    },
    //: The first step on the ground: which way it goes. Near upright onto its feet, else down on the side it leans to.
    meet(n, k) {
      const L = companionThrowLand;
      n.dir = n.vx >= 0 ? 1 : -1;
      n.base = L.turn(n.rot);
      const lean = L.turn(n.base + (n.rate || 0) * L.turns.ahead);
      n.lie = 90 * (Math.abs(lean) > L.feet ? Math.sign(lean) : n.trip ? n.dir : 0);
      Object.assign(n, { trip: false, lieT: 0, touch: n.lie ? "" : L.touchOf(n.came || 0), left: n.lie ? k.lieMs ?? 600 : 0 });
      //: A stumble's lean is over by the clock's end (`k.ms`): less time left, a smaller one.
      n.span = Math.min(L.touch.leanMs, Math.max(0, k.ms - n.t));
      L.turnTo(n, n.lie, n.lie ? L.turns.down : L.turns.feet);
    },
    //: One step on the floor or a ledge: the turn under way, the rest on its side, then up from it.
    step(n, dt, k, of) {
      const L = companionThrowLand;
      const T = L.touch;
      if (n.left === undefined) L.meet(n, k);
      n.lieT += dt;
      if (n.turn) {
        const { goal, off, rate, d, at } = n.turn;
        const t = n.turn.t + dt;
        const u = Math.min(1, t / d);
        n.base = goal + off * (2 * u ** 3 - 3 * u ** 2 + 1) + d * rate * (u ** 3 - 2 * u ** 2 + u);
        //: About the point it stands on: its middle goes the way it turns.
        n.x += (((n.base - at) * Math.PI) / 180) * (L.tall + L.low(n.base, of));
        n.turn = u < 1 ? { ...n.turn, t, at: n.base } : null;
      }
      n.lying = n.left > 0 && Math.abs(L.turn(n.base - n.lie)) < 6;
      if (!n.turn && n.left > 0 && (n.left -= dt) <= 0) L.turnTo(n, 0, L.turns.up);
      const lean = n.touch === "stumble" && n.lieT < n.span ? n.dir * T.lean * (n.span / T.leanMs) * Math.sin((Math.PI * n.lieT) / n.span) : 0;
      if (lean) n.vx *= Math.exp(k.ground * T.shuffle * dt);
      n.rot = (n.turn ? n.turn.at : n.base) + lean;
      n.sink = -L.low(n.rot, of);
    },
    busy(n) {
      return Boolean(n.on && (n.left === undefined || n.left > 0 || Math.abs(n.rot) >= 1));
    },
    //: Off the end of what it was on: in the air from where it is drawn, and its next landing is a new one.
    fall(n) {
      n.y += n.sink || 0;
      Object.assign(n, { on: null, sink: 0, turn: null, left: undefined, lying: false });
    },
    //: What its lowest point meets coming down (or turning, after a bounce): a bounce off it, or the ground from here on.
    contact(s, n, world, k) {
      const low = companionThrowLand.low(n.rot, world.of);
      const foot = n.y + low;
      const was = s.y + companionThrowLand.low(s.rot, world.of);
      let on = null;
      for (const l of world.ledges || []) {
        if (was < l.y + (n.hop === l ? 12 : 0) && foot >= l.y && n.x >= l.left && n.x <= l.right && (!on || l.y < on.y)) on = l;
      }
      if (!on && foot < world.floor) return;
      const line = on ? on.y : world.floor;
      n.hit = Math.max(0, n.vy);
      n.came = Math.max(n.came || 0, n.hit);
      n.hop = on || "floor";
      if (n.vy > k.stick) Object.assign(n, { y: line - low, vy: -n.vy * k.bounce, vx: n.vx * 0.85 });
      else Object.assign(n, { y: line, sink: -low, vy: 0, on: n.hop });
    },
  };
  companionThrowLand.leave = {
    at: [2.0, [1000, 8000], 2.3, 1.35, 92],
    leaves(vx, vy) {
      return -vy >= this.at[0] && -vy >= 1.5 * Math.abs(vx);
    },
    away(vy) {
      const [line, [lo, hi], top] = this.at;
      return lo + (hi - lo) * Math.min(1, Math.max(0, (-vy - line) / (top - line)));
    },
    //: The gravity on the way up that keeps it above the top for `ms` (up on `g`, back down on the full `g0`): bisected.
    lift(y, vy, g0, ms) {
      const time = (g) => Math.sqrt(Math.max(0, vy * vy - 2 * g * y)) * (1 / g + 1 / g0);
      let lo = 0.00005;
      let hi = g0;
      for (let i = 0; i < 40; i += 1) {
        const mid = (lo + hi) / 2;
        if (time(mid) > ms) lo = mid;
        else hi = mid;
      }
      return hi;
    },
  };

  //: The throw itself (moved here from avatars.js, INBOX 882): `plan` from `companionThrowPlan` (made here when a sweep
  //: throws it), drawn a frame at a time on transforms only, then its place. Reduced motion: straight there, a crossfade.
  function nameMarkBuddyThrow(buddy, vx, vy, world, plan = companionThrowPlan(nmb.x, nmb.y, vx, vy, world)) {
    nmb.flight?.stop();
    nmb.home = null;
    const tab = nameMarkBuddyTab();
    const { path, rand } = plan;
    const end = path[path.length - 1];
    //: Worked out once, when first asked: after the first frame, in idle time,
    //: or by the landing itself if the flight is shorter than that.
    let landing = null;
    const spotNow = () => (landing ||= (() => {
      const s = plan.land();
      nmb.place.read(s, true);
      return s;
    })());
    nmb.thrown = { v: [+vx.toFixed(2), +vy.toFixed(2)], from: [Math.round(path[0].x), Math.round(path[0].y)], shaken: !!plan.shaken };
    if (plan.still) {
      nameMarkBuddyThrowLand(buddy, end, tab, spotNow());
      return;
    }
    const char = buddy.querySelector(".nm-buddy-char");
    //: `nmb-flight` (companion-throw-lazy.css): turned about its middle, with no easing of the page's own on that turn.
    if (buddy.dataset.pose === "hang") buddy.dataset.pose = "float"; // a hang is drawn 12px down
    buddy.classList.add("nm-buddy-dragging", "nmb-flight");
    nameMarkBuddyAloft.rest(false);
    //: The flight's own clock: hidden, frames stop and it waits in the air;
    //: back, it flies on from there rather than jumping a long step. Its
    //: first frame is one step: the release's own task (20 to 100ms at 1x
    //: CPU) is not flight, and counted it drew a 55 to 70px jump (throw5.js).
    let then = 0;
    let flown = 0;
    let step = 0;
    let shown = 0;
    const flight = {
      raf: 0,
      timer: 0,
      idle: 0,
      stop() {
        cancelAnimationFrame(flight.raf);
        if (flight.idle && typeof cancelIdleCallback === "function") cancelIdleCallback(flight.idle);
        clearTimeout(flight.timer);
        if (nmb.flight !== flight) return;
        nmb.flight = null;
        buddy.classList.remove("nm-buddy-dragging", "nmb-flight", "nmb-splat", "nmb-climb", "nmb-slip", "nmb-bonk", "nmb-falling");
        delete buddy.dataset.splat;
        nameMarkBuddySway(buddy, 0);
        if (!char) return;
        //: Stopped while still turned (the cap, a grab): eased upright, the
        //: short way, never snapped.
        const r = ((((Number.parseFloat(char.style.rotate) || 0) + 180) % 360) + 360) % 360 - 180;
        char.style.rotate = "";
        char.style.animationDuration = "";
        if (Math.abs(r) <= 1 || typeof char.animate !== "function") return;
        //: The stylesheet's own easing of `rotate` would start here too, and outlast this one with a second turn.
        char.style.transition = "none";
        const done = () => { char.style.transition = ""; };
        char.animate({ rotate: [`${r}deg`, "0deg"], transformOrigin: ["50% 50%", "50% 50%"] }, { duration: 260, easing: NMB_CURVE.out }).finished?.then(done, done);
      },
    };
    //: Writes only: nothing in a frame reads the page.
    const frame = (now) => {
      if (nmb.flight !== flight) return;
      if (!buddy.isConnected) return flight.stop();
      const before = flown;
      flown = Math.min(end.t, flown + (then ? Math.min(32, Math.max(0, now - then)) : 16));
      const gap = flown - before;
      then = now;
      //: The hardest landing among the 16ms steps this frame passed.
      let hit = 0;
      let bump = 0;
      while (step + 1 < path.length && path[step + 1].t <= flown) {
        step += 1;
        hit = Math.max(hit, path[step].hit || 0);
        if (Math.abs(path[step].bump || 0) > Math.abs(bump)) bump = path[step].bump;
      }
      const s = flown >= end.t ? end : companionThrowAtTime(path, flown);
      nameMarkBuddyPut(buddy, Math.round(s.x), Math.round(s.y + (s.sink || 0)));
      //: The lean drawn follows the path's no faster than a tumble turns: a catch that zeroes it is eased, not snapped.
      shown = companionThrowLand.ease(shown, s.rot, gap);
      if (char) char.style.rotate = `${shown.toFixed(1)}deg`;
      nameMarkBuddySway(buddy, Math.max(-28, Math.min(28, -s.vx * 10)));
      if (hit > 0.5 && char && typeof char.animate === "function") {
        char.animate(companionThrowLand.squash(shown, hit, world.of), { duration: 220, easing: NMB_CURVE.out });
      }
      if (bump && !s.splat && char && typeof char.animate === "function") {
        //: A soft touch of a side presses it flat against that side for a moment (a stick has its own, `.nmb-splat`).
        const e = companionThrowLand.edgeFrames(bump, bump);
        char.animate(e.frames, { duration: e.ms, easing: NMB_CURVE.out });
      }
      companionThrowFlat(buddy, char, s);
      if (nmb.coversCool?.()) nmb.warmCovers();
      if (s.bonk && !flight.bonked) nmb.throwBonk(buddy, char, flight);
      //: Coming down and not on anything: the lower body streams up (`lower.fall`, atlas-motion.js reads the class).
      const falling = !s.rest && !s.splat && s.vy > 0.3;
      if (falling && !buddy.classList.contains("nmb-falling")) buddy.classList.add("nmb-falling");
      else if (!falling && buddy.classList.contains("nmb-falling")) buddy.classList.remove("nmb-falling");
      if (s.rest) {
        const land = () => {
          flight.stop();
          nmb.thrown.fate = s.fate?.kind || "";
          nmb.thrown.aim = plan.aim;
          nmb.thrown.arrive = s.fate?.arrive || "";
          const spot = spotNow();
          nameMarkBuddyThrowLand(buddy, s, tab, spot);
          companionThrowTipOver(buddy);
          companionThrowSettleSoon(buddy, s, spot, rand);
        };
        if (COMPANION_THROW_PULLS.includes(s.fate?.kind) && spotNow().y < s.y) companionThrowClimb(buddy, flight, land, s.fate);
        else land();
        return;
      }
      next();
    };
    //: Its one frame loop, running only while it flies (the wake-source
    //: seed's one in this file).
    const next = () => {
      flight.raf = requestAnimationFrame(frame);
    };
    nmb.flight = flight;
    //: A flight too short to have idle time in (an up throw onto the top bar is
    //: one frame) is worked out here, before any frame has written.
    if (end.t <= 200) spotNow();
    next();
    //: A longer one in idle time (its frames use 3ms of their 16), else soon;
    //: `stop` clears either.
    if (end.t > 200) {
      if (typeof requestIdleCallback === "function") flight.idle = requestIdleCallback(spotNow, { timeout: 200 });
      else flight.timer = setTimeout(spotNow, 48);
    }
  }

  //: Flat against a side while it holds and slides (the lazy CSS,
  //: `.nmb-splat`), squashed into it on the frame it hits; a class change only
  //: when that changes.
  function companionThrowFlat(buddy, char, s) {
    const flat = !!s.splat && !s.rest;
    if (flat === buddy.classList.contains("nmb-splat")) return;
    buddy.classList.toggle("nmb-splat", flat);
    if (!flat) {
      delete buddy.dataset.splat;
      return;
    }
    buddy.dataset.splat = s.splat.side;
    const way = s.splat.side === "l" ? -1 : 1;
    //: Its face a few frames on: the mood change is a restyle of the whole rig
    //: (38ms at 1x CPU), and shared the frame the splat's class change was.
    setTimeout(() => nmb.flight && nameMarkBuddyExpress("surprised", 1400, { drift: true }), 48);
    if (char && typeof char.animate === "function") char.animate([{ scale: "0.6 1.2", translate: `${way * 12.8}px 0px` }, { scale: "0.84 1.08", translate: `${way * 5}px 0px` }], { duration: 240, easing: NMB_CURVE.out });
  }

  //: **Bonked** (`int.ceiling_bonk`, 0.3 to 0.8 s): met the top bar hard and was not caught, so it is
  //: squashed against it (a flat squash and a stretch back), surprised, and the lazy CSS (`.nmb-bonk`)
  //: wobbles it dazed for 600 ms; then it falls as it was going to. Once a flight.
  nmb.throwBonk = function (buddy, char, flight) {
    flight.bonked = true;
    buddy.classList.add("nmb-bonk");
    setTimeout(() => buddy.classList.remove("nmb-bonk"), 600);
    setTimeout(() => nmb.flight && nameMarkBuddyExpress("surprised", 900, { drift: true }), 48);
    if (char && typeof char.animate === "function") char.animate([{ scale: "1.18 0.7" }, { scale: "0.92 1.08", offset: 0.5 }, { scale: "1 1" }], { duration: 320, easing: NMB_CURVE.out });
  };

  //: Caught by its hands on a panel's top edge (going up, coming down past
  //: its end, or slipping off it): it hangs there, dips and pulls
  //: (`.nmb-climb`, the lazy CSS, over the rolled `fate.ms`), then climbs on
  //: (the move to its place). A grab in the meantime stops the flight, and
  //: the climb with it.
  function companionThrowClimb(buddy, flight, land, fate) {
    buddy.classList.remove("nm-buddy-dragging", "nmb-flight");
    buddy.dataset.pose = "hang";
    buddy.dataset.legs = "";
    const char = buddy.querySelector(".nm-buddy-char");
    if (char) char.style.animationDuration = `${fate.ms}ms`;
    buddy.classList.add("nmb-climb");
    //: Nearly gone: a jolt as the hand catches, and a startled face.
    if (fate.kind === "slip") {
      buddy.classList.add("nmb-slip");
      nameMarkBuddyExpress("surprised", fate.ms + 600, { drift: true });
    }
    flight.timer = setTimeout(land, fate.ms);
  }

//: L145: what it was holding when grabbed lies tipped over beside it for `NMB_THROW.tip` (`nmb-tip-<act>`, atlas-lazy.css: the
//: prop's slot on its side at the feet). Only a grab within 15 s counts, and not with motion off. Outside the frame step, which
//: sets no timer (the frame-cost tests).
function companionThrowTipOver(buddy) {
  const tipAct = Date.now() - (nmb.tipAt || 0) < 15000 ? nmb.tipAct : "";
  nmb.tipAct = "";
  if (!tipAct || nameMarkBuddyStill()) return;
  clearTimeout(nmb.tipTimer);
  buddy.classList.add(`nmb-tip-${tipAct}`);
  nmb.tipTimer = setTimeout(() => buddy.classList.remove(`nmb-tip-${tipAct}`), NMB_THROW.tip);
}

  //: Once it has landed (and the landing's own act is over), one of the
  //: postures its place allows, if it is still there and nothing else has
  //: started.
  function companionThrowSettleSoon(buddy, s, spot, rand) {
    const act = companionThrowSettle(s.fate?.arrive === "tumble" ? "tumble" : s.fate?.kind || "", spot.pose, rand());
    if (isAtlasSeed(buddy.dataset.seed || "")) setTimeout(() => window.atlasOn?.("tossed"), 900);
    if (!NAME_MARK_BUDDY_ACTS[act] || nameMarkBuddyActOff(act)) return;
    //: Room to lie is asked in the timer, not the landing frame (wc-lane-cp: its obstacle sweep read the floaters' 33
    //: boxes there, a 36-read landing frame at 141ms at 4x); 900ms on, it is also the room as it is then.
    setTimeout(() => {
      if (nmb.spot === spot && !nmb.act && !nmb.flight && !nameMarkBuddyStill() && buddy.isConnected && (act !== "lie" || nameMarkBuddyLieRoom())) nameMarkBuddyAct(act);
    }, 900);
  }

  //: **Never the same flight twice** (Brief 88 (b), the owner: "it just
  //: bounces off a panel and back to the top, I want it to do that, but vary
  //: how much it does that"). Each throw draws its own bounce, floor grip and
  //: air from a range by `roll` (three draws in [0, 1)), and one thrown hard
  //: (past 1.9 px/ms) turns head over heels in the air instead of leaning, by its speed.
  function nameMarkBuddyThrowFeel(roll, speed, k = NMB_THROW) {
    return {
      ...k,
      bounce: +(0.28 + roll[0] * 0.24).toFixed(3),
      ground: +(0.0045 + roll[1] * 0.0035).toFixed(5),
      air: +(0.0009 + roll[2] * 0.0004).toFixed(5),
      spin: speed > 1.9 ? 0.3 : 0,
      //: How long it lies before it gets up (ms).
      lieMs: Math.round(420 + roll[1] * 520),
    };
  }

  //: One step of a flight, pure: `s` its corner (`x`, `y`; drawn `sink` lower on the ground), speed (`vx`, `vy`), lean (`rot`,
  //: degrees), time flown (`t`), what it slides on (`on`: a ledge, "floor" or null) and `rest`; `dt` ms; `world` the box its
  //: corner stays in (`left`, `right`, `top`, `floor`), the `ledges` it can come down on ({left, right, y}, for its corner)
  //: and whose outline it has (`of`). `hit` is the speed of a landing this step, for the squash.
  function nameMarkBuddyFlightStep(s, dt, world, k = NMB_THROW) {
    const n = { ...s, t: s.t + dt, hit: 0, bump: 0 };
    if (n.rest) return n;
    const ease = Math.min(1, dt / 90);
    if (n.on) {
      n.vx *= Math.exp(-k.ground * dt);
      companionThrowLand.step(n, dt, k, world.of);
    } else {
      n.vy += k.g * dt;
      const drag = Math.exp(-k.air * dt);
      n.vx *= drag;
      n.vy *= drag;
      const fast = Math.min(1, k.max / Math.hypot(n.vx, n.vy));
      n.vx *= fast;
      n.vy *= fast;
      if (k.spin) n.rot += n.vx * k.spin * dt;
      else {
        //: A long fall with no tumble in it: it flails, windmilling about its lean.
        n.fall = n.vy > 0 || k.shaken ? (n.fall || 0) + dt : 0;
        const [after, amp] = k.shaken ? [0, companionThrowLand.flail[1]] : companionThrowLand.flail;
        n.flail = n.fall > after ? amp * Math.min(1, (n.fall - after) / 200) * Math.sin(n.fall * 0.019) : 0;
        const most = companionThrowLand.slew * 0.8 * dt;
        n.rot += Math.max(-most, Math.min(most, (Math.max(-40, Math.min(40, n.vx * k.tilt)) + n.flail - n.rot) * ease));
      }
      n.rate = (n.rot - s.rot) / dt;
    }
    n.x += n.vx * dt;
    n.y += n.on ? 0 : n.vy * dt;
    if (n.x < world.left || n.x > world.right) {
      //: Off a side: back at `bounce` of its speed, but never faster than
      //: `wall` px per ms (a hard throw thuds against it and drops).
      const left = n.x < world.left;
      const back = Math.min(Math.abs(n.vx) * k.bounce, k.wall);
      n.x = left ? world.left : world.right;
      n.bump = left ? -Math.abs(n.vx) : Math.abs(n.vx);
      n.vx = left ? back : -back;
    }
    if (n.y < world.top) {
      n.y = world.top;
      n.vy = -n.vy * k.bounce;
    }
    //: Off the end of the ledge it slid along: it falls again.
    if (n.on && n.on !== "floor" && (n.x < n.on.left || n.x > n.on.right)) companionThrowLand.fall(n);
    if (!n.on && (n.vy > 0 || n.hop)) companionThrowLand.contact(s, n, world, k);
    //: The clock's end waits for a turn on the ground and a rest on its side.
    if (!companionThrowLand.busy(n) && ((n.on && Math.abs(n.vx) < 0.02) || n.t >= k.ms)) n.rest = true;
    return n;
  }

  //: The throw itself, and what can happen on the way: companion-throw.js
  //: (lazy, fetched on the first carry; INBOX 1301 D6).
  //: Come down at `s`: the nearest place to there, as if dropped there, kept
  //: as your spot on `tab`, the tab it was thrown on. Never the tab's own
  //: choice near there: on Notes with 24 notes, thrown right from x 44 and
  //: left from x 1168, both came down on one dock perch at x 763 (throw.js).
  //: Worked out once, at the release (`companionThrowPlan`), on the surfaces
  //: the release has just indexed for the flight's world, on one measure.
  function nameMarkBuddyThrowSpot(s) {
    //: A perch along the surface it came down on first, within `NMB_LAND_REACH`
    //: (a climb to the top bar, INBOX 1302, or a cross-screen flight back, INBOX
    //: 1402, is not "where it landed"); then the nearest open air's perch
    //: (`nameMarkBuddyLandNear`); only then the tab-wide chooser, which keeps
    //: INBOX 1640 (it never rests in open air).
    let spot = nameMarkBuddyDrop(s.x, s.y, NMB_LAND_REACH, true);
    spot = nameMarkBuddyLandNear(s.x, s.y, spot) || nameMarkBuddyDrop(s.x, s.y);
    if (spot.y >= s.y + 2) spot.falls = true;
    return spot;
  }

  function nameMarkBuddyThrowLand(buddy, s, tab, spot) {
    nmb.thrown = { ...nmb.thrown, to: [Math.round(s.x), Math.round(s.y)] };
    nmb.placedAt = Date.now();
    nmb.afterLand = true;
    nameMarkBuddyMoveTo(buddy, spot);
    nmb.place.free(true);
    if (nmb.thrown.shaken) companionThrowMiffed();
    //: Its landing act a frame later, not in this one: the move's restyle and
    //: the act's were one 27 to 81ms frame (throw5.js), two now. A one-shot
    //: timer, not a frame request (the wake-source ratchet).
    setTimeout(() => {
      if (nmb.spot === spot && !nmb.flight && (!nmb.anim || nmb.anim.playState !== "running")) nameMarkBuddyAct("land");
    }, 16);
    const spots = nameMarkBuddySpots();
    delete spots["*"];
    spots[tab] = nameMarkBuddySpotFor(spot);
    nameMarkBuddyKeepSpots(spots);
  }

  //: **Shaken off** (INBOX 1683 x, the desk companion's fling, in the page): the panel it stands on, or a
  //: container scrolled under it, is carried faster than a throw's own pace (twice `NMB_TOSS_SPEED`, the desk's
  //: `FLING_SPEED = 2 * THROW_MIN`) for two looks running, and it is flung the way the panel went, `carry` of
  //: the speed and a little up, flailing from the first frame (`feel.shaken`), then miffed or worried for two to
  //: four seconds. A panel that animates (a sidebar easing, a card sliding in) is not a shake, and neither is one
  //: more than once in `gap` ms. Reduced motion, a pinned or visiting companion and an open menu never.
  const COMPANION_SHAKE = { carry: 0.6, lift: 0.35, gap: 8000, look: 100, looks: 3, faces: ["nervous", "angry"], face: [2000, 4000] };
  function nameMarkBuddyShaken(buddy, g, sx, sy) {
    const k = COMPANION_SHAKE;
    const now = performance.now();
    //: Three fast looks in a row, each within `look` ms of the last: a quick wheel flick of a list is one or two.
    g.fastN = now - (g.fastAt || -1e9) < k.look ? (g.fastN || 0) + 1 : 1;
    g.fastAt = now;
    if (g.fastN < k.looks || nmb.cold || nmbFollow.moving || nmb.pinned || nmb.visit || nmb.flight || nameMarkBuddyNoTravel() || nameMarkBuddyMenuOpen()) return false;
    if (now - (nmb.shakenAt || -1e9) < k.gap) return false;
    nmb.shakenAt = now;
    const cut = Math.min(1, NMB_THROW.max / Math.max(1e-9, Math.hypot(sx, sy)));
    const vx = sx * cut * k.carry;
    const vy = sy * cut * k.carry - k.lift;
    if (nmb.ride) nameMarkBuddyRide(null);
    nameMarkBuddyIndexReset();
    const world = nameMarkBuddyWorld(nameMarkBuddyTab());
    nameMarkBuddyThrow(buddy, vx, vy, world, companionThrowPlan(nmb.x, nmb.y, vx, vy, world, true));
    return true;
  }

  //: The face after a shake: worried or miffed (`angry` comes down through `unimpressed`), two to four seconds.
  function companionThrowMiffed() {
    const [lo, hi] = COMPANION_SHAKE.face;
    const faces = COMPANION_SHAKE.faces;
    nameMarkBuddyExpress(faces[Math.floor(Math.random() * faces.length)], lo + Math.random() * (hi - lo), { drift: true });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: The sweeps' seed for the rolls (throwfates.js, throwsettle1402.js), on the name already shared so the
  //: shared scope does not grow (test_global_scope_ratchet). Nothing in the app reads it.
  nameMarkBuddyThrow.sweep = { companionThrowSeed };
  Object.assign(window, { companionThrowPlan, nameMarkBuddyThrow });
  //: avatars.js asks for this on a carried panel's shake, the way it asks `nmb.travelPlay` (the file is lazy).
  nmb.shakenOff = nameMarkBuddyShaken;
})();
