// avatars-mark.js: the character registry, composing and rasterising a mark
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { nameMarkLookLean, nameMarkOwnFor, nameMood, watchNameMark } = K;
  //: **Atlas's own face** lives in atlas.js, loaded straight after this file:
  //: a character designed for it (`atlasDraw`), registered through
  //: `registerCharacter` below, with its moods (`setAtlasMood`,
  //: `atlasRestingMood`) beside it. This name stays for the callers that ask
  //: for Atlas directly (the welcome, `nameMark`'s fallback).
  function atlasMark(size = 20, mood) {
    return atlasDraw(size, mood);
  }

  // --- the character interface -----------------------------------------------------
  //: **One way in to every face** (INBOX 425; so a renderer can be swapped
  //: without touching a call site). `characterFor(seed)` answers a
  //: *character*:
  //:
  //:   {
  //:     kind:    "atlas" | "generated" | a registered renderer's own name,
  //:     seed:    the name it was drawn for,
  //:     mark(size):   an <svg class="name-mark"> head-only mark, for lists,
  //:                   chat bubbles, pickers and heads (any size; under 40px
  //:                   it is always head-only, and under 28px it never moves,
  //:                   see `watchNameMark`),
  //:     figure():     the full character for the companion and the large
  //:                   view: an element laid out in a 64 by 92 px box (the
  //:                   companion's own; the viewer scales it), whose parts
  //:                   carry the classes below so the companion's behaviours
  //:                   can act them out,
  //:     poses:   the poses it can take (see below),
  //:     moods:   the moods it can show (Atlas: calm, thinking, happy,
  //:              surprised, sleepy; a generated face: its reading's mood),
  //:   }
  //:
  //: **The parts a figure must carry**, all transform/opacity only:
  //:   `.nm-buddy-head` (holding the head's `.name-mark`, whose `.nm-eyes`
  //:   are moved by `--nm-lx`/`--nm-ly` and whose `.nm-blinks` close),
  //:   `.nmb-torso`, `.nmb-arm-l`/`.nmb-arm-r` (resting arms, turning at the
  //:   shoulder), `.nmb-hold` (both arms raised, for hanging, stretching and
  //:   cheering; `.nmb-hold-l`/`.nmb-hold-r` each), `.nmb-leg-l`/`.nmb-leg-r`
  //:   (turning at the hip). Geometry, in the 64 by 92 box: the head's top at
  //:   0, the seat at 72 (`NMB_SEAT`), the soles at 90 (`NMB_FEET`), the
  //:   raised hands at 5 once dropped by `NMB_DROP` (12) when hanging.
  //:
  //: **What the companion sets on its `#nm-buddy`**, for a figure's CSS:
  //:   `data-pose`  stand | sit | hang | float | lean
  //:   `data-legs`  "" | tuck (sitting where dangling legs would cover content)
  //:   `data-turn`  "" | l | r (a three-quarter turn)
  //:   classes      `nmb-act-<name>` for the behaviour running (blink, look,
  //:                turn, glance, stretch, yawn, nap, hop, wave, scratch,
  //:                dangle, kick, peek, swing, sloth, onehand, feet, emerge,
  //:                cheer, startle, land), and the states `nmb-walking`,
  //:                `nm-buddy-dragging`, `nmb-think`, `nmb-watch`,
  //:                `nmb-sleep`, `nmb-duck`.
  //:
  //: **Prop slots**, each a group of class `nmp nmp-<name>` the figure draws
  //: hidden (the CSS shows it while the class in brackets is on `#nm-buddy`):
  //:   head-top  `nmp-headphones` (`nmb-music`), `nmp-nightcap` (`nmb-night`)
  //:   face      `nmp-glasses` (`nmb-reading`), inside `.nm-buddy-head`
  //:   hand-r    `nmp-note` (`nmb-act-carry`, a saved note),
  //:             `nmp-bell` (`nmb-act-bell`), `nmp-lantern` (`nmb-act-lantern`,
  //:             with an `nmp-lantern-glow`), inside `.nmb-arm-r`
  //:   hand-l    `nmp-cable` (`nmb-offline`), inside `.nmb-arm-l`
  //: Other states a figure can answer: `nmb-drowsy`, `nmb-nod` (with
  //: `nmb-watch`), `nmb-act-wake`.
  //:
  //: A renderer registers with `registerCharacter({ name, matches(seed),
  //: make(seed) })`; the latest registered that matches wins, and the built-in
  //: two (Atlas, then the generated faces) answer everything else.
  const CHARACTER_RENDERERS = [];

  function registerCharacter(renderer) {
    if (renderer && typeof renderer.matches === "function" && typeof renderer.make === "function") {
      CHARACTER_RENDERERS.unshift(renderer);
    }
  }

  function characterRendererFor(seed) {
    for (const renderer of CHARACTER_RENDERERS) {
      try {
        if (renderer.matches(seed)) return renderer;
      } catch (e) {
        // A renderer that throws on a name gives it back to the built-in ones.
      }
    }
    return null;
  }

  function isAtlasSeed(seed) {
    const named = String(seed || "").trim().toLowerCase();
    const ai = typeof aiNameNow === "function" ? String(aiNameNow() || "").toLowerCase() : "atlas";
    return Boolean(named) && (named === ai || named === "atlas");
  }

  function characterFor(seed) {
    const own = characterRendererFor(seed);
    if (own) return own.make(seed);
    const atlas = isAtlasSeed(seed);
    return {
      kind: atlas ? "atlas" : "generated",
      seed,
      mark: (size) => nameMark(seed, size),
      figure: () => (atlas ? K.nameMarkFigure(seed) : nameCharacterFigure(seed)),
      poses: ["stand", "sit", "hang", "float", "lean"],
      moods: atlas ? ["calm", "thinking", "happy", "surprised", "sleepy"] : [nameMood(seed).mood || "plain"],
    };
  }

  // --- faces drawn once, moved on the compositor ------------------------------------
  //: **Why every face is a few cached pictures, not a live SVG** (the owner:
  //: "can caching be used to reduce the load of companion, bg, and other
  //: animations??"). An SVG group that animates is restyled, laid out and
  //: repainted on the main thread every frame: measured, the companion at
  //: rest cost 106 layouts and 107 style recalcs a minute. So a face is drawn
  //: once as SVG, cut into its moving parts, and each part (and each run of
  //: still drawing between them, so the paint order holds) becomes a small
  //: image in an HTML element that carries the part's own class. The CSS that
  //: moved the SVG groups moves those elements instead, with transform and
  //: opacity only, which the compositor runs without the main thread.
  //:
  //: - `nameMarkCompose(key, build, options)` keeps one cut-up template per
  //:   key in `nameMarkFaceCache` (the least recently used goes past 160) and
  //:   hands back a clone. The key names everything the drawing depends on
  //:   (the name, your own style, the accent, Atlas's mood), so a new theme,
  //:   accent or character simply asks for a new key; nothing runs on a timer.
  //: - The pictures are vector (`data:` SVG), so one template serves every
  //:   size; positions are percentages of the part they sit in.
  //: - A part's pivot (`data-pivot="x y"` in drawing units, for a hip or a
  //:   shoulder) becomes its `transform-origin`; every other part turns about
  //:   its own middle, as `transform-box: fill-box` made it do in the SVG.
  //: - An expression is part of the key, so a change of mood swaps pictures
  //:   rather than attributes; a blink is a squash of the eyes' picture.
  const NM_MARK_PARTS = [
    ".nm-body", ".nm-eyes", ".nm-blinks", ".nm-tear", ".nm-sweat", ".nm-z", ".nm-spark", ".nm-vein", ".nm-heart",
    ".nm-q", ".nm-bulb", ".nm-halo", ".nm-steam", ".nm-table", ".nm-balloon", ".nm-bow", ".nm-pompom", ".nm-gem",
    ".nm-wave", ".nm-wing", ".nm-tentacle", ".nm-foot", ".nm-flame", ".nm-tail", ".nm-tails", ".nm-starfield",
    ".nm-aura", ".nm-earring",
  ].join(", ");
  const NM_FIGURE_PARTS = `${NM_MARK_PARTS}, .nmb-leg, .nmb-arm, .nmb-hold, .nm-buddy-head, .nmp, .nmp-lantern-glow, .nmc-shadow, .nmc-hair-crown, .nm-eyewear, .nmc-lids`;
  //: Where a covering hat's brim meets the head, in drawing units: the hair
  //: above it is under the hat (K25). The nightcap's is the line along its
  //: band, a little under the band's middle so the band covers the seam.
  const NM_HAT_BRIM = { beanie: 14, cap: 11, cowboy: 11, hat: 10, gnome: 11, chefhat: 8, tricorn: 7 };
  const NM_NIGHTCAP_BRIM = "M-40 17 L8 17 L20 12 L32 10.5 L46 11 L58 15 L104 15";
  const NM_FACE_CACHE_CAP = 160;
  const nameMarkFaceCache = new Map();
  let nameMarkMeasureHost = null;
  //: The drawn SVGs of faces whose cut is still to come (`nameMark(seed, size, "draw")`), by cache key.
  const nameMarkDrawn = new Map();

  //: `stage` readies a picture in tasks of their own: "draw" only draws it, "cut" cuts it up and keeps it; neither gives
  //: a copy (its pictures would load for a face nobody asked to see).
  function nameMarkCompose(key, build, { parts = "", pad = 0, size = 20, height = 0, stage = "" } = {}) {
    let template = nameMarkFaceCache.get(key);
    if (stage === "draw") {
      if (!template && !nameMarkDrawn.has(key)) nameMarkDrawn.set(key, build());
      return null;
    }
    if (template) {
      nameMarkFaceCache.delete(key);
    } else {
      template = nameMarkRasterise(nameMarkDrawn.get(key) || build(), parts, pad);
      nameMarkDrawn.delete(key);
      if (nameMarkFaceCache.size >= NM_FACE_CACHE_CAP) nameMarkFaceCache.delete(nameMarkFaceCache.keys().next().value);
    }
    nameMarkFaceCache.set(key, template);
    if (stage) return null;
    const face = template.cloneNode(true);
    face.style.width = `${size}px`;
    face.style.height = `${height || size}px`;
    face.dataset.nmSize = String(size);
    return face;
  }

  //: The ids a drawing uses inside itself, and the names only the app's stylesheet and scripts read.
  const NM_REFS = /(?:url\(#|href="#)([^")]+)/g;
  const NM_IDS = /( id="|url\(#|href="#)([^")]+)/g;
  const NM_PAGE_NAMES = / (?:class|data-[\w-]+)="[^"]*"/g;
  const nameMarkRefs = (text) => [...text.matchAll(NM_REFS)].map((m) => m[1]);

  //: **One picture of the ordinals [from, to] of a drawing, framed on `box`** (L-general-6460). Built from what is in
  //: the range, not from a copy of the whole drawing cut down (23 whole copies a face). It holds only the gradients and
  //: clips it uses, numbered in its own order: each drawing counts its ids up, so the same leg under two expressions was
  //: two pictures to the browser, and four faces loaded 94 where 30 are different (82 ms a face at 4x CPU, 4 when known).
  function nameMarkCutter(svg, all, end, isDef, drawable) {
    const serializer = new XMLSerializer();
    const texts = all.map(() => "");
    const text = (i) => (texts[i] ||= serializer.serializeToString(all[i]));
    const defs = all.map((el, i) => i).filter((i) => all[i].id && isDef(all[i]));
    const uses = all.map((el) => (isDef(el) ? [] : [...el.attributes].flatMap((a) => (a.name === "href" ? [a.value.slice(1)] : nameMarkRefs(a.value)))));
    const used = (from, to) => {
      const ids = new Set();
      const add = (more) => more.forEach((id) => {
        if (ids.has(id)) return;
        ids.add(id);
        const def = defs.find((i) => all[i].id === id);
        if (def !== undefined) add(nameMarkRefs(text(def)));
      });
      uses.forEach((of, i) => of.length && end[i] >= from && i <= to && add(of));
      return ids;
    };
    const part = (i, from, to, keep) => {
      const el = all[i];
      if (el.localName === "title") return null;
      if (isDef(el)) return defs.some((d) => d >= i && d <= end[i] && keep.has(all[d].id)) ? nameMarkDefCopy(el, keep) : null;
      if (end[i] < from || i > to) return null;
      const copy = el.children.length ? el.cloneNode(false) : el.cloneNode(true);
      for (let k = i + 1; el.children.length && k <= end[i]; k = end[k] + 1) {
        const kid = part(k, from, to, keep);
        if (kid) copy.appendChild(kid);
      }
      return copy;
    };
    return (from, to, box) => {
      let any = false;
      for (let i = from; i <= to && !any; i += 1) any = drawable(i);
      if (!any) return "";
      const copy = part(0, from, to, used(from, to));
      for (const name of ["style", "width", "height", "aria-hidden", "focusable", "overflow"]) copy.removeAttribute(name);
      copy.setAttribute("viewBox", `${box.x} ${box.y} ${box.w} ${box.h}`);
      copy.setAttribute("preserveAspectRatio", "none");
      const names = new Map();
      const named = (whole, lead, id) => lead + (names.get(id) || (names.set(id, `n${names.size}`), names.get(id)));
      return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(serializer.serializeToString(copy).replace(NM_PAGE_NAMES, "").replace(NM_IDS, named))}`;
    };
  }

  //: A `<defs>` with only the kept ones in it; a gradient or clip itself is copied whole.
  function nameMarkDefCopy(el, keep) {
    if (el.localName !== "defs") return el.cloneNode(true);
    const copy = el.cloneNode(false);
    for (const def of el.children) if (keep.has(def.id)) copy.appendChild(def.cloneNode(true));
    return copy;
  }

  //: Cuts a drawn SVG into its parts (see above). The SVG is laid out once,
  //: out of sight, to measure where each part is; everything after that is
  //: string work.
  function nameMarkRasterise(svg, parts, pad) {
    if (!nameMarkMeasureHost) {
      nameMarkMeasureHost = document.createElement("div");
      nameMarkMeasureHost.className = "nm-measure";
      nameMarkMeasureHost.setAttribute("aria-hidden", "true");
      //: Under <html>, not <body>: a node added inside body makes the browser re-check every :has() subject
      //: in it, and on the Library Images tab (240 tiles) a cold face's draw cost a median 140ms there against
      //: 65ms here (4x CPU, INBOX 1716). The host is fixed and hidden, so where it sits changes no layout.
      document.documentElement.appendChild(nameMarkMeasureHost);
    }
    nameMarkMeasureHost.appendChild(svg);
    const [vx, vy, vw, vh] = (svg.getAttribute("viewBox") || "0 0 36 36").split(/[\s,]+/).map(Number);
    const frame = svg.getBoundingClientRect();
    const unit = vw / (frame.width || vw);
    //: Document order, and where each element's subtree ends in it.
    const all = [];
    const end = [];
    const walk = (el) => {
      const at = all.length;
      all.push(el);
      end.push(at);
      for (const child of el.children) walk(child);
      end[at] = all.length - 1;
    };
    walk(svg);
    const order = new Map(all.map((el, i) => [el, i]));
    const isDef = (el) => Boolean(el.closest("defs, clipPath, linearGradient, radialGradient, mask, filter, pattern, symbol, title"));
    const drawable = (i) => all[i].children.length === 0 && !isDef(all[i]) && all[i] !== svg;
    const nodes = [{ el: svg, i: 0, parent: -1, box: { x: vx - pad, y: vy - pad, w: vw + pad * 2, h: vh + pad * 2 }, frame: { x: vx, y: vy, w: vw, h: vh } }];
    const nodeOf = new Map([[svg, 0]]);
    if (parts) {
      for (const el of svg.querySelectorAll(parts)) {
        const r = el.getBoundingClientRect();
        if (!r.width && !r.height) continue;
        let up = el.parentElement;
        while (up && !nodeOf.has(up)) up = up.parentElement;
        //: A box measured round a shape's geometry, not its outline: a limb is
        //: a path drawn with a stroke up to about 10 units wide, whose outer
        //: half lies outside it. Framed on the bare box, the arms came out cut
        //: flat along their outer sides (INBOX 426 k); 7 units takes the
        //: widest outline.
        const grow = 7;
        const box = { x: vx + (r.left - frame.left) * unit - grow, y: vy + (r.top - frame.top) * unit - grow, w: r.width * unit + grow * 2, h: r.height * unit + grow * 2 };
        nodeOf.set(el, nodes.length);
        nodes.push({ el, i: order.get(el), parent: nodeOf.get(up) ?? 0, box, frame: box });
      }
    }
    const picture = nameMarkCutter(svg, all, end, isDef, drawable);
    const pct = (v) => `${(v * 100).toFixed(3)}%`;
    const place = (el, box, within) => {
      el.style.left = pct((box.x - within.x) / within.w);
      el.style.top = pct((box.y - within.y) / within.h);
      el.style.width = pct(box.w / within.w);
      el.style.height = pct(box.h / within.h);
    };
    const image = (url, box, within) => {
      const img = document.createElement("img");
      img.alt = "";
      img.draggable = false;
      img.decoding = "sync";
      img.src = url;
      place(img, box, within);
      return img;
    };
    const elements = nodes.map((node, n) => {
      if (n === 0) {
        const top = document.createElement("span");
        top.className = `${svg.getAttribute("class") || ""} nm-cached`;
        top.setAttribute("aria-hidden", "true");
        const title = svg.querySelector("title")?.textContent;
        if (title) top.title = title;
        for (const [k, v] of Object.entries(svg.dataset)) top.dataset[k] = v;
        const delay = svg.style.getPropertyValue("--nm-delay");
        if (delay) top.style.setProperty("--nm-delay", delay);
        return top;
      }
      const span = document.createElement("span");
      span.className = `${node.el.getAttribute("class") || ""} nmk`;
      place(span, node.box, nodes[node.parent].frame);
      const pivot = (node.el.getAttribute("data-pivot") || "").split(/\s+/).map(Number);
      if (pivot.length === 2 && pivot.every(Number.isFinite)) {
        span.style.transformOrigin = `${pct((pivot[0] - node.box.x) / node.box.w)} ${pct((pivot[1] - node.box.y) / node.box.h)}`;
      }
      return span;
    });
    //: Each element: its own drawing in runs, with its parts between them in
    //: the order the SVG painted them.
    nodes.forEach((node, n) => {
      const kids = nodes.map((k, m) => [k, m]).filter(([k]) => k.parent === n && k !== node).sort((a, b) => a[0].i - b[0].i);
      //: From the part itself: a part may be one shape (a star, a drop).
      let from = node.i;
      const own = node.box;
      const within = node.frame;
      for (const [kid, m] of kids) {
        const url = picture(from, kid.i - 1, own);
        if (url) elements[n].appendChild(image(url, own, within));
        elements[n].appendChild(elements[m]);
        from = end[kid.i] + 1;
      }
      const url = picture(from, end[node.i], own);
      if (url) elements[n].appendChild(image(url, own, within));
    });
    svg.remove();
    return elements[0];
  }

  function nameMark(seed, size = 20, part = "") {
    //: A registered renderer (a character drawn by hand) answers first.
    const own = characterRendererFor(seed);
    if (own) return own.make(seed).mark(size);
    //: The assistant's own name draws Atlas, not a face made from the name.
    const named = String(seed || "").trim().toLowerCase();
    const ai = typeof aiNameNow === "function" ? String(aiNameNow() || "").toLowerCase() : "atlas";
    if (named && (named === ai || named === "atlas")) return atlasMark(size);
    //: `part` "draw": only the first of the face's two tasks (`nameMarkGenerated`); null, no face yet.
    if (part) return nameMarkGenerated(seed, size, true);
    //: Under 28px a face never moves (one picture); 28px and under is the small mark (drawCharacter).
    const face = nameMarkGenerated(seed, size);
    watchNameMark(face);
    return face;
  }

  function nameMarkGenerated(seed, size, drawOnly = false) {
    const moving = size >= 28;
    const mini = size <= 28;
    const style = JSON.stringify(nameMarkOwnFor(seed) || {});
    const key = `gen|${moving ? "p" : "f"}${mini ? "m" : ""}|${seed}|${style}|${nameMarkLookLean() || ""}`;
    //: A face's first draw is two tasks, not one: the character drawn (about 45 ms at 4x CPU cold), then cut up and
    //: measured (about 40; L-world-class-362, 86 ms as one). `drawOnly` does the first; the second finds it here.
    const draw = () => K.drawCharacter(seed, 100, mini ? "mini" : "mark");
    return nameMarkCompose(key, draw, { parts: moving ? NM_MARK_PARTS : "", size, stage: drawOnly ? "draw" : "" });
  }

  //: The Settings head's 56px face (`#profile-avatar`) is cut up once while the page is idle: drawn cold
  //: inside the first Settings open, its measure forced that window's layout, 25-33ms (L-world-class-37).
  //: Only the cache is filled; a registered or Atlas face has no cut to warm.
  function nameMarkWarmOwn() {
    //: The desktop companion's page never loads chat-agent.js, which defines the seed.
    if (typeof userMarkSeed !== "function") return;
    const seed = userMarkSeed();
    if (!seed || characterRendererFor(seed) || isAtlasSeed(seed)) return;
    nameMarkGenerated(seed, 56, true);
    setTimeout(() => nameMarkGenerated(seed, 56), 30);
  }
  Object.assign(K, { NM_FIGURE_PARTS, NM_HAT_BRIM, NM_NIGHTCAP_BRIM, characterFor, characterRendererFor, isAtlasSeed, nameMark, nameMarkCompose, nameMarkWarmOwn });
  Object.assign(window, { atlasMark, characterFor, characterRendererFor, isAtlasSeed, nameMark, registerCharacter });
})();
