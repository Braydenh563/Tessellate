// The arrows of a `.scroll-row` (INBOX 1578, DESIGN.md's recipe index), lazy: only a
// chip row that overflows needs them, and `syncEdgeFade` (shell-reminders.js)
// fetches this file for the first one (`ensureModule("scrollRow")`) and calls
// `scrollRowArrows` from then on.

//: The arrows of a `.scroll-row` (INBOX 1578): one at each end with more behind
//: it, siblings of the row placed over its faded ends, out of the tab order.
(() => {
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
          bar.scrollBy({ left: side * bar.clientWidth * 0.8, behavior: reducedMotionWanted() ? "auto" : "smooth" });
        });
        return button;
      };
      start = arrow(-1);
      bar.after(start, arrow(1));
      at = null;
    }
    const end = start.nextElementSibling;
    const [top, left, width] = at || [bar.offsetTop + bar.clientHeight / 2, bar.offsetLeft, bar.offsetWidth];
    start.hidden = !bar.classList.contains("fade-start");
    end.hidden = !bar.classList.contains("fade-end");
    start.style.top = end.style.top = `${top}px`;
    start.style.left = `${left}px`;
    end.style.left = `${left + width}px`;
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { scrollRowArrows });
})();
