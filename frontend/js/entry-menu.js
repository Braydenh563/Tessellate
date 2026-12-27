// entry-menu.js: the rows of a note card's "..." menu (`entryOverflowMenu`,
// menus.js), moved out of the boot scripts on 2026-11-01 for the gzip budget
// (tests/test_static_compression.py). The card draws only its opener at boot;
// the first press awaits `ensureModule("entryMenu")` and calls this, and the
// first pointer over a card warms the file (lazy-entries.js), so the press
// finds it in. About 50 nodes per menu, built once per card on its first open.

(() => {
  //: BACKLOG.md section 95 item D.14: "Full export exists. There is no way to hand one note to someone." The same
  //: "download, not navigate" pattern the Documents kebab's "Download .md" uses (library.js); Word is written in the
  //: browser by the Documents writer (L-documents-183).
  const entryDownloads = (entry) => [
    {
      label: "ph:download-simple Download .md",
      title: "Save as a markdown file", description: "Save a copy of this note as a markdown file",
      run: () => downloadFromApi(`/entries/${entry.id}/export.md`, "note.md"),
    },
    {
      label: "ph:file-doc Download as Word",
      title: "Save a copy of this note as a Word file",
      run: () => ensureModule("skills").then(() => downloadBlob.asWord(entry.title || noteNamePlain(entry.content, 80), entry.content || "")),
    },
    {
      label: "ph:printer Print or save as PDF",
      title: "Print this note, or save it as a PDF",
      run: () => ensureModule("skills").then(() => downloadBlob.print([entry.id])),
    },
  ];

  //: **Edit, where the card's own Edit button is not drawn** (L-general-621): a phone's card keeps only ⋯, so editing
  //: took opening the note first and nothing said so. It leads the menu: it is what a phone
  //: opens it for most.
  function cardlessEdit(menu, entry) {
    const cardEdit = menu.closest("li")?.querySelector('.entry-actions > button[title="Edit this note"]');
    if (cardEdit && !cardEdit.offsetParent) menu.prepend(buildMenuItemButton({ label: "ph:pencil-simple Edit", title: "Edit this note", run: () => openNoteEditor(entry.id) }));
  }

  //: L-chat-2054: the note's question and answer cards join the review queue (`POST /review/notes`, due now); Undo drops them.
  async function addToReview(entry) {
    closeActionMenus();
    const body = JSON.stringify({ note_ids: [entry.id] });
    try {
      const made = await apiJson("/review/notes", { method: "POST", body });
      if (!made.added) return toast("Nothing new to add: this note has no questions and answers, or they are all in the queue.");
      let ids = made.card_ids;
      //: The next step is on the notice: the review was only reachable by knowing its name.
      toastAction(`${nounCount(made.added, "card")} added to your review.`, "Review", () => ensureModule("utilities").then(() => ensureModule.review()));
      pushUndo("Add to review", async () => { await apiJson("/review/drop", { method: "POST", body: JSON.stringify({ card_ids: ids }) }); },
        async () => { ids = (await apiJson("/review/notes", { method: "POST", body })).card_ids; });
    } catch (error) {
      toast(error.message, true);
    }
  }

  function fillEntryMenu(menu, entry) {
    // The note's own actions; the assembly at the end picks them into
    // decision 64's four groups by label.
    const topLevel = [
      // Direct instruction: a way into multi-select from the row itself, not only
      // the toolbar's "Select". It reuses that mode (`enterSelectMode`,
      // `selectedIds`) and seeds it with this note already checked.
      {
        label: "ph:check-square Select",
        title: "Select several notes from here", description: "Start selecting multiple notes, beginning with this one",
        run: () => {
          notePageClose?.();
          enterSelectMode();
          selectedIds.add(entry.id);
          updateBatchCount();
          renderEntries();
        },
      },
      //: Beside Select, not inside the Add flyout (audit 1028 S12): a copy of
      //: the note is an action on it, found where the note's other actions are.
      {
        label: "ph:copy Duplicate",
        title: "Copy this note and edit the copy", description: "Make a copy of this note, opens ready to edit",
        run: () => {
          closeActionMenus();
          return fillEntryMenu.duplicate(entry);
        },
      },
      //: The one correction a notebook that files for you is asked for most
      //: (INBOX 432); the card's category chip opens the same sheet.
      {
        label: "ph:folder-open Move to category",
        title: `Now in ${entry.category || "Uncategorised"}; choose another`,
        run: () => chooseNoteCategory([entry.id], entry.category),
      },
      {
        label: "ph:stack Move to space…",
        title: "Move this note to another space",
        run: () => moveNotesToSpace([entry.id]),
      },
      //: A note with three or more headings gets a way to jump to one (S74).
      ...(fillEntryMenu.headingCount(entry) >= 3
        ? [{ label: "ph:list-dashes Headings", title: "Jump to a heading in this note", run: () => fillEntryMenu.headings(entry) }]
        : []),
      //: Inside a private space the switch is locked on: no per-note opt-out (INBOX 1727).
      spacesCache.find((space) => space.id === entry.workspace_id)?.is_private
        ? { label: "ph:lock Private in this space", title: "Move it out of this space to share it", disabled: true, run: () => toast("Move it out of this space to share it.") }
        : {
            label: entry.is_private ? "ph:lock-open Make readable" : "ph:lock Make private",
            title: entry.is_private
              ? "Search and Atlas can use it again"
              : "Lock it, and keep it out of search",
            run: () => toggleEntryPrivacy(entry),
          },
      {
        // Sits above History because it is the more common question by far:
        // "what else is this about?" is asked of a note every time it is
        // read, and "what did it used to say?" only when something looks
        // wrong.
        label: "ph:graph Connections",
        title: "Everything this note is joined to", description: "Everything this note is joined to, links both ways, documents, boards and files",
        // The note's own title when it wrote one, and its first words
        // otherwise: `notePreviewText` alone hands back both lines of a
        // titled note ("Probe A\nrelates to sourdough"), which reads as
        // two sentences jammed together on one line of the dialog.
        run: () =>
          ensureModule("connections").then(() => openConnections(
            "entries",
            entry.id,
            entry.title || noteNamePlain(entry.content, 80)
          )),
      },
      ...fillEntryMenu.follow(entry),
      {
        label: "ph:clock-counter-clockwise History",
        title: "Earlier versions of this note", description: "See earlier versions of this note, and put one back",
        run: () => openEntryHistory(entry),
      },
      ...entryDownloads(entry),
    ];

    //: With no model the app does these itself and the menu says so (O7;
    //: BACKLOG "The composer does Improve writing and Generate title").
    const off = aiIsOff();
    const aiItems = [
      ...(entry.is_private ? [] : [
      {
        //: **Named for what it does, not for what it is called internally**
        //: (INBOX 292, the owner: "i feel like it is more than just
        //: re-evaluating, and it is hidden away"). The route re-files the
        //: note, refreshing its confidence and its category unless the person
        //: filed it themselves, *and* suggests tags and links for them to
        //: apply. "Re-evaluate" named the smallest part of that, and tags,
        //: the part it is actually reached for, were not in the name at all.
        label: off ? "ph:tag Tag and file" : "ph:sparkle Tag and file with Atlas",
        title: "Atlas re-reads and suggests", description: "Atlas re-reads the note, suggests tags and links, and may refile it",
        run: () => reevaluateEntry(entry),
      },
      {
        label: off ? "ph:text-aa Proofread" : "ph:sparkle Improve writing",
        title: off ? "Fix or shorten it, with no model" : "Proofread, shorten or rewrite this note",
        run: async () => {
          if (!(await openNoteEditor(entry.id))) return;
          // The edit textarea now exists, improve it in place.
          const box = noteRowFor(entry.id)?.querySelector("textarea");
          if (box) openImprove(box);
        },
      },
      //: **With no model, only on a note with no title** (L-general-128): "Title from its words" silently replaced a typed
      //: title with a body line, undone only from the global stack. With a model, "Regenerate title" says it replaces one.
      ...(off && entry.title ? [] : [{
        // Recognising a title the note already wrote (a leading `# Heading`)
        // is free; writing one costs a real model call, so it's this
        // separate, on-request action rather than something automatic.
        label: off ? "ph:text-h Title from its words" : entry.title ? "ph:sparkle Regenerate title" : "ph:sparkle Generate title",
        title: off ? "Title from its first sentence, no model" : "Write a short title with AI",
        run: () => generateEntryTitle(entry),
      }]),
      ...(entry.title
        ? [
            {
              label: "ph:x Remove title",
              title: "Take the title back out", description: "Take the title back out, the note's text is unchanged",
              run: () => removeEntryTitle(entry),
            },
          ]
        : []),
      ]),
      //: Every act Atlas does is here, whichever thing it acts on (INBOX 1518,
      //: N20): reading, mapping, asking and translating, with no model where
      //: the app does it itself.
      //: Section 17 row 6: the note read aloud, then what it links to and why.
      { label: "ph:speaker-high Explain this note", title: "Read it aloud with its links", description: "Read it aloud, then what it links to and why", run: () => explainNote(entry) },
      //: OPEN row 566: the note's headings and lists as a mind map, the same
      //: build as the agent's `map_from_note`, so no model is needed.
      ...(entry.is_private ? [] : [{
        label: "ph:tree-structure Make a mind map",
        title: "A mind map of this note", description: "A mind map of this note: its title in the centre, its headings and lists as branches",
        run: async () => {
          try {
            const board = await apiJson(`/whiteboard/maps/from-note/${entry.id}`, { method: "POST" });
            pushBinPairUndo("Made a mind map from a note", `/entries/${board.id}`, `/entries/${board.id}/restore`, true, () => refreshEntries([board.id]));
            await openWhiteboardBoard(board.id);
          } catch (err) {
            toast(err.message || voiceLine("failed", "make a mind map of this note"), true);
          }
        },
      }]),
      //: **Kept in every chat** (L-chat-846): three notes at most ride each turn, a few hundred characters each, until unpinned.
      ...(entry.is_private ? [] : [{
        label: entry.pinned_context ? "ph:push-pin-slash Stop keeping in chat" : "ph:push-pin Keep in every chat",
        title: entry.pinned_context
          ? "Chat no longer carries this note"
          : "Every chat carries its start",
        run: () => toggleKeptInChat(entry),
      }]),
      ...forAtlas(entry, {
        label: "ph:chat-circle Ask Atlas about this note",
        title: "Chat about this note", description: "Start a chat about this note and what it connects to",
        run: () => askAtlasAboutNote(entry),
      }),
      //: **One rule per group** (L763, the owner 2026-11-12): AI actions holds
      //: every act the AI does, so Similar, Add context (Atlas may refile it) and
      //: Continue thought live here, not in Connect or Add.
      { label: "ph:approximate-equals Similar notes", run: () => toggleRelated(entry) },
      { label: "ph:plus Add context", title: "Add detail. Atlas may refile it",
        run: () => toggleInline(entry, "context"),
      },
      {
        label: "ph:arrow-bend-down-right Continue thought",
        title: "Start or extend a thread from this note",
        run: () => toggleInline(entry, "continue"),
      },
      //: Left off with no model: translating needs one (INBOX 1488).
      ...(aiIsOff() ? [] : [{
        label: "ph:translate Translate",
        title: "Translate in the Writing room", description: "Open this note in the Writing room, set to translate",
        run: () => translateNoteInDesk(entry),
      }]),
    ];

    const connectItems = [
      {
        label: "ph:file-text Add to a document",
        title: "Attach to a started document", description: "Attach this note to a document you have already started",
        run: () => toggleInline(entry, "document"),
      },
      {
        //: INBOX 246's first sentence. Next to "Add to a document" because
        //: it is the same act on the other kind of surface, and the note
        //: stays exactly where it is either way.
        label: "ph:squares-four Add to a board or map",
        title: "Put on a whiteboard or mind map", description: "Put this note on a whiteboard or a mind map",
        run: () => toggleInline(entry, "board"),
      },
      {
        label: "ph:file-text Expand into a document",
        title: "Start a document from this note", description: "Start a document from this note, the note stays where it is",
        run: () => expandNoteIntoDocument(entry),
      },
      { label: "ph:link Link to another", run: () => beginOrCompleteLink(entry) },
      //: The way to point at this note from another one, ready to paste
      //: (INBOX 432: there was no copy link at all). Its name as `[[` finds
      //: it, the title or the first words.
      {
        label: "ph:brackets-square Copy wiki link",
        title: "Copy a wiki link to this note", description: "Copy a [[wiki link]] to this note, to paste into another note or document",
        run: async () => {
          const name = noteNamePlain(entry.title || entry.content).slice(0, 80).trim();
          if (await copyToClipboard(`[[${name}]]`)) toast("Link copied. Paste it into any note.");
        },
      },
      { label: "ph:columns Open beside", title: "Read it beside the page you are on", run: () => openBeside("note", entry.id) },
      appLinkMenuItem("note", entry.id),
      {
        label: "ph:arrow-u-up-left Referenced by",
        title: "What points at this note", description: "Documents, notes, boards and maps that point at this note",
        run: () => toggleReferences(entry),
      },
      {
        label: "ph:hourglass-medium Forgotten notes like this",
        title: "Close notes you have not seen lately", description: "Notes you have not looked at in a long time that are close to this one",
        run: () => toggleFaded(entry),
      },
      //: **The note's two other homes, one press away** (INBOX 393: "there
      //: needs to be more integration between all the main features"). The
      //: menu could put a note on a board, in a document and in a reminder,
      //: and could not take it to the graph that draws it or to the chat that
      //: answers about it.
      {
        label: "ph:graph Show in graph",
        title: "Open the graph at this note", description: "Open the graph centred on this note, its links lit",
        run: () => showNoteInGraph(entry.id),
      },
    ];

    const addItems = [
      //: A meeting's sheet (INBOX 644): its action items, decisions,
      //: Summarise and Record into it. The meeting chip opens the same.
      ...(noteIsMeeting(entry)
        ? [{ label: "ph:users-three Meeting", run: () => openMeetingSheet(entry.id) }]
        : []),
      //: Section 17 row 1: settle a filing from the note itself.
      ...(entryNeedsReview(entry)
        ? [{
          label: "ph:check-circle Accept the filing",
          title: `Keep it in ${entry.category}; it leaves the review queue`,
          run: () => filingChoiceChips.keep(entry),
        }]
        : []),
      {
        label: "ph:alarm Remind me",
        run: () => toggleInline(entry, "remind"),
      },
      {
        label: "ph:cards Add to review",
        title: "Ask this note's questions again later", description: "Put this note's questions and answers in your review, asked again just before you would forget them",
        run: () => addToReview(entry),
      },
      { label: "ph:paperclip Attach a file", run: () => attachFileTo(entry) },
      { label: "ph:images-square Attach from Library", run: () => attachFromLibrary(entry) },
    ];

    // Not destructive, so not grouped with "danger" below: but visually
    // adjacent to it (asked for directly: a way to keep a note but get it
    // out of the way, distinct from binning it) so the two "get this off my
    // list" actions sit together rather than one being buried in a group.
    const archive = entry.archived_at
      ? {
          label: "ph:arrow-u-up-left Unarchive",
          title: "Bring this note back into your notebook",
          run: async () => {
            await apiJson(`/entries/${entry.id}/unarchive`, { method: "POST" });
            pushRoutePairUndo("Unarchived a note", [`/entries/${entry.id}/archive`, "POST"], [`/entries/${entry.id}/unarchive`, "POST"], () => refreshEntries([entry.id]));
            await refreshEntries([entry.id]);
            toast(voiceLine("done", "Unarchived"));
          },
        }
      : {
          label: "ph:archive Archive",
          title: "Keep it, but out of the way, not the bin",
          //: Undoable like Move to bin beside it (INBOX 432), and it says
          //: where the note went, since nothing in the Notes tab shows it.
          run: async () => {
            const archive = async () => {
              await apiJson(`/entries/${entry.id}/archive`, { method: "POST" });
              await refreshEntries([entry.id]);
            };
            const unarchive = async () => {
              await apiJson(`/entries/${entry.id}/unarchive`, { method: "POST" });
              await refreshEntries([entry.id]);
            };
            await archive();
            const action = pushUndo("Archived a note", unarchive, archive);
            toastAction("Archived. Find it in Library, Archived.", "Undo", async () => {
              settleUndoFromToast(action);
              await unarchive();
            });
          },
        };

    const danger = {
      label: "ph:trash Move to bin",
      danger: true,
      run: () => binNoteWithUndo(entry),
    };

    //: **Four groups, under nine rows** (WORLD_CLASS decision 64, L-world-class-129:
    //: "a menu over nine items is grouped, and the note menu's groups are Atlas,
    //: structure, share, destructive, in that order"). Measured before: ten rows
    //: at the top, eleven with Headings. Now eight: Atlas; Select, Move to
    //: category, Connect, Add; Share and export; Archive and Move to bin. Each
    //: group is broken by the hairline `kebabMenu` draws for a grouped menu.
    const rule = () => {
      const sep = document.createElement("div");
      sep.className = "menu-sep";
      sep.setAttribute("role", "separator");
      return sep;
    };
    const named = (items, word) => items.find((item) => item.label.endsWith(` ${word}`));
    const select = named(topLevel, "Select");
    const move = named(topLevel, "Move to category");
    const headings = named(topLevel, "Headings");
    const connections = named(topLevel, "Connections");
    //: Who can read it, a copy of it and where it goes: the share group.
    //: The Connect rows that send the note somewhere else join it; the rest of Connect is links and places.
    const shareWords = ["Add to a document", "Add to a board or map", "Expand into a document", "Copy wiki link", "Copy app link"];
    //: Done to the note, not ways to send it out: a Manage group with Select (L-ui-modernisation-332).
    const manage = topLevel.filter((item) => ["Follow along", "Duplicate", "Make private", "Make readable", "Private in this space", "History"].some((w) => item.label.endsWith(` ${w}`)));
    const share = topLevel.filter((item) => ![select, move, headings, connections, ...manage].includes(item));
    const shareLinks = connectItems.filter((item) => shareWords.some((word) => item.label.endsWith(` ${word}`)));
    const connect = connectItems.filter((item) => !shareLinks.includes(item));
    //: A private note never goes to a model: the server refuses retitling
    //: and re-filing one, so the menu does not offer what would only toast
    //: a refusal (sweep 1004).
    if (aiItems.length) {
      menu.appendChild(buildMenuGroupButton("ph:sparkle Atlas", aiItems));
      menu.appendChild(rule());
    }
    //: A row found by its label may be missing (renamed, or not offered for this note): it is skipped
    //: rather than throwing, which left the whole menu empty (review 5907752577).
    cardlessEdit(menu, entry);
    if (move) menu.appendChild(buildMenuItemButton(move));
    menu.appendChild(buildMenuGroupButton("ph:link Connect", [connections, headings, ...connect].filter(Boolean)));
    menu.appendChild(buildMenuGroupButton("ph:plus Add", addItems));
    //: KG4: the note's properties and type, as a table.
    const properties = {
      label: "ph:list-bullets Properties",
      title: "Fields at the top of this note", description: "Fields at the top of this note (status, due, a type's fields), kept in its text",
      run: () => openNotePropertiesSheet(entry),
    };
    menu.appendChild(buildMenuGroupButton("ph:sliders-horizontal Manage", [select, properties, ...manage].filter(Boolean)));
    menu.appendChild(rule());
    menu.appendChild(buildMenuGroupButton("ph:export Share and export", [...share, ...shareLinks]));
    menu.appendChild(rule());
    menu.appendChild(buildMenuItemButton(archive));
    menu.appendChild(buildMenuItemButton(danger));
  }

  //: **Headings (S74).** The card draws the text after its title line, so the title's own heading is not one to jump to.
  //: A clipped row carries the server's count of the whole text (`heading_count`); a whole row is counted here.
  //: Flipped on the server first (it refuses a fourth pin), then undoable as every note edit is.
  async function toggleKeptInChat(entry) {
    const was = Boolean(entry.pinned_context);
    closeActionMenus();
    try {
      await apiJson(`/entries/${entry.id}`, { method: "PUT", body: JSON.stringify({ pinned_context: !was }) });
    } catch (error) {
      toast(error.message || voiceLine("failed", "pin that note"), true);
      return;
    }
    pushEntryPutUndo(entry.id, was ? "Stopped keeping a note in chat" : "Kept a note in every chat", { pinned_context: was }, { pinned_context: !was });
    await refreshEntries([entry.id]);
    toast(was ? "Chat no longer carries this note." : "Every chat will carry the start of this note.");
  }

  //: **Duplicate**, one path for every menu that offers it (the Notes card's and the
  //: Library row's, L-general-1897): the whole note copied, " (copy)" on its "# "
  //: title, its category and tags kept, then opened ready to edit; Undo bins the copy.
  fillEntryMenu.duplicate = async function (entry) {
    try {
      //: The whole note: a list row holds its first 300 characters (`fullEntry`, INBOX 1525).
      const full = await fullEntry(entry.id);
      const content = full.content;
      const copy = await apiJson("/entries", {
        method: "POST",
        body: JSON.stringify({
          //: The copy's title is its first "# " line: the API takes no
          //: `title`, so the "(Copy)" this sent was dropped and the two
          //: notes were indistinguishable (INBOX 432).
          content: /^#\s+\S/.test(content || "")
            ? content.replace(/^#\s+[^\n]*/, (line) => `${line.trimEnd()} (copy)`)
            : content,
          from_note_id: entry.id, //: a private note's copy is private
          category: entry.category ?? full.category,
          tags: entry.tags || full.tags || [],
        }),
      });
      await refreshEntries([copy.id]);
      pushEntryCreateUndo(copy, "Duplicated a note");
      // Open the new note in edit mode straight away.
      if (copy && copy.id) {
        flashEntry(copy.id);
        await openNoteEditor(copy.id);
      }
      toast(`Duplicated “${noteNamePlain(content, 40) || "a note"}”.`);
      return copy;
    } catch (err) {
      toast(err.message || voiceLine("failed", "duplicate note"), true);
      return null;
    }
  };

  //: A note with steps in it opens them one at a time (follow-along.js).
  fillEntryMenu.follow = (entry) => {
    const row = { label: "ph:list-numbers Follow along", title: "Its steps one at a time, in large type", run: () => ensureModule.follow("note", entry.id) };
    return noteIsMeeting.steps(entry) ? [row] : [];
  };

  fillEntryMenu.headingCount = function (entry) {
    const titled = entry.title ? 1 : 0;
    if (entry.content_truncated) return Math.max(0, (entry.heading_count ?? 0) - titled);
    return mdTocEntries(entry.title ? bodyWithoutTitleLine(entry.content) : stripFrontmatter(entry.content)).length;
  };

  //: Contents recipe (`mdTocElement`) in a sheet: a link per heading, indented by level; a press closes the sheet and
  //: brings that heading to the top of the card, opened out (the card is one paragraph of text, so each heading line is
  //: a `.note-heading` span, notes-list.js).
  fillEntryMenu.headings = async function (entry) {
    let whole;
    try {
      whole = await fullEntry(entry.id);
    } catch (error) {
      toast(error.message || voiceLine("failed", "read that note"), true);
      return;
    }
    const entries = mdTocEntries(whole.title ? bodyWithoutTitleLine(whole.content) : stripFrontmatter(whole.content));
    openSheet({
      label: "Headings",
      sub: entry.title || noteNamePlain(whole.content, 80),
      name: "note-headings",
      build: (card, close) => {
        const toc = mdTocElement();
        toc.querySelector(".md-toc-head").remove();
        const list = toc.querySelector(".md-toc-list");
        const top = entries.length ? Math.min(...entries.map((e) => e.level)) : 1;
        entries.forEach((heading, index) => {
          const item = document.createElement("li");
          item.className = `md-toc-item md-toc-depth-${Math.min(3, heading.level - top)}`;
          const link = document.createElement("a");
          link.href = "#";
          link.textContent = heading.text;
          link.addEventListener("click", (event) => {
            event.preventDefault();
            close();
            fillEntryMenu.jump(entry.id, index, entries.length, heading.text);
          });
          item.appendChild(link);
          list.appendChild(item);
        });
        card.appendChild(toc);
      },
    });
  };

  fillEntryMenu.jump = async function (id, index, total, text) {
    const row = noteRowFor(id) || document.querySelector(`li[data-id="${id}"]`);
    const content = row?.querySelector(".entry-content");
    if (!content) return;
    const more = row.querySelector(".entry-more:not([hidden])");
    if (more && more.textContent === "Show more") more.click();
    await content.fillWhole?.();
    const spans = [...content.querySelectorAll(".note-heading")];
    //: By place when the card drew every heading the text holds; by words when markup (a table, a column) shifted them.
    const target = spans.length === total ? spans[index] : spans.find((s) => s.textContent.trim() === text.trim());
    target?.scrollIntoView({ block: "start", behavior: reducedMotionWanted() ? "auto" : "smooth" });
  };

  // Moved here from menus.js with the rows that call them (gzip budget, laglist-1108).
  //: Start a chat about one note. Named by its title in the words a person
  //: would use, so the agent's own search tools find it, rather than pasting the
  //: whole note into the box. Here with its only caller, not boot (the boot gzip budget).
  function askAtlasAboutNote(entry) {
    const name = (entry.title || noteNamePlain(entry.content) || "this note").trim();
    askAtlasAboutThing("note", name, entry.is_private);
  }

  const forAtlas = (entry, row) => (atlasMayRead(entry) ? [row] : []);

  async function toggleEntryPrivacy(entry) {
    const makingPrivate = !entry.is_private;
    if (makingPrivate) {
      const ok = (await confirmDialog(
        "Make this note private?\n\n" +
          "It is locked with your password, so it stays " +
          "unreadable on disk, in backups, and to anyone without that " +
          "password.\n\n" +
          "It also stops appearing in search and stops being given to Atlas.\n\n" +
          "If you forget your password, only a recovery key opens this note again.",
        { confirmLabel: "Make private", danger: false }
      ));
      if (!ok) return;
    }
    // Both directions need the key, which a session without a password lacks.
    if (!(await ensureVaultOpen())) return;
    try {
      await apiJson(`/entries/${entry.id}/privacy`, {
        method: "POST",
        body: JSON.stringify({ private: makingPrivate }),
      });
      const setPrivacy = (value) => async () => {
        await apiJson(`/entries/${entry.id}/privacy`, { method: "POST", body: JSON.stringify({ private: value }) });
        await refreshEntries([entry.id]);
      };
      pushUndo(makingPrivate ? "Made a note private" : "Made a note readable", setPrivacy(!makingPrivate), setPrivacy(makingPrivate));
      toast(makingPrivate ? "Note made private." : "Note is readable again.");
      await refreshEntries([entry.id]);
      if (makingPrivate) await offerFreshBackup(entry.created_at);
    } catch (error) {
      toast(error.message, true);
    }
  }

  // Reported: no popup shows when a title is regenerated.
  //
  // There WAS a toast, and it was being swallowed. `toast()` drops anything
  // that is not an error while notifications are muted, which is right for
  // background chatter and wrong here: this is the result of a button the user
  // just pressed, and a direct action that reports nothing reads as a broken
  // button. Muting is about noise you did not ask for.
  //
  // The "Generating…" toast is also worth keeping distinct from the settled one:
  // this call waits on the model, so it can take seconds, and a control that
  // looks inert for seconds gets pressed again.
  async function generateEntryTitle(entry) {
    const regenerating = Boolean(entry.title);
    try {
      toast(regenerating ? "Regenerating the title…" : "Generating a title…", false, {
        exempt: true,
      });
      const was = (await fullEntry(entry.id)).content; // the undo puts back the whole text, not a list row's first 300 characters
      const updated = await apiJson(`/entries/${entry.id}/generate-title`, { method: "POST" });
      if (updated?.content) pushEntryPutUndo(entry.id, "Titled a note", { content: was }, { content: updated.content });
      await refreshEntries([entry.id]);
      flashEntry(entry.id);
      const title = updated && updated.title;
      toast(title ? `Titled “${title}”.` : "Titled.", false, { exempt: true });
      // And in the notification centre, so the result survives the 5.5 seconds
      // the toast lives for, the model can finish while you are on another tab.
      recordNotification({
        kind: "task",
        title: regenerating ? "Title regenerated" : "Title generated",
        detail: title ? `“${title}”` : `Note #${entry.id}`,
      });
    } catch (error) {
      toast(error.message || voiceLine("failed", "generate a title"), true);
    }
  }

  async function removeEntryTitle(entry) {
    try {
      const was = (await fullEntry(entry.id)).content;
      const updated = await apiJson(`/entries/${entry.id}/remove-title`, { method: "POST" });
      if (updated?.content) pushEntryPutUndo(entry.id, "Removed a title", { content: was }, { content: updated.content });
      await refreshEntries([entry.id]);
      flashEntry(entry.id);
      // Said out loud: it was silent.
      toast("Title removed.", false, { exempt: true });
    } catch (error) {
      toast(error.message || voiceLine("failed", "remove the title"), true);
    }
  }

  //: Moved here from the boot files (W27): only this file calls them.
  //: A box under the note's row in the list: a phone's note page covers that row, so the page closes first.
  function toggleInline(entry, kind) {
    const open = inlineAction && inlineAction.id === entry.id && inlineAction.kind === kind;
    inlineAction = open ? null : { id: entry.id, kind };
    notePageClose?.();
    renderEntries();
    //: The form opens under its row, which may be the last one on screen (L-general-12203).
    setTimeout(() => $("entry-list").querySelector(".inline-action")?.scrollIntoView({ block: "nearest" }));
  }

  //: **Translate a note from where it is read** (INBOX 405). Writing room
  //: already translates; this takes the note there, loaded and set to the last
  //: language picked, rather than asking the reader to copy it across. Nothing
  //: runs until Draft is pressed, like every other starting point on the desk,
  //: and a desk that already holds writing is asked about before it is
  //: replaced.
  async function translateNoteInDesk(entry) {
    entry = await fullEntry(entry.id).catch(() => entry); // the list holds a preview (INBOX 1525)
    if (entry.content_truncated) return;
    const busy = $("draft-thoughts").value.trim() || $("draft-text").value.trim();
    if (busy && !(await confirmDialog("Replace what is in the Writing room with this note?"))) return;
    switchTab("notes");
    showNotesSection("writing-room");
    //: Saved from the desk, a private note's translation is private too (writing-desk.js).
    setDesk({ thoughts: entry.content || "", fromNote: entry.is_private && entry.id });
    $("draft-kind").value = draftTranslateKind();
    $("draft-kind").dispatchEvent(new Event("change"));
    saveDraftLocally();
    toast("Pick the language in the menu beside Draft, then press Draft.");
    $("draft-kind").closest(".select-shell")?.querySelector("button")?.focus();
  }
  Object.assign(window, { askAtlasAboutNote, fillEntryMenu });
})();
