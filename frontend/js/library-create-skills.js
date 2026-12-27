// library-create-skills.js: the create picker and the skill cards, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

// --- bulk actions -------------------------------------------------------------
// The reason the Library is a management screen rather than a nicer list:
// doing one thing to nine things. Every one of these confirms with a *count*,
// because "delete 9 items" is the sentence that stops a mistake and "are you
// sure?" is the one that doesn't.
onSurface("library", () => {
  $("library-clear-selection").addEventListener("click", () => {
    librarySelection = new Set();
    renderLibrary();
  });
});
onSurface("library", () => {
  $("library-bulk-open").addEventListener("click", () => {
    const chosen = librarySelectedItems();
    if (!chosen.length) return;
    // One thing opens; several would be several tab switches ending wherever the
    // last one landed, so the honest answer is to open the first and say so.
    if (chosen.length > 1) toast(`Opening the first of ${chosen.length}.`);
    openLibraryItem(chosen[0]);
  });
});
//: **Out of the bin, whatever the kinds** (one card's Restore, or the ticked ones'): how many came back, with one
//: Undo for them all. What did not is counted and says why; a reading has no way back in, so it has no Undo. Notes
//: come first, since a file of one goes back only to a note that is there.
async function bringBack(items) {
  const send = (step) =>
    apiJson(step.bin.restore, { method: "POST", ...(step.bin.token ? { body: JSON.stringify({ token: step.bin.token }) } : {}) });
  const back = [];
  const refused = [];
  for (const item of [...items].sort((a, b) => (b.subtype === "note") - (a.subtype === "note"))) {
    const step = { item, bin: binRoutes(item) };
    try {
      step.made = await send(step);
      back.push(step);
    } catch (error) {
      refused.push(error);
    }
  }
  const redraw = () => Promise.all([loadLibrary(), loadEntries(), loadReminders(), ...(back.some((step) => step.bin.token) ? [renderLibraryImagesGallery()] : []), ...[...new Map(back.map(({ bin }) => [bin.noun, bin.redraw])).values()].map((draw) => draw?.())]);
  const undoable = back.filter((step) => step.bin.bin || step.bin.token);
  if (undoable.length) {
    pushUndo(
      `Restored ${undoable.length === 1 ? `“${undoable[0].item.title}”` : nounCount(undoable.length, "item")} from the bin`,
      async () => {
        for (const step of undoable) {
          const gone = await apiJson(step.bin.token ? `${step.bin.base}/${step.made.id}` : step.bin.bin, { method: "DELETE" });
          if (step.bin.token) step.bin.token = gone.undo_token;
        }
        await redraw();
      },
      async () => {
        for (const step of undoable) step.made = await send(step);
        await redraw();
      }
    );
  }
  const failed = refused.length;
  if (refused.some((error) => !(error.status < 500))) {
    toast(`${nounCount(failed, "item")} couldn't be restored.`, true, { action: ["Reload the list", loadLibrary] });
  } else if (failed) {
    toast(failed === 1 ? refused[0].message : `${nounCount(failed, "item")} couldn't be restored. ${refused[0].message}`, "info");
  }
  redraw().catch(() => {});
  return back.length;
}
//: **Everything out of the bin at once** (L-general-10606): one request and one Undo, however many wait there.
async function restoreBin() {
  const send = (path, body) => apiJson(path, { method: "POST", ...(body && { body: JSON.stringify(body) }) });
  const redraw = () => Promise.all([loadLibrary(), loadEntries(), loadReminders(), renderLibraryImagesGallery(), renderBookmarks(), window.renderContacts?.()]);
  let last = await send("/bin/restore-all");
  redraw().catch(() => {});
  const { count, left, readings } = last;
  const said = [
    count ? `Restored ${nounCount(count, "item")}.` : "",
    left ? `${nounCount(left, "item")} couldn't be restored.` : "",
    //: One would take the place of the text its file has now.
    readings ? `${nounCount(readings, "reading")} ${readings === 1 ? "stays" : "stay"} in the bin: restore one from its own menu.` : "",
  ].filter(Boolean).join(" ");
  if (!count) {
    toast(said || "The bin is empty.", "info");
    return;
  }
  const turn = (path) => async () => {
    last = await send(path, last.moved);
    await redraw();
    if (last.kept) toast(`Kept ${nounCount(last.kept, "item")} you changed since.`, "info");
  };
  offerUndo(`Restored ${nounCount(count, "item")} from the bin`, said, turn("/bin/fill"), turn("/bin/restore-all"));
}
onSurface("library", () => {
  const button = $("library-bin-restore-all");
  button.addEventListener("click", async () => {
    button.disabled = true;
    await restoreBin().catch((error) => toast(error.message, true));
    button.disabled = false;
  });
});
onSurface("library", () => {
  $("library-bulk-restore").addEventListener("click", async () => {
    const chosen = librarySelectedItems().filter((i) => i.kind === "archived");
    if (!chosen.length) return;
    const restored = await bringBack(chosen);
    if (restored) toast(`Restored ${nounCount(restored, "item")}.`);
  });
});
onSurface("library", () => {
  $("library-bulk-delete").addEventListener("click", async () => {
    const chosen = librarySelectedItems();
    if (!chosen.length) return;
    // Binned notes are destroyed; everything else is deleted the way its own
    // menu deletes it. Saying which is which in the confirmation matters, 
    // "delete" means recoverable for a note and permanent for one already binned.
    const permanent = chosen.filter((i) => i.kind === "archived").length;
    //: Asked before anything goes: a purge unlinks a note's reminders, so none could be counted after it.
    const forGood = chosen.filter((i) => i.kind === "archived" && binRoutes(i).noun === "note").map((i) => i.id);
    await lazyScript("/js/status-late.js");
    const unlinked = await remindersStay(forGood, true);
    const stays = await remindersStay(chosen.filter((i) => i.kind === "note").map((i) => i.id));
    const ok = await confirmDialog(
      `Delete ${nounCount(chosen.length, "item")}?\n\n` +
        (permanent
          ? `${permanent} of them ${permanent === 1 ? "is" : "are"} already in the bin and will be deleted for good.`
          : "Notes, documents, pictures and files go to the bin. A chat leaves the Library, and Undo brings it back.") +
        unlinked
    );
    if (!ok) return;
    // Same fix as library-bulk-restore just above: a per-item failure used to
    // be swallowed by `.catch(() => {})` and still counted toward the
    // unconditional "Deleted N items." toast. Track what actually succeeded.
    let deleted = 0;
    //: What each recoverable delete needs to come back (INBOX 898): a note or a
    //: document its bin's restore, a chat the row its DELETE answered with.
    const comeBack = [];
    for (const item of chosen) {
      const route =
        item.kind === "archived"
          ? [binRoutes(item).purge, "DELETE"]
          : item.kind === "note"
            ? [`/entries/${item.id}`, "DELETE"]
            : libraryIsDoc(item.kind)
              ? [`/documents/${item.id}`, "DELETE"]
              : item.kind === "chat"
                ? [`/conversations/${item.id}`, "DELETE"]
                : item.kind === "file" || item.kind === "image"
                  ? [libraryActions.door(item).del, "DELETE"]
                  : null;
      if (!route) continue;
      try {
        const answer = await apiJson(route[0], { method: route[1] });
        deleted++;
        if (item.kind === "archived") undoStoreClear.purged(binRoutes(item).noun, item.id);
        if (item.kind === "note") comeBack.push({ route, back: [`/entries/${item.id}/restore`, "POST"] });
        else if (libraryIsDoc(item.kind)) comeBack.push({ route, back: [`/documents/${item.id}/restore`, "POST"] });
        else if (item.kind === "chat" && answer?.restore) comeBack.push({ route, chat: answer.restore });
        else if (answer?.undo_token) comeBack.push({ route, token: answer.undo_token, door: libraryActions.door(item) });
      } catch {
        // counted below
      }
    }
    if (comeBack.length) {
      const live = comeBack.map((c) => ({ ...c }));
      pushUndo(
        `Deleted ${nounCount(comeBack.length, "item")} from the Library`,
        async () => {
          for (const c of live) {
            if (c.chat) await apiJson("/conversations/restore", { method: "POST", body: JSON.stringify(c.chat) });
            else if (c.token) await apiJson(c.door.restore, { method: "POST", body: JSON.stringify({ token: c.token }) });
            else await apiJson(c.back[0], { method: c.back[1] });
          }
          await Promise.all([loadLibrary(), loadEntries()]);
        },
        async () => {
          for (const c of live) {
            const answer = await apiJson(c.route[0], { method: c.route[1] });
            if (c.chat && answer?.restore) c.chat = answer.restore;
            if (c.token) c.token = answer?.undo_token;
          }
          await Promise.all([loadLibrary(), loadEntries()]);
        }
      );
    }
    if (deleted) toast(`Deleted ${nounCount(deleted, "item")}.${stays}`);
    const failed = chosen.length - deleted;
    if (failed) toast(`${nounCount(failed, "item")} couldn't be deleted.`, true, { action: ["Reload the list", loadLibrary] });
    loadLibrary();
    loadEntries();
  });
});
onSurface("library", () => {
  $("library-refresh").addEventListener("click", loadLibrary);
});

// **The "All" tab's create button, matched to whichever filter chip is
// active.** Reported directly: it always said "+ New document" and made a
// document regardless of whether you were looking at Notes, Chats or
// Meetings: the one obviously-wrong thing to create in three of those
// four views. `renderLibraryFilters()` (above) calls this every time the
// chip changes; the four kinds with one unambiguous thing to create get a
// matching button, everything else (Everything, Files, Tags, Drafts,
// Activity, the bin) falls back to "+ New note", the fastest capture path
// in the app, and a reasonable default when there's no single obvious
// answer. Everything and the other kinds open
// the "choose what to create" picker (`openLibraryCreatePicker`, below).
//: **Each `run` takes the words searched for** (L-general-3327): "Nothing matches rent" and then Create made a thing with no
//: name, and the words had to be typed again.
const LIBRARY_CREATE_BY_KIND = {
  note: {
    label: "ph:plus New note",
    run: (named) => {
      switchTab("notes");
      showNotesSection("capture", { focus: true });
      listFilter.start("entry-content", named);
    },
  },
  document: {
    label: "ph:plus New document",
    //: The tab first, which fetches documents.js on a first visit, then the
    //: document. A press of `#doc-new` 160 ms later used to land before that
    //: button was bound on a first visit, so nothing was made and the last
    //: document opened in its place (tests/test_new_document_opens_new.py).
    //: The tab's loader still opens the last document, and `openDocument`
    //: lets the newer open win.
    run: async (named) => {
      await switchTab("documents");
      await createDocument(null, named);
    },
  },
  //: The code editor under New (audit 1028 U6): it was a 32px icon and a file
  //: type menu. The documents' template dialog, opened on its Code group.
  code: {
    label: "ph:code New code file",
    run: async () => {
      await switchTab("documents");
      $("doc-new-template")?.click();
      //: The first row under the "Code" heading, chosen by its own click and then
      //: focused: a click from script moves no focus, which stayed on Blank (measured 2026-12-13).
      const heads = [...document.querySelectorAll("#doc-template-list .doc-template-group")];
      const row = heads.find((h) => h.textContent === "Code")?.nextElementSibling?.querySelector("button");
      row?.click();
      row?.focus();
    },
  },
  //: The Diagram builder's Library door (INBOX 1588): the one opener (`diagramModel.door`, documents-mermaid.js), asked for a document
  //: so a board kept open under the Boards sub-tab does not take the diagram.
  diagram: {
    label: "ph:flow-arrow New diagram",
    run: async () => {
      await ensureModule("library");
      await diagramModel.door({ doc: true });
    },
  },
  chat: {
    label: "ph:plus New chat",
    run: (named) => {
      switchTab("chat");
      newChatConversation();
      listFilter.start("chat-input", named);
    },
  },
  //: A meeting note (INBOX 644); the recorder is inside it, and still the
  //: Record a meeting command.
  meeting: {
    label: "ph:plus New meeting",
    run: (named) => openNewMeeting({ title: named }),
  },
  // Asked for directly: "I want ways to make custom knowledge graphs that are
  // like mindmaps where I can add and remove nodes, move them around, change
  // how they connect and reasons, and just make my own thought process map"
  //, and, on where it should live, "I should be able to make and manage map
  // graphs (maybe in library??)".
  //
  // **This is a board, not a third canvas**, and that is the whole design
  // decision. The whiteboard already has every part of a concept map:
  // freely-placed cards whose positions persist, a link tool, Tab for a new
  // branch and Enter for a new sibling off the selected card, "Arrange as
  // mind map" to re-tidy, pan/zoom, undo, spaces, and export. What it did
  // not have was a *name*, nothing in the app said "concept map", so the
  // one feature the user was asking for was sitting behind a button called
  // "New board" on a tab called Whiteboards, which is why they reported it
  // missing.
  //
  // It also answers the second half of the ask, "maybe with a way to
  // export that into a visual diagram on the whiteboard", by construction:
  // the map *is* a whiteboard, so it exports through the export button that
  // is already there.
  //: **One word, "mind map"** (MINDMAP_PLAN 15, row 2): this row made a
  //: board of note cards under a second name for the same idea. The Library's
  //: Mind maps filter keys its Create by `map`, so the key stays and makes
  //: the mind map, the `mindmap` row's own run.
  map: {
    label: "ph:tree-structure New mind map",
    run: (named) => LIBRARY_CREATE_BY_KIND.mindmap.run(named),
  },
  //: **A board from the Library's own Create** (INBOX 266 part 1). The
  //: picker offered notes, documents, maps, chats and meetings, and a board,
  //: the Library's second sub-tab, was not among them: a person pressing
  //: Create to make one found no row for it and had to know to go to Boards
  //: & maps first. The run is that sub-tab's own New board, pressed, so a
  //: board made here is made exactly the way one made there is.
  //: **The real mind map, by its own name** (audit 2026-10-05, UX-06). The
  //: concept map row above described itself as "A mind map" while the mind
  //: map kind sat behind New board's "What kind of board" toggle, so the row
  //: named one thing and made the other. This is the boards dock's own New
  //: mind map, pressed, so it is made the way one made there is.
  mindmap: {
    label: "ph:tree-structure New mind map",
    //: The sub-tab fetches the boards' code on a first visit; the button
    //: has no listener until it has run, so it is pressed after
    //: (tests/test_new_document_opens_new.py).
    run: async (named) => {
      document.querySelector('#library-subtabs button[data-target="library-view-whiteboard"]')?.click();
      await ensureModule("boards");
      //: New's arrow rows are built by whiteboard.js (`wbNewMenuMount`, in boards-gallery.js), so the map is made by its function (through `window`, as below).
      await window.wbNewUntitledBoard("map", named);
    },
  },
  board: {
    label: "ph:plus New board",
    //: The sub-tab fetches the boards' code on a first visit; the button
    //: has no listener until it has run, so it is pressed after
    //: (tests/test_new_document_opens_new.py).
    run: async (named) => {
      document.querySelector('#library-subtabs button[data-target="library-view-whiteboard"]')?.click();
      await ensureModule("boards");
      await window.wbNewUntitledBoard("board", named);
    },
  },
  // Reported directly: "in the library 'all' subtab, the files section has
  // the general create button and not an upload button." It did: `file` had
  // no entry here, so it fell through to the "＋ Create" picker, which asks
  // you what you want to make when the answer for a file is never "make".
  //
  // It opens the Files sub-tab first and then the picker, so the upload
  // lands somewhere you are already looking rather than on a screen you
  // then have to go and find. That click also sets the file input's own
  // `accept` (see `setLibraryMediaKind`).
  file: {
    label: "ph:upload-simple Upload a file",
    //: Picked first, then the tab that holds it opens: Files took no picture, and a picture is never under it.
    run: () => ensureModule("libraryAdd").then(() => addLibraryFiles.pick()),
  },
};

// **BACKLOG §105 item 1, built**: "Everything" and every kind with no
// single obvious answer (Files, Tags, Drafts, Activity, the bin) now open
// a real picker instead of silently defaulting to "+ New note", asked for
// again directly ("the buttons for creating and uploading the specific
// things"). A modal overlay, not a `kebabMenu()` dropdown: the button
// isn't wrapped in `.menu-wrap` the way every other kebab opener is, and
// `.library-view-section`'s own `overflow-y: auto` is exactly the clipping
// trap `wireEscapedActionMenu` exists to work around elsewhere, a full
// overlay sidesteps both instead of fighting them.
//: One line per kind, for the chooser below: what the thing you are about to
//: make *is*, which five filled pills in a row could not say (INBOX 211,
//: "can this create popup in the library look better?? maybe make it look
//: like this template popup in the documents"). The documents' template
//: dialog is the recipe: a title, a line, a column of rows with a name and
//: one line under it, Cancel at the foot.
const LIBRARY_CREATE_HINTS = {
  note: [thingIcon("note"), "A quick thought. Atlas files it and links it for you."],
  document: [thingIcon("document"), "A long page: headings, an outline, templates, export."],
  code: [thingIcon("code"), "A script, a page or a notebook with a Run button."],
  diagram: [thingIcon("diagram"), "A flowchart, mind map, timeline or sequence diagram built from blocks, saved as a .mmd file."],
  map: ["ph:graph", "A board of note cards you branch with Tab and Enter; each topic is saved as a note."],
  mindmap: ["ph:tree-structure", "A tree of topics round one central idea, with branches you fold and colour."],
  board: [thingIcon("board"), "A canvas of cards, sketches and links you arrange freely."],
  chat: [thingIcon("chat"), "A conversation grounded in your notes."],
  meeting: [thingIcon("meeting"), "A meeting note: agenda, notes, decisions, action items."],
  file: ["ph:upload-simple", "A PDF, an image or any file you already have."],
};

//: The picker's rows, in order: the things you write, the things you draw,
//: then the things that arrive from elsewhere. The picker's sentence used to
//: say "Five kinds of thing", which went stale the day a sixth row was
//: added; it names no count now, so it cannot drift from the rows under it.
const LIBRARY_CREATE_ORDER = ["note", "document", "code", "diagram", "mindmap", "board", "chat", "meeting", "file"];

//: The kinds that have a chord of their own, by its name in the shortcut
//: registry: the keycap is read from the live table, so a rebinding shows.
const LIBRARY_CREATE_CHORDS = { note: "newNote", document: "newDocument", chat: "newChat" };

function openLibraryCreatePicker() {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay confirm-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", "Choose what to create");

  const card = document.createElement("div");
  card.className = "card modal-card space-dialog library-create-picker";
  //: **The dialog-head recipe** (DESIGN.md, "A dialog's head"): the title
  //: at a dialog's size with the icon X beside it. It was a 13px `<h3>`,
  //: smaller than the 16px sentence under it, with the way out as a Cancel
  //: at the foot (the devibe pass, devibe-document.png).
  const head = document.createElement("div");
  head.className = "dialog-head";
  const title = document.createElement("h2");
  title.className = "dialog-head-title";
  title.textContent = "Create";
  const headActions = document.createElement("span");
  headActions.className = "dialog-head-actions";
  const text = document.createElement("p");
  text.className = "muted library-create-sub";
  text.textContent = "Pick what to make, or bring a file in. It opens ready to use.";
  const { quick, field } = bulkUpdateLibraryLinks.quickNote(() => close());
  field.value = listFilter.words($("library-search"));
  const list = document.createElement("ul");
  list.className = "rich-picker-list library-create-list";
  list.setAttribute("role", "list");

  const { close, open } = dialogLife(overlay, undefined, {
    //: Up and Down walk the kinds (R6.6); Enter then makes the one in focus, not the first.
    keys: (event) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (!step) return false;
      const rows = [field, ...list.querySelectorAll("button")];
      event.preventDefault();
      event.stopPropagation();
      rows[(Math.max(0, rows.indexOf(document.activeElement)) + step + rows.length) % rows.length]?.focus();
      return true;
    },
  });

  for (const kind of LIBRARY_CREATE_ORDER) {
    const entry = LIBRARY_CREATE_BY_KIND[kind];
    const [icon, hint] = LIBRARY_CREATE_HINTS[kind];
    const li = document.createElement("li");
    //: **The rich picker's row** (rich-picker.js, DESIGN.md's recipe index),
    //: the "/" menu's: a tile, the kind over its one line, and the chord that
    //: makes one from anywhere. A button still, not an option: this dialog is
    //: walked by Tab and a kind is made by Enter or a click, as before.
    //: The picker names its own icon per kind (`LIBRARY_CREATE_HINTS`), more
    //: specific than the button's shared `ph:plus`, so the label's own
    //: leading token is dropped in favour of it.
    const chord = LIBRARY_CREATE_CHORDS[kind];
    const button = richPickerRow({
      tag: "button",
      role: null,
      icon,
      label: entry.label.replace(/^ph:\S+\s*/, ""),
      about: hint,
      //: UX-21 (audit 2026-10-05): Ctrl+Shift+N, D, O and R belong to a
      //: browser tab (incognito, bookmarks, reload) and never reach the page,
      //: so the chord is shown only in the desktop window, where they work.
      keys: chord && typeof shortcuts !== "undefined" && window.pywebview ? shortcuts[chord]?.keys || "" : "",
    });
    button.dataset.kind = kind;
    button.addEventListener("click", () => {
      //: A note or a question keeps all of it; a name is cut to a name's length.
      const named = field.value.trim().slice(0, ["note", "chat"].includes(kind) ? undefined : 100);
      close();
      entry.run(named);
    });
    li.appendChild(button);
    list.appendChild(li);
  }
  const closeButton = smallButton("ph:x", "Close", close);
  closeButton.classList.add("icon-only", "dialog-head-btn");
  closeButton.setAttribute("aria-label", "Close");
  headActions.appendChild(closeButton);
  head.append(title, headActions);

  card.append(head, text, quick, list);
  overlay.appendChild(card);
  open();
  list.querySelector("button")?.focus();
}

function updateLibraryCreateButton() {
  const btn = $("library-new-doc");
  if (!btn) return;
  const entry = LIBRARY_CREATE_BY_KIND[libraryKind];
  if (entry) {
    setLabel(btn, entry.label);
    btn.title = entry.label.replace(/^ph:\S+\s*/, "");
    btn.onclick = () => entry.run(listFilter.words($("library-search")));
  } else {
    setLabel(btn, "ph:plus Create");
    btn.title = "Choose what to create";
    btn.onclick = openLibraryCreatePicker;
  }
}
onSurface("library", updateLibraryCreateButton);

// ======================= SKILLS DASHBOARD TAB =======================

// --- the AI Skills page ---------------------------------------------------------
//
// Asked for: "can you redesign the AI Skills tab in the library??", and an
// audit of what was here first found five separate faults, four of which the
// redesign removes rather than restyles:
//
// 1. **The grid was never used.** A `div.skills-grid` was created, appended,
//    and then every card was appended to `container` instead: so the grid
//    layout applied to an empty box and the cards stacked full-width below
//    it. The "No skills found" message went *into* that empty box, which is
//    why an empty library looked like nothing at all.
// 2. **A dead control.** "Schedule" toasted "Scheduler functionality coming
//    soon!". A button that does nothing is worse than a missing feature: it
//    teaches people the app is unreliable. Gone; it is on the roadmap.
// 3. **`innerHTML` templates**, against this file's own rule, including a
//    `.switch`/`.slider` toggle that exists nowhere else in this app, so the
//    one toggle on this page looked unlike every other toggle in it.
// 4. **Nothing said what a skill would do.** A name and a description, with
//    no indication of how many steps it runs, which tools it may use, or
//    whether it has ever been run, which is exactly what you want to know
//    before letting something edit your notebook.
// 5. `window.switchTab` was monkey-patched to notice the Library opening.
//
// The shape now: one settings card for the background workers, then a search
// box, then a real grid of cards that each say what the skill is, what it
// costs to run, and when it last ran.

//: The skill cards currently on screen, so the search box can filter without
//: another round trip. Rebuilt by `renderSkillsDashboard`.
let skillCardsCache = [];
//: Ids for the facts panels, unique across every render of the page.
let skillPanelSeq = 0;

function skillLastRunIndex(rows) {
  //: name → the most recent audit row for it. The rows arrive newest-first,
  //: so the first one wins and later ones are skipped.
  const index = new Map();
  for (const row of rows || []) {
    const name = (row.detail || "").split(", ")[0];
    if (name && !index.has(name)) index.set(name, row);
  }
  return index;
}

// A built-in is defined in the app, and a skill file is edited in the skills folder where it lies.
const skillIsYours = (skill) => !skill.builtin && !skill.folder;

function skillCard(skill, lastRun) {
  const card = document.createElement("article");
  card.className = "skill-card";

  const header = document.createElement("div");
  header.className = "skill-card-header";
  const title = document.createElement("h3");
  title.className = "skill-card-title";
  title.textContent = skill.name;
  const badge = document.createElement("span");
  //: `.item-label` (DESIGN.md "a label"): one look everywhere; a skill another program saved names it (L-chat-510). Only what
  //: differs is said: nearly every skill came with the app, and the filter over the list names that kind.
  badge.className = `chip item-label skill-badge is-yours`;
  chipWords(badge, skill.origin ? `From ${skill.origin}` : "Yours");
  if (skill.origin) { badge.title = `Saved by ${skill.origin}, not by you`; badge.setAttribute("aria-description", "Each change it makes asks first; edit it to make it yours."); }
  title.title = skill.name;
  header.append(title, ...(skill.builtin ? [] : [badge]));

  const desc = document.createElement("p");
  desc.className = "skill-card-desc muted";
  desc.textContent = skill.description || "No description.";

  //: **At rest a card is its name, its line and the one fact that decides whether to press Run** (L-ui-modernisation-6966): does
  //: it write to the notebook. `changes` comes from the server (the skill's tools against the write set). Steps, tools and inputs
  //: are behind the opened card: the name is its opener and covers the card (`.card-open`).
  const facts = document.createElement("div");
  facts.className = "skill-card-facts";
  if (skill.changes) {
    const effect = document.createElement("span");
    effect.className = "chip skill-fact skill-fact-writes";
    effect.title = "Can change notes when it runs";
    setLabel(effect, "ph:pencil-simple Changes notes");
    facts.appendChild(effect);
  }
  const detail = skillCard.detail(skill);
  if (detail) {
    const open = document.createElement("button");
    open.type = "button";
    open.className = "skill-card-open card-open";
    open.textContent = skill.name;
    open.setAttribute("aria-controls", detail.id);
    open.setAttribute("aria-expanded", "false");
    open.addEventListener("click", () => {
      detail.hidden = !detail.hidden;
      open.setAttribute("aria-expanded", String(!detail.hidden));
    });
    title.replaceChildren(open);
  }

  //: **At rest a card is its name, its line and its facts** (DESIGN.md, "At rest"): Run and Edit come at the end of the name
  //: under the pointer or the keyboard, the name shortening for them so nothing moves, and both are in the ⋯ for a finger.
  const quick = document.createElement("span");
  quick.className = "skill-card-quick row-quick";
  const run = document.createElement("button");
  //: Ghost, not filled: a page of skills drew one filled Run per card, four
  //: to twelve filled buttons on one screen, where the ramp allows one per
  //: surface and this surface's is "New skill" (pass2.md finding 15).
  run.className = "ghost small";
  setLabel(run, "ph:play Run");
  run.title = `Run “${skill.name}” in the chat`;
  // runSkill, not startSkill: it prompts for the skill's inputs when it has
  // any, then calls startSkill with a real values object, and switches to the
  // chat itself. (startSkill(skill.name) was the earlier bug here, a name
  // string where a skill object was expected, and no `values` at all.)
  run.addEventListener("click", () => runSkill(skill));
  quick.append(run);
  //: With no model a skill the composer does not run says why on the press; the page says it once, above the list.
  const offer = () => {
    const opener = more.querySelector(".kebab-opener");
    Object.assign(opener.dataset, { needsModel: "This skill needs a model", modelOffer: "" });
    openModelOffer(opener);
  };
  const items = [{ ...makeMenuItem("ph:play Run", "Run it in the chat", () => (run.disabled ? offer() : run.click())), group: "run" }];

  // Offering Edit on one that is not yours would open a form that cannot save.
  if (skillIsYours(skill)) {
    const edit = document.createElement("button");
    edit.className = "ghost small";
    setLabel(edit, "ph:pencil-simple Edit");
    const change = async () => {
      await openSettingsModal("skills");
      await skillEditor("edit", skill);
    };
    edit.addEventListener("click", change);
    quick.appendChild(edit);
    items.push({ ...makeMenuItem("ph:pencil-simple Edit", "Change its words, steps and tools", change), group: "run" });
  }

  //: Duplicate for every skill, Delete for yours. A built-in cannot be edited,
  //: so a copy is how it becomes yours to change; and a skill library with no
  //: way to start from the one nearest to what you want is a blank form.
  items.push({
    ...makeMenuItem("ph:copy-simple Duplicate", skill.builtin ? "Make a copy of your own to change" : "Make a copy of this skill", () => duplicateSkill(skill)),
    group: "copy",
  });
  if (!skill.builtin) {
    items.push({ ...makeMenuItem("ph:trash Delete", "Delete this skill", () => deleteSavedSkill(skill)), danger: true, group: "danger" });
  }
  const more = kebabMenu(items, `Actions for ${skill.name}`);
  more.classList.add("skill-card-more");
  header.append(quick, more);

  skillCard.gate(skill, run);
  card.append(header, desc);
  if (facts.children.length) card.append(facts);
  if (detail) card.append(detail);
  if (lastRun) card.append(skillCard.ran(lastRun));
  return card;
}

//: **When it last ran and how that went**, in one line with a glyph that
//: says the result without colour: a tick for a run that finished, a stop
//: for one that stopped at a step, a pause for one waiting on you. The
//: outcome is the audit row's own words ("completed · 3 step(s) · 2
//: change(s)"); the time is relative, with the full stamp on the tooltip.
//: A skill that never ran says nothing: it was on nearly every card.
skillCard.ran = (lastRun) => {
  const when = document.createElement("p");
  when.className = "skill-card-when muted text-xs";
  const outcome = (lastRun.detail || "").split(", ").slice(1).join(", ");
  const glyph = /^completed/.test(outcome) ? "check-circle" : /^stopped/.test(outcome) ? "warning" : "pause-circle";
  when.dataset.state = glyph === "check-circle" ? "ok" : glyph === "warning" ? "stopped" : "paused";
  when.title = whenText(lastRun.created_at);
  setLabel(when, `ph:${glyph} Ran ${relativeTime(lastRun.created_at)}${outcome ? `: ${outcome}` : ""}`);
  return when;
};
//: What the opened card holds: the steps in order, the tools it may reach for, what it asks first. A one-shot prompt has none.
skillCard.detail = function skillCardDetail(skill) {
  const lists = [["step", skill.steps || [], "ol"], ["tool", skill.tools || [], "ul"]].filter(([, items]) => items.length);
  const inputs = (skill.inputs || []).map((input) => input.name);
  if (!lists.length && !inputs.length) return null;
  const panel = document.createElement("div");
  panel.className = "skill-fact-panel";
  panel.id = `skill-detail-${skillPanelSeq++}`;
  panel.hidden = true;
  for (const [noun, items, tag] of lists) {
    const list = document.createElement(tag);
    // A step is a sentence and reads as numbered prose; a tool is an identifier, so it is a code chip.
    list.className = `skill-fact-list skill-fact-list-${noun}s`;
    list.setAttribute("aria-label", `${skill.name}: ${noun}s`);
    for (const item of items) {
      const li = document.createElement("li");
      if (tag === "ol") {
        //: The number is a real element, not `::marker`, so a long step stays under its own text.
        const n = document.createElement("span");
        n.className = "skill-step-n";
        n.textContent = `${list.childElementCount + 1}.`;
        const body = document.createElement("span");
        body.textContent = item;
        li.append(n, body);
      } else {
        const token = document.createElement("code");
        token.className = "skill-tool-token";
        token.textContent = item;
        li.appendChild(token);
      }
      list.appendChild(li);
    }
    panel.appendChild(list);
  }
  if (inputs.length) {
    const asks = document.createElement("p");
    asks.className = "skill-card-asks muted text-sm";
    asks.textContent = `Asks you for: ${inputs.join(", ")}.`;
    panel.appendChild(asks);
  }
  return panel;
};
//: With no model a skill the composer does not run cannot run: Run is withdrawn (L-chat-294), and the page's one notice says why.
skillCard.gate = function skillCardGate(skill, run) {
  //: Re-read when the model status changes (`mm-model-gate`) for as long as the card is on the page; the
  //: closure keeps this a card-local rule, not another name in the shared scope.
  const syncGate = () => {
    const off = aiIsOff() && !skill.composer;
    run.disabled = off;
    run.hidden = off;
    run.title = off ? SKILL_NEEDS_MODEL : `Run “${skill.name}” in the chat`;
  };
  syncGate();
  let onPage = false;
  const onGate = () => {
    if (run.isConnected) onPage = true;
    else if (onPage) return document.removeEventListener("mm-model-gate", onGate);
    syncGate();
  };
  document.addEventListener("mm-model-gate", onGate);
};

//: Which kind of skill the segment shows, and the order. Both are the page's
//: own state for this visit; the order is remembered like the Bookmarks sort.
let skillKindFilter = "all"; // "all" | "yours" | "builtin"
const SKILL_SORT_KEY = "library-skills-sort";
const SKILL_SORTS = {
  //: Yours first, then the shipped ones, each A to Z: twenty-odd built-ins
  //: used to sit above the handful someone wrote, so the skills a person had
  //: made were the ones at the bottom of the page.
  yours: (a, b) =>
    Number(Boolean(a.skill.builtin)) - Number(Boolean(b.skill.builtin)) ||
    a.skill.name.localeCompare(b.skill.name, undefined, { sensitivity: "base" }),
  az: (a, b) => a.skill.name.localeCompare(b.skill.name, undefined, { sensitivity: "base" }),
  //: Most recently run first; those never run keep their A to Z order after.
  recent: (a, b) => {
    const when = (c) => (c.lastRun ? Date.parse(c.lastRun.created_at) || 0 : 0);
    return when(b) - when(a) || a.skill.name.localeCompare(b.skill.name, undefined, { sensitivity: "base" });
  },
};

function skillSort() {
  let stored = "";
  try {
    stored = prefs.get(SKILL_SORT_KEY, null) || "";
  } catch {
    // Storage can be blocked; the default order is the answer.
  }
  return SKILL_SORTS[stored] ? stored : "yours";
}

//: A copy of any skill under a name that is free. Built-in names are taken by
//: the server's own list, so a copy of a built-in can never keep its name;
//: "Name (copy)", then "(copy 2)", fits the 40 characters a name may be.
async function duplicateSkill(skill) {
  const taken = new Set(allSkills().map((s) => s.name));
  const clip = (base, suffix) => `${base.slice(0, 40 - suffix.length).trimEnd()}${suffix}`;
  let name = clip(skill.name, " (copy)");
  for (let n = 2; taken.has(name); n += 1) name = clip(skill.name, ` (copy ${n})`);
  const copy = {
    name,
    prompt: skill.prompt,
    description: skill.description || "",
    steps: [...(skill.steps || [])],
    tools: [...(skill.tools || [])],
    inputs: (skill.inputs || []).map((input) => ({ ...input })),
    ...(skill.verify ? { verify: skill.verify } : {}),
  };
  try {
    await saveSkillList([...customSkills(), copy]);
  } catch (error) {
    toast(error.message, true);
    return;
  }
  toast(voiceLine("done", `Saved “${name}” under Yours. Edit it from its card`));
  skillKindFilter = "all";
  renderSkillsDashboard();
}

//: Delete. The saved list is a setting, so its own notice carries the Undo and the one step on the stack
//: (`noteSettingChange`, settings-data.js): a second step of its own made the next Ctrl+Z delete the skill again.
async function deleteSavedSkill(skill) {
  try {
    await saveSkillList(customSkills().filter((s) => s.name !== skill.name));
  } catch (error) {
    toast(error.message, true);
  }
}

//: How many 18.75rem columns the skills grid holds at its width (the card's
//: old `minmax(300px, 1fr)`), one on a phone.
function skillColumnCount(grid, width = 0) {
  return window.innerWidth < 600 ? 1 : libraryColumnCount.kept("skillColumns", grid, width, 18.75 * prefs.rootPx(), prefs.rootPx());
}

//: Re-deals when the width changes the count (a resize, the logs sidebar
//: folding), and only then.
let skillColumnsObserver = null;
function watchSkillColumns(grid) {
  if (typeof ResizeObserver !== "function") return;
  skillColumnsObserver?.disconnect();
  skillColumnsObserver = new ResizeObserver(() => {
    if (!grid.isConnected) return skillColumnsObserver.disconnect();
    //: Put away with its sub-tab it is 0 wide: that dealt one column nobody saw, and the next visit built every card again
    //: into three (the owner's lag log, 2026-12-22). `watchLibraryColumns` waits the same way.
    if (!grid.clientWidth) return;
    if (String(skillColumnCount(grid, grid.clientWidth)) !== grid.dataset.cols) renderSkillCards($("skills-search")?.value || "");
  });
  skillColumnsObserver.observe(grid);
}
