// library-pick.js: the Library item picker dialog (bookmark, board, note or document) and the uploaded-picture picker (`pickMediaDialog`, 2026-10-29, audit 1029 rows 44 to 56 paid for in the same gzip budget), moved out of selection.js on 2026-10-12 for the boot gzip budget. Every caller awaits it: `lazy-entries.js` stands in until this loads. Its source table and remembered-tab helper stay in selection.js.

(() => {
  //: **Choose any one thing the library holds**, a note, a document, a file or
  //: a saved link, as `{kind, id, label, row}`. Not `pickEntryDialog` (notes
  //: only), `pickMediaDialog` (an upload) or the chat's Attach picker (a
  //: multi-select bound to the composer). `kind` is the *server's* vocabulary
  //: (`MAP_REFERENCE_KINDS` in routes_whiteboard.py), so a map's reference node
  //: posts it as is and the server resolves the label (MINDMAP_PLAN.md §9.2).
  //: **`optIn` keeps a source out of the default set**: a board is a fine thing
  //: to point at from a note (INBOX 309), but not from a map's reference node,
  //: so only a caller that names it in `sources` is shown it.
  //: `icon` is per row where the row says more than its source does: a file by
  //: its type (`attachmentIconClass`, the file surfaces' own table), a link by
  //: what it points at (`bookmarkKind`), a board by whether it is a map; then
  //: `empty` is the source's own glyph for its empty state. `hint` is that
  //: state's sentence: where this kind of thing comes from.
  const LIBRARY_PICK_SOURCES = [
    { kind: "note", label: "Notes", icon: thingIcon("note"), placeholder: "Search your notes…", hint: NOTE_PICK_HINT },
    {
      kind: "document", label: "Documents", icon: thingIcon("document"), path: "/documents",
      placeholder: "Search your documents…", hint: "Documents you write in the Library show up here.",
    },
    {
      kind: "file", label: "Files", placeholder: "Search your files…",
      icon: (row) => `ph:${(attachmentIconClass("", row?.original_name || row?.filename || "file") || "ph-file").slice(3)}`,
      empty: thingIcon("file"), hint: "Files you upload or attach to notes show up here.",
    },
    {
      kind: "link", label: "Bookmarks", path: "/bookmarks", placeholder: "Search your bookmarks…",
      icon: (row) => bookmarkKind(row?.url).icon,
      empty: thingIcon("link"), hint: "Links you save in the Library show up here.",
    },
    {
      kind: "board",
      label: "Boards & maps",
      //: Per row: a whiteboard and a mind map sit in one list, and a list of
      //: bare titles gave no way to tell them apart.
      icon: (row) => (thingIcon(row?.type === "board" ? "board" : "map")),
      empty: thingIcon("map"),
      hint: "Boards and maps you make show up here.",
      path: "/whiteboard/boards",
      placeholder: "Search your boards and maps…",
      //: The unnamed scratch board (`id: null`) is where things land when nobody
      //: chose a board, not somewhere to point at (`renderAttachToBoard`).
      keep: (row) => row && row.id != null,
      optIn: true,
    },
  ];

  //: One row's label per source, in one table (`notePickerShape`'s reason).
  //: Long enough that the row's own width clips it (an ellipsis in CSS):
  //: clipped at 70 characters, a title stopped short with half the row empty.
  function libraryPickLabel(kind, row) {
    if (kind === "note") return noteLabel(row, 200);
    if (kind === "board") return row.title || (row.type === "board" ? "Untitled board" : "Untitled map");
    if (kind === "document") return row.title || "Untitled document";
    if (kind === "file") return pictureName(row);
    if (kind === "meeting") return noteNamePlain(row.content, 200);
    if (kind === "contact") return row.name;
    return row.title || row.text || row.url || "Link";
  }

  //: The source the person last chose, so the map's picker opens where they
  //: were (INBOX 572). A per-viewer convenience: storage that is blocked or
  //: empty just opens on the first source.
  const PICK_SOURCE_KEY = "libraryPickSource";
  function pickerRememberedSource(available) {
    try {
      const kind = prefs.get(PICK_SOURCE_KEY, null);
      return available.find((source) => source.kind === kind) || null;
    } catch {
      return null;
    }
  }

  //: And its second line: what tells two rows with one name apart.
  function libraryPickAbout(kind, row) {
    const own = LIBRARY_PICK_SOURCES.find((source) => source.kind === kind)?.about;
    if (own) return own(row);
    const when = relativeTime(row.updated_at || row.created_at);
    if (kind === "note") return pickerNoteAbout(row);
    if (kind === "document") return notePickerFacts(when && `Edited ${when}`, row.words ? nounCount(row.words, "word") : "");
    if (kind === "file") return notePickerFacts(row.size_bytes ? formatFileSize(row.size_bytes) : "", notePickerUsedIn(row) || when);
    if (kind === "board") return notePickerFacts(row.type === "board" ? "Whiteboard" : "Mind map", when);
    let host = "";
    try {
      host = new URL(row.url).hostname.replace(/^www\./, "");
    } catch {
      host = row.url || "";
    }
    return notePickerFacts(host, row.group || "");
  }

  //: **Every kind in one list** (L-general-3324), the first tab of a picker that offers them all (`all`): the rows of the
  //: other tabs together, a name that starts with the words first, then the newest. A row says its kind beside its icon.
  const EVERYTHING = {
    kind: "all", label: "All", icon: thingIcon("note"),
    placeholder: "Search everything you keep…", hint: "Notes, documents and everything else you keep show up here.",
  };
  //: A saved search and a type of note are names for a live block, and a meeting is in Notes already.
  const NOT_THINGS = ["view", "type", "meeting"];

  //: What each tab holds, fetched once per dialog and per source, not per keystroke. A failed read is not remembered as an
  //: empty source: the next visit to the tab asks again.
  //: `exclude`: ids to leave out, a Set, or `{ has(id, kind) }` where one kind only is meant (a note and a document share numbers).
  function pickReader(available, { exclude }) {
    const cache = {};
    //: Notes are never cached: `allEntries` is kept current by every save.
    //: Drafts, deleted, private notes and boards are left out (a board is
    //: usually the very thing this picker was opened from).
    const notes = () =>
      (typeof allEntries !== "undefined" ? allEntries : []).filter(
        (entry) => !entry.is_draft && !entry.is_deleted && !entry.is_board && !entry.is_private && !exclude?.has(entry.id, "note")
      );
    const fetchRows = async (kind) => {
      if (kind === "note") return notes();
      if (cache[kind]) return cache[kind];
      const source = available.find((s) => s.kind === kind);
      //: The gallery is paged (tests/test_gallery_paging.py); the rest answer once.
      //: Files are both tables (`fileRows`).
      const read = source.kind === "file"
        ? pickLibraryItemDialog.fileRows({ silent: true })
        : source.read ? source.read() : apiJson(source.path, { silent: true });
      const rows = await read.catch(() => null);
      if (!rows) return [];
      const list = Array.isArray(rows) ? rows : rows.documents || [];
      const kept = source.keep ? list.filter(source.keep) : list;
      cache[kind] = exclude ? kept.filter((row) => !exclude.has(row.id, kind)) : kept;
      return cache[kind];
    };
    const has = (kind) => kind === "note" || !!cache[kind];
    const own = available.filter((source) => source !== EVERYTHING);
    const matching = (source, term) => {
      const needle = term.toLowerCase();
      if (source === EVERYTHING) return own.filter((one) => has(one.kind)).flatMap((one) => matching(one, term));
      return (source.kind === "note" ? notes() : cache[source.kind] || [])
        .map((row) => ({ source, row, label: libraryPickLabel(source.kind, row) }))
        .filter(({ label }) => !term || label.toLowerCase().includes(needle));
    };
    const when = ({ row }) => String(row.updated_at || row.created_at || "");
    return {
      fetchRows, matching,
      ready: (source) => (source === EVERYTHING ? own.every((one) => has(one.kind)) : has(source.kind)),
      //: The first of them, as a tab shows them: a source's own order, or the one order of All.
      first(source, term) {
        const found = matching(source, term);
        if (source !== EVERYTHING) return found.slice(0, 40);
        const starts = (one) => (term && one.label.toLowerCase().startsWith(term.toLowerCase()) ? 0 : 1);
        return found.sort((a, b) => starts(a) - starts(b) || when(b).localeCompare(when(a))).slice(0, 40);
      },
    };
  }

  //: One row of the list. The row itself travels with the choice, so a caller that needs a fact the row carries (whether a
  //: board is a map) has it without a second fetch. Its label is the short one a toast can carry.
  function pickItem({ source, row, label }, mixed) {
    const about = libraryPickAbout(source.kind, row);
    const kind = mixed && source.kind !== "board" ? thingKind(source.kind).one : "";
    return {
      icon: typeof source.icon === "function" ? source.icon(row) : source.icon,
      label,
      about: kind ? notePickerFacts(kind[0].toUpperCase() + kind.slice(1), about) : about,
      value: { kind: row.store === "media" ? "upload" : source.kind, id: row.mediaId ?? row.id, label: clipText(label, 70), row },
    };
  }

  //: The shown source is read first; the others after it, one at a time, so each tab carries its count (what matches the
  //: words typed, or everything) and opens at once. A slow fetch that lands after the tab changed paints nothing.
  //: `all` offers every kind the app keeps, under one tab that holds them together. `typed(words)` is a row (or a few) for the words
  //: as they stand (an address to link, a source to cite), first in every tab; `query` is what the field starts with.
  function pickLibraryItemDialog(message, { sources = null, exclude = null, all = false, typed = null, query = "" } = {}) {
    const named = LIBRARY_PICK_SOURCES.filter((source) =>
      all ? !NOT_THINGS.includes(source.kind) : sources ? sources.includes(source.kind) : !source.optIn
    );
    const available = all ? [EVERYTHING, ...named] : named;
    return new Promise((resolve) => {
      let active = (!all && available.length > 1 && pickerRememberedSource(available)) || available[0];
      const shell = pickerDialog({ title: message, placeholder: active.placeholder, searchLabel: message });
      const box = pickerListbox(shell, active.label);
      const reader = pickReader(available, { exclude });
      const seg = document.createElement("div");
      //: A tab strip, never a pill, in a popup (INBOX 715, DESIGN.md "A popup
      //: that chooses a kind"); each tab carries its count.
      seg.className = "tabs-line popup-kinds picker-kinds";
      //: More tabs than fit: the scrolling row's fades and arrows (DESIGN.md, INBOX 1578).
      seg.classList.add("edge-fade", "scroll-row");
      seg.setAttribute("role", "tablist");
      seg.setAttribute("aria-label", "What to point at");

      //: Each tab's count, for the sources already read; blank until then, so a
      //: number is never a guess.
      const counts = () => {
        const term = shell.search.value.trim();
        for (const tab of seg.children) {
          const source = available.find((one) => one.kind === tab.dataset.pickKind);
          //: No "All 0" over the rows `typed` gives.
          const nought = typed && source === EVERYTHING ? "" : 0;
          tab.querySelector(".seg-count").textContent = reader.ready(source) ? String(reader.matching(source, term).length || nought) : "";
        }
      };

      let token = 0;
      const paint = async () => {
        const mine = (token += 1);
        const source = active;
        const term = shell.search.value.trim();
        if (!reader.ready(source) && source !== EVERYTHING) {
          box.loading(`Loading your ${source.label.toLowerCase()}…`);
          await reader.fetchRows(source.kind);
        }
        counts();
        if (mine !== token || active !== source) return;
        const items = reader.first(source, term).map((found) => pickItem(found, source === EVERYTHING));
        items.unshift(...[typed?.(term) || []].flat());
        if (!items.length && !reader.ready(source)) return box.loading("Loading what you keep…");
        const empty = typeof source.icon === "function" ? source.empty : source.icon;
        box.fill(items, term, pickerEmpty(source === EVERYTHING ? "things" : source.label.toLowerCase(), term, empty, source.hint));
      };

      //: The tabs: one Tab stop, the arrows (and Home and End) walk them, the
      //: Attach picker's keys; a tab the person chose is remembered.
      const choose = (source, focus) => {
        active = source;
        for (const tab of seg.children) {
          const on = tab.dataset.pickKind === source.kind;
          tab.classList.toggle("active", on);
          tab.setAttribute("aria-selected", String(on));
          tab.tabIndex = on ? 0 : -1;
          if (on && focus) tab.focus();
        }
        shell.search.placeholder = source.placeholder;
        shell.list.setAttribute("aria-label", source.label);
        paint();
      };
      const pick = (source, focus) => {
        choose(source, focus);
        try {
          prefs.set(PICK_SOURCE_KEY, source.kind);
        } catch {
          // A blocked store only means the next open starts on the first tab.
        }
      };
      for (const source of available) {
        const tab = document.createElement("button");
        tab.type = "button";
        tab.setAttribute("role", "tab");
        tab.setAttribute("aria-controls", shell.list.id);
        tab.dataset.pickKind = source.kind;
        const name = document.createElement("span");
        name.textContent = source.label;
        const count = document.createElement("span");
        count.className = "seg-count";
        tab.append(name, count);
        tab.addEventListener("click", () => {
          pick(source);
          shell.search.focus();
        });
        seg.appendChild(tab);
      }
      seg.addEventListener("keydown", (event) => {
        const at = available.indexOf(active);
        const last = available.length - 1;
        const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: last }[event.key];
        if (to === undefined) return;
        event.preventDefault();
        pick(available[(to + available.length) % available.length], true);
      });
      shell.search.addEventListener("input", paint);
      shell.search.value = query;
      choose(active);
      shell.open(resolve, { seg: available.length > 1 ? seg : null });
      edgeFadeWire(seg);
      if (query) shell.search.select();
      //: The other sources, read after the dialog is up and one at a time, so the first paint never waits on them; what
      //: each one brings joins All as it lands.
      if (available.length > 1) {
        (async () => {
          for (const source of named) {
            if (reader.ready(source)) continue;
            await reader.fetchRows(source.kind);
            if (!shell.card.isConnected) return;
            if (active === EVERYTHING) await paint();
            else counts();
          }
        })();
      }
    });
  }

  //: Pick something already uploaded rather than uploading it again ("attach
  //: images that are already in the image library... to new notes in the
  //: capture subtab"). `/media` has no mime field, so each tile is tried as an
  //: `<img>` and drops itself on error, the gallery's own approach.
  function pickMediaDialog() {
    return new Promise((resolve) => {
      const grid = document.createElement("div");
      grid.className = "media-pick-grid";
      const shell = pickerDialog({
        title: "Choose from your library",
        about: "An image already in your library, attached without uploading it again.",
        placeholder: "Search by file name…",
        searchLabel: "Search your uploaded images",
        list: grid,
      });
      let uploads = [];
      //: The grid's states on the empty state recipe, as the lists' are
      //: (`pickerListState`): an icon and a title over the sentence when
      //: there is nothing to show, the sentence alone while loading.
      const say = (text, { icon = "", title = "" } = {}) => {
        const state = document.createElement("div");
        state.className = "empty-state entry-pick-empty";
        if (icon) {
          const glyph = document.createElement("i");
          glyph.className = `${richPickerIconClass(icon)} empty-icon`;
          glyph.setAttribute("aria-hidden", "true");
          state.appendChild(glyph);
        }
        if (title) {
          const heading = document.createElement("p");
          heading.className = "empty-title";
          heading.textContent = title;
          state.appendChild(heading);
        }
        const line = document.createElement("p");
        line.textContent = text;
        state.appendChild(line);
        grid.replaceChildren(state);
      };
      const paint = () => {
        const term = shell.search.value.trim().toLowerCase();
        const matches = uploads.filter((u) => !term || `${pictureName(u)} ${u.original_name}`.toLowerCase().includes(term)).slice(0, 60);
        if (!matches.length) {
          return uploads.length
            ? say("Try fewer or different words.", { icon: "ph:magnifying-glass", title: "No pictures match that" })
            : say("Attach a new file to start your library.", { icon: "ph:image", title: "No pictures yet" });
        }
        grid.replaceChildren();
        for (const upload of matches) {
          const tile = document.createElement("button");
          tile.type = "button";
          tile.className = "media-pick-tile";
          tile.title = pictureName(upload);
          const img = document.createElement("img");
          img.src = mediaSrc(upload.url);
          img.alt = "";
          img.loading = "lazy";
          img.addEventListener("error", () => tile.remove());
          const name = document.createElement("span");
          name.textContent = pictureName(upload);
          tile.append(img, name);
          tile.addEventListener("click", () => shell.close(upload));
          grid.appendChild(tile);
        }
      };
      shell.search.addEventListener("input", paint);
      say("Loading your library…");
      shell.open(resolve);
      apiPagedList("/media", 200, { silent: true })
        .then((list) => {
          uploads = list || [];
          paint();
        })
        .catch(() => say("Couldn't load your library."));
    });
  }

  //: **Every file the Library holds, for every picker** (INBOX 1687): a note's attachments
  //: (`store: "file"`) and the Library's uploads (`store: "media"`), pictures left out. The two
  //: tables number rows apart, so an upload's row id is `m<id>`: never equal to a note attachment's, in every staged list and tick. An upload only a locked
  //: private note holds is left out, as `GET /media` blanks its readings. Null when both reads fail.
  pickLibraryItemDialog.fileRows = async (opts, withUploads = true) => {
    const [notes, uploads] = await Promise.all([
      apiPagedList("/files/gallery", 200, opts).catch(() => null),
      withUploads ? apiPagedList("/media", 200, opts).catch(() => null) : [],
    ]);
    if (notes == null && uploads == null) return null;
    return [
      ...(notes || []).filter((row) => !(row.mime || "").startsWith("image/")).map((row) => ({ ...row, store: "file" })),
      ...(uploads || [])
        .filter((row) => !isPictureName(row.original_name || row.url) && !(row.usage_incomplete && !(row.used_by || []).length))
        .map((row) => ({ ...row, mediaId: row.id, id: `m${row.id}`, store: "media", page: `/media/pdf-page/${encodeURIComponent((row.url || "").split("/").pop())}/0` })),
    ];
  };

  //: A one-off "choose a note" dialog (the selection's "Add to a note…", a
  //: board's "Add to which note?"). Drafts are left out: adding to a half-typed
  //: capture is not what "an existing note" means.
  function pickEntryDialog(message, leaveOut) {
    return new Promise((resolve) => {
      const shell = pickerDialog({ title: message, placeholder: "Search your notes…", searchLabel: "Search your notes" });
      const box = pickerListbox(shell, "Your notes");
      const paint = () => {
        const term = shell.search.value.trim();
        const needle = term.toLowerCase();
        //: A row holds a note's first 300 characters; the server's literal match reads the whole text (INBOX 1525 review).
        const served = needle ? noteEngine.literal(noteEngine.pick, needle, paint) : null;
        const items = allEntries
          .filter((e) => !e.is_draft && !e.is_deleted && !leaveOut?.has(e.id))
          .filter((e) => !needle || (!e.is_private && (e.content || "").toLowerCase().includes(needle)) || served?.has(e.id))
          .slice(0, 40)
          .map((entry) => ({
            icon: "ph:note",
            label: entry.is_private ? "Private note" : entry.title || clipText(notePreviewText(entry.content), 200),
            about: pickerNoteAbout(entry), category: entry.category,
            value: entry,
          }));
        box.fill(items, term, pickerEmpty("notes", term, "ph:note", NOTE_PICK_HINT));
      };
      shell.search.addEventListener("input", paint);
      paint();
      //: The list holds previews (INBOX 1525); what is chosen is read whole before any caller writes it back.
      shell.open((row) => resolve(row ? fullEntry(row.id).catch(() => null) : row));
    });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { LIBRARY_PICK_SOURCES, pickEntryDialog, pickLibraryItemDialog, pickMediaDialog });
})();
