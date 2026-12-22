// library-contents.js: the Contents view: topics, groups, rows and sections, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right after library.js, so top-level order is unchanged.

function bookmarkRow(bookmark) {
  const row = document.createElement("div");
  row.className = "bookmark-row";

  // The tick. Same control (and the same `.doc-list-tick` sizing) the
  // Documents sub-tab's own rows already use, so selecting a link works the
  // same way selecting a document does.
  const tick = document.createElement("input");
  tick.type = "checkbox";
  tick.className = "doc-list-tick";
  tick.checked = libraryLinksSelection.has(bookmark.id);
  tick.setAttribute("aria-label", `Select "${bookmark.title || bookmark.url}"`);
  tick.addEventListener("click", (event) => event.stopPropagation());
  tick.addEventListener("change", () => {
    if (tick.checked) libraryLinksSelection.set(bookmark.id, bookmark);
    else libraryLinksSelection.delete(bookmark.id);
    syncSelectbarCount("library-links", libraryLinksSelection.size);
  });
  row.appendChild(tick);

  //: **A mark, so a list of links reads as a list of links.** The Timeline's
  //: rows carry one for the same reason: a column of rows with nothing at
  //: their left edge but a tick box is a table, and the owner's ask here was
  //: for these to look less like one. A glyph rather than a favicon, because
  //: this app fetches nothing from the internet: a favicon is a request to
  //: every site you have ever saved, which is the one thing an offline
  //: notebook must not do.
  //: **The tile says what kind of link it is** (`bookmarkKind`: video, code,
  //: PDF, email, reference, page), and a pinned link keeps the pin. Its
  //: words are on the tooltip; the row's own text says the rest.
  const kind = bookmarkKind(bookmark.url);
  const mark = document.createElement("span");
  mark.className = `bookmark-mark bookmark-mark-${kind.key}`;
  mark.setAttribute("aria-hidden", "true");
  mark.title = kind.label;
  //: The icon the person chose, else the site's own (fetched at save, web on), else the kind's glyph; a pin
  //: shows only where nothing else was chosen. The colour is the row's too (`.has-look`), a quiet tint.
  LinkShelf.fillMark(mark, bookmark, bookmark.pinned ? "ph:push-pin" : kind.icon);
  LinkShelf.withLook(row, bookmark.color);
  LinkShelf.wireRow(row, bookmark);
  row.appendChild(mark);
  row.classList.toggle("is-read", Boolean(bookmark.is_read));
  row.dataset.bookmarkId = bookmark.id;

  const main = document.createElement("div");
  main.className = "bookmark-main";
  //: **Two ranks, not four lines.** Before this the row stacked the title, the
  //: whole address, the group and the note, each its own full-width line at
  //: its own weight: measured at 1440, a row with a group stood 89.2px against
  //: 67.2px for one without, so no two rows in the list were the same height,
  //: and five type sizes met inside one of them (16px title over 12px address
  //: over two more 12px lines with an icon at 13.8px). The title is the row;
  //: the site, the group and the note are facts about it and share one line at
  //: one size, the same `.library-file-meta` the Files rows use.
  const address = bookmarkAddress(bookmark.url);
  const link = document.createElement("a");
  link.className = "bookmark-title";
  //: INBOX 310, finding 3. The backend now rejects a disallowed scheme at
  //: write time, but a bookmark saved before that existed is still sitting
  //: in the database, so the render side needs its own guard too:
  //: `safeHref()` is the same allowlist `renderInlineMarkdown` applies to
  //: a note's own links (tests/test_markdown_link_schemes.py), reused here
  //: rather than a second copy of the same list.
  link.href = safeHref(bookmark.url);
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = bookmark.title || address.host;
  link.title = bookmark.url;
  //: **Opening a link reads it.** A plain click and a middle click both go to
  //: the new tab on their own; this only notes it, in the cache and on the
  //: row at once and on the server behind them, so "Unread" is a reading list
  //: that empties as it is read rather than one you tick by hand.
  const noteRead = () => {
    if (bookmark.is_read) return;
    bookmark.is_read = true;
    row.classList.add("is-read");
    row.querySelector(".bookmark-unread-word")?.remove();
    apiJson(`/bookmarks/${bookmark.id}`, { method: "PUT", body: JSON.stringify({ is_read: true }), silent: true })
      .then(renderBookmarkGroupChips)
      .catch(() => {});
  };
  if (!bookmark.is_read) {
    //: Unread is also a weight and a dot (CSS); this is its words, for a
    //: reader that has neither.
    const word = document.createElement("span");
    word.className = "visually-hidden bookmark-unread-word";
    word.textContent = "Unread: ";
    link.prepend(word);
  }
  link.addEventListener("click", noteRead);
  link.addEventListener("auxclick", (event) => { if (event.button === 1) noteRead(); });
  main.append(
    link,
    metaLine(
      [
        //: A link saved without a title is named by its site, and then the
        //: facts line saying the site again is the row saying one thing twice:
        //: it says which page on it instead, which is the part the title is
        //: not carrying.
        bookmark.title ? address.host : address.rest,
        bookmark.group_name ? bookmark.group_name.split("/").join(" / ") : "",
        (bookmark.tags || []).map((tag) => `#${tag}`).join(" "),
        bookmark.note,
      ],
      "bookmark-meta",
    ),
  );
  //: What the page said, two lines of it: shown by the cards view, hidden in the list (CSS).
  if (bookmark.excerpt) {
    const excerpt = document.createElement("p");
    excerpt.className = "bookmark-excerpt";
    excerpt.textContent = bookmark.excerpt;
    main.append(excerpt);
  }

  const actions = document.createElement("div");
  actions.className = "row bookmark-actions";

  const togglePin = async () => {
    const setPin = async (pinned) => {
      await apiJson(`/bookmarks/${bookmark.id}`, { method: "PUT", body: JSON.stringify({ pinned }) });
      await renderBookmarks();
    };
    const next = !bookmark.pinned;
    await setPin(next);
    pushUndo(next ? "Pinned a bookmark" : "Unpinned a bookmark", () => setPin(!next), () => setPin(next));
  };

  // **An inline form, not a chain of prompts.** This was two sequential
  // `promptDialog` calls (title, then URL) and was reported as "I still
  // can't edit the link URLs" five separate times. The flow was driven
  // end-to-end in a clean browser each time it was checked and worked
  // every time - including persistence through a reload - so the fault was
  // never in the handler. But a fix nobody can reach is not a fix, and a
  // second modal that only appears *after* you commit the first one is a
  // genuinely poor way to expose a second field: if anything at all
  // interrupts between them (a stale script, an Escape, a mis-click on
  // Cancel) the URL silently never gets asked for, and it looks exactly
  // like "editing the URL is broken".
  //
  // Editing the row in place removes the whole class of problem: all three
  // fields are visible at once, nothing is sequenced, nothing depends on
  // focus returning correctly between modals, and what you are editing
  // stays on screen next to the form.
  //
  //: A named function rather than a listener on a button of its own: the four
  //: verbs this row carried are a kebab now (see below), and a menu row runs a
  //: function.
  const startEditing = () => {
    if (row.querySelector(".bookmark-edit-form")) return; // already editing
    const form = document.createElement("form");
    form.className = "bookmark-edit-form";

    const field = (labelText, value, placeholder) => {
      const wrap = document.createElement("label");
      wrap.className = "bookmark-edit-field";
      const span = document.createElement("span");
      span.className = "muted text-xs";
      span.textContent = labelText;
      const input = document.createElement("input");
      input.type = "text";
      input.value = value || "";
      input.placeholder = placeholder;
      wrap.append(span, input);
      form.appendChild(wrap);
      return input;
    };

    const titleInput = field("Title", bookmark.title, "Title");
    const urlInput = field("URL", bookmark.url, "https://example.com");
    // Blank is meaningful here and always was: it means "no group".
    const groupInput = field("Folder", bookmark.group_name, "e.g. Work/Reading");
    const tagsInput = field("Tags", (bookmark.tags || []).join(", "), "Separate with commas");
    //: The note had no way in once a link was saved: the Add form never asked
    //: for one and this form never showed it, though the row and the search
    //: both read it.
    const noteInput = field("Note", bookmark.note, "Why you saved it");

    const buttons = document.createElement("div");
    buttons.className = "row bookmark-edit-actions";
    const save = document.createElement("button");
    save.type = "submit";
    save.className = "small";
    save.textContent = "Save";
    const cancel = document.createElement("button");
    cancel.type = "button";
    // Owner: "the links edit save and cancel buttons arent consistent."
    // `icon-only` forces a square button (aspect-ratio: 1, see
    // 00-tokens-shell.css), which is right for a button whose only content
    // is a glyph and wrong here: this button's content is the word
    // "Cancel". Measured before this fix: Save 62.6x28 against Cancel
    // 56.2x56.2, a pill beside a near-square, not the "same radius, height
    // and padding, only the fill differs" pair DESIGN.md's button ramp
    // describes (filled `button` for the one action a surface is for, tonal
    // `.ghost` beside it for everything else). Plain `.ghost.small` matches
    // `.small` on both, the same pairing `.small`/`.ghost.small` already
    // uses everywhere else an edit row offers Save next to Cancel.
    cancel.className = "ghost small";
    cancel.textContent = "Cancel";
    buttons.append(save, cancel);
    form.appendChild(buttons);

    const close = () => {
      form.remove();
      main.classList.remove("hidden");
      actions.classList.remove("hidden");
    };
    cancel.addEventListener("click", close);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const url = urlInput.value.trim();
      if (!url) {
        toast("A bookmark needs a URL.", "info");
        urlInput.focus();
        return;
      }
      save.disabled = true;
      try {
        const edited = {
          title: titleInput.value.trim(),
          url,
          group_name: groupInput.value.trim(),
          tags: tagsInput.value.split(","),
          note: noteInput.value.trim(),
        };
        const wasFields = { title: bookmark.title || "", url: bookmark.url, group_name: bookmark.group_name || "", tags: bookmark.tags || [], note: bookmark.note || "" };
        await apiJson(`/bookmarks/${bookmark.id}`, { method: "PUT", body: JSON.stringify({ ...edited, fetch: true }) });
        pushBookmarksPutUndo("Edited a bookmark", [{ id: bookmark.id, before: wasFields, after: edited }]);
        renderBookmarks();
        if (url !== bookmark.url) LinkShelf.afterSave();
      } catch (error) {
        save.disabled = false;
        toast(error.message || voiceLine("failed", "save that bookmark"), true);
      }
    });

    main.classList.add("hidden");
    actions.classList.add("hidden");
    row.appendChild(form);
    urlInput.focus();
    urlInput.select();
  };

  const moveToGroup = async () => {
    const value = await promptDialog(
      "Folder (e.g. Work/Reading: blank takes it out of its folder)", bookmark.group_name
    );
    // Unlike the title prompt above, an intentionally blank group is a real,
    // useful answer ("ungroup this link"), so only an actual Cancel/Escape
    // is ignored here, not an emptied field. promptDialog resolves "" for
    // both, so there's genuinely no way to tell them apart from its return
    // value alone; this trades "can't ungroup via Escape" for "can ungroup
    // by clearing the field", the more useful of the two to get right.
    if (value === "" && bookmark.group_name === "") return;
    await apiJson(`/bookmarks/${bookmark.id}`, {
      method: "PUT",
      body: JSON.stringify({ group_name: value }),
    });
    pushBookmarksPutUndo("Moved a bookmark to another group", [{ id: bookmark.id, before: { group_name: bookmark.group_name || "" }, after: { group_name: value } }]);
    renderBookmarks();
  };

  const removeBookmark = () => deleteBookmarksWithUndo([bookmark]);

  const toggleRead = async () => {
    await apiJson(`/bookmarks/${bookmark.id}`, {
      method: "PUT",
      body: JSON.stringify({ is_read: !bookmark.is_read }),
    });
    pushBookmarksPutUndo(bookmark.is_read ? "Marked a bookmark unread" : "Marked a bookmark read", [{ id: bookmark.id, before: { is_read: Boolean(bookmark.is_read) }, after: { is_read: !bookmark.is_read } }]);
    renderBookmarks();
  };

  //: **A look at the link without leaving the list.** An offline notebook
  //: cannot render the page, so the preview is everything the notebook knows
  //: about it: the whole address (the row shows only the host), the note,
  //: the group and when it was saved, with the two things you would do next.
  const toggleDetails = () => {
    const open = row.querySelector(".bookmark-detail");
    if (open) {
      open.remove();
      row.classList.remove("is-open");
      return;
    }
    row.appendChild(LinkShelf.detailsCard(bookmark, { kind, done: renderBookmarks }));
    row.classList.add("is-open");
  };

  //: The row's own click opens the details, on the empty part of the row
  //: only: the title, the tick and the controls keep their own meaning.
  row.addEventListener("dblclick", (event) => {
    if (event.target.closest("a, button, input, .menu-wrap, form, .bookmark-detail")) return;
    toggleDetails();
  });

  //: **One control on a row, the ⋯** (the owner, 2026-09-13: "redesign the links cards/rows ... to make them look nicer
  //: and more modern??"). Four icon buttons a row was 32 in a list of eight; the pin was the last left out, and on a phone
  //: it took the title's width. The mark still shows which are pinned; the verb is in the menu, as in every other list.
  const menu = kebabMenu(
    [
      //: Eight rows is past the menu ceiling (DESIGN.md), so they are grouped:
      //: look at it, change it, remove it.
      {
        ...makeMenuItem("ph:arrow-square-out Open", "Open this link in a new tab", () => {
          noteRead();
          window.open(safeHref(bookmark.url), "_blank", "noopener,noreferrer");
        }),
        group: "look",
      },
      { ...makeMenuItem("ph:eye Details", "Show the whole address, the note and when it was saved", toggleDetails), group: "look" },
      {
        ...makeMenuItem(
          bookmark.is_read ? "ph:bookmark-simple Read later" : "ph:check-circle Mark as read",
          bookmark.is_read ? "Put this back on the reading list (Unread)" : "Take this off the reading list",
          toggleRead
        ),
        group: "look",
      },
      {
        ...makeMenuItem(bookmark.pinned ? "ph:push-pin-slash Unpin" : "ph:push-pin Pin", bookmark.pinned ? "Stop keeping this at the top" : "Keep this at the top of the list", togglePin),
        group: "look",
      },
      { ...makeMenuItem("ph:pencil-simple Edit this bookmark", "Change the title, address, folder, tags or note", startEditing), group: "change" },
      { ...makeMenuItem("ph:palette Icon and colour", "Choose an icon and a highlight colour for this bookmark", () => LinkShelf.chooseBookmarkLook(bookmark, kind)), group: "change" },
      { ...makeMenuItem("ph:folder-simple Move to folder", "Move this bookmark to a folder", moveToGroup), group: "change" },
      {
        ...makeMenuItem("ph:copy Copy address", "Copy the address to the clipboard", async () => {
          //: `copyToClipboard` flashes the button it is given, and a menu row is
          //: gone by the time it would: it says so in a toast instead, the same
          //: way every other copy in a menu does.
          if (await copyToClipboard(bookmark.url)) toast("Address copied.");
        }),
        group: "change",
      },
      { ...makeMenuItem("ph:trash Delete", "Delete this bookmark", removeBookmark), danger: true, group: "danger" },
    ],
    `Actions for ${bookmark.title || bookmark.url}`,
  );

  actions.append(menu);
  row.append(main, actions);
  return row;
}

// --- Contents (§30): a hyperlinked outline of the notebook's own
// structure: categories and tags, each with what's filed under it. The
// force-directed, spatial visualisation already lives in the Graph tab;
// this is the fast, scannable list half of the same ask. Built entirely
// from `allEntries` (already loaded for the Notes tab) rather than a new
// endpoint: the same data, grouped differently client-side. -----------

//: The Group by select's value, kept for the next visit (a per-viewer
//: convenience, so `localStorage`, and a blocked one only forgets it).
const CONTENTS_GROUP_KEY = "contents-group";
const CONTENTS_GROUPS = ["category", "tag", "topic", "date", "folder", "type"];
//: INBOX 547: By topic reads the graph's topics (`/graph/structure?topics=1`),
//: fetched only in that mode; null when the fetch failed.
let contentsTopics = null;
const CONTENTS_NO_TOPIC = "In no topic";
let contentsMode = (() => {
  try {
    const stored = prefs.get(CONTENTS_GROUP_KEY, null);
    return CONTENTS_GROUPS.includes(stored) ? stored : "category";
  } catch {
    return "category";
  }
})();
//: Which sections are folded, by their heading. Kept per grouping mode,
//: because "Uncategorised" collapsed under By category says nothing about a
//: month of the same name under By month.
const contentsCollapsed = {
  category: new Set(),
  tag: new Set(),
  topic: new Set(),
  date: new Set(),
  folder: new Set(),
  type: new Set(),
};
// A big notebook can have a group with hundreds of notes; nobody scans
// past this many in one section, and rendering them all would be the one
// part of this view that isn't cheap.
const CONTENTS_GROUP_CAP = 200;

//: **This is an index, not a set of cards.** It used to be a masonry of
//: bordered boxes, each with its own 14rem scroller, asked for directly:
//: "I think cards are overly used and used too much… i want to redesign the
//: contents subtab".
//:
//: Three things were wrong with the boxes, and they are the reasons for the
//: shape below rather than a restyle of the old one:
//:
//: 1. **A card is a claim that its contents are one object you can act on.**
//:    A category is not, it is a heading. Boxes made twenty headings look
//:    like twenty things to click.
//: 2. **Each box scrolled on its own.** A category of 25 notes showed five
//:    rows and hid twenty behind a nested scrollbar inside an already
//:    scrolling page, which is the one interaction nobody finds by accident.
//:    Sections are now open to their full height and the *page* scrolls, the
//:    way an index in a book works.
//: 3. **There was no way to find anything.** An index of 400 rows without a
//:    filter is a wall, so there is one, and groups that fold (Collapse all
//:    leaves the list of groups), plus grouping by month: half of "where is
//:    that note" is *when* you wrote it.
//: A sortable key ("2026-03") with a readable label built from it
//: (`contentsSectionLabel`), so months order by time rather than
//: alphabetically: "April" before "January" is the classic version of this bug.
function contentsMonthKey(value) {
  const when = new Date(value);
  return Number.isNaN(when.valueOf())
    ? "Undated"
    : `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, "0")}`;
}

//: A private note's tags and file name are its words too: it sits with the untagged and the folderless.
const contentsNoteTags = (entry) => (entry.is_private ? [] : entry.tags || []);
const contentsNotePath = (entry) => (entry.is_private ? "" : entry.source_path || "");

//: **What a note holds beyond its words, when it holds something** (the owner, 2026-12-22): a list with ticks says how
//: many are done, a note with a link says whose page it is, a picture is shown by `contentsNoteMark`. A plain note has
//: neither mark nor fact: the same tile on every row said nothing. A private note says only that it is locked.
function contentsNoteHolds(entry) {
  if (entry.is_private) return { glyph: "ph-lock" };
  const text = String(entry.content || "");
  const boxes = text.match(/^\s*[-*+]\s+\[[ xX]\]/gm) || [];
  if (boxes.length) return { glyph: "ph-check-square", fact: `${boxes.filter((box) => /[xX]\]$/.test(box)).length} of ${boxes.length} done` };
  const host = /https?:\/\/(?:www\.)?([^\s/?#)\]>"']+)/i.exec(text)?.[1];
  return host ? { glyph: "ph-link", fact: host } : {};
}

function contentsGroups(entries) {
  const groups = new Map();
  const addTo = (key, entry) => {
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(entry);
  };
  if (contentsMode === "tag") {
    for (const entry of entries) {
      const tags = contentsNoteTags(entry);
      if (tags.length) for (const tag of tags) addTo(tag, entry);
      else addTo("(untagged)", entry);
    }
  } else if (contentsMode === "folder") {
    //: The vault's own shape. Asked for directly: "kortex and obsidian files
    //: and md file trees … is I think the largest gap that is missing right
    //: now." An imported note carries the path it came from
    //: (`Entry.source_path`); everything written in this app has none, and
    //: those group under one heading rather than being hidden, a mode that
    //: silently drops most of the notebook reads as broken.
    for (const entry of entries) {
      const path = contentsNotePath(entry);
      const folder = path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "";
      //: **"(written here)" said nothing to the person reading it.** Reported:
      //: *"idk what (written here) is. are there even folders?? how do I make
      //: them??"*, three fair questions, and the label answered none of
      //: them. It is not a folder you can make: folders in this app are the
      //: directories of an imported Obsidian vault, and a note typed into
      //: Tessellate has no path at all. The heading now says that.
      addTo(path ? folder || CONTENTS_VAULT_ROOT : CONTENTS_NO_FOLDER, entry);
    }
  } else if (contentsMode === "topic") {
    const topicOf = contentsTopics?.topic_of || {};
    const names = contentsTopicNames();
    for (const entry of entries) addTo(names.get(topicOf[String(entry.id)]) || CONTENTS_NO_TOPIC, entry);
  } else if (contentsMode === "type") {
    //: `note_type` is the `type:` property of the note's `---` block (Meeting, Book, a type you made).
    for (const entry of entries) addTo(entry.note_type || "No type", entry);
  } else if (contentsMode === "date") {
    for (const entry of entries) {
      addTo(contentsMonthKey(entry.created_at || entry.updated_at || Date.now()), entry);
    }
  } else {
    for (const entry of entries) addTo(entry.category || "Uncategorised", entry);
  }
  return groups;
}

//: The two synthetic folder headings. Named constants because three places
//: need to agree on them, the grouper, the ordering (they sort last) and the
//: explanation shown when they are all there is.
const CONTENTS_NO_FOLDER = "Written in Tessellate (no folder)";
const CONTENTS_VAULT_ROOT = "Top level of the vault";

function contentsSectionLabel(key) {
  if (contentsMode !== "date" || key === "Undated") return key;
  const [year, month] = key.split("-");
  const when = new Date(Number(year), Number(month) - 1, 1);
  return when.toLocaleDateString(undefined, { month: "long", year: "numeric" });
}

//: Topic id to its heading. Two topics can be found under one name (two
//: subjects tagged alike), so a repeat gets its number.
function contentsTopicNames() {
  const names = new Map();
  const seen = new Set();
  for (const topic of contentsTopics?.topics || []) {
    const name = seen.has(topic.name) ? `${topic.name} (${topic.id + 1})` : topic.name;
    seen.add(topic.name);
    names.set(topic.id, name);
  }
  return names;
}

function contentsOrderedKeys(groups) {
  const keys = [...groups.keys()];
  //: Largest topic first, the server's order, and the notes in none last.
  if (contentsMode === "topic") {
    const order = [...contentsTopicNames().values(), CONTENTS_NO_TOPIC];
    return keys.sort((a, b) => order.indexOf(a) - order.indexOf(b));
  }
  //: The types by name, the notes with none last: where nothing is filed comes after where something is.
  if (contentsMode === "type") return keys.sort((a, b) => (a === "No type") - (b === "No type") || a.localeCompare(b));
  //: Newest month first: an index by time is read from now backwards.
  if (contentsMode === "date") return keys.sort((a, b) => b.localeCompare(a));
  //: Folders in path order, with the two synthetic groups last: they are
  //: where things *aren't* filed, and a tree reads better without them at
  //: the top.
  if (contentsMode === "folder") {
    //: Compared against the constants, not `startsWith("(")`. The headings
    //: used to be "(written here)" and "(vault root)", so a leading bracket
    //: was a fair proxy, renaming them for legibility would have quietly
    //: sorted them in among the real folders instead of after them, which is
    //: precisely the kind of coupling a literal-matching helper hides.
    const synthetic = (key) =>
      key === CONTENTS_NO_FOLDER || key === CONTENTS_VAULT_ROOT ? 1 : 0;
    return keys.sort(
      (a, b) => synthetic(a) - synthetic(b) || a.localeCompare(b),
    );
  }
  return keys.sort((a, b) => a.localeCompare(b));
}

function contentsNoteName(entry) {
  if (entry.is_private) return noteLabel(entry);
  const first = String(entry.content || "").split("\n").find((line) => line.trim()) || "";
  const heading = /^\s*#{1,6}\s+(.+)$/.exec(first);
  //: Two lines of a phone's row, cut at a word; the row wraps before the style sheet cuts it.
  const name = heading ? notePreviewText(heading[1]).replace(/\s+/g, " ").trim() : "";
  return clipText(name || noteLabel(entry, 200), 84);
}

//: The documents section's key in the fold sets. Not a word a person could
//: type as a category, so a category called "Documents" cannot fold it.
const CONTENTS_DOCS_KEY = "__documents__";
//: Document ids whose headings are showing, for this visit. Documents start
//: folded: an index of forty documents with every heading open is a book.
const contentsOpenDocs = new Set();

//: A heading in a document, or the document, in the editor: the Library's own
//: card does `switchTab` then `openDocument`, and a heading adds the jump the
//: editor's Outline row does (`jumpToDocLine`, zero-based). A document with
//: headings opens on its Outline tab: you came from its outline here, and the
//: editor's was a fourth click away (L400).
function contentsOpenDocument(docId, line, outline = false) {
  switchTab("documents");
  openDocument(docId).then(() => {
    if (outline) showDocSidebarSection("outline");
    if (line !== null && line !== undefined) setTimeout(() => jumpToDocLine(line), 80);
  });
}

//: **Every row of the index is a tree item** (the ARIA tree pattern, which is
//: what an outline of nested things is, and what Obsidian's file explorer and
//: VS Code's outline both are): the section heading is level 1, a note or a
//: document is level 2, a document's heading is level 3 and deeper. One
//: `role="tree"` (the markup), `role="group"` around each list of children,
//: `role="none"` on the wrappers between, `aria-expanded` on everything that
//: opens. Exactly one item is in the tab order (roving tabindex), and the keys
//: are in `contentsTreeKeys` below.
function contentsTreeItem(el, level) {
  el.setAttribute("role", "treeitem");
  el.setAttribute("aria-level", String(level));
  el.tabIndex = -1;
  return el;
}

//: **A row of the index** (INBOX 496, the redesign): the title over one muted line of facts, in one column, every title
//: on its heading's edge. What the row holds beyond words, its picture (reported: "the contents tab doesnt render
//: images") or a small glyph, closes the row, so a row with nothing to say about itself leaves no gap at its start.
function contentsRowBody(link, mark, title, facts) {
  link.classList.add("contents-row");
  const body = document.createElement("div");
  body.className = "contents-row-body";
  const text = document.createElement("span");
  text.className = "contents-label";
  text.textContent = title;
  text.title = title;
  body.appendChild(text);
  if (facts.some(Boolean)) body.appendChild(metaLine(facts, "contents-meta"));
  link.append(body);
  if (mark) link.append(mark);
}

function contentsGlyph(name) {
  const icon = document.createElement("i");
  icon.className = `ph ${name} contents-icon`;
  icon.setAttribute("aria-hidden", "true");
  return icon;
}

function contentsNoteMark(entry) {
  const { glyph } = contentsNoteHolds(entry);
  const shot = entry.is_private ? null : noteAnyImage(entry);
  if (!shot) return glyph ? contentsGlyph(glyph) : null;
  const thumb = document.createElement("img");
  thumb.className = "contents-thumb";
  thumb.src = mediaSrc(shot.url);
  thumb.alt = "";
  thumb.loading = "lazy";
  thumb.decoding = "async";
  //: A picture that will not load leaves its glyph (the missing-media placeholder is a 170px box).
  thumb.addEventListener("error", () => thumb.replaceWith(contentsGlyph("ph-image-broken")));
  return thumb;
}

//: Made once, not per row (DESIGN.md, "A long list").
const CONTENTS_DAY = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });

//: The facts a row says, leaving out the one its group already says: under a
//: category the row does not repeat it, under a month it gives the day.
function contentsNoteFacts(entry) {
  const when = entry.updated_at || entry.created_at;
  const named = contentsNoteTags(entry);
  const tags = named.slice(0, 3).map((tag) => `#${tag}`).join(" ");
  const more = named.length > 3 ? ` +${named.length - 3}` : "";
  if (contentsMode === "category") return [when ? relativeTime(when) : "", tags + more];
  if (contentsMode === "date") {
    const day = new Date(entry.created_at || entry.updated_at);
    return [entry.category || "Uncategorised", Number.isNaN(day.valueOf()) ? "" : CONTENTS_DAY.format(day)];
  }
  return [entry.category || "Uncategorised", when ? relativeTime(when) : ""];
}

function contentsNoteRow(entry) {
  const li = document.createElement("li");
  li.setAttribute("role", "none");
  //: **No tick here.** Asked for directly: "the contents page shouldnt have
  //: radio buttons, it is purely a table of contents": a way to find your
  //: place, not a management screen.
  const link = contentsTreeItem(document.createElement("a"), 2);
  link.href = "#";
  //: In folder mode a row is a *file*, named the way the vault names it
  //: (the name its `[[wiki links]]` use). Otherwise a note with a heading is
  //: named by it, one without by its opening words.
  const fileName = contentsMode === "folder" ? contentsNotePath(entry).split("/").pop() : "";
  contentsRowBody(link, contentsNoteMark(entry), fileName || contentsNoteName(entry), [...contentsNoteFacts(entry), contentsNoteHolds(entry).fact]);
  link.addEventListener("click", (e) => {
    e.preventDefault();
    flashEntry(entry.id);
  });
  li.appendChild(link);
  return li;
}

//: A document, with its headings under it when it has any. `heads` is the
//: ones to list (all of them, or only those a filter matched), `shallowest`
//: the document's own top heading level so a document that starts at `##`
//: is not indented a level for nothing.
function contentsDocRow(doc, heads, shallowest, forceOpen) {
  const li = document.createElement("li");
  li.className = "contents-doc";
  li.setAttribute("role", "none");
  const link = contentsTreeItem(document.createElement("a"), 2);
  link.href = "#";
  //: Among a month's notes it says it is a document; under Documents every row is one.
  const among = contentsMode === "date";
  const facts = [
    among ? "Document" : "",
    heads.length ? nounCount(heads.length, "section") : "",
    doc.updated_at ? relativeTime(doc.updated_at) : "",
  ];
  contentsRowBody(link, among ? contentsGlyph("ph-file-text") : null, doc.title || "Untitled", facts);
  if (heads.length) {
    const caret = document.createElement("i");
    caret.className = "ph ph-caret-down contents-caret contents-doc-caret";
    caret.setAttribute("aria-hidden", "true");
    link.prepend(caret);
  }
  li.appendChild(link);

  if (heads.length) {
    const group = document.createElement("ul");
    group.className = "contents-list contents-subtree";
    group.setAttribute("role", "group");
    for (const head of heads) {
      const item = document.createElement("li");
      item.setAttribute("role", "none");
      const depth = Math.min(Math.max(head.level - shallowest, 0), 4);
      const row = contentsTreeItem(document.createElement("a"), 3 + depth);
      row.href = "#";
      row.className = "contents-heading-row";
      row.style.setProperty("--depth", String(depth));
      const label = document.createElement("span");
      label.className = "contents-label";
      label.textContent = head.text;
      row.appendChild(label);
      row.addEventListener("click", (event) => {
        event.preventDefault();
        contentsOpenDocument(doc.id, head.line, true);
      });
      item.appendChild(row);
      group.appendChild(item);
    }
    li.appendChild(group);
    const setOpen = (open) => {
      group.hidden = !open;
      li.classList.toggle("is-open", open);
      link.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) contentsOpenDocs.add(doc.id);
      else contentsOpenDocs.delete(doc.id);
    };
    link.contentsSet = setOpen;
    setOpen(forceOpen || contentsOpenDocs.has(doc.id));
    link.addEventListener("click", (event) => {
      event.preventDefault();
      //: The caret folds; the rest of the row opens the document, so the
      //: pointer has both and the keyboard has Right and Enter.
      if (event.target.closest(".contents-doc-caret")) setOpen(group.hidden);
      else contentsOpenDocument(doc.id, null, true);
    });
  } else {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      contentsOpenDocument(doc.id, null);
    });
  }
  return li;
}

//: What a group is, before its name: a category's own colour dot (the one
//: every other surface paints), or the glyph of the grouping.
function contentsGroupMark(key) {
  if (key === CONTENTS_DOCS_KEY) return contentsGlyph("ph-files");
  if (contentsMode === "category") {
    const dot = document.createElement("span");
    dot.className = "contents-dot";
    dot.setAttribute("aria-hidden", "true");
    paintCategoryDot(dot, key);
    return dot;
  }
  return contentsGlyph(
    contentsMode === "tag" ? "ph-hash" : contentsMode === "date" ? "ph-calendar-blank" : contentsMode === "type" ? "ph-shapes" : "ph-folder"
  );
}

//: One group: a heading that folds (caret, mark, name, count), and the rows
//: under it.
function contentsBuildSection(outline, { key, label, rows, few }) {
  const folded = contentsCollapsed[contentsMode];
  const section = document.createElement("section");
  section.className = "contents-section";
  section.setAttribute("role", "none");
  section.id = `contents-sec-${encodeURIComponent(key)}`;

  //: A `<button>` heading, not an `<h3>` with a click handler: folding a
  //: section is an action, and the thing that performs it has to be
  //: reachable by keyboard and announce its state.
  const heading = contentsTreeItem(document.createElement("button"), 1);
  heading.type = "button";
  heading.className = "contents-heading";
  const caret = document.createElement("i");
  caret.className = "ph ph-caret-down contents-caret";
  caret.setAttribute("aria-hidden", "true");
  const name = document.createElement("span");
  name.className = "contents-heading-name";
  name.textContent = label;
  const count = document.createElement("span");
  count.className = "contents-count";
  count.textContent = rows.length;
  //: The words and the count name the button as drawn (a space between them,
  //: invisible in a flex row), so the name starts with the visible text.
  heading.append(caret, contentsGroupMark(key), name, " ", count);

  const list = document.createElement("ul");
  list.className = "contents-list";
  list.setAttribute("role", "group");
  const setOpen = (open) => {
    if (open) folded.delete(key);
    else folded.add(key);
    list.hidden = !open;
    heading.setAttribute("aria-expanded", open ? "true" : "false");
    section.classList.toggle("is-folded", !open);
  };
  heading.contentsSet = setOpen;
  setOpen(!folded.has(key));
  heading.addEventListener("click", () => setOpen(list.hidden));
  contentsWireTopicHeading(heading, key);
  contentsFillList(list, key, label, rows, few);
  section.append(heading, list);
  outline.appendChild(section);
}
