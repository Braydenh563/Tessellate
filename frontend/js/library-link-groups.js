// library-link-groups.js: bookmark bulk verbs and the group manager, out of library.js (L-world-class-914 size cap).
// Classic script, loaded right after library.js, so top-level order is unchanged.

(() => {
  //: The other bulk verbs, one pass each over what is ticked. `changes` is the
  //: body of a `PUT /bookmarks/{id}`; the selection survives (it is pruned by
  //: `renderBookmarks`), so "Move to group" then "Mark read" is two presses, not
  //: a re-select.
  //: Bookmarks written in bulk are one step on the stack (INBOX 898): Undo puts
  //: each one's old fields back, Redo writes the new ones again.
  function pushBookmarksPutUndo(label, items) {
    const putEach = async (key) => {
      for (const item of items) {
        await apiJson(`/bookmarks/${item.id}`, { method: "PUT", body: JSON.stringify(item[key]) }).catch((e) => toast(e.message, true));
      }
      await renderBookmarks();
    };
    return pushUndo(label, () => putEach("before"), () => putEach("after"));
  }

  async function bulkUpdateLibraryLinks(changes, done) {
    const links = [...libraryLinksSelection.values()];
    if (!links.length) return;
    let changed = 0;
    const written = [];
    for (const bookmark of links) {
      try {
        await apiJson(`/bookmarks/${bookmark.id}`, { method: "PUT", body: JSON.stringify(changes) });
        written.push({
          id: bookmark.id,
          before: Object.fromEntries(Object.keys(changes).map((key) => [key, bookmark[key] ?? (typeof changes[key] === "boolean" ? false : "")])),
          after: changes,
        });
        changed++;
      } catch (err) {
        toast(err.message, true);
      }
    }
    libraryLinksSelection.clear();
    if (changed) {
      toast(done(changed));
      pushBookmarksPutUndo(`Changed ${nounCount(changed, "bookmark")}`, written);
    }
    await renderBookmarks();
  }

  async function bulkMoveLibraryLinks() {
    const links = [...libraryLinksSelection.values()];
    if (!links.length) return;
    const value = await promptDialog(
      `Folder for ${nounCount(links.length, "bookmark")} (for example Work/Reading)`,
      ""
    );
    //: Cancel and an empty field both resolve "" (see `moveToGroup`), so a bulk
    //: move to "no group" is not offered here: clearing many groups at once on
    //: an accidental Enter is the worse trade. Manage groups does that on purpose.
    if (!value) return;
    await bulkUpdateLibraryLinks(
      { group_name: value.trim() },
      (n) => `Moved ${nounCount(n, "bookmark")} to “${value.trim()}”.`
    );
  }

  //: **A group is a name on a bookmark, not a row in a table.** There is no
  //: group entity anywhere in the backend, `routes_bookmarks.py` stores
  //: `group_name` as a plain string field on each link, and the chips are
  //: derived from whatever names the current links happen to carry. That is a
  //: good model (nothing to garbage-collect, no join to keep honest), but it
  //: has one hole: a group with no links in it cannot exist server-side, so
  //: "New group" would create something that vanishes the moment you look away.
  //:
  //: This is that hole, filled client-side rather than by adding a table: a
  //: freshly made, still-empty group is remembered here until a link lands in
  //: it, at which point the derived name takes over and the placeholder is
  //: dropped. Kept per-profile in localStorage alongside the sort preference,
  //: for the same reason that one is: it is a view preference, not notebook
  //: content, and it must not travel into an export as if it were data.
  const BOOKMARK_EMPTY_GROUPS_KEY = "library-links-empty-groups";

  function emptyBookmarkGroups() {
    try {
      const parsed = prefs.json(BOOKMARK_EMPTY_GROUPS_KEY, []);
      return Array.isArray(parsed) ? parsed.filter((g) => typeof g === "string" && g) : [];
    } catch {
      // A hand-edited or half-written value must not take the whole sub-tab
      // down with it: an unreadable preference is the same as none.
      return [];
    }
  }

  function setEmptyBookmarkGroups(groups) {
    try {
      prefs.set(BOOKMARK_EMPTY_GROUPS_KEY, JSON.stringify([...new Set(groups)].sort()));
    } catch {
      /* storage full or blocked: the group just won't survive a reload. */
    }
  }

  //: Every group name the Links sub-tab knows about: the ones links actually
  //: carry, plus the placeholders above that nothing has been filed into yet.
  //: Also the one place that prunes a placeholder whose name is now real, so
  //: the two sources can never both claim the same name.
  function allBookmarkGroups() {
    const used = new Set(bookmarksCache.map((b) => b.group_name).filter(Boolean));
    const empties = emptyBookmarkGroups().filter((g) => !used.has(g));
    if (empties.length !== emptyBookmarkGroups().length) setEmptyBookmarkGroups(empties);
    return [...new Set([...used, ...empties])].sort();
  }

  //: Rename a group across every link carrying it. One PUT per link, because
  //: that is the only endpoint there is, there is no bulk update and no group
  //: row to rename instead. Sequential rather than Promise.all so a notebook
  //: with a hundred links in one group does not open a hundred sockets at once;
  //: a rename is rare and a moment of latency is cheaper than a thundering herd.
  async function renameBookmarkGroup(from, to) {
    let moved = 0;
    const written = [];
    for (const bookmark of bookmarksCache.filter((b) => b.group_name === from)) {
      try {
        await apiJson(`/bookmarks/${bookmark.id}`, {
          method: "PUT",
          body: JSON.stringify({ group_name: to }),
        });
        written.push({ id: bookmark.id, before: { group_name: from }, after: { group_name: to } });
        moved++;
      } catch (error) {
        toast(error.message || voiceLine("failed", "move that bookmark"), true);
      }
    }
    const empties = emptyBookmarkGroups().filter((g) => g !== from);
    if (to) empties.push(to);
    setEmptyBookmarkGroups(empties);
    if (bookmarkScope.group === from) bookmarkScope.group = to || null;
    if (written.length) pushBookmarksPutUndo(to ? `Renamed the group “${from}”` : `Deleted the group “${from}”`, written);
    return moved;
  }

  //: Deleting a group deletes the *grouping*, never the links, clearing the
  //: name on each one drops them back into the ungrouped pile. Deleting the
  //: links themselves is what the row ticks and the bulk bar are for, and
  //: conflating the two here would make a tidy-up destructive by surprise.
  async function deleteBookmarkGroup(group) {
    return renameBookmarkGroup(group, "");
  }

  //: The manage dialog. Built by hand rather than reusing confirmDialog because
  //: it is a list with two actions per row, and it re-renders itself in place
  //: after each one: reopening it after every rename would lose your place.
  function manageBookmarkGroups() {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Manage bookmark folders");

    const card = document.createElement("div");
    card.className = "card modal-card confirm-card bookmark-groups-card";
    const blurb = document.createElement("p");
    blurb.className = "muted text-sm";
    blurb.textContent =
      "Renaming a folder moves every bookmark in it. Deleting one keeps the bookmarks and just takes them out of it.";
    const list = document.createElement("div");
    list.className = "bookmark-groups-list";

    const { close, open } = dialogLife(overlay);

    const paint = () => {
      list.replaceChildren();
      const groups = allBookmarkGroups();
      if (!groups.length) {
        const none = document.createElement("p");
        none.className = "muted empty-line";
        none.textContent = "No folders yet. Use “New folder”, or type a folder name when you add a bookmark.";
        list.appendChild(none);
        return;
      }
      for (const group of groups) {
        const count = bookmarksCache.filter((b) => b.group_name === group).length;
        const row = document.createElement("div");
        row.className = "row space-between bookmark-group-row";

        const label = document.createElement("div");
        label.className = "bookmark-group-row-main";
        const name = document.createElement("strong");
        name.textContent = group.split("/").join(" / ");
        const meta = document.createElement("span");
        meta.className = "muted text-sm";
        meta.textContent = count === 0 ? "Empty" : nounCount(count, "bookmark");
        label.append(name, meta);

        const actions = document.createElement("div");
        actions.className = "row bookmark-group-row-actions";
        actions.append(
          smallButton("ph:pencil-simple", `Rename “${group}”`, async () => {
            const next = (await promptDialog(`Rename “${group}”`, group, { required: true })).trim();
            if (!next || next === group) return;
            const moved = await renameBookmarkGroup(group, next);
            await renderBookmarks();
            paint();
            toast(moved ? `Moved ${nounCount(moved, "bookmark")} to “${next}”.` : `Renamed to “${next}”.`);
          }),
          smallButton("ph:trash", `Delete “${group}”`, async () => {
            const ok = await confirmDialog(
              count === 0
                ? `Delete the empty folder “${group}”?`
                : `Delete the folder “${group}”? Its ${nounCount(count, "bookmark")} stay: they just stop being filed.`
            );
            if (!ok) return;
            await deleteBookmarkGroup(group);
            await renderBookmarks();
            paint();
          })
        );
        row.append(label, actions);
        list.appendChild(row);
      }
    };
    paint();

    const footer = document.createElement("div");
    footer.className = "row confirm-actions";
    footer.append(
      smallButton("New folder", "Create a new folder", async () => {
        close();
        await LinkShelf.newFolder();
      }),
      smallButton("Done", "Close", close, false)
    );

    card.append(dialogHead("Manage folders", close), blurb, list, footer);
    overlay.appendChild(card);
    open();
    card.querySelector("button")?.focus();
  }

  function renderBookmarkGroupChips() {
    const box = $("bookmark-group-chips");
    const datalist = $("bookmark-group-options");
    if (!box) return;
    const groups = allBookmarkGroups();
    datalist?.replaceChildren(
      ...groups.map((g) => { const opt = document.createElement("option"); opt.value = g; return opt; })
    );
    const refocus = nounCount.keepChip(box);
    box.replaceChildren();
    if (bookmarksCache.length === 0) {
      bookmarkScope.group = null;
      bookmarkScope.tag = null;
      bookmarkScope.dupes = false;
      bookmarkStateFilter = "all";
      LinkShelf.scopeBar();
      return;
    }
    //: A folder that has gone (renamed, emptied) cannot stay the filter.
    const folderNames = LinkShelf.folders(groups);
    if (bookmarkScope.group !== null && !folderNames.includes(bookmarkScope.group)) bookmarkScope.group = null;
    if (bookmarkScope.dupes && !LinkShelf.duplicateSets().length) bookmarkScope.dupes = false;
    const apply = () => { renderBookmarkGroupChips(); filterBookmarks(); };
    const chip = (label, count, active, onPress) => {
      const el = document.createElement("button");
      el.type = "button";
      el.className = `library-chip${active ? " active" : ""}`;
      el.setAttribute("aria-pressed", active ? "true" : "false");
      el.dataset.chip = label;
      if (label.startsWith("ph:")) setLabel(el, label);
      else el.append(document.createTextNode(label));
      if (count !== null) {
        const n = document.createElement("span");
        n.className = "library-chip-count";
        n.textContent = count;
        el.append(" ", n);
      }
      el.addEventListener("click", onPress);
      box.appendChild(el);
      return el;
    };
    //: **A reading list is the point of a bookmark shelf**, so the state
    //: filters come first and carry their counts (Raindrop and Pocket both
    //: open on "Unread"): All resets everything, Unread and Pinned narrow it,
    //: and the groups below narrow it further.
    const unread = bookmarksCache.filter((b) => !b.is_read).length;
    const pinned = bookmarksCache.filter((b) => b.pinned).length;
    const allChip = chip("All", bookmarksCache.length, bookmarkStateFilter === "all" && bookmarkScope.group === null && bookmarkScope.tag === null && !bookmarkScope.dupes, () => {
      bookmarkStateFilter = "all";
      bookmarkScope.group = null;
      bookmarkScope.tag = null;
      bookmarkScope.dupes = false;
      apply();
    });
    //: A link dropped on All leaves its folder; a nested folder dropped there moves up.
    LinkShelf.wireChip(allChip, null);
    chip("Unread", unread, bookmarkStateFilter === "unread", () => {
      bookmarkStateFilter = bookmarkStateFilter === "unread" ? "all" : "unread";
      apply();
    });
    if (pinned) {
      chip("Pinned", pinned, bookmarkStateFilter === "pinned", () => {
        bookmarkStateFilter = bookmarkStateFilter === "pinned" ? "all" : "pinned";
        apply();
      });
    } else if (bookmarkStateFilter === "pinned") {
      bookmarkStateFilter = "all";
    }
    //: Duplicates appear only when the shelf has some: the same address saved twice (scheme, www, a trailing slash and tracking marks aside).
    const dupeLinks = LinkShelf.duplicateSets().flat().length;
    if (dupeLinks) {
      chip("Duplicates", dupeLinks, bookmarkScope.dupes, () => {
        bookmarkScope.dupes = !bookmarkScope.dupes;
        if (bookmarkScope.dupes) {
          //: Copies are found across the whole shelf, not inside the folder that happens to be open.
          bookmarkScope.group = null;
          bookmarkScope.tag = null;
          bookmarkStateFilter = "all";
        }
        apply();
      });
    }
    //: Folders: one chip each, nested ones after their parent. A drag source and a drop target (library-links.js).
    for (const group of folderNames) {
      LinkShelf.folderChip(box, group, bookmarkScope.group === group, () => {
        bookmarkScope.group = bookmarkScope.group === group ? null : group;
        apply();
      });
    }
    const fresh = chip("ph:folder-plus New folder", null, false, () => LinkShelf.newFolder(bookmarkScope.group && !bookmarkScope.group.includes("/") ? bookmarkScope.group : ""));
    fresh.classList.add("bookmark-new-folder");
    fresh.removeAttribute("aria-pressed");
    fresh.title = "Make a folder";
    fresh.setAttribute("aria-description", "Make a folder (inside the open one, when a top folder is open)");
    //: Tags after the groups: a link carries several, so a tag filters across groups (one at a time, like a group).
    const tagCounts = new Map();
    for (const b of bookmarksCache) for (const tag of b.tags || []) tagCounts.set(tag.toLowerCase(), { tag, n: (tagCounts.get(tag.toLowerCase())?.n || 0) + 1 });
    if (bookmarkScope.tag !== null && !tagCounts.has(bookmarkScope.tag)) bookmarkScope.tag = null;
    for (const [key, { tag, n }] of [...tagCounts].sort((a, b) => a[0].localeCompare(b[0]))) {
      chip(`#${tag}`, n, bookmarkScope.tag === key, () => {
        bookmarkScope.tag = bookmarkScope.tag === key ? null : key;
        apply();
      }).classList.add("bookmark-tag-chip");
    }
    LinkShelf.scopeBar();
    refocus();
  }

  //: Sorting for the Links sub-tab, the Library's sub-tabs were reported as
  //: "missing sorting and filtering options", and this is the same local,
  //: no-round-trip approach the media gallery uses: the list is already in
  //: memory, so ordering it is a reorder rather than a request.
  //:
  //: "By site" is the one order here that is not a copy of the media set, and it
  //: is the one a list of links actually wants: hostname first, then title
  //: within a host, so everything from one place reads as a block.
  const BOOKMARK_SORTS = {
    newest: (a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")),
    oldest: (a, b) => String(a.created_at || "").localeCompare(String(b.created_at || "")),
    az: (a, b) => String(a.title || "").localeCompare(String(b.title || ""), undefined, { sensitivity: "base" }),
    za: (a, b) => String(b.title || "").localeCompare(String(a.title || ""), undefined, { sensitivity: "base" }),
    site: (a, b) => {
      //: The same key "By site" groups on (`bookmarkAddress`), so every group is
      //: one run of rows. It never throws on a stored link that will not parse.
      const host = (url) => bookmarkAddress(url).site;
      return (
        host(a.url).localeCompare(host(b.url), undefined, { sensitivity: "base" }) ||
        String(a.title || "").localeCompare(String(b.title || ""), undefined, { sensitivity: "base" })
      );
    },
  };

  const BOOKMARK_SORT_KEY = "library-links-sort";

  function bookmarkSort() {
    const stored = prefs.get(BOOKMARK_SORT_KEY, null);
    return BOOKMARK_SORTS[stored] ? stored : "newest";
  }

  onDomReady(() => onSurface("library", () => {
    const select = document.getElementById("bookmark-sort");
    if (!select) return;
    select.value = bookmarkSort();
    select.addEventListener("change", () => {
      prefs.set(BOOKMARK_SORT_KEY, select.value);
      filterBookmarks();
    });
  }));

  function filterBookmarks() {
    const list = $("bookmark-list");
    const noMatch = $("bookmark-no-match");
    if (!list) return;
    const query = ($("bookmark-search")?.value || "").trim().toLowerCase();
    const dupeIds = bookmarkScope.dupes ? new Set(LinkShelf.duplicateSets().flat().map((b) => b.id)) : null;
    const visible = bookmarksCache.filter((b) => {
      if (bookmarkScope.group !== null && !LinkShelf.inFolder(b.group_name, bookmarkScope.group)) return false;
      if (bookmarkScope.dupes && !dupeIds.has(b.id)) return false;
      if (bookmarkScope.tag !== null && !(b.tags || []).some((tag) => tag.toLowerCase() === bookmarkScope.tag)) return false;
      if (bookmarkStateFilter === "unread" && b.is_read) return false;
      if (bookmarkStateFilter === "pinned" && !b.pinned) return false;
      if (!query) return true;
      //: Group names too: "recipes" finds the Recipes group's links, which is
      //: what typing a group's name into a search box means.
      return (
        b.title.toLowerCase().includes(query) ||
        b.url.toLowerCase().includes(query) ||
        b.note.toLowerCase().includes(query) ||
        (b.group_name || "").toLowerCase().includes(query) ||
        (b.tags || []).some((tag) => tag.toLowerCase().includes(query))
      );
    });
    toggleLibrarySelection.keep(libraryLinksSelection, visible, (b) => b.id);
    syncSelectbarCount("library-links", libraryLinksSelection.size);
    list.replaceChildren();
    //: On a copy, for the reason the media gallery's own sort records: `visible`
    //: can be the cache itself when nothing is filtered, and sorting in place
    //: would reorder the array every other reader shares.
    //: Pinned links lead every order but "By site", which groups by place: a
    //: pin is the person saying "keep this at the top", and the server's
    //: pinned-first order was being thrown away by the client sort.
    const by = BOOKMARK_SORTS[bookmarkSort()];
    const ordered = [...visible].sort(bookmarkSort() === "site" ? by : (a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || by(a, b));
    //: The duplicates view reads set by set: the copies of one address side by side, whatever the sort.
    if (bookmarkScope.dupes) {
      const order = new Map(LinkShelf.duplicateSets().flatMap((set, at) => set.map((b) => [b.id, at])));
      ordered.sort((a, b) => order.get(a.id) - order.get(b.id));
    }
    if (bookmarkSort() === "site") {
      //: **"By site" groups, it does not only order.** Sorted by host the rows
      //: of one site already sat together, but nothing said so and nothing
      //: could fold them. A heading per site with its count, the same
      //: heading the Contents index uses, which folds.
      let section = null;
      let sectionHost = null;
      for (const bookmark of ordered) {
        const host = bookmarkAddress(bookmark.url).site || "(no address)";
        if (host !== sectionHost) {
          sectionHost = host;
          section = bookmarkSiteSection(host, ordered.filter((b) => (bookmarkAddress(b.url).site || "(no address)") === host).length);
          list.appendChild(section.root);
        }
        section.body.appendChild(bookmarkRow(bookmark));
      }
    } else {
      for (const bookmark of ordered) list.appendChild(bookmarkRow(bookmark));
    }
    noMatch?.classList.toggle("hidden", !(bookmarksCache.length > 0 && visible.length === 0));
    if (noMatch && !visible.length) {
      //: A folder just made holds nothing yet: that is not a search that found nothing.
      const bare = bookmarkScope.group !== null && !bookmarksCache.some((b) => LinkShelf.inFolder(b.group_name, bookmarkScope.group));
      noMatch.querySelector(".empty-title").textContent = bare ? "Nothing in this folder yet" : "No bookmarks match";
      $("bookmark-no-match-text").textContent = bare ? "Drag a bookmark onto the folder, or use Move to folder in its menu." : "Nothing fits the search and filters you have on.";
      setLabel($("bookmark-no-match-clear"), bare ? "ph:x All bookmarks" : "ph:x Clear search and filters");
    }
    nounCount.dock("library-links", visible.length, "bookmark", undefined, bookmarksCache.length);
    filterBookmarks.listed = ordered;
    LinkShelf.page?.listed(ordered);
  }

  function bookmarkSiteSection(host, total) {
    const root = document.createElement("section");
    root.className = "bookmark-site";
    const folded = bookmarkFoldedSites.has(host);
    const heading = document.createElement("button");
    heading.type = "button";
    heading.className = "contents-heading bookmark-site-heading";
    heading.setAttribute("aria-expanded", folded ? "false" : "true");
    const caret = document.createElement("i");
    caret.className = "ph ph-caret-down contents-caret";
    caret.setAttribute("aria-hidden", "true");
    const name = document.createElement("span");
    name.className = "contents-heading-name";
    name.textContent = host;
    const n = document.createElement("span");
    n.className = "contents-count";
    n.textContent = total;
    heading.append(caret, name, n);
    const body = document.createElement("div");
    body.className = "bookmark-site-body";
    body.hidden = folded;
    root.classList.toggle("is-folded", folded);
    heading.addEventListener("click", () => {
      const now = !bookmarkFoldedSites.has(host);
      if (now) bookmarkFoldedSites.add(host);
      else bookmarkFoldedSites.delete(host);
      body.hidden = now;
      root.classList.toggle("is-folded", now);
      heading.setAttribute("aria-expanded", now ? "false" : "true");
    });
    root.append(heading, body);
    return { root, body };
  }

  //: `bookmarkKind` (what a link points at, its tile) lives in bookmark-kind.js,
  //: which is loaded at boot: the notebook picker draws it too (INBOX 572).

  //: **A note typed right here** (L-general-713): the field is the search field's well, and Enter saves what is in it
  //: as a note through the same door as the quick note, with that note's toast and Undo (`announceSavedNote`), so a
  //: thought needs no trip to the Notes tab. A refusal keeps the words in the field.
  bulkUpdateLibraryLinks.quickNote = function (close) {
    const quick = document.createElement("form");
    quick.className = "search-field library-create-quick";
    const mark = document.createElement("i");
    mark.className = "ph ph-note search-field-icon";
    mark.setAttribute("aria-hidden", "true");
    const field = document.createElement("input");
    field.type = "text";
    field.className = "search-field-input";
    field.placeholder = "Type a note and press Enter";
    field.setAttribute("aria-label", "Type a note");
    quick.append(mark, field);
    quick.addEventListener("submit", async (event) => {
      event.preventDefault();
      const content = field.value.trim();
      if (!content || field.disabled) return;
      field.disabled = true;
      try {
        const result = await createNoteSafely({ content });
        close();
        if (result.queued) toast(voiceLine("done", "Saved on this device. It goes into your notebook as soon as Tessellate answers"));
        else announceSavedNote(result.saved);
      } catch (error) {
        field.disabled = false;
        field.focus();
        toast(error.message || voiceLine("failed", "save that note"), true);
      }
    });
    return { quick, field };
  };

  Object.assign(window, { allBookmarkGroups, bulkMoveLibraryLinks, bulkUpdateLibraryLinks, emptyBookmarkGroups, filterBookmarks, manageBookmarkGroups, pushBookmarksPutUndo, renderBookmarkGroupChips, setEmptyBookmarkGroups });
})();
