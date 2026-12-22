// pick-things.js: the things beside notes, documents, files, bookmarks and boards that text can point at (a meeting, a
// goal, a reminder, a recording), as sources of the one picker (`LIBRARY_PICK_SOURCES`, selection.js), and what the "/"
// menu's rows and the `[[` list write for each kind. In the `libraryPick` bundle, after library-pick.js.
(() => {
  const quiet = { silent: true };
  const isMeeting = (entry) => (entry?.properties?.type || []).some((type) => String(type).toLowerCase() === "meeting");
  const goalKept = (goal) => (goal.progress?.total ? `${goal.progress.done} of ${goal.progress.total} done` : "");

  //: `read` fetches the rows (null when the read failed), `about` is a row's second line. All `optIn`: a map's reference
  //: node and Attach keep the kinds the server knows. A private note's or a private space's row is left out of every one.
  LIBRARY_PICK_SOURCES.push(
    {
      kind: "meeting", label: "Meetings", icon: "ph:users-three", optIn: true,
      placeholder: "Search your meetings…", hint: "Meetings you start show up here.",
      read: async () => allEntries.filter((entry) => isMeeting(entry) && !entry.is_private && !entry.is_draft && !entry.is_deleted),
      about: (row) => pickerNoteAbout(row),
    },
    {
      kind: "goal", label: "Goals", icon: "ph:target", optIn: true,
      placeholder: "Search your goals…", hint: "Goals you set in Notes show up here.",
      read: async () => (await apiJson("/goals", quiet)).goals,
      about: (row) => goalKept(row),
    },
    {
      kind: "reminder", label: "Reminders", icon: "ph:bell", optIn: true,
      placeholder: "Search your reminders…", hint: "Reminders you set show up here.",
      read: async () => (await apiPagedList("/reminders?include_done=false", 200, quiet)).filter((row) => !row.private && !row.notice),
      about: (row) => (row.due_at ? reminderDueText(row.due_at) : ""),
    },
    {
      kind: "recording", label: "Recordings", icon: "ph:microphone", optIn: true,
      placeholder: "Search your recordings…", hint: "Audio you record shows up here.",
      read: async () => (await apiJson("/recordings?limit=500", quiet)).recordings.filter((row) => !row.note?.private),
      about: (row) => notePickerFacts(relativeTime(row.created_at), row.note?.title || ""),
    },
    //: The two a document's live blocks read: a saved search's name, and a type the notes really have.
    {
      kind: "view", label: "Saved searches", icon: "ph:funnel", optIn: true,
      placeholder: "Search your saved searches…", hint: "Searches you save show up here.",
      read: async () => [...(prefsCache?.saved_finds || []), ...(prefsCache?.saved_searches || [])].map((row) => ({ ...row, title: row.name })),
      about: (row) => row.query || row.q || "",
    },
    {
      kind: "type", label: "Types of note", icon: "ph:table", optIn: true,
      placeholder: "Search the types your notes have…", hint: "Give a note a type property and it shows up here.",
      read: async () => {
        const counts = new Map();
        for (const entry of allEntries) if (!entry.is_private) for (const type of entry.properties?.type || []) counts.set(String(type), (counts.get(String(type)) || 0) + 1);
        return [...counts].sort((a, b) => b[1] - a[1]).map(([title, notes]) => ({ title, notes }));
      },
      about: (row) => nounCount(row.notes, "note"),
    },
  );
  const sourceOf = (kind) => LIBRARY_PICK_SOURCES.find((source) => source.kind === kind);

  //: A name inside `[ ]`: on one line, with no bracket to close the link early.
  const linkName = (text) => String(text || "").replace(/[[\]]/g, "").replace(/\s+/g, " ").trim().slice(0, 120);
  const thingName = (kind, row) =>
    kind === "meeting" ? noteNamePlain(row.content, 120) : row.title || row.text || row.url || sourceOf(kind).label;

  //: What each kind is in text: a bookmark its own address, a meeting its note's `[[name]]`, the rest this app's
  //: address for it (router.js), which a rename does not break.
  function thingMarkdown(kind, row) {
    const name = linkName(thingName(kind, row));
    if (kind === "meeting") {
      //: `[[ ]]` finds a note by its opening words as they are written, so one with a mark in them goes by its address.
      const plain = noteNamePlain(row.content, 120);
      const written = stripFrontmatter(row.content).trim().replace(/^#{1,6}\s+/, "").startsWith(plain) && !/[[\]|*#^]/.test(plain);
      return written ? `[[${plain}]]` : `[${name}](${routeHashFor("note", row.id)})`;
    }
    const url = kind === "link" ? String(row.url || "").replace(/ /g, "%20").replace(/\)/g, "%29") : routeHashFor(kind, row.id);
    return url ? `[${name}](${url})` : "";
  }

  //: The "/" menu's row for one kind: choose the thing, and its link is written where the "/" was typed. A board is
  //: written as the object it is drawn as.
  pickLibraryItemDialog.insert = async (textarea, kind) => {
    const at = textarea.selectionStart;
    const write = (markdown) => {
      if (!markdown) return;
      textarea.focus();
      editorSplice(textarea, at, at, markdown, null);
    };
    //: The sheet makes the meeting and stays here (`stay`), where its link goes.
    if (kind === "new-meeting") return openNewMeeting({ stay: true, then: (made) => write(thingMarkdown("meeting", made)) });
    if (kind === "image") {
      const picture = await pickMediaDialog();
      return picture && write(`![${linkName((picture.original_name || "image").replace(/\.[^.]+$/, ""))}](${picture.url})`);
    }
    //: A live block names something real; with nothing to name yet it is the block's own example, to type over.
    const block = { view: ["query", "saved", "Reading list"], type: ["base", "type", "Book"] }[kind];
    const fence = block && ((name) => editorBlock(textarea, `\`\`\`${block[0]}\n${block[1]}: ${name}\n\`\`\``, "", ""));
    if (block && !(await sourceOf(kind).read()).length) return fence(block[2]);
    const nouns = { link: "bookmark", board: "board or map", view: "saved search", type: "type of note" };
    const chosen = await pickLibraryItemDialog(`Which ${nouns[kind] || kind}?`, { sources: [kind] });
    if (!chosen) return;
    const row = chosen.row || {};
    if (block) return fence(row.title);
    if (kind === "board") return editorInsertBlock(textarea, boardEmbedMarkdown(chosen.row || { id: chosen.id, title: chosen.label }));
    write(kind === "file" ? `[${linkName(row.original_name || "file")}](${row.url || `/files/${row.id}`})` : thingMarkdown(kind, row));
  };

  //: **`[[` finds every kind** (it had notes, documents, boards and files): the four lists are read once per few seconds,
  //: as the board index is, and only when words are typed, so a bare `[[` is still the notes.
  const LINK_KINDS = ["goal", "reminder", "recording", "link"];
  const FRESH_MS = 8000;
  //: The rows belong to the space they were read in, and to private spaces being open: either one changing drops them,
  //: with any reply still on its way, and so does their age, so nothing made private since is offered.
  const unread = () => ({ at: 0, rows: null, walk: null, space: activeSpaceId() });
  let read = unread();
  document.addEventListener("private-spaces-closed", () => (read = unread()));
  function loadThings(then) {
    if (read.space !== activeSpaceId() || (read.rows && Date.now() - read.at >= FRESH_MS)) read = unread();
    if (read.walk || read.rows) return;
    const mine = read;
    read.walk = Promise.all(
      LINK_KINDS.map((kind) => (sourceOf(kind).read ? sourceOf(kind).read() : apiPagedList(sourceOf(kind).path, 200, quiet)).catch(() => null))
    ).then((lists) => {
      if (read !== mine) return;
      //: A list that did not come is asked for again in a second, not kept as empty.
      const age = lists.includes(null) ? FRESH_MS - 1000 : 0;
      Object.assign(mine, { at: Date.now() - age, rows: Object.fromEntries(LINK_KINDS.map((kind, i) => [kind, lists[i] || []])), walk: null });
      then();
    });
  }

  function thingRows(query) {
    return LINK_KINDS.flatMap((kind) => {
      const source = sourceOf(kind);
      return (read.rows?.[kind] || [])
        .filter((row) => thingName(kind, row).toLowerCase().includes(query))
        .slice(0, 3)
        .map((row) => ({
          id: `${kind}-${row.id}`,
          group: source.label,
          icon: typeof source.icon === "function" ? source.icon(row) : source.icon,
          label: clipText(thingName(kind, row), 60),
          hint: kind === "link" ? "bookmark" : kind,
          //: `![[Take]]` is the recording's player; the others have nothing to embed, so they are links.
          ...(kind === "recording" && embedding() ? { value: linkName(row.title) } : { markdown: thingMarkdown(kind, row) }),
        }));
    });
  }
  const embedding = () => editorMenuState.textarea?.value[editorMenuState.start - 1] === "!";

  //: **The words typed are never a dead end**: with no thing of that exact name, the last rows make one, and the link is
  //: written to it. Not a block or a board's address, which name something that has to exist already.
  function createRows(name, found) {
    const wanted = linkName(name);
    if (!wanted || /[#|^]|^board:/i.test(name)) return [];
    if (found.some((item) => [item.value, item.label].some((text) => String(text || "").trim().toLowerCase() === wanted.toLowerCase()))) return [];
    return ["note", "document"].map((kind) => ({
      id: `create-${kind}`,
      group: "New",
      icon: kind === "note" ? "ph:note" : "ph:file-text",
      label: `Create ${kind} “${clipText(wanted, 40)}”`,
      hint: "new",
      value: wanted,
      after: () => offerToCreateWikiTarget.make(kind, wanted),
    }));
  }

  //: What `editorLinkMatches` adds after the notes, documents, boards and files it found. Not in a prompt (chat, an
  //: agent's task, a skill): there a link is context, and only what the server reads is offered.
  pickLibraryItemDialog.linkRows = (name, found) => {
    const query = String(name || "").trim().toLowerCase();
    if (!query || ["chat", "agent", "skill"].includes(editorSurfaceKind(editorMenuState.textarea))) return [];
    loadThings(() => editorMenuState.open && editorMenuState.trigger === "[[" && editorRefreshMenu());
    if (!read.rows) return [];
    const things = thingRows(query);
    return [...things, ...createRows(name, [...found, ...things])];
  };
})();
