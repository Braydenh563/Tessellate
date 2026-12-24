// lightbox-view.js, part 7: the idle fade, the close and the keyboard. A function of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  //: **The viewer closed: the address is the view's under it again** (L-general-3723). An item opened by its own
  //: address (typed, pressed, a reload) left it in the bar, so the next reload opened the picture again.
  const viewerLeftAddress = () => {
    const here = tabHistory.stack[tabHistory.index];
    if (!here || !/^#\/library\/(image|file|recording)\/\d+$/.test(location.hash)) return;
    history.replaceState({ navId: here.navId, depth: history.state?.depth || 0 }, "", `${location.pathname}${location.search}${routeHash(here)}`);
    routerPaintTitle(here);
  };

  function lightboxKeys(lb) {

    //: **Quiet chrome** (the brief's "auto-hide controls on idle with pointer
    //: reveal"). Only a mouse resting on the picture fades the bars: a key, a
    //: visible focus ring, an open menu or popover, or reduced motion keeps
    //: them, so nobody working from the keyboard ever loses a control.
    const IDLE_MS = 2600;
    let idleTimer = 0;
    let keysSeen = false;
    const canRest = () =>
      !keysSeen &&
      !lb.reducedMotion() &&
      lb.overlay.isConnected &&
      !lb.overlay.querySelector(":focus-visible") &&
      !document.querySelector(".action-menu:not(.hidden), .help-popover:not(.hidden)");
    const wake = (e) => {
      lb.overlay.classList.remove("lightbox-idle");
      clearTimeout(idleTimer);
      if (e && e.pointerType === "mouse" && lb.stageWrap.contains(e.target)) {
        idleTimer = setTimeout(() => {
          if (canRest()) lb.overlay.classList.add("lightbox-idle");
        }, IDLE_MS);
      }
    };
    lb.overlay.addEventListener("pointermove", wake);
    lb.overlay.addEventListener("pointerdown", wake);
    lb.overlay.addEventListener("wheel", wake, { passive: true });

    //: `swapped`: another file takes its place, and the address may already be that one's.
    lb.close = (swapped) => {
      clearTimeout(idleTimer);
      lb.filmSeen?.disconnect();
      lb.dropPlayer();
      lb.overlay.remove();
      setFullscreenSurface("lightbox", false);
      if (swapped !== true) viewerLeftAddress();
      document.removeEventListener("keydown", onKey, true);
      if (lb.opener?.isConnected && lb.opener !== document.body) lb.opener.focus({ preventScroll: true });
    };
    //: Typing keeps its keys: the find box and the file editor are inside this
    //: dialog, and an arrow there moves the caret, not the file; in a player it seeks.
    const typing = (el) => el instanceof Element && el.matches("input, textarea, select, video, audio, [contenteditable=''], [contenteditable='true']");
    //: Ctrl+C is the picture's only while nothing is selected or typed in (a selected reading copies as text).
    const copyKey = (e, above) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || (e.key !== "c" && e.key !== "C") || above || typing(e.target) || String(window.getSelection?.() || "").trim()) return false;
      lb.copyPictureNow();
      e.preventDefault();
      return true;
    };
    const onKey = (e) => {
      keysSeen = true;
      wake();
      //: A menu, a popover or a confirm over the viewer has the keys first.
      const above = document.querySelector(".action-menu:not(.hidden), .help-popover:not(.hidden), .confirm-overlay:not(.hidden)");
      if (e.key === "Escape") {
        //: Escape in the zoom field puts its number back (value-field.js); it does not close the viewer.
        //: Spent: closed in capture, the full screen map must not also leave (L-graph-13).
        if (!above && !e.target.closest?.(".value-field")) (lb.escape(), (e.overlaySpent = true));
        return;
      }
      if (copyKey(e, above)) return;
      if (above || typing(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
      const picture = !lb.img.classList.contains("hidden") && lb.doc.classList.contains("hidden");
      const zoomable = picture || !lb.pdfPages.classList.contains("hidden");
      const key = e.key;
      if (key === "ArrowLeft" && lb.items.length > 1) lb.go(lb.index - 1);
      else if (key === "ArrowRight" && lb.items.length > 1) lb.go(lb.index + 1);
      else if (key === "Home" && lb.items.length > 1 && picture) lb.go(0);
      else if (key === "End" && lb.items.length > 1 && picture) lb.go(lb.items.length - 1);
      else if ((key === "+" || key === "=") && zoomable) lb.zoomBy(1.5);
      else if ((key === "-" || key === "_") && zoomable) lb.zoomBy(1 / 1.5);
      else if (key === "0" && zoomable) lb.fitView();
      else if (key === "1" && picture) lb.actualSize();
      else if ((key === "r" || key === "R") && picture) lb.turn();
      else if ((key === "i" || key === "I") && !lb.infoBtn.classList.contains("hidden")) lb.infoBtn.click();
      else return;
      e.preventDefault();
    };
    // Only empty space closes on click, the picture, the metadata and the
    // nav/close buttons all need to stay clickable without dismissing the
    // dialog they sit inside. The two boxes named here are the empty stage
    // around the file. See `wireBackdropClose`.
    wireBackdropClose(lb.overlay, lb.leave, ".lightbox-stage-wrap, .lightbox-stage");
    lb.closeBtn.addEventListener("click", lb.leave);
    lb.prevBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      lb.go(lb.index - 1);
    });
    lb.nextBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      lb.go(lb.index + 1);
    });
    //: Capture: a menu or the help popover closes itself on its own Escape
    //: listener, and by the bubble this one would see it already gone and
    //: close the viewer under it too.
    document.addEventListener("keydown", onKey, true);
  }
  LightboxParts.keys = lightboxKeys;
})();
