// shortcut-fixed.js: the shortcut sheet's other lists (the keys no one can change, the "t then" rows), opening the
// sheet, and going to a shortcut's row in Settings. Beside shortcut-sheet.js in the reveal bundle.
(() => {
  //: **The keys no one can change**, once: the sheet and Settings each typed this list by hand, and they had
  //: drifted (Settings had nine of the rows, and F2, which can be changed, sat among the sheet's). A token that
  //: is not a key ("/", "to", "click") is drawn as a word.
  const FIXED_KEYS = [
    ["Esc", "Close any dialog, menu, or overlay"],
    ["Ctrl R / F5", "Reload the app"],
    ["Left / Right", "Move between tabs (when a tab is focused)"],
    ["Ctrl Shift Left / Right", "Move the focused tab one place left or right"],
    ["Left / Right", "Move between a formatting toolbar's buttons (Tab reaches the toolbar once)"],
    ["Enter", "Send a chat message, or run the selected command"],
    ["Shift Enter", "New line in the chat box without sending"],
    ["Ctrl Enter", "Save the note you're writing"],
    ["A to Z", "On Chat or Ask, start typing and the box takes it, unless you are in a field or something is open"],
    ["Tab", "Move focus, staying inside an open dialog"],
    ["Esc then Tab", "Leave a note or document box, where Tab indents"],
    ["Alt Up / Down", "Move the focused card one place up or down in its list"],
    ["Alt Shift Up / Down", "On the calendar, make the focused event end a quarter of an hour earlier or later"],
    ["Up / Down / Home / End", "Move through an open menu or list, the command palette and wiki-link suggestions"],
    ["Ctrl A", "Select every row of a list that has ticks (Library, Notes)"],
    ["Esc / Delete", "Clear the selection, or delete what is selected, with the same confirm or Undo as the button"],
    ["Ctrl C", "Copy the focused card; pasting then attaches it in the chat box or places it on a board"],
    ["Left / Right / Up / Down / Home / End", "Move between the Library's cards and rows, and the Web results"],
    ["Shift click", "Tick every row between this one and the last you ticked"],
    ["Ctrl click / Ctrl Space", "Pick a task, goal line or reminder; Shift click picks the run, then Done, Move or Delete"],
  ];

  function renderFixedKeys(list) {
    list.replaceChildren(...FIXED_KEYS.map(([tokens, words]) => {
      const li = document.createElement("li");
      const keys = document.createElement("span");
      keys.className = "shortcut-keys";
      for (const token of tokens.split(" ")) {
        if (keys.childNodes.length) keys.append(" ");
        if (["/", "to", "click"].includes(token)) {
          keys.append(token);
          continue;
        }
        const key = document.createElement("kbd");
        key.textContent = (SHORTCUT_MAC && SHORTCUT_MAC_SYMBOLS[token]) || token;
        keys.append(key);
      }
      const what = document.createElement("span");
      what.textContent = words;
      li.append(keys, what);
      return li;
    }));
  }

  //: **The "t then" rows come from the chord's own tables** (L-world-class-120:
  //: "the sheet must be generated from the table"). They were typed into the
  //: sheet and listed ten of the chord's keys after the tables had grown to
  //: seventeen; `TAB_JUMP_KEYS` and `CHORD_ACTIONS` are what the keyboard and
  //: the chord guide read, so a key added there is on the sheet too. `each`: a row a key, Settings' longer list.
  function renderChordShortcutRows(list, each = false) {
    if (!list || typeof TAB_JUMP_KEYS === "undefined" || typeof CHORD_ACTIONS === "undefined") return;
    const actions = Object.entries(CHORD_ACTIONS);
    let groups = [
      ["Go to", Object.entries(TAB_JUMP_KEYS).sort(([, a], [, b]) => tabBarOrder.names().indexOf(a) - tabBarOrder.names().indexOf(b)).map(([key, tab]) => [key, tab[0].toUpperCase() + tab.slice(1)]).concat(actions.filter(([, a]) => a.group === "go").map(([key, a]) => [key, a.label]))],
      ["Do", actions.filter(([, a]) => a.group !== "go").map(([key, a]) => [key, a.label])],
    ];
    if (each) groups = groups.flatMap(([, rows]) => rows.map((row) => ["", [row]]));
    list.replaceChildren();
    for (const [verb, rows] of groups) {
      const li = document.createElement("li");
      const keys = document.createElement("span");
      keys.className = "shortcut-keys";
      const first = document.createElement("kbd");
      first.textContent = "t";
      keys.append(first, each ? " " : " then ");
      rows.forEach(([key], n) => {
        if (n) keys.append("/");
        const kbd = document.createElement("kbd");
        kbd.textContent = key;
        keys.append(kbd);
      });
      const what = document.createElement("span");
      what.textContent = (verb && `${verb}: `) + rows.map(([, label]) => label).join(" / ");
      li.append(keys, what);
      list.append(li);
    }
  }

  function openShortcuts() {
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

  //: From a setting's key chip to the row that changes those keys, in Settings, Keyboard shortcuts.
  async function openShortcutRow(id, from) {
    //: A chip in the Appearance panel: Settings opens over the page first.
    if (settingsModalOpen()) showSettingsSection("shortcuts");
    else await openSettingsModal("shortcuts");
    //: Words left in the filter would hide the row the chip is for.
    const filter = $("shortcut-list-settings")._listFilter;
    if (filter) filter.input.value = "";
    renderShortcutList();
    const row = document.querySelector(`#shortcut-list-settings [data-shortcut="${id}"]`);
    if (!row) return;
    const fold = row.closest("details");
    if (fold) fold.open = true;
    flashRevealed(row);
    row.querySelector(".shortcut-key").focus({ preventScroll: true });
    if (from) returnToChip(from);
  }

  //: Back to the chip's own pane puts the focus on the chip, where it went to the dialog's Close (L-ui-modernisation-3040).
  function returnToChip(chip) {
    const back = () => {
      //: After the dialog's own focus on arriving has had its turn.
      setTimeout(() => {
        if (!chip.getClientRects().length) return;
        document.removeEventListener("settings-section-shown", back);
        //: The pane may come back with the chip's fold shut, and nothing in a shut fold takes focus.
        for (let fold = chip.closest("details:not([open])"); fold; fold = fold.parentElement.closest("details:not([open])")) fold.open = true;
        chip.focus();
      }, 120);
    };
    document.addEventListener("settings-section-shown", back);
  }

  //: Closed, the sheet's lists were 240 idle nodes; `openShortcuts` draws them again (L676). `closeShortcuts`
  //: announces `sheet-closed` on every path that closes the sheet (the router's and the tour's go through it).
  document.addEventListener("sheet-closed", () => {
    const overlay = $("shortcuts-overlay");
    if (overlay.classList.contains("hidden")) for (const list of overlay.querySelectorAll(".shortcut-list")) list.replaceChildren();
  });
  Object.assign(window, { openShortcutRow, openShortcuts, renderChordShortcutRows, renderFixedKeys });
})();
