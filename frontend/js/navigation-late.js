// navigation-late.js: functions of navigation.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: A palette command's name in the ledger: its words, without an icon marker.
function usageFeatureName(label) {
  const words = String(label || "").replace(/(^|\s)ph:[\w-]+/g, " ").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  return words ? `cmd:${words.slice(0, 55)}` : "";
}

//: **Nor rest on a small control** (L-general-3234: it hid a note card's More actions in 9 of 10 places). Once the scroll
//: stops it rises until clear. A row as wide as the page is not counted: every place there is on one.
let scrollTopRest = 0;
function liftScrollTop() {
  clearTimeout(scrollTopRest);
  scrollTopRest = setTimeout(restScrollTop, 160, document.querySelector(".scroll-top"));
}

function restScrollTop(button) {
  //: In a document's foot line it covers nothing, so it has nowhere to rise from.
  if (button.parentElement?.id === "doc-statusbar") return (button.style.translate = "");
  if (!button.matches(".visible:not(:hover, :focus)")) return;
  const at = [4, 22, 40];
  //: It lets the pointer through while it looks: `elementsFromPoint` read all twelve layers under it (40 ms at 4x, now 20).
  button.style.pointerEvents = "none";
  const covers = (up) => at.some((x) => at.some((y) => {
    const under = document.elementFromPoint(button.offsetLeft + x, button.offsetTop + y - up);
    return under?.closest("a, button, input, select, textarea, summary, [role=button]")?.offsetWidth < 160;
  }));
  let up = 0;
  while (up <= 120 && covers(up)) up += 12;
  button.style.pointerEvents = "";
  button.style.translate = up && up <= 120 ? `0 -${up}px` : "";
}
