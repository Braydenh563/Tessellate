// pick-row.js: one row of the Attach picker, its picture frame and its
// count line. Moved out of chat-attach.js on 2026-10-05 (the boot-script gzip
// budget): only the Attach panel's list (attach-to.js) and the whiteboard's
// own pickers draw them, so `LAZY_MODULES.attachTo` and the `library` bundle
// both name this file ahead of their callers; `ensureModule` fetches it once.
// Then the note picker's button beside a property's field, for the `inbox` bundle's properties too, and last the
// "choose from your notebook" dialog (`pickerDialog`), its list, a note's second line and the kind of thing a link
// points at, out of selection.js (2026-12-26, the same budget): every bundle with a caller names this file first.

(() => {
  //: The empty state recipe (`.empty-state`): one sentence and, where there is
  //: one, the one thing to do about it.
  function notePickerEmpty(list, text, action) {
    const li = document.createElement("li");
    li.className = "empty-state note-picker-empty";
    const line = document.createElement("p");
    line.textContent = text;
    li.appendChild(line);
    if (action) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "ghost small";
      setLabel(button, action.label);
      button.addEventListener("click", action.run);
      li.appendChild(button);
    }
    list.appendChild(li);
  }

  function notePickerRow(shape, row) {
    const li = document.createElement("li");
    const label = document.createElement("label");
    label.className = shape.grid ? "note-picker-cell" : "note-picker-row";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.className = "visually-hidden note-picker-box";
    box.checked = shape.isOn(row);
    box.addEventListener("change", () => {
      if (box.checked) {
        // Refused rather than silently dropped: the caps exist because four
        // whole files is already more than most local models can hold, and a
        // tick that comes straight back off reads as a broken control.
        if (shape.add(row) === false) {
          box.checked = false;
          toast(shape.full || "That's as many as one message can carry.", "info");
        }
      } else {
        shape.remove(row);
      }
      notePickerRow.count();
    });
    const name = document.createElement("span");
    name.className = "note-picker-text";
    name.textContent = shape.label(row);
    const meta = document.createElement("span");
    meta.className = "note-picker-meta";
    meta.append(...shape.meta(row));
    const lines = document.createElement("span");
    lines.className = "note-picker-lines";
    lines.append(name, meta);
    const check = document.createElement("span");
    check.className = "note-picker-check";
    check.setAttribute("aria-hidden", "true");
    const tick = document.createElement("i");
    tick.className = "ph ph-check";
    check.appendChild(tick);
    const thumbUrl = shape.thumb?.(row);
    if (thumbUrl) {
      //: A picture's cell: the picture is the identifier, so the name is its
      //: tooltip and the one line under it is the caption (or where it is used).
      label.title = meta.textContent === name.textContent ? name.textContent : `${name.textContent}: ${meta.textContent}`;
      lines.classList.add("note-picker-cell-text");
      label.append(box, notePickerThumb(thumbUrl), check, lines);
    } else {
      const tile = richPickerTile({ icon: shape.icon(row), face: shape.face?.(row) || null });
      //: A failed page puts the glyph back (capture: `error` does not bubble).
      tile.addEventListener("error", () => tile.replaceWith(richPickerTile({ icon: shape.icon(row) })), true);
      label.append(box, tile, lines, check);
    }
    li.appendChild(label);
    return li;
  }

  //: The picture in a frame that keeps every cell one size: cropped to fill,
  //: lazily loaded, and the app's missing-file glyph (not the browser's torn
  //: page) when the file has gone. Empty alt: the name is the cell's own label.
  function notePickerThumb(url) {
    const thumb = document.createElement("span");
    thumb.className = "note-picker-thumb";
    const img = document.createElement("img");
    img.alt = "";
    img.loading = "lazy";
    img.addEventListener("error", () => {
      img.remove();
      thumb.classList.add("is-missing");
    });
    img.src = url;
    thumb.appendChild(img);
    return thumb;
  }

  notePickerRow.count = () => {
    // Every store, not just notes: a count that only ever mentioned notes would
    // say "Nothing attached yet" with three files ticked in front of you.
    const counts = {
      notes: attachedNoteIds.length,
      documents: attachedDocuments.length,
      files: attachedFiles.length,
      images: attachedImages.length,
      maps: attachedBoards.filter((held) => held.kind === "map").length,
      things: attachedBoards.filter((held) => held.kind !== "map").length,
    };
    const words = { notes: "note", documents: "document", files: "file", images: "image", maps: "mind map", things: "other thing" };
    const parts = Object.entries(counts)
      .filter(([, n]) => n)
      .map(([key, n]) => `${n} ${words[key]}${n === 1 ? "" : "s"}`);
    $("note-picker-count").textContent = parts.length ? `${parts.join(", ")} attached` : "Nothing attached yet";
    const clear = $("note-picker-clear");
    clear.disabled = !parts.length;
    clear.title = parts.length ? "Take everything off this message" : "Nothing is attached yet";
    //: A count on each source's tab, so what is held in the other four is
    //: visible from this one without walking them.
    for (const button of document.querySelectorAll("#note-picker-sources [data-picker-source]")) {
      let badge = button.querySelector(".note-picker-tab-count");
      const n = counts[button.dataset.pickerSource] || 0;
      if (!n) {
        badge?.remove();
        button.removeAttribute("aria-label");
        continue;
      }
      if (!badge) {
        badge = document.createElement("span");
        badge.className = "note-picker-tab-count";
        badge.setAttribute("aria-hidden", "true");
        button.appendChild(badge);
      }
      badge.textContent = String(n);
      button.setAttribute("aria-label", `${button.firstChild.textContent.trim()}, ${n} attached`);
    }
  };

  //: **A note field's picker** (GRAPH_PLAN KG4): a note-kind property was a text
  //: box with the first 300 titles as suggestions, so a note past the 300th
  //: could only be typed from memory. This puts the notebook's own search beside
  //: the box: the button opens `pickEntryDialog`, and the chosen note's name goes
  //: into the box (the caller writes it as `[[name]]`), then `after` runs, so a
  //: field that saves on change saves.
  function noteFieldPickButton(input, after) {
    const button = smallButton("ph:magnifying-glass", "Choose a note", async () => {
      const entry = await pickEntryDialog("Choose a note");
      if (!entry) return;
      input.value = noteNamePlain(entry.title || entry.content).slice(0, 80);
      input.dispatchEvent(new Event("change", { bubbles: true }));
      if (after) after(entry);
    });
    button.classList.add("icon-only", "prop-note-pick");
    button.setAttribute("aria-label", "Choose a note");
    return button;
  }

  //: **The picker dialog** (INBOX 548, the owner: "redesign old ui popups like
  //: this as well to be consistent, modern and professional"). One shell for
  //: every "choose from your notebook" dialog, on DESIGN.md's recipes rather than
  //: the confirm alert's: the `.dialog-head` (the title, the icon X last), a
  //: `.seg` of sources when there are several, one line of description, the
  //: `.search-field` well, the list, and the dialog foot only when a choice
  //: needs confirming. Escape, the X and the backdrop close it, and the focus
  //: goes back to what opened it. `role="dialog"` on the overlay is what
  //: `activeOverlay()` traps Tab inside, with no registration step. The
  //: `entry-pick-*` classes stay as the sweeps' hooks.
  function pickerDialog({ title, about = "", placeholder, searchLabel = placeholder, list = null }) {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", title);
    const card = document.createElement("div");
    card.className = "card modal-card space-dialog entry-pick-card";
    const line = document.createElement("p");
    line.className = "muted entry-pick-about";
    line.textContent = about;
    const field = document.createElement("div");
    field.className = "search-field";
    const glyph = document.createElement("i");
    glyph.className = "ph ph-magnifying-glass search-field-icon";
    glyph.setAttribute("aria-hidden", "true");
    const search = document.createElement("input");
    search.type = "search";
    search.className = "search-field-input";
    search.autocomplete = "off";
    search.placeholder = placeholder;
    search.setAttribute("aria-label", searchLabel);
    field.append(glyph, search);
    if (!list) {
      list = document.createElement("ul");
      list.className = "rich-picker-list entry-pick-list";
    }
    let answer = () => {};
    const { close, open } = dialogLife(overlay, (value) => answer(value), { leave: null });
    const head = dialogHead(title, () => close(null));
    return {
      card, search, list, close,
      //: The parts in the recipe's order, then open.
      open(resolve, { seg = null, foot = null } = {}) {
        answer = resolve;
        card.append(head, ...(seg ? [seg] : []), ...(about ? [line] : []), field, list, ...(foot ? [foot] : []));
        overlay.appendChild(card);
        open();
        search.focus();
      },
    };
  }

  //: A list's own state in its place (loading, nothing there, nothing
  //: matching): the empty state recipe (`.empty-state`), an icon and a title
  //: over one sentence when it is a state worth explaining, the sentence alone
  //: while loading. It fills the list's fixed height, so nothing moves.
  function pickerListState(list, text, { icon = "", title = "" } = {}) {
    list.replaceChildren();
    notePickerEmpty(list, text, null);
    const li = list.lastElementChild;
    li.setAttribute("role", "presentation");
    if (title) {
      const heading = document.createElement("p");
      heading.className = "empty-title";
      heading.textContent = title;
      li.prepend(heading);
    }
    if (icon) {
      const glyph = document.createElement("i");
      glyph.className = `${richPickerIconClass(icon)} empty-icon`;
      glyph.setAttribute("aria-hidden", "true");
      li.prepend(glyph);
    }
  }

  //: The empty state for a source: nothing matching the words, or nothing yet.
  function pickerEmpty(nouns, term, icon, hint) {
    return term
      ? { icon: "ph:magnifying-glass", title: `No ${nouns} match “${term}”`, text: "Try fewer or different words." }
      : { icon, title: `No ${nouns} yet`, text: hint };
  }

  //: **One choice, picked by typing** (the "/" menu's keys, the rich picker's
  //: rows): the field is a combobox driving a listbox; Down and Up light a row,
  //: Enter takes it, the pointer lights the row under it and a click takes it.
  //: A lit row is brought into view by the list's own `scrollTop`.
  let pickerListCount = 0;
  function pickerListbox(shell, label) {
    const { search, list } = shell;
    list.id = `entry-pick-list-${(pickerListCount += 1)}`;
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", label);
    search.setAttribute("role", "combobox");
    search.setAttribute("aria-controls", list.id);
    search.setAttribute("aria-expanded", "true");
    search.setAttribute("aria-autocomplete", "list");
    let rows = [];
    let values = [];
    let at = -1;
    const light = (index) => {
      at = index;
      const row = richPickerSetActive(list, rows, index);
      if (!row) return search.removeAttribute("aria-activedescendant");
      search.setAttribute("aria-activedescendant", row.id);
      const box = list.getBoundingClientRect();
      const r = row.getBoundingClientRect();
      if (r.top < box.top) list.scrollTop -= box.top - r.top;
      else if (r.bottom > box.bottom) list.scrollTop += r.bottom - box.bottom;
    };
    search.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (rows.length) light(Math.max(0, Math.min(rows.length - 1, at + (event.key === "ArrowDown" ? 1 : -1))));
      } else if (event.key === "Enter" && rows[at]) {
        event.preventDefault();
        shell.close(values[at]);
      }
    });
    return {
      //: `items` are `{icon, label, about, value}`; `query` marks the letters;
      //: `empty` is `pickerEmpty`'s state for when there are none.
      fill(items, query, empty) {
        if (!items.length) {
          rows = [];
          values = [];
          light(-1);
          return pickerListState(list, empty.text, empty);
        }
        list.replaceChildren();
        rows = items.map((item, i) => {
          const row = richPickerRow({ ...item, query, id: `${list.id}-${i}`, className: "entry-pick-row" });
          row.title = item.label;
          row.addEventListener("mousemove", () => at !== i && light(i));
          row.addEventListener("mousedown", (event) => event.preventDefault());
          row.addEventListener("click", () => shell.close(item.value));
          list.appendChild(row);
          return row;
        });
        values = items.map((item) => item.value);
        list.scrollTop = 0;
        light(0);
      },
      loading(text) {
        rows = [];
        light(-1);
        pickerListState(list, text);
      },
    };
  }

  //: A note's second line: its category, then when it was last touched.
  function pickerNoteAbout(entry) {
    return notePickerFacts(entry.category || "Unfiled", relativeTime(entry.updated_at || entry.created_at));
  }

  //: The note picker's empty line, the same in every list of notes to choose from (the library picker's sources are library-pick.js's).
  const NOTE_PICK_HINT = "Notes you write show up here.";

  //: What kind of thing a link points at, from its address alone: this app
  //: fetches nothing from the internet, so there is no favicon, but a tile that
  //: says "video", "code", "PDF" or "email" tells a list of links apart at a
  //: glance, which is what a favicon column is for. Hosts are matched at their
  //: tail so "m.youtube.com" and "www.youtube.com" are one kind. Here rather
  //: than in library.js (lazy) because the picker draws it before the Library
  //: has ever been opened (INBOX 572).
  const BOOKMARK_KINDS = [
    { key: "email", icon: "ph:envelope-simple", label: "Email address", test: (u) => u.protocol === "mailto:" },
    { key: "phone", icon: "ph:phone", label: "Phone number", test: (u) => u.protocol === "tel:" },
    { key: "pdf", icon: "ph:file-pdf", label: "PDF", test: (u) => /\.pdf$/i.test(u.pathname) },
    {
      key: "video", icon: "ph:play-circle", label: "Video",
      test: (u) => /(^|\.)(youtube\.com|youtu\.be|vimeo\.com|twitch\.tv|dailymotion\.com)$/.test(u.hostname),
    },
    {
      key: "code", icon: "ph:code", label: "Code",
      test: (u) => /(^|\.)(github\.com|gitlab\.com|bitbucket\.org|codeberg\.org|stackoverflow\.com|developer\.mozilla\.org|docs\.python\.org)$/.test(u.hostname),
    },
    {
      key: "reference", icon: "ph:book-open", label: "Reference",
      test: (u) => /(^|\.)(wikipedia\.org|arxiv\.org|wikimedia\.org|britannica\.com)$/.test(u.hostname),
    },
  ];
  const BOOKMARK_KIND_DEFAULT = { key: "link", icon: "ph:globe", label: "Web page" };

  function bookmarkKind(url) {
    const raw = String(url || "").trim();
    try {
      const parsed = new URL(/^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : `https://${raw}`);
      return BOOKMARK_KINDS.find((kind) => kind.test(parsed)) || BOOKMARK_KIND_DEFAULT;
    } catch {
      return BOOKMARK_KIND_DEFAULT;
    }
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, {
    notePickerRow, notePickerEmpty, noteFieldPickButton, pickerDialog, pickerListState, pickerEmpty, pickerListbox, pickerNoteAbout,
    NOTE_PICK_HINT, bookmarkKind,
  });
})();
