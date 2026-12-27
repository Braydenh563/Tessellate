// The arrows of a `.scroll-row` (INBOX 1578, DESIGN.md's recipe index), lazy: only a
// chip row that overflows needs them, and `syncEdgeFade` (shell-reminders.js)
// fetches this file for the first one (`ensureModule("scrollRow")`) and calls
// `scrollRowArrows` from then on.

//: The arrows of a `.scroll-row` (INBOX 1578): one at each end with more behind
//: it, siblings of the row placed over its faded ends, out of the tab order.
(() => {
  //: Where one press of an arrow takes the row: the first item cut at that end becomes the first (or last) whole one, clear of
  //: the fade (`scroll-padding`), so no press lands on half a word. An item wider than the row moves by most of a row.
  function pageAt(bar, side) {
    const from = bar.getBoundingClientRect().left + bar.clientLeft - bar.scrollLeft;
    const room = bar.clientWidth;
    const pad = parseFloat(getComputedStyle(bar).scrollPaddingInlineStart) || 0;
    const items = [...bar.children].map((item) => item.getBoundingClientRect()).filter((r) => r.width).map((r) => [r.left - from, r.right - from]);
    const cut = side === 1
      ? items.find(([, end]) => end > bar.scrollLeft + room + 1)
      : items.findLast(([start]) => start < bar.scrollLeft - 1);
    const left = cut && (side === 1 ? cut[0] - pad : cut[1] + pad - room);
    return cut && (left - bar.scrollLeft) * side > 1 ? left : bar.scrollLeft + side * room * 0.8;
  }

  //: `at` is where the row sits, from the read phase (`edgeFadeRead`): read here, after another row's write, it
  //: laid the arriving page out once a row (47ms a Settings press at 4x). Absent for a row just given its arrows.
  function scrollRowArrows(bar, overflows, at) {
    let start = bar.nextElementSibling;
    if (!start?.classList.contains("scroll-row-arrow")) {
      if (!overflows) return;
      const host = bar.parentElement;
      if (getComputedStyle(host).position === "static") host.classList.add("scroll-row-host");
      const arrow = (side) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "scroll-row-arrow icon-only ghost small";
        button.dataset.side = side === 1 ? "end" : "start";
        button.tabIndex = -1;
        button.setAttribute("aria-hidden", "true");
        button.setAttribute("aria-label", side === 1 ? "Scroll right" : "Scroll left");
        button.append(Object.assign(document.createElement("i"), { className: `ph ph-caret-${side === 1 ? "right" : "left"}` }));
        button.addEventListener("click", () => {
          bar.scrollTo({ left: pageAt(bar, side), behavior: reducedMotionWanted() ? "auto" : "smooth" });
        });
        return button;
      };
      start = arrow(-1);
      bar.after(start, arrow(1));
      at = null;
    }
    const end = start.nextElementSibling;
    const [top, left, width, content] = at || [bar.offsetTop + bar.clientHeight / 2, bar.offsetLeft, bar.offsetWidth, bar.scrollWidth];
    start.hidden = !bar.classList.contains("fade-start");
    end.hidden = !bar.classList.contains("fade-end");
    if (bar.classList.contains("scroll-rail")) rail(bar, start, end, content - width > 1);
    start.style.top = end.style.top = `${top}px`;
    start.style.left = `${left}px`;
    end.style.left = `${left + width}px`;
  }

  //: **A row of tabs keeps the arrows' room to itself** (`.scroll-rail`, the owner, 2026-12-27: "a lot of issues with spacing and
  //: centring in the quick nav menu bars"): while its tabs do not fit, both ends are set aside (`.railed`, popup-anatomy-lazy.css),
  //: so an arrow never stands over a tab, and the arrow with nothing behind it goes dim in place, so no tab moves as the row scrolls.
  //: Judged on the box with its ends, which the room does not change, so it cannot flicker at the edge. A frame on: it resizes the row its observer watches.
  function rail(bar, start, end, over) {
    if (bar.classList.contains("railed") !== over) resizeNextFrame({ write: () => bar.classList.toggle("railed", over) });
    start.disabled = start.hidden;
    end.disabled = end.hidden;
    start.hidden = end.hidden = !over;
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { scrollRowArrows });
})();
