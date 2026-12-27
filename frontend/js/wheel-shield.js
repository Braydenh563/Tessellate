// wheel-shield.js: while the wheel turns a long list, the pointer rests on a shield and not on the rows sliding under it.
// Loaded on the first turn of a wheel (lazy-entries.js); its one rule is in wheel-shield-lazy.css.

//: **A row that only slides past is not hovered.** Each notch put another row under a still pointer: its hover look, its
//: actions fading in, the last row's fading out, a layer for each, and the page's hit test and layer pass again. That was
//: two thirds of the work of a scroll over notes already built (20 notches at 4x CPU, 3,000 notes: 1,860 ms, 645 with it).
//: The shield is the list's own `::after`, one window tall and stuck to what shows, so the wheel still turns
//: the page behind it and what hovers the page itself stays. `pointer-events: none` on the list says the same thing and
//: costs three times what it saves: it is inherited, so every element in the list is styled again, twice a gesture.
(() => {
  const PAGES = ":scope > .card"; //: the page a surface scrolls (Notes, its Questions and Goals, each Library view)
  const REST_MS = 120; //: after the last notch or scroll event, the row under the pointer is hovered again
  const WHEEL_MS = 500; //: a scroll this soon after a notch was heard is the wheel's
  const quiet = { capture: true, passive: true };
  const shield = { host: null, timer: 0, turn: 0, wheeled: -Infinity, pressed: null };

  function drop() {
    clearTimeout(shield.timer);
    shield.host?.removeAttribute("data-wheel-shield");
    shield.host = null;
  }

  function rest() {
    clearTimeout(shield.timer);
    const turn = ++shield.turn;
    //: And a frame past the timer: where a frame takes longer than the rest, its own scroll event is heard first.
    shield.timer = setTimeout(() => afterFrames(() => turn === shield.turn && drop(), 1), REST_MS);
  }

  document.addEventListener("wheel", (event) => {
    if (event.ctrlKey || event.buttons) return;
    shield.wheeled = performance.now(); //: heard, not turned: on a busy page the two are a frame or more apart
    if (shield.host) rest();
  }, { capture: true, passive: true });

  document.addEventListener("scroll", (event) => {
    if (!shield.host) {
      if (performance.now() - shield.wheeled > WHEEL_MS) return;
      if (event.target.nodeType !== 1) return;
      //: Only a list taller than two windows: under a short one its box would add empty room to scroll into.
      const host = [...event.target.querySelectorAll(PAGES)].find((page) => page.offsetHeight > innerHeight * 2);
      if (!host) return;
      host.dataset.wheelShield = "";
      shield.host = host;
    }
    rest();
  }, quiet);

  //: A press before the shield is down is meant for what is seen there: the press ends the shield, and its click goes on.
  document.addEventListener("pointerdown", (event) => {
    shield.pressed = shield.host && event.target === shield.host ? shield.host : null;
    if (shield.host) drop();
  }, true);
  document.addEventListener("click", (event) => {
    const host = shield.pressed;
    shield.pressed = null;
    if (!host || !event.isTrusted || !event.target.contains(host) && !host.contains(event.target)) return;
    const meant = document.elementFromPoint(event.clientX, event.clientY);
    if (!meant || meant === event.target || !host.contains(meant)) return;
    event.stopPropagation();
    meant.closest("button, a, input, select, textarea, [tabindex]")?.focus({ preventScroll: true });
    meant.click();
  }, true);
})();
