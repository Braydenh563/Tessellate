// side-pane.js: the page of the chosen row beside its list, in a wide window (DESIGN.md, "A wide list of things to look
// into"). Files, Bookmarks and Contacts each say what a row's page is (`draw`); which row is shown, keeping it while it is
// still listed, taking the first when it is not, and drawing it again only when it changed are here, once.
// Lazy, in the bundle of each page that has a pane. One export.

(() => {
  /** `after`: what the pane stands beside. `rows`: where the rows are. `wide`: the window it is for. `refOf(item)` names an
      item, `rowOf(ref)` finds its row, `refAt(node)` the one a node is in, `sig(item)` says everything the page shows of it, `draw(item)` gives its nodes.
      `hold()`: true while the pane has words nobody saved, so nothing replaces it. */
  function sidePane({ after, rows, id, label, wide, refOf, rowOf, refAt, sig, draw, hold = () => false }) {
    //: The blend's Library has its list of places beside this too, so the pair needs a wider window.
    const media = matchMedia(document.documentElement.dataset.design === "blend" ? "(min-width: 1100px)" : wide);
    const root = document.createElement("aside");
    root.className = "file-pane hidden";
    root.id = id;
    root.setAttribute("aria-label", label);
    root.setAttribute("data-holds-notebook", "");
    after.after(root);
    let shown = "";
    let items = [];
    let on = false;

    function mark(ref) {
      for (const row of rows.querySelectorAll(".is-shown")) {
        row.classList.remove("is-shown");
        row.removeAttribute("aria-current");
      }
      const row = rowOf(ref);
      row?.classList.add("is-shown");
      row?.setAttribute("aria-current", "true");
    }

    //: Drawn again under the keyboard, the focus goes to the same button of the new drawing.
    const nameOf = (el) => el.id || el.title || el.textContent;

    /** Shows `item`; `again` draws it even when nothing it shows changed, and may be the drawer to use. */
    function show(item, again = false) {
      const ref = refOf(item);
      if (hold()) return false;
      mark(ref);
      const now = JSON.stringify([ref, sig(item)]);
      if (now === shown && !again && root.childElementCount) return true; // the lock empties it
      const moved = root.dataset.shows && root.dataset.shows !== ref; // the first one has nothing to scroll back from
      shown = now;
      const had = root.contains(document.activeElement) ? nameOf(document.activeElement) : "";
      root.replaceChildren(...(typeof again === "function" ? again : draw)(item));
      if (had) [...root.querySelectorAll("a, button, input")].find((el) => nameOf(el) === had)?.focus({ preventScroll: true });
      root.dataset.shows = ref;
      if (moved) root.scrollTop = 0;
      return true;
    }

    /** The list was drawn: the pane keeps its row while that is still listed, else takes the first. */
    function drawn(list, wanted = true) {
      items = list;
      on = wanted;
      const visible = media.matches && on && items.length > 0;
      root.classList.toggle("hidden", !visible);
      if (!visible) return;
      queueMicrotask(() => {
        if (hold()) return mark(root.dataset.shows);
        const item = items.find((one) => refOf(one) === root.dataset.shows) || items[0];
        if (item) show(item);
      });
    }

    //: **The arrows choose, Tab passes.** The page followed any focus, so Tab from the fifth row went through a hundred and ten
    //: controls and reached the last row's page. A row the arrows or a press reach is shown; Tab leaves the page as it is.
    //: The right arrow goes into the page, the left one back to the row it came from.
    let tabbing = false;
    let from = null;
    document.addEventListener("keydown", (event) => (tabbing = event.key === "Tab"), true);
    document.addEventListener("pointerdown", () => (tabbing = false), true);
    const itemAt = (node) => !root.classList.contains("hidden") && items.find((one) => refOf(one) === refAt(node));
    const free = (event) => !event.defaultPrevented && !event.altKey && !event.ctrlKey && !event.metaKey && !event.target.closest("input, textarea, select, [role=menu]");
    rows.addEventListener("focusin", (event) => {
      const item = !tabbing && itemAt(event.target);
      if (item) show(item);
    });
    rows.addEventListener("keydown", (event) => {
      const item = event.key === "ArrowRight" && free(event) && itemAt(event.target);
      if (!item || !show(item)) return;
      event.preventDefault();
      from = event.target;
      (root.querySelector(".file-pane-acts button") || root.querySelector("a, button"))?.focus();
    });
    root.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowLeft" || !free(event) || hold()) return;
      event.preventDefault();
      const row = rowOf(root.dataset.shows);
      (row?.contains(from) ? from : row?.querySelector("a, button"))?.focus();
    });

    media.addEventListener("change", () => drawn(items, on));
    return { root, show, drawn, find: (ref) => items.find((one) => refOf(one) === ref), isOpen: () => !root.classList.contains("hidden") };
  }

  //: One line of a page: a button, a part under its own heading, a sentence.
  sidePane.act = (label, title, run) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    setLabel(button, label);
    button.title = title;
    button.addEventListener("click", run);
    return button;
  };
  sidePane.part = (name, ...children) => {
    const section = document.createElement("section");
    const head = document.createElement("h4");
    head.textContent = name;
    section.append(head, ...children);
    return section;
  };
  sidePane.line = (text, className = "muted") => Object.assign(document.createElement("p"), { className, textContent: text });

  window.sidePane = sidePane;
})();
