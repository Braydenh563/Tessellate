// avatars-pace.js: the small faces' resting loops, moved in slow steps instead of at every frame (L-general-12901).
//
// A face breathes, sways and blinks for as long as it is on the page. These move groups inside an SVG, which the browser
// cannot hand to the compositor (the lids are under a clip), so one face at rest kept the page's own thread at work at every
// frame: a quarter of it in a 2560 by 1504 window at scale 2 (210 to 290 ms a second, 2 without), and every press landed on
// top of that. The motion itself is a pixel in two seconds. So its clock is set here, in one step for every face, five to
// ten times a second; a lid that is closing or opening gets thirty, one that rests, none, and a face out of sight none. The drawing, its timing and
// every rule that starts or stops a loop stay the sheet's own. The layered companion's loops are the compositor's
// already and are left alone, and so is any quick loop (a wag, a hop, a spin), where ten steps would show.
(() => {
  const SLOW = new Set(["atl-breathe", "atl-sway", "atl-hair-flow", "atl-lid-blink", "atl-liner-blink"]);
  const REST_MS = 100;
  //: Up to this wide, half as often is still under a sixth of a pixel a step.
  const SMALL_PX = 64;
  const QUICK_MS = 33;
  //: Nothing slower than this between two keyframes is quick.
  const QUICK_SPAN_MS = 600;

  //: animation → { began, delay, lasts, spans } on the page's timeline.
  const held = new Map();
  let timer = 0;
  const outOfSight = new WeakSet();
  //: What the sheet holds a face still with (05-sidebars-themes.css, 07-whiteboard-misc.css): out of view, a hidden window or
  //: the lock, a board gesture, a drag. A loop paused here no longer hears `animation-play-state`, so the clock asks itself.
  const HOLDERS = ".atl-off, [data-atlas-hidden], .nm-board-held, .nm-buddy-dragging";
  const lifted = new MutationObserver(() => {
    lifted.disconnect(); // `tick` watches again whatever still holds
    timer ||= setTimeout(tick, 0);
  });
  const sight = new IntersectionObserver((seen) => {
    for (const { target, isIntersecting } of seen) outOfSight[isIntersecting ? "delete" : "add"](target);
    if (held.size) timer ||= setTimeout(tick, 0);
  });

  //: The stretches between keyframes, as shares of the loop: whether anything moves in it, and how fast.
  function spansOf(effect, lasts) {
    //: A loop that runs back and forth has no rest here to read off.
    if (effect.getTiming().direction !== "normal") return [{ to: 1, still: false, quick: false }];
    const frames = effect.getKeyframes();
    const said = (frame) => JSON.stringify({ ...frame, offset: 0, computedOffset: 0, easing: "", composite: "" });
    return frames.slice(1).map((frame, i) => {
      const from = frames[i].computedOffset;
      return { to: frame.computedOffset, still: said(frame) === said(frames[i]), quick: (frame.computedOffset - from) * lasts < QUICK_SPAN_MS };
    });
  }

  //: Moves one loop to `now`; how long until it wants the next step.
  function step(anim, loop, now) {
    const at = (((now - loop.began - loop.delay) % loop.lasts) + loop.lasts) % loop.lasts;
    const span = loop.spans.find((s) => at < s.to * loop.lasts) || loop.spans[0];
    const wait = span.to * loop.lasts - at;
    //: One step into a rest puts it exactly there; after that there is nothing to set.
    if (!span.still || loop.last !== span) anim.currentTime = now - loop.began;
    loop.last = span;
    return span.still ? wait : Math.min(wait, span.quick ? QUICK_MS : loop.rest);
  }

  function tick() {
    timer = 0;
    if (document.hidden) return; // `visibilitychange` below starts it again
    const now = document.timeline.currentTime;
    //: A face that has gone. One the sheet stopped says so (`animationcancel`): asking each loop how it stands works out the
    //: page's styles, in the middle of whatever is being opened.
    for (const [anim, loop] of [...held]) if (!loop.face.isConnected) held.delete(anim);
    let next = Infinity;
    for (const [anim, loop] of held) {
      if (outOfSight.has(loop.face)) continue;
      const holder = loop.face.closest(HOLDERS);
      if (holder) {
        loop.heldAt ??= now;
        lifted.observe(holder, { attributes: true, attributeFilter: ["class", "data-atlas-hidden"] });
        continue;
      }
      //: It goes on from where it stood, as the sheet's own hold does.
      if (loop.heldAt !== null) loop.began += now - loop.heldAt;
      loop.heldAt = null;
      next = Math.min(next, step(anim, loop, now));
    }
    //: Never two wakes for two loops a few milliseconds apart. Nothing in sight or all of it held: `sight` and `lifted` start it again.
    if (next < Infinity) timer = setTimeout(tick, Math.max(QUICK_MS, next));
  }

  function hold(anim) {
    const { delay, duration } = anim.effect.getTiming();
    if (held.has(anim) || !(duration > 0)) return;
    const now = document.timeline.currentTime;
    const face = anim.effect.target.ownerSVGElement;
    sight.observe(face);
    held.set(anim, { face, rest: parseFloat(face.getAttribute("width")) <= SMALL_PX ? 2 * REST_MS : REST_MS, began: now - (anim.currentTime ?? 0), delay, lasts: duration, spans: spansOf(anim.effect, duration), last: null, heldAt: null });
    anim.pause();
    timer ||= setTimeout(tick, QUICK_MS);
  }

  document.addEventListener("animationstart", (event) => {
    if (!SLOW.has(event.animationName) || !(event.target instanceof SVGElement)) return;
    for (const anim of event.target.getAnimations()) if (anim.animationName === event.animationName) hold(anim);
  });
  document.addEventListener("animationcancel", (event) => {
    if (SLOW.has(event.animationName)) for (const [anim] of [...held]) if (anim.effect?.target === event.target && anim.animationName === event.animationName) {
      held.delete(anim);
      anim.cancel(); // this comes a frame after the sheet ended it: a step set in between had brought it back, for good
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && held.size) timer ||= setTimeout(tick, 0);
  });
  window.facePace = { held };
})();
