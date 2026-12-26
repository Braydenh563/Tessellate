// glass-controls.js: the pool of light that follows a mouse over a glass control (glass-controls-lazy.css). Lazy, with
// that sheet. One passive listener, one write a frame, only on the control under the pointer; none for a finger, for
// reduced motion or in Performance mode.
(() => {
  const CONTROLS = "button, .select-opener, .chip-interactive";
  const root = document.documentElement;
  const fine = matchMedia("(hover: hover) and (pointer: fine)");
  let lit, x, y, frame;
  const off = () => !fine.matches || root.dataset.glassControls !== "on" || root.dataset.glass !== "on" || root.dataset.uiMotion === "off" || reducedMotionWanted();
  const clear = () => {
    lit?.removeAttribute("data-glass-lit");
    lit?.style.removeProperty("--lit-x");
    lit?.style.removeProperty("--lit-y");
    lit = null;
  };
  const paint = () => {
    frame = 0;
    if (!lit) return;
    const box = lit.getBoundingClientRect();
    lit.style.setProperty("--lit-x", `${Math.round(x - box.left)}px`);
    lit.style.setProperty("--lit-y", `${Math.round(y - box.top)}px`);
    lit.setAttribute("data-glass-lit", "");
  };
  document.addEventListener(
    "pointermove",
    (event) => {
      if (event.pointerType === "touch" || off()) return clear();
      const control = event.target.closest?.(CONTROLS);
      if (control !== lit) clear();
      if (!(lit = control)) return;
      x = event.clientX;
      y = event.clientY;
      frame ||= requestAnimationFrame(paint);
    },
    { passive: true }
  );
})();
