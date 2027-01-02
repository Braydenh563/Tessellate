// router-overlays.js: what the browser's Back and Escape do about an overlay,
// kept out of router.js because that file is boot code at its gzip cap
// (tests/test_boot_budget.py). Called by router.js's popstate listener through `routerBackHook`. Loaded by `LAZY_MODULES.quickNote`
// (app.js, with quick-note.js), preloaded three seconds after boot; `routerSettle` is reached
// through ensureModule in closeSettingsModal.
//
// WORLD_CLASS_PLAN row 32 (the navigation audit, 2026-10-18): browser Back with
// the palette, finder, Guide, shortcuts or quick note open stepped the tab
// history and left the overlay open on the other tab (5 of 5). Back now closes
// the top overlay and puts the history back where it was.

//: The manual and Statistics are places too (INBOX 1335): overlays that push an
//: entry on open, as Settings does; their own close steps back off it. A meeting's page is one (`#/meetings/71`): a
//: reload in the middle of one dropped to the notes list.
const OVERLAY_TABS = { Manual: 1, Statistics: 1, Meeting: 1 };
//: They read as `#/manual` and `#/statistics` while open (B43), and a pasted one
//: opens them at load: both are routes in router.js (`ROUTE_TABS`, `routeEntry`,
//: `routerRestore`), so they hold in the first seconds, before this file loads.
const routerBack = { swallow: 0, timer: 0, browse: null };

//: The top overlay, closed the way its own Escape closes it. True when one was
//: open. Topmost first: a sheet or a dialog sits over the palettes. Settings is
//: not here: it has a history entry of its own, and Back already closes it.
//: `.place` names the manual, Statistics or a meeting when the history is on it: only what
//: lies over it closes here, never it or what it was opened from.
function routerCloseTopOverlay() {
  const place = routerCloseTopOverlay.place;
  //: The screensaver lies over everything: Back ends it, as any key does, and what is under it stays.
  if (document.querySelector("body > .screensaver")) {
    screensaverDo("end");
    return true;
  }
  //: A question on screen (confirm, a name) is over everything else: Back answers it as Escape does (undefined, not "no").
  const ask = [...document.querySelectorAll(".confirm-overlay")].at(-1);
  if (ask) {
    ask.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    return true;
  }
  //: A source preview floats over the page: Back takes a pinned one first (L-ui-modernisation-9804), a hovered one goes with the step.
  const peek = typeof citationPeekState !== "undefined" && citationPeekState.panel && { pinned: citationPeekState.pinned };
  if (peek && (closeCitationPeek({ restoreFocus: peek.pinned }), peek.pinned)) return true;
  const shown = (id) => {
    const el = document.getElementById(id);
    return Boolean(el) && !el.matches(".hidden, [data-panel-min]");
  };
  const call = (name) => window[name]?.();
  //: Each modal overlay and the button that closes it (W12: Back stepped the tab and left these open).
  const OVERLAY_CLOSE_BUTTONS = {
    "history-overlay": "history-close",
    "connections-overlay": "connections-close",
    "binned-overlay": "binned-close",
    "skill-run-overlay": "skill-run-cancel",
    "wb-help-overlay": "wb-help-close",
    "meeting-overlay": "meeting-close",
    "extract-panel": "extract-close",
    "ocr-workspace": "ocr-close",
    "doc-ai-panel": "doc-ai-close",
    "features-overlay": "features-close",
  };
  //: The top sheet closed by its own X, if one is up. One minimised to its pill is not in the way: Back is the page's.
  const sheetClosed = () => {
    const sheets = document.querySelectorAll(".sheet-overlay:not(.sheet-leaving):not(.hidden):not([data-panel-min])");
    if (!sheets.length) return false;
    //: A dialog the phone shows as a sheet (PHONE_SHEET_DIALOGS, the OCR reader) keeps its own X and has no `.sheet-close`: Back pressed nothing and kept the step (W12 at 390, 8 of 9).
    const top = sheets[sheets.length - 1];
    if (place === "Meeting" && top.dataset.sheet === "meeting") return false;
    const own = document.getElementById(OVERLAY_CLOSE_BUTTONS[top.id]);
    const x = top.querySelector(".sheet-close") || own;
    //: A headless sheet (a `<sheet-host>`, a meeting's page) draws no X of the sheet's: closed as Escape does it. A
    //: meeting had neither, so Back changed the address and left it open.
    if (x) x.click();
    else top.closeSheet?.();
    if (own && !top.classList.contains("hidden") && !top.querySelector(".sheet-close")) top.classList.add("hidden");
    return true;
  };
  if (sheetClosed()) return true;
  const dialog = document.querySelector("dialog[open]:not([data-panel-min])");
  if (dialog) {
    if (typeof dialog.requestClose === "function") dialog.requestClose();
    else dialog.close();
    return true;
  }
  if (place !== "Manual" && typeof manualOpen !== "undefined" && manualOpen.close) {
    manualOpen.close();
    return true;
  }
  if (document.querySelector(".lightbox")) {
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    return true;
  }
  //: The graph's note panel is a sheet at a phone and floats on a desktop; Back left it open on the hidden map (L593).
  const graphStepped = () => {
    const popup = document.getElementById("graph-popup");
    if (popup && popup.offsetParent !== null && !popup.classList.contains("hidden")) {
      call("closeGraphPopup");
      return true;
    }
    //: A Matrix's square opened for its notes is a step in: Back is the way out of it, not off the Graph.
    return typeof GraphCanvasKit !== "undefined" && document.body.dataset.tab === "graph" && Boolean(GraphCanvasKit.gcShowBack?.());
  };
  if (!place && graphStepped()) return true;
  const closers = [
    ["sketch-overlay", "closeSketch"],
    ["finder-overlay", "closeFinder"],
    ["shortcuts-overlay", "closeShortcuts"],
    ["features-overlay", "closeFeatures"],
    ["notif-panel", "closeNotifications"],
  ];
  for (const [id, name] of closers) {
    if (!shown(id)) continue;
    call(name);
    return true;
  }
  //: The other modal overlays close on their own X (a closer that also puts focus back).
  for (const [overlay, button] of Object.entries(OVERLAY_CLOSE_BUTTONS)) {
    if (!shown(overlay)) continue;
    document.getElementById(button)?.click();
    //: A closer not wired yet (its lazy bundle not loaded) must not leave it open under a Back that was spent on it.
    const el = document.getElementById(overlay);
    if (!el.classList.contains("hidden")) el.classList.add("hidden");
    return true;
  }
  //: The agent's palette has no closer of its own: hiding it is what its Escape does.
  if (shown("command-palette-overlay")) {
    document.getElementById("command-palette-overlay").classList.add("hidden");
    return true;
  }
  return false;
}

//: Called first by router.js's popstate listener; true when the step was
//: spent on closing an overlay, so the tab history is not walked. The step the
//: browser already took is taken back with `history.go`, whose own popstate is
//: swallowed.
function routerBackHook(event) {
  //: The colour sheet's own history entry (colour-picker.js): that step is spent on it alone.
  if (window.ColourPicker?.tookBack()) return true;
  if (routerBack.swallow) {
    routerBack.swallow = 0;
    window.clearTimeout(routerBack.timer);
    return true;
  }
  //: Settings has an entry of its own and is not in the closer table, so an overlay over it (a sheet, a dialog) takes this Back first and Settings stays (L-world-class-75: it used to close under the sheet).
  //: The manual and Statistics have entries of their own, as Settings does; a question over one takes Back first (L-general-7350).
  const place = OVERLAY_TABS[tabHistory.stack[tabHistory.index]?.tab] ? tabHistory.stack[tabHistory.index].tab : null;
  routerCloseTopOverlay.place = place;
  //: Ask's trail (ask-browser.js, L-chat-58): a step back off a thread or a note opened around.
  if (!place && routerBack.browse?.(event.state)) return true;
  const navId = event.state && event.state.navId;
  const to = navId ? tabHistory.stack.findIndex((entry) => entry.navId === navId) : -1;
  const delta = to - tabHistory.index;
  //: Back off an address a link pushed (a note's link to a picture): the same tab entry, so nothing to walk, and what the link opened closes.
  if (to >= 0 && !delta && routerCloseTopOverlay()) return true;
  if (to < 0 || !delta || !routerCloseTopOverlay()) return false;
  routerBack.swallow = 1;
  //: A refused traversal would leave the flag eating the next real Back.
  routerBack.timer = window.setTimeout(() => {
    routerBack.swallow = 0;
  }, 1500);
  history.go(-delta);
  return true;
}

//: **An entry from before a reload** (L-whiteboard-10650): the browser still has it, the list does not. It takes its place in
//: the list, before or after what is open, so Back, Forward and the history menu go on from there; it was put on top as a
//: new visit, and Back's own button then went round in a circle. False for what opens by a door of its own (one picture,
//: the manual), which `routerOpen` does.
routerBackHook.older = (entry, state) => {
  if (!state?.navId || OVERLAY_TABS[entry.tab] || /^(image|file|recording|reminder|goal|bookmark|contact):/.test(entry.section)) return false;
  const { stack, index } = tabHistory, back = state.depth < (stack[index]?.depth ?? 0);
  let at = index + (back ? -1 : 1);
  if (stack[at]?.tab !== entry.tab || stack[at].section != entry.section) stack.splice((at = back ? index : index + 1), 0, entry);
  if (back && at === index) tabHistory.index += 1;
  routerOnVisit(stack[at], false);
  goToTabHistory(at, { fromBrowser: true }).then(() => {
    routerBackHook.under();
    routerPaintTitle(tabHistory.stack[tabHistory.index]);
  });
  return true;
};

//: What the browser's Back goes to from here, put under the open entry when the list does not hold it: the start page a
//: reload opens on the way was never in the browser's history, and Back's own button named it.
routerBackHook.under = () => {
  const { stack, index } = tabHistory, from = history.state?.from, below = stack[index - 1];
  if (!from?.tab || index > 1 || (below?.tab === from.tab && below.section === from.section)) return;
  stack.splice(0, index, { ...from });
  tabHistory.index = 1;
  paintTabHistory();
};
routerRestore.done.then(routerBackHook.under);

//: Settings closed by its own X or Escape rather than by a step through
//: history. The entry Settings pushed is stepped back off, as Back would, so
//: the address names what is on screen and Forward reopens Settings (it used
//: to rewrite that entry's address to the tab underneath, so Forward onto it
//: showed the wrong hash). With no tab entry behind it (a pasted
//: `#/settings`, a rows-taken-off history) the address is corrected in place.
function routerSettle() {
  if (!/^#\/settings/.test(location.hash)) return;
  const tab = prefs.get("activeTab", null) || "dashboard";
  //: Past every Settings entry, not one: each pane visited inside Settings is
  //: an entry, so stepping off one left Back reopening Settings (wc-109, 421 j).
  let under = tabHistory.index;
  while (under > 0 && tabHistory.stack[under]?.tab === "settings") under -= 1;
  const before = under < tabHistory.index ? tabHistory.stack[under] : null;
  const steps = tabHistory.index - under;
  //: Only onto an entry this page wrote: a Settings opened straight from its
  //: address has the browser's blank page under it (CI e2e, d04186d).
  if (before && before.tab === tab && history.state?.depth >= steps && routerGo(-steps)) return;
  //: A stack walking on its own (`edited`): the same step, without the browser.
  if (before && before.tab === tab && tabHistory.edited) {
    goToTabHistory(under);
    return;
  }
  const entry = { tab, section: null };
  try {
    history.replaceState(history.state, "", `${location.pathname}${location.search}${routeHash(entry)}`);
  } catch {
    // As in routerOnVisit.
  }
  routerPaintTitle(entry);
}

//: The agent's palette opens from a click on the status bar or a key, and
//: closes by four paths (Escape, backdrop, toggle, a skill running); focus went
//: to BODY on all of them (audit, 2026-10-18). One observer returns it to the
//: opener `toggleAgentPalette` recorded.
(() => {
  const overlay = document.getElementById("command-palette-overlay");
  if (!overlay) return;
  new MutationObserver(() => {
    if (!overlay.classList.contains("hidden")) return;
    const back = overlay.opener;
    overlay.opener = null;
    //: After the frame that hid it: the focus settled the page the hide had just dirtied (65ms at 4x, INBOX 1534).
    afterFrames(() => setTimeout(() => {
      const active = document.activeElement;
      if (back && back.isConnected && overlay.classList.contains("hidden") && (!active || active === document.body || overlay.contains(active))) back.focus?.();
    }), 1);
  }).observe(overlay, { attributes: true, attributeFilter: ["class"] });
})();

//: An overlay's own close, not a move through history (manual.js, statistics.js).
//: `stay`: the close is about to go somewhere, so the entry stays for Back.
function overlayClosed(name, { stay = false } = {}) {
  if (stay || tabHistory.navigating) return;
  if (tabHistory.stack[tabHistory.index]?.tab === name && tabHistory.index > 0) stepTabHistory(-1);
}

//: `openHistoryEntry`'s first step. The manual and Statistics open over what is
//: under them (a manual opened from Settings keeps Settings behind it); any
//: other entry closes both, and a meeting's page. True when the entry was one of them.
async function overlayGo(entry) {
  if (entry.tab !== "Manual") (typeof manualOpen !== "undefined" ? manualOpen : null)?.close?.();
  if (entry.tab !== "Statistics" && typeof statsCard !== "undefined") statsCard.close?.();
  if (entry.tab !== "Meeting") window.MeetingsKit?.closeMeeting?.();
  if (entry.tab === "Meeting") {
    if (await ensureModule("meetings")) await openMeetingSheet(Number(entry.section.slice("meeting:".length)));
  } else if (entry.tab === "Manual") {
    if (await lazyScript("/js/manual.js")) await openManual();
  } else if (entry.tab === "Statistics") {
    openStatistics(null, true);
  } else {
    return false;
  }
  paintTabHistory();
  return true;
}

//: A notebook may hold "undefined" or junk where a colour goes (a picker once stored it): dropped on load, here
//: because this file arrives right after the start and start-up bytes are capped. Readers check before they paint.
for (const key of ["page-bg", "page-bg-dark", "accent-custom"]) {
  const held = prefs.get(key, null);
  if (held !== null && !CSS.supports("background", held)) prefs.remove(key);
}
