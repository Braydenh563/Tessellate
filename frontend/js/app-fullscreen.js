// app-fullscreen.js: the window's full screen, app-wide (L-documents-319).
//: One state for the bar button and the editor's (`docDesktopFs`); the editor's focus view gives back only the
//: full screen it took itself (`docFocusOwnsFullscreen`).
(() => {
  function appFsState() {
    appFsState.state ||= { asked: false, available: false, full: false };
    return appFsState.state;
  }

  //: The server's answer about the desktop window (`GET /desktop/fullscreen`, asked once at boot).
  function appFsSet(state) {
    Object.assign(appFsState(), { asked: true, available: !!state?.available, full: !!state?.fullscreen });
    appFullscreenSync();
  }

  function appFullscreenSync() {
    const state = appFsState();
    const full = state.available ? state.full : !!document.fullscreenElement;
    setFullscreenSurface("window", full);
    const button = $("fullscreen-btn");
    if (!button) return;
    button.classList.toggle("hidden", !document.fullscreenEnabled && !state.available);
    button.setAttribute("aria-pressed", String(full));
    button.title = full ? "Leave full screen (F11)" : "Full screen (F11)";
    button.setAttribute("aria-label", full ? "Leave full screen" : "Full screen");
    //: The glyph is made here, not shipped in index.html (the boot page's element cap).
    const icon = button.querySelector("i") || button.appendChild(Object.assign(document.createElement("i"), { ariaHidden: "true" }));
    icon.className = full ? "ph ph-arrows-in" : "ph ph-arrows-out";
  }

  const still = () => reducedMotionWanted() || document.documentElement.dataset.uiMotion === "off" || document.hidden;

  //: Done when the window has kept one size for 120 ms, or 0.6 s after it was asked.
  const sizeSettled = () =>
    new Promise((done) => {
      const end = () => (window.removeEventListener("resize", again), done());
      let timer = setTimeout(end, 600);
      const again = () => (clearTimeout(timer), (timer = setTimeout(end, 120)));
      window.addEventListener("resize", again);
    });

  //: **The page fades out, the window changes size, the page fades in at its new one** (the owner, 2026-12-24: "very
  //: glitchy and not smooth"): every size on the way was a layout of its own, and each one showed.
  async function softly(change) {
    if (still()) return change();
    const away = document.body.animate([{ opacity: 1 }, { opacity: 0 }], { ...uiTiming("exit"), fill: "forwards" });
    await away.finished.catch(() => {});
    const settled = sizeSettled();
    try {
      return await change();
    } finally {
      await settled;
      document.body.animate([{ opacity: 0 }, { opacity: 1 }], uiTiming("base"));
      away.cancel();
    }
  }

  //: The same for a panel that fills the page (the map, a board): the old picture stays until the new one is drawn.
  function morph(change) {
    if (still() || !document.startViewTransition) return change();
    const fade = document.startViewTransition(() => {
      change();
      return new Promise((drawn) => setTimeout(drawn, 140)); // the map refits 50 ms after the change, then draws
    });
    for (const step of [fade.ready, fade.finished]) step?.catch(() => {}); // skipped by a newer one
    return undefined;
  }

  const browserFull = () => softly(() => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()));

  //: Asks the desktop window; says whether there is one. The editor's button asks it too.
  async function appDesktopFsToggle() {
    try {
      const next = await softly(() => apiJson("/desktop/fullscreen", { method: "POST" }));
      Object.assign(appFsState(), { available: !!next?.available, full: !!next?.fullscreen });
      //: The editor's buttons ask here too; the bar's icon follows every answer, not only its own click.
      appFullscreenSync();
      return appFsState().available;
    } catch {
      return false;
    }
  }

  async function appToggleFullscreen() {
    const state = appFsState();
    try {
      if (state.available) {
        if (!(await appDesktopFsToggle())) throw new Error("no window");
      } else {
        await browserFull();
      }
    } catch {
      toast("Full screen is not available in this window.", "info");
    }
    appFullscreenSync();
    window.docFocusKit?.syncFullscreen();
  }

  $("fullscreen-btn")?.addEventListener("click", appToggleFullscreen);
  document.addEventListener("fullscreenchange", appFullscreenSync);
  //: F11 where the editor does not own it (Focus mode on a document).
  document.addEventListener("keydown", (event) => {
    if (event.key !== "F11" || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.defaultPrevented) return;
    if (!$("tab-documents")?.classList.contains("hidden")) return;
    event.preventDefault();
    appToggleFullscreen();
  });
  appFullscreenSync();
  // The desktop window's own title bar already shows the app's icon, so the
  // header's logo tile under it is the same mark twice (INBOX 705). The server
  // says whether this page runs in that window (`window_hook`, the same
  // answer the documents full screen asks); the answer is kept on this
  // device so the next launch paints without the tile, rather than drawing
  // it and pulling it back when the reply lands. A browser tab keeps it.
  async function appFsAsk() {
    document.documentElement.dataset.chrome = prefs.get("windowChrome", "");
    const state = await apiJson("/desktop/fullscreen", { silent: true }).catch(() => null);
    if (!state) return;
    appFsSet(state);
    const chrome = state.available ? "native" : "";
    document.documentElement.dataset.chrome = chrome;
    prefs.set("windowChrome", chrome);
  }

  window.appFullscreen = { ask: appFsAsk, state: appFsState, set: appFsSet, desktopToggle: appDesktopFsToggle, toggle: appToggleFullscreen, browserFull, morph };
})();
