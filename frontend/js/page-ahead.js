// page-ahead.js: what the first page asked for and loaded the last two times it opened, asked for together as soon as the app starts.
// Fetched while the lock screen or the splash is up (`showLockScreen`, `curtainShell`), so the boot does not carry it.

//: **The first page's reads leave together** (the owner, 2026-12-22: "it stays like this a couple seconds then progressively
//: loads after that"). Each was asked for by the code the one before it had drawn: the notes, then the learned order, then the
//: statistics, then the sky. On a server answering in 300 to 1,500 ms that was four waits end to end, and the page came in six
//: pieces over 4.6 s. No list of them is kept here: what the page asks for while it arrives is remembered, and what it asked
//: for twice running goes out at the start; the page then takes the answer already on its way (`apiJson`). One that changes
//: with the minute is never asked twice, so it is never guessed; the greeting's part of the day and the line's draw are
//: known here (`TODAY`), so those two are.
//: And what guards the lazy code when the server goes away (offline-keep.js): fetched now, while it is still there, so
//: a page cut off a moment after a load has it from the cache. From here, so boot carries no byte of it.
globalThis.lazyScript?.("/js/offline-keep.js");
//: The keys of a field for a sentence, the same way: before the first word is typed.
globalThis.lazyScript?.("/js/sentence-field.js");

(() => {
  //: The heads did not come: each waiting place draws its fallback (`whenCharacters`, lazy-entries.js).
  function charactersLost() {
    characterWaiters.failed = true;
    characterWaiters.clear();
    for (const fallback of characterFallbacks.values()) runCharacterJob(fallback);
    characterFallbacks.clear();
  }

  const MOST = 60; //: remembered for a page, the latest
  const TWICE = 2;
  const TODAY = { block: () => greetingBlock(new Date().getHours()), seed: () => dashLineDraw() }; //: called, never read at load: dashboard.js comes after this file
  const today = (path, held) => path.replace(/\b(block|seed)=[^&]*/g, (_, name) => `${name}=${held ? "" : TODAY[name]()}`);
  let run = null;
  const ask = apiJson;
  const take = (path) => {
    const early = run.got.get(path);
    if (run.epoch !== api.epoch) run.got.clear(); //: another space's since
    return early && run.got.has(path) ? early : null;
  };
  apiJson = function apiJson(path, options) {
    if (!run || options?.signal) return ask(path, options);
    if (options?.method && options.method !== "GET") {
      if (!options.readOnly) run.got.clear(); //: a write: what was read before it is old
      return ask(path, options);
    }
    run.reads.set(today(path, true), options?.timeoutMs || 0);
    const early = take(path);
    if (!early) return ask(path, options);
    if (!options?.cacheMs) run.got.delete(path); //: one who may share a read shares this one too
    return early;
  };

  const counted = (now, before) => Object.fromEntries([...now].slice(-MOST).map(([key, limit]) => [key, [Math.min(TWICE, (before?.[key]?.[0] || 0) + 1), limit]]));
  const often = (before) => Object.entries(before || {}).filter(([, [times]]) => times >= TWICE);

  //: A file on its own is fetched and not run: the page runs it in its place. Run from here, read-acts.js came before the
  //: bundle it reads from in two reloads of four on a phone, and a document had no folds and no "Continue at".
  function fetchAhead(file) {
    if (lazyFileLoads.has(file)) return;
    document.head.append(Object.assign(document.createElement("link"), { rel: "preload", as: "script", href: file + lazyAssetStamp(file) }));
  }

  //: `tab` is arriving: ask and fetch what it always wants, and write down what it wanted once it is there.
  window.pageAhead = (tab) => {
    const known = prefs.json("pageAhead", {});
    const mine = known[tab] || {};
    const had = new Set([...lazyModuleLoads.keys(), ...lazyFileLoads.keys()]);
    const started = (run = { epoch: api.epoch, got: new Map(), reads: new Map() });
    for (const [held, [, timeoutMs]] of often(mine.reads)) {
      const path = today(held);
      const early = ask(path, { silent: true, ...(timeoutMs && { timeoutMs }) });
      early.catch(() => started.got.delete(path)); //: the page's own Try again asks anew
      started.got.set(path, early);
    }
    whenScriptsLoaded().then(() => {
      for (const [name] of often(mine.code)) (LAZY_MODULES[name] ? ensureModule : fetchAhead)(name);
    });
    pageArrives.after(() => {
      if (run !== started) return;
      run = null;
      const bundled = new Set(Object.values(LAZY_MODULES).flat());
      const alone = [...lazyFileLoads.keys()].filter((file) => file.startsWith("/js/") && !bundled.has(file));
      const code = [...lazyModuleLoads.keys(), ...alone].filter((name) => !had.has(name));
      known[tab] = { reads: counted(started.reads, mine.reads), code: counted(code.map((name) => [name, 0]), mine.code) };
      prefs.setJSON("pageAhead", known);
    });
  };

  //: **A page is laid out while the pointer is on its way to the tab** (L-general-8150): `display: none` drops a page's style and
  //: layout, so every press paid for all of it again, 830 elements and 170 to 230 ms at 4x on Chat. The pointer is on
  //: the button 100 to 400 ms ahead of the press: the page is laid out then, unseen, where the page on screen stands
  //: (`.page-ahead`), and the press only shows it. It keeps `hidden`, so whoever asks which page is up hears the right answer,
  //: and it goes back to nothing if no press comes, or at a key (Tab would walk into it).
  pageArrives.ahead = (name) => {
    const to = document.getElementById(`tab-${name}`), from = document.querySelector(".tab-page:not(.hidden)");
    if (!to || !from || to === from || pageArrives.ahead.of || to.classList.contains("page-ahead")) return void pageArrives.park?.near(name, to);
    //: One still arriving (the first page, just after a start) goes first; then only if the pointer is still there.
    if (pageArrives.live.size) return pageArrives.after(() => document.querySelector(`#tab-bar [data-tab="${name}"]:hover`) && pageArrives.ahead(name));
    pageArrives.box(to, from.getBoundingClientRect());
    to.setAttribute("aria-hidden", "true");
    to.classList.add("page-ahead");
    void to.offsetHeight; //: laid out now, not at a next frame the press may come before
    pageArrives.ahead.of = to;
    pageArrives.ahead.gone = setTimeout(pageArrives.ahead.end, 4000);
  };
  pageArrives.ahead.end = () => {
    clearTimeout(pageArrives.ahead.gone);
    pageArrives.ahead.of?.removeAttribute("aria-hidden");
    pageArrives.ahead.of?.classList.remove("page-ahead");
    pageArrives.ahead.of = null;
    document.querySelector(".page-ahead:not(.hidden)")?.classList.remove("page-parked", "page-ahead");
  };
  const loadCharactersIdle = () => {
    const load = () => ensureModule("characters").then((ok) => ok || charactersLost());
    window.requestIdleCallback ? requestIdleCallback(load, { timeout: 3000 }) : setTimeout(load, 400);
  };
  //: Once the first page is up and still: the faces and the companion (lazy-entries.js), the notes' rail, then each other
  //: tab's page laid out for its first press.
  pageArrives.idle = () => (loadCharactersIdle(), notesListIdle()).then(renderNotesRail.warm).then(() => lazyScript("/js/page-park.js")).then(() => pageArrives.park.all());
  document.addEventListener("keydown", pageArrives.ahead.end, true);
  document.addEventListener("pointerover", (event) => {
    const name = event.target?.closest?.("#tab-bar [data-tab]")?.dataset.tab;
    if (!name || name === prefs.get("activeTab", null)) return;
    if (pageArrives.ahead.of && pageArrives.ahead.of.id !== `tab-${name}`) pageArrives.ahead.end();
    setTimeout(() => (surfaceBuild(name), setTimeout(pageArrives.ahead, 0, name)));
  });
})();
