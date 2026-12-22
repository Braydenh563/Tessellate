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

  //: Asks the desktop window; says whether there is one. The editor's button asks it too.
  async function appDesktopFsToggle() {
    try {
      const next = await apiJson("/desktop/fullscreen", { method: "POST" });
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
      } else if (document.fullscreenElement) {
        await document.exitFullscreen();
      } else {
        await document.documentElement.requestFullscreen();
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

  window.appFullscreen = { ask: appFsAsk, state: appFsState, set: appFsSet, desktopToggle: appDesktopFsToggle, toggle: appToggleFullscreen };
})();
