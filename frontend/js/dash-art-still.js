// dash-art-still.js: the still sky's canvas, out of dash-art.js (L624 size cap).
// Classic script, wrapped; the lazy `dashArt` bundle loads it right before dash-art.js,
// which takes `window.dashArtStill` as its `artStill`.

(() => {
  //: **The few p5 calls the sketch makes, over a plain canvas** (INBOX 1530 d),
  //: for the still sky. The canvas is sized and scaled as p5 sizes it (`pixelDensity` is the ceiling
  //: of the device ratio). A loop runs only while a Regenerate cross-fades.
  window.dashArtStill = function artStill(sketch, holder) {
    const born = performance.now();
    let canvas = null;
    let frame = 0;
    let looping = true;
    let fps = 60;
    let last = 0;
    const p = { TWO_PI: Math.PI * 2, HSL: "hsl" };
    const size = (w, h) => {
      const k = Math.ceil(window.devicePixelRatio) || 1;
      canvas.width = Math.floor(w * k);
      canvas.height = Math.floor(h * k);
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      p.drawingContext.setTransform(k, 0, 0, k, 0, 0);
    };
    const next = () => requestAnimationFrame(tick);
    const tick = (now) => {
      frame = looping ? next() : 0;
      if (!looping || now - last < 1000 / fps - 2) return;
      last = now;
      p.draw?.();
    };
    Object.assign(p, {
      millis: () => performance.now() - born,
      colorMode() {},
      frameRate: (n) => { fps = n; },
      loop() {
        looping = true;
        frame ||= next();
      },
      noLoop() {
        looping = false;
        cancelAnimationFrame(frame);
        frame = 0;
      },
      createCanvas(w, h) {
        canvas = document.createElement("canvas");
        p.drawingContext = canvas.getContext("2d");
        size(w, h);
        holder.appendChild(canvas);
      },
      //: Empties the picture; whoever asked arranges the sky for the new size and paints it.
      resizeCanvas: (w, h) => size(w, h),
      saveCanvas(name, ext, from = canvas) {
        from.toBlob((blob) => {
          const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `${name}.${ext}` });
          link.click();
          setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        });
      },
      remove() {
        p.noLoop();
        canvas?.remove();
      },
    });
    sketch(p);
    p.setup();
    if (looping) p.loop();
    return p;
  };
  //: **A sky on a page nobody is looking at waits for that page** (L-general-4818): it was built twice for each look tried
  //: in Settings over Notes, a restyle read at once and 100 to 200ms of drawing at 4x.
  let seen = null;
  window.dashArtStill.whenSeen = (holder, run) => {
    seen ||= new IntersectionObserver((told) => {
      const entry = told.at(-1);
      if (!entry.isIntersecting || holder.closest(".tab-page.hidden")) return;
      seen.disconnect();
      seen = null;
      run();
    });
    seen.observe(holder);
  };
})();
