(() => {
  // palette-objects.js: the palette's rows for every kind the search finds (L-general-177). Split out of
  // app-palette.js (the 800-line bar, LEDGER L624); the appPalette bundle loads it before that file, which
  // reads `paletteObjectRows` and `PALETTE_OPEN` through `PaletteKit`, and keeps the hits in `kit.noteHits`.
  const kit = window.PaletteKit;
  const PALETTE_NOTE_ROWS = 3;

  //: The snippet without the heading the title already says.
  function paletteNoteAbout(hit) {
    let text = String(hit.snippet || "").replace(/\s+/g, " ").replace(/^#+\s*/, "").trim();
    const title = String(hit.title || "").trim();
    if (title && text.startsWith(title)) text = text.slice(title.length).trim();
    return text.slice(0, 90) || String(hit.where || "") || "Open this.";
  }

  //: **Every kind the search finds, not notes only** (L-general-177): the glyph, the group and the
  //: word each kind wears in Find anything (`FINDER_KINDS`, search.js), and the opener it uses
  //: (`FINDER_OPEN`, loaded with the search module on the press). A board is its own row, a
  //: picture is found by its caption, a recording by what was said, a goal by its items.
  const PALETTE_OPEN = {
    note: { icon: "ph:note-pencil", group: "Notes", empty: "Untitled note" },
    document: { icon: "ph:file-text", group: "Documents", empty: "Untitled document" },
    board: { icon: "ph:squares-four", group: "Boards", empty: "Untitled board" },
    map: { icon: "ph:tree-structure", group: "Mind maps", empty: "Untitled mind map" },
    diagram: { icon: "ph:flow-arrow", group: "Diagrams", empty: "Untitled diagram" },
    code: { icon: "ph:code", group: "Code", empty: "Untitled code file" },
    file: { icon: "ph:paperclip", group: "Files", empty: "File" },
    image: { icon: "ph:image", group: "Images", empty: "Picture" },
    recording: { icon: "ph:microphone", group: "Recordings", empty: "Recording" },
    bookmark: { icon: "ph:bookmark-simple", group: "Bookmarks", empty: "Bookmark" },
    reminder: { icon: "ph:alarm", group: "Reminders", empty: "Reminder" },
    goal: { icon: "ph:target", group: "Goals", empty: "Goal" },
    chat: { icon: "ph:chat-circle", group: "Chats", empty: "Chat" },
    //: The kinds the search reads when asked (`search/extras.py`): the palette said nothing matched a contact's name.
    contact: { icon: "ph:address-book", group: "Contacts", empty: "Contact" },
    meeting: { icon: "ph:users-three", group: "Meetings", empty: "Untitled meeting" },
    space: { icon: "ph:circles-four", group: "Spaces", empty: "Space" },
    view: { icon: "ph:funnel", group: "Saved searches", empty: "Saved search" },
    template: { icon: "ph:file-dashed", group: "Templates", empty: "Template" },
    study: { icon: "ph:cards", group: "Study sets", empty: "Study set" },
  };

  function paletteObjectRows(typed) {
    if (kit.noteHits.query !== typed) return [];
    return kit.noteHits.hits.slice(0, PALETTE_NOTE_ROWS).map((hit) => {
      const kind = PALETTE_OPEN[hit.kind];
      return {
        group: kind.group,
        label: `${kind.icon} ${hit.title || kind.empty}`,
        about: [hit.type, paletteNoteAbout(hit)].filter(Boolean).join(" · "),
        paletteNote: true,
        run: async () => {
          closePalette();
          await ensureModule("search");
          FINDER_OPEN[hit.kind](hit);
        },
      };
    });
  }
  Object.assign(kit, { paletteObjectRows, PALETTE_OPEN });
})();
