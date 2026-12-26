// chat-picker.js: the Attach panel under the message box: its sources (notes, documents, files, pictures, maps), its keys
// and its opening. Out of chat-attach.js (the boot gzip budget): nothing here runs before a person opens the panel. The
// board's note picker draws from the same table, so every bundle that draws those rows (pick-row.js) names this file too.

(() => {
  //: Fetched once per opening (`openNotePicker` empties it) and per source, not
  //: all up front: a notebook can hold thousands of files, and a session that
  //: only wanted a note never looks at the other lists. It used to be emptied
  //: never, so a document written after the first opening was not offered
  //: until a reload.
  const notePickerCache = { documents: null, files: null, images: null, maps: null, things: null };

  //: The five kinds with few rows each, in one list (L-general-5504): a tab apiece scrolled the strip out of the panel.
  function notePickerThings() {
    const ref = (row) => `${row.kind}:${row.id}`;
    return {
      nouns: "goals, reminders, contacts, recordings and bookmarks",
      hint: "Search goals, reminders, contacts…",
      label: (row) => row.name,
      icon: (row) => row.icon,
      meta: (row) => [notePickerFacts(thingKind(row.kind).one.replace(/^./, (c) => c.toUpperCase()), row.about)],
      search: (row) => `${row.name} ${row.about} ${thingKind(row.kind).many}`,
      isOn: (row) => attachedBoards.some((held) => held.id === ref(row)),
      add: (row) => attachBoardToChat(ref(row), row.name, row.kind),
      remove: (row) => {
        attachedBoards = attachedBoards.filter((held) => held.id !== ref(row));
        renderBoardAttachments();
      },
      full: "Maps and other things: four fit on one message.",
      empty: "No goals, reminders, contacts, recordings or bookmarks yet.",
    };
  }

  //: One row's identity, label, icon, meta line and "is it attached" test, per
  //: source. A table rather than five branches in the renderer: the renderer is
  //: the same row for every source, and five copies of it is how they drift.
  //: `meta` returns the nodes of the row's second line; `thumb` (images only)
  //: puts the picture where the others have an icon; `nouns` names the source
  //: in the loading, empty and truncation lines.
  function notePickerShape(source) {
    if (source === "documents") {
      return {
        nouns: "documents",
        label: (row) => row.title || "Untitled document",
        //: A document has no rendered page anywhere in the app, so its tile
        //: says its kind: prose, a table or code (`file_type`, op4-1005).
        icon: (row) => {
          const type = row.file_type || "md";
          if (type === "md" || type === "txt") return "ph:file-text";
          return type === "csv" ? "ph:table" : "ph:file-code";
        },
        meta: (row) => {
          const when = relativeTime(row.updated_at);
          return [notePickerFacts(when && `Edited ${when}`, row.words && row.file_type !== "mmd" ? nounCount(row.words, "word") : "")];
        },
        search: (row) => `${row.title || ""} ${row.preview || ""}`,
        isOn: (row) => attachedDocuments.some((d) => d.id === row.id),
        add: (row) => attachDocumentToChat(row.id, row.title || "Document", row.file_type === "mmd" ? "diagram" : undefined),
        remove: (row) => {
          attachedDocuments = attachedDocuments.filter((d) => d.id !== row.id);
          renderDocumentAttachments();
        },
        empty: "No documents yet.",
      };
    }
    if (source === "maps") {
      return {
        nouns: "mind maps",
        label: (row) => row.title || "Untitled map",
        icon: () => "ph:tree-structure",
        //: The map's own shape, the Library's row-sized `mapPreview` (an empty
        //: map draws the shared ghost), so two maps are told apart by layout.
        face: (row) => mapPreview(row, { size: "row" }),
        //: The count is what the row adds over its title, and the reason this
        //: list comes from `/whiteboard/boards` rather than `allEntries`.
        meta: (row) => [notePickerFacts(mapCountLabel(row), relativeTime(row.updated_at))],
        search: (row) => row.title || "",
        isOn: (row) => attachedBoards.some((b) => b.id === row.id),
        add: (row) => attachBoardToChat(row.id, row.title || "Mind map"),
        remove: (row) => {
          attachedBoards = attachedBoards.filter((b) => b.id !== row.id);
          renderBoardAttachments();
        },
        empty: "No mind maps yet.",
      };
    }
    if (source === "things") return notePickerThings();
    if (source === "files") {
      return {
        nouns: "files",
        label: (row) => pictureName(row),
        //: The file's own glyph, by its extension, from the table every other
        //: file surface reads (`attachmentIconClass`, notes-list.js).
        icon: (row) => `ph:${(attachmentIconClass(row.url || "", row.original_name || "file") || "ph-file").replace(/^ph-/, "")}`,
        //: A PDF shows its first page where the server can draw one
        //: (`has_pages`, the Library Files row's own test and URL); the row
        //: puts the glyph back if the page fails to load.
        face: (row) => (row.has_pages ? notePickerPage(row.page || `/files/${row.id}/pdf-page/0`) : null),
        meta: (row) => [notePickerFacts(
          ((row.original_name || "").includes(".") ? row.original_name.split(".").pop().toUpperCase() : (row.mime || "").split("/").pop()),
          row.size_bytes ? formatFileSize(row.size_bytes) : "",
          notePickerUsedIn(row),
        )],
        search: (row) => `${pictureName(row)} ${row.original_name || ""} ${row.caption || ""}`,
        isOn: (row) => attachedFiles.some((f) => f.id === row.id),
        add: (row) => attachLibraryFile(row.id, row.original_name || "File"),
        remove: (row) => {
          attachedFiles = attachedFiles.filter((f) => f.id !== row.id);
          renderFileAttachments();
        },
        empty: "No files yet.",
        upload: true,
      };
    }
    if (source === "images") {
      const name = (row) => pictureName(row);
      return {
        nouns: "images",
        grid: true,
        label: name,
        //: The picture itself, token-gated through `mediaSrc` (an `<img src>`
        //: cannot send the auth header). An Attachment's url is `/files/{id}`.
        thumb: (row) => mediaSrc(row.url || `/media/${row.filename}`),
        //: A caption is a sentence about the picture, which a camera's filename
        //: is not; failing one, where it is used; failing both, the name.
        meta: (row) => [row.caption || notePickerUsedIn(row) || name(row)],
        search: (row) => `${name(row)} ${row.original_name || ""} ${row.caption || ""} ${notePickerUsedIn(row)}`,
        isOn: (row) =>
          row.store === "file"
            ? attachedFiles.some((f) => f.id === row.id)
            : attachedImages.some((i) => i.id === row.id),
        //: A library picture is attached by id, with no staging and no object
        //: URL: the bytes are already on the server.
        add: (row) => {
          if (row.store === "file") return attachLibraryFile(row.id, name(row));
          if (attachedImages.length >= attachImageFiles.most) return false;
          attachedImages.push({ id: row.id, url: row.url || `/media/${row.filename}`, name: name(row) });
          renderImageAttachments();
          return true;
        },
        remove: (row) => {
          if (row.store === "file") {
            attachedFiles = attachedFiles.filter((f) => f.id !== row.id);
            renderFileAttachments();
            return;
          }
          attachedImages = attachedImages.filter((i) => i.id !== row.id);
          renderImageAttachments();
        },
        empty: "No images yet.",
        upload: true,
      };
    }
    return {
      nouns: "notes",
      //: Its name alone: the first 70 characters ran the title into the body ("Portugal trip, overview Ten days in May").
      label: (entry) => noteNamePlain(entry.content, 70) || "(empty note)",
      icon: () => "ph:note",
      //: The category is a dot in its own colour and quiet text (the Library
      //: card's shape, INBOX 467), never a filled badge; `paintCategoryDot` is
      //: the one place a category's colour is read.
      meta: (entry) => {
        const cat = document.createElement("span");
        cat.className = "note-picker-category";
        cat.textContent = entry.category || "Unfiled";
        paintCategoryDot(cat, entry.category);
        const when = relativeTime(entry.updated_at || entry.created_at);
        return when ? [cat, ` · ${when}`] : [cat];
      },
      search: (entry) => (entry.is_private ? "Private note" : `${entry.content} ${(entry.tags || []).join(" ")} ${entry.category}`),
      isOn: (entry) => attachedNoteIds.includes(entry.id),
      add: (entry) => {
        if (!attachedNoteIds.includes(entry.id)) attachedNoteIds.push(entry.id);
        renderAttachments();
      },
      remove: (entry) => {
        attachedNoteIds = attachedNoteIds.filter((id) => id !== entry.id);
        renderAttachments();
      },
      empty: "No notes yet.",
    };
  }

  function notePickerPage(url) {
    const img = document.createElement("img");
    img.alt = "";
    img.loading = "lazy";
    img.src = mediaSrc(url);
    return img;
  }

  //: The list is one tab stop: the row at `index` takes it, the rest are -1.
  function notePickerRoving(list, index) {
    const boxes = [...list.querySelectorAll(".note-picker-box")];
    boxes.forEach((box, i) => {
      box.tabIndex = i === index ? 0 : -1;
    });
    return boxes;
  }

  //: How many cells one row of the image grid holds, read from the layout
  //: rather than assumed, since the column count follows the panel's width.
  function notePickerColumns(list) {
    if (!list.classList.contains("is-grid")) return 1;
    const cells = [...list.querySelectorAll(".note-picker-cell")];
    if (!cells.length) return 1;
    const top = cells[0].getBoundingClientRect().top;
    const n = cells.filter((cell) => Math.abs(cell.getBoundingClientRect().top - top) < 2).length;
    return Math.max(1, n);
  }

  //: **The keys** (INBOX 485): ↑ ↓ walk the rows (← → as well in the image
  //: grid, and between the source tabs), Space or Enter ticks the row, Enter in the search field is Done,
  //: Escape closes, Home and End jump, and a letter typed on a row goes to the
  //: search field. ↓ from the field enters the list; ↑ from its first row
  //: returns.
  function notePickerKeydown(event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const list = $("note-picker-list");
    const search = $("note-picker-search");
    const target = event.target;
    const tab = target.closest?.("#note-picker-sources [data-picker-source]");
    if (tab && (event.key === "ArrowLeft" || event.key === "ArrowRight")) {
      const tabs = [...document.querySelectorAll("#note-picker-sources [data-picker-source]")];
      const step = event.key === "ArrowRight" ? 1 : -1;
      const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
      event.preventDefault();
      setNotePickerSource(next.dataset.pickerSource, { focus: "tab" });
      return;
    }
    const boxes = [...list.querySelectorAll(".note-picker-box")];
    const at = boxes.indexOf(target);
    if (target === search) {
      if (event.key === "ArrowDown" && boxes.length) {
        event.preventDefault();
        notePickerRoving(list, 0);
        boxes[0].focus();
      } else if (event.key === "Enter") {
        event.preventDefault();
        $("note-picker-done").click();
      }
      return;
    }
    if (at < 0) return;
    const cols = notePickerColumns(list);
    const grid = cols > 1 || list.classList.contains("is-grid");
    let to = null;
    if (event.key === "ArrowDown") to = Math.min(boxes.length - 1, at + cols);
    else if (event.key === "ArrowUp") to = at - cols;
    else if (grid && event.key === "ArrowRight") to = Math.min(boxes.length - 1, at + 1);
    else if (grid && event.key === "ArrowLeft") to = Math.max(0, at - 1);
    else if (event.key === "Home") to = 0;
    else if (event.key === "End") to = boxes.length - 1;
    else if (event.key === "Enter") {
      //: C09: ticks the row; Done is Enter in the search field.
      event.preventDefault();
      target.click();
      return;
    } else if (event.key.length === 1 && event.key !== " ") {
      search.focus();
      return;
    }
    if (to === null) return;
    event.preventDefault();
    if (to < 0) {
      search.focus();
      return;
    }
    notePickerRoving(list, to);
    boxes[to].focus();
    boxes[to].closest("li")?.scrollIntoView({ block: "nearest" });
  }

  //: Switching source: the tab, the field's hint, and the list. The search is
  //: cleared, since "cover" typed against notes means nothing against a list of
  //: filenames, and a picker that opens on Files with a stale query and no rows
  //: reads as an empty library.
  function setNotePickerSource(source, { focus = "search" } = {}) {
    notePickerSource = source;
    for (const button of document.querySelectorAll("#note-picker-sources [data-picker-source]")) {
      const on = button.dataset.pickerSource === source;
      button.classList.toggle("active", on);
      button.setAttribute("aria-selected", on);
      button.tabIndex = on ? 0 : -1;
      if (on && focus === "tab") button.focus();
    }
    const search = $("note-picker-search");
    search.value = "";
    const shape = notePickerShape(source);
    search.placeholder = shape.hint || `Search your ${shape.nouns}`;
    renderNotePickerList();
    if (focus === "search") search.focus();
  }

  // **On a phone the panel is a sheet**, the same fix `openChatDockMore`
  // already uses for the same shape of problem. Measured (INBOX 431, the
  // chat attach redesign): the popover hangs above the composer with
  // `bottom: calc(100% + 0.5rem)`, and at 390 the composer wraps into several
  // rows, tall enough that the popover's own top half lands above where
  // `#tab-chat` (the scrolling ancestor) actually paints -- present in the
  // DOM, `getBoundingClientRect()` reporting a real box, and invisible on
  // screen the whole time, with the chat's own empty state showing through
  // where it should have been.
  function openNotePicker() {
    const panel = $("note-picker-panel");
    for (const key of Object.keys(notePickerCache)) notePickerCache[key] = null;
    panel.classList.remove("hidden");
    $("attach-note").setAttribute("aria-expanded", "true");
    renderNotePickerList();
    if (window.matchMedia(PHONE_STATUS).matches) {
      const home = { parent: panel.parentElement, next: panel.nextSibling };
      //: The sheet's own head already carries a title and a Close; this
      //: panel's `.dialog-head` (built for the floating popover) would only
      //: duplicate both.
      const head = panel.querySelector(".dialog-head");
      head?.classList.add("hidden");
      notePickerSheetClose = openSheet({
        label: "Attach",
        name: "attach",
        returnFocus: $("attach-note"),
        build: (card) => {
          card.classList.add("attach-card");
          card.appendChild(panel);
        },
        onClose: () => {
          notePickerSheetClose = null;
          head?.classList.remove("hidden");
          home.parent.insertBefore(panel, home.next);
          panel.classList.add("hidden");
          $("attach-note").setAttribute("aria-expanded", "false");
        },
      });
      $("note-picker-search").focus();
      return;
    }
    //: The floating popover hides the messages' action rows behind it (a class
    //: the sheet's CSS reads; not a `:has()` on the tab, AI9).
    $("tab-chat").classList.add("note-picker-open");
    $("note-picker-search").focus();
  }

  //: The three below (an obj drop, drag-edge.js, and the Documents page call them too) stage a Library file, a map or thing, and a document on the message being written; their lists and
  //: how each is drawn stay in chat-attach.js, which the composer draws from.
  function attachLibraryFile(id, name) {
    if (attachedFiles.some((f) => f.id === id)) return true;
    if (attachedFiles.length >= MAX_CHAT_FILES) return false;
    attachedFiles.push({ id, name: name || "File" });
    renderFileAttachments();
    announce(`Attached “${name || "file"}”. ${nounCount(attachedFiles.length, "file")} attached.`);
    return true;
  }

  function attachBoardToChat(id, name, kind = "map") {
    if (!id) return false;
    if (attachedBoards.some((b) => b.id === id)) {
      renderBoardAttachments();
      return true;
    }
    if (attachedBoards.length >= 4) return false;
    attachedBoards.push({ id, kind, name: name || (kind === "map" ? "Mind map" : thingKind(kind).one) });
    renderBoardAttachments();
    announce(`Attached “${name || thingKind(kind).one}”.`);
    return true;
  }

  //: **Stage one document on the message being written.**
  //:
  //: The composer has staged documents as removable chips since files could be
  //: dropped into chat, but the only way in was that import path, so every
  //: *other* surface that wanted to ask the AI about a document had to paste its
  //: text into the box instead. Reported about the Documents tab's own button:
  //: "the 'check with ai' button in the documents should attach a link to the
  //: document or an excerpt from the document to read but in a little attached
  //: badge that can be removed so the document text isnt just pasted below."
  //:
  //: Returns false rather than throwing when it cannot: no id (an unsaved
  //: document), or the four-attachment ceiling already reached. The caller
  //: decides what to do about it, `docAiReview` falls back to pasting, because
  //: silently asking a question about nothing is the worse failure.
  function attachDocumentToChat(id, name, kind) {
    if (!id) return false;
    if (attachedDocuments.some((d) => d.id === id)) {
      renderDocumentAttachments();
      return true; // already staged: the badge the caller wanted is on screen
    }
    if (attachedDocuments.length >= MAX_CHAT_DOCUMENTS) return false;
    attachedDocuments.push({ id, name: name || "Document", kind });
    renderDocumentAttachments();
    announce(`Attached “${name || "document"}”. ${nounCount(attachedDocuments.length, "document")} attached.`);
    return true;
  }

  //: The picker's parts hang on its opener, so the page's shared names stay few.
  Object.assign(openNotePicker, { cache: notePickerCache, shape: notePickerShape, roving: notePickerRoving });
  Object.assign(window, { attachLibraryFile, attachBoardToChat, attachDocumentToChat, notePickerKeydown, setNotePickerSource, openNotePicker });
})();
