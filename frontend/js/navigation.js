// navigation.js: long-press, list conventions, tabs, back and forward,
// sub-tabs, back to top, overlay scroll lock. Moved out of app.js on 2026-09-26
// as one contiguous range (INBOX 426 cc,
// docs/roadmap/agent-remaining/appjs-split.md). A classic script sharing
// app.js's globals, loaded in app.js's old order; nothing in an earlier file
// calls into it while the page loads (scratchpad/appjs-map.js --check).

//: Touch has no right-click, so a hold stands in, at the same 500ms the
//: whiteboard's own link gesture uses (`wbWireMapEdgeGestures`) so the app
//: answers a long press at one speed. Cancelled by a move, because a hold
//: that turns into a scroll is a scroll.
// --- a long-press is a right-click on a phone (UI Phase 11 item 9) ------------
// A finger has no second button. Every right-click menu in the app gets the
// same menu on a 500ms hold that neither moves nor lifts; `target` is the
// element the hold is on, or `document` with a `selector` for holds that
// land on elements built later (a link inside a rendered note). The handler
// receives the pointer event of the press and the point to open at. Touch
// only: a mouse held down is a drag waiting to happen, and it has the
// button. `tests/test_ui_recipes.py` holds every contextmenu listener in
// app.js and documents.js to a wireLongPress twin.
const LONG_PRESS_MS = 500;
//: A finger jitters: only a move past this many pixels cancels a hold.
const LONG_PRESS_CANCELS = ["pointerup", "pointercancel", "pointermove"];

function wireLongPress(target, handler, { selector = null } = {}) {
  if (!target) return;
  target.addEventListener(
    "pointerdown",
    (event) => {
      if (event.pointerType !== "touch") return;
      const hit = selector
        ? event.target instanceof Element && event.target.closest(selector)
        : target;
      if (!hit) return;
      const { clientX, clientY } = event;
      const cancel = (move) => {
        if (move?.type === "pointermove" && Math.hypot(move.clientX - clientX, move.clientY - clientY) <= 8) return;
        clearTimeout(timer);
        for (const name of LONG_PRESS_CANCELS) {
          document.removeEventListener(name, cancel, true);
        }
      };
      const timer = setTimeout(() => {
        cancel();
        //: A card the hold has lifted (obj-drag.js) and moved is a drag; one held still is this menu.
        if (typeof objDragLifted === "function" && objDragLifted() === "moved") return;
        //: **The lift-off is swallowed.** A hold ends like every other touch,
        //: with a click, and the element under it is the element the hold was
        //: about: measured on the graph at 390, holding a node opened its menu
        //: and lifting the finger opened that node's panel underneath it, so
        //: the gesture did two things and the second one took the focus the
        //: menu had just been given (the menu was still showing, and Escape
        //: closed the panel instead of it). Captured, so it never reaches the
        //: surface, and `once` so only that one click is taken; the timer is
        //: the belt for a press that ends in a `pointercancel` and therefore
        //: sends no click at all, which would otherwise leave the swallow
        //: waiting for the *next* tap, on a menu row.
        //: All three of the mouse events a tap synthesises, not the click
        //: alone: Chromium sends `mousedown`, `mouseup` and `click` when the
        //: finger lifts, and it is the first of them that moves the focus.
        //: Measured on the graph: with only the click taken, the menu opened
        //: with its first row focused and the lift then put the focus on
        //: `#graph-box`, so Escape reached the map instead of the menu and
        //: the menu stayed open. `preventDefault` on the `mousedown` is what
        //: leaves the focus where the hold put it.
        const swallowed = ["mousedown", "mouseup", "click"];
        const done = () => {
          for (const type of swallowed) document.removeEventListener(type, swallow, true);
        };
        const swallow = (lift) => {
          lift.preventDefault();
          lift.stopPropagation();
          if (lift.type === "click") done();
        };
        //: Before the swallow (it takes `opener.click()`), after a tick (a lifted card, obj-drag.js, swallows the next click first).
        setTimeout(() => {
          handler(event, { x: clientX, y: clientY, el: hit });
          for (const type of swallowed) document.addEventListener(type, swallow, true);
          setTimeout(done, 1200);
        }, 0);
      }, LONG_PRESS_MS);
      for (const name of LONG_PRESS_CANCELS) {
        document.addEventListener(name, cancel, { capture: true, passive: true });
      }
    },
    { passive: true }
  );
}

wireLongPress(
  document,
  (event, point) => {
    const found = linkAtEvent(event);
    if (found) openMenuAtPoint(found.items, "Link actions", point.x, point.y);
  },
  { selector: "a[href], .wiki-link" }
);

// --- the conventions a list is expected to keep (pass2.md, micro-conventions)
//
// Measured in the running app before any of this existed (1440, Quiet, a
// seeded notebook): a right-click on a Library card, a Documents row or a
// note opened the browser's own menu; the arrow keys did nothing on a
// Library card; Shift+click ticked one box, not the run between two; Ctrl+A
// with a selection open selected the page's text (1,876 characters) instead
// of the rows; Escape left the selection where it was. Every file manager,
// mail client and photo library does all five, so their absence reads as
// the app being unfinished rather than as a choice.
//
// One section, delegated from the document, for the same reason the link
// menu above is one listener: the lists are rebuilt on every render and a
// listener per row is a listener some render forgets.

//: The rows that carry their own ⋯. A right-click (or a hold, on a phone)
//: anywhere on one opens that same menu, so what the row can do is found the
//: way people look for it first.
const ROW_MENU_HOSTS = [
  //: First, so a right-click on a file inside a note card opens the file's
  //: menu rather than the note's (`closest` takes the nearest match).
  ".att-card",
  ".library-card",
  ".doc-list-item",
  ".bookmark-row",
  ".library-image-tile",
  "#entry-list > li[data-id]",
  "#conversation-list > li",
  "#web-results .web-result",
  //: A document's snippet rows (OPEN 244).
  ".doc-snippet-item",
  //: A row with its own ⋯ joins here (tests/test_row_menu_hosts_l103.py).
  "#reminder-groups li",
  ".task-row",
  ".skill-card",
  ".manage-cat-row",
  ".recording-row",
  "#category-list li[data-category]",
  ".model-card",
].join(", ");

function rowMenuAtEvent(event) {
  const target = event.target;
  if (!(target instanceof Element)) return null;
  //: Where the browser's menu is the right one, it stays: a field (spelling,
  //: paste), a link (the link menu above), a menu already open, and a
  //: selection somebody made to copy.
  if (target.closest("input, textarea, select, [contenteditable='true'], a[href], .wiki-link, .action-menu, [data-chip-menu]")) {
    return null;
  }
  if (String(window.getSelection?.() || "").trim()) return null;
  //: A picture inside a note is the picture menu's (Copy image, attachment-actions.js); a file card keeps its own.
  if (target.closest("#entry-list img") && !target.closest(".att-card")) return null;
  const host = target.closest(ROW_MENU_HOSTS);
  if (!host) return null;
  const opener = [...host.querySelectorAll('.menu-wrap > [aria-haspopup="menu"], .menu-wrap[data-row-menu] > button')].find(
    (button) => button.closest(ROW_MENU_HOSTS) === host
  );
  return opener ? { host, opener } : null;
}

//: At the pointer when the menu's items are known (every `kebabMenu`), and
//: from the row's own ⋯ otherwise (a note's menu builds its rows on first
//: open and carries flyouts, so it is opened the way its button opens it).
function openRowMenu(opener, x, y) {
  const wrap = opener.closest(".menu-wrap");
  if (wrap && wrap.rowMenu) openMenuAtPoint(wrap.rowMenu.items, wrap.rowMenu.ariaLabel, x, y);
  else opener.click();
}

document.addEventListener("contextmenu", (event) => {
  if (event.defaultPrevented) return;
  const found = rowMenuAtEvent(event);
  if (!found) return;
  event.preventDefault();
  openRowMenu(found.opener, event.clientX, event.clientY);
});

wireLongPress(
  document,
  (event, point) => {
    const found = rowMenuAtEvent(event);
    if (found) openRowMenu(found.opener, point.x, point.y);
  },
  { selector: ROW_MENU_HOSTS }
);

//: **F2 renames**, the desktop convention for "rename the thing I am on",
//: here because a double-click cannot: a single click on every one of these
//: rows opens it, so the first half of a double-click would already have
//: left the list. Runs the row's own Rename item, so there is one rename.
//: The key is the `renameRow` row of the shortcut table (settings-wiring.js).
//: The function itself lives on the table's `renameRow` row (settings-wiring.js),
//: not as a global name (the scope ratchet).

//: **Arrow keys between cards and rows, Home and End to the ends.** Chosen by
//: where the items are drawn rather than by their order in the DOM: the
//: Library's cards are dealt into columns (library.js), so the card beside
//: this one is in another column element, and a Rows list and a grid of
//: tiles are the same code. Only when the focus is on an item itself, so a
//: field or a button inside one keeps its own keys.
const ARROW_NAV_LISTS = [
  //: A card's one stop is its title (`cardOpener`, INBOX 433), so that is
  //: what the keys move between; the card is a box, not a control.
  ["#library-grid", ".library-card .card-open"],
  ["#library-boards-grid", ".library-card .card-open"],
  ["#library-docs-list", ".doc-list-item .card-open"],
  ["#library-images-grid", ".library-image-tile [role='button'][tabindex='0']"],
  ["#bookmark-list", ".bookmark-title"],
  //: The Web panel's results: the title is each row's one tab stop, and the
  //: field above hands the focus down with ArrowDown (app.js, `web-query`).
  ["#web-results", ".web-result-title"],
];

function arrowNavTarget(items, current, key) {
  if (key === "Home") return items[0];
  if (key === "End") return items[items.length - 1];
  const from = current.getBoundingClientRect();
  const cx = from.left + from.width / 2;
  const cy = from.top + from.height / 2;
  let best = null;
  let bestScore = Infinity;
  for (const item of items) {
    if (item === current) continue;
    const r = item.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const dx = x - cx;
    const dy = y - cy;
    //: In the direction pressed, past the current item's own edge, and
    //: nearest along that axis first, then across it.
    let along;
    let across;
    if (key === "ArrowRight") { if (r.left < from.right - 1) continue; along = dx; across = Math.abs(dy); }
    else if (key === "ArrowLeft") { if (r.right > from.left + 1) continue; along = -dx; across = Math.abs(dy); }
    else if (key === "ArrowDown") { if (r.top < from.bottom - 1) continue; along = dy; across = Math.abs(dx); }
    else { if (r.bottom > from.top + 1) continue; along = -dy; across = Math.abs(dx); }
    const score = across * 2 + along;
    if (score < bestScore) { bestScore = score; best = item; }
  }
  return best;
}

document.addEventListener("keydown", (event) => {
  if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  const target = event.target;
  if (!(target instanceof Element)) return;
  for (const [listSel, itemSel] of ARROW_NAV_LISTS) {
    const list = target.closest(listSel);
    if (!list || !target.matches(itemSel)) continue;
    const items = [...list.querySelectorAll(itemSel)].filter((el) => el.offsetParent);
    const next = arrowNavTarget(items, target, event.key);
    event.preventDefault();
    if (next) {
      next.focus({ preventScroll: true });
      next.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    return;
  }
});

//: **Shift+click ticks the run.** The second tick of a Shift+click sets every
//: tick between it and the one ticked before it to its own state, through
//: each tick's own `change` handler, so every list's own set stays the one
//: place that owns its selection. Works on the tick and on a note card in
//: select mode alike, because both end in the tick's `change`.
const RANGE_TICKS = ".library-card-tick, .doc-list-tick, .library-tile-tick, #entry-list .select-check";
const RANGE_LISTS = "#library-grid, #library-boards-grid, #library-docs-list, #library-images-grid, #bookmark-list, #entry-list";
let rangeShiftHeld = false;
let rangeAnchor = null;
let rangeApplying = false;

document.addEventListener("click", (event) => { rangeShiftHeld = event.shiftKey; }, true);
//: A tick toggled from the keyboard is never a range, whatever the last
//: click held.
document.addEventListener("keydown", () => { rangeShiftHeld = false; }, true);

document.addEventListener("change", (event) => {
  const tick = event.target;
  if (rangeApplying || !(tick instanceof HTMLInputElement) || !tick.matches(RANGE_TICKS)) return;
  const list = tick.closest(RANGE_LISTS);
  if (!list) return;
  const anchor = rangeAnchor;
  rangeAnchor = tick;
  //: The Notes list is windowed (notes-list.js): the rows between two ticks
  //: may not be built, so its range runs over the rows' ids.
  if (list.id === "entry-list") {
    const from = anchor?.closest("li[data-id]")?.dataset.id;
    if (rangeShiftHeld && from) selectNoteRange(list, from, tick.closest("li[data-id]")?.dataset.id, tick.checked);
    return;
  }
  if (!rangeShiftHeld || !anchor || !anchor.isConnected || anchor.closest(RANGE_LISTS) !== list) return;
  //: In the order the rows are drawn, not the DOM's: the Library's columns
  //: put its cards in column order.
  const ticks = [...list.querySelectorAll(RANGE_TICKS)].filter((t) => t.closest(RANGE_LISTS) === list);
  const pos = (t) => {
    const r = t.getBoundingClientRect();
    return [Math.round(r.top), Math.round(r.left)];
  };
  ticks.sort((a, b) => {
    const [at, al] = pos(a);
    const [bt, bl] = pos(b);
    return Math.abs(at - bt) > 8 ? at - bt : al - bl;
  });
  const from = ticks.indexOf(anchor);
  const to = ticks.indexOf(tick);
  if (from === -1 || to === -1) return;
  rangeApplying = true;
  try {
    for (const other of ticks.slice(Math.min(from, to), Math.max(from, to) + 1)) {
      if (other === tick || other.checked === tick.checked) continue;
      other.checked = tick.checked;
      other.dispatchEvent(new Event("change", { bubbles: true }));
      other.closest("li")?.classList.toggle("is-selected", other.checked);
    }
  } finally {
    rangeApplying = false;
  }
});

//: **Escape, Ctrl+A and Delete while a selection is open.** The Library's
//: sub-tabs each show a select bar while anything is ticked; the Notes list
//: has its select mode. Each key presses the bar's own control (Done, Select
//: all, Delete), so the keyboard does exactly what the pointer does, the
//: same confirm or the same Undo included. Never from inside a field, where
//: all three keys already mean something.
function openSelectionScope() {
  const bar = [...document.querySelectorAll("#tab-library .selectbar:not(.hidden)")].find((b) => b.offsetParent);
  if (bar) {
    return {
      clear: () => bar.querySelector('[id$="-clear-selection"]')?.click(),
      selectAll: () => {
        const listId = bar.querySelector("[data-select-all-for]")?.dataset.selectAllFor;
        const list = listId ? $(listId) : bar.parentElement;
        const ticks = list ? [...list.querySelectorAll(RANGE_TICKS)] : [];
        if (ticks.some((t) => !t.checked)) bar.querySelector("[data-select-all-for]")?.click();
      },
      remove: () => bar.querySelector('[id$="-bulk-delete"]')?.click(),
    };
  }
  if (selectMode && $("tab-notes") && !$("tab-notes").classList.contains("hidden")) {
    return {
      clear: () => exitSelectMode(),
      selectAll: () => {
        const rows = libraryVisibleRows();
        if (rows.some((row) => !selectedIds.has(row.id))) toggleSelectAllRows(rows, renderEntries);
      },
      remove: () => batchDelete(),
    };
  }
  return null;
}

document.addEventListener("keydown", (event) => {
  if (event.defaultPrevented || event.altKey) return;
  const el = event.target;
  if (el instanceof Element && (el.closest("input:not([type='checkbox']), textarea, select, [contenteditable='true']") || el.closest(".modal-overlay:not(.hidden)"))) {
    return;
  }
  const mod = event.ctrlKey || event.metaKey;
  const isSelectAll = mod && !event.shiftKey && event.key.toLowerCase() === "a";
  const isEscape = event.key === "Escape" && !mod;
  const isDelete = (event.key === "Delete" || (event.key === "Backspace" && event.metaKey)) && !event.shiftKey;
  if (!isSelectAll && !isEscape && !isDelete) return;
  //: An open menu or popover owns Escape first.
  if (isEscape && document.querySelector(".action-menu:not(.hidden), details[open].dock-menu")) return;
  const scope = openSelectionScope();
  if (!scope) return;
  event.preventDefault();
  if (isSelectAll) scope.selectAll();
  else if (isEscape) scope.clear();
  else scope.remove();
});


//: A ```mermaid fence is drawn by the lazy `mermaid` module (mermaid-draw.js).
//: After a settle, and only if the block is still on the page: a streaming
//: reply renders again per chunk, and the blocks it throws away are not drawn.
//: A block the document editor already took (`data-mermaid-state`) is left.
function mermaidSoon(block) {
  setTimeout(() => {
    if (!block.isConnected || block.dataset.mermaidState) return;
    ensureModule("mermaid").then((ok) => {
      if (ok && block.isConnected) mermaidDrawBlock(block);
    });
  }, 400);
}

//: A line of only this app's links is a row of ghost buttons; true when it drew one (`renderMarkdown`).
function mdAppLinkRow(container, para) {
  const appLinks = para.length === 1 ? [...para[0].matchAll(/\[([^[\]\n]+)\]\((#\/[^)\s]+)\)/g)] : [];
  if (appLinks[0] && !para[0].replace(/\[[^[\]\n]*\]\(#[^()\n]*\)|[\s·]/g, "")) {
    const row = container.appendChild(document.createElement("div"));
    row.className = "row";
    row.style.flexWrap = "wrap";
    for (const [, label, address] of appLinks) {
      const button = row.appendChild(document.createElement("button"));
      button.className = "ghost small";
      button.textContent = label;
      button.onclick = () => { location.hash = address; };
    }
    return true;
  }
  return false;
}

function renderMarkdown(container, text, depth = 0, base = 0) {
  container.replaceChildren();
  text = stripBlockIds(text);
  let lines = unlatex(text).replace(/\r\n/g, "\n").split("\n");
  const footnotes = depth === 0 ? mdFootnotePrepare(lines) : null;
  //: A render of its own (a note card, a chat answer) indexes its own equation labels (a document indexes its whole text first, documents.js).
  if (depth === 0) window.docMathRender?.labels.page(text);
  if (footnotes) lines = footnotes.lines;
  //: The text before `unlatex` swapped its symbols, line for line (it never
  //: crosses a newline): a `$$` block is handed to the maths renderer as it
  //: was written, not with `\alpha` already turned into a letter.
  const rawLines = String(text ?? "").replace(/\r\n/g, "\n").split("\n");
  let i = 0;
  const lists = renderMarkdown.lists();
  const headingIds = new Set(); // so two "Notes" headings get distinct anchors

  //: **Which source line each rendered block came from**, written as `data-src-line` so the split document
  //: view can line its panes up (a scroll fraction is wrong wherever a picture, table or fence takes a
  //: different room in the two halves; the owner, 2026-09-20; `docScrollAnchors`, documents.js). Stamped
  //: here because this loop is the only thing that knows which lines made which element; a second parser
  //: beside it would disagree the first time either changed. A block is appended at eight points, some
  //: after `i` has moved on, so the line is remembered at the top of the iteration and what it appended is
  //: stamped at the top of the next. A list carries its own start line (`closeList` appends it later).
  let blockLine = 0;
  let listLine = 0;
  let stamped = 0;
  //: Each block runs the way its own first letter does, a list's bullets with it: an Arabic answer had them on the left.
  const stamp = (el, at) => {
    el.dataset.srcLine = String(at);
    if (/^(P|H\d|[UO]L|BLOCKQUOTE|TABLE)$/.test(el.tagName)) el.dir = "auto";
  };
  const stampNewBlocks = () => {
    while (stamped < container.childElementCount) {
      stamp(container.children[stamped], blockLine);
      stamped += 1;
    }
  };

  const closeList = () => {
    const list = lists.open[0]?.el;
    if (!list) return;
    stamp(list, listLine);
    container.appendChild(list);
    stamped = container.childElementCount;
    lists.open.length = 0;
  };

  while (i < lines.length) {
    stampNewBlocks();
    blockLine = base + i;
    const line = lines[i];

    // Fenced code block. Gets a header strip with the language (when the
    // fence names one) and a copy button: selecting a code block by hand is
    // the one thing every other chat interface saves you from, and getting
    // it slightly wrong, a stray line, a missing last character, is the
    // kind of mistake you only notice after pasting it somewhere.
    if (line.trim().startsWith("```")) {
      closeList();
      const language = line.trim().slice(3).trim().split(/\s+/)[0] || "";
      const code = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        code.push(lines[i]);
        i++;
      }
      i++; // skip the closing fence
      const text = code.join("\n");

      const block = document.createElement("div");
      block.className = "code-block";
      const bar = document.createElement("div");
      bar.className = "code-bar";
      const label = document.createElement("span");
      label.className = "code-lang";
      label.textContent = language || "code";
      const copy = document.createElement("button");
      copy.type = "button";
      copy.className = "ghost small code-copy";
      //: The app's own copy icon, not a typed `⧉`: see the note on the table
      //: bar's `button` helper above, and `tests/test_no_glyph_icons.py`.
      setLabel(copy, "ph:copy Copy");
      copy.title = "Copy this code block";
      copy.addEventListener("click", (event) =>
        copyToClipboard(text, event.currentTarget)
      );
      //: Save as a file too (INBOX 172: "export, copy, or save etc things
      //: such as tables, code blocks etc that the ai generates"): through
      //: the app's own save route, so it lands in the exports folder and in
      //: the bell like every other export.
      const save = document.createElement("button");
      save.type = "button";
      save.className = "ghost small code-copy";
      //: With its own icon, because the pair sit in one bar: an icon beside
      //: "Copy" and nothing beside "Save" reads as two different kinds of
      //: control. `ph:download-simple` is what the app already puts on a
      //: "Save this to your computer" (the image reader's, app.js ~6328).
      setLabel(save, "ph:download-simple Save");
      save.title = "Save to the exports folder";
      save.setAttribute("aria-description", "Save this code block to the exports folder");
      save.addEventListener("click", async () => !(await ensureModule("pictureFrame")) ? toast("The part that saves files could not be loaded.", true, { action: ["Try again", () => save.click()] })
        : saveFile(saveFile.picture.name(saveFile.picture.headingOver(block), language || "txt", "Code"), new Blob([text], { type: "text/plain" }))
      );
      //: Wrap or scroll (the owner, 2026-10-27), one icon beside Copy; the
      //: card's `data-wrap` is what the stylesheet reads.
      const wrap = wrapToggle("code", (on) => {
        block.dataset.wrap = on ? "on" : "off";
      });
      const wrapOn = wrap.remembered();
      wrap.paint(wrapOn);
      block.dataset.wrap = wrapOn ? "on" : "off";
      const actions = document.createElement("span");
      actions.className = "code-actions";
      actions.append(wrap.button, copy, save);
      bar.append(label, actions);

      const pre = document.createElement("pre");
      const codeEl = document.createElement("code");
      if (language) codeEl.dataset.lang = language;
      codeEl.textContent = text;
      pre.appendChild(codeEl);
      block.append(bar, pre);
      container.appendChild(block);
      if (language === "mermaid") mermaidSoon(block);
      else if (language === "chart") ensureModule("chartMaker").then((ok) => ok && drawAskChart.maker.swap(block, text));
      //: Coloured by the lazy `codeColour` module (code-colour.js) after the same settle.
      else if (language) setTimeout(() => block.isConnected && ensureModule("codeColour").then((ok) => ok && block.dispatchEvent(new Event("codecolour", { bubbles: true }))), 400);
      continue;
    }

    // GFM pipe table: a row of "| … |" immediately followed by a
    // "| --- | --- |" separator turns into a real <table>.
    if (
      line.includes("|") &&
      i + 1 < lines.length &&
      isTableSeparator(lines[i + 1])
    ) {
      closeList();
      const headers = splitTableRow(line);
      const aligns = splitTableRow(lines[i + 1]).map(columnAlign);
      const rawTable = [line, lines[i + 1]]; // as written, for "copy as markdown"
      i += 2; // consume header + separator
      const bodyRows = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim() !== "") {
        rawTable.push(lines[i]);
        bodyRows.push(splitTableRow(lines[i]));
        i++;
      }
      const table = document.createElement("table");
      table.className = "md-table";
      const thead = document.createElement("thead");
      const headTr = document.createElement("tr");
      headers.forEach((cell, c) => {
        const th = document.createElement("th");
        if (aligns[c]) th.style.textAlign = aligns[c];
        appendInline(th, cell.trim());
        headTr.appendChild(th);
      });
      thead.appendChild(headTr);
      table.appendChild(thead);
      const tbody = document.createElement("tbody");
      for (const row of bodyRows) {
        const tr = document.createElement("tr");
        for (let c = 0; c < headers.length; c++) {
          const td = document.createElement("td");
          if (aligns[c]) td.style.textAlign = aligns[c];
          appendInline(td, window.docTableParse?.cell(row[c], rawTable) || (row[c] || "").trim());
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      }
      table.appendChild(tbody);
      // Let wide tables scroll sideways instead of breaking the layout.
      const scroller = openNavHistoryMenu.tableScroller();
      scroller.appendChild(table);
      //: The block is the table's own element from the start (so its source line, a digest's
      //: class and every reader of `.md-table-block` find it at once); its bar with Copy,
      //: Markdown, CSV and Full view (`buildTableBlock`, table-block.js: lazy, for the boot gzip
      //: ratchet) is filled into it when that file is in, at once if it already is.
      const shell = document.createElement("div");
      shell.className = "code-block md-table-block";
      shell.appendChild(scroller);
      container.appendChild(shell);
      const barReady = window.buildTableBlock ? null : ensureModule("tableBlock");
      const addBar = () => buildTableBlock(scroller, headers, bodyRows, rawTable, shell);
      if (barReady) barReady.then((ok) => ok && addBar());
      else addBar();
      continue;
    }

    //: **Columns, side by side, in every view** (INBOX 421 b). This used to
    //: be the document editor's alone (`docRenderBody` splits them before
    //: this renderer runs), so the same text was two columns in a document
    //: and three lines of `:::` in a note or a chat answer. Each column is
    //: rendered by this function, one level deeper, so a column holds lists,
    //: callouts and code like the page around it.
    //: A `<details>` written as HTML comes the same way, as a toggle.
    const folds = mdColumnsElement.from(lines, i, depth, blockLine, (host, body, at) => renderMarkdown(host, body, depth + 1, blockLine + 1 + at));
    if (folds) {
      closeList();
      container.appendChild(folds.el);
      i = folds.end;
      continue;
    }

    //: `[TOC]`: a placeholder, filled once the whole text is rendered
    //: (`mdFillTocs`), because the headings it lists are below it.
    if (MD_TOC_LINE.test(line)) {
      closeList();
      container.appendChild(mdTocElement());
      i++;
      continue;
    }

    //: Display maths, `$$` to `$$`. Drawn by the document editor's own TeX to
    //: MathML renderer (`docMathRender`, documents.js) when it is loaded,
    //: which it always is under a document; elsewhere the source stands in a
    //: maths-set block rather than being mangled.
    const maths = mdMathBlockFrom(rawLines, i);
    if (maths) {
      closeList();
      container.appendChild(mdMathElement(maths.tex));
      i = maths.end;
      continue;
    }

    // Horizontal rule: ---, ***, or ___ on their own line. The three draw
    // differently here (a hairline, a three-dot section break, a strong
    // rule) and are one `<hr>` to every other reader.
    if (MD_PAGE_BREAK.test(line)) {
      closeList();
      container.appendChild(mdPageBreakElement());
      i++;
      continue;
    }
    const rule = mdDividerKind(line);
    if (rule) {
      closeList();
      container.appendChild(mdRuleElement(rule));
      i++;
      continue;
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (heading) {
      closeList();
      // Map #→h3 … ######→h6 (the app reserves h1/h2 for its own chrome).
      const level = Math.min(6, heading[1].length + 2);
      const el = document.createElement(`h${level}`);
      //: **The source level as a class and as `aria-level`, because the tag has
      //: lost it.** Three source levels (`####` to `######`) all land on `h6`,
      //: which the stylesheet does not catch (the browser's default is smaller
      //: than body text, and two levels were identical). `md-h1`..`md-h6` carry
      //: the typed level for the scale; `aria-level` carries the demoted one
      //: (3 to 8) so a screen reader's heading list keeps six levels (DX23).
      el.classList.add(`md-h${heading[1].length}`);
      el.setAttribute("aria-level", heading[1].length + 2);
      // An id makes the heading a real jump target, for the outline and for
      // any [](#anchor) link written into the text.
      el.id = mdHeadingId(heading[2], headingIds);
      appendInline(el, heading[2]);
      container.appendChild(el);
      i++;
      continue;
    }

    // Transclusion: a line that is only ![[name]] inlines that note's text.
    // **Notes only**: a document would need a fetch, and renderMarkdown runs
    // on every streamed chat chunk, so a document renders as a labelled link.
    const embedded = wikiLinks.embed(line);
    if (embedded !== undefined) {
      closeList();
      container.appendChild(mdEmbedElement(embedded, depth));
      i++;
      continue;
    }

    // Blockquote, and its dressed-up form the callout.
    //
    // `> [!warning] Watch out` on the first quoted line turns the whole quote
    // into a titled box. The syntax is GitHub/Obsidian's, chosen because it
    // degrades to an ordinary blockquote everywhere else, a note that leaves
    // this app stays readable, which a custom fence would not.
    if (/^\s*>\s?/.test(line)) {
      closeList();
      const quoted = [];
      while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
        quoted.push(lines[i].replace(/^\s*>\s?/, ""));
        i++;
      }

      const box = mdCalloutElement(quoted, depth, blockLine);
      if (box) {
        container.appendChild(box);
        continue;
      }

      //: `-- Name` as the quote's last line is its attribution: a figure
      //: with the words and a caption, which is how a pull quote is marked
      //: up, and still a quote with a signature line to any other reader.
      //: A plain quote is one run of words; one that holds a list draws it, or a checklist in it reads "- [ ] a - [ ] b" on one line.
      container.appendChild(mdQuoteElement(quoted, (host, body) => depth < MD_MAX_DEPTH && body.some((each) => mdList.item(each, false))
        ? renderMarkdown(host, body.join("\n"), depth + 1, blockLine) : appendInline(host, body.join(" "))));
      continue;
    }

    const entry = lists.item(line);
    if (entry) {
      if (!lists.joins(entry)) {
        closeList();
        listLine = blockLine;
      }
      const li = document.createElement("li");
      li.dataset.srcLine = blockLine;
      let itemText = entry.text;
      // GFM task list: "- [ ] item" / "- [x] done" → a real checkbox.
      const task = mdList.box(itemText);
      if (task) {
        li.className = "md-task";
        const box = document.createElement("input");
        box.type = "checkbox";
        box.disabled = true;
        box.checked = task[1].toLowerCase() === "x";
        li.appendChild(box);
        itemText = task[2];
      }
      appendInline(li, itemText);
      lists.listFor(entry).appendChild(li);
      i++;
      continue;
    }

    if (line.trim() === "") {
      // A blank line only ends a list if what follows isn't another item of
      // the same kind. Models write "1.\n\n2.\n\n3." far more often than
      // they write it tightly, and closing the <ol> on each gap restarted the
      // numbering at 1 every single time (user-reported).
      let next = i + 1;
      while (next < lines.length && lines[next].trim() === "") next++;
      if (!(next < lines.length && lists.joins(lists.item(lines[next])))) closeList();
      i++;
      continue;
    }

    if (lists.more(line)) {
      i++;
      continue;
    }

    // Plain paragraph: gather consecutive non-blank, non-special lines.
    closeList();
    const para = [line];
    i++;
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !lines[i].trim().startsWith("```") &&
      !lines[i].match(/^(#{1,6})\s+/) &&
      !lines[i].match(/^\s*>\s?/) &&
      !/^\s*([-*_])(\s*\1){2,}\s*$/.test(lines[i]) &&
      !mdColumnsFrom.opens(lines[i]) &&
      !MD_TOC_LINE.test(lines[i]) &&
      !MD_PAGE_BREAK.test(lines[i]) &&
      !mdMathBlockFrom(rawLines, i) &&
      !mdList.item(lines[i], false) &&
      !(lines[i].includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
    ) {
      para.push(lines[i]);
      i++;
    }
    //: A line of only this app's links is a row of ghost buttons.
    if (mdAppLinkRow(container, para)) continue;
    renderMarkdown.paragraph(container, para);
  }
  //: The last iteration's blocks, which no next iteration is coming to stamp,
  //: and then the list the document may have ended in the middle of.
  stampNewBlocks();
  closeList();
  if (footnotes) mdFootnotesFinish(container, footnotes.notes);
  if (depth === 0) mdFillTocs(container), drawMentions(container, text);
}

//: The lists open at a line, outermost first. An item two columns past the innermost goes in its own list under the item
//: above, one further left closes back to its own; a change of marker is a new list (CommonMark, the editor's rule).
renderMarkdown.lists = () => {
  const open = [];
  const wide = (s) => /^\s*/.exec(s)[0].replace(/\t/g, "    ").length;
  const under = (n) => open.findLast((l) => l.wide < n + 2) || open[0];
  const same = (l, e) => l.key === e.key && !e.fresh;
  return {
    open,
    item(line) {
      const at = under(wide(line));
      return mdList.item(line, at ? { key: at.key, count: at.el.childElementCount, indent: at.indent } : null);
    },
    joins: (e) => e && open[0] && (wide(e.indent) > open[0].wide + 1 || same(open[0], e)),
    listFor(entry) {
      const n = wide(entry.indent);
      const last = under(n);
      const [deeper] = open.splice(open.indexOf(last) + 1);
      // Less indented than the list under this item, and still under it: that list goes on.
      if (deeper && n > last.wide + 1 && same(deeper, entry)) {
        deeper.wide = n;
        open.push(deeper);
        return deeper.el;
      }
      if (last && n < last.wide + 2) {
        if (same(last, entry)) return last.el;
        open.pop();
      }
      const list = document.createElement(entry.key[0] === "u" ? "ul" : "ol");
      list.className = `md-${entry.key}`;
      // Start where the author started: "3. 4. 5." is not 1, 2, 3, and a list that resumes after a paragraph goes on.
      if (entry.number > 1) list.start = entry.number;
      open.at(-1)?.el.lastElementChild.append(list);
      open.push({ el: list, key: entry.key, indent: entry.indent, wide: n });
      return list;
    },
    //: An indented line right under an item is more of that item.
    more(line) {
      const li = open.findLast((l) => l.wide + 1 < wide(line))?.el.lastElementChild;
      if (!li) return false;
      if (!/^[UO]L$/.test(li.lastElementChild?.tagName)) li.append(document.createElement("br"));
      appendInline(li, line.trim());
      return true;
    },
  };
};

// --- tabs (Wave A) ----------------------------------------------------------------

// TABS drives which pages hide; the arrow-key order comes from the bar's own
// buttons, so this list's order is not load-bearing. "documents" sits last
// because it has no button of its own, it is reached from the Library.
const TABS = ["dashboard", "notes", "chat", "graph", "library", "timeline", "reminders", "documents"];

// The DOM-only half of switchTab: which panel is visible, which tab button
// is active. No network calls here, so this is safe to run before a token
// exists: see revealTab("dashboard")'s module-level call below, and why
// it's this instead of a full switchTab().
//: A tab's own reads run at its first show (at once when it was shown), after the press (L-general-516); on the function, not in the shared scope.
revealTab.firsts = new Map();
revealTab.onFirst = (name, run) => {
  const owed = revealTab.firsts.get(name);
  owed === true ? run() : revealTab.firsts.set(name, (owed || []).concat(run));
};

function revealTab(name) {
  revealTab.toTop?.(); //: navigation-scroll.js
  //: **The tab buttons first, before the pages flip** (the lag log: `BUTTON#tab-btn-reminders.onclick`
  //: 95ms, 83 of it forced layout). A button's `tabIndex` write while it holds focus (it was just
  //: clicked) makes the page settle style to ask whether it is still focusable; after the pages'
  //: `hidden` flips below, that settled the whole arriving page inside the click (473ms at 4x CPU).
  //: Done while only the buttons are dirty, it costs the buttons.
  // `documents` is a sub-view of Library, there is no `data-tab="documents"`
  // button in the tab bar, so the name that determines which button is active
  // must be "library" whenever we are showing the documents pane. Without
  // this, switchTab("documents") leaves every tab button deactivated, making
  // it look as though nothing is selected while the Documents page is visible.
  //
  // Briefly removed when Documents was promoted to a top-level tab, restored when that was reversed: the
  // real fix for "documents feel inaccessible" was their own section in the Library, not a catch-all view
  // called "Documents" that showed everything. Worth the note so nobody has to re-derive it.
  const activeTabName = name === "documents" ? "library" : name;
  const focused = document.activeElement?.closest?.("#tab-bar button") || null;
  for (const button of document.querySelectorAll("#tab-bar button")) {
    const active = button.dataset.tab === activeTabName;
    button.classList.toggle("active", active);
    // Real tab semantics (Wave L): one tab stop for the whole list
    // (roving tabindex), arrow keys move between tabs.
    button.setAttribute("aria-selected", active);
    if (button !== focused) button.tabIndex = active ? 0 : -1;
  }
  if (focused) revealTab.tabStop(focused);
  //: One attribute on body is what the stylesheets key page-level rules on
  //: (toast placement). They used `body:has(#tab-x:not(.hidden))`, which made
  //: the engine re-match that rule against every tab flip (lag-1029.md).
  document.body.dataset.tab = name;
  const owed = revealTab.firsts.get(name);
  revealTab.firsts.set(name, true);
  if (owed !== true && owed) setTimeout(() => owed.forEach((run) => run()), 0);
  for (const tab of TABS) {
    $(`tab-${tab}`).classList.toggle("hidden", tab !== name);
  }
  pageArrives.ahead.end(); //: after `hidden` went, or what was laid out would be dropped in between
  scheduleUndoBar();
  toastLift(true);
  if (name === "notes") window.initNotesSubtabHeightToken?.();
  if (name === "notes") ensureModule("askCompose");
  //: An empty `data-stale` is a draw the Notes press put after the paint (phone-shell.js): drawing
  //: it here too built 4,998 rows inside the press and again two frames on (L603, 210 and 63ms).
  if (name === "notes" && $("entry-list").dataset.stale) renderEntries();
  else if (name === "notes" && window.notesSidebarOwed) renderSidebar();
  //: The companion finds its perch on the tab it is now on (avatars.js).
  window.nameMarkBuddyTabChanged?.();
  // When the strip is narrow enough to scroll, the tab you just chose is the
  // one that must be legible, see revealActiveTab.
  revealActiveTab?.();
  // And on a phone three of the seven are not in the strip at all.
  syncPhoneMoreButton?.(activeTabName);
  prefs.set("activeTab", name); // reopen where you left off
  // A new tab starts at its own top, and the back-to-top button re-evaluates
  // (it stays off the graph). Each page keeps its own scroll position now, so
  // this is a deliberate reset rather than a side effect of one shared one.
  //: Only a page that scrolled since its last reset is reset (INBOX 1530 c):
  //: `scrollTo` after the class flips above forced the whole newly shown
  //: page's style and layout inside the click (15 to 25 ms of `openDoc`), a
  //: second layout in a frame `openDocument` dirties again. A page that never
  //: moved is already at its top, so it costs nothing.
  //: The page being left was put at its top on the way in here, while it was still laid out; this
  //: catches one whose last scroll event came after it had gone.
  revealTab.toTop?.();
  scrollTopUpdate?.();
  // Any autogrow box that was measured while hidden gets its real height now
  // that its page is on screen. See autoGrow() for why a hidden measurement is
  // refused rather than applied, and autoGrowVisible() for which boxes that is.
  //: At the frame, before it paints (INBOX 1530 c): its reads came straight
  //: after the class flips above and laid the new page out inside the click
  //: (14 to 47 ms of `openDoc`), which `openDocument` then dirtied again.
  requestAnimationFrame(() => autoGrowVisible());
}

// --- back / forward through the pages you have visited ----------------------
//
// Asked for directly. Deliberately *not* the browser's own history: this app
// is a single page with no routing, so pushState would put entries in the
// browser's stack that its Back button would then walk out of the app
// entirely on the first press past the start. This is a small stack of its
// own, capped, and behaving the way the browser's does: visiting a page
// while somewhere in the middle of the stack discards what was ahead.
//
//: **It has a router now** (router.js, WORLD_CLASS_PLAN 22.1 item 1). This
//: stack stays what a step is and how to return to one; each entry is
//: mirrored into the browser's history with its own id, so the browser's Back
//: and this one walk the same list, and the address names the view. The
//: objection above answered: the browser's entries are this app's own views,
//: and the first one is the page's own load, so Back past the start leaves
//: the app exactly where a browser's Back would.
const TAB_HISTORY_CAP = 50;
const tabHistory = { stack: [], index: -1, navigating: false };

// **The navigation-history popup**: asked for directly: "if they are right
// clicked, a little popup shows above with the navigation history to fast
// track back to a place (or maybe it can be a little button next to it??)".
// Built as both: a dedicated button beside Back/Forward, and right-click on
// either of them, opening the same list. Most-recent-first (a browser's own
// history dropdown reads the same way), with the current entry marked
// rather than clickable: jumping to where you already are is not a step.
function closeNavHistoryMenu() {
  const menu = $("status-nav-history-menu");
  if (!menu || menu.classList.contains("hidden")) return;
  //: Escape from inside the list dropped the focus on `body` (menus.js):
  //: a closed menu hands it back to the button that opened it.
  const held = menu.contains(document.activeElement);
  menu.classList.add("hidden");
  $("status-nav-history")?.setAttribute("aria-expanded", "false");
  if (held) menu.opener?.focus({ preventScroll: true });
}

//: The rows (`renderNavHistoryMenu`) are nav-history.js's, a lazy bundle
//: fetched by the first press (`LAZY_MODULES.navHistory`).

// Opens upward, anchored to whichever of the three triggers was used, the
// status bar sits at the very bottom of the screen, so there is no "below"
// to open into. `position: fixed` (nav-history-menu's own CSS) plus an
// inline top/left computed here is the same escape-a-container shape
// `wireEscapedActionMenu` already uses for the Documents kebab, just
// triggered manually instead of by a class toggle.
//: The box a wide table scrolls sideways in: a stop for the keyboard, with a name (axe scrollable-region-focusable).
openNavHistoryMenu.tableScroller = function tableScroller() {
  const box = document.createElement("div");
  box.className = "md-table-wrap";
  box.tabIndex = 0;
  box.setAttribute("role", "region");
  box.setAttribute("aria-label", "Table");
  return box;
};

//: A popup opened from the keyboard takes focus to its first item, as action menus and Notifications do (L-ui-modernisation-375);
//: a pointer press leaves focus alone. `:focus-visible` on the opener is how a key press shows.
openNavHistoryMenu.focusFirst = function focusMenuForKeyboard(opener, menu) {
  if (!opener?.matches?.(":focus-visible")) return;
  //: The first one that is drawn: a filter field stays `hidden` until a list is long.
  [...menu.querySelectorAll('[role^="menuitem"], button, input, a[href]')].find((item) => item.getClientRects().length)?.focus({ preventScroll: true });
};

async function openNavHistoryMenu(anchorEl) {
  const menu = $("status-nav-history-menu");
  if (!menu || !(await ensureModule("navHistory"))) return;
  renderNavHistoryMenu();
  renderNavHistoryMenu.place(menu, anchorEl);
}

function paintTabHistory() {
  const back = $("status-back");
  const forward = $("status-forward");
  if (!back || !forward) return;
  back.disabled = tabHistory.index <= 0;
  forward.disabled = tabHistory.index >= tabHistory.stack.length - 1;
  // Named pages in the tooltip, not a bare "Back": knowing where it goes is
  // the difference between using it and guessing. paintStatusItem mirrors
  // title into aria-label centrally, so the disabled state is honest to a
  // screen reader too rather than still promising a previous page.
  const prev = tabHistory.stack[tabHistory.index - 1];
  const next = tabHistory.stack[tabHistory.index + 1];
  paintStatusItem("status-back", {
    icon: "ph:caret-left",
    title: prev ? `Back to ${entryLabel(prev)}` : "Nothing to go back to",
    shortcut: prev ? "navigateBack" : "",
  });
  paintStatusItem("status-forward", {
    icon: "ph:caret-right",
    title: next ? `Forward to ${entryLabel(next)}` : "Nothing to go forward to",
    shortcut: next ? "navigateForward" : "",
  });
  // The settings modal's own copy of these two buttons, see their markup
  // comment for why a second copy exists instead of just raising the status
  // bar's z-index above every modal in the app.
  const modalBack = $("settings-nav-back");
  const modalForward = $("settings-nav-forward");
  if (modalBack && modalForward) {
    modalBack.disabled = back.disabled;
    modalForward.disabled = forward.disabled;
    modalBack.title = prev ? `Back to ${entryLabel(prev)}` : "Nothing to go back to";
    modalForward.title = next ? `Forward to ${entryLabel(next)}` : "Nothing to go forward to";
    modalBack.setAttribute("aria-label", modalBack.title);
    modalForward.setAttribute("aria-label", modalForward.title);
  }
}

// The tab's own visible name, so a tooltip says "Back to Documents" rather
// than "Back to documents" or, worse, an internal id.
function tabLabel(name) {
  // Not a real tab-page, see stepTabHistory's own "settings" branch, so
  // there is no `#tab-bar` button to read a label from.
  if (name === "settings") return "Settings";
  //: The document editor is a page, not a tab, so it has no button either.
  if (name === "documents") return "Documents";
  const button = document.querySelector(`#tab-bar button[data-tab="${name}"]`);
  //: The label span alone: a count badge in the button is not part of its name ("Reminders 1"; L-ui-modernisation-361).
  return button?.querySelector(".tab-label")?.textContent?.trim() || button?.textContent?.trim() || name;
}

// "Notes → Capture" rather than just "Notes", so Back names the step it
// actually takes when the move was between sub-tabs of one tab.
function entryLabel(entry) {
  const tab = tabLabel(entry.tab);
  if (!entry.section) return tab;
  // Chat's section is a conversation id ("conv:42") or "new", neither is a
  // button with real text the way Notes'/Library's sub-tabs are, so there is
  // no good short label to build; naming the tab is honest instead of
  // printing the raw id.
  if (entry.tab === "chat") return tab;
  //: A document, board or focus is named by what it is, never by its id
  //: (owner's screenshot: "documents → doc:4", "Library → library-view-docs").
  const named = historyTitles.get(entry.section);
  if (named) return `${tab}: ${named}`;
  if (/^(doc|board|focus|topic|conv|note):/.test(entry.section)) {
    const kind = entry.section.split(":")[0];
    return `${tab}: ${{ doc: "a document", board: "a board", focus: "a note", topic: "a topic", conv: "a chat", note: "a note" }[kind]}`;
  }
  //: The timeline's view: "Timeline: Calendar".
  if (entry.tab === "timeline" && entry.section.startsWith("view:")) {
    return `${tab}: ${$(`timeline-view-${entry.section.slice(5)}`)?.getAttribute("aria-label")?.replace(/ view$/, "") || entry.section.slice(5)}`;
  }
  //: `library-view-media:files`: the media view's kind picks its button.
  const [target, kind] = entry.section.split(":");
  const button = kind
    ? document.querySelector(`[data-target="${target}"][data-media-kind="${kind}"]`)
    : document.querySelector(
      `[data-section="${entry.section}"], [data-target="${entry.section}"], [aria-controls="${entry.section}"]`
    );
  const section = button?.textContent?.trim().replace(/\s+/g, " ");
  return section ? `${tab}: ${section}` : tab;
}

// One history entry. `section` is the sub-tab within a tab, when that tab has
// them: asked for directly: "have the back and forward navigation also handle
// navigation between sub tabs as well." Notes has four (browse / capture /
// writing-room / ask) and moving between them is as much a navigation as
// moving between tabs, so Back should undo it.
//: The human name of a history step that is a thing rather than a sub-tab
//: (a document, a board), recorded by whoever opens it, so the Back menu can
//: say "Documents: Weekly plan" instead of "documents → doc:4".
const historyTitles = new Map();

function recordTabVisit(name, section = null, title = "", { refine = false } = {}) {
  if (section && title) historyTitles.set(section, String(title).trim());
  //: No menu outlives the view it was opened on (L-general-4690): its rows still aim at the hidden item.
  closeActionMenus();
  // A back/forward press is a move *through* history, not a new entry.
  if (tabHistory.navigating) return;
  const current = tabHistory.stack[tabHistory.index];
  // Re-selecting exactly where you already are is not a step.
  if (current && current.tab === name && current.section === section) {
    //: Its title may have arrived since (a note's words, a document's name).
    routerOnVisit(current, false);
    return;
  }
  //: `refine`: this is a closer look at the view already on top, not a new
  //: one (a note opened in the Notes list is the list, scrolled to it), so it
  //: replaces the entry and the address rather than adding a step.
  if (refine && current && current.tab === name) {
    current.section = section;
    paintTabHistory();
    routerOnVisit(current, false);
    return;
  }
  // One entry per visit. A Notes arrival is recorded twice, as {notes,
  // "browse"} by showNotesSection and as {notes, null} by switchTab (in
  // either order), so Back from the next tab landed on the duplicate first
  // and looked like it did nothing (reported: "I need to click back or
  // forwards twice"). When the tab on top is this tab and one of the two
  // sections is null, the entry is refined in place rather than pushed.
  if (current && current.tab === name && (current.section == null || section == null)) {
    if (section != null) current.section = section;
    paintTabHistory();
    routerOnVisit(current, false);
    return;
  }
  tabHistory.stack = tabHistory.stack.slice(0, tabHistory.index + 1);
  const entry = { tab: name, section };
  tabHistory.stack.push(entry);
  if (tabHistory.stack.length > TAB_HISTORY_CAP) tabHistory.stack.shift();
  tabHistory.index = tabHistory.stack.length - 1;
  paintTabHistory();
  routerOnVisit(entry, true);
}

//: Back and Forward go through the browser's history when the router is
//: mirroring it (`routerGo`, router.js), which answers with `popstate` and
//: lands in `goToTabHistory` below; the stack walks on its own otherwise.
function stepTabHistory(delta) {
  if (routerGo(delta)) return;
  return goToTabHistory(tabHistory.index + delta);
}

// The shared jump used by both Back/Forward (one step) and the history
// popup below (any step at once), asked for directly: "a little popup
// shows above with the navigation history to fast track back to a place".
// stepTabHistory used to inline this with a fixed +1/-1, which had no way
// to land on an arbitrary earlier or later entry.
async function goToTabHistory(next, { fromBrowser = false } = {}) {
  if (next < 0 || next >= tabHistory.stack.length) return;
  //: A jump from the history menu is a walk through the browser's history
  //: too, for the same reason Back is (`stepTabHistory`).
  if (!fromBrowser && routerGo(next - tabHistory.index)) return;
  const entry = tabHistory.stack[next];
  const from = tabHistory.index;
  tabHistory.index = next;
  tabHistory.navigating = true;
  tabSwitchDeclined = openHistoryEntry.gone = false;
  const scroll = entry.scroll;
  try {
    await openHistoryEntry(entry, { from: tabHistory.stack[from] });
    if (entry.tab === "settings" && scroll) restoreSettingsScroll(entry.section, scroll);
  } finally {
    // Cleared in a finally so a throw inside a tab's own setup cannot strand
    // the flag on and silently stop recording every later visit.
    tabHistory.navigating = false;
  }
  if (openHistoryEntry.gone) return ensureModule("navHistory").then(() => renderNavHistoryMenu.skip(next, from)); //: binned since
  //: Declined at "Leave without saving?": the stack stays where it was, and
  //: a step the browser already took (Back) is taken back, so the address,
  //: the history menu and the tab on screen agree again.
  if (tabSwitchDeclined) {
    tabHistory.index = from;
    if (fromBrowser && next !== from) history.go(from - next);
  }
  //: Back and Forward rebuild the tab, which leaves focus on the page's body (L-ui-modernisation-425): it
  //: lands on the tab's own button, where a keyboard walk would have been.
  const held = document.activeElement;
  if (!held || held === document.body || held.closest?.(".hidden, [hidden]")) $(`tab-btn-${entry.tab}`)?.focus({ preventScroll: true });
  paintTabHistory();
}

//: **Where in a Settings section you were** (the owner at release: "I keep
//: having to open settings, go to the right page and then scroll to the
//: right section"). Back already reopened the section, at its top, because
//: showSettingsSection resets the scroll on every switch. The entry on top
//: now follows its section's scroll as it happens (a capture listener, since
//: scroll does not bubble), so closing Settings, or moving to another
//: section, leaves the last position on the entry it belongs to; a restore
//: puts it back. Ignored while a back/forward move is in progress, whose
//: own reset to the top would otherwise overwrite the value being restored.
document.addEventListener("scroll", (event) => {
  if (tabHistory.navigating) return;
  const current = tabHistory.stack[tabHistory.index];
  if (current?.tab !== "settings" || typeof settingsScroller !== "function") return;
  if (event.target === settingsScroller(current.section)) current.scroll = event.target.scrollTop;
}, { passive: true, capture: true });

//: Set now and again a frame later: a section built on open can still be
//: growing when the restore lands, and a scrollTop past its height clamps.
function restoreSettingsScroll(section, top) {
  const put = () => {
    const el = settingsScroller(section);
    if (el) el.scrollTop = top;
  };
  put();
  requestAnimationFrame(put);
}

function restoreTimelineView(entry) {
  if (entry.tab !== "timeline" || !/^view:(feed|table|calendar)$/.test(entry.section || "")) return false;
  prefs.set("timeline-view", entry.section.slice("view:".length));
  syncTimelineViewSeg();
  paintTimeline();
  return true;
}

//: Open the view one history entry names: the tab, then its sub-tab or the
//: thing open in it. Shared by the history walk above and the router's fresh
//: visits (a reload, a pasted link: `routerOpen`, router.js), which are the
//: same question asked from an address instead of from the stack.
async function openHistoryEntry(entry, { from = null } = {}) {
  if (await window.overlayGo?.(entry)) return;
  // Settings is a modal overlay, not one of the tab-pages switchTab knows
  // about: asked for directly ("the back and forward buttons should cover
  // going in and out of settings too"). Restoring a settings entry opens the
  // modal (or moves it to another section) and never goes through switchTab;
  // restoring anything else closes it first, the way clicking Close would.
  if (entry.tab === "settings") {
    await openSettingsModal(entry.section || "models");
    paintTabHistory();
    return;
  }
  if (settingsModalOpen()) closeSettingsModal();
  //: Settings, the manual or Statistics closed onto the tab it was under: that page never left, so no switchTab (580ms at 4x; `renderDashboard` about 69 ms at 5,000 notes). `typeof`: router-overlays.js is lazy.
  const overOverlay = from?.tab === "settings" || (typeof OVERLAY_TABS !== "undefined" && OVERLAY_TABS[from?.tab]);
  if (overOverlay && entry.tab === prefs.get("activeTab")) return;
  //: Awaited: every branch below reaches straight into the tab's own file
  //: (`openWhiteboardBoard`, `openDocument`, `graphFocusModeId`), and two of
  //: those are lazily loaded now (A1). `graphFocusModeId` in particular is a
  //: `let` in graph.js, which no stand-in can supply.
  openHistoryEntry.unseen(entry.section);
  await switchTab(entry.tab);
  if (tabSwitchDeclined) return;
  //: Another tab pressed while this one's code came: its section is not opened under that one.
  if (document.body.dataset.tab !== entry.tab) return;
  //: What the entry names inside the tab: a page still on its way comes with it, not before it.
  const section = openHistoryEntry.section(entry);
  pageArrives.over($(`tab-${entry.tab}`))?.wait(section);
  await section;
}
openHistoryEntry.section = async (entry) => {
  // After the tab: both restore paths below act on elements the tab switch has just revealed.
  if (entry.tab === "notes" && entry.section?.startsWith("note:")) {
    //: A note: the list, scrolled to it and lit (`flashEntry`, which every
    //: way to a note already goes through).
    flashEntry(Number(entry.section.slice("note:".length)), { search: entry.search });
  } else if (entry.tab === "notes" && entry.section) {
    showNotesSection(entry.section);
  } else if (entry.tab === "library") {
    // Reuses the real click handler (whiteboard.js) rather than
    // duplicating its section-show/whiteboard-landing/gallery-render
    // logic here: a second copy is exactly the shape this codebase keeps
    // getting bitten by. `tabHistory.navigating` (set above) makes the
    // handler's own `recordTabVisit` call a no-op, the same guard
    // `showNotesSection`'s call already relies on above. A bare `{tab:
    // "library"}` entry (recorded the moment the tab itself was opened,
    // before any sub-tab click) has no `section`, falls back to "All"
    // (`library-view-documents`, the sub-tab that kept its old id) rather
    // than leaving whatever sub-view happened to be on screen already.
    //: **A board is a place, and `board:{id}` is not a sub-tab id** (whiteboard.js records one): without this branch the selector
    //: below would match nothing and Back would silently do nothing; a place you cannot return to is worse than none.
    if (entry.section?.startsWith("board:")) {
      //: Awaited for the same reason chat's `conv:` and documents' `doc:`
      //: branches are: it fetches before it finishes, and returning early
      //: would clear `tabHistory.navigating` in the `finally` below, and every
      //: back/forward through a board would be a fresh history entry.
      await openWhiteboardBoard(Number(entry.section.slice("board:".length)));
      if (entry.at) wbItemLink.show(entry.at); // one thing on it (router.js)
    } else {
      //: `library-view-media:files`: the view and, for the media view, its
      //: kind (library.js records both).
      const [target, kind] = (entry.section || "library-view-documents").split(":");
      //: The bin is a view of All, not a sub-tab of its own (`#/library/bin`).
      if (target === "library-bin") await revealFeature("library-bin");
      else {
        document
          .querySelector(
            `#library-subtabs button[data-target="${target}"]${kind ? `[data-media-kind="${kind}"]` : ""}`
          )
          ?.click();
      }
    }
  } else if (entry.tab === "chat" && entry.section) {
    if (entry.section.startsWith("conv:")) {
      // Awaited deliberately: openConversation does its own network fetch
      // before calling recordTabVisit, so returning early here would clear
      // tabHistory.navigating (in the finally below) before that call runs
      //, turning every back/forward through a saved chat into a fresh,
      // spurious history entry instead of a no-op.
      await openConversation(Number(entry.section.slice("conv:".length)));
    } else if (entry.section === "new") {
      newChatConversation();
    }
  } else if (entry.tab === "documents" && entry.section?.startsWith("doc:")) {
    // Same awaited-before-finally shape as chat's conv: branch above, for
    // the same reason: openDocument does its own network fetch before
    // calling recordTabVisit, so an un-awaited call here would clear
    // tabHistory.navigating too early and turn this into a fresh entry.
    await openDocument(Number(entry.section.slice("doc:".length)));
  } else if (restoreTimelineView(entry)) {
    // the timeline's view was a stop in the history
  } else await openHistoryEntry[entry.tab]?.(entry.section || "");
};
//: A sub-tab not seen yet brings its page with it, as one arrival: the page came first, on the sub-tab it was left on.
//: Another board than the one last open is not seen yet either.
openHistoryEntry.unseen = (section) => {
  const [at, id] = (section || "").split(":"), board = at === "board";
  const part = document.getElementById(board ? "library-view-whiteboard" : at), page = part?.closest(".tab-page.hidden");
  if (!page || (board ? +id === window.currentBoardId : part.dataset.arrived)) return;
  delete page.dataset.arrived;
  if (board) tabFirstRead(section);
};

//: **A surface whose data did not arrive says so, instead of saying it is
//: empty.** Measured across seven tabs with every `/api` call failing
//: (`scratchpad/ui-sweeps/vibefail.js`): four of them drew their empty state,
//: so a notebook of four hundred notes read "Your notebook is empty", and the
//: other three drew nothing at all. Both are the app claiming a fact about
//: the person's own data that it has no basis for, which is the exact shape
//: the owner described as breaking trust in an application.
//:
//: The same `.empty-state` component, told the truth, rather than a second
//: component: it is already the thing in the middle of an empty surface, it
//: already has an icon, a title, a sentence and room for one action, and
//: DESIGN.md's Voice section says errors say what to do next. So this swaps
//: its contents and puts them back, which also means a surface only needs the
//: element it already has.
//:
//: `role="alert"` while it is failed and not otherwise: a screen reader should
//: hear this when it appears, and should not hear the ordinary empty state
//: announced every time a filter clears.
const _surfaceFailedContents = new WeakMap();

//: `surfaceFailed(el, what, retry)` is load-failed.js's (fetched a few seconds after boot).

//: The other half, and the reason the contents are saved rather than rebuilt:
//: an empty state's markup is written in index.html, per surface, with its own
//: wording and its own action, and none of that is knowable from here.
function surfaceRecovered(el) {
  if (!el || !_surfaceFailedContents.has(el)) return;
  const saved = _surfaceFailedContents.get(el);
  el.replaceChildren(...saved.nodes);
  //: Put back exactly what was there, empty string included: the surface's own
  //: renderer sets this on every pass and must not find a value this helper
  //: invented.
  el.style.display = saved.display;
  _surfaceFailedContents.delete(el);
  el.classList.remove("is-failed");
  el.removeAttribute("role");
}

//: What a loader wraps its own body in. Kept to one helper so a surface added
//: later gets the behaviour by naming its empty element, and so no loader has
//: to decide for itself what a failure looks like (which is how the four
//: surfaces that *do* have an empty state came to disagree with the three
//: that do not).
//:
//: It swallows the error deliberately: the failure is now on screen, with the
//: way out beside it, and a rethrow here is an unhandled rejection in the
//: console and nothing more.
async function loadSurface(el, what, run) {
  try {
    const result = await run();
    surfaceRecovered(el);
    return result;
  } catch (error) {
    surfaceFailed(el, what, () => loadSurface(el, what, run));
    //: Locked is the expected state on the lock screen (`api()` marks that 401
    //: `isLockout`), not a failure worth a WARN: the log opened with
    //: "[notes] could not load: Locked" on every boot. The failed state above
    //: is kept (Retry works once unlocked); real failures are still logged.
    if (!error?.isLockout) recordBrowserLog("WARN", [`[${what}] could not load: ${error?.message || error}`]);
    return null;
  }
}

// Empty states carry one action (DESIGN.md → Voice), the surface's own verb
// (Images and Files: Upload, as their dock says). One delegated listener, so
// a new empty state adds a `data-empty-action` and nothing else.
//: Every dock menu (UI_MODERNISATION_PLAN.md Phase 8) is a `<details>`: the
//: browser gives open-on-click, Enter/Space, Escape and the ARIA. What it does
//: not give is closing when you pick an item or click away, and both are what
//: make a menu feel like a menu rather than a panel you have to shut. One
//: delegated pair for every `.dock-menu` on every tab: the same shape the
//: documents kebab wires for itself in documents.js, so a dock added later
//: gets the behaviour without anyone remembering to add it. A segmented
//: control inside a menu (Layout, Colour) keeps the menu open: picking a
//: layout and then a colour is one visit, not two.
document.addEventListener("click", (event) => {
  // `.action-menu-escaped` covers a list `escapeMenuIfClipped` has reparented
  // to <body> (see the toggle listener below): it is then a sibling of its
  // `details.dock-menu`, not a descendant, so `menu.contains(event.target)`
  // below would read every click inside the still-open list as an outside
  // click and shut it on the first interaction. Same widening
  // `.action-menu-escaped` already gets in the pointerdown-close listener
  // for `.action-menu` (search this file for that class).
  const item = event.target.closest(".dock-menu .doc-dock-menu-item, .action-menu-escaped .doc-dock-menu-item");
  //: Except a switch, which is the exception documents.js already makes for
  //: its own dock kebab and makes for the same reason: every other row does
  //: one thing and is finished, so closing is right, while a switch has a
  //: state you have to be able to see move, and a menu that shuts on the click
  //: hides the only feedback it gives. Added with INBOX 214, where the
  //: Timeline's four kind toggles moved into a dock menu and turning two of
  //: them off meant opening it twice.
  if (item && !event.target.closest(".doc-dock-menu-check")) {
    const menu = item.closest("details.dock-menu") || item.closest(".doc-dock-menu-list")?._escapedHome?.parent;
    // After the item's own handler has run: closing first would move focus
    // and, for a toggle, leave its aria-expanded one step behind.
    if (menu) setTimeout(() => { menu.open = false; }, 0);
  }
  for (const menu of document.querySelectorAll("details.dock-menu[open]")) {
    if (menu.contains(event.target)) continue;
    if (event.target.closest(".action-menu-escaped")) continue;
    menu.open = false;
  }
});
//: A dock menu opens under its own button; near the right edge it flips to
//: right-align (measured: Timeline's Options ran 41px past the viewport), a
//: class rather than a computed left, so the stylesheet owns the geometry.
//:
//: **Vertical clipping too** (INBOX 31: "dropdown menus clip off the bottom
//: of the panel and do not scroll"): the flat `calc(100vh - space-9*2)` cap
//: is blind to where the menu opened (Reminders' Quick set at 1024x560 ended
//: 172px past the window, nothing to scroll). `escapeAndCapMenu` escapes a
//: clipping ancestor, then caps from the list's own top on every open; the
//: whiteboard's top-bar menus call it too.
//: **The document dock's ⋯ joined late** (INBOX 233: 17 rows wanting 704px
//: drawn from y=178 at 1440x700, "Delete document" unreachable): it carries
//: neither `.dock-menu` nor `.doc-toolbar-menu`, so nothing measured it.
//: `placeDockMenuInWindow` adds the side to open on: upward when there is
//: more room above, since capping downward is useless near the bottom edge.
function placeDockMenuInWindow(details, list) {
  const opener = details.querySelector("summary") || details;
  const margin = 8;
  //: Every open starts from the stylesheet's own geometry: a stale cap or a
  //: stale side changes the measurement that decides this one.
  details.classList.remove("doc-dock-menu-up");
  list.style.maxHeight = "none";
  list.style.overflowY = "";
  list.style.transform = "";
  list.style.maxWidth = "";
  const anchor = opener.getBoundingClientRect();
  const box = list.getBoundingClientRect();
  //: Not laid out (a `<details>` in a hidden pane, the all-zero rect
  //: `clampToolbarMenu` documents): leave the stylesheet's cap alone rather
  //: than write a number derived from zeroes.
  if (!box.height || !anchor.height) {
    list.style.maxHeight = "";
    return;
  }
  //: The gap is measured, not assumed: it is `top: calc(100% + var(--space-2))`
  //: today and a token is free to change.
  const gap = Math.max(0, Math.round(box.top - anchor.bottom));
  //: **Below, else above, else capped** (INBOX 712), the one rule
  //: (`menuSidePlan`, menus.js). This used to move above only when the room
  //: below was under 240px, so a menu that fitted above but not below, with
  //: 300px of room under it, stayed down and scrolled.
  const plan = menuSidePlan(box.height, anchor, gap, margin);
  if (plan.up) details.classList.add("doc-dock-menu-up");
  if (plan.cap !== null) {
    list.style.maxHeight = `${plan.cap}px`;
    list.style.overflowY = "auto";
  }

  //: **And sideways, which this never checked** (INBOX 262). The stylesheet
  //: anchors these to the opener's *right* edge and grows them leftwards,
  //: which is right beside a button at the end of a row and wrong when the
  //: window is narrower than the menu plus whatever is to the opener's left.
  //: Measured at 390x844 on the document editor's ⋯: a 286px menu in a 390px
  //: window sat at left -53, so the first 53px of every label was off the
  //: screen with no way to scroll to it.
  //:
  //: A `transform`, not a `left`: these are anchored with `right: 0` against
  //: their own `<details>`, so switching to a left offset would mean
  //: recomputing the anchoring this rule deliberately leaves to the
  //: stylesheet. A translate moves the painted box and changes no layout.
  //: The width cap comes first, because a menu wider than the window cannot
  //: be shifted into it.
  const wide = window.innerWidth - margin * 2;
  if (box.width > wide) list.style.maxWidth = `${wide}px`;
  const shifted = list.getBoundingClientRect();
  const dx = shifted.left < margin
    ? margin - shifted.left
    : Math.min(0, window.innerWidth - margin - shifted.right);
  if (dx) list.style.transform = `translateX(${Math.round(dx)}px)`;
}

//: **A placement measured once is wrong the moment the window or the rows
//: change** (INBOX 712). An open kebab is placed again when the window is
//: resized (zoom, a docked panel opening, a rotated tablet) and when one of
//: its rows is shown or hidden (the suggestion and read-aloud rows appear as
//: the menu opens, after the first measurement), so the last row is never
//: left past the window's edge by a number that was true a moment ago.
//:
//: `place` (a dock's own menu) is placed again when its dock changes width instead: Connections opening beside the notes
//: narrowed the column under the open Filter menu, whose switches were cut off behind the panel (CI, 2026-12-25).
function watchDockMenuPlacement(menu, list, place) {
  menu._placementWatch?.disconnect();
  let frame = 0;
  const put = () => menu.open && (place || placeDockMenuInWindow)(menu, list);
  const again = () => {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      put();
    });
  };
  const dock = menu.closest(".dock") || menu.parentElement;
  let width = dock.clientWidth;
  const observer = place
    ? new ResizeObserver(() => width !== dock.clientWidth && ((width = dock.clientWidth), again()))
    : new MutationObserver(again);
  observer.observe(place ? dock : list, { subtree: true, childList: true, attributes: true, attributeFilter: ["hidden"] });
  //: The one resize phase (prefs.js): placed in the frame after the resize, with the other jobs.
  const stopResize = onViewportResize({ write: put });
  menu._placementWatch = {
    disconnect() {
      observer.disconnect();
      stopResize();
      cancelAnimationFrame(frame);
      frame = 0;
      menu._placementWatch = null;
    },
  };
}

document.addEventListener(
  "toggle",
  (event) => {
    const menu = event.target;
    if (!(menu instanceof HTMLElement)) return;
    //: The document dock's kebab carries `.dock-menu` for the grammar lint
    //: (its switches count as in a menu) but keeps its own placement below.
    const isDock = menu.matches("details.dock-menu:not(#doc-dock-menu)");
    //: The dock kebab's own shape: a `.doc-dock-menu` that is neither a dock
    //: menu nor one of the editor toolbars `clampToolbarMenu` owns.
    const isDockKebab = !isDock && menu.matches("details.doc-dock-menu:not(.doc-toolbar-menu)");
    if (!isDock && !isDockKebab) return;
    // Once escaped, the list is a child of <body>, not of `menu`: cache the
    // reference the first time so a later close/reopen can still find it.
    const list = menu._dockMenuList || menu.querySelector(".dock-menu-list, .doc-dock-menu-list");
    if (!list) return;
    menu._dockMenuList = list;
    //: A closed menu's list is `hidden`, not only unpainted: a closed
    //: `<details>` still lays its content out, so its rows sat over the
    //: controls below it for every probe (TIMELINE_PLAN 10 row 1, 11 row 2:
    //: the timeline's folded view segment past the edge at 390, the reminder
    //: presets over the Open, All and Done chips). Shown before anything here
    //: measures it.
    //: A close waits out the leave fade (`.is-leaving`, ui-reveal-lazy.css): moving a node cancels an animation (L-general-1781).
    const settle = () => {
      if (menu.open) return;
      list.hidden = true;
      // Closed: put an escaped list back where it lives in the DOM (a no-op
      // if it was never escaped) and drop this open's inline cap, so the
      // next open starts from the stylesheet's own numbers, not a stale one.
      restoreEscapedMenu(list);
      list.style.maxHeight = "";
      list.style.overflowY = "";
      menu.classList.remove("doc-dock-menu-up", "is-leaving");
      menu._placementWatch?.disconnect();
    };
    if (!menu.open) {
      menu.classList.add("is-leaving");
      setTimeout(settle, 150);
      return;
    }
    list.hidden = false;
    if (isDockKebab) {
      placeDockMenuInWindow(menu, list);
      watchDockMenuPlacement(menu, list);
      return;
    }
    const place = () => {
      const opener = menu.querySelector("summary") || menu;
      if (list._escapedHome) return placeEscapedMenu(list, opener);
      menu.classList.remove("dock-menu-flip");
      if (list.getBoundingClientRect().right > window.innerWidth - 8) menu.classList.add("dock-menu-flip");
      escapeAndCapMenu(list, opener);
    };
    place();
    watchDockMenuPlacement(menu, list, place);
  },
  true
);
//: At boot, and over each stamped surface (`surfaceBuild` passes the host).
function hideClosedDockMenuLists(root = document) {
  for (const list of root.querySelectorAll(
    "details.dock-menu:not([open]) > .dock-menu-list, details.doc-dock-menu:not(.doc-toolbar-menu):not([open]) > .doc-dock-menu-list"
  )) {
    list.hidden = true;
  }
}
hideClosedDockMenuLists();
//: Escape closes an open dock menu and puts focus back on its button, 
//: `<details>` does not do this on its own, whatever a comment elsewhere in
//: this codebase once claimed; measured with a keyboard-only probe. Capture
//: phase, so the graph's own Escape (leave trace mode) and the lock screen's
//: never see a key that was meant for the menu.
//:
//: **Every `details` menu, not only the ones with `.dock-menu`.** The
//: document's own ⋯ (`#doc-dock-menu`) and the editor toolbars' menus are
//: `.doc-dock-menu` without it, and Escape left all of them open (measured,
//: scratchpad/ui-sweeps/menus.js). The class they all share is the one named
//: here.
const DETAILS_MENU_OPEN = "details[open]:is(.dock-menu, .doc-dock-menu)";
document.addEventListener(
  "keydown",
  (event) => {
    if (event.key !== "Escape") return;
    const open = document.querySelector(DETAILS_MENU_OPEN);
    if (!open) return;
    //: A list drawn over the menu (a select in it, opened with the arrows) is the innermost layer and owns this Escape.
    //: With the focus inside it, its own handler closes it; with the focus still on the select's button, it is closed
    //: here and the menu stays for the next Escape. Closing the menu first left the list standing at <body> with
    //: nothing under it, and letting the key through closed the Settings window (L-general-71). Only a list shown
    //: outside the menu counts: closing the dock menu here left the Logs More's "Which log" list on screen, and the
    //: next Escape closed Settings (menus.js at 1440).
    const list = [...document.querySelectorAll(".action-menu:not(.hidden)")].find((m) => m.checkVisibility?.() && !open.contains(m));
    if (list?.contains(event.target)) return;
    event.preventDefault();
    event.stopPropagation();
    if (list) return closeActionMenus();
    open.open = false;
    open.querySelector("summary")?.focus();
  },
  true
);

//: **The arrow keys, in every menu `kebabMenu` does not make.**
//: `wireMenuKeyboard` gives a built menu ↑, ↓, Home and End once the focus is
//: inside it, and nothing gave any of that to the two other shapes: a
//: `details` dock menu (twenty-odd of them, every ⋯ and Options in every dock)
//: and a menu button whose menu is written in markup (the board's Insert,
//: Edit, Arrange, View and Board, the space switcher, navigation history).
//: Measured by scratchpad/ui-sweeps/menus.js at 1440, before this: ArrowDown
//: on any of them left the focus on the button that opened it, which is the
//: one key a person who has just opened a menu will press.
//:
//: Two halves, the WAI-ARIA menu button pattern. On the opener of an open
//: menu, ↓ goes to the first row and ↑ to the last. Inside a `details` menu,
//: ↑ and ↓ walk its rows and Home and End jump to the ends. A field keeps its
//: own keys: a radio group, a slider and a text box already mean something by
//: the arrows, and taking them would break the control to fix the menu.
//: **Inside a closed `details` is not a row**, though it still has a layout box
//: (the tour's recipe says the same of a folded dock): the Graph's More at 1024
//: holds the folded View menu, and ArrowDown from its summary walked onto a
//: Layout radio inside the closed View, which cannot take the focus, so the
//: arrows stopped there (menus.js). Its own summary is the one exception.
function insideClosedDetails(el) {
  for (let p = el.parentElement; p; p = p.parentElement) {
    if (p.tagName === "DETAILS" && !p.open && !(el.tagName === "SUMMARY" && el.parentElement === p)) return true;
  }
  return false;
}

function menuRowsOf(menu) {
  return [
    ...menu.querySelectorAll(
      '[role^="menuitem"], [role="option"], button, a[href], summary, input:not([type="hidden"]), [tabindex="0"]'
    ),
  ].filter(
    (el) =>
      !el.disabled &&
      !el.closest(".select-menu, .hidden, [hidden]") &&
      !insideClosedDetails(el) &&
      el.getClientRects().length > 0 &&
      getComputedStyle(el).visibility !== "hidden"
  );
}

function menuOfOpener(opener) {
  if (opener.tagName === "SUMMARY") {
    const details = opener.parentElement;
    if (!details?.open || !details.matches(".dock-menu, .doc-dock-menu")) return null;
    return (
      details.querySelector(":scope > .doc-dock-menu-list") ||
      document.querySelector(".action-menu-escaped.doc-dock-menu-list:not(.hidden)")
    );
  }
  if (opener.getAttribute("aria-expanded") !== "true") return null;
  const id = opener.getAttribute("aria-controls");
  return id ? $(id) : null;
}

document.addEventListener("keydown", (event) => {
  const keys = ["ArrowDown", "ArrowUp", "Home", "End"];
  if (!keys.includes(event.key) || event.altKey || event.ctrlKey || event.metaKey) return;
  const target = event.target;
  if (!(target instanceof HTMLElement)) return;
  //: A checkbox has no arrow keys of its own, so a tick row in a menu (the
  //: Timeline's kinds) is walked like any other row.
  if (target.matches("input:not([type='checkbox']), textarea, select, [contenteditable='true']")) return;
  //: A ⋯ menu on a phone is a sheet (`openKebabSheet`), and the sheet opens
  //: with the focus on its own close button, above the menu: from there the
  //: arrows go into the menu, as they would from the ⋯ that opened it.
  //: Measured at 390 (menus.js): ArrowDown left the focus on the close button
  //: in every sheet menu.
  const sheetCard = target.closest(".action-menu-card");
  if (sheetCard && !target.closest('[role="menu"]') && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
    const menu = sheetCard.querySelector('[role="menu"]');
    const rows = menu ? menuRowsOf(menu) : [];
    if (rows.length) {
      event.preventDefault();
      focusMenuItem(event.key === "ArrowDown" ? rows[0] : rows[rows.length - 1], menu);
      return;
    }
  }
  //: A row that opens a submenu ("Atlas ›") is a menu row first: APG walks
  //: past it on the arrows, and treating it as a closed menu button here
  //: opened its flyout and took the focus back from the row
  //: `wireMenuKeyboard` had just moved to (L-world-class-107, menus.js: the
  //: first ArrowDown in every note's ⋯ menu stayed on Atlas).
  const opener = target.closest("summary, [aria-haspopup]:not([aria-haspopup='false']):not([role='menuitem'])");
  //: A row that opens a flyout (`role="menuitem"`, the dashboard Customise's View) is walked
  //: by its own menu; ArrowRight opens it (APG). Taken for a closed menu button, ArrowDown
  //: opened its flyout and left the focus on it (menus.js at 1440).
  if (opener === target && opener.getAttribute("role") !== "menuitem" && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
    const menu = menuOfOpener(opener);
    const rows = menu ? menuRowsOf(menu) : [];
    //: A closed select standing as a row in a dock menu (the document's
    //: File type) is a row to walk past, not an opener to stop on.
    if (rows.length) {
      event.preventDefault();
      focusMenuItem(event.key === "ArrowDown" ? rows[0] : rows[rows.length - 1], menu);
      return;
    }
    //: The other half of the APG menu button: ↓ on a closed one opens it on the first row, ↑ on the last (Enter and Space already open it).
    //: Not a closed ⋯ standing as a row of an open menu (a dock menu's own): ArrowDown
    //: walks past it to the next row, as past any row; it opened the ⋯ and trapped the focus
    //: in its one row (menus.js at 1440).
    if (opener.tagName === "BUTTON" && opener.getAttribute("aria-haspopup") === "menu" && opener.getAttribute("aria-expanded") === "false" && !opener.parentElement?.closest('[role="menu"]')) {
      event.preventDefault();
      opener.click();
      const opened = menuOfOpener(opener) || document.activeElement?.closest('[role="menu"]');
      const openRows = opened ? menuRowsOf(opened) : [];
      if (openRows.length) focusMenuItem(event.key === "ArrowDown" ? openRows[0] : openRows[openRows.length - 1], opened);
      return;
    }
  }
  //: Inside the menu: a `details` menu's list, or a markup menu an open
  //: button controls (the space switcher's list). A menu `wireMenuKeyboard`
  //: already walks is left to it, or every key would move two rows.
  const list = target.closest('.doc-dock-menu-list, [role="menu"], [role="listbox"]');
  if (!list || list.dataset.menuKeys || target.closest(".select-menu")) return;
  if (list.matches(".doc-dock-menu-list")) {
    const details = list.closest("details") || list._escapedHome?.parent;
    if (!details?.open) return;
  } else if (!(list.matches(".action-menu:not(.hidden)") || document.querySelector(`[aria-controls="${list.id}"]:not([aria-controls=""])[aria-expanded="true"]`))) {
    return;
  }
  const rows = menuRowsOf(list);
  const at = rows.indexOf(target);
  if (at < 0) return;
  event.preventDefault();
  const next =
    event.key === "Home" ? 0
      : event.key === "End" ? rows.length - 1
        : event.key === "ArrowDown" ? (at + 1) % rows.length
          : (at - 1 + rows.length) % rows.length;
  focusMenuItem(rows[next], list);
});

//: A dashboard widget's empty action lives on another tab (INBOX 464 (12)):
//: `data-empty-tab` and `data-empty-sub` (a Library sub-tab) say which, and
//: the tab is opened, and its lazy bundle waited for, before the action runs.
document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-empty-action]");
  if (!button) return;
  const action = button.dataset.emptyAction;
  const { emptyTab, emptySub } = button.dataset;
  const clicks = { upload: "library-images-upload", "new-document": "library-docs-new", widgets: "dash-widgets-open" }; // actions that press a button of the tab
  if (emptyTab) await switchTab(emptyTab);
  if (emptySub) document.querySelector(`#library-subtabs button[data-target="${emptySub}"]`)?.click();
  const acts = {
    tab: () => {}, // going there was the whole action
    ask: () => $("chat-input")?.focus(),
    "new-chat": () => {
      newChatConversation();
      $("chat-input")?.focus(); // from an empty chat a new one changes nothing to see otherwise
    },
    untagged: () => showNotesFilter("is:untagged"),
    "suggest-links": () => openSuggestionsInbox("links"),
    capture: () => startNewNote(),
    meeting: () => openNewMeeting(),
    samples: async () => (await lazyScript("/js/first-run.js")) && renderFirstSteps.addSamples(button),
    goals: () => showNotesSection("goals", { focus: true }),
    reminder: () => openReminderCompose(), // the form is a sheet on a phone; it knows which
    // The same path as typing into the box and deleting it: the handler on
    // #note-search owns `noteSearch`, the Save-filter button and the render.
    "clear-filter": () => {
      const search = $("note-search");
      if (!search) return;
      search.value = "";
      search.dispatchEvent(new Event("input", { bubbles: true }));
      search.focus();
    },
    "search-everything": () => openFinder($("note-search")?.value || "", { kind: "" }),
    //: The Library tab loads library.js alone (FE-03(c)); this button's
    //: listener is the boards' bundle's, so it is waited for first
    //: (tests/test_new_document_opens_new.py).
    "new-board": async () => {
      await ensureModule("boards");
      $("wb-boards-new")?.click();
    },
    "new-contact": () => openContactEditor(),
    "add-link": () => {
      $("bookmark-form")?.classList.remove("hidden");
      $("bookmark-url-input")?.focus();
    },
  };
  await (acts[action] || (() => $(clicks[action])?.click()))();
});

//: The lazy bundles a tab visit has already waited for (see the `inert` in
//: `switchTab`).
const lazyTabsReady = new Set();

// --- leaving with unsaved work (WORLD_CLASS_PLAN 22.1 item 4) ---------------
//
// Reported gap: "No beforeunload guard anywhere; the drafts cover the
// capture box, but a document mid-save, a board mid-drag and a chat
// mid-stream are not checked." This covers the three surfaces whose "has
// this been saved yet" is a plain flag rather than something that needs
// asking a server: the note edit form, the Capture box, and a document
// mid-autosave. Each surface keeps the one flag its own Save button already
// reads (`docDirty` in documents.js, `noteFormDirty` below), so this is a
// second reader of each, never a second writer: no parallel dirty state to
// fall out of step with the original.
//
// `typeof` guards a lazy surface's flag (`docDirty`): the Documents tab's
// own file may not have loaded yet, in which case there is nothing open
// there to lose, the same reasoning `switchTab`'s own `graphSimulation`
// check below already uses for a lazy tab that was never visited.
function hasUnsavedWork() {
  if ((typeof docDirty !== "undefined" && docDirty) || (noteFormDirty && appState.get("note") !== null)) return true;
  //: Not the capture box: its text survives a tab switch (the box stays in
  //: the page) and a reload (the draft in localStorage), so leaving loses
  //: nothing, and asking "Leave without saving?" on every tab switch while a
  //: thought sat in the box was a question with no stakes, asked constantly.
  return false;
}

//: The one `beforeunload` guard for all three surfaces above (the narrower,
//: `docDirty`-only listener that used to live in documents.js is folded into
//: this one, so there is one place that decides "would leaving lose
//: something", not one per surface). Native browsers ignore the string and
//: show their own wording; `returnValue` is set for the ones that still read
//: it.
//: A chat answer still coming is lost by a reload or a close (the thread
//: keeps the question and an unfinished answer), so it asks too. Not in
//: `hasUnsavedWork`: a tab switch leaves the stream running (chat-attach.js),
//: so only a departure from the page itself loses it. `typeof`: the chat
//: file loads lazily.
function chatMidStream() {
  return typeof chatStreaming !== "undefined" && (!!chatStreaming || chatQueue.live.size > 0); // in any chat
}

//: A recording in hand, live or paused, is lost by a reload or a close (its
//: audio is only kept as far as it was sent). Not in `hasUnsavedWork`: a tab
//: switch leaves it running in the dock. `typeof`: meetings.js loads lazily.
function recordingLive() {
  //: And unsent board changes.
  return window.wbInstances?.outbox.size || window.meetingRecordingLive?.();
}

window.addEventListener("beforeunload", (event) => {
  //: A private chat is gone with its tab (chat-private.js), and words in a Settings row's editor (row-edit.js) with a reload.
  const gone = chatConv.private && chatConv.turns.length;
  if (lockedByHand && !recordingLive()) return; //: Lock sealed the words, then loads the page afresh (`lockNow`)
  if (!hasUnsavedWork() && !chatMidStream() && !recordingLive() && !gone && !document.querySelector(".row-editor.is-dirty")) return;
  event.preventDefault();
  event.returnValue = "";
});

//: The same question, asked in the app's own confirm dialog, for a
//: navigation that stays inside the app (a tab press, a back-stack replay,
//: a deep link) rather than one that leaves it. Only when the destination is
//: actually a different tab: re-pressing the tab already on screen is not a
//: departure. Declining leaves `switchTab` before it touches the DOM, so the
//: page in progress is exactly as the person left it.
//: Whether the last question here was answered "stay": a history step
//: that asked for the switch (Back, the history menu, a link) reads this
//: and puts itself back, rather than recording a visit that never happened
//: and opening a note or a board in a tab that is not on screen.
let tabSwitchDeclined = false;
async function confirmLeavingUnsavedWork(name) {
  tabSwitchDeclined = false;
  if (prefs.get("activeTab") === name) return true;
  //: **Only a document can lose words on a tab switch, and it saves first**
  //: (INBOX 711, the owner: asked again and again after Leave, on a
  //: document that read Saved, and "doesnt the document auto save??"). An
  //: open note form stays open in Notes with its words kept (`noteFormDraft`)
  //: and a reload offers them back, like the Capture box, so a switch away
  //: is not a departure; asking about it on every move was the bug. A
  //: document with edits in hand is saved now, and asked about only if
  //: that save fails.
  if (typeof docDirty === "undefined") return true;
  if (!docDirty) {
    //: A document made by a keystroke and then emptied again (dog3d-1026) is
    //: binned on leaving, as it already is on New or opening another.
    await docDropIfUntouched();
    return true;
  }
  await saveDocument({ silent: true }).catch(() => {});
  if (!docDirty) {
    await docDropIfUntouched();
    return true;
  }
  //: The server is gone and the words are kept here until it answers (note-edit-kept.js sends them): nothing to lose, so nothing to ask.
  if (serverUnreachable && prefs.json("doc-edit-drafts", {})?.[currentDoc?.id]) return true;
  const leave = await confirmDialog(
    "Leave without saving?\n\nWhat you were working on here hasn't been saved yet."
  );
  tabSwitchDeclined = !leave;
  return leave;
}

//: The local usage ledger (WORLD_CLASS_PLAN H9; core/usage.py): a tab opened
//: or a palette command run is counted here and sent in one request at most
//: every 30 s, and when the page hides. Feature names only, to this app's own
//: server only; Settings, General, What you use reads it back.
//: A write nobody pressed anything for (the usage count, warming the search
//: model): a failure costs the person nothing they asked for, so it goes to
//: the console rather than a toast (tests/test_silent_mutations.py counts the
//: writes that drop a failure with no trace at all).
function backgroundWriteFailed(error) {
  console.debug("A background write failed:", error);
}
const usageQueue = [];
const usageState = { timer: null };
function usageCount(name) {
  usageQueue.push(name);
  if (!usageState.timer) usageState.timer = setTimeout(usageFlush, 30000);
}
function usageFlush() {
  clearTimeout(usageState.timer);
  usageState.timer = null;
  if (!usageQueue.length || !authToken()) return;
  const features = usageQueue.splice(0, 200);
  //: `readOnly`: the count changes nothing the read cache holds.
  api("/usage", { method: "POST", keepalive: true, silent: true, readOnly: true, body: JSON.stringify({ features }) }).catch(backgroundWriteFailed);
}
document.addEventListener("visibilitychange", () => document.visibilityState === "hidden" && usageFlush());

//: Speculative retrieval (WORLD_CLASS_PLAN H9; `POST /search/warm`): a pause
//: in the Ask box or the chat box sends the words, so the question's vector
//: is made before Enter and the first token comes that much sooner.
const warmState = { timer: null, last: "", focused: false };
//: Focus is the earliest sign a note or a question is coming: a model not
//: yet loaded starts loading then, once a page, under the person's typing
//: (Capture too: the first note is filed and found by the same model).
document.addEventListener("focusin", (event) => {
  const id = event.target?.id;
  if (warmState.focused || !["question", "chat-input", "entry-content"].includes(id) || !authToken()) return;
  warmState.focused = true;
  apiJson("/search/warm", { method: "POST", body: JSON.stringify({ q: "" }), silent: true }).catch(backgroundWriteFailed);
});
document.addEventListener("input", (event) => {
  const box = event.target;
  if (box?.id !== "question" && box?.id !== "chat-input") return;
  clearTimeout(warmState.timer);
  warmState.timer = setTimeout(() => {
    const q = box.value.trim();
    if (q.length >= CLIP_LIMITS.warmMax || q.split(/\s+/).length < 3 || q === warmState.last || !authToken()) return;
    warmState.last = q;
    apiJson("/search/warm", { method: "POST", body: JSON.stringify({ q: clipFor("warm", q) }), silent: true }).catch(backgroundWriteFailed);
  }, 600);
});
