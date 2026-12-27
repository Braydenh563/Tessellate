// palette-notes.js: the palette's rows for the note in hand, the chat in view,
// Tidy, tags and categories (`notesPaletteCommands`, `chatPaletteRows`, INBOX
// 432), moved out of app-palette.js for the file size ratchet (L624). The
// appPalette bundle loads this file first; app-palette.js reads both through
// `PaletteKit`. `paletteLater` is palette.js's, at boot.

(() => {
  window.PaletteKit = window.PaletteKit || { state: {} };
  const kit = window.PaletteKit;

  //: The chat menu's Rename had no palette command (L-world-class-876): offered while Chat is the tab.
  function chatPaletteRows() {
    if (prefs.get("activeTab", null) !== "chat" || !chatConv) return [];
    return [{
      group: "This chat",
      label: "ph:pencil-simple Rename this chat",
      about: "Give the chat a title of your own.",
      keywords: "rename title name conversation",
      run: paletteLater(() => renameCurrentConversation()),
    }];
  }

  function notesPaletteCommands(query = "") {
    const rows = [];
    const ids = paletteNotesInHand();
    if (ids.length) {
      const one = ids.length === 1 ? allEntries.find((e) => e.id === ids[0]) : null;
      rows.push({
        group: "This note",
        label: `ph:folder-open Move ${one ? "note" : "notes"} to category`,
        about: one ? `Now in ${one.category}.` : `${ids.length} selected notes.`,
        run: paletteLater(() => chooseNoteCategory(ids, one?.category || "")),
      });
      rows.push({
        group: "This note",
        label: `ph:tag Add or remove tags on ${one ? "this note" : "these notes"}`,
        about: one ? `${one.tags.length ? one.tags.map((t) => `#${t}`).join(" ") : "No tags yet."}` : `${ids.length} selected notes.`,
        run: paletteLater(() => openBulkTags(ids)),
      });
    }
    //: The two note menu rows the palette lacked (L693): a note in hand, and
    //: not a private one, can be chatted about or filed by Atlas from here.
    const held = ids.length === 1 ? allEntries.find((e) => e.id === ids[0]) : null;
    if (held) {
      if (atlasMayRead(held)) rows.push({
        group: "This note",
        label: "ph:chat-circle Ask Atlas about this note",
        about: "Start a chat about this note and what it connects to.",
        keywords: "chat about talk discuss",
        run: paletteLater(() => ensureModule("entryMenu").then((ok) => ok && askAtlasAboutNote(held))),
      });
      if (!held.is_private) {
        rows.push({
          group: "This note",
          label: "ph:sparkle Tag and file with Atlas",
          about: "Atlas re-reads the note, suggests tags and links, and may refile it.",
          keywords: "file it refile tag atlas",
          run: paletteLater(() => reevaluateEntry(held)),
        });
      }
    }
    //: Tidy (INBOX 691): the reviews, and two of them by name.
    rows.push({
      group: "Notes",
      label: "ph:broom Tidy notes, links and tags",
      about: "Weak links, stray tags, notes without a category, duplicates, old reminders. No AI needed.",
      run: paletteLater(() => openTidySheet()),
    });
    rows.push({
      group: "Notes",
      label: "ph:folders Sort unfiled notes into categories",
      about: "Groups notes without a category, names each group and files what you tick. No AI needed.", keywords: "organise organize group file uncategorised",
      run: paletteLater(() => openTidySheet("shelves")),
    });
    rows.push({
      group: "Notes",
      label: "ph:link Name link reasons",
      about: "Say what two linked notes share instead of “similar in meaning”.",
      run: paletteLater(() => openTidySheet("link-reasons")),
    });
    rows.push({
      group: "Notes",
      label: "ph:copy-simple Find duplicate notes",
      about: "Notes that say much the same thing, merged into one.",
      run: paletteLater(() => openTidySheet("duplicates")),
    });
    rows.push({
      group: "Tags",
      label: "ph:hash Manage tags",
      about: "Rename, merge or remove tags across every note.",
      run: paletteLater(() => openTagsSheet()),
    });
    rows.push({
      group: "Categories",
      label: "ph:sliders-horizontal Manage categories",
      about: "Rename, merge, split or delete categories.",
      run: paletteLater(() => openManageCategories()),
    });
    if (!query) return rows;
    return rows.concat(notesPaletteNamed(query));
  }

  //: What the typed words may name: every category, and the tags a "#" starts.
  function notesPaletteNamed(query) {
    const rows = [];
    const counts = new Map();
    for (const e of allEntries) if (!e.is_draft) counts.set(e.category, (counts.get(e.category) || 0) + 1);
    for (const [name, n] of [...counts].sort((a, b) => a[0].localeCompare(b[0]))) {
      rows.push({
        group: "Categories",
        label: `ph:folder Go to category: ${name}`,
        category: name,
        about: `${n} ${n === 1 ? "note" : "notes"}`,
        run: paletteLater(() => paletteGoToCategory(name)),
      });
    }
    if (query.startsWith("#")) {
      const typed = query.slice(1).trim();
      const tags = [...new Set(allEntries.flatMap((e) => e.tags || []))]
        .filter((t) => !/\s/.test(t) && t.toLowerCase().startsWith(typed))
        .sort()
        .slice(0, 6);
      if (typed && !/\s/.test(typed) && !tags.some((t) => t.toLowerCase() === typed)) tags.push(typed);
      for (const tag of tags) {
        rows.push({ group: "Tags", label: `ph:tag Show notes tagged #${tag}`, run: paletteLater(() => filterNotesByTag(tag)) });
      }
    }
    return rows;
  }

  //: The note the palette was opened over: the phone's note page, the inline
  //: edit, the batch selection, or the row that had the focus.
  function paletteNotesInHand() {
    if (selectMode && selectedIds.size) return [...selectedIds];
    const row = overlayReturnFocus?.closest?.("#entry-list li[data-id]");
    const id = notePageOpenId || appState.get("note") || Number(row?.dataset.id);
    return id ? [Number(id)] : [];
  }

  //: The sidebar's own row is pressed, so the filter is the one a tap on it
  //: sets (and on a phone the drawer stays shut). The last match, since "All"
  //: comes first and a category may share its name.
  async function paletteGoToCategory(name) {
    await switchTab("notes");
    const rows = [...$("category-list").children].filter((li) => li.querySelector(".category-name")?.title === name);
    rows.pop()?.click();
  }

  Object.assign(kit, { chatPaletteRows, notesPaletteCommands });
})();
