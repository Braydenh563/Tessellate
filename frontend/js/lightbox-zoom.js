// lightbox-view.js, part 3: zoom, fit, rotate and the pan and pinch that move the picture. Functions of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  function lightboxZoom(lb) {

    // Zoom is the gap that mattered most: a lightbox that cannot magnify is
    // just a bigger thumbnail, and the OCR panel below is often the only way
    // to read text in a picture precisely because you could not zoom into it.
    lb.zoom = 1;
    lb.panX = 0;
    lb.panY = 0;
    //: Quarter turns, kept cumulative (90, 180, 270, 360...) so the eased
    //: transform always turns the same way rather than unwinding at 360.
    lb.rotation = 0;
    const ZOOM_MIN = 1;
    lb.zoomLabel = document.createElement("span");
    lb.zoomLabel.className = "lightbox-zoom-label";
    //: The readout is a typeable number with a dropdown (INBOX 1694 b, value-field.js): 150 and Enter zooms to 150% of the picture's own pixels.
    const zoomField = valueField(lb.zoomLabel, {
      value: 100,
      min: 5,
      max: 3200,
      label: "Zoom percent",
      format: (v) => `${Math.round(v)}%`,
      presets: [25, 50, 75, 100, 150, 200, 400].concat([{ label: "Fit", run: () => lb.fitView() }]),
      onCommit: (pct) => {
        lb.glide();
        lb.setZoom((pct / 100) * (lb.zoomTarget() === lb.img && lb.img.naturalWidth && lb.img.offsetWidth ? lb.actualZoom() : 1));
      },
    });
    lb.reducedMotion = () => reducedMotionWanted();
    //: A turned picture is fitted again: a wide photo stood on its end is as
    //: tall as it was wide, so it is scaled into the box it had.
    const turnFit = () => {
      if (!(lb.rotation % 180)) return 1;
      const w = lb.img.offsetWidth;
      const h = lb.img.offsetHeight;
      if (!w || !h) return 1;
      const maxH = parseFloat(getComputedStyle(lb.img).maxHeight) || h;
      return Math.min(1, lb.stage.clientWidth / h, maxH / w);
    };
    //: The zoom at which one picture pixel is one CSS pixel ("actual size").
    lb.actualZoom = () =>
      lb.img.naturalWidth && lb.img.offsetWidth ? lb.img.naturalWidth / (lb.img.offsetWidth * turnFit()) : 1;
    const zoomMax = () => (lb.zoomTarget() === lb.img ? Math.min(32, Math.max(6, lb.actualZoom() * 2)) : 6);
    //: Eased only for a zoom asked for by a press (a button, a key, a double
    //: click, a turn); a wheel, a pinch and a drag follow the hand directly.
    let glideTimer = 0;
    lb.glide = () => {
      if (lb.reducedMotion()) return;
      const target = lb.zoomTarget();
      target.classList.add("lightbox-glide");
      clearTimeout(glideTimer);
      glideTimer = setTimeout(() => target.classList.remove("lightbox-glide"), 260);
    };
    // A single image is the usual target; a PDF shown as pages (pdfPages,
    // below) is a second one, added when PDFs stopped being AI-text-only, 
    // "or zoom. a lot of controls are missing," reported live once pages
    // started rendering. Same zoom state and the same three buttons drive
    // both; only which element the transform lands on, and which container's
    // scroll resets on "Fit", differ.
    lb.zoomTarget = () => (!lb.pdfPages.classList.contains("hidden") ? lb.pdfPages : lb.img);
    lb.scrollTarget = () => (!lb.pdfPages.classList.contains("hidden") ? lb.doc : lb.stage);
    lb.applyZoom = () => {
      const target = lb.zoomTarget();
      const isImg = target === lb.img;
      if (lb.zoom === 1) lb.panX = lb.panY = 0;
      //: The other of the two keeps no zoom of its own: paging from a zoomed
      //: PDF to a picture reset the picture only, and the page column came
      //: back at the old scale (with the zoom reading 100%) on the next PDF.
      const other = isImg ? lb.pdfPages : lb.img;
      if (other.style.transform) other.style.transform = "";
      other.classList.remove("zoomed");
      if (isImg) {
        //: Scaled from the top left (see the CSS), turned about the middle of
        //: the picture's own box, so `setZoom`'s anchor arithmetic is the same
        //: at every turn.
        const parts = [];
        if (lb.zoom !== 1) parts.push(`translate(${lb.panX}px, ${lb.panY}px) scale(${lb.zoom})`);
        if (lb.rotation % 360) {
          const cx = lb.img.offsetWidth / 2;
          const cy = lb.img.offsetHeight / 2;
          parts.push(`translate(${cx}px, ${cy}px) rotate(${lb.rotation}deg) scale(${turnFit()}) translate(${-cx}px, ${-cy}px)`);
        }
        target.style.transform = parts.join(" ");
      } else {
        target.style.transform = lb.zoom === 1 ? "" : `scale(${lb.zoom})`;
      }
      lb.stage.classList.toggle("zoomed-img", isImg && lb.zoom > 1);
      // Set on the stage too, a multi-page column has no single element
      // whose own hover state would otherwise flip the grab cursor.
      target.classList.toggle("zoomed", lb.zoom > 1);
      lb.stage.classList.toggle("zoomed", lb.zoom > 1);
      //: A picture's readout is against its own pixels, as every viewer's is:
      //: "53%" at Fit for a picture twice the window, "100%" at actual size.
      const pixels = isImg && lb.img.naturalWidth && lb.img.offsetWidth;
      zoomField.set(Math.round((pixels ? lb.zoom / lb.actualZoom() : lb.zoom) * 100));
      lb.fitBtn.setAttribute("aria-pressed", String(lb.zoom === 1));
      //: Pressed when the picture is already at actual size, so a press that
      //: changes nothing (a picture smaller than the window, where fit is 1:1)
      //: says why (owner 2026-10-19: "is that ratio button meant to do anything").
      lb.actualBtn.setAttribute("aria-pressed", String(Math.abs(lb.zoom - lb.actualZoom()) < 0.01));
      // Only grab-able once there is something to pan to.
      //: **Only when it is not already there** (INBOX 424f). `show()` sets the
      //: zoom back to fit for every picture, so paging through a gallery called
      //: `scrollTo` on every press, and a `scrollTo` against a stage whose
      //: picture was just swapped is a forced layout: measured at 4x CPU, 375ms
      //: of five next/previous presses, for a stage that was already at its
      //: origin. `scrolledAway` is kept by the scroll listeners below, so the
      //: question costs no layout read.
      if (lb.zoom === 1) {
        const scroller = lb.scrollTarget();
        if (lb.scrolledAway.has(scroller)) {
          scroller.scrollTo({ left: 0, top: 0 });
          lb.scrolledAway.delete(scroller);
        }
      }
    };
    //: Which of the two scrollers is somewhere other than its top-left corner,
    //: from their own scroll events (a pan, a scrollbar, a wheel, the browser
    //: clamping after the content changed), read when the event fires, when
    //: layout is already clean.
    lb.scrolledAway = new WeakSet();
    lb.trackScrolledAway = (el) => {
      el.addEventListener(
        "scroll",
        () => {
          if (el.scrollLeft || el.scrollTop) lb.scrolledAway.add(el);
          else lb.scrolledAway.delete(el);
        },
        { passive: true }
      );
    };
    lb.trackScrolledAway(lb.stage);
    //: **Zoom where you are looking** (the owner: "I cant zoom in on specific
    //: parts only the top left of the attachment or image"). The scale's origin
    //: is the top left (so the overflow stays scrollable, see the CSS), which
    //: left every zoom anchored there. `anchor` is a viewport point, the
    //: pointer for a wheel or pinch or double-click, the stage's centre for the
    //: buttons: the fraction of the picture under it is measured before the
    //: scale and scrolled back under it after. Two rect reads per zoom step, on
    //: a user action, never per frame.
    //: A picture is panned by a translate, not by scrolling: a scroll area
    //: cannot reach overflow past its start edge, so every anchor near a
    //: small picture's left or top was clamped and the zoom drifted to the
    //: top left (measured: 70% across landed at 56%). Translate has no such
    //: edge. The PDF column keeps its scroll, which it needs for its pages.
    lb.setZoom = (next, anchor = null) => {
      const target = lb.zoomTarget();
      const scroller = lb.scrollTarget();
      const before = target.getBoundingClientRect();
      const box = scroller.getBoundingClientRect();
      const [ax, ay] = anchor || [box.left + box.width / 2, box.top + box.height / 2];
      const fx = before.width ? (ax - before.left) / before.width : 0.5;
      const fy = before.height ? (ay - before.top) / before.height : 0.5;
      const from = lb.zoom;
      lb.zoom = Math.min(zoomMax(), Math.max(ZOOM_MIN, Math.round(next * 1000) / 1000));
      if (target === lb.img) {
        //: The transform's origin on screen: the picture's layout corner plus
        //: the pan. Not the bounding box's corner, which a turn moves.
        const ox = box.left + lb.img.offsetLeft - lb.stage.scrollLeft + lb.panX;
        const oy = box.top + lb.img.offsetTop - lb.stage.scrollTop + lb.panY;
        lb.panX += (ax - ox) * (1 - lb.zoom / from);
        lb.panY += (ay - oy) * (1 - lb.zoom / from);
        lb.applyZoom();
        return;
      }
      lb.applyZoom();
      if (lb.zoom === 1) return;
      const after = target.getBoundingClientRect();
      scroller.scrollLeft += after.left + fx * after.width - ax;
      scroller.scrollTop += after.top + fy * after.height - ay;
    };
    //: `where` is the bar a control lives in: the document's own row under the
    //: page (the default), the top bar, or a zone of the view dock. An
    //: icon-only control takes its title as its name.
    lb.actionBtn = (label, title, fn, where = lb.actions) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "ghost small lightbox-action";
      b.title = title;
      setLabel(b, label);
      if (!b.querySelector(".ph-text") && b.textContent.trim().length <= 1) {
        b.classList.add("icon-only");
        b.setAttribute("aria-label", title.replace(/ \([^)]*\)$/, ""));
      }
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        fn(b);
      });
      where.appendChild(b);
      return b;
    };
    lb.zoomBy = (factor) => {
      lb.glide();
      lb.setZoom(lb.zoom * factor);
    };
    lb.fitView = () => {
      lb.glide();
      lb.setZoom(1);
    };
    lb.actualSize = () => {
      lb.glide();
      lb.setZoom(lb.zoomTarget() === lb.img ? lb.actualZoom() : 1);
    };
    lb.turn = () => {
      if (lb.zoomTarget() !== lb.img) return;
      lb.glide();
      lb.rotation += 90;
      lb.setZoom(1);
      lb.applyZoom();
    };
  }
  LightboxParts.zoom = lightboxZoom;

  function lightboxPan(lb) {

    // Drag to pan, once zoomed. The scrollbars already pan the stage, but a
    // magnified picture with `cursor: grab` on it that does not actually drag
    // is an affordance telling a lie, every image viewer drags here.
    //
    // Bound to both `img` and `pdfPages`, panning whichever container
    // `scrollTarget()` says actually scrolls (`stage` for the image, `doc`
    // for PDF pages): reported live: "when zooming in on docs or images etc
    // in the lightbox, i cant drag to adjust the zoom position." This only
    // ever panned `stage.scroll{Left,Top}` via listeners on `img` alone, the
    // same single-target gap `zoomTarget()`/`scrollTarget()` above already
    // exist to close for zoom and Fit; drag never got the same treatment when
    // PDF pages gained their own zoomable, independently-scrolling view.
    let panning = null;
    const startPan = (el) => (e) => {
      if (lb.zoom === 1) return;
      e.preventDefault();
      el.classList.remove("lightbox-glide");
      const scroller = lb.scrollTarget();
      panning = { x: e.clientX, y: e.clientY, left: scroller.scrollLeft, top: scroller.scrollTop, px: lb.panX, py: lb.panY };
      el.setPointerCapture(e.pointerId);
      el.style.cursor = "grabbing";
    };
    const movePan = (e) => {
      if (!panning) return;
      if (lb.zoomTarget() === lb.img) {
        lb.panX = panning.px + (e.clientX - panning.x);
        lb.panY = panning.py + (e.clientY - panning.y);
        lb.applyZoom();
        return;
      }
      const scroller = lb.scrollTarget();
      scroller.scrollLeft = panning.left - (e.clientX - panning.x);
      scroller.scrollTop = panning.top - (e.clientY - panning.y);
      //: Now, not at the scroll event a frame later: a Fit pressed inside that
      //: frame must still see the pan.
      lb.scrolledAway.add(scroller);
    };
    const endPan = (el) => (e) => {
      if (!panning) return;
      panning = null;
      el.style.cursor = "";
      if (e.pointerId !== undefined && el.hasPointerCapture(e.pointerId)) {
        el.releasePointerCapture(e.pointerId);
      }
    };
    // A drag that ends on the picture must not also read as a click on the
    // backdrop, which closes the dialog, panning to the edge of a picture
    // and having the whole thing vanish is the bug this prevents.
    //
    // `pdfPages` doesn't exist yet at this point in `openLightbox` (it's
    // built further down, alongside the rest of the document view), wiring
    // it up here throws a temporal-dead-zone ReferenceError the instant the
    // lightbox opens. `bindPan`, called once `pdfPages` is actually in scope.
    lb.bindPan = (el) => {
      el.addEventListener("pointerdown", startPan(el));
      el.addEventListener("pointermove", movePan);
      el.addEventListener("pointerup", endPan(el));
      el.addEventListener("pointercancel", endPan(el));
      el.addEventListener("click", (e) => e.stopPropagation());
    };
    lb.bindPan(lb.img);
    //: **A finger's gestures on the picture**: two pinch about their midpoint,
    //: one swiped sideways at Fit moves to the next or previous file. Measured
    //: before at 390: a swipe and a pinch both left the view as it was. The
    //: picture takes `touch-action: none` (lightbox-lazy.css), so the browser
    //: hands these over instead of scrolling the dialog.
    const fingers = new Map();
    let pinch = null;
    let swipe = null;
    const spread = () => {
      const [a, b] = [...fingers.values()];
      return { d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, mid: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] };
    };
    lb.img.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "mouse") return;
      fingers.set(e.pointerId, [e.clientX, e.clientY]);
      if (fingers.size === 2) {
        panning = null;
        swipe = null;
        pinch = { d: spread().d, z: lb.zoom };
      } else if (fingers.size === 1 && lb.zoom === 1) {
        swipe = { x: e.clientX, y: e.clientY };
      }
    });
    lb.img.addEventListener("pointermove", (e) => {
      if (!fingers.has(e.pointerId)) return;
      fingers.set(e.pointerId, [e.clientX, e.clientY]);
      if (pinch && fingers.size === 2) {
        const now = spread();
        lb.setZoom(pinch.z * (now.d / pinch.d), now.mid);
      }
    });
    const liftFinger = (e) => {
      if (!fingers.has(e.pointerId)) return;
      fingers.delete(e.pointerId);
      if (fingers.size < 2) pinch = null;
      if (!swipe || fingers.size || e.type === "pointercancel") return;
      const dx = e.clientX - swipe.x;
      const dy = e.clientY - swipe.y;
      swipe = null;
      if (lb.items.length > 1 && lb.zoom === 1 && Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.5) {
        lb.show(lb.index + (dx < 0 ? 1 : -1));
      }
    };
    lb.img.addEventListener("pointerup", liftFinger);
    lb.img.addEventListener("pointercancel", liftFinger);
  }
  LightboxParts.pan = lightboxPan;
})();
