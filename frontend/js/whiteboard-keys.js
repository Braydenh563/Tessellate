(() => {
  // whiteboard-keys.js: Home, Shift+Home and Shift+Delete on a board (WHITEBOARD_PLAN, draw.io section 12,
  // "Keyboard shortcuts"). Home goes back to the top left of what is drawn at the zoom you have, Shift+Home
  // resets the view to 100% there, and Shift+Delete clears the words from the selected shapes and connectors
  // and keeps the things themselves. Ctrl+Delete ("delete with connections") is not a key here: Delete already
  // takes a card's or shape's connectors with it (INBOX 537), so the two would do the same thing.
  const PAD = 48;

  //: Where the view sits for zoom `k`: the content's top left (the origin on an empty board, where the first
  //: card lands) a little inside the free canvas's top left.
  function viewAt(k, bounds, free) {
    const x = bounds ? bounds.minX : 0;
    const y = bounds ? bounds.minY : 0;
    return { k, x: free.left + PAD - k * x, y: free.top + PAD - k * y };
  }

  function go(reset) {
    const el = wbInstances.container();
    if (!el) return null;
    const at = viewAt(reset ? 1 : d3.zoomTransform(el).k, wbContentBounds(), wbFreeArea(el));
    d3.select(el).transition().duration(240).call(wbZoom.transform, d3.zoomIdentity.translate(at.x, at.y).scale(at.k));
    wbAnnounce(reset ? "View reset to 100%." : "Back at the top left.");
    return at;
  }

  //: The words a shape or a connector carries. One list, so a later label field joins it here.
  const LABEL_FIELDS = ["label", "label2"];

  //: Shift+Delete: the words off every selected shape and connector, one undo step. Locked and hidden items keep theirs.
  async function clearLabels() {
    const items = [];
    for (const key of wbSelectedKeys()) {
      const [kind, id] = key.split(":");
      if (kind !== "sketch") continue;
      const item = (wbState.sketches || []).find((s) => s.id === Number(id));
      const data = item && wbSketchData(item);
      if (!data || wbItemHidden("sketch", item) || wbIsLocked("sketch", item)) continue;
      if (LABEL_FIELDS.some((f) => typeof data[f] === "string" && data[f])) items.push(item);
    }
    if (!items.length) {
      toast("The selection has no labels to clear.", "info");
      return 0;
    }
    const patch = Object.fromEntries(LABEL_FIELDS.map((f) => [f, undefined]));
    await wbRecordGesture(async () => {
      const rows = [];
      for (const item of items) if (wbSketchSetProps(item, patch)) rows.push({ kind: "sketch", item });
      await wbSaveMany(rows);
    });
    wbScheduleRender();
    const said = `Cleared the label on ${items.length === 1 ? "1 item" : `${items.length} items`}.`;
    wbAnnounce(said);
    toast(said);
    return items.length;
  }

  //: **Repeat last** (the owner's open-work sweep, "repeat the last move, rotate or scale"): the board keeps
  //: the last move, turn or size change as a delta, and the command (Ctrl+Alt+Y; Ctrl+Alt+R is the app's reload)
  //: does it again to whatever is selected now. A repeat does not record itself, so it never drifts.
  let last = null;
  let replaying = false;

  //: Called from the places a move, turn or size change ends. A null or zero delta keeps the one before it.
  //: How far the item under the pointer moved, for Repeat last (whiteboard-keys.js): its box now against the
  //: payload the undo step keeps. Null for a drag that went nowhere or an item that is gone.
  function dragDelta(primary) {
    const before = primary?.before;
    const item = before && wbFindItem(primary.kind, primary.id);
    if (!item) return null;
    let dx = 0, dy = 0;
    if (primary.kind === "sketch") {
      let was = null;
      try { was = wbPathBBox(JSON.parse(before.data).d); } catch { return null; }
      const now = was && wbItemBBox("sketch", item);
      if (!now) return null;
      [dx, dy] = [now.minX - was.minX, now.minY - was.minY];
    } else {
      [dx, dy] = [(item.x || 0) - (before.x || 0), (item.y || 0) - (before.y || 0)];
    }
    return dx || dy ? { kind: "move", dx: Math.round(dx), dy: Math.round(dy) } : null;
  }

  function record(delta) {
    if (replaying || !delta) return;
    if (delta.kind === "move" && !delta.dx && !delta.dy) return;
    if (delta.kind === "turn" && !(delta.deg % 360)) return;
    if (delta.kind === "scale" && !(delta.factor > 0 && Math.abs(delta.factor - 1) > 0.001)) return;
    last = { ...delta };
  }

  //: Says what Repeat last would do, for the menu's disabled reason and the announcement.
  function describe(delta = last) {
    if (!delta) return "";
    if (delta.kind === "move") return `Moved ${Math.round(delta.dx)} across and ${Math.round(delta.dy)} down.`;
    if (delta.kind === "turn") return `Turned ${Math.round(delta.deg)} degrees.`;
    return `${delta.axis === "w" ? "Width" : "Height"} scaled by ${Math.round(delta.factor * 100)}%.`;
  }

  async function repeat() {
    if (!last) {
      toast("Move, turn or resize something first, then repeat it.", "info");
      return false;
    }
    if (!wbSelectedKeys().size) {
      toast("Select something to repeat the last change on.", "info");
      return false;
    }
    const delta = last;
    replaying = true;
    try {
      if (delta.kind === "move") wbNudgeSelection(delta.dx, delta.dy);
      else if (delta.kind === "turn") await wbTurnSelection(delta.deg);
      else {
        const box = wbFmtBox(wbFmtEntries().filter((e) => !wbIsLocked(e.kind, e.item)));
        const size = box && (delta.axis === "w" ? box.maxX - box.minX : box.maxY - box.minY);
        if (size > 0) await wbRecordGesture(() => wbFmtSizeAxis(delta.axis, Math.max(8, Math.round(size * delta.factor))));
      }
    } finally {
      replaying = false;
    }
    wbScheduleRender();
    wbAnnounce(`Repeated. ${describe(delta)}`);
    return true;
  }

  //: True when the key is for the canvas: a board is open (not a map, whose Home and Delete walk the tree),
  //: no field is being typed in and no list, tab row, menu or the tool rail has the focus (they take Home themselves).
  function forCanvas(e, mapToo = false) {
    const view = document.getElementById("library-view-whiteboard");
    if (!view || view.classList.contains("hidden") || (wbIsMap() && !mapToo)) return false;
    const active = document.activeElement;
    const tag = (active?.tagName || "").toLowerCase();
    if (active && (tag === "input" || tag === "textarea" || tag === "select" || active.isContentEditable) && active.offsetParent !== null) return false;
    return !e.target?.closest?.("[role=tablist], [role=listbox], [role=menu], [role=grid], [role=dialog], dialog, #wb-tool-group");
  }

  //: **The keys draw.io has that the board lacked** (WHITEBOARD_PLAN section 11, 2026-11-12). Each command's
  //: own `keys` in `WB_COMMANDS` is the chord, so the palette, the menus and this reader never disagree; a
  //: second chord for a command (`ALSO`) is listed on the help sheet. Taken in the capture phase. draw.io's
  //: Ctrl+Shift+A, E, R and Y stay the app's (Atlas from anywhere, selection actions, record, the companion:
  //: the settings key registry), so select none, select connectors, clear default style and autosize keep no
  //: key, as the plan's table already said for select none (Esc). A key with a meaning of its own when it would do nothing
  //: (Ctrl+R reloads, Ctrl+Shift+Plus zooms) goes on to that meaning unless the command applies.
  const BOUND = ["edit-data", "select-shapes", "turn-90",
    "copy-image", "copy-svg", "copy-size", "paste-size", "copy-data", "paste-data", "clear-waypoints", "enter-group", "font-bigger", "font-smaller",
    "item-link", "branch-line", "edit-tooltip", "comment", "edit-tags", "collapse-frame", "expand-frame", "view-grips", "view-ports", "view-grid", "only-board", "edit-ports"];
  const ALSO = { ungroup: "Ctrl+Shift+U", "leave-group": "Ctrl+Shift+Home" };
  const PASS_WHEN_IDLE = new Set(["turn-90", "font-bigger", "font-smaller", "enter-group", "leave-group", "ungroup", "collapse-frame", "expand-frame", "edit-ports"]);
  //: Words in a chord that name a key's code: the rest is a letter.
  const CODES = { Plus: ["Equal", "NumpadAdd"], Minus: ["Minus", "NumpadSubtract"], Home: ["Home"], End: ["End"], "'": ["Quote"], "\\": ["Backslash", "IntlBackslash"] };

  function chordMatches(e, chord) {
    const parts = chord.split("+");
    const key = parts.pop();
    const mods = new Set(parts);
    if (Boolean(e.ctrlKey || e.metaKey) !== mods.has("Ctrl") || Boolean(e.altKey) !== mods.has("Alt") || Boolean(e.shiftKey) !== mods.has("Shift")) return false;
    if (CODES[key]) return CODES[key].includes(e.code);
    return e.code ? e.code === `Key${key}` : e.key.toLowerCase() === key.toLowerCase();
  }

  //: The command id this keydown is for, or "".
  function commandFor(e) {
    if (!e.code && !e.key) return "";
    const ids = [...BOUND, ...Object.keys(ALSO)];
    //: One chord, two meanings by surface (Alt+Shift+L: a board's item link, a map's branch line).
    const other = wbIsMap() ? "board" : "map";
    for (const id of ids) {
      if (WB_COMMAND_BY_ID.get(id)?.surface === other) continue;
      const chord = ALSO[id] || WB_COMMAND_BY_ID.get(id)?.keys;
      if (chord && chordMatches(e, chord)) return id;
    }
    return "";
  }

  function boardKey(e) {
    const id = commandFor(e);
    const command = id && WB_COMMAND_BY_ID.get(id);
    if (!command || !forCanvas(e, command.surface !== "board") || !wbBoardHasFocus()) return false;
    if (PASS_WHEN_IDLE.has(id) && !wbCommandApplies(command)) return false;
    e.preventDefault();
    e.stopImmediatePropagation();
    wbRunCommand(id);
    return true;
  }

  function onKey(e) {
    if (typeof e.key !== "string") return;
    if ((e.ctrlKey || e.metaKey) && e.altKey && !e.shiftKey && e.key.toLowerCase() === "y" && forCanvas(e)) {
      e.preventDefault();
      e.stopImmediatePropagation();
      repeat();
      return;
    }
    if ((e.ctrlKey || e.metaKey || e.altKey) && boardKey(e)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const home = e.key === "Home";
    const clear = e.key === "Delete" && e.shiftKey;
    if ((!home && !clear) || !forCanvas(e)) return;
    //: Taken before the board's own Delete (which does not look at Shift) and before the browser's scroll.
    e.preventDefault();
    e.stopImmediatePropagation();
    if (home) go(e.shiftKey);
    else clearLabels();
  }
  window.addEventListener("keydown", onKey, true);

  wbFmtState.keys = { viewAt, home: () => go(false), reset: () => go(true), clearLabels, onKey, record, recordDrag: (primary) => record(dragDelta(primary)), repeat, describe, commandFor, canRepeat: () => Boolean(last) };
})();

// Folded in whole from whiteboard-help-sheet.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// the board's help and shortcut sheet (INBOX 566).
// Moved out of whiteboard-commands.js whole for the file size cap (L624); loads right after it.
(() => {
  // --- The board's help and shortcut sheet (INBOX 566) ------------------------
  //
  // The owner: "the whiteboard help popup is still cooked and needs a redesign".
  // The old card was a three-column grid of `label · key` rows set `nowrap`, so
  // a long label ran under its keys and the right column ran out of the card
  // (UX-03, measured). This is the dialog recipe instead: a head with its X and
  // '?', one line, a search field, and sections of rows. A row is a grid of the
  // icon, the words (they wrap first) and a fixed key column whose caps wrap
  // inside it, so nothing can overlap. A row that names a `cmd` takes its words,
  // icon and key from `WB_COMMANDS`, so the sheet cannot drift from the menus.

  //: `cmd` rows read the table; the others are gestures the table has no row
  //: for. `keys` is a list of alternatives, each drawn as one cap.
  const WB_HELP_SECTIONS = [
    { title: "Mind map", surface: "map", rows: [
      { icon: "ph:plus", label: "Add a child, a topic beside it", keys: ["Tab", "Enter"] },
      { icon: "ph:arrow-left", label: "Outdent a branch", keys: ["Shift+Tab"] },
      { cmd: "insert-parent" },
      { cmd: "move-under" },
      { cmd: "branch-line" },
      { icon: "ph:arrows-out-cardinal", label: "Go to the topic drawn that way", keys: ["arrows"] },
      { icon: "ph:pencil-simple", label: "Rename a topic", keys: ["F2", "double-click"] },
      { icon: "ph:trash", label: "Delete the topic and its branch", keys: ["Delete"] },
      { icon: "ph:caret-down", label: "Fold or open a branch", keys: ["C"] },
      { icon: "ph:list-dashes", label: "Show that many levels", keys: ["Alt+1 to 9"] },
      { icon: "ph:plus-circle", label: "Show one more or one less level", keys: ["Alt+=", "Alt+-"] },
      { icon: "ph:crosshair", label: "Focus here, show all again", keys: ["F"] },
      { icon: "ph:dots-three", label: "The topic's whole menu", keys: ["Shift+F10"] },
      { icon: "ph:text-aa", label: "Label a line", keys: ["double-click it"] },
      { icon: "ph:line-segment", label: "Straighten a line", keys: ["double-click its grip"] },
    ] },
    { title: "Tools", surface: "both", rows: [
      { cmd: "tool-select" }, { cmd: "tool-pan" }, { cmd: "tool-lasso" }, { cmd: "tool-pen" },
      { cmd: "tool-highlighter" }, { cmd: "tool-eraser" }, { cmd: "tool-fill" }, { cmd: "tool-line" },
      { cmd: "tool-arrow" }, { cmd: "tool-rect" }, { cmd: "tool-circle" }, { cmd: "tool-triangle" },
      { cmd: "tool-diamond" }, { cmd: "insert-text" }, { cmd: "insert-sticky" }, { cmd: "insert-frame" },
      { cmd: "insert-image" }, { cmd: "tool-connector" }, { cmd: "tool-connector-curved" }, { cmd: "tool-delete" },
    ] },
    { title: "Pan and box select", surface: "both", rows: [
      { icon: "ph:hand", label: "Pan", keys: ["right drag", "two-finger scroll", "one finger on a touch screen"] },
      { icon: "ph:selection", label: "Box select", keys: ["drag empty canvas", "Shift+drag adds"] },
    ] },
    { title: "Move around", surface: "both", rows: [
      { icon: "ph:hand", label: "Pan from anywhere", keys: ["H then drag", "middle drag", "two-finger scroll"] },
      { icon: "ph:arrows-horizontal", label: "Pan sideways", keys: ["Shift+wheel"] },
      { icon: "ph:hand-grabbing", label: "Pan with any tool", keys: ["Space+drag"] },
      { icon: "ph:magnifying-glass-plus", label: "Zoom", keys: ["wheel", "pinch"] },
      { cmd: "zoom-in" }, { cmd: "zoom-out" }, { cmd: "zoom-100" }, { cmd: "zoom-fit", also: ["Shift+1"] }, { cmd: "view-home" }, { cmd: "view-reset" },
      { cmd: "overview" }, { cmd: "find" },
      { icon: "ph:keyboard", label: "Walk the board's items", keys: ["Tab", "Shift+Tab"] },
    ] },
    { title: "Select and edit", surface: "both", rows: [
      { icon: "ph:cursor-click", label: "Add to the selection", keys: ["Shift+click"] },
      { cmd: "select-all" }, { cmd: "select-shapes" }, { cmd: "clear-labels" }, { cmd: "undo" }, { cmd: "redo" },
      { icon: "ph:clipboard", label: "Copy, paste at the pointer", keys: ["Ctrl+C", "Ctrl+V"] },
      { icon: "ph:clipboard-text", label: "Paste text from another app: a list becomes stickies", keys: ["Ctrl+V"] },
      { icon: "ph:note", label: "Next sticky beside this one, while typing in one", keys: ["Ctrl+Enter"] },
      { icon: "ph:keyboard", label: "Place the held text, sticky or frame tool in the view, or edit the selected one", keys: ["Enter"] },
      { cmd: "cut" }, { cmd: "duplicate" },
      { icon: "ph:copy", label: "Copy as you drag", keys: ["Alt+drag"] },
      { cmd: "delete" },
      { icon: "ph:trash", label: "Delete by dropping on the target at the foot (a topic takes its branch)", keys: ["drag"] },
      { icon: "ph:arrows-out-cardinal", label: "Nudge, further", keys: ["arrows", "Shift+arrows"] },
      { icon: "ph:arrows-out-simple", label: "Resize from the top-left corner, 1 px or further", keys: ["Ctrl+arrows", "Ctrl+Shift+arrows"] },
      { cmd: "edit-data" }, { cmd: "copy-data" }, { cmd: "paste-data" }, { cmd: "copy-size" }, { cmd: "paste-size" },
      { cmd: "copy-image" }, { cmd: "copy-svg" }, { cmd: "clear-waypoints" }, { cmd: "turn-90" },
      { cmd: "font-bigger" }, { cmd: "font-smaller" },
      { cmd: "item-link" }, { cmd: "edit-tooltip" }, { cmd: "comment" }, { cmd: "edit-tags" },
      { cmd: "collapse-frame" }, { cmd: "expand-frame" }, { cmd: "view-grips" }, { cmd: "view-ports" }, { cmd: "edit-ports" },
      { cmd: "enter-group" }, { cmd: "leave-group", also: ["Ctrl+Shift+Home"] },
      { icon: "ph:x", label: "Cancel a drag, back to Select", keys: ["Esc"] },
      { icon: "ph:text-t", label: "A text box on the empty board", keys: ["double-click"] },
      { cmd: "text", also: ["F2"] },
      { cmd: "copy-style" }, { cmd: "paste-style" },
      { icon: "ph:dots-three", label: "The item's or the board's menu", keys: ["right-click", "hold"] },
    ] },
    { title: "Arrange", surface: "board", rows: [
      { cmd: "order-forward" }, { cmd: "order-backward" }, { cmd: "order-front" }, { cmd: "order-back" },
      { cmd: "group" }, { cmd: "ungroup", also: ["Ctrl+Shift+U"] }, { cmd: "lock" }, { cmd: "flip-h" }, { cmd: "flip-v" },
      { icon: "ph:lock-simple-open", label: "Unlock everything", keys: ["Ctrl+Shift+L with nothing selected"] },
      { icon: "ph:arrows-left-right", label: "Keep to one axis", keys: ["Shift+drag"] },
      { icon: "ph:corners-out", label: "Keep proportions", keys: ["Shift+corner"] },
      { icon: "ph:arrows-out", label: "Resize from the centre", keys: ["Alt+handle"] },
      { icon: "ph:arrows-in-simple", label: "Fit the box to its text", keys: ["double-click a corner"] },
      { icon: "ph:arrow-clockwise", label: "Rotate, upright again", keys: ["the handle above it", "double-click it"] },
      { icon: "ph:bezier-curve", label: "Bend a line", keys: ["double-click it"] },
      { icon: "ph:text-aa", label: "Label a line", keys: ["select it, Enter"] },
      { icon: "ph:text-aa", label: "Label a shape", keys: ["select it, type"] },
    ] },
    { title: "View", surface: "both", rows: [
      { icon: "ph:presentation", label: "Present (top bar): next frame, end; the page list is in the bar", keys: ["arrows", "Space", "Esc"] },
      { icon: "ph:caret-down", label: "Presenting: hide or show the bar", keys: ["H"] },
      { icon: "ph:keyboard", label: "This sheet", keys: ["?"] },
      { icon: "ph:command", label: "Find any action by name", get keys() { return [shortcutHint("palette")].filter(Boolean); } },
    ] },
  ];

  //: The rows of one section as they read now: a `cmd` row from the table.
  function wbHelpRows(section) {
    return section.rows
      .map((row) => {
        if (!row.cmd) return row;
        const command = WB_COMMAND_BY_ID.get(row.cmd);
        if (!command || !command.keys) return null;
        //: `also`: a second key for the same command (Fit: Ctrl+0 and Shift+1).
        return { icon: command.icon, label: command.label, keys: [command.keys, ...(row.also || [])] };
      })
      .filter(Boolean);
  }

  function wbHelpSections() {
    const map = wbIsMap();
    return WB_HELP_SECTIONS.filter((s) => s.surface === "both" || s.surface === (map ? "map" : "board"));
  }

  //: Draws the sheet, filtered by `query` (words or keys, any order).
  function wbRenderHelpSheet(query = "") {
    const host = document.getElementById("wb-help-sections");
    if (!host) return;
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    const matches = (row) => {
      const text = `${row.label} ${row.keys.join(" ")}`.toLowerCase();
      return words.every((w) => text.includes(w));
    };
    host.replaceChildren();
    let shown = 0;
    for (const section of wbHelpSections()) {
      const rows = wbHelpRows(section).filter(matches);
      if (!rows.length) continue;
      const box = document.createElement("section");
      box.className = "wb-help-section";
      const head = document.createElement("h3");
      head.className = "wb-help-section-head";
      head.textContent = section.title;
      const list = document.createElement("ul");
      list.className = "wb-help-list";
      list.setAttribute("aria-label", section.title);
      for (const row of rows) {
        const li = document.createElement("li");
        li.className = "wb-help-row";
        const icon = document.createElement("i");
        icon.className = `ph ${row.icon.replace(/^ph:/, "ph-")} wb-help-row-icon`;
        icon.setAttribute("aria-hidden", "true");
        const label = document.createElement("span");
        label.className = "wb-help-row-label";
        label.textContent = row.label;
        const keys = document.createElement("span");
        keys.className = "wb-help-row-keys";
        for (const key of row.keys) {
          const kbd = document.createElement("kbd");
          kbd.textContent = chordLabel(key);
          keys.append(kbd);
        }
        li.append(icon, label, keys);
        list.append(li);
        shown += 1;
      }
      box.append(head, list);
      host.append(box);
    }
    document.getElementById("wb-help-none")?.classList.toggle("hidden", shown > 0);
  }

  const wbHelpReturn = { focus: null, fallback: null };

  function wbOpenHelpSheet() {
    const overlay = document.getElementById("wb-help-overlay");
    if (!overlay) return;
    wbHelpReturn.focus = document.activeElement;
    //: A row of the Board menu is hidden once it ran, so the way back is that menu's
    //: own button (BD13), not whatever the browser lands on.
    wbHelpReturn.fallback = wbHelpReturn.focus?.closest?.(".wb-board-menu-wrap")?.querySelector("[data-wb-menu-toggle]") || document.getElementById("wb-help-open");
    const search = document.getElementById("wb-help-search");
    if (search) search.value = "";
    wbRenderHelpSheet("");
    overlay.classList.remove("hidden");
    document.getElementById("wb-help-sections")?.scrollTo?.(0, 0);
    search?.focus();
  }

  function wbCloseHelpSheet() {
    const overlay = document.getElementById("wb-help-overlay");
    if (!overlay || overlay.classList.contains("hidden")) return;
    overlay.classList.add("hidden");
    const back = wbHelpReturn.focus;
    const fallback = wbHelpReturn.fallback;
    wbHelpReturn.focus = null;
    wbHelpReturn.fallback = null;
    focusBackTo(back, fallback);
  }
  //: Wired once, when this file arrives with the Library bundle.
  onDomReady(() => {
    const overlay = document.getElementById("wb-help-overlay");
    if (!overlay) return;
    document.getElementById("wb-help-close")?.addEventListener("click", wbCloseHelpSheet);
    document.getElementById("wb-help-search")?.addEventListener("input", (e) => wbRenderHelpSheet(e.target.value));
    wireBackdropClose(overlay, wbCloseHelpSheet);
    //: Escape closes the sheet and nothing behind it (the board would drop its
    //: selection on the same key otherwise); a first Escape in a typed search
    //: clears the search instead.
    overlay.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      e.preventDefault();
      e.stopPropagation();
      const search = document.getElementById("wb-help-search");
      if (search && search.value && document.activeElement === search) {
        search.value = "";
        wbRenderHelpSheet("");
        return;
      }
      wbCloseHelpSheet();
    });
  });
  Object.assign(window, { wbOpenHelpSheet });
})();

(() => {
  // The tool rail's keys (`wbFmtState.toolbar`): the rail is a few tab stops, not forty (L269, DESIGN.md "A toolbar of many tools").
  // Each labelled section of `#wb-tool-group` (Move, Add, Shapes and links, Draw, Edit, More) is one stop: Tab
  // lands on the section's current tool (the one last focused, else the one in hand, else the first), the arrows walk the
  // tools of that section, Home and End jump to its first and last, and Tab leaves for the next section. Only buttons
  // rove; a colour field, slider or select in a section keeps its own tab stop and its own arrow keys. The shapes list
  // (`.wb-shape-menu`) is a menu with its own keys and is left alone.
  //: Pure: which of `count` tools a key lands on, or -1 for a key that is not ours. `from` is the focused index. Left
  //: and Right always walk (the rail is a row); Up and Down walk only in a column (the side dock), and wrap round.
  function step(count, from, key, vertical) {
    if (count < 1 || from < 0) return -1;
    if (key === "Home") return 0;
    if (key === "End") return count - 1;
    const next = key === "ArrowRight" || (vertical && key === "ArrowDown");
    const back = key === "ArrowLeft" || (vertical && key === "ArrowUp");
    if (next) return (from + 1) % count;
    if (back) return (from - 1 + count) % count;
    return -1;
  }

  //: The roving tools of one section: its buttons that are on screen, outside the shapes list.
  const toolsOf = (section) => [...section.querySelectorAll("button")].filter((b) => !b.closest(".wb-shape-menu") && b.getClientRects().length > 0);

  //: Which tool of the section holds the tab stop: the last one focused, else the one in hand, else the first.
  function currentOf(section, tools) {
    return tools.find((b) => b === section._rovingLast) || tools.find((b) => b.classList.contains("active")) || tools[0];
  }

  function sync(group) {
    for (const section of group.querySelectorAll(".wb-tool-section")) {
      const tools = toolsOf(section);
      const keep = currentOf(section, tools);
      for (const button of section.querySelectorAll("button")) button.tabIndex = button === keep ? 0 : -1;
    }
  }

  onSurface("board", () => {
    const group = document.getElementById("wb-tool-group");
    if (!group || group._rovingWired) return;
    group._rovingWired = true;
    let queued = false;
    const later = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; sync(group); });
    };
    //: A tool coming or going (the Map and Layout sections follow the board's kind) and the tool in hand changing both
    //: show up as class, hidden or style changes; tabindex is not watched, so the sync does not wake itself.
    new MutationObserver(later).observe(group, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "hidden", "style"] });
    group.addEventListener("focusin", (e) => {
      const section = e.target.closest?.(".wb-tool-section");
      if (!section || !(e.target instanceof HTMLButtonElement) || e.target.closest(".wb-shape-menu")) return;
      section._rovingLast = e.target;
      sync(group);
    });
    group.addEventListener("keydown", (e) => {
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
      const button = e.target.closest?.("button");
      const section = button?.closest(".wb-tool-section");
      if (!section || button.closest(".wb-shape-menu")) return;
      const vertical = document.getElementById("wb-tools-panel")?.dataset.dock === "side";
      const tools = toolsOf(section);
      const to = step(tools.length, tools.indexOf(button), e.key, vertical);
      if (to < 0) return;
      e.preventDefault();
      e.stopPropagation();
      tools[to].focus();
    });
    sync(group);
  });

  wbFmtState.toolbar = { step, toolsOf, currentOf, sync };
})();
