(() => {
  // Lazily loaded (LAZY_MODULES.tagManager in lazy-entries.js): the tag manager and the
  // bulk tag dialog run only when someone opens them, so they stay off the boot
  // scripts' gzip budget (tests/test_static_compression.py).
  //
  //: **Tag manager** (INBOX 447 (4), the owner: "a way to more easily manage
  //: tags in, between, and across individual and multiple notes. like a tag
  //: manager"). It replaces the sidebar's Tags sheet (INBOX 432), which listed
  //: tags with two bare buttons each. This is DESIGN.md's "A list you manage"
  //: recipe, the Manage categories panel's twin: a grid of quiet rows (a hash,
  //: the name, a muted count pill and a ghost ⋯), a roving stop, Space to
  //: select, Enter to show a tag's notes, F2 to rename, Delete to remove, and a
  //: sticky footer for what can be done to the selected tags together. Every
  //: change is one call (routes_tags.py), one transaction, one revision and
  //: event per note it touched, and one Undo that puts each note's tags back.
  //:
  //: The same module holds the bulk dialog for the Notes selection bar: add
  //: tags to, and take tags off, every selected note in one action.

  const tagNotesWord = (n) => nounCount(n, "note");
  //: How many things a tag is on: "3 notes" when all of them are, else "3 things" (documents, files, links too).
  const tagThingsWord = (n, elsewhere) => nounCount(n, elsewhere ? "thing" : "note");

  //: “a”, “b” and “c”; past three, “a”, “b”, “c” and 4 more.
  function tagNamesWords(names) {
    const quoted = names.map((name) => `“${name}”`);
    if (quoted.length <= 3) return quoted.length > 1 ? `${quoted.slice(0, -1).join(", ")} and ${quoted[quoted.length - 1]}` : quoted[0] || "";
    return `${quoted.slice(0, 3).join(", ")} and ${quoted.length - 3} more`;
  }

  let tagManagerRedraw = null;

  const fetchTagCounts = async () => (await fetchTags()).counts;
  //: `counts`, `elsewhere` (how many of them are not notes) and `families` (a tag with others nested under it, which
  //: counts them: its rename carries them and its filter finds them, L-general-4621).
  const fetchTags = async () => {
    const read = await apiJson("/tags/overview").catch(() => null);
    return read || { counts: {}, elsewhere: {}, families: {}, failed: true };
  };

  //: After any change: the notes redrawn, and the open manager with fresh counts.
  async function refreshAfterTagEdit() {
    await loadEntries();
    await tagManagerRedraw?.();
  }

  //: **Every tag change goes through here**: one POST, one toast and one entry
  //: on the undo stack, so the toast's Undo and Ctrl+Z are the same act. The
  //: server answers with the tags each changed note had (`before`), and
  //: `/tags/restore` puts exactly those back in one transaction.
  //: A Notes filter on a tag that was just renamed, merged or removed follows
  //: it (to the new name) or clears, instead of showing a list filtered on a
  //: tag that no longer exists.
  function retargetTagFilter(moves) {
    const current = (noteSearch || "").trim();
    const match = current.match(/^tag:(?:"([^"]+)"|(\S+))$/i);
    if (!match) return;
    const was = (match[1] || match[2]).toLowerCase();
    const hit = Object.keys(moves).find((name) => name.toLowerCase() === was);
    if (hit === undefined) return;
    const next = moves[hit];
    if (next) {
      filterNotesByTag(next);
    } else {
      noteSearch = "";
      $("note-search").value = "";
      $("save-search")?.classList.add("hidden");
      renderEntries();
    }
  }

  async function runTagEdit(message, path, body, moves = null) {
    let result;
    try {
      result = await apiJson(path, { method: "POST", body: JSON.stringify(body) });
    } catch (error) {
      toast(error.message, true);
      return null;
    }
    //: Private items are left as they are while private notes are locked, and said (`skipped`).
    const left = result.skipped ? ` ${nounCount(result.skipped, "private item")} skipped while locked.` : "";
    if (!result.changed && !result.also) {
      toast(`Nothing needed changing.${left}`);
      return result;
    }
    let { before, library, queries } = result;
    await lazyScript("/js/saved-words.js");
    if (queries) await savedWords.read();
    const undo = async () => {
      await apiJson("/tags/restore", { method: "POST", body: JSON.stringify({ notes: before, library }) });
      if (queries) await apiJson("/tags/queries/restore", { method: "POST", body: JSON.stringify(queries) });
      if (queries) await savedWords.read();
      await refreshAfterTagEdit();
    };
    const redo = async () => {
      const again = await apiJson(path, { method: "POST", body: JSON.stringify(body) });
      ({ before, library, queries } = again);
      if (queries) await savedWords.read();
      await refreshAfterTagEdit();
    };
    const action = pushUndo(message, undo, redo);
    await refreshAfterTagEdit();
    if (moves) retargetTagFilter(moves);
    //: Documents, files and saved links wear the same tags and follow (`also`).
    const also = result.also ? ` and ${nounCount(result.also, "item")} in the Library` : "";
    toastAction(`${message} (${tagNotesWord(result.changed)}${also}).${savedWords.line(queries)}${left}`, "Undo", async () => {
      settleUndoFromToast(action);
      await undo();
    });
    return result;
  }

  //: A tag chosen from the others, or typed: the Merge into step. Answers the
  //: name (an existing tag keeps its spelling) or null.
  function chooseTagSheet({ label, sub, exclude = [], counts }) {
    return new Promise((resolve) => {
      let chosen = null;
      const skip = new Set(exclude.map((name) => name.toLowerCase()));
      openSheet({
        label,
        sub,
        name: "tag-choice",
        onClose: () => resolve(chosen),
        build: (card, close) => {
          const input = document.createElement("input");
          input.type = "text";
          input.maxLength = 60;
          input.placeholder = "Find a tag, or type a new one";
          input.setAttribute("aria-label", "Tag name");
          const list = document.createElement("div");
          list.className = "sheet-list";
          const pick = (name) => {
            chosen = name;
            close();
          };
          const draw = () => {
            const typed = input.value.trim().replace(/^#/, "");
            const needle = typed.toLowerCase();
            list.replaceChildren();
            const names = Object.keys(counts).filter((name) => !skip.has(name.toLowerCase()) && (!needle || name.toLowerCase().includes(needle)));
            for (const name of names.slice(0, 60)) list.appendChild(sheetRow("ph ph-hash", `${name} (${counts[name]})`, () => pick(name)));
            if (typed && !skip.has(needle) && !names.some((name) => name.toLowerCase() === needle)) {
              list.appendChild(sheetRow("ph ph-plus", `Use “${typed}” as a new tag`, () => pick(typed)));
            }
            if (!list.children.length) {
              const none = document.createElement("p");
              none.className = "muted";
              none.textContent = "There is no other tag yet. Type a name to make one.";
              list.appendChild(none);
            }
          };
          input.addEventListener("input", draw);
          input.addEventListener("keydown", (event) => {
            if (event.key === "ArrowDown") {
              event.preventDefault();
              list.querySelector(".sheet-row")?.focus();
            } else if (event.key === "Enter") {
              event.preventDefault();
              const typed = input.value.trim().replace(/^#/, "");
              if (!typed || skip.has(typed.toLowerCase())) return;
              pick(Object.keys(counts).find((name) => name.toLowerCase() === typed.toLowerCase()) || typed);
            }
          });
          draw();
          card.append(input, list);
        },
      });
    });
  }

  async function renameTagEverywhere(tag) {
    const counts = await fetchTagCounts();
    const answer = await promptDialog(`Rename the tag “${tag}”`, tag, { confirmLabel: "Rename", required: true });
    const next = (answer || "").trim().replace(/^#/, "");
    if (!next || next === tag) return;
    const existing = Object.keys(counts).find((name) => name !== tag && name.toLowerCase() === next.toLowerCase());
    if (existing) {
      const ok = await confirmDialog(
        `“${existing}” already exists. Merge “${tag}” into it?\n\nEverything tagged “${tag}” will carry “${existing}” instead, and the tags nested under it move with it. Nothing is deleted.`,
        { confirmLabel: "Merge", danger: false }
      );
      if (!ok) return;
    }
    await runTagEdit(
      existing ? `Merged “${tag}” into “${existing}”` : `Renamed “${tag}” to “${next}”`,
      "/tags/rename",
      { old: tag, new: existing || next },
      { [tag]: existing || next }
    );
  }

  async function mergeTagsInto(names) {
    const counts = await fetchTagCounts();
    const target = await chooseTagSheet({
      label: names.length === 1 ? `Merge ${names[0]} into` : `Merge ${names.length} tags into`,
      sub: "Everything with these tags gets the one you choose, once. Nothing is deleted.",
      exclude: names,
      counts,
    });
    if (!target) return;
    await runTagEdit(`Merged ${tagNamesWords(names)} into “${target}”`, "/tags/merge", { names, into: target },
      Object.fromEntries(names.map((name) => [name, target])));
  }

  async function removeTagsEverywhere(names) {
    const { counts, elsewhere } = await fetchTags();
    const one = names[0];
    const ok = await confirmDialog(
      names.length === 1
        ? `Remove the tag “${one}” from the ${tagThingsWord(counts[one] || 0, elsewhere[one])} that carry it?\n\nOnly the tag goes. Tags nested under it stay.`
        : `Remove ${nounCount(names.length, "tag")} (${tagNamesWords(names)}) from every note, document, file and saved link that carries them?\n\nOnly the tags go.`,
      { confirmLabel: "Remove" }
    );
    if (!ok) return;
    await runTagEdit(`Removed ${tagNamesWords(names)} everywhere`, "/tags/delete", { names },
      Object.fromEntries(names.map((name) => [name, null])));
  }

  //: The chip's "Remove from this note": the same call as the bulk dialog, for
  //: one note, so it has a revision, an event and an Undo like the rest.
  async function removeTagFromNote(entry, tag) {
    await runTagEdit(`Removed “${tag}” from this note`, "/tags/bulk", { ids: [entry.id], remove: [tag] });
  }

  //: Everything with the tag: its notes in the Notes list, or the finder, which has every kind, when some are not notes.
  let tagsElsewhere = {};
  function showTagNotes(name) {
    //: The notes are behind the manager, so it gets out of their way.
    document.querySelector('.sheet-overlay[data-sheet="tags"] .sheet-close')?.click();
    if (Object.keys(tagsElsewhere).some((tag) => tag === name || tag.startsWith(`${name}/`))) openFinder(`tag:${/\s/.test(name) ? `"${name}"` : name}`);
    else filterNotesByTag(name);
  }

  function tagMenuItems(name) {
    const out = (how) => ensureModule("skills").then(() => downloadBlob.rows(how, allEntries.filter((e) => noteListed(e) && (e.tags || []).includes(name)), name));
    return [
      { label: "ph:eye Show what has it", title: `Show everything tagged ${name}`, run: () => showTagNotes(name) },
      { label: "ph:pencil-simple Rename…", title: `Rename ${name} everywhere it is used`, run: () => renameTagEverywhere(name) },
      { label: "ph:arrows-merge Merge into…", title: `Fold ${name} into another tag`, run: () => mergeTagsInto([name]) },
      { label: "ph:download-simple Download .md", title: "Save its notes as markdown files", group: "out", run: () => out("md") },
      { label: "ph:printer Print or save as PDF", title: "Print its notes, or save a PDF", group: "out", run: () => out("print") },
      { label: "ph:globe Save as a web page", title: "One page that opens in any browser", group: "out", run: () => out("web") },
      { label: "ph:trash Remove everywhere…", title: `Take ${name} off everything`, danger: true, group: "danger", run: () => removeTagsEverywhere([name]) },
    ];
  }

  // --- What both managers share (INBOX 504, the owner: "add more capablilty
  // and utility to the manage tags and categories panels"): a sort, a filter
  // for the ones that are hardly used, look-alike names offered as one merge,
  // and a count that opens the notes. Here because the categories panel
  // loads this module first (`openManageCategories`); a second file loaded by
  // both would declare these twice.

  //: **The tidy suggestions and the list scroll together** (INBOX 1620: "this
  //: split in stuff half way is annoying", a row cut through under the box).
  //: The box was a fixed band above a list that shrank to whatever was left (65px
  //: of 369 at a 560px window), so the box could never scroll away and the list
  //: was clipped at its edge. Both live in one scroller now; the box is first in
  //: the flow and pushes the rows down. Shared by the Tags panel.
  function manageScroll(suggest, list) {
    const scroll = document.createElement("div");
    scroll.className = "manage-cat-scroll";
    scroll.append(suggest, list);
    return scroll;
  }

  function manageStored(key, fallback) {
    try {
      return prefs.get(key, null) || fallback;
    } catch {
      return fallback;
    }
  }

  function manageStore(key, value) {
    try {
      prefs.set(key, value);
    } catch {
      // A blocked storage only forgets the choice.
    }
  }

  //: name -> the newest time a note carrying it was written to.
  function manageRecent(namesOf) {
    const recent = new Map();
    for (const entry of allEntries) {
      if (entry.deleted_at) continue;
      const when = Date.parse(entry.updated_at || entry.created_at) || 0;
      for (const name of namesOf(entry)) if (when > (recent.get(name) || 0)) recent.set(name, when);
    }
    return recent;
  }

  function manageSorted(names, sort, countOf, recent) {
    const byName = (a, b) => a.localeCompare(b, undefined, { sensitivity: "base" });
    if (sort === "count") return names.sort((a, b) => countOf(b) - countOf(a) || byName(a, b));
    if (sort === "recent") return names.sort((a, b) => (recent.get(b) || 0) - (recent.get(a) || 0) || byName(a, b));
    return names.sort(byName);
  }

  //: The sort select and the hardly-used toggle, for the tool row.
  function manageListControls({ sortKey, state, rareLabel, rareTitle, redraw }) {
    const select = document.createElement("select");
    select.className = "manage-cat-sort";
    select.setAttribute("aria-label", "Sort by");
    select.title = "Sort by";
    //: The sorts, in the select's order. Recently used reads the notes already
    //: in memory: the newest edit of a note that carries the name.
    for (const [value, label] of [["name", "Name"], ["count", "Most notes"], ["recent", "Recently used"]]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.appendChild(option);
    }
    select.value = state.sort;
    select.addEventListener("change", () => {
      state.sort = select.value;
      manageStore(sortKey, state.sort);
      redraw();
    });
    const rare = document.createElement("button");
    rare.type = "button";
    rare.className = "library-chip manage-cat-rare";
    rare.textContent = rareLabel;
    rare.title = rareTitle;
    rare.setAttribute("aria-pressed", "false");
    rare.addEventListener("click", () => {
      state.rare = !state.rare;
      rare.setAttribute("aria-pressed", String(state.rare));
      rare.classList.toggle("active", state.rare);
      redraw();
    });
    return [select, rare];
  }

  //: **Names that are probably one name**: the same once case, spaces,
  //: hyphens and underscores are set aside and a plural is made singular
  //: ("Idea", "ideas", "to-do", "to_do"). Each group keeps the name with the
  //: most notes first, which is the one the others would merge into.
  function manageLookAlikeKey(name) {
    let key = String(name).toLowerCase().replace(/[\s_\-.]+/g, "");
    if (key.length > 3 && key.endsWith("ies")) key = `${key.slice(0, -3)}y`;
    else if (key.length > 3 && key.endsWith("s") && !key.endsWith("ss")) key = key.slice(0, -1);
    return key;
  }

  function manageLookAlikes(names, countOf) {
    const groups = new Map();
    for (const name of names) {
      const key = manageLookAlikeKey(name);
      if (!key) continue;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(name);
    }
    return [...groups.values()]
      .filter((group) => group.length > 1)
      .map((group) => group.sort((a, b) => countOf(b) - countOf(a) || a.localeCompare(b)));
  }

  //: The suggestions, above the list: one line per group, its names and one
  //: Merge into the busiest of them, three at most with how many more there are.
  //: "Not now" hides them until the panel is opened again.
  function drawManageSuggestions(box, { groups, nouns, state, onMerge }) {
    box.replaceChildren();
    const show = groups.length > 0 && !state.hideSuggest;
    box.classList.toggle("hidden", !show);
    if (!show) return;
    const head = document.createElement("p");
    head.className = "manage-suggest-head";
    setLabel(head, `ph:copy-simple ${groups.length === 1 ? `These ${nouns} look like one` : `${groups.length} sets of ${nouns} look alike`}`);
    const later = smallButton("Not now", "Hide these suggestions until the panel is opened again", () => {
      state.hideSuggest = true;
      box.classList.add("hidden");
    });
    later.classList.add("manage-suggest-later");
    head.appendChild(later);
    box.appendChild(head);
    for (const group of groups.slice(0, 3)) {
      const row = document.createElement("div");
      row.className = "manage-suggest-row";
      const names = document.createElement("span");
      names.className = "manage-suggest-names";
      //: What goes where, in words: the busiest name keeps its notes.
      names.textContent = `${group.slice(1).join(", ")} into ${group[0]}`;
      names.title = names.textContent;
      const actions = rowActions([{ label: "ph:arrows-merge Merge", title: `Fold ${names.textContent}`, run: () => onMerge(group[0], group.slice(1)) }], `Actions for ${names.textContent}`);
      row.append(names, actions);
      box.appendChild(row);
    }
    if (groups.length > 3) {
      const more = document.createElement("p");
      more.className = "muted manage-suggest-more";
      more.textContent = `And ${groups.length - 3} more; merge these first.`;
      box.appendChild(more);
    }
  }

  //: The count after a name is the way to its notes: a quiet link-like button,
  //: not a pill (INBOX 466), out of the tab order (Enter on the row does it).
  function manageCountButton(count, onShow) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "manage-cat-count";
    button.tabIndex = -1;
    button.textContent = String(count);
    button.title = `Show the ${nounCount(count, "note")}`;
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      onShow();
    });
    button.addEventListener("dblclick", (event) => event.stopPropagation());
    return button;
  }

  //: The end of a row, in both panels: the count after the name, then the row's ⋯, or its empty place for a row
  //: with nothing to do (Uncategorised) so the columns stay in line.
  function manageRowTail(li, main, count, onShow, items, name) {
    main.append(manageCountButton(count, onShow));
    li.appendChild(main);
    const tail = items ? kebabMenu(items, `Actions for ${name}`) : document.createElement("span");
    tail.classList.add(items ? "manage-cat-menu" : "manage-cat-spacer");
    tail.setAttribute("role", "gridcell");
    li.appendChild(tail);
    if (!items) return;
    tail.addEventListener("click", (event) => event.stopPropagation());
    tail.addEventListener("keydown", (event) => {
      event.stopPropagation();
      //: Left from the ⋯ goes back to the row's first cell, as Right came here.
      if (event.key === "ArrowLeft" && event.target === tail.querySelector(":scope > button")) {
        event.preventDefault();
        main.focus();
      }
    });
  }

  //: Both manage sheets' dialog head, built into the sheet's own: the title, its '?' beside it, and the Close moved into the icon group as a ghost icon.
  function manageSheetHead(card, helpId, about) {
    const head = card.querySelector(".sheet-head");
    if (!head) return;
    head.classList.add("dialog-head");
    const help = document.createElement("button");
    help.type = "button";
    help.className = "icon-only ghost small dialog-head-btn";
    help.setAttribute("data-help-for", helpId);
    help.setAttribute("aria-controls", helpId);
    help.setAttribute("aria-expanded", "false");
    help.title = about;
    help.setAttribute("aria-label", about);
    const icon = document.createElement("i");
    icon.className = "ph ph-question";
    icon.setAttribute("aria-hidden", "true");
    help.appendChild(icon);
    const closeButton = head.querySelector(".sheet-close");
    closeButton?.classList.add("dialog-head-btn");
    const actions = document.createElement("span");
    actions.className = "dialog-head-actions";
    if (closeButton) actions.appendChild(closeButton);
    head.querySelector(".sheet-title")?.after(help);
    head.appendChild(actions);
  }

  //: A search field says so: a leading magnifier, and a clear that shows once there is something to clear (the owner: "the filter has no search icon").
  function manageSearchField(placeholder) {
    const filter = document.createElement("input");
    filter.type = "search";
    filter.className = "search-field-input";
    filter.placeholder = placeholder;
    filter.setAttribute("aria-label", placeholder);
    const search = document.createElement("span");
    search.className = "search-field manage-cat-search";
    const glass = document.createElement("i");
    glass.className = "ph ph-magnifying-glass search-field-icon";
    glass.setAttribute("aria-hidden", "true");
    const clear = smallButton("ph:x", "Clear the filter", () => {
      filter.value = "";
      filter.dispatchEvent(new Event("input"));
      filter.focus();
    });
    clear.classList.add("manage-cat-clear", "hidden");
    search.append(glass, filter, clear);
    return { filter, search, clear };
  }

  //: The keys of a manage grid: one roving stop on the rows' first cells (`data-<kind>` names the row), Right to its ⋯, and `act` for the sheet's own keys.
  function manageRowKeys(list, state, kind, act) {
    list.addEventListener("keydown", (event) => {
      if (!event.target.matches?.(".manage-cat-main")) return;
      const row = event.target.closest(`[data-${kind}]`);
      if (!row) return;
      const rows = [...list.querySelectorAll(".manage-cat-row")];
      const at = rows.indexOf(row);
      const move = (to) => {
        const next = rows[Math.max(0, Math.min(rows.length - 1, to))];
        if (!next) return;
        for (const r of rows) r.querySelector(":scope > .manage-cat-main").tabIndex = r === next ? 0 : -1;
        state.active = next.dataset[kind];
        next.querySelector(":scope > .manage-cat-main").focus();
        next.scrollIntoView({ block: "nearest" });
      };
      if (event.key === "ArrowDown") move(at + 1);
      else if (event.key === "ArrowUp") move(at - 1);
      else if (event.key === "Home") move(0);
      else if (event.key === "End") move(rows.length - 1);
      else if (event.key === "ArrowRight") row.querySelector(".manage-cat-menu > button")?.focus();
      else if (event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey)) row.querySelector(".manage-cat-menu > button")?.click();
      else if (!act(event.key, row.dataset[kind])) return;
      event.preventDefault();
    });
  }

  async function openTagsSheet(focusName = null) {
    const state = {
      ...tagState(await fetchTags()),
      selected: new Set(),
      active: focusName,
      filter: "",
      sort: manageStored("manage-tags-sort", "count"),
      rare: false,
      hideSuggest: false,
    };
    openSheet({
      label: "Manage tags",
      name: "tags",
      onClose: () => { tagManagerRedraw = null; },
      build: (card) => {
        card.classList.add("manage-cat-card");
        manageSheetHead(card, "manage-tags-help", "About managing tags");
        const sub = document.createElement("p");
        sub.className = "muted manage-cat-sub";
        sub.textContent = "Rename, merge or remove a tag everywhere it is used. What it was on is always kept.";
        const helpBody = helpCard("manage-tags-help", "About managing tags", "Change a tag everywhere it is used, in one go.", [
          ["Rename", "To a tag you already have, and the two become one."],
          ["Several at once", "Select them, then merge or remove."],
          ["Remove", "Takes off the tag. Your notes are kept."],
        ], "tag-manager#Rename, merge, remove");
        const tools = document.createElement("div");
        tools.className = "manage-cat-tools";
        const { filter, search, clear } = manageSearchField("Filter tags");
        tools.append(search, ...manageListControls({
          sortKey: "manage-tags-sort",
          state,
          rareLabel: "Used once",
          rareTitle: "Show only the tags on one thing",
          redraw,
        }));
        const suggest = document.createElement("div");
        suggest.className = "manage-suggest hidden";
        suggest.setAttribute("role", "region");
        suggest.setAttribute("aria-label", "Tags that look alike");
        state.suggestBox = suggest;
        const list = document.createElement("ul");
        list.className = "manage-cat-list";
        //: A grid, not a listbox (INBOX 433): each row carries its own ⋯.
        list.setAttribute("role", "grid");
        list.setAttribute("aria-multiselectable", "true");
        list.setAttribute("aria-label", "Tags");
        const footer = document.createElement("div");
        footer.className = "manage-cat-footer hidden";
        footer.setAttribute("role", "region");
        footer.setAttribute("aria-label", "Selected tags");
        const turnedDown = document.createElement("div");
        turnedDown.className = "manage-suggest hidden";
        turnedDown.setAttribute("role", "region");
        turnedDown.setAttribute("aria-label", "Tags turned down often");
        card.append(sub, helpBody, tools, manageScroll(suggest, list), footer, turnedDown);
        drawTurnedDown(turnedDown);
        initHelpToggles(card);
        function redraw() {
          drawTagRows(list, footer, state);
        }
        tagManagerRedraw = async () => {
          Object.assign(state, tagState(await fetchTags()));
          redraw();
        };
        filter.addEventListener("input", () => {
          state.filter = filter.value.trim().replace(/^#/, "").toLowerCase();
          clear.classList.toggle("hidden", !filter.value);
          redraw();
        });
        filter.addEventListener("keydown", (event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            list.querySelector(".manage-cat-main")?.focus();
          }
        });
        wireTagKeys(list, state, redraw);
        redraw();
        const start = focusName ? list.querySelector(`[data-tag="${CSS.escape(focusName)}"] > .manage-cat-main`) : null;
        requestAnimationFrame(() => (start || filter).focus());
      },
    });
  }

  //: **Learning from turn-downs, with a way back** (INBOX 781). A suggested tag
  //: discarded on several notes is offered less everywhere (`ai/tagging.py`,
  //: `TURNED_DOWN_OFTEN`); this lists those, the look-alike rows' recipe, and
  //: Offer again forgets the turn-downs so far.
  async function drawTurnedDown(box) {
    const rows = ((await apiJson("/tags/turned-down", { silent: true }).catch(() => [])) || []).filter((row) => row.damped);
    box.replaceChildren();
    box.classList.toggle("hidden", !rows.length);
    if (!rows.length) return;
    const head = document.createElement("p");
    head.className = "manage-suggest-head";
    setLabel(head, "ph:thumbs-down Turned down: offered less");
    box.appendChild(head);
    for (const { tag, notes } of rows.slice(0, 5)) {
      const row = document.createElement("div");
      row.className = "manage-suggest-row";
      const names = document.createElement("span");
      names.className = "manage-suggest-names";
      names.textContent = `${tag}, turned down on ${nounCount(notes, "note")}`;
      const again = smallButton("ph:arrow-counter-clockwise Offer again", `Suggest ${tag} as before`, async () => {
        try {
          await apiJson("/tags/turned-down/offer-again", { method: "POST", body: JSON.stringify({ tag }) });
          toast(`${tag} is suggested again.`);
        } catch (error) {
          toast(voiceLine("failed", `offer ${tag} again`, error.message), true);
        }
        drawTurnedDown(box);
      });
      again.classList.add("quiet");
      again.setAttribute("aria-label", `Offer again: ${tag}`);
      row.append(names, again);
      box.appendChild(row);
    }
  }

  //: What the manager holds: a tag nothing has itself is still a row while others are nested under it.
  function tagState({ counts, elsewhere, families, failed = false }) {
    tagsElsewhere = elsewhere;
    return { counts: { ...counts, ...families }, elsewhere, families, failed };
  }

  function drawTagRows(list, footer, state) {
    const hadFocus = list.contains(document.activeElement) ? document.activeElement.closest("[data-tag]")?.dataset.tag || null : null;
    list.replaceChildren();
    const countOf = (name) => state.counts[name] || 0;
    const recent = state.sort === "recent" ? manageRecent((entry) => entry.tags || []) : null;
    const names = manageSorted(
      Object.keys(state.counts).filter(
        (name) => (!state.filter || name.toLowerCase().includes(state.filter)) && (!state.rare || (countOf(name) === 1 && !(name in state.families)))
      ),
      state.sort,
      countOf,
      recent
    );
    for (const name of [...state.selected]) if (!(name in state.counts)) state.selected.delete(name);
    if (state.suggestBox) {
      drawManageSuggestions(state.suggestBox, {
        groups: manageLookAlikes(Object.keys(state.counts), countOf),
        nouns: "tags",
        state,
        onMerge: (into, names) =>
          runTagEdit(`Merged ${tagNamesWords(names)} into “${into}”`, "/tags/merge", { names, into },
            Object.fromEntries(names.map((name) => [name, into]))),
      });
    }
    if (!names.length) {
      const none = document.createElement("li");
      none.className = "muted manage-cat-empty";
      none.setAttribute("role", "row");
      const cell = document.createElement("span");
      cell.setAttribute("role", "gridcell");
      cell.textContent = state.failed
        ? voiceLine("failed", "read your tags")
        : state.filter
          ? "No tag matches that."
          : state.rare
            ? "Every tag is on more than one thing."
            : `No tags yet. Add some to a note, or let ${aiNameNow()} suggest them as you write.`;
      none.appendChild(cell);
      list.appendChild(none);
    }
    const current = names.includes(hadFocus || state.active) ? hadFocus || state.active : names[0];
    for (const name of names) {
      const count = state.counts[name];
      const li = document.createElement("li");
      li.className = "manage-cat-row";
      li.dataset.tag = name;
      li.setAttribute("role", "row");
      li.setAttribute("aria-selected", String(state.selected.has(name)));
      const main = document.createElement("span");
      main.className = "manage-cat-main";
      main.setAttribute("role", "gridcell");
      main.tabIndex = name === current ? 0 : -1;
      main.setAttribute("aria-label", `${name}, ${tagThingsWord(count, state.elsewhere[name])}${name in state.families ? ", with the tags under it" : ""}`);
      const glyph = document.createElement("i");
      glyph.className = "ph ph-hash manage-tag-glyph";
      glyph.setAttribute("aria-hidden", "true");
      const label = document.createElement("span");
      label.className = "manage-cat-name";
      label.textContent = `${name} `;
      label.title = name;
      main.append(glyph, label);
      manageRowTail(li, main, count, () => showTagNotes(name), tagMenuItems(name), name);
      //: A click selects (Ctrl or Shift adds); a double click shows the notes.
      li.addEventListener("click", (event) => {
        if (!(event.ctrlKey || event.metaKey || event.shiftKey)) {
          const only = state.selected.size === 1 && state.selected.has(name);
          state.selected.clear();
          if (!only) state.selected.add(name);
        } else if (state.selected.has(name)) state.selected.delete(name);
        else state.selected.add(name);
        state.active = name;
        drawTagRows(list, footer, state);
        list.querySelector(`[data-tag="${CSS.escape(name)}"] > .manage-cat-main`)?.focus();
      });
      li.addEventListener("dblclick", () => showTagNotes(name));
      list.appendChild(li);
    }
    if (hadFocus) list.querySelector(`[data-tag="${CSS.escape(hadFocus)}"] > .manage-cat-main`)?.focus();
    drawTagFooter(footer, state, () => drawTagRows(list, footer, state));
  }

  function wireTagKeys(list, state, redraw) {
    manageRowKeys(list, state, "tag", (key, name) => {
      if (key === " ") {
        if (state.selected.has(name)) state.selected.delete(name);
        else state.selected.add(name);
        redraw();
      } else if (key === "Enter") showTagNotes(name);
      else if (key === "F2") renameTagEverywhere(name);
      else if (key === "Delete" || key === "Backspace") removeTagsEverywhere([name]);
      else return false;
      return true;
    });
  }

  function drawTagFooter(footer, state, redraw) {
    footer.replaceChildren();
    const names = [...state.selected].filter((name) => name in state.counts);
    footer.classList.toggle("hidden", names.length === 0);
    if (!names.length) return;
    const label = document.createElement("span");
    label.className = "manage-cat-footer-label";
    label.textContent = `${names.length} selected`;
    const clear = smallButton("Clear", "Clear the selection", () => {
      state.selected.clear();
      redraw();
    });
    const remove = smallButton("ph:trash Remove…", "Take the selected tags off everything", async () => {
      await removeTagsEverywhere(names);
      state.selected.clear();
      redraw();
    });
    const merge = smallButton("ph:arrows-merge Merge into…", "Fold the selected tags into one tag", async () => {
      await mergeTagsInto(names);
      state.selected.clear();
      redraw();
    }, false);
    footer.append(label, clear, remove, merge);
  }

  //: One property on every selected note, one Undo (L-world-class-128): the
  //: selection bar's "Set a property", lazy beside the bulk tag dialog.
  async function openBulkProperty(ids) {
    const typed = ids.length && await promptDialog(`name: value for ${batchNoun(ids)} (no value removes it)`, "", { confirmLabel: "Set" });
    const [name, value] = String(typed || "").split(/:(.*)/s).map((s) => (s || "").trim());
    if (!typed || !name || !typed.includes(":")) return typed && toast("Write it as name: value.", "info");
    //: Each note's earlier value of this one key, so Undo and Redo touch only
    //: `name` and keep what was changed elsewhere since (review 5907752577).
    //: A note whose read fails throws, so it is not changed and has no Undo.
    const before = new Map();
    const props = (id, body) => apiJson(`/entries/${id}/properties`, body && { method: "PUT", body: JSON.stringify({ properties: body }) });
    const setOne = async (id, to) => {
      const had = (await props(id)).properties || {};
      const { [name]: _, ...next } = had;
      await props(id, to ? { ...next, [name]: to } : next);
      return had;
    };
    await batchEach((done) => `${value ? "Set" : "Cleared"} ${name} on ${batchNoun(done)}`, ids, async (id) => {
      const had = await setOne(id, value);
      if (!before.has(id)) before.set(id, had[name]);
    }, (id) => setOne(id, before.get(id)));
  }

  //: **Tags for the selected notes** (INBOX 447 (4)): one dialog, one action.
  //: Tags to add (typed, with the tag list under the field) and tags to take
  //: off (a tick each, with how many of the notes carry it), applied together
  //: by `POST /tags/bulk` in one transaction, with one Undo.
  function openBulkTags(ids) {
    const noteIds = (Array.isArray(ids) ? ids : [ids]).map(Number).filter(Boolean);
    if (!noteIds.length) return;
    const held = new Map();
    for (const id of noteIds) {
      for (const tag of allEntries.find((e) => e.id === id)?.tags || []) {
        const key = tag.toLowerCase();
        const have = held.get(key) || { name: tag, count: 0 };
        have.count += 1;
        held.set(key, have);
      }
    }
    const present = [...held.values()].sort((a, b) => b.count - a.count || compareCategoryNames(a.name, b.name));
    tagChangeSheet({
      label: `Tags for ${tagNotesWord(noteIds.length)}`,
      sub: "Add tags to every selected note, take tags off them, or both. One Undo covers all of it.",
      name: "bulk-tags",
      empty: "None of these notes has a tag yet.",
      total: noteIds.length,
      present,
      apply: (added, removed, message) => runTagEdit(message, "/tags/bulk", { ids: noteIds, add: added, remove: removed }),
      //: After the sheet has closed, so where `exitSelectMode` puts the keyboard is where it stays.
      after: () => selectMode && exitSelectMode(),
    });
  }
  //: **Add tags to many things, take tags off them** (INBOX 447 (4)): one dialog
  //: for notes (below) and for the Library's files, documents and recordings
  //: (library-bulk.js). `apply` writes both lists and says whether it saved.
  function tagChangeSheet({ label, sub, name, empty, total, present, apply: save, after }) {
    openSheet({
      label,
      sub,
      name,
      build: (card, close) => {
        const form = document.createElement("form");
        form.className = "manage-split";
        const addLabel = document.createElement("label");
        addLabel.className = "bulk-tags-field";
        const addWord = document.createElement("span");
        addWord.textContent = "Add to all";
        const add = document.createElement("input");
        add.type = "text";
        add.placeholder = "Tags, separated by commas";
        add.autocomplete = "off";
        add.maxLength = 600;
        addLabel.append(addWord, add);
        //: The tag list under the field (tag-suggest.js, lazy).
        for (const type of ["focusin", "input", "click"]) add.addEventListener(type, () => openTagSuggest(add));
        const group = document.createElement("fieldset");
        group.className = "bulk-tags-remove";
        const legend = document.createElement("legend");
        legend.textContent = "Remove from all";
        group.appendChild(legend);
        const boxes = new Map();
        if (!present.length) {
          const none = document.createElement("p");
          none.className = "muted";
          none.textContent = empty;
          group.appendChild(none);
        }
        const list = document.createElement("div");
        list.className = "sheet-list manage-split-list";
        for (const tag of present) {
          const row = document.createElement("label");
          row.className = "checkbox-label manage-split-note";
          const box = document.createElement("input");
          box.type = "checkbox";
          boxes.set(tag.name, box);
          const text = document.createElement("span");
          text.className = "manage-split-text";
          text.textContent = `#${tag.name}`;
          const on = document.createElement("span");
          on.className = "muted";
          on.textContent = tag.count === total ? "all of them" : `${tag.count} of ${total}`;
          row.append(box, text, on);
          list.appendChild(row);
        }
        if (present.length) group.appendChild(list);
        const actions = document.createElement("div");
        actions.className = "row confirm-actions";
        const cancel = smallButton("Cancel", "Close without changing any tags", () => close());
        cancel.type = "button";
        const apply = document.createElement("button");
        apply.type = "submit";
        apply.className = "small";
        apply.textContent = "Apply";
        actions.append(cancel, apply);
        form.append(addLabel, group, actions);
        form.addEventListener("submit", async (event) => {
          event.preventDefault();
          //: Split on commas as the edit form does (INBOX 432), kept once.
          const added = [...new Set(add.value.split(",").map((t) => t.trim().replace(/^#/, "")).filter(Boolean))];
          const removed = [...boxes].filter(([, box]) => box.checked).map(([tag]) => tag);
          if (!added.length && !removed.length) return toast("Type a tag to add, or tick one to remove.", "info");
          if (apply.disabled) return;
          setBusy(apply, true);
          const parts = [];
          if (added.length) parts.push(`Added ${tagNamesWords(added)}`);
          if (removed.length) parts.push(`${added.length ? "removed" : "Removed"} ${tagNamesWords(removed)}`);
          const saved = await save(added, removed, parts.join("; "));
          setBusy(apply, false);
          if (!saved) return;
          close();
          after?.();
        });
        card.appendChild(form);
        setTimeout(() => add.focus(), 0);
      },
    });
  }
  Object.assign(window, { manageListControls, manageRecent, manageRowKeys, manageRowTail, manageScroll, manageSearchField, manageSheetHead, manageSorted, manageStored });
  Object.assign(window, { openBulkProperty, openBulkTags, openTagsSheet, removeTagFromNote, removeTagsEverywhere, renameTagEverywhere });
  Object.assign(window, { runTagEdit, tagChangeSheet });
})();
