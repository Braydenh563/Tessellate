// selection-popup.js: the selected-text popup menu, built when a selection first asks for it (boot gzip budget; a stand-in in app.js loads it).

//: The note an element is showing, from the closest thing that says so: a list row, a dashboard card, or
//: anything marked `data-note-id` (board card, popup, Library card, timeline row, citation, lightbox).
function noteIdOf(el) {
  el = el?.closest?.(".lightbox")?.openedFrom ?? el; // the viewer answers for what opened it
  const at = el?.closest?.('[data-note-id], [data-obj^="note:"], #entry-list li[data-id], .note-page-list li[data-id]');
  return at ? Number(at.dataset.noteId || at.dataset.obj?.slice(5) || at.dataset.id) || null : null;
}

function selectionMenuItems() {
  const text = selectionPopupText;
  const source = selectionPopupSource;
  //: Read now, while the selection stands (a press on the menu clears it): the note it was made in, so what
  //: is made from it can say where it came from. null elsewhere (a document, a chat answer).
  const node = selectionPopupField?.el || window.getSelection()?.anchorNode;
  const at = node && (node.nodeType === 1 ? node : node.parentElement);
  //: A picture on the text workspace's stage is named by address: the words there are read out of it.
  const stage = at?.closest?.("#ocr-workspace") && typeof ocrWorkspaceCurrent !== "undefined" ? ocrWorkspaceCurrent : null;
  const noteId = noteIdOf(at) ?? ((stage?.url || stage?._src || "").split("?")[0] || null);
  //: Whose words these are, for a chat: the note or picture, or `true` for a private box or document.
  const from = [noteId, noteId && allEntries.find((entry) => entry.id === noteId)?.is_private, mayAskAbout.box(at?.closest("#tab-documents") ? "doc-content" : editorSurfaceFor(at)?.id)].filter(Boolean);
  const items = [];

  // **Where highlighting is discovered** ("I still dont know how to highlight
  // text"): select, pick a colour; what it writes is still plain `==text==`.
  if (selectionPopupField) {
    const field = selectionPopupField;
    items.push(
      makeMenuItem("ph:highlighter Highlight", "Mark this passage (yellow)", () =>
        wrapFieldSelection(field, "==", "==")
      ),
      //: UX-19: the colours are a menu to pick from, not a name to type.
      makeMenuItem("ph:palette Highlight in a colour…", "Green, blue, pink, purple or orange", async () => {
        //: Hidden by now, but its inline corner still says where the selection was.
        const corner = document.querySelector(".selection-popup")?.style;
        if (!(await ensureModule("colourPicker"))) return;
        //: The tints are the marks' own (05-sidebars-themes.css), so each swatch is what it will paint.
        ColourPicker.open(field.el || document.activeElement, {
          title: "Highlight colour",
          keepAt: { left: parseFloat(corner?.left) || 80, top: parseFloat(corner?.top) || 80 },
          palette: {
            green: "var(--ok-soft)",
            blue: "var(--accent-soft)",
            pink: "rgba(236, 72, 153, 0.22)",
            purple: "rgba(168, 85, 247, 0.22)",
            orange: "rgba(249, 115, 22, 0.22)",
          },
          only: (c) => wrapFieldSelection(field, `==${c}|`, "=="),
        });
      }),
      makeMenuItem("ph:text-b Bold", "Wrap this in **bold**", () =>
        wrapFieldSelection(field, "**", "**")
      ),
      makeMenuItem("ph:text-italic Italic", "Wrap this in *italic*", () =>
        wrapFieldSelection(field, "*", "*")
      )
    );
  }

  items.push(
    makeMenuItem("ph:note Save as a note", "File this straight into your notebook", () =>
      saveSelectionAsNote(text, { from: noteId })
    ),
    makeMenuItem("ph:pencil-simple-line Save as a draft", "Keep it as an unfinished draft", () =>
      saveSelectionAsNote(text, { draft: true, from: noteId })
    ),
    makeMenuItem("ph:plus-circle Add to a note…", "Append this to a note you already have", () =>
      appendSelectionToNote(text, { from: noteId })
    )
  );

  if (source) {
    items.push(
      makeMenuItem(
        "ph:quotes Save with its source",
        `Save as a quote, credited to ${source.title || source.url}`,
        () => saveSelectionAsNote(text, { source, from: noteId })
      )
    );
  }

  items.push(
    // Through the shared helper, not `navigator.clipboard` directly: it falls
    // back to a hidden textarea and then to showing the text pre-selected,
    // which is what makes copy work in the hardened webview the desktop build
    // runs in. (`tests/test_log_console.py` enforces this, and caught the
    // direct call that was here first.)
    makeMenuItem("ph:copy Copy", "Copy the selected text", async () => {
      if (await copyToClipboard(text)) toast(voiceLine("done", "Copied"));
    }),
    makeMenuItem("ph:magnifying-glass Search the notebook", "Find notes that match this", () => {
      switchTab("notes");
      showNotesSection("browse");
      noteSearch = text;
      $("note-search").value = text;
      $("save-search").classList.remove("hidden");
      renderEntries();
      if ($("semantic-search-toggle")?.checked) loadEntries();
      //: Said, with the way back (INBOX 446): on the Notes list already, the
      //: list filtered under the person with nothing to say it had.
      const shown = text.length > 40 ? `${text.slice(0, 40)}…` : text;
      toastAction(`Showing notes with “${shown}”.`, "Clear", () => {
        noteSearch = "";
        $("note-search").value = "";
        $("save-search").classList.add("hidden");
        renderEntries();
      });
    }),
    //: A name, not a passage: its page gathers whatever says it (entity-page.js `openRoom`).
    ...selectionMenuItems.room(text),
    makeMenuItem("ph:address-book Contact…", "Open, make or add to a contact with these words", () =>
      personMenu(text, document.querySelector(".selection-popup")?.getBoundingClientRect() || { left: 80, bottom: 80 })
    ),
    makeMenuItem("ph:alarm Set a reminder", "Read a reminder out of the selection, linked to this note", () =>
      remindFromSelection(text, noteId)
    ),
    ...guessItem(text, noteId, from.includes(true))
  );

  // Never gated on a model (owner-1026b K3): with none, the preview splits
  // the text by its own headings and paragraphs and says so.
  items.push(
    makeMenuItem("ph:scissors Extract notes…", "Split this into one or more linked notes, with a preview first", () =>
      openExtractPreview(text, { sourceEntryIds: noteId ? [noteId] : [] })
    ),
    ...(atlasMayRead({ is_private: from.includes(true) }) ? [makeMenuItem("ph:chat-circle Ask Atlas about this", "Start a chat about the selection", async () => {
      if (!(await mayAskAbout(from))) return;
      await switchTab("chat");
      const input = $("chat-input");
      input.value = `Tell me about this: "${text}"`;
      input.focus();
    })] : [])
  );
  return items;
}

selectionMenuItems.room = (text) =>
  text.length > 60 || text.includes("\n")
    ? []
    : [makeMenuItem("ph:stack Everything about this", "One page of every note, document, board and reminder that says it", () => openRoom(text))];

function showSelectionPopupAt(rect, text, source, point) {
  const box = selectionPopup();
  //: Reported: "I have to click it twice for it to actually properly
  //: expand". The click on the ⋯ opener ends in a `selectionchange` (the
  //: selection is unchanged, the event still fires), which re-entered here
  //: and rebuilt the popup, closed, over the menu that had just opened. The
  //: same selection with its menu open is left exactly as it is.
  if (
    !box.classList.contains("hidden") &&
    selectionPopupText === text &&
    selectionPopupSource === source &&
    box.querySelector(".action-menu:not(.hidden)")
  ) {
    return;
  }
  selectionPopupText = text;
  selectionPopupSource = source;

  // Rebuilt per selection: the item list depends on whether this passage has
  // a source and on whether the model is up.
  box.replaceChildren();
  const kebab = kebabMenu(selectionMenuItems(), "Actions for the selected text");
  box.appendChild(kebab);
  const opener = kebab.querySelector("[aria-haspopup]");
  const menu = kebab.querySelector(".action-menu");
  // Clicking the opener must not clear the selection underneath it. The old
  // three-button bar did this per button for the same reason; the text itself
  // is already captured above, but keeping the visible selection is what makes
  // the menu feel attached to it rather than to nothing.
  opener?.addEventListener("mousedown", (e) => e.preventDefault());
  opener?.addEventListener("click", () => {
    if (!menu.classList.contains("hidden")) clampSelectionMenu(menu);
  });

  // Position *before* revealing. Removing `hidden` first: which is what this
  // used to do: paints one frame of a `position: fixed` element that has no
  // left/top yet, i.e. at the bottom of `<body>`, as a visible flash.
  box.style.visibility = "hidden";
  box.classList.remove("hidden");
  const margin = 8;
  const boxRect = box.getBoundingClientRect();
  // Note the bound order: `max(margin, min(wanted, limit))`. Written the other
  // way round (`min(max(...), limit)`) a box wider than the viewport produces
  // a limit below the floor, `min` wins, and the popup lands off-screen left.
  // Anchored to the selection's top-right corner, just clear of the last
  // character. Asked for directly ("appear to the top right of the selection
  // while still remaining within the screen/window"), and it is the better
  // anchor than the centre this used to use: centred, the kebab drifts as the
  // selection grows, so it is never in the same place twice and it sits over
  // the middle of what you just highlighted. The right-hand end is where the
  // cursor already is when a left-to-right drag finishes.
  //
  // Both clamps keep the bound order `max(margin, min(wanted, limit))`, see
  // the note below on why the other way round puts it off-screen.
  // The cursor when we have one, the selection's right-hand end when we do
  // not (keyboard selections, and any caller without a pointer event).
  const anchorX = point ? point.x : rect.right;
  const anchorY = point ? point.y : rect.top;
  const left = Math.max(
    margin,
    Math.min(anchorX + 4, window.innerWidth - boxRect.width - margin)
  );
  let wantedTop = anchorY - boxRect.height - margin;
  // No room above the anchor, drop below it instead.
  if (wantedTop < margin) wantedTop = (point ? point.y : rect.bottom) + margin;
  const top = Math.max(
    margin,
    Math.min(wantedTop, window.innerHeight - boxRect.height - margin)
  );
  box.style.left = `${left}px`;
  box.style.top = `${top}px`;
  box.style.visibility = "";
}

//: Only this menu, and shortcut-run.js's keyboard opener, reach them.
// Turn the selection into a reminder, through the same parser the Reminders
// tab's "magic add" box uses: not a second one.
async function remindFromSelection(text, entryId = null) {
  try {
    await lazyScript("/js/shell-reminders-late.js");
    const reminder = await reminderMadeUndo.make(text, entryId);
    toastAction(`${reminder.also ? "Two reminders" : "Reminder"} set. ${reminderMadeUndo.says(reminder)}.`, "Open it", () => flashReminder(reminder.id), { go: { open: "reminder", id: reminder.id } });
    askNotificationPermission();
    // Same fix as saveChatAnswerAsNote()/saveSelectionAsNote(): unconditional,
    // so a reminder created from wherever this popup was invoked doesn't sit
    // stale out of the Reminders tab's in-memory list.
    loadReminders();
  } catch (error) {
    toast(error.message || voiceLine("failed", "read a reminder from that"), true);
  }
}

//: Marks what the reader missed (`ai/promises_guess.py`). Not over a box being written in: its words are not the note's yet.
function guessItem(text, noteId, sealed) {
  if (typeof noteId !== "number" || selectionPopupField || sealed) return [];
  return [makeMenuItem("ph:target Mark as a guess", "Promises asks how it turned out, once, after its day", () => markAsGuess(text, noteId))];
}

//: A sentence of a note is a guess because the person says so, or, when it was read as one already, is none.
async function markAsGuess(words, entryId) {
  const post = (path, body) => apiJson(`/promises/guesses${path}`, { method: "POST", body: JSON.stringify(body) })
    .finally(() => document.dispatchEvent(new CustomEvent("promises:changed")));
  const mark = () => post("", { entry_id: entryId, words });
  let said;
  try {
    said = await mark();
  } catch (error) {
    return toast(error.message || voiceLine("failed", "mark that as a guess"), true);
  }
  const { id, before } = said;
  if (said.state === "answered") return toast(`You have marked that guess already: ${before === "partly" ? "partly right" : before}.`);
  const due = new Date(`${said.due}T00:00:00`);
  const year = due.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" };
  const day = due.toLocaleDateString(undefined, { day: "numeric", month: "short", ...year });
  const asks = due < new Date().setHours(0, 0, 0, 0) ? "Promises asks now how it turned out." : `After ${day}, Promises asks how it turned out.`;
  if (said.state === "marked") {
    return offerUndo("Marked a guess", `Marked as a guess. ${asks}`, () => post(`/${id}/undo`, { entry_id: entryId, before }), mark);
  }
  const drop = () => post(`/${id}`, { state: "dropped" });
  toastAction(`That is a guess already. ${asks}`, "Not a guess", async () => {
    try {
      await drop();
      offerUndo("Took away a guess", "Not a guess, then. It will not be asked.", () => post(`/${id}`, { state: "clear" }), drop);
    } catch (error) {
      toast(error.message || voiceLine("failed", "change that guess"), true);
    }
  });
}

// Replace a field's selected range and reselect the passage. `input` is
// dispatched because autosave, the counter and the preview listen for it.
function wrapFieldSelection(field, before, after) {
  const { el, start, end, text } = field;
  el.value = el.value.slice(0, start) + before + text + after + el.value.slice(end);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.focus();
  el.setSelectionRange(start + before.length, start + before.length + text.length);
}

// Keep the menu inside the window ("shows the Popup buttons within the
// application window"): measured after opening and flipped, the shape
// `buildMenuGroupButton` uses.
function clampSelectionMenu(menu) {
  menu.classList.remove("menu-flip-up", "menu-flip-left");
  //: **A menu that has left its box is already placed, and flipping it here
  //: collapses it.** Reported: "when I highlight text and the popup kebab
  //: button appears, the first time I click it, a little collapsed line
  //: appears below it, then I need to click the button to close the popup and
  //: reopen it for it to actually show".
  //:
  //: `openActionMenu` calls `escapeMenuIfClipped` first, which reparents a
  //: clipped menu to `<body>`, makes it `position: fixed` and writes an
  //: explicit `top`. `.menu-flip-up` is `top: auto; bottom: calc(100% + 4px)`,
  //: written for a menu positioned against its own offset parent; on an
  //: escaped menu that `100%` resolves against the viewport, so the rule asks
  //: for a box whose bottom edge is four pixels above the top of the screen
  //: and the auto-height box collapses to its own padding. That is the strip
  //: in the report, and it is the same over-constraint
  //: `escapeMenuIfClipped` already guards against for `action-menu-flip`,
  //: one line of which says so: "Both at once over-constrains an auto-height
  //: box, which reproduced as the menu collapsing to its own padding."
  //:
  //: The second click appears to fix it because by then `_escapedHome` is set,
  //: `escapeMenuIfClipped` returns early, and whichever branch runs next
  //: happens not to add the class.
  //:
  //: Nothing is lost by leaving early: `placeEscapedMenu` positions the menu
  //: against the viewport directly, which is strictly better than choosing
  //: between two fixed anchors, and it is what this function is trying to
  //: approximate.
  if (menu.classList.contains("action-menu-escaped") || menu._escapedHome) return;
  const margin = 8;
  let rect = menu.getBoundingClientRect();
  if (rect.bottom > window.innerHeight - margin) menu.classList.add("menu-flip-up");
  rect = menu.getBoundingClientRect();
  if (rect.left < margin) menu.classList.add("menu-flip-left");
}

// A passage, quoted, its origin attributed under it: a blockquote, because a
// clipping is somebody else's words, and a real markdown link so it stays
// clickable.
function clippingMarkdown(text, source) {
  const quoted = text
    .split("\n")
    .map((line) => `> ${line}`)
    .join("\n");
  if (!source) return quoted;
  const label = source.title || source.url;
  return `${quoted}\n\n: [${label}](${source.url})`;
}

async function saveSelectionAsNote(text, { draft = false, source = null, from = null } = {}) {
  const content = source ? clippingMarkdown(text, source) : text;
  // Real metadata beside the body's own quote and link (BACKLOG §65): the body
  // keeps the note a portable markdown file, the columns let a card show a
  // badge without parsing it back out.
  const sourceFields = source
    ? { source_url: source.url, source_title: source.title || "" }
    : {};
  //: Words from a private note, or a private picture (an address), make a private one.
  sourceFields[typeof from === "string" ? "from_file" : "from_note_id"] = from;
  //: **Said the moment it is pressed** (INBOX 446): the save waits on the
  //: server, which files the note first, and seconds of nothing read as a dead
  //: menu item. A progress toast now, then where it went, with Open.
  const progress = toastProgress(draft ? "Saving as a draft…" : "Saving as a note…");
  try {
    let created = await apiJson("/entries", {
      method: "POST",
      //: Filed in the background, as Capture's are: filing first held the
      //: answer for as long as the model took (INBOX 446).
      body: JSON.stringify({ content, is_draft: draft, defer_filing: true, ...sourceFields }),
    });
    // Undoable, like every other create (the global stack, `pushUndo`).
    pushUndo(
      draft ? "Saved a selection as a draft" : "Saved a selection as a note",
      async () => {
        await api(`/entries/${created.id}`, { method: "DELETE" });
        await refreshEntries([created.id]);
      },
      async () => {
        created = await apiJson("/entries", {
          method: "POST",
          body: JSON.stringify({ content, is_draft: draft, defer_filing: true, ...sourceFields }),
        });
        await refreshEntries([created.id]);
      }
    );
    // Unconditional, as in saveChatAnswerAsNote(): the popup may not be on the
    // Notes tab, and `entries` must not go stale.
    await refreshEntries([created.id]);
    progress.done(
      draft ? "Saved as a draft." : "Saved as a note, filing it now.",
      { actionLabel: "Open it", onAction: () => flashEntry(created.id), go: { open: "entry", id: created.id } }
    );
  } catch (error) {
    progress.done(error.message || "Couldn't save that note.", { isError: true });
  }
}

// Append the selection to a note the user picks (`pickEntryDialog`; the chat's
// Attach picker is the composer's). `jump` is for the writing desk's "Insert
// into a note": `flashEntry` would walk off its half-written draft, so the
// trip is offered (`toastAction`) instead.
//: `from`: note ids, a picture's address, or `true` for what is already known to be private.
mayAskAbout.words = async function wordsArePrivate(from) {
  const ask = (one) => one === true || apiJson(typeof one === "string" ? `/kept-words/private-source?url=${encodeURIComponent(one)}` : `/entries/${one}`).then((said) => said.is_private, () => true);
  return (await Promise.all([from].flat().filter(Boolean).map(ask))).some(Boolean);
};

//: **Private words are never sent to Atlas** (L-general-3001): the chat keeps its transcript readable. One in an
//: open private space is sealed with the space, so it may.
async function mayAskAbout(from) {
  if (atlasMayRead({ is_private: await mayAskAbout.words(from) })) return true;
  toast("Private words are not sent to Atlas. Ask in a chat inside an open private space.");
  return false;
}

//: One door into the chat for any object: a note, a document, a board, a
//: file. Named, so the agent's own tools find it.
async function askAtlasAboutThing(kind, name, from = null, question = "") {
  if (from && !(await mayAskAbout(from))) return;
  const label = String(name || "").trim().slice(0, 80) || `this ${kind}`;
  await switchTab("chat");
  const input = $("chat-input");
  if (!input) return;
  input.value = question || `Tell me about my ${kind} "${label}" and what it connects to.`;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.focus();
}

//: Whether an editing box holds private words, by its id: the open document, or a note box with Private pressed.
mayAskAbout.box = function wordsBoxPrivate(id) {
  if (id === "doc-content") return Boolean(typeof currentDoc !== "undefined" && currentDoc?.is_private);
  const [button, kept] = { "entry-content": ["#entry-private", "captureDraftPrivate"], "capture-card-body": ['[data-cc="private"]', "captureCardPrivate"], "quick-note-text": ["#quick-note-private"] }[id] || [];
  return Boolean(button) && noteBoxPrivate(document.querySelector(button), kept);
};

//: A private note's words into a readable note is the person's call, asked, never done quietly. A source
//: that cannot be read is taken as private.
appendSelectionToNote.mayTake = async function mayTakeWordsFrom(from, target) {
  if (target.is_private || !(await mayAskAbout.words(from))) return true;
  return confirmDialog("These words come from a private note, and that note is readable. Add them to it anyway?");
};

async function appendSelectionToNote(text, { jump = true, message = null, what = "the selected text", from = null } = {}) {
  const entry = await pickEntryDialog(message || "Add the selected text to which note?");
  if (!entry) return;
  if (!(await appendSelectionToNote.mayTake(from, entry))) return;
  const before = entry.content;
  const after = `${before.trimEnd()}\n\n${text}`;
  try {
    await api(`/entries/${entry.id}`, {
      method: "PUT",
      body: JSON.stringify({ content: after }),
    });
    pushEntryPutUndo(entry.id, "Added text to a note", { content: before }, { content: after });
    await refreshEntries([entry.id]);
    if (jump) {
      toast(voiceLine("done", "Added to the note"));
      flashEntry(entry.id);
    } else {
      toastAction("Added to the note.", "Open it", () => flashEntry(entry.id), { go: { open: "entry", id: entry.id } });
    }
  } catch (error) {
    toast(error.message || voiceLine("failed", `add ${what} to the note`), true);
  }
}
