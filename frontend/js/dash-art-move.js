// dash-art-move.js: the larger constellation moved by hand: dragged, zoomed by wheel, pinch, key and button, and put
// back. The ways are the Graph's (graph-canvas-pointer.js, graph-render.js), so the two maps of one notebook answer
// alike. Classic script, wrapped; dash-art.js fetches it with dash-art-view.js, as `window.dashArtStill.move`.

(() => {
  //: A press that wobbles by less than this is still a press.
  const WOBBLE = 4;
  const WOBBLE_TOUCH = 9;
  const STEP = 1.3;
  const PAN_PX = 80;
  //: A flick goes on for this much of its last speed, in ms.
  const FLICK_MS = 160;

  //: The strip: further, closer and the whole sky, by `ways`.
  function artZoom(ways) {
    const bar = Object.assign(document.createElement("div"), { className: "graph-zoom art-zoom" });
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Zoom the sky");
    const button = (glyph, title, run) => Object.assign(smallButton(glyph, title, run), { type: "button", className: "icon-only graph-zoom-btn" });
    const [out, nearer, fit] = [
      button("ph:minus", "Zoom out (Ctrl+-)", ways.further),
      button("ph:plus", "Zoom in (Ctrl+Plus or Ctrl+=)", ways.nearer),
      button("ph:frame-corners", "Fit the whole sky (Ctrl+0)", ways.whole),
    ];
    bar.append(out, nearer, fit);
    let gone = false;
    return {
      bar,
      //: A button that can go no further says so, and with no star in view the way back is in words.
      limits({ least, most, lost }) {
        if (lost !== gone) {
          gone = lost;
          setLabel(fit, lost ? "ph:frame-corners Whole sky" : "ph:frame-corners");
          fit.classList.toggle("icon-only", !lost);
        }
        for (const [el, end] of [[out, least], [nearer, most]]) if (el.getAttribute("aria-disabled") !== String(end)) el.setAttribute("aria-disabled", String(end));
      },
    };
  }

  function artMoveKey(event, slide, ways) {
    const arrow = event.shiftKey && { ArrowRight: [-PAN_PX, 0], ArrowLeft: [PAN_PX, 0], ArrowUp: [0, PAN_PX], ArrowDown: [0, -PAN_PX] }[event.key];
    const run = arrow ? () => slide(...arrow) : { "+": ways.nearer, "=": ways.nearer, "-": ways.further, _: ways.further, 0: ways.whole }[event.key];
    if (!run || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    run();
  }

  //: `sky.camera()` is the view as dash-art.js `artCamera` has it, `sky.moved()` draws it, `sky.whole()` is a step out
  //: of everything to the whole sky.
  window.dashArtStill.move = function artMove(holder, sky) {
    const points = new Map();
    let moved = false;
    let speed = [0, 0];
    let last = 0;
    const place = (event) => {
      const box = holder.getBoundingClientRect();
      return [event.clientX - box.left, event.clientY - box.top];
    };
    const span = () => {
      const [a, b = a] = [...points.values()];
      return { middle: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], wide: Math.hypot(a[0] - b[0], a[1] - b[1]) };
    };
    const closer = (by, at, cut) => {
      sky.camera().closer(by, at, cut);
      sky.moved();
    };
    const slide = (dx, dy, cut) => {
      sky.camera().slide(dx, dy, cut);
      sky.moved();
    };

    //: Ahead of the star under the pointer (dash-art-touch.js): a sky being dragged names nothing and opens nothing.
    const on = {
      wheel(event) {
        event.preventDefault();
        const by = 2 ** zoomWheelDelta(event);
        //: A trackpad says it in many small steps, which are the motion itself; a mouse's one notch is eased.
        closer(by, place(event), Math.abs(by - 1) < 0.08);
      },
      pointerdown(event) {
        if (event.button > 1) return;
        //: The wheel pressed down pans too, not the browser's own scroll.
        if (event.button === 1) event.preventDefault();
        if (!points.size) [moved, speed, last] = [false, [0, 0], event.timeStamp];
        points.set(event.pointerId, place(event));
      },
      pointermove(event) {
        const was = points.get(event.pointerId);
        if (!was) return;
        //: Let go outside the window, which nobody told us of.
        if (event.pointerType === "mouse" && !event.buttons) {
          holder.classList.remove("is-dragged");
          return void points.clear();
        }
        const now = place(event);
        const wobble = event.pointerType === "touch" ? WOBBLE_TOUCH : WOBBLE;
        if (!moved && points.size < 2 && Math.hypot(now[0] - was[0], now[1] - was[1]) < wobble) return;
        if (!moved) {
          moved = true;
          for (const id of points.keys()) holder.setPointerCapture?.(id);
          holder.classList.add("is-dragged");
        }
        event.stopImmediatePropagation();
        const before = span();
        points.set(event.pointerId, now);
        const after = span();
        const [dx, dy] = [after.middle[0] - before.middle[0], after.middle[1] - before.middle[1]];
        const ms = Math.max(1, event.timeStamp - last);
        last = event.timeStamp;
        speed = [dx / ms, dy / ms].map((v, i) => v * 0.6 + speed[i] * 0.4);
        sky.camera().slide(dx, dy, true);
        if (points.size > 1 && before.wide > 0) sky.camera().closer(after.wide / before.wide, after.middle, true);
        sky.moved();
      },
      pointerup(event) {
        if (!points.delete(event.pointerId) || points.size || !moved) return;
        holder.classList.remove("is-dragged");
        //: Let go while it was moving, it goes on a little; held still first, it stays.
        if (event.timeStamp - last < 60 && Math.hypot(...speed) > 0.25) slide(speed[0] * FLICK_MS, speed[1] * FLICK_MS);
      },
      pointercancel(event) {
        points.delete(event.pointerId);
        if (!points.size) holder.classList.remove("is-dragged");
      },
      click(event) {
        if (!moved) return;
        moved = false;
        event.stopImmediatePropagation();
      },
      keydown: (event) => artMoveKey(event, slide, ways),
    };
    for (const [type, run] of Object.entries(on)) holder.addEventListener(type, run, { capture: true, passive: false });

    const ways = {
      nearer: () => closer(STEP),
      further: () => closer(1 / STEP),
      whole: () => sky.whole(),
    };
    return {
      ...artZoom(ways),
      //: The keys of every canvas, wherever in the window the focus is: true when it was one of them.
      key(event) {
        if (!(event.ctrlKey || event.metaKey) || event.altKey) return false;
        const run = { Equal: ways.nearer, NumpadAdd: ways.nearer, Minus: ways.further, NumpadSubtract: ways.further, Digit0: ways.whole, Numpad0: ways.whole }[event.code];
        run?.();
        return Boolean(run);
      },
    };
  };
})();
