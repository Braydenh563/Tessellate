// navigation-late.js: functions of navigation.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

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
  scrollTopRest = setTimeout(restScrollTop, 400, document.querySelector(".scroll-top"));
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
