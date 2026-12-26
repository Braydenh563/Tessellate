// shortcut-sheet.js: the list of shortcuts a person can change, in the sheet and in Settings, and changing one.
// In the reveal bundle, with shortcut-fixed.js.
(() => {
  // The same list is mounted twice, in the ? overlay and in Settings →
  // Keyboard shortcuts. Rendering both from one function is what keeps them
  // from drifting apart; two copies of this logic is how one of them goes stale.
  const SHORTCUT_LIST_IDS = ["shortcut-list", "shortcut-list-settings"];

  //: Here rather than in start-up code (L-ui-modernisation-8501): only a change made in this sheet saves.
  function saveShortcutOverrides() {
    // Only store what differs from the defaults, so improving a default later
    // reaches everyone who never changed it.
    const overrides = {};
    for (const [id, def] of Object.entries(DEFAULT_SHORTCUTS)) {
      if (shortcuts[id].keys !== def.keys) overrides[id] = shortcuts[id].keys;
    }
    prefs.set(SHORTCUT_STORE, JSON.stringify(overrides));
    restampShortcutHints();
  }

  // While rebinding, this handler runs before everything else and swallows the
  // keypress: otherwise pressing Ctrl+K to rebind it would also open the
  // palette you're trying to move.
  function captureShortcutKey(event) {
    //: Only while the row being changed holds the focus: Settings closed mid-change took the next letter typed anywhere.
    //: Tab and Shift+Tab leave the row as they do anywhere: taken as a chord, they left the keyboard no way off the list.
    const left = event.key === "Tab" || event.target?.closest?.(".shortcut-key")?.closest("[data-shortcut]")?.dataset.shortcut !== capturingShortcut;
    if (left || event.key === "Escape") {
      capturingShortcut = null;
      setShortcutStatus("");
      renderShortcutList();
      return !left;
    }
    const combo = comboFromEvent(event);
    if (!combo) return true; // still holding modifiers
    //: Backspace alone takes the keys away: it is never a shortcut of its own.
    //: A sign typed with Shift is the sign ("!"): a key with a plus in it and no Ctrl or Alt is read by nothing.
    const sign = /^Shift\+([^A-Z])$/.exec(combo)?.[1];
    setShortcutKeys(capturingShortcut, combo === "Backspace" ? "" : sign || combo);
    return true;
  }

  //: Keys that never reach a page, in a browser or in Windows: bound to one, an action could not be pressed.
  const TAKEN_KEYS = new Set(["Ctrl+N", "Ctrl+T", "Ctrl+W", "Ctrl+Shift+T", "Ctrl+Shift+W", "Ctrl+Tab", "Ctrl+Shift+Tab", "Alt+F4", "Alt+Tab", "Alt+Space"]);

  //: Keys that already do something wherever you are, or that nothing here would hear: why not, or "".
  function shortcutRefusal(combo) {
    const said = chordLabel(combo);
    if (TAKEN_KEYS.has(combo)) return `${said} is kept by the browser or Windows and does not reach the app.`;
    if (/^(Enter|Space|Arrow\w+|Home|End|Page\w+)$/.test(combo)) return `${said} presses things and moves about the page. Add Ctrl or Alt to it.`;
    if (combo === "M" || combo === "T") return `${said} begins the jump to another page. Add Ctrl or Alt to it.`;
    return combo.startsWith("Shift+") ? `${said} is not heard on its own. Add Ctrl or Alt to it.` : "";
  }
  //: What a key costs that is taken all the same (L-general-4652).
  const BROWSERS = { F1: "help", F3: "find", F5: "reload", F6: "address bar", F7: "text cursor", F11: "full screen", F12: "developer tools", "Ctrl+R": "reload", "Ctrl+P": "print", "Ctrl+L": "address bar", "Ctrl+H": "history", "Ctrl+J": "downloads", "Ctrl+O": "open a file", "Ctrl+U": "page source" };
  function shortcutCost(combo) {
    if (combo.length === 1) return " A key on its own works only while you are not typing.";
    return BROWSERS[combo] ? ` In Tessellate it no longer does the browser's own job (${BROWSERS[combo]}).` : "";
  }

  //: The one place a binding changes (a press, Remove, back to the default): "" is no keys at all.
  function setShortcutKeys(id, combo) {
    const clash = combo && Object.entries(shortcuts).find(([otherId, def]) => otherId !== id && def.keys === combo);
    const refused = clash ? `${chordLabel(combo)} is already used for "${clash[1].label}".` : combo && combo !== DEFAULT_SHORTCUTS[id]?.keys && shortcutRefusal(combo);
    if (refused) {
      // Refuse rather than silently stealing it, two actions on one key means
      // one of them quietly stops working.
      setShortcutStatusError(true);
      setShortcutStatus(refused);
      return;
    }
    shortcuts[id].keys = combo;
    saveShortcutOverrides();
    capturingShortcut = null;
    setShortcutStatusError(false);
    setShortcutStatus(combo ? `Set to ${chordLabel(combo)}.${shortcutCost(combo)}` : "Keys removed. Press the row's keys to set new ones.");
    renderShortcutList();
  }

  function renderShortcutList() {
    for (const listId of SHORTCUT_LIST_IDS) {
      const list = $(listId);
      if (!list) continue;
      //: The rows are drawn again: a focus inside one goes back to the same row's keys, never to the page.
      const held = document.activeElement?.closest?.(`#${listId} [data-shortcut]`)?.dataset.shortcut;
      buildShortcutList(list);
      if (held) list.querySelector(`[data-shortcut="${held}"] .shortcut-key`).focus();
    }
    for (const list of document.querySelectorAll("[data-fixed-keys]")) renderFixedKeys(list);
    renderChordShortcutRows($("shortcut-list-jump"), true);
  }

  //: The rebindable keys by what they are for: thirty-five rows in one run had
  //: to be read from the top. A key named in no set is drawn under the last.
  const SHORTCUT_SETS = [
    ["Go and find", ["palette", "findAnything", "search", "find", "navigateBack", "navigateForward", "settings", "whiteboard", "help"]],
    ["Capture and write", ["newNote", "quickNote", "todaysNote", "newDocument", "pasteNote", "quickSketch", "recordMeeting", "save", "editorMenu", "takeOffer"]],
    ["Ask", ["newChat", "askAgent", "askAtlas", "inlineAi", "attachNote", "agentMode", "stopAI"]],
    ["Edit, and the app", ["undo", "redo", "selectionActions", "toast", "marginNote", "renameRow", "toggleTheme", "toggleCompanion", "screensaver", "viewBackground", "lanPanel", "forceReload"]],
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
      const said = chordLabel(def.keys) || "No keys";
      combo.textContent = capturing ? "Press keys…" : said;
      if (capturing) combo.classList.add("capturing");
      //: A pencil says the keys are the way to change them (INBOX 1300 C22).
      const pen = document.createElement("i");
      pen.className = `ph ${capturing ? "ph-x" : "ph-pencil-simple"} shortcut-edit`;
      pen.setAttribute("aria-hidden", "true");
      change.append(combo, pen);
      change.title = capturing ? "Cancel" : "Change";
      change.setAttribute(
        "aria-label",
        capturing ? `Cancel changing the shortcut for: ${def.label}` : `Change the shortcut for: ${def.label}, now ${said}`
      );
      change.addEventListener("click", () => {
        capturingShortcut = capturingShortcut === id ? null : id;
        setShortcutStatus(
          capturingShortcut ? "Press the keys you want, Backspace for no keys, or Escape to cancel." : ""
        );
        renderShortcutList();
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
        revert.title = `Back to ${chordLabel(DEFAULT_SHORTCUTS[id].keys)}`;
        revert.setAttribute("aria-label", revert.title);
        revert.addEventListener("click", () => setShortcutKeys(id, DEFAULT_SHORTCUTS[id].keys));
        li.append(revert);
      }
      //: While its keys are being changed the row also offers none at all.
      if (capturing && def.keys) {
        const none = document.createElement("button");
        none.className = "ghost small quiet";
        none.type = "button";
        none.textContent = "Remove keys";
        none.setAttribute("aria-label", `Remove the keys for: ${def.label}`);
        none.addEventListener("click", () => setShortcutKeys(id, ""));
        li.append(none);
      }
      li.append(change);
    }
    //: Thirty-five rows: typed to (row 1643, `listFilter`; the sets' names leave while it is, in the stylesheet).
    listFilter(list, { label: "Filter shortcuts", rows: ":scope > li[data-shortcut]" })?.refresh();
  }
  function saveShortcutOverrides() {
    // Only store what differs from the defaults, so improving a default later
    // reaches everyone who never changed it.
    const overrides = {};
    for (const [id, def] of Object.entries(DEFAULT_SHORTCUTS)) {
      if (shortcuts[id].keys !== def.keys) overrides[id] = shortcuts[id].keys;
    }
    prefs.set(SHORTCUT_STORE, JSON.stringify(overrides));
    restampShortcutHints();
  }

  Object.assign(window, { captureShortcutKey, renderShortcutList });
})();
