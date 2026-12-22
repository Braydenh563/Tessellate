// atlas-flat.js: the flat figure, split from atlas-life.js (LEDGER L624, the
// 800-line bar). While the page scrolls, the companion's 926 parts are swapped
// for one picture of their held pose; the rest and the scroll hold in
// atlas-life.js call `atlasTailCalm.flat?.*`, which this file attaches (loaded
// right after it, in `LAZY_MODULES.atlasLife`). It adds no global name.

(() => {
  //: **The flat figure** (L-ui-modernisation-251, L-world-class-771): while the page scrolls the 926-element figure is
  //: swapped for one picture of its held pose, an `<img>` in the same box, and swapped back at the quiet spell. Holding the
  //: loops alone left every scroll frame paying for the render tree (companioncpu.js: +1.16 ms a wheel step over off, the
  //: cap is 1; a trace put it in style, prepaint, hit test and the 103 layers alike, and no containment or layer change
  //: moved it, the row's bisect); only a figure out of the render tree reached off. The picture is the live parts'
  //: computed styles written inline into an SVG `<foreignObject>` with the look's gradients, so every rule, mood and
  //: animation's held value is drawn as the page draws it. The rest draws it ahead, in idle slices (`soon`), so a scroll
  //: from rest swaps on its first step; a scroll from a moving pose draws it in slices under the hold. Any change on the
  //: companion or the root while drawn or shown (`version`) throws it away, and a pose with a running animation (a
  //: blink) is not swapped, so the swap back is to the pose the picture showed.
  const ATLAS_FLAT_BOX = ["display", "position", "left", "top", "right", "bottom", "width", "height", "margin-left", "margin-top", "box-sizing", "overflow-x", "overflow-y", "background-color", "background-image", "border-radius", "box-shadow", "z-index"];
  const ATLAS_FLAT_PAINT = ["transform", "transform-origin", "transform-box", "rotate", "scale", "translate", "opacity", "filter", "visibility", "clip-path", "mask", "isolation", "mix-blend-mode"];
  const ATLAS_FLAT_INHERIT = ["fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "stroke-dashoffset", "stroke-miterlimit", "color", "paint-order", "shape-rendering", "visibility"];
  const ATLAS_FLAT_SVG = ["display", "overflow", "stop-color", "stop-opacity", "flood-color", "flood-opacity", "vector-effect", "d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height"];
  //: Read per kind: an HTML box, the outer svg (a box that paints), an svg part. Inherited paint is compared with the parent's.
  const ATLAS_FLAT_PROPS = {
    html: [...new Set([...ATLAS_FLAT_BOX, ...ATLAS_FLAT_PAINT, ...ATLAS_FLAT_INHERIT])],
    outer: [...new Set([...ATLAS_FLAT_BOX, ...ATLAS_FLAT_PAINT, ...ATLAS_FLAT_INHERIT])],
    svg: [...new Set([...ATLAS_FLAT_PAINT, ...ATLAS_FLAT_INHERIT, ...ATLAS_FLAT_SVG])],
  };
  const ATLAS_FLAT_INHERITED = new Set(ATLAS_FLAT_INHERIT);
  //: The box's own move (the lean, a mood's squash, an act's sway) stays on the box, which holds the picture too.
  const ATLAS_FLAT_OWN = new Set(["transform", "rotate", "scale", "translate", "filter", "opacity", "position", "left", "top", "right", "bottom", "margin-left", "margin-top"]);
  //: A geometry property the drawing set as an attribute is in the copy already (CSS sets `rx` and `ry` on one cheek).
  const ATLAS_FLAT_GEOMETRY = new Set(["d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height"]);
  const ATLAS_FLAT_SLICE_MS = 4;
  const ATLAS_FLAT_QUIET = new Set(["data-nmb-far", "data-nmb-hush", "data-atl-tail"]);
  const ATLAS_FLAT_SERVERS = "defs, mask, clipPath, pattern, linearGradient, radialGradient, filter, symbol, marker";
  atlasTailCalm.flat = { version: 0, ready: null, job: null, shown: null, observer: null, base: null, styles: null, dirty: new Set(), animAt: null, reads: 0 };
  //: The values a bare element of each kind computes to, read once: only what differs is written.
  atlasTailCalm.flat.defaults = () => {
    const f = atlasTailCalm.flat;
    if (f.base) return f.base;
    const ns = "http://www.w3.org/2000/svg";
    const host = document.createElement("span");
    const svg = document.createElementNS(ns, "svg");
    host.appendChild(svg);
    document.body.appendChild(host);
    const base = {};
    //: **Every probe is in the tree before the first is read** (L-general-539: each tag was appended and then read, 23
    //: style recalcs, 27ms at 4x CPU): one write pass, then the reads, which share one recalc.
    const probes = [];
    for (const tag of ["span", "svg", "g", "path", "ellipse", "rect", "circle", "title", "defs", "linearGradient", "radialGradient", "stop", "filter", "clipPath", "mask", "use", "polygon", "line", "polyline"]) {
      const el = tag === "span" ? document.createElement("span") : document.createElementNS(ns, tag);
      (tag === "span" || tag === "svg" ? host : svg).appendChild(el);
      probes.push([tag, el]);
    }
    for (const [tag, el] of probes) {
      const cs = getComputedStyle(el);
      base[tag] = {};
      for (const p of ATLAS_FLAT_PROPS.html.concat(ATLAS_FLAT_SVG)) base[tag][p] = cs.getPropertyValue(p);
    }
    host.remove();
    return (f.base = base);
  };
  //: One element's inline style for the copy: each property that differs from what the copy would compute without it.
  atlasTailCalm.flat.styleOf = (src, cs, parent, root, base) => {
    const svgPart = src.namespaceURI === "http://www.w3.org/2000/svg" && src.parentNode?.namespaceURI === "http://www.w3.org/2000/svg";
    const props = svgPart ? ATLAS_FLAT_PROPS.svg : src.localName === "svg" ? ATLAS_FLAT_PROPS.outer : ATLAS_FLAT_PROPS.html;
    const b = base[src.localName] || base.g;
    const vals = {};
    let css = "";
    for (const p of props) {
      const v = cs.getPropertyValue(p);
      vals[p] = v;
      if (root && ATLAS_FLAT_OWN.has(p)) continue;
      if (svgPart && ATLAS_FLAT_GEOMETRY.has(p)) {
        const a = src.getAttribute(p);
        if (a !== null && (p === "d" || parseFloat(a) === parseFloat(v))) continue;
      }
      const inherit = ATLAS_FLAT_INHERITED.has(p);
      if (root ? v !== b[p] || inherit : v !== (inherit ? parent[p] : b[p])) css += `${p}:${v.replace(/"/g, "'")};`;
    }
    //: A part drawn by nothing (out of the render tree, or wholly see-through) and not a paint server is left out of the
    //: picture: about half the figure's 926 parts, a third of its path data, by the look's own alternates.
    const off = !root && (vals.display === "none" || cs.opacity === "0") && !src.closest(ATLAS_FLAT_SERVERS);
    return { vals, css, off };
  };
  //: The copy of a subtree, its styles inline, in slices of `ATLAS_FLAT_SLICE_MS` (a scroll's frames go between them), each in a
  //: frame's rAF: a timer slice was a new task, whose clock moved every running animation, so its first read restyled 582
  //: to 1,209 elements, 122 to 444 ms forced over 8 tab visits at 4x (L-general-1110); in the frame it is the frame's own.
  //: With `keep` (the figure, not the defs) each element's style is kept in `f.styles` and read again only when the
  //: watch marked it or an ancestor (`f.dirty`) or one of its animations moved: a hold just after the rest woke (a
  //: pointer, then a wheel) reads a few dozen elements, not 926.
  atlasTailCalm.flat.copy = async (src, version, ids, keep) => {
    const f = atlasTailCalm.flat;
    const base = f.defaults();
    const styles = keep && f.styles ? f.styles : new Map();
    const dirty = new Set(keep && f.styles ? f.dirty : []);
    const moved = new Set();
    if (keep) {
      //: An animation moves its own element only (they run transform, rotate, scale, translate and opacity, none inherited).
      for (const a of src.closest("#nm-buddy")?.getAnimations({ subtree: true }) || []) if (Math.abs((a.currentTime ?? -1) - (f.animAt?.get(a) ?? -1e9)) > 1) moved.add(a.effect?.target);
      //: A mark above the figure (a class on the companion) is all of it.
      for (const d of dirty) if (d !== src && d?.contains?.(src)) dirty.add(src);
    }
    const copy = src.cloneNode(true);
    //: Each part's styles are a rule of the picture's own sheet, keyed by this copy's tag and the part's place.
    const tag = `p${(f.copies = (f.copies || 0) + 1)}`;
    const rules = [];
    const from = [src, ...src.querySelectorAll("*")];
    const to = [copy, ...copy.querySelectorAll("*")];
    const vals = new Map();
    const gone = new Set();
    let t = performance.now();
    for (let i = 0; i < from.length; i += 1) {
      if (performance.now() - t > ATLAS_FLAT_SLICE_MS) {
        await new Promise((go) => afterFrames(go, 1));
        if (f.version !== version) return null;
        t = performance.now();
      }
      const el = from[i];
      if (dirty.has(el.parentNode)) dirty.add(el);
      if (gone.has(el.parentNode)) {
        gone.add(el);
        continue;
      }
      let s = styles.get(el);
      if (!s || dirty.has(el) || moved.has(el)) {
        s = f.styleOf(el, getComputedStyle(el), vals.get(el.parentNode), i === 0, base);
        styles.set(el, s);
        f.reads += 1;
      }
      vals.set(el, s.vals);
      if (s.off) {
        gone.add(el);
        to[i].remove();
        continue;
      }
      to[i].removeAttribute("style");
      if (!ids) to[i].removeAttribute("id");
      if (s.css) {
        to[i].setAttribute("data-f", `${tag}-${i}`);
        rules.push(`[data-f="${tag}-${i}"]{${s.css}}`);
      }
    }
    if (keep) {
      f.styles = styles;
      f.dirty = new Set();
      f.animAt = new Map((src.closest("#nm-buddy")?.getAnimations({ subtree: true }) || []).map((a) => [a, a.currentTime ?? -1]));
    }
    //: A sheet, not style attributes: the page's CSP refuses a style attribute set from script, and the picture is text
    //: the frontend lint reads too. Escaped for XML (a value with `<` or `&` would end the element).
    const sheet = rules.join("").replace(/&/g, "&amp;").replace(/</g, "&lt;");
    return `<style>${sheet}</style>${new XMLSerializer().serializeToString(copy)}`;
  };
  //: Draw the picture of `box` as it stands. Resolves to it, or to null when anything changed while it was drawn.
  atlasTailCalm.flat.draw = async (box) => {
    const f = atlasTailCalm.flat;
    const version = f.version;
    //: The defs change with the look or the theme, which drop the kept styles too: kept with them.
    if (!f.styles) f.defs = new Map();
    const body = await f.copy(box, version, false, true);
    if (body === null || f.version !== version) return null;
    //: The look's gradients and clips live in a hidden svg under <body> (`atlasDefs`), referred to by id.
    const hosts = new Set();
    for (const m of body.matchAll(/(?:url\(['"]?#|href="#)([\w-]+)/g)) {
      const el = document.getElementById(m[1]);
      const host = el && !box.contains(el) && el.closest("svg");
      if (host) hosts.add(host);
    }
    let defs = "";
    for (const host of hosts) {
      const part = f.defs.get(host) ?? (await f.copy(host, version, true));
      if (part === null) return null;
      f.defs.set(host, part);
      defs += part;
    }
    //: Ids stay on the defs' parts (the gradients are found by them); the copy of the figure drops its own.
    const w = box.offsetWidth;
    const h = box.offsetHeight;
    //: The glow, the rings and the tail reach past the 64 by 92 box: one box's width or height each way holds them.
    const pad = Math.ceil(Math.max(w, h));
    const W = w + 2 * pad;
    const H = h + 2 * pad;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}"><foreignObject width="${W}" height="${H}"><div xmlns="http://www.w3.org/1999/xhtml" class="at"><style>.at{position:absolute;left:${pad}px;top:${pad}px;width:${w}px;height:${h}px}.ad{position:absolute;width:0;height:0;overflow:hidden}</style><div class="ad">${defs}</div>${body}</div></foreignObject></svg>`;
    const img = new Image(W, H);
    img.className = "atl-flat";
    img.alt = "";
    img.setAttribute("aria-hidden", "true");
    img.decoding = "async";
    const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
    img.src = url;
    try {
      await img.decode();
    } catch (e) {
      return null;
    } finally {
      URL.revokeObjectURL(url);
    }
    if (f.version !== version) return null;
    img.style.left = img.style.top = `${-pad}px`;
    img.style.width = `${W}px`;
    img.style.height = `${H}px`;
    return { img, box, version };
  };
  //: Anything that changes on the companion or the root (a class, a mood, a drawn path, the theme) is a new pose. Not
  //: a blink (`atl-blinking` on and off, about every 4 s at rest): it ends in the pose it began in, and a picture drawn
  //: or swapped while one runs is refused by its running animation (`still`, `same`).
  atlasTailCalm.flat.blink = (m) => m.attributeName === "class" && (m.oldValue || "").replace(/\s*\batl-blinking\b/, "") === (m.target.getAttribute("class") || "").replace(/\s*\batl-blinking\b/, "");
  //: It watches on the figure's own observer (atlas-motion.js `atlasRigWake.share`), not one of its own.
  atlasTailCalm.flat.watch = (buddy) => {
    const f = atlasTailCalm.flat;
    const box = buddy.querySelector(".atl-figure-box");
    if (f.watching && f.watching === box?.atlasRig?.observer) return true;
    f.styles = null;
    f.watchBox = box;
    f.watching = atlasRigWake.share(box, [
      [buddy, { attributes: true, attributeOldValue: true, childList: true, characterData: true, subtree: true }],
      [document.documentElement, { attributes: true }],
    ]);
    return !!f.watching;
  };
  //: Every record of the shared observer comes here first; none while the picture does not watch.
  atlasTailCalm.flat.take = (records) => {
    const f = atlasTailCalm.flat;
    if (!f.watching || records.every((m) => f.blink(m) || f.quiet(m))) return;
    for (const m of records) f.mark(m);
    f.version += 1;
    f.ready = null;
    if (atlasTailCalm.rest.on) f.soon(f.watchBox.closest("#nm-buddy"));
  };
  //: What a change makes stale in the kept styles: an element's subtree, or nothing for a path's `d` (an attribute the copy
  //: carries) and the flags no drawn rule reads (`data-nmb-far` and `data-nmb-hush` set pointer events, `data-atl-tail` nothing; a test
  //: holds that); a node added or removed, or the root, makes all of it stale.
  atlasTailCalm.flat.mark = (m) => {
    const f = atlasTailCalm.flat;
    if (f.blink(m) || f.quiet(m) || f.calm(m)) return;
    if (m.type === "childList" || m.target === document.documentElement) f.styles = null;
    else if (m.attributeName !== "d") f.dirty.add(m.target);
  };
  //: **The rest's pause marks nothing stale** (L-general-1786): `atl-calm` sets only `animation-play-state`, and an
  //: animation whose time moved is read again by itself (`moved` in `copy`); marked, each class put the loop's whole
  //: subtree (a layer each) to be read again, 9,549 style reads in 18 redraws over 14 tab switches at rest.
  atlasTailCalm.flat.calm = (m) => m.attributeName === "class" && m.target !== document.documentElement && (m.oldValue || "").replace(/\s*\batl-calm\b/, "").trim() === (m.target.getAttribute("class") || "").replace(/\s*\batl-calm\b/, "").trim();
  //: The two flags no drawn rule reads change no picture (a pointer near the companion sets `data-nmb-far`).
  //: `data-scrolling` on the root (a page scroll gesture) names only list rows: no drawn rule reads it, and each toggle
  //: dropped every kept style and redrew all 926 parts (L-chat-534).
  atlasTailCalm.flat.quiet = (m) => m.type === "attributes" && (m.target === document.documentElement ? m.attributeName === "data-scrolling" : ATLAS_FLAT_QUIET.has(m.attributeName));
  atlasTailCalm.flat.unwatch = () => {
    const f = atlasTailCalm.flat;
    const box = f.watchBox;
    f.watching = null;
    f.watchBox = null;
    atlasRigWake.unshare(box);
    f.styles = null;
    f.version += 1;
    f.ready = null;
  };
  //: A pose is held when nothing under the companion runs (the rest and the scroll hold pause every endless loop).
  atlasTailCalm.flat.running = (buddy) => buddy.getAnimations({ subtree: true }).filter((a) => a.playState === "running");
  atlasTailCalm.flat.still = (buddy) => !atlasTailCalm.flat.running(buddy).length;
  //: **Its end is waited for, not asked for** (L-general-3388: asked each second, a 2.2 s easing was a style flush a second).
  //: An endless move has none: it is looked at again in a minute, or when the figure next changes.
  atlasTailCalm.flat.ended = (moves, then) => {
    if (moves.some((a) => a.effect?.getComputedTiming().endTime === Infinity)) return setTimeout(then, 60000);
    Promise.allSettled(moves.map((a) => a.finished)).then(then);
    return -1;
  };
  //: And it is the drawn one when every animation stands within two frames of where it stood when drawn: a loop
  //: played and paused again changes no attribute, so the observer cannot see it, but its time moved.
  atlasTailCalm.flat.times = (buddy) => buddy.getAnimations({ subtree: true }).map((a) => a.currentTime ?? -1);
  atlasTailCalm.flat.same = (a, b) => a.length === b.length && a.every((t, i) => Math.abs(t - b[i]) <= 34);
  //: Draw it now if the pose is held and nothing is drawn or drawing; `then` runs with the picture, `miss` without.
  atlasTailCalm.flat.prepare = (buddy, then, miss) => {
    const f = atlasTailCalm.flat;
    const box = buddy.querySelector(":scope .atl-figure-box:not(.atl-off)");
    if (!box?.isConnected || box.closest(".nm-viewer-figure")) return;
    //: A figure whose observer was replaced (taken off the page and back) is watched again from scratch.
    if (f.watching && f.watching !== box.atlasRig?.observer) f.unwatch();
    if (f.ready?.box === box && f.ready.version === f.version) return then?.(f.ready);
    if (f.job) return f.job.then((r) => (r ? then?.(r) : miss?.()));
    //: A finite move still running (the tail easing home from its rest sway, a blink) would be drawn half way.
    if (!f.still(buddy) || !f.watch(buddy)) return miss?.();
    const times = f.times(buddy);
    f.job = f.draw(box).then((r) => {
      f.job = null;
      if (r && r.version === f.version && f.same(times, f.times(buddy))) f.ready = Object.assign(r, { times });
      return f.ready;
    });
    f.job.then((r) => (r ? then?.(r) : miss?.()));
  };
  //: The rest draws it ahead, when the page is idle: a scroll from rest then swaps on its first step.
  atlasTailCalm.flat.soon = (buddy) => {
    const f = atlasTailCalm.flat;
    if (!buddy || buddy.id !== "nm-buddy" || f.ready || f.job || f.soonAt) return;
    const idle = globalThis.requestIdleCallback || ((fn) => setTimeout(fn, 200));
    //: **The look is made on a clean page** (the owner's lag log, graph tab: `bundle.js TimerHandler:setTimeout 104ms
    //: (forced layout 80ms)`; at 4x an idle callback here measured 109ms with 68ms forced): `still` asks the figure's
    //: animations, which flushes the style of whatever the app wrote since (the graph's arrival, a list drawn), and the
    //: draw reads every part. `nmb.afterClean` runs it in a frame's own update after its layout, and gives the look up
    //: to the one-second retry when the page is still being written (`soonAt` holds the place meanwhile).
    const look = () => {
      f.soonAt = 0;
      if (!atlasTailCalm.rest.on || f.ready || f.job || atlasTailCalm.scroll.on) return;
      const again = () => (f.soonAt = 0, f.soon(buddy));
      //: A blink or the entrance still running is waited out; a pointer passing (`data-atlas-pass`, L-ui-modernisation-367: drawn
      //: there, the copy's style reads and clone landed between two moves of the pass) is looked at again in a second.
      //: A spell resting (L-general-438) keeps its own keyframes running, so the figure is never still: asked each
      //: second, `still` was a style flush a second for the spell's minutes. Its class is looked at, not its animations.
      //: Nor under a board's pan or zoom (`data-board-moving`, L-mindmap-35): each slice's style reads flushed the frame the
      //: gesture had just dirtied (mapperf 200 topics at 4x, Atlas on: 190 ms of a pan in `copy`); the gesture holds the loops.
      if (/\bnmb-act-/.test(buddy.className) || buddy.hasAttribute("data-board-moving") || document.documentElement.hasAttribute("data-atlas-pass")) return void (f.soonAt = setTimeout(again, 1000));
      const moves = f.running(buddy);
      if (moves.length) f.soonAt = f.ended(moves, again);
      else f.prepare(buddy);
    };
    const retry = () => (f.soonAt = setTimeout(() => (f.soonAt = 0, f.soon(buddy)), 1000));
    f.soonAt = idle(() => {
      if (!atlasTailCalm.rest.on || f.ready || f.job || atlasTailCalm.scroll.on) return void (f.soonAt = 0);
      if (typeof nmb === "object" && nmb.afterClean) {
        f.soonAt = -1;
        nmb.afterClean(look, 6, retry);
      } else look();
    }, { timeout: 1000 });
  };
  //: Swap: the picture in, the live parts out of the render tree (`data-atl-flat`, the CSS), while `holding()` still says so.
  //: A pose still settling is looked at again every 150 ms, eight times, while the hold lasts.
  atlasTailCalm.flat.hold = (buddy, holding, tries = 8) => {
    const f = atlasTailCalm.flat;
    const again = () => tries > 0 && setTimeout(() => holding() && !f.shown && f.hold(buddy, holding, tries - 1), 150);
    f.prepare(buddy, (r) => {
      if (!holding() || f.shown || !r.box.isConnected) return;
      if (r.version !== f.version || !f.still(buddy) || !f.same(r.times, f.times(buddy))) {
        f.ready = null;
        return again();
      }
      clearTimeout(f.lapseAt);
      //: The swap's own writes are not a new pose: the watch ends here, its kept styles stay until the release.
      f.watching = null;
      atlasRigWake.unshare(f.watchBox);
      r.loops = f.keep(buddy, r.box);
      r.box.appendChild(r.img);
      r.box.dataset.atlFlat = "";
      f.shown = r;
    }, again);
  };
  //: Leaving the rest plays the loops: the picture is kept a moment for a scroll that woke it (the wheel stirs the rest
  //: before the hold), then the watch ends; a moving figure would feed the observer every frame.
  atlasTailCalm.flat.lapse = () => {
    const f = atlasTailCalm.flat;
    clearTimeout(f.lapseAt);
    f.lapseAt = setTimeout(() => !f.shown && !atlasTailCalm.scroll.on && f.unwatch(), 500);
  };
  //: **Out of the render tree, `display: none`** (the bisect: `content-visibility: hidden` left +0.6 ms a step, none +0.2),
  //: which ends a CSS animation: each one under the box is kept here by its element and name, at its time and state.
  atlasTailCalm.flat.keep = (buddy, box) => buddy.getAnimations({ subtree: true }).filter((a) => a.animationName && a.effect?.target !== box && box.contains(a.effect?.target)).map((a) => ({ a, el: a.effect.target, name: a.animationName, pseudo: a.effect.pseudoElement || null, t: a.currentTime, paused: a.playState === "paused" }));
  //: And given back: the style's new animation of that name on that element takes the kept time and state, and every
  //: list that held the old one (the rest's, the scroll hold's) holds the new one, so their play() plays it.
  atlasTailCalm.flat.restore = (buddy, kept) => {
    const now = new Map();
    for (const a of buddy.getAnimations({ subtree: true })) if (a.animationName) now.set(a.effect?.target, [...(now.get(a.effect?.target) || []), a]);
    const swap = new Map();
    for (const k of kept || []) {
      const n = (now.get(k.el) || []).find((a) => a.animationName === k.name && (a.effect.pseudoElement || null) === k.pseudo);
      if (!n) continue;
      if (k.t !== null) n.currentTime = k.t;
      if (k.paused && n.playState !== "paused") n.pause();
      swap.set(k.a, n);
    }
    for (const held of [atlasTailCalm.scroll.held, atlasTailCalm.rest.held]) {
      if (held) for (let i = 0; i < held.length; i += 1) held[i] = swap.get(held[i]) || held[i];
    }
  };
  //: Swap back: the live parts return in the pose the picture showed (their loops were held, never moved).
  atlasTailCalm.flat.release = () => {
    const f = atlasTailCalm.flat;
    const r = f.shown;
    f.shown = null;
    if (r) {
      delete r.box.dataset.atlFlat;
      r.img.remove();
      const buddy = r.box.closest("#nm-buddy");
      if (buddy) f.restore(buddy, r.loops);
    }
    f.unwatch();
  };
})();
