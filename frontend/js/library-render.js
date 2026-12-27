// library-render.js: renderLibrary, the copy actions, row actions and the context bars, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

function renderLibrary(options) {
  //: `quiet`: a render nobody asked for (fresh data arriving), drawn without
  //: the cross-fade below. Read off an object rather than destructured in the
  //: signature, so a listener that passes its event here reads it as false.
  const quiet = options?.quiet === true;
  const grid = $("library-grid");
  if (!grid) return;
  const query = ($("library-search")?.value || "").trim().toLowerCase();
  let items = renderLibrary.matching(query);
  // "meeting" isn't a real kind (item.kind is still "note"), a meeting note
  // is a real, finished note, unlike a draft, so it stays reachable from
  // "Everything" too and doesn't get its own excluded bucket there. The chip
  // is a client-side tag filter over the same notes the Notes chip shows,
  // not a second list the server computes.
  if (libraryKind === "meeting") {
    items = items.filter((i) => i.kind === "note" && (i.tags || []).includes("meeting"));
  } else if (libraryKind !== "all") items = items.filter((i) => i.kind === libraryKind);
  else {
    // Two kinds stay out of the mixed list. Deleted things are not part of
    // "everything you have made", they are things you decided you had not , 
    // and the Include-bin toggle is how you ask for them anyway.
    //
    // **Activity is out unconditionally, and that is not a toggle worth
    // offering.** Measured on a small notebook: 164 activity rows against 13
    // things, so "Everything" was 93% log. A log is a record *about* the
    // notebook rather than a thing in it, and burying twelve documents under
    // it would make the default view useless in exactly the way a management
    // screen must not be. Its own chip shows it in full.
    // Drafts join activity in being excluded from "Everything": they are
    // unfinished by definition, and a draft appearing as a first-class card
    // here was reported and fixed once already (see _notes() in
    // routes_library.py). The Drafts chip is how you ask for them.
    items = items.filter((i) => i.kind !== "activity" && i.kind !== "draft" && i.kind !== "highlight");
    if (!$("library-show-binned")?.checked) {
      items = items.filter((i) => i.kind !== "archived");
    }
    // Shelved notes are kept out of the way like activity: the "Archived" chip gives full access, and the mixed
    // view is exactly where an archived note would clutter the notebook it was archived to get out of.
    items = items.filter((i) => i.kind !== "shelved");
  }
  items = librarySorted(items);
  toggleLibrarySelection.keep(librarySelection, items, libraryKeyOf);
  libraryDockCount(items.length, query);
  const all = items;
  //: The count after a load or a filter, said once to a screen reader (audit 1028 S92).
  if (prefs.get("activeTab", null) === "library") announce(`Library: ${nounCount(items.length, "item")}`, { settle: 600, once: true });

  // The server sends the newest page of a big kind; say so under the grid
  // rather than let 200 cards pass for all of them.
  const whole = query ? renderLibrary.found(query) : libraryTruncated;
  const shown = (k) => (query ? all : libraryBaseItems).filter((i) => i.kind === k).length;
  //: A search's own kinds when it found more than a page of them (the meetings are among the notes).
  const cut = Object.keys(whole).filter((k) => (libraryKind === "all" || libraryKind === k) && (!query || (k in libraryTruncated && whole[k] > shown(k))));
  const cutNote = $("library-truncated");
  if (cutNote) {
    const name = (k) => LIBRARY_KINDS.find((x) => x.key === k)?.label.toLowerCase() || k;
    const said = cut.map((k) => `${shown(k).toLocaleString()} of ${whole[k].toLocaleString()} ${name(k)}`).join(", ");
    cutNote.classList.toggle("hidden", !cut.length);
    cutNote.textContent = cut.length ? `Showing ${said}. ${query ? "Add a word to narrow it." : "Search to reach the rest."}` : "";
  }

  // Sliced after filtering/sorting and before the render loop, as renderLibraryDocuments() does.
  const pageBar = $("library-pagination");
  if (libraryPageSize === "all" || !items.length) {
    pageBar?.classList.add("hidden");
  } else {
    const pageSize = Number(libraryPageSize);
    const totalPages = Math.max(1, Math.ceil(items.length / pageSize));
    libraryCurrentPage = Math.min(Math.max(1, libraryCurrentPage), totalPages);
    const start = (libraryCurrentPage - 1) * pageSize;
    items = items.slice(start, start + pageSize);
    pageBar?.classList.remove("hidden");
    //: The pages count what came back, not the notebook: when the server cut a kind the line says so (L-ui-modernisation-431).
    $("library-page-status").textContent = `Page ${libraryCurrentPage} of ${totalPages}${cut.length ? ", newest only" : ""}`;
    $("library-page-prev").disabled = libraryCurrentPage <= 1;
    $("library-page-next").disabled = libraryCurrentPage >= totalPages;
  }

  items = renderLibrary.log(items);
  //: **A render that was overtaken never draws** (tests/test_library_render_race.py).
  //: A cross-fade runs `updateDOM` a frame later, with the `items` it
  //: filtered now; Ctrl+K "Open the bin" ticked the bin before `/library`
  //: answered, the load then drew 142 cards, and the late fade drew its
  //: empty list over them ("Nothing of this kind yet.").
  const generation = ++libraryRenderGen;
  const updateDOM = () => {
    if (generation !== libraryRenderGen) return;
    renderLibrary.rows.begin(`${libraryKind}|${query}|${libraryCurrentPage}|${libraryView()}`, grid);
    grid.replaceChildren();
    grid.classList.toggle("library-list", libraryView() === "list" || libraryKind === "activity");
    rowActions.sameOnEvery(grid, items.map((item) => libraryCard.age(item))); // `.library-card-when`
    //: The cards below the window are skipped while the Library is away (`windowRows.lead`): `content-visibility: auto` draws every
    //: card within 3,000px of it, 460 elements of 752 on each return, 144 ms a press at 4x CPU and 104 without them.
    renderLibrary.lead?.stop();
    renderLibrary.lead = windowRows.lead?.(null, (card) => card.contains(document.activeElement), nearestScrollParent(grid), grid);
    // Same incremental renderer the Notes list uses. The Library holds notes, documents, images, chats and
    // skills together, so it is the one list that can be larger than any single collection in the app.
    renderIncrementally(grid, items, (item, i) => {
      const card = renderLibrary.rows.row(libraryKeyOf(item), "", () => (item.day ? libraryLog.heading(item) : libraryCard(item)));
      //: A run of one time says it once (`.library-card-when-repeat`); a log line is its time.
      card.classList.toggle("library-card-when-repeat", libraryKind !== "activity" && i > 0 && libraryCard.age(items[i - 1]) === libraryCard.age(item));
      renderLibrary.lead?.see([card]);
      return card;
    }, {
      //: The first chunk is one screen's cards, not sixty (audit 1029 X15): sixty cards were 3,300 nodes built in one
      //: task (170 to 240ms at 4x CPU) when a 1440px window shows about a dozen; the frame pump below carries on
      //: for as long as the sentinel is within 600px, so the grid still fills before it is scrolled to.
      initial: 12,
      budgetMs: 6,
      afterChunk: () => {
        renderLibraryContextBars();
        ensureLibraryGridStop(grid);
      },
    });

    renderLibrary.rows.end(grid, items.map(libraryKeyOf));
    renderLibrary.empty(items, query);
  };

  //: A cross-fade when somebody changed what the grid shows (a kind chip, the sort, cards and rows). **Not while
  //: typing in its search box**: each keystroke re-renders, so a search was a flicker per letter ("design notes"
  //: typed: raster 313ms with the fade, 109ms without). Not when the person asked for less motion. **Not for a render
  //: the person did not ask for** (INBOX 400): `loadLibrary` renders with `quiet` on every arrival of fresh data, the
  //: one after entering the tab too (500 notes, 50 documents, 40 chats, `f2-trace.js`: a 216 to 283ms frame gap on
  //: every switch to Library). **On the tab, not the page** (L-ui-modernisation-367): page-wide, it restyled every
  //: element, the companion's figure too: a filter chip with Atlas was a 2,535-element, 223 ms recalc at 4x (942
  //: elements, 86 ms off); scoped to `#tab-library` it is about 200 elements either way (scratch chip trace).
  const typing = document.activeElement?.id === "library-search";
  const still = reducedMotionWanted();
  const fade = $("tab-library")?.startViewTransition ? $("tab-library") : document;
  if (!fade.startViewTransition || typing || still || quiet) {
    updateDOM();
  } else {
    //: A newer render skips this one; its `ready` then rejects "Transition was skipped" with nobody listening
    //: (an unhandled error on going to the bin; L-general-475). The redraw itself still ran.
    const fading = fade.startViewTransition(() => updateDOM()) || {}; // a stub returns nothing
    for (const done of [fading.ready, fading.finished, fading.updateCallbackDone]) done?.catch?.(() => {});
  }
}

//: The items the words in the box keep, of every kind: the grid draws them and the chips count them.
renderLibrary.matching = (query) => {
  if (!query) return libraryItems;
  const heldWords = libraryPhrase.q === query ? libraryPhrase.words : null;
  const holds = (i, words) =>
    (i.kind === "note" && Boolean(heldWords?.has(i.id))) || `${i.title || ""}\n${i.preview || ""}`.toLowerCase().includes(words);
  if (libraryPhrase.q === query && libraryPhrase.ids) {
    return libraryItems.filter((i) => i.kind === "note" && libraryPhrase.ids.has(i.id) && (!libraryPhrase.rest || holds(i, libraryPhrase.rest)));
  }
  //: The server's answer is the whole of it, as Find has it. Only while there is none are the cards' own words read here.
  const answered = libraryServerQuery.toLowerCase() === query;
  //: With Semantic on, a note also matches if the meaning search returned it (`librarySemanticIds`).
  return libraryItems.filter((i) => (i.kind === "note" && librarySemanticIds?.has(i.id)) || (answered ? i.serverMatch === query : holds(i, query)));
};

//: How many of each kind that is: the server's own count, past the page it sent, or a tally when a phrase or Semantic chose.
renderLibrary.found = (query) => {
  if (!query) return null;
  const said = refreshLibraryServerSearch.said;
  const plain = !librarySemanticIds && !(libraryPhrase.q === query && libraryPhrase.ids) && libraryServerQuery.toLowerCase() === query;
  if (plain) return said?.found || libraryCounts; // no `found`: the words ask for nothing, so everything is here
  const tally = {};
  for (const item of renderLibrary.matching(query)) {
    tally[item.kind] = (tally[item.kind] || 0) + 1;
    if (item.kind === "note" && item.tags?.includes("meeting")) tally.meeting = (tally.meeting || 0) + 1;
  }
  return tally;
};

//: The server did not answer this search: that is not a search that found nothing.
renderLibrary.failed = (query) => Boolean(query) && refreshLibraryServerSearch.failed === $("library-search").value.trim();

//: Why the words found nothing, when the answer said why ("a minus sign only leaves things out"): it stands in the empty
//: page for "Try fewer words", and not a second time in the chips' row, which a phone cuts.
renderLibrary.reason = (query) => {
  const said = libraryServerQuery.toLowerCase() === query.toLowerCase() ? refreshLibraryServerSearch.said : null;
  return said?.notices?.length && !Object.values(said.found || {}).some(Boolean) ? said.notices.join(" ") : "";
};

renderLibrary.nothing = (query, bin, madeAnything) => {
  if (renderLibrary.failed(query)) return "The search did not finish";
  //: Named when Find holds some: "Nothing matches" beside "5 reminders in Find" were two answers.
  const elsewhere = Object.values(refreshLibraryServerSearch.said?.elsewhere || {}).some(Boolean);
  if (query) return `Nothing ${elsewhere ? "in the Library " : ""}matches “${$("library-search").value.trim()}”`;
  if (bin) return "The bin is empty";
  if (!madeAnything) return "Nothing here yet";
  const kindName = libraryKind === "all" ? "" : LIBRARY_KINDS.find((k) => k.key === libraryKind)?.label;
  return LIBRARY_EMPTY_SAYS[libraryKind] || (kindName ? `No ${kindName.toLowerCase()} yet.` : "Nothing of this kind yet.");
};

renderLibrary.log = (items) => (libraryKind === "activity" ? libraryLog(items) : items);

//: What the page says when it has nothing to show, and the one press that starts it.
renderLibrary.empty = (items, query) => {
  const empty = $("library-empty");
  empty.classList.toggle("hidden", items.length > 0);
  $("library-empty-clear")?.classList.toggle("hidden", !(query && !items.length));
  //: **An empty state says the next step, and offers it** (INBOX 266 part
  //: 1). Measured on a new notebook: the Library's first screen said
  //: "Nothing of this kind yet." under an "Everything 0" chip, because the
  //: test for a new notebook was `!libraryItems.length` and the log counts
  //: as items: 35 activity rows (the unlock, the first settings) on a
  //: notebook with nothing in it, so the one message written for a new
  //: person never showed. Activity is a record about the notebook, not a
  //: thing in it, so it does not count as having made anything. And the
  //: state now carries the create action beside it, the same one the dock's
  //: Create button runs for this kind, so the next step is one press from
  //: the sentence that suggests it rather than a hunt for the dock.
  const madeAnything = libraryItems.some((i) => i.kind !== "activity" && i.kind !== "highlight");
  const createBtn = $("library-empty-create");
  const dockCreate = $("library-new-doc");
  //: Not on the archive either (libtl-0926): nothing is made archived, a
  //: thing is archived from its own menu, and a Create beside "Nothing
  //: archived" offered to make something that would not appear here.
  const offerCreate = !query && !items.length && !["activity", "archived", "shelved", "highlight"].includes(libraryKind);
  if (createBtn) {
    createBtn.classList.toggle("hidden", !offerCreate || !dockCreate);
    if (offerCreate && dockCreate) {
      createBtn.replaceChildren(...[...dockCreate.childNodes].map((n) => n.cloneNode(true)));
      createBtn.title = dockCreate.title;
    }
  }
  const bin = libraryKind === "archived" && !query;
  const fresh = !items.length && !query && !madeAnything && !bin;
  const freshText = $("library-empty-text");
  setLabel(empty.querySelector(".empty-icon"), query ? "ph:magnifying-glass" : bin ? "ph:trash" : "ph:books");
  freshText.textContent = renderLibrary.failed(query) ? "The app could not read everything just now. Change the words to try again." : renderLibrary.reason(query) || (query ? "Try fewer words, or clear the search." : bin ? `What you delete stays here for ${nounCount(renderLibrary.binDays(), "day")}, then it is cleared.` : fresh ? "Make a document, a diagram, a board or a map, or upload a file." : "");
  freshText.classList.toggle("hidden", !freshText.textContent);
  empty.querySelector(".help-atlas")?.classList.toggle("hidden", !fresh); // it asks what the Library is for
  if (!items.length) $("library-empty-title").textContent = renderLibrary.nothing(query, bin, madeAnything);
};

//: A card whose id was not drawn last time fades in (L462), never on the first draw or a changed view.
renderLibrary.rows = windowRows.keyed(true);

// What you can do to a thing without leaving the surface you found it on. A
// library that could only *show* you a document would send you to the Documents
// page to rename it and to the bin panel to restore a note, which is the
// scatter it was built to end.
//
// One ⋯ per card rather than a row of icons, the same choice the note cards
// and the chat list already make: three buttons on a card this size is most of
// the card, and the actions are things you do occasionally to a thing you are
// mostly here to open.
// **Copy title, and copy a link to it** (pass2.md, micro-conventions). A
// title is what you paste into a message; a `[[wiki link]]` is what a note or
// a document uses to point at a document (the "/" menu writes the same, and
// `resolveWikiTarget` opens it); an app link is the address that opens the
// thing in this app (INBOX 483, `appLinkMenuItem`, router.js). A note has no
// wiki link here: an untitled one is named by its first sixty characters,
// which is not a name a link can be trusted to find.
//: A property, not a global name (the scope ratchet): only the wrapper below calls it.
withLibraryCopyActions.copies = function libraryCopyActions(kind, title, id) {
  const name = String(title || "").replace(/^#{1,6}\s+/, "").trim();
  if (!name || kind === "activity" || kind === "tag" || kind === "highlight") return [];
  const out = [
    //: A card with only this one gets it as a button, which is handed over to flash its tick.
    makeMenuItem("ph:copy Copy title", "Copy the name to the clipboard", (button) => copyToClipboard(name, button)),
  ];
  if (libraryIsDoc(kind)) {
    out.push(
      makeMenuItem("ph:brackets-square Copy wiki link", "Copy a [[wiki link]] to paste into a note or a document", () =>
        copyToClipboard(`[[${name}]]`)
      )
    );
  }
  if (id != null && ["note", "document", "chat", "board", "map"].includes(kind)) out.push(appLinkMenuItem(kind, id));
  else if (id != null && libraryIsDoc(kind)) out.push(appLinkMenuItem("document", id));
  return out;
};

//: A quiz or deck's first row (L-chat-285): take it again in Chat, from the notes as they are now.
libraryActions.retake = (item) =>
  item.kind === "quiz" || item.kind === "deck"
    ? [makeMenuItem(item.kind === "quiz" ? "ph:exam Retake in Chat" : "ph:cards Study in Chat", "Take it again in Chat, from the notes as they are now", () => openLibraryItem(item))]
    : [];

//: Before the first destructive row, so Delete stays the last thing in the
//: menu, where every menu in the app keeps it.
function withLibraryCopyActions(items, kind, title, id) {
  const copies = withLibraryCopyActions.copies(kind, title, id);
  //: Before Archive as well as Delete, so the rows that put a thing away stay
  //: together at the end rather than the copies splitting them.
  const put = /\b(Delete|Move to bin|Remove|Archive|Unarchive)\b/;
  const at = items.findIndex((it) => put.test(it.label || ""));
  //: A long menu keeps its copies behind one row (INBOX 1469).
  const kept = items.length + copies.length > 8 ? [{ label: "ph:copy Copy", items: copies }] : copies;
  const all = at === -1 ? [...items, ...kept] : [...items.slice(0, at), ...kept, ...items.slice(at)];
  //: **Grouped past five rows** (DESIGN.md, the recipe index): a note's card
  //: menu is seven rows, and it read as one list (menus.js). Three groups,
  //: named by what the rows do rather than listed per kind, so every kind's
  //: menu gets them from here: what you do with the thing, the two copies,
  //: and the rows that put it away. `kebabMenu` draws a hairline wherever
  //: the name changes; a menu of five or fewer declares nothing, as before.
  if (all.length <= 5) return all;
  return all.map((it) => ({
    ...it,
    group: kept.includes(it) ? "copy" : put.test(it.label || "") ? "end" : "act",
  }));
}

function libraryActions(item) {
  const reload = () => loadLibrary();
  if (item.kind === "chat") {
    return libraryActions.chat(item, reload);
  }
  if (libraryIsDoc(item.kind)) {
    return [...libraryActions.retake(item),
      ...libraryNewDocument.actions(item, reload),
      //: A diagram's picture (DOCUMENTS_PLAN 22, R10): drawn in the frame on the press, by the lazy export file.
      ...(item.kind === "diagram" ? [["ph:file-svg Save as SVG", "svg"], ["ph:file-png Save as PNG", "png"], ["ph:image Copy as picture", "picture"]].map(([label, how]) =>
        makeMenuItem(label, "", async () => {
          //: diagram-embed.js hangs itself on `diagramModel` (documents-mermaid.js, the library bundle), so that bundle comes first; opened from the Library on a fresh boot it is not there yet.
          if ((await ensureModule("library")) && (await ensureModule("diagramEmbed"))) diagramModel.embed.outDoc(item.id, how);
        })) : []),
    ];
  }
  if (item.kind === "archived") {
    const bin = binRoutes(item);
    return [
      makeMenuItem("ph:arrow-u-up-left Restore", `Put this ${bin.noun} back`, async () => {
        if (await bringBack([item])) toast(voiceLine("done", "Restored"));
      }),
      // The bin's other half. Without it the Library can show you a binned
      // note and take you back to the old panel to get rid of it, which is the
      // two-places problem the move was for.
      makeMenuItem("ph:trash Delete for good", `Permanently delete this ${bin.noun}`, async () => {
        await lazyScript("/js/status-late.js");
        const stays = bin.noun === "note" ? await remindersStay([item.id], true) : "";
        if (!(await confirmDialog(`Delete this ${bin.noun} permanently?\n\nThis cannot be undone.${stays}`))) return;
        const gone = await apiJson(bin.purge, { method: "DELETE" }).catch((e) => toast(e.message, true));
        if (gone) undoStoreClear.purged(bin.noun, item.id);
        reload();
      }),
    ];
  }
  if (item.kind === "shelved") {
    // Notes, chats and documents all land in "shelved" (routes_library.
    // _shelved), each with its own unarchive route/method and its own
    // "bring it back to..." wording: `subtype` is what tells them apart.
    const UNARCHIVE = {
      note: { url: `/entries/${item.id}/unarchive`, method: "POST", noun: "note", reload: () => refreshEntries([item.id]) },
      chat: { url: `/conversations/${item.id}/unarchive`, method: "PUT", noun: "chat", reload: () => loadConversationList() },
      document: { url: `/documents/${item.id}/unarchive`, method: "PUT", noun: "document", reload: () => {} },
    };
    const target = UNARCHIVE[item.subtype] || UNARCHIVE.note;
    return [
      makeMenuItem(
        "ph:arrow-u-up-left Unarchive",
        `Bring this ${target.noun} back into your notebook`,
        async () => {
          const done = await apiJson(target.url, { method: target.method }).catch((e) => toast(e.message, true));
          if (done !== undefined) {
            const archive = target.url.replace(/unarchive$/, "archive");
            pushRoutePairUndo(`Unarchived a ${target.noun}`, [archive, target.method], [target.url, target.method], () => Promise.all([loadLibrary(), target.reload()]));
            toast(voiceLine("done", "Unarchived"));
          }
          reload();
          target.reload();
        }
      ),
      // No delete-for-good here: an archived item was never at risk of
      // being lost, that's the whole difference from the bin above, so
      // the only way out of this list is back to the notebook.
    ];
  }
  if (item.kind === "note") {
    return [
      makeMenuItem("ph:arrow-square-out Open in Notes", "Show this note in the list", () => flashEntry(item.id)),
      makeMenuItem("ph:columns Open beside", "Read it beside the page you are on", () => openBeside("note", item.id)),
      makeMenuItem("ph:graph Show in graph", "Open the graph centred on this note", () => showNoteInGraph(item.id)),
      makeMenuItem("ph:chat-circle Ask Atlas about this", "Start a chat about this note", () =>
        askAtlasAboutThing("note", item.title, item.id)
      ),
      //: The two rows the Notes card's menu has and this twin did not
      //: (WORLD_CLASS_PLAN 1.3, row 15). Link to is a picker here: the Notes
      //: list's two-click link mode needs both notes on one screen.
      makeMenuItem("ph:alarm Remind me", "Set a reminder about this note", () =>
        remindAbout({ title: item.title, entryId: item.id })
      ),
      makeMenuItem("ph:link Link to…", "Connect this note to another one", () => linkNoteFromLibrary(item)),
      makeMenuItem("ph:copy Duplicate", "Make a copy of this note, opens ready to edit", () => ensureModule("entryMenu").then((ok) => ok && fillEntryMenu.duplicate({ id: item.id }))),
      // BACKLOG.md §95 item D.14: "Full export exists. There is no way to
      // hand one note to someone." Same route shape and menu placement as
      // the Document kind's own "Download .md" a few lines up.
      makeMenuItem("ph:download-simple Download .md", "Save a copy of this note as a markdown file", () => {
        downloadFromApi(`/entries/${item.id}/export.md`, "note.md");
      }),
      makeMenuItem("ph:archive Archive", "Keep it, but out of the way, not the bin", async () => {
        const archived = await apiJson(`/entries/${item.id}/archive`, { method: "POST" }).catch((e) => toast(e.message, true));
        if (archived !== undefined) {
          pushRoutePairUndo("Archived a note", [`/entries/${item.id}/unarchive`, "POST"], [`/entries/${item.id}/archive`, "POST"], () => Promise.all([loadLibrary(), refreshEntries([item.id])]));
          toast(voiceLine("done", `Archived “${item.title}”`));
        }
        reload();
        refreshEntries([item.id]);
      }),
      makeMenuItem("ph:trash Move to bin", "Bin this note: recoverable", async () => {
        try {
          await apiJson(`/entries/${item.id}`, { method: "DELETE" });
        } catch (e) {
          toast(e.message, true);
          return;
        }
        reload();
        refreshEntries([item.id]);
        //: The one bin action in the app without Undo on its toast: the
        //: Notes tab's had it (pushUndo, the undo bar and the toast agree),
        //: the Library's card menu did not. Same recipe, same words.
        const restoreIt = async () => {
          await apiJson(`/entries/${item.id}/restore`, { method: "POST" });
          reload();
          refreshEntries([item.id]);
        };
        const binIt = async () => {
          await apiJson(`/entries/${item.id}`, { method: "DELETE" });
          reload();
          refreshEntries([item.id]);
        };
        const action = pushUndo("Moved a note to the bin", restoreIt, binIt);
        await lazyScript("/js/status-late.js");
        toastAction(`Moved ${toastName(item.title, "the note")} to the bin.${await remindersStay([item.id])}`, "Undo", async () => {
          settleUndoFromToast(action);
          await restoreIt();
          toast(`Restored ${toastName(item.title, "the note")}.`);
        }, { also: GO_TO_BIN });
      }),
    ];
  }
  if (item.kind === "tag") {
    return [
      makeMenuItem("ph:pencil-simple Rename", "Rename this tag everywhere (merge if it exists)", async () => {
        const next = await promptDialog(`Rename the tag “${item.title}”`, item.title, { required: true });
        if (!next || next === item.title) return;
        if (!(await ensureModule("tagManager"))) return;
        await runTagEdit(`Renamed “${item.title}” to “${next}”`, "/tags/rename", { old: item.title, new: next }, { [item.title]: next });
        reload();
      }),
      makeMenuItem("ph:trash Remove everywhere", "Take this tag off every note", async () => {
        if (!(await ensureModule("tagManager"))) return;
        await removeTagsEverywhere([item.title]);
        reload();
      }),
    ];
  }
  // An activity row is a record of something that already happened. There is
  // nothing to do to it, so it gets no menu at all rather than an empty one.
  if (item.kind === "activity") return [];
  // A passage is part of its note: opening the card is the one thing to do.
  if (item.kind === "highlight") return [];
  if (item.kind === "file" || item.kind === "image") {
    const door = libraryActions.door(item);
    return [
      // `window.open` never attaches the `X-Auth-Token` header a plain
      // navigation can't carry: the same gap `mediaSrc` already exists to
      // close for `<img src>`, just missed here. Every notebook with a
      // password set (the normal case) 401'd on Download until this.
      makeMenuItem("ph:download-simple Download", "Save this file", () => {
        //: `downloadFromApi`, not `window.open`: in the desktop window a new
        //: window goes to the system browser, which holds neither the header
        //: nor the media cookie (WORLD_CLASS_PLAN §12, S1), and this app's
        //: own save path is the one that works in both shells.
        downloadFromApi(door.get, item.title || "file");
      }),
      //: The same way into a chat every other object's menu offers (INBOX
      //: 393's vocabulary); a file's read text and caption are searchable by
      //: the agent, so the question has something to answer from.
      makeMenuItem("ph:chat-circle Ask Atlas about this", "Start a chat about this file", () =>
        askAtlasAboutThing("file", item.title, (door.get || "").split("?")[0])
      ),
      //: A file is not a note, so its reminder is the words alone (no jump back).
      makeMenuItem("ph:alarm Remind me", "Set a reminder about this file", () => remindAbout({ title: item.title })),
      // Live-reported: an uploaded file "can't be deleted", true for its
      // own ⋯ menu specifically; bulk-select delete already worked
      // (`library-bulk-delete` already has a `file` branch), but nothing
      // offered it from the one place someone looks first.
      makeMenuItem("ph:trash Move to bin", "Move this file to the bin", async () => {
        const gone = await apiJson(door.del, { method: "DELETE" }).catch((e) => toast(e.message, true));
        if (gone) {
          pushTokenUndo(`Moved “${item.title}” to the bin`, [{ del: [door.del, "DELETE"], restore: door.restore, token: gone.undo_token }], reload,
            `Moved “${item.title}” to the bin.`, { also: GO_TO_BIN });
        }
        reload();
      }),
    ];
  }
  return [];
}
//: Where a file's bytes, its delete and its way back are. A file on a note and one uploaded to the Library are two
//: tables whose ids meet, so an upload asked for as `/files/5` would be somebody else's file (L-general-3341).
libraryActions.door = (item) => {
  if (item.source !== "media") return { get: `/files/${item.id}`, del: `/files/${item.id}`, restore: "/files/restore" };
  return { get: item.url || item.thumb_url, del: `/media/${item.id}`, restore: "/media/restore" };
};
//: The chat row's menu, split from `libraryActions`.
libraryActions.chat = (item, reload) => {
  return [
    makeMenuItem(
      item.pinned ? "ph:push-pin-slash Unpin" : "ph:push-pin Pin",
      item.pinned ? "Let this chat sort by date again" : "Keep this chat at the top",
      async () => {
        const pinned = await apiJson(`/conversations/${item.id}/pin`, {
          method: "PUT",
          body: JSON.stringify({ pinned: !item.pinned }),
        }).catch((e) => toast(e.message, true));
        if (pinned) chatWriteRecord("chatPinUndo", item.id, !item.pinned);
        reload();
      }
    ),
    makeMenuItem("ph:pencil-simple Rename", "Rename this chat", async () => {
      if (!(await lazyScript("/js/sheets-selects-late.js"))) return;
      const next = await promptTitle("Rename this chat", item.title);
      if (!next) return;
      const renamed = await apiJson(`/conversations/${item.id}`, {
        method: "PUT",
        body: JSON.stringify({ title: next }),
      }).catch((e) => toast(e.message, true));
      if (renamed) chatWriteRecord("chatTitleUndo", item.id, item.title, next);
      reload();
      loadConversationList();
    }),
    makeMenuItem("ph:archive Archive", "Keep it, but out of the way, not deleted", async () => {
      const archived = await apiJson(`/conversations/${item.id}/archive`, { method: "PUT" }).catch((e) =>
        toast(e.message, true)
      );
      if (chatConv && chatConv.id === item.id) newChatConversation();
      reload();
      await loadConversationList();
      if (archived) chatWriteRecord("chatArchiveUndo", item.id, item.title);
    }),
    makeMenuItem("ph:trash Delete", "Delete this chat", async () => {
      if (!(await confirmDialog(`Delete the chat “${item.title || "Untitled"}”?`))) return;
      const gone = await apiJson(`/conversations/${item.id}`, { method: "DELETE" }).catch((e) => {
        toast(e.message, true);
        return null;
      });
      if (chatConv && chatConv.id === item.id) newChatConversation();
      reload();
      loadConversationList();
      chatDeleteUndo(gone, reload);
    }),
  ];
};

//: **The bin holds ten kinds** (WORLD_CLASS_PLAN 5 item 10): notes (with boards and maps), documents, reminders,
//: OCR readings, recordings, pictures, files, bookmarks, goals and contacts (L-general-3330), told apart by `subtype`
//: (`routes_library._archive`). Restore is one route for every kind with a
//: bin mark (`POST /bin/{kind}/{id}/restore`, audit 1031 row 2a); `bin` is
//: the kind's own DELETE (Undo of a restore), and purge stays per kind.
function binRoutes(item) {
  const kind = item.subtype;
  const one = { restore: `/bin/${item.subtype}/${item.id}/restore`, reload: () => {} };
  //: A deleted OCR reading (WORLD_CLASS_PLAN 28.4 row 2) goes back to the
  //: page or the file it was read from: a former value of a file's text, not
  //: a row with a bin mark, so it keeps its own restore.
  if (kind === "reading") {
    return { noun: "reading", restore: `/reading-bin/${item.id}/restore`, purge: `/reading-bin/${item.id}/purge`, reload: () => renderLibraryImagesGallery() };
  }
  //: A deleted picture or file (L-general-4623): its id is its token in the bin, and it goes back by that.
  if (kind === "picture" || kind === "file") {
    const base = item.source === "attachment" ? "/files" : "/media";
    return { noun: kind, restore: `${base}/restore`, base, token: item.id, purge: `/file-bin/${item.id}`, reload: () => renderLibraryImagesGallery() };
  }
  if (kind === "document") return { ...one, noun: "document", bin: `/documents/${item.id}`, purge: `/documents/${item.id}/purge` };
  if (kind === "reminder") return { ...one, noun: "reminder", bin: `/reminders/${item.id}`, purge: `/reminders/${item.id}/purge`, reload: () => loadReminders() };
  //: A deleted recording (WORLD_CLASS_PLAN 28.5 row 6), its audio kept.
  if (kind === "recording") return { ...one, noun: "recording", bin: `/recordings/${item.id}`, purge: `/recordings/${item.id}/purge` };
  //: What a person keeps: the list it left is drawn again when it is there to draw.
  const kept = { bookmark: () => renderBookmarks(), goal: () => document.dispatchEvent(new CustomEvent("goals:show")), contact: () => window.renderContacts?.() }[kind];
  if (kept) return { ...one, noun: kind, bin: `/${kind}s/${item.id}`, purge: `/${kind}s/${item.id}/purge`, reload: kept, redraw: kept };
  return { ...one, noun: "note", bin: `/entries/${item.id}`, purge: `/entries/${item.id}/purge`, reload: () => refreshEntries([item.id]) };
}

//: Link a Library note to another, chosen from a picker. The same route the
//: Notes list's Link mode completes on (`POST /entries/{id}/links`).
async function linkNoteFromLibrary(item) {
  const other = await pickEntryDialog("Link to which note?");
  if (!other) return;
  if (other.id === item.id) {
    toast("A note can't be linked to itself.", "info");
    return;
  }
  try {
    const made = await apiJson(`/entries/${item.id}/links`, { method: "POST", body: JSON.stringify({ target_id: other.id }) });
    offerUndo.shown(await pushLinkCreateUndo(item.id, other.id, made, { target_id: other.id }), voiceLine("done", "Linked"));
  } catch (error) {
    toast(error.message, true);
    return;
  }
  refreshEntries([item.id, other.id]);
}

renderLibrary.binDays = () => (prefsCache ? prefsCache.recycle_bin_days : 30);
// The two strips that only appear when they have something to say.
function renderLibraryContextBars() {
  // The bin's own controls, where the bin now is. "Empty now" used to live in
  // a panel behind a sidebar button; a Bin filter you can look at but not
  // empty is half a move, and half a move leaves the user with two places.
  const binBar = $("library-binbar");
  const count = libraryCounts.archived || 0;
  //: An empty bin has nothing to empty and says so once, in the empty state (`renderLibrary`).
  const showingBin = libraryKind === "archived" && count > 0;
  binBar.classList.toggle("hidden", !showingBin);
  if (showingBin) {
    // "Kept for N days" came down from the deleted #bin-panel, which is the
    // one thing it said that this bar did not. It is the difference between a
    // bin you can trust to clear itself and one you assume you have to empty.
    $("library-bin-note").textContent =
      `Each is kept for ${nounCount(renderLibrary.binDays(), "day")}, then cleared. Open one to read it, or tick several to restore them.`;
  }
  // The audit trail's one action, on its own screen (BACKLOG 115 row 11).
  $("library-activitybar").classList.toggle("hidden", libraryKind !== "activity");
  $("library-view").classList.toggle("hidden", libraryKind === "activity"); // a log is always rows

  const bar = $("library-selectbar");
  const chosen = [...librarySelection];
  bar.classList.toggle("hidden", chosen.length === 0);
  //: Every tick shows while anything is ticked; see `.is-choosing` in
  //: 07-whiteboard-misc.css for why this is a class and not a `:has()`.
  $("library-grid").classList.toggle("is-choosing", chosen.length > 0);
  if (!chosen.length) return;
  $("library-selected-count").textContent =
    `${chosen.length} selected`;
  // Restore only makes sense for binned notes, and offering it for a document
  // is offering a button that cannot work.
  const allBinned = chosen.every((key) => key.startsWith("archived:"));
  $("library-bulk-restore").classList.toggle("hidden", !allBinned);
  bar.classList.toggle("is-bin", allBinned);
  //: Tags, category and a property for the notes ticked (WORLD_CLASS_PLAN
  //: decision 65, L-world-class-392): the dialogs the Notes bar opens, given
  //: the notes' ids. Documents, chats and files carry none of the three.
  const more = $("library-batch-more-host");
  const notes = () => librarySelectedItems().filter((i) => i.kind === "note").map((i) => i.id);
  if (!more.childElementCount) {
    more.appendChild(kebabMenu([
      { label: "ph:tag Tags…", run: () => openBulkTags(notes()), group: "edit" },
      { label: "ph:folder-simple Move to category…", run: () => chooseNoteCategory(notes()), group: "edit" },
      { label: "ph:list-dashes Set a property…", run: () => openBulkProperty(notes()), group: "edit" },
    ], "More for the selected notes"));
  }
  more.classList.toggle("hidden", !chosen.some((key) => key.startsWith("note:")));
}

function librarySelectedItems() {
  return libraryItems.filter((item) => librarySelection.has(libraryKeyOf(item)));
}

function toggleLibrarySelection(item, on) {
  const key = libraryKeyOf(item);
  if (on) librarySelection.add(key);
  else librarySelection.delete(key);
  renderLibraryContextBars();
}

//: **A selection is of what the list shows** (the Notes list's rule, INBOX 432):
//: a row that a search, a filter or a sub-tab hides leaves it, so Delete never
//: acts on what is out of sight, and a kept row is the fresh one. Every Library
//: list asks here; the answer is whether any row left.
toggleLibrarySelection.keep = (selection, rows, keyOf) => {
  if (!selection.size) return false;
  const held = selection.size;
  const shown = new Map(rows.map((row) => [keyOf(row), row]));
  for (const key of [...selection.keys()]) {
    if (!shown.has(key)) selection.delete(key);
    else if (selection instanceof Map) selection.set(key, shown.get(key));
  }
  return selection.size < held;
};

// **A title and a preview that say the same words twice.** A note with no
// heading is titled by its own first 60 characters, and its preview is the
// same text from the start, so the card printed "Call the dentist about the
// appointment on Thursday;…" in bold and then "Call the dentist about the
// appointment on Thursday; ask about the retainer." under it: the one
// sentence twice, measured on four of eleven seeded note cards. A document's
// preview repeats its title the same way ("Design system notes Surface
// tiers…"). What Apple Notes and Bear draw is the first line as the title and
// the rest as the preview, and that is the rule here:
// - the preview begins with the whole title: the preview is what follows it;
// - the title was cut short (it ends in "…") and the preview carries on from
//   it: the title becomes the whole first sentence when that is short enough
//   to be a title (the title's own two-line clamp ellipsises it where it has
//   to), and the preview is the sentences after it; a first sentence too
//   long to be a title keeps the cut title, and the preview carries on from
//   the cut with a leading "…", so no word is printed twice either way.
// Anything else is left exactly as it was.
const LIBRARY_TITLE_SENTENCE_MAX = 140;
const LIBRARY_CLIPPED_TITLE = 60;

// **A sub-tab keeps its place.** Measured: scrolled 400px down the All view,
// over to Notes and back, and the Library was at the top again (the Notes
// list, whose scroller is <main>, kept its 500px). Each sub-tab scrolls in its
// own section, and a section that is hidden with its tab loses its offset, then
// comes back empty while its list is fetched and rebuilt.
//
// So the offset a person scrolled to is remembered per section and put back
// once the section is showing and its content is tall enough to hold it. Only
// a scroll a person made counts: the one the browser makes when a list is
// emptied and refilled (the offset clamps to 0 on the way) is not somebody
// choosing the top.
function keepLibraryScroll() {
  const saved = new Map();
  const pending = new Set();
  const sections = [...document.querySelectorAll("#tab-library .library-view-section")];
  const restore = (entries) => {
    //: **Whether a section is showing comes from the entries, not from the
    //: page** (lag trace, 2026-11-11). This used to read `clientHeight` of all eight
    //: sections on every delivery, and a read after any earlier observer's
    //: write is a full layout: measured with 34k nodes in the Images grid and
    //: an earlier observer writing the grid, 4x CPU, 13 deliveries cost 1.9s
    //: (150ms each), almost all of it forced layout. An entry already carries
    //: the size it was delivered with, so a section is shown when its own
    //: border box has height, or (when only a child was delivered) when that
    //: child has. A section with nothing delivered is left alone: nothing
    //: about it changed. The one remaining read, `scrollHeight`, is only for
    //: a section that is showing again with an offset still to put back.
    const shown = new Map();
    for (const entry of entries) {
      const own = sections.includes(entry.target);
      const el = own ? entry.target : entry.target.parentElement;
      if (!own && !sections.includes(el)) continue;
      const size = entry.borderBoxSize?.[0]?.blockSize ?? entry.contentRect.height;
      if (own) shown.set(el, size > 0);
      else if (size > 0 && !shown.has(el)) shown.set(el, true);
    }
    //: Read every section, then put the offsets back (INBOX 1446).
    const put = [];
    for (const [el, isShown] of shown) {
      const want = saved.get(el.id) || 0;
      if (!isShown) {
        if (want) pending.add(el.id);
        continue;
      }
      if (!pending.has(el.id)) continue;
      if (el.scrollHeight - el.clientHeight >= want) {
        put.push([el, want]);
        pending.delete(el.id);
      }
    }
    for (const [el, want] of put) el.scrollTop = want;
  };
  const observer = typeof ResizeObserver === "function" ? new ResizeObserver(restore) : null;
  for (const el of sections) {
    let userAt = 0;
    const mark = () => {
      userAt = performance.now();
    };
    for (const name of ["wheel", "touchmove", "keydown", "pointerdown"]) {
      el.addEventListener(name, mark, { passive: true });
    }
    el.addEventListener(
      "scroll",
      () => {
        if (performance.now() - userAt > 1000) return;
        saved.set(el.id, el.scrollTop);
        pending.delete(el.id);
      },
      { passive: true }
    );
    observer?.observe(el);
    for (const child of el.children) observer?.observe(child);
  }
}
