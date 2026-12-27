// navigation-late.js: functions of navigation.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

(() => {
  //: A palette command's name in the ledger: its words, without an icon marker.
  function usageFeatureName(label) {
    const words = String(label || "").replace(/(^|\s)ph:[\w-]+/g, " ").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
    return words ? `cmd:${words.slice(0, 55)}` : "";
  }

  //: **Nor rest on a small control** (L-general-3234: it hid a note card's More actions in 9 of 10 places). Once the scroll
  //: stops it rises until clear. A row as wide as the page is not counted: every place there is on one.
  //: **Once, after the scroll, in few hit tests** (L-general-6366: one is 6 ms at 4x on a 2,000-note Notes page; the 160 ms rest
  //: and a 12 px climb ran 94 of them, 612 ms, in fifteen wheel notches). A control found is cleared in one step, by its box.
  let scrollTopRest = 0;
  function liftScrollTop() {
    clearTimeout(scrollTopRest);
    scrollTopRest = setTimeout(() => restScrollTop(document.getElementById("scroll-top")), 400);
  }

  function restScrollTop(button) {
    //: In a document's foot line it covers nothing, so it has nowhere to rise from.
    if (button.parentElement?.id === "doc-statusbar") return (button.style.translate = "");
    if (!button.matches(".visible:not(:hover, :focus)")) return;
    const at = [4, 22, 40];
    //: It lets the pointer through while it looks: `elementsFromPoint` read all twelve layers under it (40 ms at 4x, now 20).
    button.style.pointerEvents = "none";
    const left = button.offsetLeft;
    const top = button.offsetTop;
    const bottom = top + button.offsetHeight;
    //: The lift that clears the first small control under the button standing `up` above its place; 0 where there is none.
    const clear = (up) => {
      for (const y of at) {
        for (const x of at) {
          const control = document.elementFromPoint(left + x, top + y - up)?.closest("a, button, input, select, textarea, summary, [role=button]");
          if (control?.offsetWidth < 160) return Math.max(up + 12, Math.ceil((bottom - control.getBoundingClientRect().top) / 12) * 12);
        }
      }
      return 0;
    };
    let up = 0;
    for (let next = clear(0); next && up <= 120; next = clear(up)) up = next;
    button.style.pointerEvents = "";
    button.style.translate = up && up <= 120 ? `0 -${up}px` : "";
  }

  //: **The back-to-top button must never sit on top of a Save button.**
  //: Reported with a screenshot of the capture form: the floating button
  //: landed over the one irreversible action on the screen, so the control you
  //: reached for was not the one you got.
  //:
  //: This is a geometric test rather than a bigger `bottom` offset, and that is
  //: deliberate. The button is `position: fixed` at the bottom-right of the
  //: viewport while a form's footer can be at any scroll position and any
  //: width, so "raise it by 3rem" is a value that happens to work at the width
  //: it was measured at and silently stops working at the next one. Asking, on
  //: every scroll and resize, whether the two boxes actually intersect is the
  //: only version of this that is a guarantee.
  //:
  //: Touching counts as covering: the clearance below is the same step the rest
  //: of the app puts between two adjacent controls, because the point is that
  //: the floating button and the form's Save must never read as one cluster.
  //:
  //: Only *primary* buttons count. A form footer also holds ghost buttons
  //: (Discard, Undo, Extract notes), and hiding the back-to-top control every
  //: time one of those drifted underneath would make it flicker in and out on
  //: pages that have no problem at all.
  //: **Scopes first, then their buttons, and only the scopes on screen.** This
  //: runs on every scroll frame while the button shows, and it used to be one
  //: descendant selector over the whole document: every button in the app was
  //: matched against six scopes, including the hundreds inside the Settings
  //: dialog, which is in the DOM and hidden nearly all the time. Traced over a
  //: 30-step wheel scroll at 1184x760: this callback was 185ms on the Library
  //: and 203ms on Notes, the largest script cost of the scroll. A scope that is
  //: not rendered (`getClientRects()` is empty) is skipped before any of its
  //: buttons are looked at. And the scopes are found by id and by live
  //: class collections, never by a selector: a `querySelectorAll` of the six
  //: scopes alone measured 1.5ms a call over the app's 10,700 elements, where
  //: the collections below are kept up to date by the engine and cost nothing
  //: to walk (15 elements).
  const FORM_PRIMARY_SCOPE_IDS = ["capture", "writing-room", "ask"];
  const FORM_PRIMARY_SCOPE_CLASSES = ["doc-ai-card", "extract-card", "modal-card", "note-edit-foot"].map((name) =>
    document.getElementsByClassName(name)
  );
  const FORM_PRIMARY_BUTTON = "button:not(.ghost):not(.icon-only):not(.linklike)";

  function formPrimaryButtons() {
    const out = [];
    const take = (scope) => {
      //: Seen, not only boxed: closed, the Settings window is `visibility: hidden`, and its 400 buttons kept the arrow away.
      if (scope?.checkVisibility({ visibilityProperty: true })) out.push(...scope.querySelectorAll(FORM_PRIMARY_BUTTON));
    };
    for (const id of FORM_PRIMARY_SCOPE_IDS) take($(id));
    for (const list of FORM_PRIMARY_SCOPE_CLASSES) for (const scope of list) take(scope);
    return out;
  }

  //: The buttons are looked for four times a second of scrolling, and their boxes read on every frame: a list that builds rows
  //: as it scrolls empties the class collections above, and each frame walked the whole page for them again (a fifth of the
  //: script time of a scroll over 3,000 notes). One more look follows the last, so a form opened meanwhile is seen.
  const FORM_PRIMARY_LOOK_MS = 250;
  const formPrimaryLook = { at: -Infinity, buttons: [], again: 0 };

  function formPrimariesNow() {
    const look = formPrimaryLook;
    if (performance.now() - look.at >= FORM_PRIMARY_LOOK_MS) {
      look.buttons = formPrimaryButtons();
      look.at = performance.now();
    } else if (!look.again) {
      look.again = setTimeout(() => { look.again = 0; scrollTopUpdate?.(); }, FORM_PRIMARY_LOOK_MS);
    }
    return look.buttons;
  }

  function coversAFormPrimary(button) {
    const f = button.getBoundingClientRect();
    if (!f.width || !f.height) return false;
    const pad = spacingPx("--space-3", 8);
    for (const el of formPrimariesNow()) {
      const s = el.getBoundingClientRect();
      if (!s.width || !s.height) continue;
      //: Off-screen footers cannot be covered, and skipping them keeps this to
      //: a handful of rect reads per scroll event.
      if (s.bottom < 0 || s.top > innerHeight) continue;
      if (f.right >= s.left - pad && f.left <= s.right + pad && f.bottom >= s.top - pad && f.top <= s.bottom + pad) return true;
    }
    return false;
  }

  Object.assign(window, { coversAFormPrimary, liftScrollTop, usageFeatureName });
})();
