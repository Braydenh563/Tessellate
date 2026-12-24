// avatars-follow.js: following its surface, the animation tempo
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NMB_CURVE, NMB_H, NMB_STANCES, NMB_W, nameMarkBuddyGlueBand, nameMarkBuddyNoTravel, nameMarkBuddyPut, nameMarkBuddyRide, nameMarkBuddyRideBox, nmb } = K;
  //: The same panel drawn again, not whatever is in its place now (INBOX 521: a board's note's path found a map's topic, and
  //: it sat in the air at the note's offset from it). A list's row is found by its own `data-id` first: it comes back with a
  //: state class on it (`rail-subject`, `row-shell`), or lower with a new row above it (its old place is another note's card).
  //: What it stands on (`nmb.spot`) is that row too, or its next step aside held on to the old one and left it on nothing.
  function nameMarkBuddyPanelAgain(g) {
    if (g.el.isConnected || !g.sel) return;
    try {
      const id = g.el.dataset?.id;
      let again = document.querySelector(g.sel);
      if (id && again?.dataset.id !== id) again = document.querySelector(`${g.sel.replace(/:nth-of-type\(\d+\)$/, "")}[data-id="${CSS.escape(id)}"]`);
      if (again && (id || again.className === g.cls) && Math.abs(again.getBoundingClientRect().width - g.w) <= 8) {
        if (nmb.spot?.anchor === g.el) nmb.spot.anchor = again;
        if (nmb.spot?.edge?.el === g.el) nmb.spot.edge = { ...nmb.spot.edge, el: again };
        g.el = again;
      }
    } catch (e) {
      // A selector the page no longer parses: the panel is simply gone.
    }
  }

  //: Puts it back on its panel. Its panel gone from the page (another tab, a
  //: list drawn again without it): it floats where it is and looks for a new
  //: perch on its own next beat, not at once. Its panel scrolled out of the
  //: band it can be seen in: it is carried to the band's edge and held there.
  //: It is never hidden, and it never jumps: a move this finds that nothing
  //: was watching for (the page changed on its own) is eased over 300ms.
  function nameMarkBuddyFollow(eased = false) {
    const buddy = document.getElementById("nm-buddy");
    const g = nmb.glue;
    if (!buddy || !g || nmb.visit || nmb.flight || buddy.classList.contains("nm-buddy-dragging")) return;
    nameMarkBuddyPanelAgain(g);
    //: Folded away or faded out counts as gone (`nameMarkBuddyPerchShown`).
    //: The two style reads behind "folded" are the frame's costliest (each
    //: settles pending style): asked at most every 160ms, and at once when
    //: the panel changed (INBOX 1429, the lag log's L4).
    const at = performance.now();
    if (g.visEl !== g.el || at - (g.visAt || 0) > 160) {
      g.visEl = g.el;
      g.visAt = at;
      g.folded = g.el.isConnected && !!(g.el.closest(".sidebar-collapsed") || (g.el.checkVisibility && !g.el.checkVisibility({ opacityProperty: true, visibilityProperty: true })));
    }
    const folded = g.folded;
    const box = g.el.isConnected && !folded ? g.el.getBoundingClientRect() : null;
    //: Carried fast under it, a panel throws it off (companion-throw.js `nameMarkBuddyShaken`, as `nmb.shakenOff`).
    if (box) {
      //: Reads under 4 ms apart are not taken (0 ms made any move infinitely fast): the next one measures from the last good read.
      const dt = g.bt === undefined ? 0 : at - g.bt;
      if (g.bt === undefined) [g.bt, g.bx, g.by] = [at, box.left, box.top];
      else if (dt >= 4) {
        const sx = (box.left - g.bx) / dt;
        const sy = (box.top - g.by) / dt;
        [g.bt, g.bx, g.by] = [at, box.left, box.top];
        if (dt < 100 && Math.hypot(sx, sy) > K.NMB_TOSS_SPEED * 2) {
          ensureModule("companionThrow");
          if (nmb.shakenOff?.(buddy, g, sx, sy)) return;
        }
      }
    }
    //: The panel's speed on the frame clock, for the next frame's lead (`nameMarkBuddyFollowFrame.lead`): a read
    //: in the loop's task sees the panel as the frame stamped `turnAt` drew it; any other read is stamped now.
    if (box) {
      const ft = nmbFollow.turnAt || at;
      const L = g.lead;
      const gap = L ? ft - L.t : 0;
      const [vx, vy] = L && gap >= 4 && gap < 100 ? [(box.left - L.x) / gap, (box.top - L.y) / gap] : L && gap < 4 ? [L.vx, L.vy] : [0, 0];
      if (!L || gap >= 4) g.lead = { t: ft, x: box.left, y: box.top, vx, vy };
    }
    if (box && g.fx !== undefined && box.width) g.dx = g.fx * box.width - NMB_W / 2;
    if (box && g.ty !== undefined && box.width) g.dy = g.dy0 + (g.ty * box.width) / g.w0;
    if (!box || (!box.width && !box.height)) {
      //: Its area gone with its panel (another tab): it lets go of the
      //: scroll where it is in the window, so it does not vanish with the tab.
      if (nmb.ride) nameMarkBuddyRide(null);
      if (!g.lost) {
        g.lost = true;
        buddy.dataset.pose = nmb.pose = "float";
        buddy.dataset.legs = nmb.legs = "";
        //: **Its perch went: a new one at once** (the owner, 2026-09-27: "it
        //: was left floating mid-panel for seconds after its perch (a button
        //: on an empty chat) went away"). The queued beat waited 1.2 to 5s;
        //: now a quarter second, for the page to finish drawing what replaced
        //: it. Hidden with its tab, the arrival places it instead.
        if (!nmb.away) {
          clearTimeout(nmb.placeTimer);
          nmb.placeTimer = setTimeout(K.nameMarkBuddyBeat, 250);
        }
      }
      return;
    }
    if (g.lost) {
      g.lost = false;
      buddy.dataset.pose = nmb.pose = g.pose;
      buddy.dataset.legs = nmb.legs = g.legs;
      if (g.scroller && !nmb.ride) nameMarkBuddyRide(g.scroller, Math.round(box.left + g.dx), Math.round(box.top + g.dy));
    }
    //: Riding its area's scroll, a scroll needs nothing from here; this
    //: puts it back only when the panel moved inside the area (a transform,
    //: content above it growing), and never holds it at an edge: it goes
    //: where its panel goes, clipped with it.
    if (nmb.ride) {
      if (g.held) {
        g.held = false;
        buddy.dataset.pose = nmb.pose = g.pose;
        buddy.dataset.legs = nmb.legs = g.legs;
      }
      nameMarkBuddyRideBox();
      //: Where it is drawn now, with the band where it is now.
      nmb.x = nmb.ride.left + nmb.lx;
      nmb.y = nmb.ride.top + nmb.ly - nmb.ride.el.scrollTop;
      const rx = Math.round(box.left + g.dx);
      const ry = Math.round(box.top + g.dy);
      const ddx = nmb.x - rx;
      const ddy = nmb.y - ry;
      if (Math.abs(ddx) >= 0.5 || Math.abs(ddy) >= 0.5) {
        nameMarkBuddyPut(buddy, rx, ry);
        nameMarkBuddyCatchUp(buddy, ddx, ddy, eased, true);
      }
      return;
    }
    let y = box.top + g.dy;
    const band = g.band || nameMarkBuddyGlueBand(g, y);
    //: **Held at the edge, not carried under a bar.** Its panel slides on
    //: under the top bar (or a bar that sticks) or off the bottom; the
    //: companion stops where its head, or its feet, would meet the bar, lets
    //: go of the panel and floats there. Nothing re-places it for being held
    //: (INBOX 1673): scrolled back, it is on its panel again; left, its own mind
    //: walks it to a free perch after a few minutes (`nameMarkBuddyMind`).
    const held = y < band.lo - 0.5 || y + NMB_H > band.hi + 0.5;
    if (held !== g.held) {
      g.held = held;
      //: Held at the band's edge it is out of your view with its panel: lonely, not re-placed (INBOX 1673).
      nmb.lonelyTouch(held);
      buddy.dataset.pose = nmb.pose = held ? "float" : g.pose;
      buddy.dataset.legs = nmb.legs = held ? "" : g.legs;
    }
    if (y < band.lo) y = band.lo;
    else if (y + NMB_H > band.hi) y = band.hi - NMB_H;
    const x = Math.round(Math.min(Math.max(0, box.left + g.dx), innerWidth - NMB_W));
    y = Math.round(Math.min(Math.max(0, y), innerHeight - NMB_H));
    const dx = nmb.x - x;
    const dy = nmb.y - y;
    if (dx || dy) {
      nameMarkBuddyPut(buddy, x, y);
      nameMarkBuddyCatchUp(buddy, dx, dy, eased, false);
    }
  }

  //: **A panel that jumped is followed on foot, not jumped with** (the owner,
  //: 2026-09-27: "pretty suddenly slightly adjusted its position ... that is
  //: unclean"). Content arriving above its panel, a list drawn again, a font
  //: landing: the panel moves in one frame, and following it exactly moved the
  //: companion in one frame too (measured at start: 142px, then 18px). Such a
  //: move is travelled from where it was drawn. A scroll is still
  //: followed exactly (riding, the browser does that; otherwise the move came
  //: within 200ms of a scroll), and so is a panel carried by its own animation
  //: (`nameMarkBuddyPanelMoving`): lagging those would leave it behind its
  //: panel. Under `NMB_GLIDE_PX` a move is absorbed as it is. The glide is
  //: added to whatever else is moving it (`composite: "add"`), so an entrance
  //: or a walk under way keeps going rather than being cut, and a second jump
  //: during the first adds its own glide rather than restarting it. `eased`
  //: is the slow look's (`nameMarkBuddyWatch`): every move it finds is one
  //: nothing announced.
  const NMB_GLIDE_PX = 3;
  function nameMarkBuddyCatchUp(buddy, dx, dy, eased, riding) {
    const d = Math.hypot(dx, dy);
    if (d <= NMB_GLIDE_PX || typeof buddy.animate !== "function" || nameMarkBuddyNoTravel()) return;
    if (!eased && ((!riding && performance.now() - nmbFollow.scrollAt < 200) || nameMarkBuddyPanelMoving(nmb.glue?.el))) return;
    //: Standing still, it goes there as it goes anywhere (`nameMarkBuddyGo`):
    //: a hop, a few steps, a float. Already on its way somewhere (an entrance,
    //: a walk), the shift is added to that way, eased, so neither is cut.
    if (!(nmb.anim && nmb.anim.playState === "running")) {
      K.nameMarkBuddyGo(buddy, dx, dy, nmb.spot || {}, false);
      return;
    }
    nmb.glideAnim = buddy.animate([{ translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }], { duration: 300, easing: NMB_CURVE.settle, composite: "add" });
  }

  //: **Following, only while something moves.** A frame loop runs for a
  //: second and a half after anything that can move a panel (a scroll, a
  //: resize, a click, a key, a transition or an animation starting, the tab
  //: page changing size), and for as long as its panel is animating, and
  //: stops when the page is still, so an idle page runs nothing. A slow look
  //: (one box read every 700ms; it was two seconds, in the air all that time,
  //: INBOX 521) catches only what changes with nothing announcing it
  //: (content arriving above the panel), eased rather than jumped.
  const nmbFollow = { animAt: 0, movingAt: 0, pm: { el: null, at: -1e9, val: false }, moving: false, frame: 0, until: 0, poll: 0, observer: null, laid: [], scrollAt: 0, recheck: 0, support: 0, nap: 0, rest: 0, timer: 0, sizes: new WeakMap() };
  function nameMarkBuddyKeepUp(ms = 1500, wake = true) {
    if (!nmb.glue) return;
    if (wake) {
      nmbFollow.nap = nmbFollow.rest = 0;
      clearTimeout(nmbFollow.timer);
      nmbFollow.timer = 0;
    }
    nmbFollow.until = Math.max(nmbFollow.until, performance.now() + ms);
    if (!nmbFollow.frame && !nmbFollow.timer) nameMarkBuddyFollowFrame.ask();
  }
  //: **At rest, the follow loop looks in a task after a drawn frame, not in a frame callback** (INBOX 1766, the owner's lag
  //: log on a documents page: `nameMarkBuddyKeepUp 110ms (forced layout 109ms)`). A frame callback runs after every
  //: writer since the last draw and its first box read paid for all of it. The turn asks for a frame (`stage` "raf"),
  //: and that frame's callback only hands over to a timer (`stage` "task"), which runs once the frame has drawn: the
  //: page is clean, so the panel's box, `checkVisibility` and `getAnimations` are lookups. `frame` stays set across
  //: both, so a loop in either stage counts as asked for; `cancel` ends whichever it is in.
  nameMarkBuddyFollowFrame.ask = function nameMarkBuddyFollowAsk() {
    nmbFollow.stage = "raf";
    nmbFollow.frame = requestAnimationFrame(function nameMarkBuddyFollowTurn(t) {
      //: **While its panel moves, the look is in the frame** (L-general-37, companionscroll.js): a card moved by a
      //: transform animation is drawn with that frame's value, and a look in the task after it paints the
      //: companion one frame behind (7.6px at the end of a 0.6s return against a 2px budget). Every read
      //: (`nameMarkBuddyFollowFrame`'s animation question, the box) comes before its first write.
      if (nmbFollow.moving) {
        nameMarkBuddyFollowFrame(performance.now());
        return;
      }
      nmbFollow.stage = "task";
      nmbFollow.turnAt = t;
      nameMarkBuddyFollowFrame.lead(t);
      nmbFollow.frame = setTimeout(function nameMarkBuddyFollowTask() {
        nameMarkBuddyFollowFrame(performance.now());
      }, 0);
    });
  };
  //: **On a moving panel it leads by the panel's speed, not a frame behind it** (L-ui-modernisation-94, INBOX
  //: 1830). The read is a task after the draw, so what it puts is where the panel was a frame ago: 7.6px behind on
  //: a 0.6s slide. This frame's turn writes, and reads nothing: the last read (`g.lead`, on the frame clock) plus
  //: the speed between the last two reads times the time since. An ease-in slide stops at full speed, so the lead
  //: goes no further than the panel's animation's end (`nmbFollow.pm.end`, taken with `getAnimations`); without
  //: that, the last frame overshot by the same 7px and came back.
  nameMarkBuddyFollowFrame.lead = function nameMarkBuddyFollowLead(t) {
    const g = nmb.glue;
    const L = g && g.lead;
    if (!nmbFollow.moving || !L || (!L.vx && !L.vy) || g.held || g.lost || nmb.visit || nmb.flight) return;
    const dt = Math.min(t, nmbFollow.pm.end ?? Infinity) - L.t;
    if (!(dt > 0 && dt < 100)) return;
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || buddy.classList.contains("nm-buddy-dragging")) return;
    buddy.style.transform = `translate(${nmb.lx + L.vx * dt}px, ${nmb.ly + L.vy * dt}px)`;
  };
  nameMarkBuddyFollowFrame.cancel = function nameMarkBuddyFollowCancel() {
    if (nmbFollow.stage === "raf") cancelAnimationFrame(nmbFollow.frame);
    else clearTimeout(nmbFollow.frame);
    nmbFollow.frame = 0;
  };
  //: A panel that has held still for three reads is read at 8Hz, not every
  //: frame, until something announces a move (`nameMarkBuddyKeepUp` with
  //: `wake`): content growing under a streaming answer fires the observer
  //: every frame and each read settled the layout that growth dirtied (the lag
  //: log: 302 frame reads in 12s, 643ms of it forced). A move nothing announced
  //: is found within 120ms and eased on foot anyway (`nameMarkBuddyCatchUp`).
  //: **The longer it holds still, the seldomer it looks** (INBOX 1741, the owner's log on a real
  //: dashboard: `nameMarkBuddyKeepUp` 7 calls a second, 20.7ms each, steady). Something announcing a
  //: move now and then (a resize observer, a page's own transition) renews the loop's second and a
  //: half for ever, and a fixed 120ms nap made that 8 looks a second of an idle page. A panel still
  //: for 8 looks is looked at every 350ms, for 16 every 700ms (the slow look's own beat, so no move
  //: is found later than it would be); any move, or a wake, starts it over at 120ms.
  function nameMarkBuddyNapMs(rest, ride) {
    if (rest < 3) return 0;
    if (rest >= 16) return 700;
    if (rest >= 8) return 350;
    return ride ? 300 : 120;
  }
  function nameMarkBuddyFollowFrame(now) {
    nmbFollow.frame = 0;
    //: **Not while a page is arriving** (INBOX 1575; `uiSettlingUntil`, set by `switchTab` and the
    //: popups): the panel it follows is on the page that has just gone, and every read here (the
    //: panel's box, `document.getAnimations()`) settled the arriving page's whole style, in the lag
    //: log `avatars.js` forced layout 417 to 500 ms. The loop turns over without reading and looks
    //: once the 400ms are out (the same hold the pacer has). Measured at 4x: 27 settling reads, 1.2 s
    //: (max 268ms) in a nine-tab click series, none after.
    const settling = !!nmb.glue && now < (window.uiSettlingUntil || 0);
    if (settling) nmbFollow.until = Math.max(nmbFollow.until, window.uiSettlingUntil + 160);
    if (!settling && now >= nmbFollow.nap) {
      //: `document.getAnimations()` settles style for the whole page: asked
      //: every 120ms while the loop runs, not every frame. **And only when something has been set
      //: going** (INBOX 1575: 3.9 s of `getAnimations` in a nine-tab series): an animation or a
      //: transition starts with an event (`nmbFollow.animAt`), so with none in the last 2.5 s and
      //: the panel not already moving, there is nothing for it to find. **Before the frame writes**
      //: (INBOX 1591): the follow below moves the buddy, and a read after that settled style twice.
      //: **Just after a start event it asks at every look** (L-general-37): a transform transition is
      //: `pending` for its first frame or two, so one answer of "no" (cached 120ms) let the loop nap while the card moved.
      if (now - nmbFollow.movingAt > 120 || (!nmbFollow.moving && now - nmbFollow.animAt < NMB_START_MS)) {
        nmbFollow.movingAt = now;
        nmbFollow.moving = !!nmb.glue && (nmbFollow.moving || now - nmbFollow.animAt < 2500) && nameMarkBuddyPanelMoving(nmb.glue.el);
      }
      const [x, y] = [nmb.x, nmb.y];
      nameMarkBuddyFollow();
      nmbFollow.turnAt = 0;
      nmbFollow.rest = nmb.x === x && nmb.y === y ? nmbFollow.rest + 1 : 0;
      nmbFollow.nap = nmbFollow.rest >= 3 && !nmbFollow.moving ? now + nameMarkBuddyNapMs(nmbFollow.rest, nmb.ride) : 0;
    }
    //: **No frames while it is still** (INBOX 1667, the owner's log: `nameMarkBuddyKeepUp` in rAF at 33
    //: calls a second, 5.7ms each): once it has held still for three looks and nothing it rides is
    //: moving, the loop does not ask for a frame at all until its nap is over; a timer asks then (a
    //: frame callback that returns at once still wakes the page sixty times a second). A cat riding its
    //: area's scroll is carried by the browser and looked at every 300ms, not 120.
    if (nmb.glue && (now < nmbFollow.until || nmbFollow.moving)) {
      if (nmbFollow.nap > now && !nmbFollow.moving) {
        //: **The look after a nap is taken in a task that follows a drawn frame** (INBOX 1741, the 20ms look: it
        //: ran in a frame callback, before the frame's style pass, and the figure's own 20Hz tempo writes
        //: since the last draw made its first box read settle them). `nmb.afterClean` waits for a page left
        //: clean and, writes still going after six tries, looks anyway. A wake (`nameMarkBuddyKeepUp` with
        //: `wake`) zeroes `timer`, which cancels the pending look.
        const own = (nmbFollow.timer = setTimeout(function nameMarkBuddyNapTask() {
          nmb.afterClean(function nameMarkBuddyNapLook() {
            if (nmbFollow.timer !== own || !nmb.glue) return;
            nmbFollow.timer = 0;
            nameMarkBuddyKeepUp(0, false);
            if (!nmbFollow.frame) return;
            nameMarkBuddyFollowFrame.cancel();
            nameMarkBuddyFollowFrame(performance.now());
          }, 3);
        }, Math.max(16, nmbFollow.nap - performance.now())));
      } else nameMarkBuddyFollowFrame.ask();
    }
    //: Its panel came to rest somewhere new: a floating button may be over it
    //: now (INBOX 521: content grew above a Library card, and it rode the
    //: card under New document).
    else queueNameMarkBuddyCheck();
  }

  //: **Followed for as long as its panel is animating** (INBOX 426, round
  //: 2). A panel moved by a transform (a card that slides in, a dock that
  //: eases open, a widget lifted while dragged) moves with no scroll and no
  //: resize to announce it, and a transition longer than the loop's second
  //: and a half used to be finished by the two-second look, eased, a beat
  //: late. So the loop runs on while anything that can move the panel is
  //: still animating: a transition or an animation of a property that places
  //: a box, on the panel or any of its ancestors, or a finite one that
  //: changes layout anywhere on the page (a sidebar easing its width moves
  //: every panel beside it). An endless one on an ancestor is followed while
  //: it runs, since the panel really does move every frame; an endless one
  //: elsewhere (a spinner, a shimmer) is not, so an idle page stays idle.
  const NMB_START_MS = 300;
  const NMB_PLACES = /^(transform|translate|scale|rotate|offset|inset|top|left|right|bottom|margin|padding|width|height|min-|max-|flex|grid|gap|border-width|font-size|all)/;
  const NMB_LAYOUT = /^(inset|top|left|right|bottom|margin|padding|width|height|min-|max-|flex|grid|gap|border-width|font-size|all)/;
  function nameMarkBuddyAnimProps(anim) {
    if (anim.transitionProperty) return [anim.transitionProperty];
    const known = NMB_ANIM_PROPS.get(anim.animationName);
    if (known) return known;
    try {
      const keys = new Set();
      for (const frame of anim.effect?.getKeyframes?.() || []) {
        for (const k of Object.keys(frame)) {
          if (!["offset", "computedOffset", "easing", "composite"].includes(k)) keys.add(k.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`));
        }
      }
      if (anim.animationName && keys.size) NMB_ANIM_PROPS.set(anim.animationName, [...keys]);
      return [...keys];
    } catch (e) {
      return ["all"];
    }
  }
  //: **What starts away from the panel moves it only by its layout** (L-general-4818): every button's press is a `scale`
  //: transition on the button, and each one had `getAnimations()` settle the whole page a frame after the press (91ms
  //: opening Settings, 53 on Notes, 46 on Chat at 4x). A named animation is known once it has been looked at.
  const NMB_ANIM_PROPS = new Map();
  function nameMarkBuddyMovesNothing(event, el) {
    const props = event.propertyName ? [event.propertyName] : NMB_ANIM_PROPS.get(event.animationName);
    if (!el || !props || !(event.target instanceof Node)) return false;
    const moves = event.target.contains(el) ? NMB_PLACES : NMB_LAYOUT;
    return !props.some((p) => moves.test(p));
  }
  //: **One look in 120ms** (INBOX 1591): `getAnimations()` settles the page's style, and
  //: `nameMarkBuddyCatchUp` asked on every frame of a move, after the frame's own writes
  //: (32 forced recalcs in 4.7 s at 4x). The answer stands for the loop's own 120ms unless
  //: something was set going since (`nmbFollow.animAt`).
  function nameMarkBuddyPanelMoving(el) {
    if (!el?.isConnected || typeof document.getAnimations !== "function") return false;
    const at = performance.now();
    const pm = nmbFollow.pm;
    if (pm.el === el && at - pm.at < 120 && pm.at >= nmbFollow.animAt && (pm.val || at - nmbFollow.animAt >= NMB_START_MS)) return pm.val;
    pm.el = el;
    pm.at = at;
    pm.val = false;
    pm.end = undefined;
    const buddy = document.getElementById("nm-buddy");
    for (const anim of document.getAnimations()) {
      if (anim.playState !== "running") continue;
      const target = anim.effect?.target;
      if (!target || !target.isConnected || buddy?.contains(target)) continue;
      const props = nameMarkBuddyAnimProps(anim);
      if (target.contains(el) ? props.some((p) => NMB_PLACES.test(p)) : props.some((p) => NMB_LAYOUT.test(p)) && Number.isFinite(anim.effect.getComputedTiming?.().endTime)) {
        pm.val = true;
        //: When it stops, on the frame clock, for the lead (`nameMarkBuddyFollowFrame.lead`); none for one that repeats.
        const end = anim.effect.getComputedTiming?.().endTime;
        pm.end = Number.isFinite(end) && anim.startTime !== null ? anim.startTime + end / (anim.playbackRate || 1) : undefined;
        break;
      }
    }
    return pm.val;
  }

  //: **Its idle motion at a companion's pace** (INBOX 426 x, the owner: "the
  //: companion showing makes everything noticeably slower", "heavy and
  //: glitchy"). A figure drawn in SVG that breathes, sways and twinkles by CSS
  //: animations inside the drawing (Atlas: twenty of them on a 455-node
  //: drawing) cannot be moved by the compositor: every frame the page
  //: restyles, lays out and repaints the whole drawing. Measured at 1440 with
  //: the page's own frame loop running: 165ms a second of main thread, 2.7ms a
  //: frame, for a 64 by 92 figure; paused, nothing. So while it is idle its
  //: drawing's animations are held and stepped on by hand twenty times a
  //: second, which a figure this small reads as the same motion, and held
  //: still while the page scrolls (its motion then competes with the one the
  //: reader is watching). A walk, a drag, or anything it is doing (a wave, a
  //: stretch, a landing) runs at full rate. Animations on the page's own
  //: boxes (the figure drawn in HTML, its host) are the compositor's and are
  //: left alone.
  const NMB_TEMPO_MS = 50;
  //: When the hold's hands show (the CSS's `.nmb-hold { opacity: 1 }` rules).
  const NMB_HOLD_SHOWN = '[data-pose="hang"], [data-travel="climb"], .nm-buddy-dragging, .nmb-act-stretch, .nmb-act-yawn, .nmb-act-cheer, .nmb-act-wake, .nmb-act-startle';
  //: The long, still acts are rest, and paced as rest: a stance, a nap, a
  //: book, a seat. Full rate is for the short ones, where it is moving.
  const NMB_RESTING_ACTS = new Set(["lie", "read", "beanbag", "chair", "nap", "peek", "peekside", "peekdown", "meditate", "crouch", "lounge", "rest", "drift", ...Object.keys(NMB_STANCES)]);
  const nmbTempo = { held: true, timer: 0, anims: [], at: 0, seen: 0, clock: new WeakMap(), slow: new WeakSet(), gap: new WeakMap(), ticks: 0, stride: 1 };
  //: **A prop's slow loop is stepped slowly** (audit 1101, row 17's pacer
  //: leftover). Each step of an animation inside the drawing restyles the whole
  //: figure (5,800 elements at rest, 134 ms of style a second at 4x CPU with
  //: ONE paced animation: the coil's 3 s breath, 1 to 1.06 times, a fraction of
  //: a pixel a step) and the 20Hz beat gave a loop of seconds forty steps a
  //: cycle. A prop's loop (`atl-prop`, atlas-life.js) is stepped about sixteen
  //: times a cycle instead, no oftener than 20Hz and no seldomer than 5Hz, so a
  //: quick one (a zap, a twinkle) keeps its rate and a slow one stops costing.
  const NMB_PROP_STEPS = 16;
  const NMB_PROP_GAP_MAX = 4;
  //: **The beat sleeps between steps** (audit 1103, the lag logs' forced
  //: layouts): with only slow props held (a coil's 3 s breath, every fourth
  //: beat), the 20Hz beat still read each animation's `playState` every 50ms,
  //: for a step that lands five times a second. When every animation is held
  //: and has a gap, the next beat is set at the gcd of the gaps and `ticks`
  //: moves on by as many, so the same beats step at the same times. Measured:
  //: wakes 20 a second to 4.6; style recalcs at 4x did not move (18.6 to 17.4,
  //: noise), so the idle restyle's other frames are the tail beat and the
  //: breath write (a30p-1103.md). A property of the pacer, not a global name
  //: (`tests/test_global_scope_ratchet.py`).
  nmbTempo.step = (anims, states, gaps) => {
    if (!anims.length) return 1;
    let g = 0;
    const gcd = (a, b) => (b ? gcd(b, a % b) : a);
    for (let i = 0; i < anims.length; i++) {
      const gap = gaps.get(anims[i]);
      if (!gap || states[i] !== "paused") return 1;
      g = gcd(g, gap);
    }
    return g || 1;
  };
  //: **A layer's 10Hz step is a gap of 2** (L-ui-modernisation-95): what steps every other beat (`slow`) lets the beat
  //: sleep through the one between, so the sitting Atlas (two head lags and the coil) wakes 10 times a second, not 20.
  function nameMarkBuddyPropGaps(anims, slow) {
    const gaps = new WeakMap();
    for (const anim of anims) {
      if (anim.id !== "atl-prop") {
        if (slow?.has(anim)) gaps.set(anim, 2);
        continue;
      }
      const ticks = Math.round(anim.effect.getTiming().duration / NMB_PROP_STEPS / NMB_TEMPO_MS);
      gaps.set(anim, Math.max(1, Math.min(NMB_PROP_GAP_MAX, ticks)));
    }
    return gaps;
  }
  //: Whether this beat steps `anim`: a prop's own gap, else every beat, or every
  //: other for what animates inside one of Atlas's layers (10Hz).
  function nameMarkBuddyDue(anim, beat) {
    const gap = nmbTempo.gap.get(anim);
    if (gap) return nmbTempo.ticks % gap === 0;
    return beat || !nmbTempo.slow.has(anim);
  }
  //: **The periodic look is not taken while an answer streams, nor on a page written since the idle moment**
  //: (chatspasm-1108: 54 to 364ms of forced style at 4x CPU, 300ms after Send, with the idle gate already open:
  //: each delta dirties the pane, and the beat after the idle callback read it before a frame drew it). The
  //: list it holds serves meanwhile; a streaming answer defers the look to 6s, a written page re-arms the idle
  //: gate eight times at most. An asked-for look (`seen` 0) is not held back.
  nmbTempo.calm = (now) => {
    if (nmbTempo.seen <= 0) return true;
    if (typeof chatStreaming !== "undefined" && chatStreaming && now - nmbTempo.seen < 6000) return false;
    if (nmbTempo.ready && nmb.pageAt > nmbTempo.readyAt && (nmbTempo.waits = (nmbTempo.waits || 0) + 1) < 8) {
      nmbTempo.ready = false;
      return false;
    }
    return true;
  };
  //: The pacer's side of `atlasTailCalm.rest.pacer` (atlas-life.js cannot see this file's names): input after a rest runs the
  //: next beat now, not up to a second later. The waker read `nmbTempo` from there and never ran (L-general-61).
  function nameMarkBuddyKick() {
    if (!nmbTempo.timer) return;
    clearTimeout(nmbTempo.timer);
    nameMarkBuddyTempo();
  }
  //: Hands the figure holds on by, while they are not shown: paused where they are, off the pacer's list.
  function nameMarkBuddyHideHands(buddy) {
    //: **Nor the hands it holds on by, while they are not shown** (Brief 34
    //: decision 7). The hold's reach (`.nmb-hold`, shown only hanging,
    //: carried or in a stretch, a yawn or a cheer) was stepped twenty times
    //: a second on a figure sitting or standing: each step restyled the
    //: drawing, and reading the next beat's play states paid for it (a 15s
    //: profile of the corner Atlas at rest: 494ms in this function). Hidden
    //: hands are paused where they are, and taken up again within a second
    //: of showing.
    if (!buddy.matches(NMB_HOLD_SHOWN)) {
      //: Read every state, then pause (lag log: `nameMarkBuddyTempo` 26ms, forced layout 25ms): a `pause()` ahead of
      //: the next animation's `playState` made that read settle the figure's style again.
      const hidden = nmbTempo.anims.filter((a) => a.effect.target.closest(".nmb-hold"));
      const running = hidden.filter((a) => a.playState === "running");
      nmbTempo.anims = nmbTempo.anims.filter((a) => !hidden.includes(a));
      for (const a of running) a.pause();
    }
  }
  //: **The beat reads after the frame's layout** (L-ui-modernisation-367: `getAnimations` and the play states in a
  //: timer laid out what the app had written since, 2 to 3 ms forced at 4x on a Library press). A beat whose timer was
  //: replaced while it waited (a kick clears it and beats at once) is dropped, so there is one beat chain.
  function nameMarkBuddyTempoLaid() {
    const id = nmbTempo.timer;
    if (typeof nmb.afterLayout !== "function") return nameMarkBuddyTempo();
    nmb.afterLayout(function nameMarkBuddyTempoBeat() {
      if (nmbTempo.timer === id) nameMarkBuddyTempo();
    });
  }
  //: **A kick reads after layout too** (L-general-439: `nameMarkBuddyTempo` in a 0ms timer as an act or a walk
  //: started read `getAnimations` in a timer, 89.8ms forced style of 912 elements at 4x on a resized dashboard).
  nmb.tempoNow = () => {
    nmbTempo.seen = 0;
    clearTimeout(nmbTempo.timer);
    nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, 0);
  };
  //: **Resting, there is no beat** (L-general-3388: asleep it still looked once a second, 25 restyles in 50 s of an untouched
  //: page). Everything held, nothing asked for: the pacer parks till an input, an act or a new face (`nmb.tempoWake`).
  //: "Motion at rest" set to move keeps it going.
  nmb.tempoWake = () => {
    if (!nmbTempo.parked || nmbTempo.timer) return;
    nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, 0);
  };
  nmb.parked = () => !!nmbTempo.parked;
  function nameMarkBuddyParks(buddy, now) {
    const calm = globalThis.atlasTailCalm;
    if (calm && !calm.rest.pacer) calm.rest.pacer = nameMarkBuddyKick;
    const acting = nmb.act && !NMB_RESTING_ACTS.has(nmb.act);
    nmbTempo.parked = K.nameMarkBuddyAtRest() && nmbTempo.seen > 0 && nmbTempo.held && !acting && !buddy.matches(".nm-buddy-dragging, .nmb-walking") && calm?.rest?.holds?.() !== false;
    if (nmbTempo.parked) nmbTempo.at = now;
    return nmbTempo.parked;
  }
  function nameMarkBuddyTempo() {
    nmbTempo.timer = 0;
    const buddy = document.getElementById("nm-buddy");
    if (!buddy || typeof buddy.getAnimations !== "function") {
      nmbTempo.anims = [];
      return;
    }
    const now = performance.now();
    //: **No read before a frame has drawn the last beat's steps** (chatspasm-1108: `states` 151 to 288ms and
    //: `getAnimations` 290 to 657ms of forced style at 4x CPU under load, a beat later than a step that was
    //: still waiting to be drawn). Frames slower than the 50ms beat read the figure's style twice for one
    //: picture; the beat waits a short while for the frame (three times at most), and the clock steps by
    //: elapsed time, so nothing is lost by it.
    if (nmbTempo.wrote && !nmbTempo.drawn && (nmbTempo.skips = (nmbTempo.skips || 0) + 1) < 4 && !document.hidden) {
      nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, 20);
      return;
    }
    nmbTempo.skips = 0;
    if (nameMarkBuddyParks(buddy, now)) return;
    //: Not while a page or popup is arriving: `getAnimations` flushes all the style it has dirtied (306ms at 4x, INBOX 1534).
    //: Nor behind a modal (INBOX 1587): the beats go on with the list it has.
    const due = now - nmbTempo.seen > 1000 && now >= (window.uiSettlingUntil || 0) && !nmb.written() && !nameMarkBuddyBehindCover() && nmbTempo.calm(now);
    //: **The periodic look waits for the page to be drawn** (the lag log: `avatars.js TimerHandler:setTimeout
    //: 623ms (forced layout 465ms)`; 15 reads, 596ms, max 514ms at 4x CPU across seven tab clicks, right after
    //: the hold below ended and the arriving page was still dirty). An idle callback runs after the frame that
    //: settled it, and the next beat takes the look. One asked for (`seen` set to 0: an act or a walk starting)
    //: is taken at once, as is any look where there is no idle callback.
    if (due && nmbTempo.seen > 0 && !nmbTempo.ready) {
      if (!nmbTempo.idle) {
        nmbTempo.idle = window.requestIdleCallback?.(() => {
          nmbTempo.idle = 0;
          nmbTempo.ready = true;
          nmbTempo.readyAt = performance.now();
        }, { timeout: 600 });
        if (nmbTempo.idle === undefined) nmbTempo.ready = true;
      }
    } else if (due) {
      nmbTempo.seen = now;
      nmbTempo.ready = false;
      nmbTempo.waits = 0;
      //: Atlas's layer roots (atlas.js, `atlasDrawFigure`) animate on the
      //: compositor; stepping them here would put them back on the main
      //: thread, so only what animates inside a drawing is paced.
      //: Nor a transition (round 7: a limb easing into a new pose, 420ms,
      //: which stepped at 10Hz juddered; it is over before it costs much),
      //: nor a move let go (`nameMarkBuddyBlend`, 480ms), for the same reason.
      //: Nor Atlas's blink (atlas.js, `atlasBlink`, 320ms): stepped at
      //: 10Hz its lid jumped in three steps. Nor the chest's breath (L-ui-modernisation-201: free on the compositor).
      nmbTempo.anims = buddy.getAnimations({ subtree: true }).filter((a) => a.effect?.target instanceof SVGElement && !(a.effect.target instanceof SVGSVGElement) && !(typeof CSSTransition === "function" && a instanceof CSSTransition) && a.id !== "nmb-blend" && a.id !== "atl-blink" && a.id !== "atl-breath" && a.playState !== "finished");
      nameMarkBuddyHideHands(buddy);
      //: **What animates inside one of Atlas's layers goes at half that**
      //: (libtl-0926, from the Atlas agent's report): a mood's small effects
      //: (sparkles, the thinking dots, a drop), each step of which is a
      //: layout and a repaint of its layer. Measured with one such effect
      //: (`atlasmoodfx.js`, INJECT=1): stepped at 20Hz, 40 paints and 20
      //: layouts a second; left to run free, 119 and 60, since a change
      //: inside an svg is the main thread's whatever layer it sits in. So they
      //: are stepped every other beat, 10Hz, which a sparkle this size reads
      //: as the same twinkle. (Since Atlas round 5 the moods draw their
      //: effects on layer roots, which are not paced at all; this is for
      //: whatever animates inside a layer next.)
      //: Not a limb's gesture in a move (`nameMarkBuddyLimbs`): 20Hz, not 10.
      nmbTempo.slow = new WeakSet(nmbTempo.anims.filter((a) => a.id !== "nmb-limb" && a.effect.target.closest("svg.atl-layer")));
      nmbTempo.gap = nameMarkBuddyPropGaps(nmbTempo.anims, nmbTempo.slow);
    }
    //: On the next multiple of the stride, so a gap's beat is the one that runs.
    const stride = nmbTempo.stride;
    nmbTempo.stride = 1;
    nmbTempo.ticks = stride > 1 ? (Math.floor(nmbTempo.ticks / stride) + 1) * stride : nmbTempo.ticks + 1;
    const beat = nmbTempo.ticks % 2 === 0;
    //: A walk is paced too (round 5 review): its steps inside a drawing's
    //: svg (Atlas's legs) laid out and repainted the figure every frame, 60
    //: layouts and 120 paints a second, while the walk itself (the host's
    //: translate) is the compositor's. An act or a drag still runs at full
    //: rate: those are short and are the moment it is being looked at.
    //: And in the large view (INBOX 669, the owner: "atlas's arm movements
    //: are jerky and not smooth"): there it is drawn 2.2 times over and is
    //: the one thing on screen, so a head turn stepped at 10Hz jumped 6
    //: degrees a step (atlas669-clicks.js), and the rig followed each arm's
    //: stepped gesture in jerks.
    const busy = (!!nmb.act && !NMB_RESTING_ACTS.has(nmb.act)) || buddy.classList.contains("nm-buddy-dragging") || !!nmb.visit;
    //: Busy with nothing held back by the pacer: every animation already runs
    //: at full rate and this beat has nothing to write, so it reads nothing
    //: either (the playState reads below settle style; a drag or a flight
    //: paid for them every 50ms, the lag log's L4).
    if (busy && !nmbTempo.held) {
      nmbTempo.at = now;
      if (!document.hidden) nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, 250);
      return;
    }
    //: Held, not stepped, while a scroll is under way and while a page or a
    //: popup is arriving (`uiSettlingUntil`, set by `switchTab` and
    //: `openSettingsModal`; INBOX 580, the owner: "the atlas companion and app
    //: in general is ever so slightly laggy"): each step inside a drawing is a
    //: layout and a repaint the arriving view's frames are waiting on.
    const still = now - nmbFollow.scrollAt < 300 || now < (window.uiSettlingUntil || 0);
    //: **At rest the pacer sleeps** (owner decision Q10; the lag log: `input 320ms`, 21 restyles a second): two seconds
    //: from the last input, in a calm state and not walking (`atlasTailCalm.rest`, atlas-life.js), the held animations
    //: stay where they are and the beat looks again in a second; the first input wakes it (`m.wake`).
    if (!busy && !buddy.classList.contains("nmb-walking") && globalThis.atlasTailCalm?.rest.on && performance.now() - atlasTailCalm.rest.at > atlasTailCalm.rest.after) {
      nmbTempo.at = now;
      nmbTempo.held = true;
      if (!document.hidden) nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, 1000);
      return;
    }
    //: **And not read either while held** (the lag log: `avatars.js TimerHandler:setTimeout 623ms
    //: (forced layout 465ms)`, 1.2 s at 4x CPU across seven tab clicks). The play states below are
    //: a style read, and a beat inside the arriving page's 400ms paid for the page's whole restyle
    //: to learn what it would not step anyway. Not busy and settling: look again after the hold (a
    //: scroll is not held this way: the pause below still lands within the beat).
    if (now < (window.uiSettlingUntil || 0) && !busy) {
      nmbTempo.at = now;
      if (!document.hidden) nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, NMB_TEMPO_MS * 2);
      return;
    }
    const step = Math.min(now - (nmbTempo.at || now), 250);
    //: Every read first, then every write: reading an animation's state
    //: after one has been stepped makes the page lay itself out again, once
    //: per animation (measured: 354 layouts a second, interleaved).
    const states = nmbTempo.anims.map((anim) => anim.playState);
    nmbTempo.held = !busy || states.includes("paused");
    let wrote = 0;
    nmbTempo.anims.forEach((anim, i) => {
      //: **A move that has ended stays ended** (INBOX 669, the owner: "when I
      //: click atlas, it often starts tilting to the left then just snaps
      //: back"). The list is read once a second, so it held an act's
      //: animations after the act's class came off and the stylesheet had
      //: cancelled them; `pause()` on a cancelled animation starts it again
      //: from its first frame, and every beat after stepped it on. So each
      //: act's gesture (a wave's arm, a look's head) played a second time,
      //: stepped at 10Hz, after the act had handed back (atlas669-clicks.js:
      //: the wave's probe back at -100 degrees 400ms after the act ended).
      if (states[i] === "idle" || states[i] === "finished") {
        nmbTempo.clock.delete(anim);
        return;
      }
      if (busy) {
        if (states[i] === "paused") {
          anim.play();
          wrote += 1;
        }
        nmbTempo.clock.delete(anim);
      } else if (states[i] !== "paused") {
        anim.pause();
        wrote += 1;
        nmbTempo.clock.set(anim, anim.currentTime || 0);
      } else if (!still && step > 0) {
        //: At the animation's own rate (a stride's, a manner's).
        const t = (nmbTempo.clock.get(anim) ?? 0) + step * (anim.playbackRate || 1);
        nmbTempo.clock.set(anim, t);
        if (nameMarkBuddyDue(anim, beat)) {
          anim.currentTime = t;
          wrote += 1;
        }
      }
    });
    nmbTempo.at = now;
    //: Drawn once a frame has run and a task after it (the frame's style is resolved by then). Only a beat that wrote
    //: asks (L-ui-modernisation-95): on an empty beat the look's rAF was a frame of its own, a restyle of every
    //: running animation of the figure.
    if (wrote) {
      nmbTempo.wrote = true;
      nmbTempo.drawn = false;
      afterFrames(() => setTimeout(() => (nmbTempo.drawn = true), 0), 1);
    } else nmbTempo.wrote = false;
    if (!busy && !still) nmbTempo.stride = nmbTempo.step(nmbTempo.anims, states, nmbTempo.gap);
    if (!document.hidden) nmbTempo.timer = setTimeout(nameMarkBuddyTempoLaid, nmbTempo.anims.length ? NMB_TEMPO_MS * nmbTempo.stride : 1000);
  }
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && !nmbTempo.timer) nameMarkBuddyTempo();
  });
  Object.assign(K, { NMB_GLIDE_PX, NMB_PLACES, NMB_RESTING_ACTS, nameMarkBuddyFollow, nameMarkBuddyKeepUp, nameMarkBuddyMovesNothing, nameMarkBuddyTempo, nmbFollow, nmbTempo });
  Object.assign(window, { nmbFollow, nmbTempo });
})();
