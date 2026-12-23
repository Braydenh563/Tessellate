// toast-place.js: a toast never covers the focused field, Chat's composer or the last answer's buttons, a note's
// Save row, a phone's formatting bar or a surface's title
// (L-ui-modernisation-2866). Lazy: `toastLift` (status.js) fetches it with the first toast and asks on every
// toast, tab change and Notes section. `toastYield` still fades a toast when there is no free space at all.
(() => {
  const GAP = 8;
  const TABS = ["chat", "notes", "documents"];
  const over = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

  //: Where the toast's top goes: the free place nearest its own, above or below what it covered.
  //: Rects are [left, top, right, bottom]; null leaves it where the page put it.
  function top([left, y, right, bottom], keep, [min, max], gap = GAP) {
    const height = bottom - y;
    const free = (at) => !keep.some((r) => over([left, at, right, at + height], r));
    if (free(y)) return null;
    const near = keep.flatMap((r) => [r[3] + gap, r[1] - gap - height]).filter((at) => at >= min && at + height <= max && free(at));
    return near.length ? Math.round(near.reduce((a, b) => (Math.abs(b - y) < Math.abs(a - y) ? b : a))) : null;
  }

  const rect = (el) => {
    const r = el?.getClientRects().length ? el.getBoundingClientRect() : null;
    return r && r.width && r.height ? [r.left, r.top, r.right, r.bottom] : null;
  };

  //: The field being typed in. An editor is most of the page, so there it is the caret's line.
  function focused() {
    const el = document.activeElement;
    if (el?.isContentEditable) {
      const caret = getSelection().rangeCount ? getSelection().getRangeAt(0).getBoundingClientRect() : null;
      if (caret?.height) return [0, caret.top, innerWidth, caret.bottom];
    }
    if (!el?.matches("textarea, select, [contenteditable=true], input:not([type=checkbox], [type=radio], [type=range])")) return null;
    const r = rect(el);
    return r && r[3] - r[1] < innerHeight / 2 ? r : null;
  }

  //: An open note editor's Cancel and Save row, all of them where two are open.
  const editRows = () => [...document.querySelectorAll(".note-edit-foot")].map(rect);

  function place() {
    const box = document.getElementById("toast-box");
    if (!box) return;
    if (box.dataset.placed) {
      delete box.dataset.placed;
      box.style.removeProperty("top");
      if (box.style.bottom === "auto") box.style.removeProperty("bottom");
    }
    //: A dialog, a sheet and the tour have their own rules (`toastYield`, `.is-above`).
    const modal = document.documentElement.classList.contains("modal-open") || document.querySelector("dialog:modal, [data-sheet][role=dialog]");
    if (!modal && TABS.includes(document.body.dataset.tab)) {
      const cards = [...box.children].map(rect).filter(Boolean);
      if (cards.length) {
        const card = [0, 1, 2, 3].map((i) => (i < 2 ? Math.min : Math.max)(...cards.map((r) => r[i])));
        const page = document.querySelector(".tab-page:not(.hidden)");
        //: The named title first: a page's screen-reader heading is an h2 too, 1px square.
        const title = page?.querySelector("#chat-title, #doc-title") || [...(page?.querySelectorAll("h2") || [])].find((h) => h.offsetWidth > 1);
        const keep = [focused(), rect(title), rect(document.querySelector("#tab-chat .chat-dock")), rect([...document.querySelectorAll("#chat-messages .msg-actions")].pop()), rect(document.querySelector("#capture .capture-commit-row")), rect(document.getElementById("doc-phone-bar")), ...editRows()].filter(Boolean);
        const foot = [...document.querySelectorAll("#status-bar, #bottom-tabs")].map(rect).filter(Boolean);
        const head = rect(document.querySelector("header"));
        const at = top(card, keep, [head ? head[3] : 0, Math.min(innerHeight, ...foot.map((r) => r[1]))]);
        if (at !== null) {
          box.dataset.placed = "1";
          box.style.top = `${at - (card[1] - box.getBoundingClientRect().top)}px`;
          box.style.bottom = "auto";
        }
      }
    }
    window.toastYield?.();
  }

  //: Two frames on: the arriving card, or the page that just showed, is laid out.
  let due = false;
  function soon() {
    if (due) return;
    due = true;
    afterFrames(() => {
      due = false;
      place();
    });
  }

  //: Focus on the toast's own button leaves it where it is.
  document.addEventListener("focusin", (event) => {
    const box = document.getElementById("toast-box");
    if (box?.childElementCount && !box.contains(event.target)) soon();
  });
  //: And focus that goes nowhere: a menu closing under its own Move to bin fires no focusin, and the toast that had
  //: stepped aside for the row stayed unseen, its Undo out of reach (blind test 2026-12-23, 390).
  document.addEventListener("focusout", (event) => {
    if (!event.relatedTarget && document.getElementById("toast-box")?.childElementCount) soon();
  });
  addEventListener("resize", () => document.getElementById("toast-box")?.childElementCount && soon());
  window.toastPlace = Object.assign(soon, { top });
})();
