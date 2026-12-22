// shortcut-sheet.js: the keyboard shortcut sheet: its lists, rebinding a key, and opening it.
// Moved out of reveal-targets.js whole for the file size cap (L624); loads right after it in the reveal bundle.
(() => {
  //: Moved here from settings-wiring.js and spaces-find.js (the boot gzip budget): the
  //: shortcut sheet and the New space dialog open only by a click or a chord, through
  //: stand-ins (lazy-entries.js) and the rows above.
  function renderShortcutList() {
    for (const listId of SHORTCUT_LIST_IDS) {
      const list = $(listId);
      if (list) buildShortcutList(list);
    }
  }

  //: Keys that never reach a page, in a browser or in Windows: bound to one, an action could not be pressed.
  const TAKEN_KEYS = new Set(["Ctrl+N", "Ctrl+T", "Ctrl+W", "Ctrl+Shift+T", "Ctrl+Shift+W", "Ctrl+Tab", "Ctrl+Shift+Tab", "Alt+F4", "Alt+Tab", "Alt+Space"]);

  //: While rebinding, this runs before everything else and swallows the keypress: otherwise pressing Ctrl+K to rebind
  //: it would also open the palette you're trying to move. Delete leaves the action with no key.
  function captureShortcutKey(event) {
    //: Only while the row being changed holds the focus: Settings closed mid-change took the next letter typed anywhere.
    const left = event.target?.closest?.(".shortcut-key")?.closest("[data-shortcut]")?.dataset.shortcut !== capturingShortcut;
    if (left || event.key === "Escape") {
      capturingShortcut = null;
      setShortcutStatus("");
      renderShortcutList();
      return !left;
    }
    const combo = comboFromEvent(event);
    if (!combo) return true; // still holding modifiers
    const cleared = combo === "Delete" || combo === "Backspace";
    const clash = Object.entries(shortcuts).find(([otherId, def]) => otherId !== capturingShortcut && def.keys === combo);
    if (clash || TAKEN_KEYS.has(combo)) {
      // Refuse rather than silently stealing it, two actions on one key means
      // one of them quietly stops working.
      setShortcutStatusError(true);
      setShortcutStatus(clash ? `${combo} is already used for "${clash[1].label}".` : `${combo} is kept by the browser or Windows and does not reach the app.`);
      return true;
    }
    const { label } = shortcuts[capturingShortcut];
    shortcuts[capturingShortcut].keys = cleared ? "" : combo;
    saveShortcutOverrides();
    capturingShortcut = null;
    setShortcutStatusError(false);
    setShortcutStatus(cleared ? `No key for: ${label}.` : `Set to ${combo}.`);
    renderShortcutList();
    return true;
  }

  //: The rebindable keys by what they are for: thirty-five rows in one run had
  //: to be read from the top. A key named in no set is drawn under the last.
  const SHORTCUT_SETS = [
    ["Go and find", ["palette", "findAnything", "search", "find", "navigateBack", "navigateForward", "settings", "whiteboard", "help"]],
    ["Capture and write", ["newNote", "quickNote", "todaysNote", "newDocument", "pasteNote", "quickSketch", "recordMeeting", "save", "editorMenu"]],
    ["Ask", ["newChat", "askAgent", "askAtlas", "inlineAi", "attachNote", "agentMode", "stopAI"]],
    ["Edit, and the app", ["undo", "redo", "selectionActions", "renameRow", "toggleTheme", "toggleCompanion", "screensaver", "lanPanel", "forceReload"]],
  ];

  function shortcutsInSets() {
    const named = new Set(SHORTCUT_SETS.flatMap(([, ids]) => ids));
    const rest = Object.keys(shortcuts).filter((id) => !named.has(id));
    return SHORTCUT_SETS.map(([title, ids], n) => [title, n === SHORTCUT_SETS.length - 1 ? [...ids, ...rest] : ids]);
  }

  //: **The key chip is the button** (INBOX 810, Row actions): a column of
  //: thirty-one bordered "Change" buttons was the heaviest thing in the pane,
  //: louder than the keys it changes. Pressing the keys starts the rebind and
  //: pressing them again cancels it; its title says which ("Change" or
  //: "Cancel"), and the back-to-default is a quiet icon after the words.
  function buildShortcutList(list) {
    list.replaceChildren();
    const ids = shortcutsInSets().flatMap(([title, set]) => [{ title }, ...set]);
    for (const id of ids) {
      const li = document.createElement("li");
      list.appendChild(li);
      if (id.title) {
        li.className = "shortcut-group";
        const head = document.createElement("h3");
        head.textContent = id.title;
        li.append(head);
        continue;
      }
      const def = shortcuts[id];
      const capturing = capturingShortcut === id;
      const change = document.createElement("button");
      change.className = "ghost small quiet shortcut-key";
      change.type = "button";
      const combo = document.createElement("kbd");
      combo.textContent = capturing ? "Press keys…" : def.keys.replace("Arrow", "") || "No key";
      combo.classList.toggle("muted", !capturing && !def.keys);
      if (capturing) combo.classList.add("capturing");
      //: A pencil says the keys are the way to change them (INBOX 1300 C22).
      const pen = document.createElement("i");
      pen.className = `ph ${capturing ? "ph-x" : "ph-pencil-simple"} shortcut-edit`;
      pen.setAttribute("aria-hidden", "true");
      change.append(combo, pen);
      change.title = capturing ? "Cancel" : "Change";
      change.setAttribute(
        "aria-label",
        capturing ? `Cancel changing the shortcut for: ${def.label}` : `Change the shortcut for: ${def.label}, now ${def.keys || "no key"}`
      );
      change.addEventListener("click", () => {
        capturingShortcut = capturingShortcut === id ? null : id;
        setShortcutStatus(
          capturingShortcut ? "Press the keys you want, Delete for no key, or Escape to cancel." : ""
        );
        renderShortcutList();
        //: The list was redrawn: the focus goes back to the same row's keys.
        list.querySelector(`[data-shortcut="${id}"] .shortcut-key`)?.focus();
      });

      const label = document.createElement("span");
      label.textContent = def.label;
      li.dataset.shortcut = id;
      li.append(label);

      // Only offer "default" when it isn't already the default.
      const changed = def.keys !== DEFAULT_SHORTCUTS[id].keys;
      if (changed) {
        const revert = document.createElement("button");
        revert.className = "ghost small quiet icon-only";
        revert.type = "button";
        setLabel(revert, "ph:arrow-counter-clockwise");
        revert.title = `Back to ${DEFAULT_SHORTCUTS[id].keys}`;
        revert.setAttribute("aria-label", revert.title);
        revert.addEventListener("click", () => {
          const taken = Object.values(shortcuts).find((other) => other !== def && other.keys === DEFAULT_SHORTCUTS[id].keys);
          setShortcutStatusError(Boolean(taken));
          setShortcutStatus(taken ? `${taken.keys} is already used for "${taken.label}".` : "");
          if (taken) return;
          shortcuts[id].keys = DEFAULT_SHORTCUTS[id].keys;
          saveShortcutOverrides();
          renderShortcutList();
        });
        li.append(revert);
      }
      li.append(change);
    }
    //: Thirty-five rows: typed to (row 1643, `listFilter`; the sets' names leave while it is, in the stylesheet).
    listFilter(list, { label: "Filter shortcuts", rows: ":scope > li[data-shortcut]" })?.refresh();
  }

  function openShortcuts() {
    //: **The "t then" rows come from the chord's own tables** (L-world-class-120:
    //: "the sheet must be generated from the table"). They were typed into the
    //: sheet and listed ten of the chord's keys after the tables had grown to
    //: seventeen; `TAB_JUMP_KEYS` and `CHORD_ACTIONS` are what the keyboard and
    //: the chord guide read, so a key added there is on the sheet too.
    function renderChordShortcutRows(list) {
      if (!list || typeof TAB_JUMP_KEYS === "undefined" || typeof CHORD_ACTIONS === "undefined") return;
      const actions = Object.entries(CHORD_ACTIONS);
      const groups = [
        ["Go to", Object.entries(TAB_JUMP_KEYS).map(([key, tab]) => [key, tab[0].toUpperCase() + tab.slice(1)]).concat(actions.filter(([, a]) => a.group === "go").map(([key, a]) => [key, a.label]))],
        ["Do", actions.filter(([, a]) => a.group !== "go").map(([key, a]) => [key, a.label])],
      ];
      list.replaceChildren();
      for (const [verb, rows] of groups) {
        const li = document.createElement("li");
        const keys = document.createElement("span");
        keys.className = "shortcut-keys";
        const first = document.createElement("kbd");
        first.textContent = "t";
        keys.append(first, " then ");
        rows.forEach(([key], n) => {
          if (n) keys.append("/");
          const kbd = document.createElement("kbd");
          kbd.textContent = key;
          keys.append(kbd);
        });
        const what = document.createElement("span");
        what.textContent = `${verb}: ${rows.map(([, label]) => label).join(" / ")}`;
        li.append(keys, what);
        list.append(li);
      }
    }

    surfaceBuild("shortcuts");
    capturingShortcut = null;
    setShortcutStatus("");
    renderShortcutList();
    //: **The editor's rows come from the editor's own table**
    //: (DOCUMENTS_PLAN Phase 4 item 4: "a `?` shortcut sheet generated from the
    //: same table so the two cannot disagree"). documents.js is lazily loaded,
    //: so the section says where its contents are rather than sitting empty
    //: when this dialog is opened before that bundle has ever been fetched.
    renderChordShortcutRows($("shortcut-list-chord"));
    ensureModule("appPalette").then(() => renderToolShortcutList($("shortcut-list-tools")));
    const editorList = $("shortcut-list-documents");
    const editorNote = $("shortcut-list-documents-note");
    if (editorList && typeof renderDocShortcutSheet === "function") {
      renderDocShortcutSheet(editorList);
      editorNote?.classList.add("hidden");
    } else if (editorNote) {
      editorNote.classList.remove("hidden");
    }
    //: The board's rows, from the board's own table (whiteboard-commands.js),
    //: and the section scrolled into view when "?" was pressed on a board.
    const boardList = $("shortcut-list-whiteboard");
    const boardNote = $("shortcut-list-whiteboard-note");
    const onBoard = typeof wbCommandsLive === "function" && wbCommandsLive();
    if (boardList && typeof renderWbShortcutSheet === "function") {
      renderWbShortcutSheet(boardList);
      boardNote?.classList.add("hidden");
    } else if (boardNote) {
      boardNote.classList.remove("hidden");
    }
    //: Audit 1028 S58: what opened the sheet gets focus back when it closes.
    const overlay = $("shortcuts-overlay");
    if (overlay.classList.contains("hidden")) overlay.returnFocus = document.activeElement;
    overlay.classList.remove("hidden");
    if (onBoard) $("shortcut-head-whiteboard")?.scrollIntoView({ block: "start" });
    $("shortcuts-close").focus();
  }

  //: Closed, the sheet's lists were 240 idle nodes; `openShortcuts` draws them again (L676). `closeShortcuts`
  //: announces `sheet-closed` on every path that closes the sheet (the router's and the tour's go through it).
  document.addEventListener("sheet-closed", () => {
    const overlay = $("shortcuts-overlay");
    if (overlay.classList.contains("hidden")) for (const list of overlay.querySelectorAll(".shortcut-list")) list.replaceChildren();
  });
  Object.assign(window, { captureShortcutKey, openShortcuts, renderShortcutList });
})();
