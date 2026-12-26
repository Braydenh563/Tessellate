// fullscreen-soft.js: going in and out of full screen without the jumps, for the window and for a panel (app-fullscreen.js
// fetches it at the first press).
(() => {
  const still = () => reducedMotionWanted() || document.documentElement.dataset.uiMotion === "off" || document.hidden;

  //: Done when the window has kept one size for 120 ms, or 0.6 s after it was asked.
  const sizeSettled = () =>
    new Promise((done) => {
      const end = () => (unhear(), done());
      let timer = setTimeout(end, 600);
      const unhear = onViewportResize({ read: () => (clearTimeout(timer), (timer = setTimeout(end, 120))) });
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
      Object.assign(appFullscreen.state(), { available: !!next?.available, full: !!next?.fullscreen });
      //: The editor's buttons ask here too; the bar's icon follows every answer, not only its own click.
      appFullscreen.sync();
      return appFullscreen.state().available;
    } catch {
      return false;
    }
  }

  async function appToggleFullscreen() {
    const state = appFullscreen.state();
    try {
      if (state.available) {
        if (!(await appDesktopFsToggle())) throw new Error("no window");
      } else {
        await browserFull();
      }
    } catch {
      toast("Full screen is not available in this window.", "info");
    }
    appFullscreen.sync();
    window.docFocusKit?.syncFullscreen();
  }

  window.fullscreenSoft = { morph, browserFull, desktopToggle: appDesktopFsToggle, toggle: appToggleFullscreen };
})();
