// atlas-props.js: the props' own loops, split from atlas-life.js (the file-size
// cap, tests/file_size_caps.json). `atlasPropLoops(box)` makes a figure's loops
// (called by `atlasFigure`, atlas.js) and `atlasPropLoops.frame` (`atlasPropsFrame`, called by the
// tail's frame in atlas-life.js) plays them while each prop shows. Loaded right
// after atlas-life.js in `LAZY_MODULES.atlasLife`.

(() => {
  //: **The props and icons have a life of their own** (INBOX 623, the owner:
  //: "can the atlas agent also animate the props and icons as well for
  //: various actions and behaviours??"). Each prop Atlas holds or shows is
  //: drawn in the arm, the head or the body it belongs to, so it already
  //: moves with the hand and the body (and the rig's and the act's hand-overs
  //: ease it, 250 to 500ms); here each gets a small motion of its own while it
  //: is shown: the lantern swings on its string and its star flickers, the
  //: bell sways from its top, the offline link sparks, the music's cups pulse,
  //: the moon on its ear rocks, the reading lenses catch the light, the book's
  //: pages lift and its constellation twinkles, the map's stars twinkle and
  //: the map rocks on its corner, the coil breathes, the startle's bubble
  //: wobbles and its "!" pops. Every turn is about the prop's grip (its
  //: string's top, its hinge, its corner, the ear), so the grip never leaves
  //: what holds it (atlas623-props.js). Each loop starts and ends at rest, so
  //: a still frame is the drawn pose: with Avatar animation off, under reduce
  //: motion, off screen or on a hidden tab they rest there (`atlasPropsFrame`).
  //: Web Animations of transform, rotate, scale and opacity only (the boot
  //: stylesheets are at their budget), run only while the prop is shown.
  //: [selector, grip [x, y] in the drawing's units (null: the element's own
  //: box, `box` its centre, `top` its top middle), frames, ms, stagger]
  const ATLAS_PROP_LOOPS = [
    //: Hand props: the lantern on its string (48.2, 61), the bell from its top.
    [".nmp-lantern", [48.2, 61], [{ rotate: "0deg" }, { rotate: "6deg" }, { rotate: "0deg" }, { rotate: "-5deg" }, { rotate: "0deg" }], 2600, 0],
    [".nmp-lantern .atl-sparkle", "box", [{ opacity: 1, scale: 1 }, { opacity: 0.55, scale: 0.86 }, { opacity: 0.95, scale: 1.08 }, { opacity: 0.7, scale: 0.94 }, { opacity: 1, scale: 1 }], 900, 0],
    [".nmp-bell", "top", [{ rotate: "0deg" }, { rotate: "4deg" }, { rotate: "0deg" }, { rotate: "-4deg" }, { rotate: "0deg" }], 2200, 0],
    [".nmp-cable .atl-prop-zap", null, [{ opacity: 1 }, { opacity: 0.15 }, { opacity: 1 }, { opacity: 0.4 }, { opacity: 1 }], 700, 0],
    //: Head props: the cups' glow to a beat, the moon rocking from its top
    //: (hung on the ear), the lenses' light.
    [".nmp-headphones .atl-prop-cup-glow", "box", [{ opacity: 1, scale: 1 }, { opacity: 0.5, scale: 0.75 }, { opacity: 1, scale: 1 }], 1000, 0.5],
    [".nmp-nightcap", "top", [{ rotate: "0deg" }, { rotate: "-7deg" }, { rotate: "0deg" }, { rotate: "5deg" }, { rotate: "0deg" }], 4200, 0],
    [".nmp-glasses .atl-prop-lens", null, [{ opacity: 1 }, { opacity: 0.72 }, { opacity: 1 }], 3200, 0.4],
    //: Ground props: the book's right page lifts from the spine and its left
    //: settles, its stars twinkle; the map rocks on its lower corner, its
    //: stars twinkle; the coil breathes about its middle.
    [".nmp-book .atl-prop-page:nth-of-type(2)", [31, 59.3], [{ scale: "1 1" }, { scale: "1 0.86" }, { scale: "1 1" }], 1700, 0],
    [".nmp-book .atl-prop-page:nth-of-type(1)", [31, 59.3], [{ scale: "1 1" }, { scale: "1 0.95" }, { scale: "1 1" }], 2300, 0],
    [".nmp-book .atl-node-dot", null, [{ opacity: 1 }, { opacity: 0.3 }, { opacity: 1 }], 1600, 0.2],
    [".nmp-map", [42, 92.4], [{ rotate: "0deg" }, { rotate: "1.6deg" }, { rotate: "0deg" }, { rotate: "-1.2deg" }, { rotate: "0deg" }], 3800, 0],
    [".nmp-map .atl-node-dot", null, [{ opacity: 1 }, { opacity: 0.3 }, { opacity: 1 }], 1800, 0.25],
    [".nmp-coil", [31, 72], [{ scale: "1 1" }, { scale: "1.03 1.06" }, { scale: "1 1" }], 3000, 0],
    //: Icons: the startle's bubble wobbles about its middle, its "!" pops.
    [".nmp-bubble", "box", [{ scale: "1 1" }, { scale: "1.03 0.97" }, { scale: "0.98 1.02" }, { scale: "1 1" }], 900, 0],
    [".atl-fx-bang", [10, 10], [{ scale: 1, rotate: "0deg" }, { scale: 1.18, rotate: "-6deg" }, { scale: 1, rotate: "0deg" }], 600, 0],
  ];
  function atlasPropLoops(box) {
    if (!box.animate) return [];
    const loops = [];
    for (const [sel, grip, frames, ms, stagger] of ATLAS_PROP_LOOPS) {
      box.querySelectorAll(sel).forEach((el, k) => {
        if (grip === "box" || grip === "top") {
          el.style.transformBox = "fill-box";
          el.style.transformOrigin = grip === "box" ? "50% 50%" : "50% 0";
        } else if (grip) el.style.transformOrigin = `${grip[0]}px ${grip[1]}px`;
        const anim = el.animate(frames, { duration: ms, iterations: Infinity, easing: NMB_CURVE.inOut, id: "atl-prop" });
        anim.cancel();
        //: Staggered rows (a constellation's stars) start a step apart.
        loops.push({ anim, el, root: el.closest(".nmp, .atl-fx-bang") || el, lag: (k * stagger * ms) % ms, on: false });
      });
    }
    return loops;
  }
  //: Each loop runs while its prop shows and motion is live, and is cancelled
  //: (its drawn pose) otherwise, not paused: the companion's pacer
  //: (`nameMarkBuddyTempo`) holds and steps by hand whatever animates inside
  //: its drawing while it idles, so a paused loop would still be stepped, and
  //: playing state is the pacer's to set while one runs. Read every eighth
  //: frame of the tail's loop: a prop's own fade-in is 0.16s, so it is moving
  //: by the time it is whole.
  //: A prop shows by a class (an act, a mood), which wakes the rig
  //: (`atlasRigWake`, `box.atlasDirtyAt`): it is looked for in the 1.5 s after
  //: a wake, its fade's time and more, and not again until the next (B87a: an
  //: opacity read every eighth frame was 22 forced restyles in a 1.3 s carry).
  function atlasPropsFrame(box, live, tick) {
    const loops = box.atlasPropLoops;
    if (!loops?.length || (live && tick % 8)) return;
    const set = (shown) => {
      for (const loop of loops) {
        const on = shown ? shown.get(loop.root) : false;
        if (on === loop.on) continue;
        loop.on = on;
        if (on) {
          loop.anim.play();
          loop.anim.currentTime = loop.lag;
        } else loop.anim.cancel();
      }
    };
    if (!live) {
      box.atlasPropsAt = 0;
      set(null);
      return;
    }
    if (box.atlasPropsAt > (box.atlasDirtyAt || 0) + 1500 || box.atlasPropsLooking) return;
    box.atlasPropsAt = performance.now();
    //: **The opacity is read in a task after a drawn frame, never in the tail's frame callback** (INBOX 1766, the
    //: owner's Windows log: "animation loops 73 ms", 47 to 137ms of forced style at 4x CPU, once a wake). The tail's
    //: step runs before the frame's style pass, so a read here paid for every class an act or a mood had written
    //: since the last draw; the read in the task that follows the frame (`atlasRigWake.afterPaint`, as the rig's own
    //: look) finds style settled. A prop's fade is 0.16s and the look is a frame late: the loop starts as it is whole.
    box.atlasPropsLooking = true;
    atlasRigWake.afterPaint(() => {
      box.atlasPropsLooking = false;
      //: Gone, hidden or not live since (`atlasPropsAt` zeroed): nothing to read.
      if (!box.isConnected || document.hidden || !box.atlasPropsAt) return;
      const shown = new Map();
      for (const loop of loops) if (!shown.has(loop.root)) shown.set(loop.root, +getComputedStyle(loop.root).opacity > 0.05);
      set(shown);
    }, 1);
  }
  atlasPropLoops.frame = atlasPropsFrame;
  window.atlasPropLoops = atlasPropLoops;
})();
