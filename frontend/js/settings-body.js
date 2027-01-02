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
      .finally(() => ((entry.fetching = null), (entry.tried = true)));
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
      //: What each thing is called, before the surface is ever seen (names.js).
      window.appName?.dress(entry.frag);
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
    if (entry.slice) return entry.slice.some((part) => part.rest.getElementById(id));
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
    if (entry.slice) return entry.slice.map((part) => part.rest.getElementById(id)).find(Boolean) ?? null;
    return SURFACES.fragment(name, entry)?.getElementById(id) ?? null;
  },

  //: What was read ahead and is not in the page yet, the rest of a page being put in piece by piece included.
  unplaced: () => [...SURFACES.values()].flatMap((entry) => [entry.frag, ...(entry.slice ?? []).map((one) => one.rest)]).filter(Boolean),

  //: **Parse ahead, in idle time.** Keeping a surface as text moved its parse from the boot to its first open: at 4x
  //: CPU the Settings gear took 428 ms to paint, and 567 ms once the body was text. So one surface at a time is
  //: parsed (not put in the page) in an idle slot a few seconds after load, Settings first, and a later open
  //: only moves the ready fragment in. A surface opened before its turn simply parses then, as before.
  firstPress: ["notesWire", "statusQuick", "askStarters", "captureAskMore", "askCompose", "notesSidebar", "notesRail", "categories", "connections", "featureModelSheet"],
  warm() {
    //: A tab page already parsed goes into the page now, hidden (L-ui-modernisation-391: its insert and sweeps were 90 to 135 ms of the first press at 4x).
    const ready = ["notes", "chat", "reminders", "library"].find((name) => SURFACES.get(name)?.frag && !SURFACES.get(name).done);
    //: In pieces (L-general-1894): the insert was one 70 to 100 ms task at 4x; each slot now moves about 8 ms of it.
    if (ready) return (SURFACES.insertSlice(ready), SURFACES.warmLater(30));
    //: Its hooks one a slot (L-general-1894: the wiring of Notes was 37 ms and Chat's 50 ms in the slot that built them).
    const owing = [...SURFACES].find(([, entry]) => entry.late?.length);
    if (owing) return SURFACES.late(owing[1], 1), SURFACES.warmLater(owing[1].late.length ? 30 : 1000);
    //: A fetched tab page marked `data-warm` (Reminders, Timeline: L-general-1630) is fetched here, one a slot, so its first press finds
    //: the text in and parses ahead like an inlined one; any other fetched surface still waits for a sign of an open.
    const fetching = [...SURFACES].find(([, entry]) => entry.tpl?.dataset?.src && "warm" in entry.tpl.dataset && !entry.tried && entry.fetched == null && !entry.frag && !entry.done);
    if (fetching) return SURFACES.load(fetching[0]).then(() => SURFACES.warmLater(30));
    //: A fetched surface is parsed ahead only once its text is in: the fetch itself waits for a sign of an open.
    const waiting = [...SURFACES].filter(([, entry]) => entry.tpl && !entry.frag && !entry.done && !entry.tpl.content && (entry.fetched != null || !entry.tpl.dataset?.src));
    //: Notes before Settings (L603): the Notes press is the first interaction, and parsing
    //: its surface inside the press was 41 to 105ms of a 55 to 124ms click at 5,000 notes.
    //: The pages a tab press builds come next (L-ui-modernisation-391: Chat and Reminders parsed inside their first press, 38 to 61 ms of style at 4x).
    //: The Library with them: its own scripts used to build it in one task as they arrived; after Settings its first press paid 80 ms at 4x.
    const next = ["notes", "chat", "reminders", "library", "timeline", "settings"].map((want) => waiting.find(([name]) => name === want)).find(Boolean) ?? waiting[0];
    //: **Notes' first-press bundles, one per slot, once the tab pages are in** (L-ui-modernisation-391, the owner: only a tab's first switch is slow).
    //: The first Notes press fetched and ran nine small bundles and four sheets in its own frame, 9 to 12 ms of script each at 4x. The heavy tabs stay on intent.
    const bundle = !["notes", "chat", "reminders", "library", "timeline"].includes(next?.[0]) && SURFACES.firstPress.shift();
    if (bundle) return Promise.resolve(window.ensureModule?.(bundle)).then(() => SURFACES.warmLater(300));
    //: Nothing left to warm: a sweep that counts growth waits for this (leaks.js), as warming is one-time work.
    if (!next) return void (SURFACES.warmed = true);
    //: A split surface is parsed a few ms at a time with the next slot soon; a whole one in this slot.
    if (SURFACES.splitMark(next[1]) && !SURFACES.parseNext(next[1], 8)) return SURFACES.warmLater(30);
    SURFACES.fragment(next[0], next[1]);
    SURFACES.warmLater(1000);
  },
  //: **A parsed tab page goes into the page a slice at a time** (L-general-1894). The first call puts each top-level
  //: element in empty and keeps its children in `entry.slice` (a fragment each, so `holds` and `peek` still see their
  //: ids); each call moves children until `budget` ms are spent. True once nothing is left to move and the surface is
  //: built (`surfaceBuild` finishes whatever is left in one go when a press or a `$` asks first).
  //: Runs the hooks a late build left, `count` of them; a press, a `$` or a new `onSurface` runs the rest first, in order.
  late(entry, count = Infinity) {
    for (const run of entry.late?.splice(0, count) ?? []) try { run(); } catch (error) { console.error(error); }
  },
  //: A whole surface put in a piece at a time, `slot` awaited between them; `warm` may end it meanwhile. Its late hooks are the caller's.
  async whole(name, slot) {
    const entry = SURFACES.get(name);
    if (!entry) return;
    await SURFACES.load(name);
    if (!entry.done) SURFACES.fragment(name, entry);
    while (!entry.done) (await slot(), entry.done || SURFACES.insertSlice(name));
    return entry;
  },
  insertSlice(name, budget = 8) {
    const entry = SURFACES.get(name);
    if (!entry.slice) {
      entry.slice = [...entry.frag.children].map((el) => {
        const rest = document.createDocumentFragment();
        rest.append(...el.childNodes);
        return { el, rest };
      });
      entry.tpl.before(...entry.slice.map((part) => part.el));
    }
    const start = performance.now();
    for (const part of entry.slice) {
      while (part.rest.firstChild && performance.now() - start < budget) part.el.append(part.rest.firstChild);
      if (part.rest.firstChild) return false;
    }
    return surfaceBuild(name, true) || true;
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
    for (const [target, args] of entry.globals ?? []) target.removeEventListener(...args);
    for (const run of entry.parks ?? []) try { run(); } catch (error) { console.error(error); }
  },
  //: `run` each time the surface is parked: a cache only its open view reads can go with it.
  onPark(name, run) {
    const entry = SURFACES.get(name);
    if (entry) (entry.parks ||= []).push(run);
  },
  //: **A parked surface's page-wide listeners come off** (L-general-152): a window or document listener a surface's
  //: files add through `on` is taken off at its park and put back at its next build (added now unless it is parked).
  //: Element listeners stay on: a parked node gets no events, and unwiring them (a page-wide `EventTarget` patch,
  //: 18 µs a window listener) freed no heap: 13.51 MB parked with it, 13.27 MB without.
  on(name, target, ...args) {
    const entry = SURFACES.get(name);
    if (entry) (entry.globals ||= []).push([target, args]);
    if (!entry?.parked || entry.done) target.addEventListener(...args);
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
    //: Idle time only (L-graph-69): the callback also comes on its timeout, or with a sliver of a slot between a busy
    //: page's frames, and a warm-up then ran inside the map's settling, long tasks up to 341 ms at 4x. Such a slot
    //: waits again, four times at most, so a page that is never idle still warms.
    const go = (deadline) => {
      const busy = deadline && (deadline.didTimeout || deadline.timeRemaining() < 10);
      SURFACES.busySlots = busy ? (SURFACES.busySlots ?? 0) + 1 : 0;
      if (SURFACES.busySlots % 5) return SURFACES.warmLater(1000);
      SURFACES.warm();
    };
    setTimeout(() => (window.requestIdleCallback ? window.requestIdleCallback(go, { timeout: 6000 }) : go()), delay);
  },
});
SURFACES.register(document);
SURFACES.warmLater(3000);

//: Puts the surface in the page, once; false when it already is (or no such surface).
//: `late`: the surface's `onSurface` hooks are left for the idle warm-up, a slot each (they run first at any press).
function surfaceBuild(name, late = false) {
  const entry = SURFACES.get(name);
  if (!entry) return false;
  if (entry.done) return SURFACES.late(entry), false;
  if (entry.parent) surfaceBuild(entry.parent);
  if (!entry.tpl) return false;
  //: A page being inserted in slices is finished here, in one go, for whoever asked first.
  for (const part of entry.slice ?? []) part.el.append(part.rest);
  entry.slice = null;
  const frag = SURFACES.fragment(name, entry);
  if (!frag) return false;
  const { tpl } = entry;
  entry.done = true;
  entry.tpl = entry.frag = null;
  const host = (entry.host = tpl.parentNode);
  tpl.replaceWith(frag);
  for (const [target, args] of entry.globals ?? []) target.addEventListener(...args);
  // The sweeps the page ran over every element at boot, now over the ones that
  // just arrived: help popovers, closed dock-menu lists, tooltip chords
  // (a fixed one is written the Mac way by mac-chords.js, which watches the page).
  window.initHelpToggles?.(host);
  window.hideClosedDockMenuLists?.(host);
  window.markHeldBack?.(host);
  window.stampShortcutTitles?.(host);
  if (typeof prefs !== "undefined") prefs.limitWords(host);
  //: A dialog that is a bottom sheet on a phone (the meeting dialog) gets its classes now.
  //: After the running script, never inside it: a surface built during boot (Chat as the
  //: last tab) reached phone-shell.js before its `const PHONE_TABS` and broke the boot.
  queueMicrotask(() => window.phoneSheetDialogs?.());
  //: And the scrolling strips' fade and reveal (L419: the Library tabs had neither).
  for (const bar of host.querySelectorAll?.(".edge-fade") || []) window.edgeFadeWire?.(bar);
  //: The "Press / for blocks" hint went on the boxes present at DOM ready; this surface's are new.
  window.editorHintAllPlaceholders?.();
  if (late) entry.late = entry.after.splice(0);
  else for (const run of entry.after.splice(0)) try { run(); } catch (error) { console.error(error); }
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
//: `how` "unshift" is for what dresses the markup before any other hook reads it (blend.js's one box).
function onSurface(name, run, how = "push") {
  const entry = SURFACES.get(name);
  if (entry && !entry.done) entry.after.includes(run) || entry.after[how](run);
  else {
    if (entry) SURFACES.late(entry);
    run();
  }
}

//: **A press never outruns the hooks a late build still owes** (L-general-1894 left `#dash-edit`, a tab page's other
//: controls, dead until an idle slot: dashstay's Edit layout click did nothing under slow routes). The first
//: pointer, key, click or input of the page runs every owed hook, in order, before its own target sees the event.
for (const type of ["pointerdown", "keydown", "click", "input", "focusin"])
  document.addEventListener?.(type, () => SURFACES.forEach((entry) => SURFACES.late(entry)), true);

//: The motion sheet is linked at the end of the body (L-general-60), after
//: theme-boot.js first ran `MOTION.apply`, so its media is set again here
//: (the guard: unit tests run this file without theme-boot.js).
if (typeof MOTION === "object") MOTION.apply();
