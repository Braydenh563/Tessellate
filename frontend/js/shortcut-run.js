// shortcut-run.js: what a keyboard shortcut does when it fires, and the Reset and status-line helpers of the shortcuts list.
// Moved out of settings-wiring.js (L-world-class-914) for the boot gzip budget. Loaded by the `shortcutRun` bundle (lazy-entries.js), warmed three seconds after boot; `runShortcut`, `resetShortcuts`, `setShortcutStatus` and `setShortcutStatusError` are `installStandIns` stand-ins there, so a chord pressed before it arrives loads it first. The key matching (`matchesShortcut`, `captureShortcutKey`) stays in settings-wiring.js: it must answer inside the keydown.

// Open the selection menu from the keyboard, for a Shift+Arrow selection:
// otherwise the menu needed a pointer. Out of selection.js (a boot file): its one caller is here.
function openSelectionMenuFromKeyboard() {
  syncSelectionPopup();
  if (!selectionPopupText) {
    toast("Select some text first, then press this again.");
    return;
  }
  const opener = selectionPopupEl?.querySelector("[aria-haspopup]");
  const menu = selectionPopupEl?.querySelector(".action-menu");
  if (!opener || !menu) return;
  openActionMenu(menu, opener);
  clampSelectionMenu(menu);
}

function runShortcut(id, keys) {
  //: **A menu over a note's edit box is still that note** (L-documents-9300): a writing check or an autocorrect menu holds
  //: the focus, so Ctrl+F missed the editor's own keys and searched the page. `data-note-finds` marks the boxes with a Find.
  function findInMenuEditor() {
    const menu = document.activeElement?.closest?.(".action-menu");
    const opener = menu && (menu._escapedOpener || menu.parentElement?.querySelector("[aria-haspopup]"));
    const box = opener?._returnFocusTo?.closest?.("[data-note-finds]");
    const view = box && window.CM6?.view.EditorView.findFromDOM(box);
    if (!view) return false;
    closeActionMenus();
    window.CM6.search.openSearchPanel(view);
    return true;
  }

  const actions = {
    //: Handed to editor.js, which owns the menu and knows which surfaces have
    //: one. It answers false when nothing editable has focus, and then this
    //: does nothing rather than inserting a slash into whatever is there.
    //: With nothing being written the same chord is the command bar (`openCommandBar`, palette.js).
    editorMenu: () => {
      if (!editorOpenMenuByShortcut()) openCommandBar();
    },
    palette: () => openPalette({ toggle: true }),
    findAnything: () => {
      //: Ctrl+P is the key everyone prints with: on an open document it opens "Print or export", and nothing is
      //: printed unasked (L-general-4639). Only the chord: the buttons that find still find.
      if (keys === DEFAULT_SHORTCUTS.findAnything.keys && !$("tab-documents").classList.contains("hidden") && typeof currentDoc !== "undefined" && currentDoc) return $("doc-export-pdf").click();
      const overlay = $("finder-overlay");
      if (overlay?.classList.contains("hidden")) openFinder();
      else closeFinder();
    },
    //: The page's own box where it has one (the graph's highlight), else Notes'. The focus waits for
    //: the switch: asked before it, the field was still hidden and the caret went nowhere (audit a3).
    search: async () => {
      const tab = prefs.get("activeTab", null);
      if (tab === "chat") return $("chat-input").focus();
      if (tab === "graph") return $("graph-search").focus();
      if (tab === "timeline") return $("timeline-search").focus();
      await switchTab("notes");
      showNotesSection("browse");
      $("note-search").focus();
    },
    //: On a board, "?" is the board's own sheet (INBOX 566); everywhere else
    //: the app's.
    help: () => {
      if (typeof wbCommandsLive === "function" && wbCommandsLive() && typeof wbOpenHelpSheet === "function") wbOpenHelpSheet();
      else openShortcuts();
    },
    newNote: () => startNewNote(),
    quickNote: () => openQuickNote(),
    pasteNote: () => pasteClipboardAsNote(),
    newDocument: () => {
      switchTab("documents");
      createDocument();
    },
    todaysNote: () => openTodaysPage(),
    toggleCompanion: () => {
      if (typeof nameMarkBuddyToggle === "function") nameMarkBuddyToggle();
    },
    screensaver: () => screensaverDo("start"),
    viewBackground: () => screensaverDo("view"),
    recordMeeting: openMeetingRecorder,
    forceReload: forceReloadApp,
    toggleTheme,
    undo: performUndo,
    redo: performRedo,
    selectionActions: openSelectionMenuFromKeyboard,
    // Ctrl+S means "save what I am editing", and which editor that is depends
    // on the tab. Documents already autosave, so there it is an explicit
    // checkpoint rather than the only way the text survives.
    //: `saveWhatIsInFront` rather than this two-line dispatch. It knew about
    //: Documents and Capture only, so with the Settings modal open Ctrl+S ran
    //: `saveEntry()` on the note composer behind it, and the settings-aware
    //: code written for INBOX 74 sat unreachable further down the same keydown
    //: handler. See that function for the measurement.
    save: () => saveWhatIsInFront(),
    // Same "which surface depends on the tab" dispatch as `save` above.
    // The Documents tab keeps its own, more capable find-and-replace
    // (the editor's search panel), it can see inside the editor's own text,
    // which no generic DOM search can. Everywhere else opens the global
    // one below, scoped to whichever tab-page is currently visible.
    //: Settings open in front of Documents is Settings' own search (`openGlobalFind` sends it there), never the editor behind it.
    find: () => {
      if (findInMenuEditor()) return;
      if (prefs.get("activeTab", null) === "documents" && $("settings-modal")?.classList.contains("hidden")) toggleDocFindBar(true);
      else openGlobalFind();
    },
    //: Acts on whichever editing surface has focus, which is the only sane
    //: reading of "write here": the document textarea, or one live-view
    //: paragraph. `inlineAiOpen` refuses (with a toast) anywhere else rather
    //: than opening a bar whose submit could not work.
    inlineAi: () => {
      //: The surface, not a `<textarea>`: the document editor is the engine,
      //: and a textarea-only test made Ctrl+J do nothing there (measured).
      //: No guards: this file is a lazy bundle, and editor.js and
      //: editor-inline-ai.js are boot scripts, loaded before it can be.
      const surface = editorSurfaceFor(document.activeElement);
      if (surface && isEditorSurface(surface)) inlineAiOpen(surface);
    },
    newChat: async () => {
      await switchTab("chat");
      newChatConversation();
      $("chat-input")?.focus();
    },
    // The one shortcut whose whole value is being reachable in a hurry: a
    // local model three minutes into the wrong answer is the moment nobody
    // wants to go looking for a button.
    stopAI: () => {
      if ($("stop-btn")?.offsetParent || !chatController) return stopAnswer(); // Ask's, on screen or the only one
      chatQueue.held = true; // as Stop and Escape: the queue waits
      chatController.abort();
    },
    agentMode: () => {
      switchTab("chat");
      const toggle = $("tools-toggle");
      if (!toggle) return;
      toggle.checked = !toggle.checked;
      toggle.dispatchEvent(new Event("change", { bubbles: true }));
    },
    quickSketch: openSketch,
    askAgent: toggleAgentPalette,
    askAtlas: () => askAtlasAbout(""),
    whiteboard: () => switchTab("whiteboard"),
    settings: () => openSettingsModal(),
    attachNote: () => {
      switchTab("chat");
      openNotePicker();
    },
    lanPanel: () => openLanPanel(),
    //: The newest notice's first button, and back again; with none on screen, the panel that keeps them.
    toast: () => {
      if (!globalThis.toastPlace?.go()) $("notif-btn").click();
    },
    marginNote: () => globalThis.marginGo?.(),
    //: The offer answers it itself, in the capture phase (name-offer.js), and the global loop passes it by.
    takeOffer: () => {},
    // Same call the status bar's own Back/Forward buttons already make.
    navigateBack: () => stepTabHistory(-1),
    navigateForward: () => stepTabHistory(1),
    renameRow: () => {
      const host = document.activeElement instanceof Element ? document.activeElement.closest(ROW_MENU_HOSTS) : null;
      host?.querySelector(".menu-wrap")?.rowMenu?.items.find((it) => /^ph:\S+ Rename\b/.test(it.label || ""))?.run();
    },
  };
  actions[id]?.();
}

//: Lists the shortcuts whose keys were changed; any of them can be kept.
async function resetShortcuts() {
  const put = (map) => {
    if (Object.keys(map).length) prefs.setJSON(SHORTCUT_STORE, map);
    else prefs.remove(SHORTCUT_STORE);
    shortcuts = loadShortcuts();
    restampShortcutHints();
    //: The list is built by reveal-targets.js, a lazy file the Settings button can beat.
    renderShortcutList();
  };
  const changed = Object.entries(DEFAULT_SHORTCUTS).filter(([id, def]) => shortcuts[id].keys !== def.keys);
  const items = changed.map(([id, def]) => ({
    key: id,
    label: def.label,
    detail: `${chordLabel(shortcuts[id].keys) || "No key"}, back to ${chordLabel(def.keys) || "no key"}`,
  }));
  const picked = await askReset("Reset shortcuts", items, { same: "Every shortcut is already on its usual keys." });
  if (!picked) return;
  const was = prefs.json(SHORTCUT_STORE, {});
  put(Object.fromEntries(Object.entries(was).filter(([id]) => !picked.includes(id))));
  //: A kept change may sit on the keys a reset one went back to; it is said, not guessed at.
  const clash = picked.flatMap((id) => Object.values(shortcuts).filter((other) => other !== shortcuts[id] && other.keys && other.keys === shortcuts[id].keys));
  const note = clash.length ? ` ${clash[0].label} now shares ${chordLabel(clash[0].keys)} with another: change one of the two.` : "";
  toast(`Shortcuts reset.${note}`, false, { action: ["Undo", () => put(was)] });
}

const SHORTCUT_STATUS_IDS = ["shortcut-status", "shortcut-status-settings"];

function setShortcutStatus(text) {
  for (const id of SHORTCUT_STATUS_IDS) {
    const el = $(id);
    if (el) el.textContent = text;
  }
}

function setShortcutStatusError(isError) {
  for (const id of SHORTCUT_STATUS_IDS) {
    $(id)?.classList.toggle("error", isError);
  }
}

//: Something was chosen for the screensaver, so it may have to start in the open app: this file is fetched soon after boot.
if (prefs.has("screensaver")) screensaverDo("arm");
