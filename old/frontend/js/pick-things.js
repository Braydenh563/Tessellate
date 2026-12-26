// pick-things.js: the things beside notes, documents, files, bookmarks and boards that text can point at (a meeting, a
// goal, a reminder, a recording), as sources of the one picker (`LIBRARY_PICK_SOURCES`, library-pick.js), and what the "/"
// menu's rows and the `[[` list write for each kind. In the `libraryPick` bundle, after library-pick.js.
(() => {
  const quiet = { silent: true };
  const isMeeting = (entry) => (entry?.properties?.type || []).some((type) => String(type).toLowerCase() === "meeting");
  const goalKept = (goal) => (goal.progress?.total ? `${goal.progress.done} of ${goal.progress.total} done` : "");

  //: `read` fetches the rows (null when the read failed), `about` is a row's second line. All `optIn`: a map's reference
  //: node and Attach keep the kinds the server knows. A private note's or a private space's row is left out of every one.
  LIBRARY_PICK_SOURCES.push(
    {
      kind: "meeting", label: "Meetings", icon: thingIcon("meeting"), optIn: true,
      placeholder: "Search your meetings…", hint: "Meetings you start show up here.",
      read: async () => allEntries.filter((entry) => isMeeting(entry) && !entry.is_private && !entry.is_draft && !entry.is_deleted),
      about: (row) => pickerNoteAbout(row),
    },
    {
      kind: "goal", label: "Goals", icon: thingIcon("goal"), optIn: true,
      placeholder: "Search your goals…", hint: "Goals you set in Notes show up here.",
      read: async () => (await apiJson("/goals", quiet)).goals,
      about: (row) => goalKept(row),
    },
    {
      kind: "reminder", label: "Reminders", icon: thingIcon("reminder"), optIn: true,
      placeholder: "Search your reminders…", hint: "Reminders you set show up here.",
      read: async () => (await apiPagedList("/reminders?include_done=false", 200, quiet)).filter((row) => !row.private && !row.notice),
      about: (row) => (row.due_at ? reminderDueText(row.due_at) : ""),
    },
    {
      kind: "recording", label: "Recordings", icon: thingIcon("recording"), optIn: true,
      placeholder: "Search your recordings…", hint: "Audio you record shows up here.",
      read: async () => (await apiJson("/recordings?limit=500", quiet)).recordings.filter((row) => !row.note?.private),
      about: (row) => notePickerFacts(relativeTime(row.created_at), row.note?.title || ""),
    },
    {
      kind: "contact", label: "Contacts", icon: thingIcon("contact"), optIn: true,
      placeholder: "Search your contacts…", hint: "People you add in Contacts show up here.",
      read: async () => (await apiJson("/contacts?limit=500", quiet)).contacts.filter((row) => !row.is_private && !row.locked),
      about: (row) => row.description || row.first_detail?.value || "",
    },
    //: The two a document's live blocks read: a saved search's name, and a type the notes really have.
    {
      kind: "view", label: "Saved searches", icon: thingIcon("view"), optIn: true,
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
    ["note", "meeting"].includes(kind) ? noteNamePlain(row.content, 120) : row.title || row.name || row.original_name || row.text || row.url || sourceOf(kind)?.label || "";

  const webAddress = (url) => String(url || "").replace(/ /g, "%20").replace(/\)/g, "%29");
  const written = (address, words) => (address ? `[${words}](${address})` : "");
  //: A note goes by its opening words as they are written, so one with a mark in them goes by its address.
  const plainNote = (row) => {
    const plain = noteNamePlain(row.content, 120);
    return stripFrontmatter(row.content).trim().replace(/^#{1,6}\s+/, "").startsWith(plain) ? plain : "";
  };
  //: The name `[[ ]]` finds a thing by, or "" for one it cannot hold. A board is found by its number, so any name does.
  const wikiName = (kind, row) => {
    const name = kind === "document" ? row.title || "" : ["note", "meeting"].includes(kind) ? plainNote(row) : "";
    return /[[\]|*#^\n]/.test(name) ? "" : name;
  };

  //: What each kind is in text: a note or document its `[[name]]`, a board its `[[board:id|name]]`, a bookmark its own
  //: address, a file its download, the rest this app's address for it (router.js), which a rename does not break.
  //: `words` are what the link says instead of the name.
  function thingMarkdown(kind, row, words = "") {
    const name = linkName(words || thingName(kind, row));
    const wiki = wikiName(kind, row);
    if (wiki) return words && name !== wiki ? `[[${wiki}|${name}]]` : `[[${wiki}]]`;
    if (kind === "board") return `[[${row.type === "board" ? "board" : "map"}:${row.id}|${name || "Board"}]]`;
    if (kind === "link" || kind === "address") return written(webAddress(row.url), name);
    if (kind === "file" || kind === "upload") return written(row.url || `/files/${row.id}`, name);
    return written(routeHashFor(kind === "meeting" ? "note" : kind, row.id), name);
  }
  //: What the picker gave back, as text: a comment's, a reply's or a citation's.
  pickLibraryItemDialog.markdown = (chosen, words = "") => (chosen ? thingMarkdown(chosen.kind, { id: chosen.id, ...chosen.row }, words) : "");
  //: And as an address, where a link is kept rather than written (a board's shape).
  pickLibraryItemDialog.address = (chosen) =>
    chosen.kind === "address" || chosen.kind === "link" ? chosen.row.url : chosen.kind === "upload" ? `#/library/image/${chosen.id}` : routeHashFor(chosen.kind === "meeting" ? "note" : chosen.kind, chosen.id);

  //: **Words that are an address are one**: a web page (with or without its https), a mail address, or a link to a place in
  //: this app (Copy app link). "" for anything else, which is words to look for.
  pickLibraryItemDialog.addressIn = (text) => {
    const value = String(text || "").trim();
    const here = appAddressHash(value) || (/^#\//.test(value) && routeEntry(value) ? value : "");
    if (here) return here;
    if (/^(https?:\/\/|mailto:)\S+$/i.test(value)) return value;
    if (/^[^\s@/]+@[\w-]+(\.[\w-]+)+$/.test(value)) return `mailto:${value}`;
    return /^[\w-]+(\.[\w-]+)+([/?#]\S*)?$/.test(value) ? `https://${value}` : "";
  };
  const typedAddress = (term) => {
    const url = pickLibraryItemDialog.addressIn(term);
    if (!url) return null;
    const inApp = url.startsWith("#/");
    const label = inApp ? appAddressLabel(url) : url.replace(/^(https?:\/\/|mailto:)/i, "");
    return { icon: inApp ? "ph:link" : "ph:globe", label: term, about: inApp ? "Link to this place in the app" : "Link to this address", value: { kind: "address", id: null, label, row: { url, title: label } } };
  };
  //: **The one way to choose what a link points at** (L-general-3321): anything kept here, or an address typed or pasted.
  //: The link button, Ctrl+K, a board's Link and a map's topic all ask this.
  pickLibraryItemDialog.link = (message, options = {}) => pickLibraryItemDialog(message, { all: true, typed: typedAddress, ...options });

  //: The link button and Ctrl+K in a text box: the selected words become the link's, and are looked for first. A link on a
  //: line of its own draws as a card, so there a plain one takes the `(<url>)` form the card rule skips.
  pickLibraryItemDialog.linkTo = async (textarea, { card = false } = {}) => {
    const { selectionStart: from, selectionEnd: to, value } = textarea;
    const words = value.slice(from, to);
    const query = words.length <= 60 && !/\n/.test(words) ? words.trim() : "";
    const chosen = card
      ? await pickLibraryItemDialog.link("Which link?", { all: false, sources: ["link"], query })
      : await pickLibraryItemDialog.link("Link to…", { query });
    textarea.focus();
    textarea.setSelectionRange(from, to);
    if (!chosen) return;
    const markdown = pickLibraryItemDialog.markdown(chosen, words.trim());
    if (card) return editorInsertBlock(textarea, markdown);
    const line = value.slice(value.lastIndexOf("\n", from - 1) + 1, from) + value.slice(to).split("\n", 1)[0];
    const text = line.trim() ? markdown : markdown.replace(/\]\((https?:[^)]*)\)$/i, "](<$1>)");
    const said = /^\[([^[\]]+)\]\(/.exec(text)?.[1];
    //: An address alone has no words of its own yet, so what it says is selected, to type over.
    editorSplice(textarea, from, to, text, !words && chosen.kind === "address" && said ? { from: 1, to: 1 + said.length } : null);
  };

  //: **A sketch drawn into the text** (L-general-3320): the pad, saved as one of the app's pictures where the "/" was typed.
  function drawInto(textarea, write) {
    return openSketch({
      host: {
        title: "Draw a sketch",
        saveLabel: "Add it here",
        saveTitle: "Put this sketch in the text",
        captionHint: "Caption (optional)",
        more: [],
        save: async (blob, caption) => {
          const form = SketchParts.pictureForm(blob);
          if (textarea.dataset?.private) form.append("private", "true"); // sealed as it lands, as a file dropped there is
          const kept = await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: form });
          const before = textarea.value;
          write(`![${linkName(caption) || "Sketch"}](${kept.url})`);
          //: A document has its own history, which took this as one step.
          if (textarea.kind !== "codemirror") pushTextUndo("Added a sketch", textarea, before, textarea.value);
        },
      },
    });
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
    if (kind === "sketch") return drawInto(textarea, write);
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
    write(thingMarkdown(kind, row));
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
      icon: thingIcon(kind),
      label: `Create ${kind} “${clipText(wanted, 40)}”`,
      hint: "new",
      value: wanted,
      after: () => offerToCreateWikiTarget.make(kind, wanted),
    }));
  }

  //: What `editorLinkMatches` adds after the notes, documents, boards and files it found. Not in a prompt (chat, an
  //: agent's task, a skill): there a link is context, and only what the server reads is offered.
  pickLibraryItemDialog.linkRows = (name, found, query = String(name || "").trim().toLowerCase()) => {
    if (!query || ["chat", "agent", "skill"].includes(editorSurfaceKind(editorMenuState.textarea))) return [];
    loadThings(() => editorMenuState.open && editorMenuState.trigger === "[[" && editorRefreshMenu());
    if (!read.rows) return [];
    const things = thingRows(query);
    return [...things, ...createRows(name, [...found, ...things])];
  };
})();
