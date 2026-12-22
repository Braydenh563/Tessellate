// library-cards.js: the Library card, card sizes and opening an item, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right before library.js, so top-level order is unchanged.

//: A code file's card: its type's glyph, and its first lines as written, in monospace (a `#` is a comment, not a heading).
//: The glyph is for any item (the type's, else the kind's); the preview says whether it took the item (L-documents-165).
libraryCard.glyph = function (icon, item, meta) {
  const code = item.kind === "document" ? loadDocTypeTable.codeKind(item) : null;
  setLabel(icon, code ? `ph:${code.icon}` : meta ? meta.icon : "•");
};
libraryCard.codePreview = function (preview, item) {
  if (item.kind !== "document" || !loadDocTypeTable.codeKind(item)) return false;
  preview.classList.add("library-card-preview-code");
  preview.textContent = item.preview;
  return true;
};

function libraryTitleAndPreview(title, preview, mayBeClipped = true) {
  const text = String(preview || "").trim();
  const bare = String(title || "").replace(/…$/, "").trim();
  if (!text || !bare || !text.startsWith(bare)) return { title, preview: text };
  //: Cut short: the server clips an untitled note's first line at 60
  //: characters with no ellipsis of its own (routes_library.py), so a cut is
  //: a title that long, or one the text carries on from mid-word.
  const cut =
    mayBeClipped &&
    (/…$/.test(title) || bare.length >= LIBRARY_CLIPPED_TITLE - 1 || /\w/.test(text[bare.length] || ""));
  if (!cut) {
    return { title, preview: text.slice(bare.length).replace(/^[\s:.,;·-]+/, "").trim() };
  }
  const end = text.slice(bare.length).search(/[.?!](\s|$)/);
  const sentenceEnd = end === -1 ? text.length : bare.length + end + 1;
  if (sentenceEnd <= LIBRARY_TITLE_SENTENCE_MAX) {
    return { title: text.slice(0, sentenceEnd).trim(), preview: text.slice(sentenceEnd).trim() };
  }
  //: The server's cut can land mid-word ("...something l" / "ike"), and the
  //: preview then opened on half a word ("…ke \"what's in my notebook"; the
  //: devibe pass, a 1440 still of the Library). Both halves move back to the
  //: last space in the title, so each ends and starts on a whole word.
  let at = bare.length;
  if (/\w/.test(text[at] || "") && /\w/.test(text[at - 1] || "")) {
    const space = bare.lastIndexOf(" ");
    if (space > 20) at = space;
  }
  const rest = text.slice(at).trim();
  const shownTitle = at === bare.length ? title : `${bare.slice(0, at).trim()}…`;
  return { title: shownTitle, preview: rest ? `…${rest}` : "" };
}

//: **A settings change, said in words.** The log records a preference edit
//: as the server wrote it, `key=value` with the value in Python's own
//: spelling (routes_settings.py `update_preferences`): `disabled_tools=[
//: 'find_contradictions']`, `avatar_style={'variant': 14, ...}`. A reader
//: of their own notebook's history should see "Tools switched off: find
//: contradictions". Rows already in the log are read the same way, so
//: this is done here rather than when the row is written. Anything that
//: is not one `key=value` is returned as it came.
function activityDetailText(detail) {
  const ACTIVITY_SETTING_NAMES = {
    notifications_muted_except_reminders: "Mute notifications except reminders",
    disabled_tools: "Tools switched off",
    avatar_style: "Your look",
    user_profile: "About me",
    display_name: "Your name",
  };

  function activitySettingValue(raw) {
    const value = raw.trim();
    if (value === "True") return "on";
    if (value === "False") return "off";
    if (value === "None" || value === "" || value === "[]" || value === "{}") return "none";
    if (value === "…") return "changed";
    //: A dict is a whole group of choices (a look, a layout): which of them
    //: moved is not in the record, so it says only that it changed.
    if (value.startsWith("{")) return "changed";
    if (value.startsWith("[")) {
      const items = value.slice(1, -1).split(",").map((s) => s.trim().replace(/^['"]|['"]$/g, ""));
      return items.filter(Boolean).map((s) => s.replace(/_/g, " ")).join(", ") || "none";
    }
    return value.replace(/^['"]|['"]$/g, "");
  }

  const text = String(detail || "").trim();
  const match = /^([a-z][a-z0-9_]*)=([\s\S]*)$/.exec(text);
  if (!match) return text;
  const [, key, raw] = match;
  const words = key.replace(/_/g, " ");
  const name = ACTIVITY_SETTING_NAMES[key] || words.charAt(0).toUpperCase() + words.slice(1);
  return `${name}: ${activitySettingValue(raw)}`;
}

//: **A kind whose label does not make a sentence** (libtl-0926, measured
//: on every chip at zero): the Archived chip said "No archived yet.". One
//: short sentence, as the recipe asks (DESIGN.md, empty state); how a thing
//: gets archived is what the Ask Atlas line under it is for.
const LIBRARY_EMPTY_SAYS = {
  shelved: "Nothing archived yet.",
};

//: What the grid's delegated listeners need of a card: its item, and the rows and name of its ⋯ menu.
function libraryCard(item) {
  // An `<article>` rather than a `<button>`: the card carries its own ⋯ menu,
  // and a button inside a button is invalid markup that browsers resolve by
  // dropping one of them. Nor is it a button by role (INBOX 433): the title
  // is the card's one control that opens it, stretched over the card
  // (`cardOpener`, menus.js), and one card of the grid is a Tab stop
  // (`setLibraryCardStop`).
  const card = document.createElement("article");
  card.className =
    `library-card library-${item.kind}` + (item.private ? " library-private" : "");
  // Lets a caller (flashLibraryItem) find one specific card to scroll to and
  // highlight, the same way #entry-list li[data-id] already works for notes.
  card.dataset.id = item.id;
  //: A card that is a note says which (`noteIdOf`).
  const markNote = () => {
    if (["note", "shelved", "archived", "draft"].includes(item.kind)) card.dataset.noteId = item.id;
  };
  markNote();
  const meta = LIBRARY_KINDS.find((k) => k.key === item.kind);

  // A thumbnail where there is one to show. A grid of picture files that shows
  // the word "PNG" seven times is a list pretending to be a gallery, and this
  // is the one kind whose content *is* what it looks like.
  libraryCard.thumb(card, item);

  const top = document.createElement("div");
  top.className = "library-card-top";
  // Tick to select. Only for the kinds a bulk action can actually do something
  // to: an activity row is a record of the past and a tag is not a file, so
  // offering either a checkbox would be offering a Delete that does nothing.
  if (item.kind !== "activity" && item.kind !== "tag" && item.kind !== "highlight") {
    const tick = document.createElement("input");
    tick.type = "checkbox";
    tick.className = "library-card-tick";
    tick.title = "Select";
    tick.checked = librarySelection.has(libraryKeyOf(item));
    tick.setAttribute("aria-label", `Select ${item.title}`);
    top.appendChild(tick);
  }
  const icon = document.createElement("span");
  icon.className = "library-card-icon";
  libraryCard.glyph(icon, item, meta);
  if (meta && meta.label) {
    icon.setAttribute("role", "img");
    icon.setAttribute("aria-label", meta.label);
  } else {
    icon.setAttribute("aria-hidden", "true");
  }
  const title = document.createElement("strong");
  title.className = "library-card-title";
  // A note's title is its first line, so it carries the note's own markup too.
  // Everything else has a real title and renders as plain text through the
  // same call, which is harmless.
  // Strip block markdown (like headings) from the title before inline rendering,
  // so a note starting with `# Title` doesn't show the raw `# `.
  let cleanTitle = item.title.replace(/^#{1,6}\s+/gm, "").replace(/^>\s?/gm, "");
  const { title: shownTitle, preview: shownPreview } = libraryTitleAndPreview(
    cleanTitle,
    item.preview,
    item.kind === "note" || item.kind === "shelved" || item.kind === "archived" || item.kind === "draft"
  );
  cleanTitle = shownTitle;
  renderInlineMarkdown(title, cleanTitle, []);
  // The 2-line clamp above cuts a long title off mid-word with no way to read
  // the rest short of opening the card, a native tooltip costs nothing.
  title.title = cleanTitle;
  if (item.pinned) {
    //: **The same flag means two different things here**, and this card is
    //: the one place both kinds land side by side. A pinned *chat* is kept at
    //: the top of the list, that is a pin. A pinned *note* is a Favourite:
    //: one flag that both floats it and collects it into the sidebar's
    //: Favourites row, renamed everywhere else and missed here.
    const isChat = item.kind === "chat";
    const pin = document.createElement("span");
    setLabel(pin, isChat ? "ph:push-pin" : "ph:star");
    if (!isChat) pin.firstElementChild?.classList.add("star-fill");
    pin.title = isChat ? "Pinned" : "Favourite";
    pin.className = "library-card-pin";
    //: Inside the title, before its words, so a card and a row both keep it beside the name they are about.
    title.prepend(pin);
  }
  top.append(icon, title);
  card.appendChild(top);

  // A chat's title *is* its first question, so its preview would be the same
  // sentence again one line down and one shade greyer, a card that looks like
  // a bug rather than one with more metadata on it.
  //
  // **But "starts with the title" was the wrong test**, and it is what was
  // behind "I can't see a lot of the response in the cards": a *note's* title
  // is the first 60 characters of the note, so every note card matched and
  // every note card lost its preview entirely, leaving 60 characters of a
  // 420-character card. The question is not whether the preview begins with
  // the title, it is whether it goes on to say anything more.
  //: The repeat itself is now taken out by `libraryTitleAndPreview` above:
  //: what reaches here is only what the preview says beyond the title. A
  //: card whose words are all in its title gets two more lines of title
  //: (`.library-card-whole`), so a one-sentence note is read to its end.
  card.classList.toggle("library-card-whole", !shownPreview && cleanTitle !== item.title);
  //: In Rows a title with no preview takes the preview's column too.
  card.classList.toggle("library-card-bare", !shownPreview);
  if (shownPreview) {
    const preview = document.createElement("p");
    preview.className = "library-card-preview";
    // Inline markdown, the same renderer the note list uses (§22): a note
    // written with **bold** and `code` in it was showing its asterisks and
    // backticks here, which is the Library rendering the *source* of a note
    // while every other surface renders the note. Inline only: block elements
    // would turn a card into a document, which is what the clamp is for.
    //: **An activity row's detail is a record, never markdown** (INBOX 426
    //: z, image 90): `notifications_muted_except_reminders=False` went
    //: through the inline renderer, which read `_muted_except_` as italics
    //: and printed "notificationsmutedexcept_reminders". It is plain text,
    //: and a settings change is said in words (`activityDetailText`).
    if (item.kind === "activity") {
      preview.textContent = activityDetailText(shownPreview);
    } else if (!libraryCard.codePreview(preview, item)) {
      const cleanPreview = shownPreview.replace(/^#{1,6}\s+/gm, "").replace(/^>\s?/gm, "");
      renderInlineMarkdown(preview, cleanPreview, []);
    }
    card.appendChild(preview);
  }

  const foot = document.createElement("div");
  foot.className = "library-card-meta";
  //: **"Uncategorised" is not a fact.** It was printed on the foot of every
  //: note card that has no category, eleven identical copies on one seeded
  //: screen, each as loud as a real category on the card beside it. An
  //: unset property is left out, which is how Linear and Notion draw one; a
  //: real category is drawn the way the note's own meta row draws it (a dot
  //: in the category's colour, then its name in ink), so a note reads the
  //: same in the Library as in the list.
  const isNoteKind = item.kind === "note" || item.kind === "shelved" || item.kind === "archived";
  const detail = document.createElement("span");
  if (item.detail === "Uncategorised") {
    detail.classList.add("library-card-detail-none");
  } else {
    setLabel(detail, item.detail);
    if (isNoteKind && item.detail) {
      detail.className = "library-card-category";
      paintCategoryDot(detail, item.detail);
    }
  }
  const when = document.createElement("span");
  when.className = "library-card-when";
  //: A chat shows when it was last spoken in (`last_at`), not when its row last changed (a pin or a rename moves that).
  const shownAt = item.last_at || item.updated_at;
  when.textContent = relativeTime(shownAt);
  when.title = whenText(shownAt);
  foot.append(detail, when);
  card.appendChild(foot);

  const kindWord = meta ? meta.label.replace(/s$/, "") : item.kind;
  card.title = `${kindWord} · ${item.title}`;
  //: Named on the control now, not the box: the title is what a screen
  //: reader lands on, and it says the kind and the category as the card did.
  //: The visible words first, then the kind and the category (SH4): the name
  //: has to contain what is on the card, or voice control cannot say it.
  cardOpener(title, null, `${title.textContent}, ${kindWord.toLowerCase()}${item.detail ? `, ${item.detail}` : ""}`);

  const actions = withLibraryCopyActions(libraryActions(item), item.kind, item.title, item.id);
  //: **A card holds no listeners and no menu** (L-general-673: 8 listeners and a prebuilt `.action-menu` a card). Its
  //: ⋯ is the stub opener (`kebabMenu(null)`), filled in place on the first press (`kebabMenu.fill`) (the `onSurface` wire below); `rowMenu` keeps the rows for a right-click and F2 before that.
  const label = `Actions for ${item.title}`;
  if (actions.length) {
    const stub = kebabMenu(null, label);
    stub.rowMenu = { items: actions, ariaLabel: label };
    stub.classList.add("library-card-menu");
    card.appendChild(stub);
  }
  libraryCard.records.set(card, { item, actions, label });
  card.dataset.stopKey = libraryKeyOf(item);
  setLibraryCardStop(card, false);
  return card;
}
//: A card's picture, split from `libraryCard`.
libraryCard.thumb = (card, item) => {
  if (item.kind === "image") {
    const thumb = document.createElement("img");
    thumb.className = "library-card-thumb";
    thumb.src = mediaSrc(item.thumb_attachment_id ? `/files/${item.thumb_attachment_id}` : item.thumb_url);
    thumb.alt = "";
    thumb.loading = "lazy";
    //: A sealed picture gets the "Locked picture" tile in its place, not a card with nothing (media.js).
    thumb.addEventListener("error", async () => (await keptAsLockedPicture(thumb)) || thumb.remove());
    card.appendChild(thumb);
  } else if (item.kind === "file" && (item.mime || "").startsWith("image/")) {
    const thumb = document.createElement("img");
    thumb.className = "library-card-thumb";
    thumb.src = mediaSrc(libraryActions.door(item).get);
    thumb.alt = "";
    thumb.loading = "lazy";
    // A file whose bytes have gone leaves a broken-image glyph, which reads as
    // a bug in the Library rather than as a missing file.
    thumb.addEventListener("error", () => thumb.remove());
    card.appendChild(thumb);
  } else if (
    (item.kind === "note" || item.kind === "shelved" || item.kind === "archived") &&
    (item.thumb_attachment_id || (item.thumb_url && !isRemoteImage(item.thumb_url)))
  ) {
    // A sketch is a note whose actual content is a file attachment, not
    // text: without this a sketch card in the Library was a bare title
    // with nothing under it, indistinguishable from any empty note.
    //
    // `thumb_url` is the other half of the same fix: a pasted or dropped
    // image lives as inline markdown in the note's own content, never as an
    // Attachment, so it needed its own source, a sketch's card showed its
    // drawing and a pasted-image note's card showed nothing at all, which
    // is the inconsistency this closes. Already an absolute URL
    // (`/media/...` or `https://...`, whatever the note itself renders it
    // as), so it goes to mediaSrc() as-is rather than through `/files/{id}`.
    const thumb = document.createElement("img");
    thumb.className = "library-card-thumb";
    thumb.src = item.thumb_attachment_id
      ? mediaSrc(`/files/${item.thumb_attachment_id}`)
      : mediaSrc(item.thumb_url);
    thumb.alt = "";
    thumb.loading = "lazy";
    thumb.addEventListener("error", () => thumb.remove());
    card.appendChild(thumb);
  }
};

//: **One Tab stop for the whole grid** (libtl-0926). Every card was three
//: stops (itself, its tick, its ⋯), and the grid keeps growing as it
//: scrolls, so Tab from the search went through 400 presses without leaving
//: the grid on a thousand-note notebook: the pages, the bin's bar and
//: everything after the grid could not be reached from the keyboard. Now one
//: card is the grid's stop, with its own tick and ⋯ after it, the arrow keys
//: move between cards (navigation.js, `ARROW_NAV_LISTS`), and whichever card
//: takes the focus, by key or by click, becomes the stop. The same pattern
//: as the Notes list and the Timeline's rows.
//: The card itself is not a stop (INBOX 433): its title is (`cardOpener`).
const LIBRARY_CARD_STOPS = ".card-open, .library-card-tick, .library-card-menu > button";
function setLibraryCardStop(card, on) {
  for (const control of card.querySelectorAll(LIBRARY_CARD_STOPS)) control.tabIndex = on ? 0 : -1;
}
//: After each chunk: the card last used, when it is drawn, or the first.
function ensureLibraryGridStop(grid) {
  if (grid.querySelector(".library-card .card-open[tabindex='0']")) return;
  const keep = grid.dataset.stopKey;
  const card = (keep && [...grid.querySelectorAll(".library-card")].find((c) => c.dataset.stopKey === keep)) ||
    grid.querySelector(".library-card");
  if (card) setLibraryCardStop(card, true);
}
document.addEventListener("documents-undone", () => {
  if ($("library-grid")?.offsetParent) loadLibrary();
});
//: `onSurface`: a bare `$` here built the whole Library page (589 elements) at the load of a Documents open.
//: **One set of listeners for every card** (L-general-673; the focus stop, the press, the tick, the title's keys and the
//: ⋯). A press on the tick or the ⋯ is that control's own and never opens the card, as the listeners it replaces stopped it.
libraryCard.records = new WeakMap();
onSurface("library", () => {
  const grid = $("library-grid");
  grid.addEventListener("click", (event) => {
    const card = event.target.closest?.(".library-card");
    const rec = card && libraryCard.records.get(card);
    if (!rec) return;
    const menu = event.target.closest(".library-card-menu");
    if (menu || event.target.closest(".library-card-tick")) {
      event.stopPropagation();
      //: Built once: an open menu leaves its wrap for the page (`wireEscapedActionMenu`), so the wrap is no test of it.
      if (menu && !rec.built) {
        rec.built = true;
        kebabMenu.fill(menu, rec.actions, rec.label).press();
      }
      return;
    }
    openLibraryItem(rec.item);
  });
  grid.addEventListener("change", (event) => {
    const rec = libraryCard.records.get(event.target.closest?.(".library-card"));
    if (rec && event.target.classList.contains("library-card-tick")) toggleLibrarySelection(rec.item, event.target.checked);
  });
  grid.addEventListener("keydown", (event) => {
    const rec = libraryCard.records.get(event.target.closest?.(".library-card"));
    if (!rec || !event.target.classList.contains("card-open") || (event.key !== "Enter" && event.key !== " ")) return;
    event.preventDefault();
    openLibraryItem(rec.item);
  });
  grid.addEventListener("focusin", (event) => {
    const card = event.target.closest?.(".library-card");
    if (!card || card.querySelector(".card-open")?.tabIndex === 0) return;
    for (const open of grid.querySelectorAll(".library-card .card-open[tabindex='0']")) {
      setLibraryCardStop(open.closest(".library-card"), false);
    }
    setLibraryCardStop(card, true);
    grid.dataset.stopKey = card.dataset.stopKey || "";
  });
});

// Each kind opens where it is actually worked on. The Library finds things; it
// is not a fifth editor.
function openLibraryItem(item) {
  if (item.kind === "quiz" || item.kind === "deck") {
    //: A quiz or deck opens in Chat, taken again from its notes (decision 82).
    switchTab("chat");
    sendChatMessage(item.retake || `Quiz me on ${item.title}`);
  } else if (libraryIsDoc(item.kind)) {
    openDocumentFromNote(item.id); // the Documents page, on this document
  } else if (item.kind === "chat") {
    switchTab("chat");
    openConversation(item.id, item.turn);
  } else if (item.source === "media") {
    //: No note holds an upload: it opens in the app, a picture in the viewer and a file beside its text, never as a bare
    //: file in a tab of its own (which the desktop window hands to a browser with no key to it).
    ensureModule("replyKit").then(() => openCitationPeek.openAddress(`#/library/image/${item.id}`));
  } else if (item.kind === "image") {
    //: A picture on a note opens the note it was attached to.
    flashEntry(item.entry_id);
  } else if (item.kind === "recording") {
    ensureModule("meetings").then(() => openRecordings(item.id));
  } else if (item.kind === "link") {
    if (item.url) window.open(item.url, "_blank", "noopener");
  } else if (item.kind === "file") {
    // The note, not the raw file: a download is one click further and the note
    // is the thing that says why the file was kept.
    flashEntry(item.entry_id);
  } else if (item.kind === "board" || item.kind === "map") {
    //: The board, not the entry behind it. Opening the note would show the
    //: row a board happens to be stored in, which is an empty note, and is
    //: the same class of mistake as drawing it with a pencil icon.
    if (typeof openWhiteboardBoard === "function") openWhiteboardBoard(item.id);
    else flashEntry(item.id);
  } else if (item.kind === "note" || item.kind === "draft") {
    // Drafts open exactly like notes. flashEntry already knows how, it turns
    // the Drafts filter on when its target is one, because drafts are excluded
    // from every other view. What was missing was this branch: the "draft"
    // kind arrived with the Library's new Drafts chip and nothing routed it,
    // so selecting a draft and pressing Open did nothing at all.
    flashEntry(item.id);
  } else if (item.kind === "tag") {
    // A tag's job is finding the notes that carry it, so opening one does
    // exactly that rather than opening a tag editor nobody asked for.
    switchTab("notes");
    showNotesSection("browse");
    const box = $("note-search");
    if (box) {
      box.value = `tag:${item.title}`;
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
  } else if (item.kind === "highlight") {
    // The note the passage is in; the passage is read in place there.
    flashEntry(item.entry_id);
  } else if (item.kind === "activity" && item.entry_id) {
    // The note the entry in the log is about, when it still exists.
    flashEntry(item.entry_id);
  } else if (item.kind === "activity") {
    // No related note to jump to (a preference change, a tag merge, a
    // password change): the click's only useful job left is showing the
    // whole record. `item.preview` is what the card already shows, clipped
    // to ACTIVITY_DETAIL_CHARS server-side; re-fetching by id gets the
    // record's real, un-clipped `detail` for anything long enough to have
    // lost the end of it.
    apiJson(`/audit?id=${item.id}&limit=1`)
      .then((rows) => showDetailDialog(item.title, rows[0]?.detail || item.preview || "(no detail recorded)"))
      .catch(() => showDetailDialog(item.title, item.preview || "(no detail recorded)"));
  } else if (item.kind === "archived") {
    // Restore and permanent delete are both on this card's own ⋯ menu, and
    // reading the note in full is the one thing a card cannot do, so that is
    // all this opens. It used to send the user to #bin-panel, which is the
    // only reason that panel outlived the Library's Bin chip. A binned
    // thing of any other kind has nothing to read that its card does not show,
    // so opening one offers to bring it back (WORLD_CLASS_PLAN 5 item 10).
    if (item.subtype !== "note") {
      confirmDialog(`“${item.title}” is in the bin. Restore it?`, { confirmLabel: "Restore" }).then(async (yes) => {
        if (!yes) return;
        if ((await bringBack([item])) && item.subtype === "document") openDocumentFromNote(item.id);
      });
    } else {
      openBinnedNote(item.id);
    }
  }
}

// --- reading a binned note in full (§36G) ----------------------------------
//
// **This is what let #bin-panel be deleted.** The Library card shows a
// preview, which is right for a grid of mixed things and wrong as the only
// way to see a note you are about to destroy, "restore or delete for good?"
// is a question you answer by reading the note, and the panel was the last
// place in the app that could still show one.
//
// Read-only. Editing a binned note would mean deciding whether the edit
// un-deletes it, and the honest answer is that you restore it first.
let binnedNoteId = null;

async function openBinnedNote(entryId) {
  binnedNoteId = entryId;
  const overlay = $("binned-overlay");
  const body = $("binned-body");
  body.replaceChildren();
  setLabel($("binned-meta"), "ph:spin Loading the note…");
  overlay.classList.remove("hidden");
  $("binned-close").focus();
  let entry;
  try {
    // `?deleted=true`, an ordinary read still 404s on a binned note, so
    // reaching into the bin is something the caller says it means to do.
    entry = await apiJson(`/entries/${entryId}?deleted=true`);
  } catch (error) {
    $("binned-meta").textContent = `Couldn't open that note: ${error.message}`;
    return;
  }
  if (binnedNoteId !== entryId) return; // a second open overtook this one
  const days = prefsCache ? prefsCache.recycle_bin_days : 30;
  const binned = entry.deleted_at ? relativeTime(entry.deleted_at) : "recently";
  $("binned-meta").textContent =
    `Deleted ${binned} · written ${relativeTime(entry.created_at)} · ` +
    `kept for ${nounCount(days, "day")} from deletion, then cleared automatically. Read-only until restored.`;
  // The note's own markdown, as the notebook renders it everywhere else. A
  // binned note is still a note, and showing it as flat text here would make
  // it look like a different, lesser thing than the one you deleted.
  renderMarkdown(body, entry.content || "");
}

function closeBinnedReader() {
  binnedNoteId = null;
  $("binned-overlay").classList.add("hidden");
}

onSurface("library", () => {
  $("binned-close").addEventListener("click", closeBinnedReader);
});
onSurface("library", () => {
  $("binned-restore").addEventListener("click", async () => {
    const id = binnedNoteId;
    if (!id) return;
    try {
      await apiJson(`/entries/${id}/restore`, { method: "POST" });
      pushBinPairUndo("Restored a note from the bin", `/entries/${id}`, `/entries/${id}/restore`, true, () => Promise.all([refreshEntries([id]), loadLibrary()]));
      toast(voiceLine("done", "Restored"));
    } catch (error) {
      toast(voiceLine("failed", "restore that note", error.message), true);
      return;
    }
    closeBinnedReader();
    loadLibrary();
    refreshEntries([id]);
  });
});
onSurface("library", () => {
  $("binned-purge").addEventListener("click", async () => {
    const id = binnedNoteId;
    if (!id) return;
    // The note is on screen and has just been read, so the dialog does not have
    // to quote it back the way the old bin row's did: "this cannot be undone"
    // is the whole of what is left to say.
    if (!(await confirmDialog("Permanently delete this note?\n\nThis cannot be undone."))) return;
    try {
      await apiJson(`/entries/${id}/purge`, { method: "DELETE" });
      undoStoreClear.purged("note", id);
      toast(voiceLine("done", "Deleted for good"));
    } catch (error) {
      toast(voiceLine("failed", "delete that note", error.message), true);
      return;
    }
    closeBinnedReader();
    loadLibrary();
  });
});

// BACKLOG §22's still-open half of "take me to the thing the agent just
// changed": a destructive result (delete_note) used to reuse flashEntry,
// which only ever looks in the ordinary browse list, a note the agent just
// binned is never there, so the "View" button silently found nothing. This
// looks in the Library's own Bin filter instead, the one place a binned note
// actually lives (routes_library.py's _archive(), kind "archived").
async function flashLibraryItem(kind, id) {
  switchTab("library"); // already kicks off its own loadLibrary() in the background
  flashLibraryItem.all();
  libraryKind = kind;
  const showBinned = $("library-show-binned");
  if (kind === "archived" && showBinned) showBinned.checked = true;
  renderLibraryFilters();
  renderLibrary(); // in case libraryItems is already fresh (tab was already open)
  // switchTab's own loadLibrary() fetch may still be in flight, starting a
  // second one here to await would race it, and whichever finishes last wins
  // the final render, silently dropping the flash the other one applied.
  // Polling for the card sidesteps the race: it waits for whichever render
  // actually lands instead of assuming which one that is.
  const card = await (async () => {
    for (let i = 0; i < 20; i++) {
      const found = document.querySelector(`#library-grid [data-id="${id}"]`);
      if (found) return found;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return null;
  })();
  if (!card) return;
  const reduced = reducedMotionWanted();
  card.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" });
  // "flash" alone only draws on a note-list <li> or something already
  // carrying "flash-target" (01-forms-settings.css): a library card is
  // neither, so both classes are needed here for the highlight to render.
  card.classList.remove("flash");
  void card.offsetWidth;
  card.classList.add("flash-target", "flash");
  announce("Showing item in the Library.");
  clearTimeout(flashLibraryItem.timer);
  flashLibraryItem.timer = setTimeout(() => card.classList.remove("flash"), 2700);
}

//: The All sub-tab, where the kinds are: the Library opens on the one it was left on, and the bin's
//: address over Images or Documents showed that sub-tab's live things (L-general-4659).
flashLibraryItem.all = () => {
  const all = $("library-subtab-all");
  if (all?.getAttribute("aria-selected") !== "true") all?.click();
};

// "+ New Skill" on the Library's AI Skills page. Reported as doing nothing,
// and it did nothing: the button was in the markup and no handler was ever
// attached to it. The skill editor lives in Settings, Skills, so this opens
// that with a blank form rather than growing a second editor that would then
// have to be kept in step with the first.
onSurface("library", () => $("skills-add-new")?.addEventListener("click", async () => {
  await openSettingsModal("skills");
  document.querySelector('[data-opens="skill-name"]')?.click();
}));

// The Library (§4, §36F). Filter and sort are first-class here rather than an
// afterthought, so they are wired like controls: every change re-renders from
// the list already in memory, with no round trip.
//: A search in a notebook bigger than one page asks the server, which
//: matches before it cuts; the kinds it did not cut stay filtered here, as
//: they always were. Each match is flagged so the local word filter, which
//: sees only a clipped preview, does not drop it again.
async function refreshLibraryServerSearch() {
  const query = ($("library-search")?.value || "").trim();
  //: The kinds the box's own text cannot read are asked of the server too (L-general-178).
  const kinds = [...new Set([...Object.keys(libraryTruncated), "board", "map", "file", "image", "recording", "link"])];
  if (!query) {
    if (libraryServerQuery) libraryItems = libraryBaseItems;
    libraryServerQuery = "";
    return;
  }
  if (query === libraryServerQuery) return;
  const body = await apiJson(`/library?q=${encodeURIComponent(query)}`).catch(() => null);
  // A later keystroke has already moved on; its own call will land.
  if (!body || ($("library-search")?.value || "").trim() !== query) return;
  const matches = (body.items || [])
    .filter((i) => kinds.includes(i.kind))
    .map((i) => ({ ...i, serverMatch: query.toLowerCase() }));
  libraryItems = libraryBaseItems.filter((i) => !kinds.includes(i.kind)).concat(matches);
  libraryServerQuery = query;
}

//: **A phrase in the search is a filter** (CHAT_PLAN section 2, the
//: Library's row): "connected to Harbor", "untouched since June", "tagged
//: work", "pinned" keep the notes they leave, read and resolved by the server
//: (`GET /read/filter`, ai/filters.py), and the words left over still search.
//: `ids` null: no filter was read, and the box is the plain search it was.
//: `words`: the notes holding the words on the meaning layer (L628: request
//: words dropped, a slip folded), which match beside the literal words.
const libraryPhrase = { q: "", ids: null, rest: "", words: null };

async function refreshLibraryPhrase() {
  const query = ($("library-search")?.value || "").trim().toLowerCase();
  if (query === libraryPhrase.q) return;
  Object.assign(libraryPhrase, { q: query, ids: null, rest: "", words: null });
  if (!query) return;
  try {
    const got = await apiJson("/read/filter?q=" + encodeURIComponent(query) + `&tz_offset_minutes=${-new Date().getTimezoneOffset()}`, { silent: true });
    if (libraryPhrase.q !== query) return;
    if (got.ids) Object.assign(libraryPhrase, { ids: new Set(got.ids), rest: (got.rest || "").toLowerCase() });
    if (got.word_ids) libraryPhrase.words = new Set(got.word_ids);
  } catch {
    // No reading: the words search as before.
  }
}

async function runLibrarySearch() {
  await Promise.all([refreshLibrarySemantic(), refreshLibraryServerSearch(), refreshLibraryPhrase()]);
  libraryCurrentPage = 1; // a new search can move an item off whatever page it was on
  renderLibrary();
}
onSurface("library", () => {
  $("library-semantic-toggle").addEventListener("change", () => {
    syncLibraryFilterButton();
    runLibrarySearch();
  });
});
onSurface("library", () => {
  $("library-search").addEventListener("input", debounced(runLibrarySearch));
});
//: **The sort is remembered, as every other Library sort is** (libtl-0926):
//: Documents (`library-docs-sort`) and Images (`LIBRARY_MEDIA_SORT_KEY`)
//: kept theirs across a reload and the All view's went back to Newest
//: first each time. The filters are not remembered, for the reason written
//: at `libraryDocsProperty`: a remembered order shows the same things, a
//: remembered filter hides most of them.
//: Restored as the script loads, not on DOM ready: the select's stand-in
//: (`sheets-selects.js`) reads the value when it wraps the select, and only
//: a `change` makes it read again, which would also render a Library that
//: has not loaded yet.
const LIBRARY_SORT_KEY = "library-sort";
onSurface("library", () => {
  (() => {
    const select = $("library-sort");
    let stored = null;
    try { stored = prefs.get(LIBRARY_SORT_KEY, null); } catch { /* a private window */ }
    if (stored && [...select.options].some((o) => o.value === stored)) select.value = stored;
  })();
});
onSurface("library", () => {
  $("library-sort").addEventListener("change", (event) => {
    try { prefs.set(LIBRARY_SORT_KEY, event.target.value); } catch { /* a private window */ }
    libraryCurrentPage = 1;
    renderLibrary();
  });
});
//: The Filter menu's button says when a filter is on (Phase 8): a menu that
//: hides "Include bin" must not also hide that the bin is being shown.
function syncLibraryFilterButton() {
  const on = Boolean($("library-semantic-toggle")?.checked || $("library-show-binned")?.checked);
  const summary = document.querySelector("#library-filter-menu > summary");
  summary?.classList.toggle("is-on", on);
  summary?.setAttribute("aria-pressed", String(on));
}
onSurface("library", () => {
  $("library-show-binned").addEventListener("change", () => {
    libraryCurrentPage = 1;
    syncLibraryFilterButton();
    renderLibraryFilters();
    renderLibrary();
  });
});
//: `onSurface`: at load this ran over the unbuilt Library page and bound nothing (the lint in test_surface_templates).
onSurface("library", () => {
  for (const button of document.querySelectorAll("button[data-library-view]")) {
    button.addEventListener("click", () => {
      prefs.set(LIBRARY_VIEW_KEY, button.dataset.libraryView);
      renderLibraryView();
      renderLibrary();
      //: The boards gallery lives in whiteboard.js and renders from its own
      //: fetch; re-rendering it here is what makes the switch take effect on
      //: the sub-tab you pressed it on rather than on your next visit.
      window.redrawLibraryBoardsGallery?.();
    });
  }
});
// The bin's own control, on the bin's own screen.
onSurface("library", () => {
  $("library-bin-empty").addEventListener("click", async () => {
    const count = libraryCounts.archived || 0;
    const ok = await confirmDialog(
      `Permanently delete ${nounCount(count, "item")} in the bin?\n\n` +
        "This cannot be undone."
    );
    if (!ok) return;
    //: The binned ids, asked for before they are gone, so what this device kept of
    //: each goes with it (`undoStoreClear.purged`).
    const binned = (await apiJson("/library").catch(() => null))?.items?.filter((item) => item.kind === "archived") || [];
    try {
      await apiJson("/recycle-bin/empty", { method: "POST" });
      for (const item of binned) undoStoreClear.purged(binRoutes(item).noun, item.id);
    } catch (e) {
      // Was unconditional before: a failed request still showed "The bin is
      // empty." right under its own error toast, one saying it worked and one
      // saying it didn't, for the same click.
      toast(e.message, true);
      return;
    }
    toast("The bin is empty.");
    loadLibrary();
    loadEntries();
  });
});

// The activity log as a file. A download needs the auth header, so the bytes
// are fetched and handed to saveFile, the way every other export is.
onSurface("library", () => {
  $("library-activity-export").addEventListener("click", async () => {
    try {
      const response = await api("/audit/export.csv");
      await saveFile("tessellate-activity.csv", await response.blob());
    } catch (e) {
      toast(e.message, true);
    }
  });
});
