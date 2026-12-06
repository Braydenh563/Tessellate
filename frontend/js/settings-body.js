// settings-body.js: surfaces the page shows only on request are built when
// they are first needed, not at every boot (INBOX 1501, audit PF9 row 54;
// audit 1031 row 21 for the surfaces after Settings).
//
// A `<script type="text/x-surface" data-surface="NAME">` in index.html holds one
// surface's markup as raw text (Settings' body: 2,700 nodes, 20 panes, every
// control's id; the board canvas: 1,740). The page never draws them until they
// open, yet in the page they cost the parse into the live tree, the memory and
// a share of every style pass and every selector sweep. So they sit inert,
// inside their live root, and
// `surfaceBuild(name)` puts them in the page:
//
//   - the one place a surface opens calls it first (`openSettingsModal`,
//     `wbShowCanvasView` and `initWhiteboard`);
//   - `$` (app.js) calls `surfaceFind` when it is asked for an id that lives in
//     a surface, so a caller that reaches an element early still gets it,
//     never null (a control read before it is built reads its saved state, as
//     before, because the build is the whole surface at once);
//   - `onSurface(name, run)` runs wiring that needs the elements once they exist.
//
// Settings' body is the one surface kept in a file of its own (`/surfaces/settings.html`, named by `data-src`;
// L-world-class-760): the page lists its ids in `data-ids`, `SURFACES.load` fetches it at the first sign of an
// open, and `openSettingsModal` waits for it when it opens first.
//
// A script that runs at load must not ask for an element of a surface (that
// would build it at boot): its listeners are wired from `onSurface`.
// `tests/test_settings_body_1501.py` and `tests/test_surface_templates.py` hold
// that line. Load order: before app.js, so `$` may call these from its first line on.
//: name -> { tpl, frag, after, parent, done }. `tpl` holds the markup until the surface is built: a
//: `<script type="text/x-surface">` (raw text, so the parser makes no nodes for it at boot: 4x CPU, the
//: dashboard's first frame lost 150 to 350 ms parsing 693 KB of `<template>` content it never drew) or the
//: `<template>` of a surface nested in another (the board inside the Library). `frag` is its parsed
//: fragment, made once, at the first read or at the build. A nested surface is registered up front
//: from its parent's `data-nests`, with no `tpl` until the parent is parsed, and has its `parent` built first.
//: The helpers are methods on the map, not globals of their own: the shared scope has a name cap
//: (tests/test_global_scope_ratchet.py), and only the four names the page calls are worth a place in it.
const SURFACES = Object.assign(new Map(), {
  register(root, parent) {
    for (const tpl of root.querySelectorAll?.("script[data-surface], template[data-surface]") ?? []) {
      const name = tpl.dataset.surface;
      const entry = SURFACES.get(name) ?? { after: [], parent, done: false };
      entry.tpl = tpl;
      SURFACES.set(name, entry);
      for (const nested of (tpl.dataset.nests ?? "").split(" ")) {
        if (nested) SURFACES.set(nested, { tpl: null, after: [], parent: name, done: false });
      }
    }
  },

  //: **A surface fetched, not shipped** (L-world-class-760): Settings' body is 355 KB, a file of its own
  //: (`/surfaces/settings.html`, stamped by its bytes like a lazy script) that the script names in `data-src`. Its
  //: ids sit in `data-ids`, so `holds` and `owner` answer for a body that is not here yet. The text comes from
  //: `load` (asynchronously, on the first sign of an open: the gear under the pointer or in focus, the open itself)
  //: and, for the caller that asks for one of its ids first, from a synchronous read (a request to this one origin,
  //: from the cache once it has been fetched): never a null where the body used to be built on the spot.
  text(entry) {
    const src = entry.tpl.dataset?.src;
    if (!src) return entry.tpl.text;
    if (entry.fetched == null) {
      try {
        const request = new XMLHttpRequest();
        request.open("GET", src, false);
        request.send();
        if (request.status === 200) entry.fetched = request.responseText;
      } catch (error) {
        console.error(error);
      }
    }
    return entry.fetched;
  },

  //: Whether a fetched surface is still to be had: named by a script, its text not yet in, not built.
  pending(name) {
    const entry = SURFACES.get(name);
    return !!entry?.tpl?.dataset?.src && entry.fetched == null && !entry.frag && !entry.done;
  },

  //: The fetch, begun once; resolves when the text is in (or the fetch failed, which `text` then tries again).
  load(name) {
    const entry = SURFACES.get(name);
    const src = entry?.tpl?.dataset?.src;
    if (!src || entry.fetched != null || entry.frag) return Promise.resolve();
    entry.fetching ||= api(src, { silent: true })
      .then((response) => (response.ok ? response.text() : null))
      .then((text) => {
        if (text == null || entry.done || entry.frag) return;
        entry.fetched = text;
        SURFACES.warmLater(0);
      })
      .catch(() => {})
      .finally(() => (entry.fetching = null));
    return entry.fetching;
  },

  //: The surface's markup as a fragment, parsed once (a script's text is parsed here, on the first need).
  //: Null when its text cannot be had (a surface fetched from a server that did not answer).
  fragment(name, entry) {
    if (!entry.frag && entry.tpl) {
      if (entry.tpl.content) entry.frag = entry.tpl.content;
      else if (SURFACES.splitMark(entry)) {
        if (SURFACES.text(entry) == null) return null;
        SURFACES.parseNext(entry, Infinity);
        entry.frag = entry.partial;
      } else {
        const text = SURFACES.text(entry);
        if (text == null) return null;
        const holder = document.createElement("template");
        holder.innerHTML = text;
        entry.frag = holder.content;
      }
      entry.fetched = null;
      SURFACES.register(entry.frag, name);
    }
    return entry.frag;
  },

  //: **A big surface parsed in pieces** (`data-split-at` on its script: each such mark starts a piece, and each
  //: mark is a place the parser is at the top of the body, so the pieces join to what one parse makes). Settings'
  //: whole text in one `innerHTML` was a 56 ms task at 4x CPU (L-world-class-361); a piece is one pane. Parses
  //: pieces until `budget` ms are spent; true once none are left.
  //: Where a surface's text is cut for `parseNext`: each mark is a place the parser is at the top of the body.
  splitMark: (entry) => ({ settings: '<section class="settings-section' })[entry.tpl.dataset?.surface],

  parseNext(entry, budget) {
    const mark = SURFACES.splitMark(entry);
    entry.pieces ||= SURFACES.text(entry).split(mark).map((piece, i) => (i ? mark + piece : piece));
    entry.partial ||= document.createDocumentFragment();
    const start = performance.now();
    const holder = document.createElement("template");
    while (entry.pieces.length && performance.now() - start < budget) {
      holder.innerHTML = entry.pieces.shift();
      entry.partial.append(holder.content);
    }
    return !entry.pieces.length;
  },

  //: Whether the surface not yet drawn holds the id: its parsed fragment when it has one, else the ids named in
  //: its raw text, listed once (a pass over 700 KB at the first miss, then a lookup).
  holds(name, entry, id) {
    if (entry.frag || entry.tpl.content) return !!SURFACES.fragment(name, entry).getElementById(id);
    //: A fetched surface names its ids in the page (`tests/test_settings_surface_760.py` holds the list to the file).
    entry.ids ??= new Set(entry.tpl.dataset?.src ? entry.tpl.dataset.ids.split(" ") : Array.from(entry.tpl.text.matchAll(/\sid="([^"]+)"/g), (m) => m[1]));
    return entry.ids.has(id);
  },

  //: An element out of a surface's markup, built or not, for a caller that copies one and has no need of the
  //: surface itself (the dashboard's capture card copies the Notes bar's row). Null when there is none.
  peek(name, id) {
    const entry = SURFACES.get(name);
    const live = document.getElementById(id);
    if (live || !entry || entry.done || !entry.tpl) return live;
    return SURFACES.fragment(name, entry)?.getElementById(id) ?? null;
  },

  //: **Parse ahead, in idle time.** Keeping a surface as text moved its parse from the boot to its first open: at 4x
  //: CPU the Settings gear took 428 ms to paint, and 567 ms once the body was text. So one surface at a time is
  //: parsed (not put in the page) in an idle slot a few seconds after load, Settings first, and a later open
  //: only moves the ready fragment in. A surface opened before its turn simply parses then, as before.
  warm() {
    //: A fetched surface is parsed ahead only once its text is in: the fetch itself waits for a sign of an open.
    const waiting = [...SURFACES].filter(([, entry]) => entry.tpl && !entry.frag && !entry.done && !entry.tpl.content && (entry.fetched != null || !entry.tpl.dataset?.src));
    //: Notes before Settings (L603): the Notes press is the first interaction, and parsing
    //: its surface inside the press was 41 to 105ms of a 55 to 124ms click at 5,000 notes.
    const next = waiting.find(([name]) => name === "notes") ?? waiting.find(([name]) => name === "settings") ?? waiting[0];
    if (!next) return;
    //: A split surface is parsed a few ms at a time with the next slot soon; a whole one in this slot.
    if (SURFACES.splitMark(next[1]) && !SURFACES.parseNext(next[1], 8)) return SURFACES.warmLater(30);
    SURFACES.fragment(next[0], next[1]);
    SURFACES.warmLater(1000);
  },
  //: A listener for a control of an unbuilt surface, added when that surface is built instead of building it
  //: now (L675: each `$` in settings-controls.js built all of Settings). Nested surfaces are asked first.
  wire(id, ...args) {
    const live = document.getElementById(id);
    const hit = !live && SURFACES.owner(id);
    if (hit) onSurface(hit, () => SURFACES.wire(id, ...args));
    else live?.addEventListener(...args);
  },
  //: The unbuilt surface holding the id, nested ones first (their parent's text holds the same ids), or undefined.
  owner(id) {
    return [...SURFACES].sort(([, a]) => (a.parent ? -1 : 0)).find(([name, entry]) => !entry.done && entry.tpl && SURFACES.holds(name, entry, id))?.[0];
  },
  //: `apply(element)` now when the control is in the page, else the moment its surface is built, with the last
  //: `apply` asked for that id. A read of /preferences fills the controls of four panes; each used to build
  //: the others (visiting Personas built five more panes, 5 to 20 ms each at 4x CPU, L675).
  fill(id, apply) {
    const live = document.getElementById(id);
    if (live) return apply(live);
    const name = SURFACES.owner(id);
    if (!name) return;
    const entry = SURFACES.get(name);
    (entry.fills ||= new Map()).set(id, apply);
    //: Asked again, not run: a parent's ids include its nested surfaces', so once the parent is built a
    //: control can still be in a nested one not yet drawn, and the fill waits for that one (a null here threw).
    entry.flush ||= () => {
      const pending = [...entry.fills];
      entry.fills.clear();
      pending.forEach(([key, run]) => SURFACES.fill(key, run));
    };
    onSurface(name, entry.flush);
  },
  //: A built surface's nodes moved into a fragment, listeners and typed state with them, for the next
  //: build to move back (L676: a closed Settings kept up to 12,000 elements in the page).
  park(name) {
    const entry = SURFACES.get(name);
    //: The host is the element the surface was built into (a nested one, the board, has no id of its own).
    const host = entry?.host ?? document.getElementById(name);
    if (!entry?.done || !host?.isConnected) return;
    const frag = document.createDocumentFragment();
    frag.append(...host.childNodes);
    host.append((entry.tpl = document.createElement("template")));
    Object.assign(entry, { frag, done: false, parked: true });
    SURFACES.listen(frag, name, "removeEventListener");
    for (const run of entry.parks ?? []) try { run(); } catch (error) { console.error(error); }
  },
  //: `run` each time the surface is parked: a cache only its open view reads can go with it.
  onPark(name, run) {
    const entry = SURFACES.get(name);
    if (entry) (entry.parks ||= []).push(run);
  },
  //: **Parked means unwired** (L-general-152): parked nodes kept every listener, so a closed board still held 1,873
  //: of them. Each listener on an element, and each window or document one a surface's own files add once it is
  //: built, is written down here; a park takes them off and the next build puts the same ones back.
  owners: { board: /\bwhiteboard[\w-]*\.js/, documents: /\bdocuments[\w-]*\.js/ },
  wired: new WeakMap(),
  globals: [],
  //: `way` is "addEventListener" or "removeEventListener", called past the recording (`native`).
  listen(root, name, way) {
    const call = SURFACES.native[way];
    for (const el of root.querySelectorAll("*")) for (const r of SURFACES.wired.get(el) ?? []) call.call(el, r.type, r.fn, r.opts);
    for (const r of SURFACES.globals) if (r.owner === name) call.call(r.target, r.type, r.fn, r.opts);
  },
  //: The built surface whose files are on the stack, for a window or document listener; null for the rest.
  listenerOwner() {
    //: A lazy bundle's frame names the bundle; its line is turned back into the file (`bundleLines`, routes_bundle.py).
    const stack = (new Error().stack ?? "").replace(/(\S+\/bundle\.js\?[^\s:)]*):(\d+):\d+/g, (all, url, line) => window.bundleLines?.get(url)?.findLast(([start]) => start <= +line)?.[1] ?? "bundle");
    return Object.keys(SURFACES.owners).find((name) => SURFACES.get(name)?.done && SURFACES.owners[name].test(stack)) ?? null;
  },
  //: An element's record list (made on the first listener). Window and document listeners of the page's own
  //: code are not written down: only those whose stack is a built surface's files (`listenerOwner`).
  elementList(target) {
    if (target?.nodeType !== 1) return null;
    if (!SURFACES.wired.has(target)) SURFACES.wired.set(target, []);
    return SURFACES.wired.get(target);
  },
  trackListeners() {
    const proto = EventTarget.prototype;
    const native = (SURFACES.native = { addEventListener: proto.addEventListener, removeEventListener: proto.removeEventListener });
    const capture = (opts) => (typeof opts === "boolean" ? opts : !!opts?.capture);
    const find = (list, target, type, fn, opts) => list.findIndex((r) => r.target === target && r.type === type && r.fn === fn && capture(r.opts) === capture(opts));
    proto.addEventListener = function (type, fn, opts) {
      native.addEventListener.call(this, type, fn, opts);
      //: A `once` listener is left alone: once fired it is gone, and putting it back would fire it twice.
      if (!fn || opts?.once) return;
      const owner = this === window || this === document ? SURFACES.listenerOwner() : undefined;
      const list = owner === undefined ? SURFACES.elementList(this) : owner && SURFACES.globals;
      if (!list || find(list, this, type, fn, opts) >= 0) return;
      const record = { target: this, type, fn, opts, owner };
      list.push(record);
      //: An aborted signal removed it; so is its record, or a build would put it back.
      if (opts?.signal) native.addEventListener.call(opts.signal, "abort", () => list.includes(record) && list.splice(list.indexOf(record), 1), { once: true });
    };
    proto.removeEventListener = function (type, fn, opts) {
      native.removeEventListener.call(this, type, fn, opts);
      const list = this === window || this === document ? SURFACES.globals : SURFACES.wired.get(this);
      const at = list ? find(list, this, type, fn, opts) : -1;
      if (at >= 0) list.splice(at, 1);
    };
  },
  //: **Closed for a minute, out of the page** (L-general-152): the board's 5,300 elements stayed in the page for the
  //: rest of the session after one visit. A surface here is parked a minute after it was last hidden: whoever hides
  //: one (a tab switch, the board's canvas view closing) calls `idleArm`, one timeout and no poll (a wake source). The
  //: next build moves it back, and a `$` for one of its ids builds it again (`surfaceFind`), so nothing reads a null.
  idle: ["board", "documents"],
  idleArm(ms = 60000) {
    for (const name of SURFACES.idle) {
      const entry = SURFACES.get(name);
      if (!entry?.done) continue;
      clearTimeout(entry.idleTimer);
      entry.idleTimer = setTimeout(() => entry.done && !entry.host?.getClientRects().length && SURFACES.park(name), ms);
    }
  },
  warmLater(delay) {
    const go = () => SURFACES.warm();
    setTimeout(() => (window.requestIdleCallback ? window.requestIdleCallback(go, { timeout: 6000 }) : go()), delay);
  },
});
SURFACES.register(document);
SURFACES.trackListeners();
SURFACES.warmLater(3000);

//: Puts the surface in the page, once; false when it already is (or no such surface).
function surfaceBuild(name) {
  const entry = SURFACES.get(name);
  if (!entry || entry.done) return false;
  if (entry.parent) surfaceBuild(entry.parent);
  if (!entry.tpl) return false;
  const frag = SURFACES.fragment(name, entry);
  if (!frag) return false;
  const { tpl } = entry;
  entry.done = true;
  entry.tpl = entry.frag = null;
  const host = (entry.host = tpl.parentNode);
  tpl.replaceWith(frag);
  if (entry.parked) SURFACES.listen(host, name, "addEventListener");
  // The sweeps the page ran over every element at boot, now over the ones that
  // just arrived: help popovers, closed dock-menu lists, tooltip chords.
  window.initHelpToggles?.(host);
  window.hideClosedDockMenuLists?.(host);
  window.localizeStaticChords?.(host);
  window.stampShortcutTitles?.(host);
  //: A dialog that is a bottom sheet on a phone (the meeting dialog) gets its classes now.
  //: After the running script, never inside it: a surface built during boot (Chat as the
  //: last tab) reached phone-shell.js before its `const PHONE_TABS` and broke the boot.
  queueMicrotask(() => window.phoneSheetDialogs?.());
  //: And the scrolling strips' fade and reveal (L419: the Library tabs had neither).
  for (const bar of host.querySelectorAll?.(".edge-fade") || []) window.edgeFadeWire?.(bar);
  //: The "Press / for blocks" hint went on the boxes present at DOM ready; this surface's are new.
  window.editorHintAllPlaceholders?.();
  for (const run of entry.after.splice(0)) try { run(); } catch (error) { console.error(error); }
  return true;
}

//: What `$` asks when `getElementById` found nothing: the element, its surface built on demand.
//: A nested surface's ids are in its parent's text too, so the parent is built first and the walk goes on
//: to the nested entry that building registered.
function surfaceFind(id) {
  for (const [name, entry] of SURFACES) {
    if (entry.done || !entry.tpl || !SURFACES.holds(name, entry, id)) continue;
    if (surfaceBuild(name)) {
      const found = document.getElementById(id);
      if (found) return found;
    }
  }
  return null;
}

//: Runs `run` now when the surface is built, else the moment it is; queued once however often it is asked.
function onSurface(name, run) {
  const entry = SURFACES.get(name);
  if (entry && !entry.done) entry.after.includes(run) || entry.after.push(run);
  else run();
}

//: The motion sheet is linked at the end of the body (L-general-60), after
//: theme-boot.js first ran `MOTION.apply`, so its media is set again here
//: (the guard: unit tests run this file without theme-boot.js).
if (typeof MOTION === "object") MOTION.apply();
