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
  //: Paper, a list brought in, a note brought back, and what an update changed.
  paletteCommands.keepRows = () => [
    { label: "ph:newspaper What's new", reveal: "whats-new", keywords: "whats what is new what changed changes changelog release notes latest features after update version history", about: "What changed in each version, newest first." },
    { label: "ph:printer Print the calendar", reveal: "timeline-print", keywords: "print month week day paper pdf hard copy planner wall", about: "The month, week or day on screen, on paper or as a PDF." },
    { label: "ph:printer Print the tasks", reveal: "tasks-print", keywords: "print to do list todo checklist paper pdf hard copy", about: "Notes, Tasks as a list with boxes to tick by hand." },
    { label: "ph:printer Print the reminders", reveal: "reminders-print", keywords: "print reminders list due paper pdf hard copy", about: "The reminders you see, by when they are due." },
    { label: "ph:check-square Bring in a task list", reveal: "set-import-tasks", keywords: "import todoist tasks csv to do list asana ticktick from another app", about: "A Todoist export, or any CSV with a name, a date and a project." },
    { label: "ph:clock-counter-clockwise Take one note back from a backup", reveal: "set-backups", keywords: "restore recover lost old note look inside backup previous version", about: "Look inside, in a backup’s menu, finds the note and brings it back." },
  ];
  Object.assign(kit, { paletteObjectRows, PALETTE_OPEN });
})();
