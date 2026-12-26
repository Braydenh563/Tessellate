(() => {
  // palette-objects.js: the palette's rows for every kind the search finds (L-general-177). Split out of
  // app-palette.js (the 800-line bar, LEDGER L624); the appPalette bundle loads it before that file, which
  // reads `paletteObjectRows` and `PALETTE_OPEN` through `PaletteKit`, and keeps the hits in `kit.noteHits`.
  const kit = window.PaletteKit;
  //: Read when it is drawn: the blended design puts the notebook first and shows more of it.
  const paletteNoteRows = () => (document.documentElement.dataset.design === "blend" ? 7 : 3);

  //: The snippet without the heading the title already says.
  function paletteNoteAbout(hit) {
    let text = String(hit.snippet || "").replace(/\s+/g, " ").replace(/^#+\s*/, "").trim();
    const title = String(hit.title || "").trim();
    if (title && text.startsWith(title)) text = text.slice(title.length).trim();
    return text.slice(0, 90) || String(hit.where || "") || "Open this.";
  }

  //: **Every kind the search finds, not notes only** (L-general-177): the group each is listed under and what an
  //: unnamed one is called; the glyph and the opener are the kind's own (things.js). A board is its own row, a
  //: picture is found by its caption, a recording by what was said, a goal by its items.
  const PALETTE_OPEN = {
    note: { group: "Notes", empty: "Untitled note" },
    document: { group: "Documents", empty: "Untitled document" },
    board: { group: "Boards", empty: "Untitled board" },
    map: { group: "Mind maps", empty: "Untitled mind map" },
    diagram: { group: "Diagrams", empty: "Untitled diagram" },
    code: { group: "Code", empty: "Untitled code file" },
    file: { group: "Files", empty: "File" },
    image: { group: "Images", empty: "Picture" },
    recording: { group: "Recordings", empty: "Recording" },
    bookmark: { group: "Bookmarks", empty: "Bookmark" },
    reminder: { group: "Reminders", empty: "Reminder" },
    goal: { group: "Goals", empty: "Goal" },
    chat: { group: "Chats", empty: "Chat" },
    //: The kinds the search reads when asked (`search/extras.py`): the palette said nothing matched a contact's name.
    contact: { group: "Contacts", empty: "Contact" },
    meeting: { group: "Meetings", empty: "Untitled meeting" },
    space: { group: "Spaces", empty: "Space" },
    view: { group: "Saved searches", empty: "Saved search" },
    template: { group: "Templates", empty: "Template" },
    study: { group: "Study sets", empty: "Study set" },
  };

  function paletteObjectRows(typed) {
    if (kit.noteHits.query !== typed) return [];
    const rows = kit.noteHits.hits.slice(0, paletteNoteRows()).map((hit) => {
      const kind = PALETTE_OPEN[hit.kind];
      return {
        group: kind.group,
        label: `${thingIcon(hit.kind)} ${hit.title || kind.empty}`,
        about: [hit.type, paletteNoteAbout(hit)].filter(Boolean).join(" · "),
        paletteNote: true,
        thing: hit,
        run: () => {
          closePalette();
          return openThing(hit.kind, hit.id, hit);
        },
      };
    });
    //: The blended design puts the notebook above the commands (app-palette.js reads this off the rows).
    return Object.assign(rows, { first: document.documentElement.dataset.design === "blend" });
  }
  Object.assign(kit, { paletteObjectRows, PALETTE_OPEN });
})();
