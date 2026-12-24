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

  //: The presses (fullscreen-soft.js), fetched at the first; without it a panel's change is made at once.
  const press = (name) => async (change) => ((await ensureModule("fullscreenSoft")) ? window.fullscreenSoft[name](change) : change?.());
  const toggle = press("toggle");

  $("fullscreen-btn")?.addEventListener("click", () => toggle());
  document.addEventListener("fullscreenchange", appFullscreenSync);
  //: F11 where the editor does not own it (Focus mode on a document).
  document.addEventListener("keydown", (event) => {
    if (event.key !== "F11" || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.defaultPrevented) return;
    if (!$("tab-documents")?.classList.contains("hidden")) return;
    event.preventDefault();
    toggle();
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

  window.appFullscreen = { ask: appFsAsk, state: appFsState, set: appFsSet, sync: appFullscreenSync, desktopToggle: press("desktopToggle"), toggle, browserFull: press("browserFull"), morph: press("morph") };
})();
