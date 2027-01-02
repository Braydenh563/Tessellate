(() => {
  // tag-suggest.js: the tag list under a tags field (INBOX 435), loaded on the
  // first focus of one (lazy-entries.js `LAZY_MODULES.tagSuggest`).
  //
  // It replaces a native `<datalist>`. The owner, with a screenshot of
  // Capture: "the dropdown arrow on the tags row in the capture subtab is not
  // aligned vertically and the popup is awkwardly sized". Both were the
  // browser's: Chromium draws the arrow and a list of its own size, and takes
  // none of the app's styles. This is the rich picker's row (DESIGN.md, "a
  // suggest list"), sized to the field and placed under it, and it knows what
  // a datalist cannot: the field holds a comma-separated list, so it completes
  // the tag being typed after the last comma and leaves out the ones already
  // there, and each row says how many notes use the tag.
  //
  // Keys, the field keeping the focus throughout (a combobox): Down and Up move
  // the lit row, Enter or Tab takes it, Escape closes. A press takes a row too.

  //: What the list offers: the tags, or a caller's own names (a new meeting's Who, the people). `load` answers
  //: `{ name: what its row says beside it }`.
  const TAGS = { load: () => apiJson("/tags", { silent: true, cacheMs: 30000 }), named: "Tags you have used", glyph: "ph:hash", about: (count) => nounCount(count, "note") };
  let tagSuggest = null;

  function tagSuggestToken(input) {
    const value = input.value;
    const cut = value.lastIndexOf(",");
    return { head: cut === -1 ? "" : value.slice(0, cut + 1), token: value.slice(cut + 1).trim() };
  }

  function closeTagSuggest() {
    if (!tagSuggest) return;
    const { input, box, onInput, onKey, onBlur, onWindow, stopResize } = tagSuggest;
    input.removeEventListener("input", onInput);
    input.removeEventListener("keydown", onKey, true);
    input.removeEventListener("blur", onBlur);
    stopResize();
    window.removeEventListener("scroll", onWindow, true);
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    box.remove();
    tagSuggest = null;
  }

  //: The Save buttons of the forms that have a tags field: Capture's, the graph
  //: card's, and whatever marks itself `data-keep-clear` (the note's edit form).
  const TAG_SUGGEST_KEEPS = "#save-btn, #graph-popup-save, [data-keep-clear]";

  function placeTagSuggest() {
    const { input, box } = tagSuggest;
    const field = input.getBoundingClientRect();
    const left = Math.max(8, field.left);
    const width = Math.min(field.width, window.innerWidth - 16);
    //: **Never over Save** (L-ui-modernisation-6602): the list opened under the
    //: field and over "Save changes" on a phone, so the press took a tag. A
    //: Save below is the floor, one above the ceiling.
    const saves = [...document.querySelectorAll(TAG_SUGGEST_KEEPS)]
      .map((button) => button.getBoundingClientRect())
      .filter((r) => r.width && r.right > left && r.left < left + width);
    const floor = Math.min(window.innerHeight, ...saves.filter((r) => r.top >= field.bottom).map((r) => r.top));
    const ceil = Math.max(0, ...saves.filter((r) => r.bottom <= field.top).map((r) => r.bottom));
    const room = { below: floor - field.bottom, above: field.top - ceil };
    box.style.left = `${left}px`;
    box.style.width = `${Math.min(field.width, window.innerWidth - 16)}px`;
    //: Below when it fits, above when the field is near the window's foot or
    //: Save is just under it, never over the field itself.
    if (room.below >= 180 || room.below >= room.above) {
      box.style.top = `${field.bottom + 4}px`;
      box.style.bottom = "auto";
      box.style.maxHeight = `${Math.max(44, Math.min(280, room.below - 8))}px`;
    } else {
      box.style.top = "auto";
      box.style.bottom = `${window.innerHeight - field.top + 4}px`;
      box.style.maxHeight = `${Math.max(44, Math.min(280, room.above - 8))}px`;
    }
  }

  function fillTagSuggest() {
    const { input, list, counts, source } = tagSuggest;
    const { token } = tagSuggestToken(input);
    //: A tag just taken or entered in the note form: shut until the next key.
    if (!token && input.dataset.tagged) {
      tagSuggest.box.classList.add("hidden");
      input.setAttribute("aria-expanded", "false");
      return;
    }
    //: A chip field's tags (`tagChipsField`) are not in its input: they are not offered again.
    const have = new Set([...input.value.split(","), ...(input.heldTags?.() || [])].map((t) => t.trim().toLowerCase()).filter(Boolean));
    const wanted = token.toLowerCase().replace(/^#/, "");
    const names = Object.keys(counts).filter((tag) => {
      const lower = tag.toLowerCase();
      if (have.has(lower) && lower !== wanted) return false;
      return !wanted || lower.includes(wanted);
    });
    //: People are not listed at a press: a name is typed.
    if (!wanted && source !== TAGS) names.length = 0;
    //: Starts-with first, then contains, each most used first (the route's
    //: own order).
    names.sort((a, b) => Number(!a.toLowerCase().startsWith(wanted)) - Number(!b.toLowerCase().startsWith(wanted)));
    //: **Nothing typed: the tags the note says first** (WORLD_CLASS 23, the
    //: "Study" bug). An empty field listed the most used tags first, so
    //: "study" and "university" headed the list on every note whatever it was
    //: about; a tag whose words are in the note's text now leads, and says so.
    const said = wanted ? new Set() : tagSuggestSaid(input, names);
    if (said.size) names.sort((a, b) => Number(!said.has(a)) - Number(!said.has(b)));
    const rows = names.slice(0, 40).map((tag, i) => {
      const row = richPickerRow({
        icon: source.glyph,
        label: tag,
        about: `${source.about(counts[tag])}${said.has(tag) ? ", in this note" : ""}`,
        query: wanted,
        id: `tag-suggest-${i}`,
      });
      row.dataset.tag = tag;
      //: Pointing lights the row, as the arrow keys do (INBOX 441: "no
      //: changing hover states for this dropdown menu"): one lit row, whichever
      //: way it was reached, so Enter takes what the pointer is on.
      row.addEventListener("pointermove", () => {
        if (!tagSuggest || tagSuggest.active === i) return;
        tagSuggest.active = i;
        tagSuggest.moved = true;
        richPickerSetActive(list, rows, i);
        input.setAttribute("aria-activedescendant", row.id);
      });
      row.addEventListener("pointerdown", (event) => {
        event.preventDefault(); // keep the focus in the field
        takeTagSuggest(tag);
      });
      return row;
    });
    list.replaceChildren(...rows);
    tagSuggest.rows = rows;
    tagSuggest.moved = false;
    tagSuggest.active = rows.length ? 0 : -1;
    richPickerSetActive(list, rows, tagSuggest.active);
    input.setAttribute("aria-activedescendant", rows.length ? rows[0].id : "");
    tagSuggest.box.classList.toggle("hidden", !rows.length);
    input.setAttribute("aria-expanded", String(rows.length > 0));
    if (rows.length) placeTagSuggest();
  }

  //: The tags among `names` whose every word is in the note this field
  //: belongs to: Capture's box, the edit form's, or the graph card's.
  function tagSuggestSaid(input, names) {
    const box = input.id === "entry-tags" ? document.getElementById("entry-content") : input.closest(".graph-popup, form, .card, li")?.querySelector("textarea");
    const words = new Set((box?.value || "").toLowerCase().match(/[a-z0-9]+/g) || []);
    if (!words.size) return new Set();
    const has = (word) => words.has(word) || words.has(`${word}s`) || (word.endsWith("s") && words.has(word.slice(0, -1)));
    return new Set(names.filter((tag) => {
      const parts = tag.toLowerCase().match(/[a-z0-9]+/g) || [];
      return parts.length > 0 && parts.every(has);
    }));
  }

  function takeTagSuggest(tag) {
    const { input } = tagSuggest;
    const { head } = tagSuggestToken(input);
    input.value = `${head}${head ? " " : ""}${tag}, `;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.setSelectionRange(input.value.length, input.value.length);
  }

  //: The entry point (app.js `LAZY_ENTRY_POINTS.tagSuggest`): opens the list
  //: under `input`, or refreshes it when it is already open there.
  //: The open waiting for the tags: its field, the field's text then, and
  //: whether it was typed in meanwhile (one object, not a second top-level
  //: flag).
  let tagSuggestOpening = null;

  async function openTagSuggest(input, source = TAGS) {
    if (tagSuggest && tagSuggest.input === input) return fillTagSuggest();
    //: A press fires focusin and click together: one open at a time, or the
    //: second orphaned the first's list where Escape could not reach it.
    if (tagSuggestOpening?.input === input) {
      //: Typed in, not only pressed: the click of that same press is no change.
      if (input.value !== tagSuggestOpening.value) tagSuggestOpening.typed = true;
      return;
    }
    closeTagSuggest();
    const opening = (tagSuggestOpening = { input, value: input.value, typed: false });
    const counts = await source.load().catch(() => null);
    tagSuggestOpening = null;
    if (!counts || !Object.keys(counts).length || document.activeElement !== input || tagSuggest) return;
    //: **Late is not now.** The first open waits for this file and for the
    //: tags. When they came after a tag was typed and entered (the field
    //: emptied again), the list opened then with every tag in it, over the
    //: note form's Save, and a press meant for Save took a tag nobody chose
    //: (tests-e2e/specs/notes.spec.js). `typed` sees the typing while the tags
    //: were fetched; the form's `data-tagged` sees a tag entered before this
    //: file arrived. Typing again, or a press in the field, opens it as before.
    if (!tagSuggestToken(input).token && (opening.typed || input.dataset.tagged)) return;
    const box = document.createElement("div");
    box.className = "tag-suggest card glass hidden";
    const list = document.createElement("ul");
    list.className = "rich-picker-list";
    list.setAttribute("role", "listbox");
    list.id = "tag-suggest-list";
    list.setAttribute("aria-label", source.named);
    box.appendChild(list);
    document.body.appendChild(box);
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", list.id);
    const onInput = () => tagSuggest && fillTagSuggest();
    const onKey = (event) => {
      const state = tagSuggest;
      if (!state || state.box.classList.contains("hidden")) return;
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (step) {
        event.preventDefault();
        state.active = (state.active + step + state.rows.length) % state.rows.length;
        state.moved = true;
        const lit = richPickerSetActive(state.list, state.rows, state.active);
        input.setAttribute("aria-activedescendant", lit?.id || "");
        lit?.scrollIntoView({ block: "nearest" });
      } else if ((event.key === "Enter" || event.key === "Tab") && state.active >= 0 && (state.moved || tagSuggestToken(input).token)) {
        //: Enter or Tab takes the lit row once something is typed or a row was
        //: chosen with the keys or the pointer; Enter on an untouched list
        //: still does what the field's own Enter does.
        event.preventDefault();
        event.stopPropagation();
        takeTagSuggest(state.rows[state.active].dataset.tag);
      } else if (event.key === "Enter") {
        //: Nothing typed or chosen: Enter (a phone keyboard's Done) is finished
        //: with the field, so the list goes; typing opens it again.
        closeTagSuggest();
      } else if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        closeTagSuggest();
      }
    };
    const onBlur = () => closeTagSuggest();
    const onWindow = () => tagSuggest && placeTagSuggest();
    input.addEventListener("input", onInput);
    input.addEventListener("keydown", onKey, true);
    input.addEventListener("blur", onBlur);
    const stopResize = onViewportResize({ write: onWindow }); // the one resize phase (prefs.js)
    window.addEventListener("scroll", onWindow, true);
    tagSuggest = { source, stopResize, input, box, list, counts, rows: [], active: -1, moved: false, onInput, onKey, onBlur, onWindow };
    fillTagSuggest();
  }

  //: **Take, discard or restore a suggested tag** (INBOX 440), moved here from
  //: note-cards.js for the boot gzip ratchet (`answerTags` fetches this file).
  //: The list redraws from the server's answer, so the card and every other
  //: view agree. A tag turned down says so with an Undo (the owner, 2026-10-10:
  //: "if I click the not about [this tag], don't show this again, is there a
  //: way to undo it or see the list"); the list is the note's edit form's
  //: "Not suggested" line (note-edit-panels.js).
  async function answerSuggestedTags(entry, body) {
    try {
      const wasTags = [...(entry.tags || [])];
      await apiJson(`/entries/${entry.id}/suggested-tags`, { method: "POST", body: JSON.stringify(body) });
      await refreshEntries([entry.id]);
      const tag = (body.take || body.discard || body.restore || [])[0];
      //: Each answer is a step on the stack (INBOX 898); its undo and redo post
      //: the opposite answer directly, so they do not push steps of their own.
      const post = (answer) => () => apiJson(`/entries/${entry.id}/suggested-tags`, { method: "POST", body: JSON.stringify(answer) }).then(() => refreshEntries([entry.id]));
      if (body.mute === true) {
        offerUndo("Turned off tag suggestions for a note", "Won't suggest tags for this note.", post({ mute: false }), post(body), { record: false });
      } else if (body.mute === false) {
        toast("Tags can be suggested for this note again.");
      } else if (body.take) {
        pushEntryPutUndo(entry.id, `Tagged a note #${tag}`, { tags: wasTags }, { tags: [...new Set([...wasTags, ...body.take])] });
        toast(voiceLine("done", `Tagged #${tag}`));
      } else if (body.restore) {
        pushUndo(`Allowed #${tag} to be suggested again`, post({ discard: body.restore }), post(body));
        toast(`#${tag} can be suggested for this note again.`);
      } else {
        offerUndo(`Turned down #${tag}`, `Won't suggest #${tag} for this note again.`, post({ restore: [tag] }), post(body), { record: false });
      }
    } catch (error) {
      toast(error.message || voiceLine("failed", "change the tags"), true);
    }
  }

  //: **The "+ Tag" chip's popover** (brief 89, the owner: "should add tags show
  //: for notes with 0-2/3 tags on them?? with suggested tags as well?? and also
  //: an option for dont suggest tags for this note"). Up to three suggested tags
  //: as one-click chips above the field (the ones kept on the note first, then
  //: the notebook's own ranking from `/entries/suggest-tags`), the field, and a
  //: menu that turns suggestions off for this note and back on. A private note
  //: gets no live suggestions: they would be derived from its text.
  let noteTagPop = null;

  function closeNoteTagPopover({ restoreFocus = false } = {}) {
    if (!noteTagPop) return;
    const { panel, anchor, outside, entryId } = noteTagPop;
    document.removeEventListener("pointerdown", outside, true);
    closeHelpPopovers();
    closeActionMenus();
    panel.remove();
    anchor.setAttribute("aria-expanded", "false");
    noteTagPop = null;
    if (restoreFocus) noteTagFocusTarget(anchor, entryId)?.focus({ preventScroll: true });
  }

  //: Where focus goes when the popover closes. A list re-render under an open
  //: popover replaces the "+ Tag" chip it was opened from, and focus then fell to
  //: the body: the chip the new card drew, else that card's tag area, else the
  //: list's heading.
  function noteTagFocusTarget(anchor, entryId) {
    if (anchor.isConnected) return anchor;
    const card = noteRowFor(entryId) || document.querySelector(`li[data-id="${CSS.escape(String(entryId))}"]`);
    const chip = card?.querySelector(".note-meta > .tag-add");
    if (chip) return chip;
    const target = card?.querySelector(".note-meta") || document.getElementById("entries-heading");
    if (target) target.tabIndex = -1;
    return target;
  }

  async function noteTagChoices(entry, { fetchMore = true } = {}) {
    if (entry.tag_suggest_off) return [];
    const have = new Set((entry.tags || []).map((t) => t.toLowerCase()));
    const gone = new Set((entry.discarded_tags || []).map((t) => t.toLowerCase()));
    const picked = [];
    const add = (tag) => {
      const key = String(tag).toLowerCase();
      if (picked.length < 3 && !have.has(key) && !gone.has(key) && !picked.some((t) => t.toLowerCase() === key)) picked.push(tag);
    };
    (entry.suggested_tags || []).forEach(add);
    if (fetchMore && picked.length < 3 && !entry.is_private && entry.content) {
      //: The model reads up to 4000 characters, so a clipped list row is read whole first (INBOX 1525).
      const text = entry.content_truncated ? (await fullEntry(entry.id).catch(() => entry)).content : entry.content;
      const more = await apiJson("/entries/suggest-tags", {
        method: "POST", silent: true, body: JSON.stringify({ content: text.slice(0, 4000), tags: entry.tags || [] }),
      }).catch((e) => console.warn("Tag suggestions were not fetched:", e.message) || null);
      for (const tag of more?.suggested_tags || []) add(tag);
      for (const [tag, why] of Object.entries(more?.suggested_tag_reasons || {})) entry.suggested_tag_reasons = { ...entry.suggested_tag_reasons, [tag]: why };
    }
    return picked;
  }

  async function openNoteTagPopover(entry, anchor) {
    if (noteTagPop?.anchor === anchor) {
      closeNoteTagPopover({ restoreFocus: true });
      return;
    }
    closeNoteTagPopover();
    //: Open at once on the suggestions already held, then top them up from the
    //: server (owner, 2026-10-12: "slow to open", "I cant click off"). Waiting
    //: for the fetch first also let a second press open a second panel that
    //: nothing tracked, so no outside click could close it.
    const choices = await noteTagChoices(entry, { fetchMore: false });
    if (!anchor.isConnected || noteTagPop) return;
    const panel = document.createElement("div");
    panel.className = "help-popover note-tag-pop";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Add tags to this note");
    const head = document.createElement("div");
    head.className = "note-tag-pop-head";
    const title = document.createElement("strong");
    title.textContent = "Add tags";
    const help = document.createElement("button");
    help.type = "button";
    help.className = "icon-only ghost small";
    help.setAttribute("data-help-for", "note-tag-pop-help");
    help.setAttribute("aria-controls", "note-tag-pop-help");
    help.setAttribute("aria-expanded", "false");
    help.setAttribute("aria-label", "About adding tags");
    help.title = "About adding tags";
    help.append(Object.assign(document.createElement("i"), { className: "ph ph-question" }));
    help.firstChild.setAttribute("aria-hidden", "true");
    const helpBody = helpCard("note-tag-pop-help", "About adding tags", "Tags help you find notes about the same thing.", [
      ["Add one", "Press a suggestion, or type your own."],
      ["No thanks", "The menu here stops suggestions for this note."],
    ], "suggested-tags#Take or turn down");
    const off = Boolean(entry.tag_suggest_off);
    const menu = kebabMenu(
      [off
        ? { label: "ph:arrow-counter-clockwise Suggest tags for this note again", title: "Show suggested tags on this note again", run: () => { closeNoteTagPopover(); answerSuggestedTags(entry, { mute: false }); } }
        : { label: "ph:bell-slash Don't suggest tags for this note", title: "Stop suggesting tags here", description: "Stop suggesting tags on this note; you can turn them back on from this menu", run: () => { closeNoteTagPopover(); answerSuggestedTags(entry, { mute: true }); } }, ...adaptPace.rows("tag")],
      "Tag suggestions for this note"
    );
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "icon-only ghost small";
    closeBtn.title = "Close (Esc)";
    closeBtn.setAttribute("aria-label", "Close");
    closeBtn.append(Object.assign(document.createElement("i"), { className: "ph ph-x" }));
    closeBtn.firstChild.setAttribute("aria-hidden", "true");
    closeBtn.addEventListener("click", () => closeNoteTagPopover({ restoreFocus: true }));
    head.append(title, help, menu, closeBtn);
    panel.append(head, helpBody);
    const suggestions = document.createElement("div");
    suggestions.className = "note-tag-pop-suggested";
    suggestions.setAttribute("role", "group");
    suggestions.setAttribute("aria-label", "Suggested tags");
    if (off) {
      suggestions.append(Object.assign(document.createElement("p"), { className: "muted note-tag-pop-line", textContent: "Suggestions are off for this note." }));
    } else if (choices.length) {
      for (const tag of choices) {
        const reason = entry.suggested_tag_reasons?.[tag];
        const pick = chip(`ph:plus ${tag}`, "tag suggested-tag", () => {
          closeNoteTagPopover();
          answerSuggestedTags(entry, { take: [tag] });
        });
        pick.title = reason ? `Add #${tag}. ${reason}` : `Add #${tag}`;
        suggestions.append(pick);
      }
    } else {
      suggestions.append(Object.assign(document.createElement("p"), { className: "muted note-tag-pop-line", textContent: "No suggestions for this note yet." }));
    }
    const input = document.createElement("input");
    input.type = "text";
    input.className = "note-tag-pop-input";
    input.placeholder = "Type a tag and press Enter";
    input.setAttribute("aria-label", "New tag");
    input.autocomplete = "off";
    input.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Escape") {
        event.preventDefault();
        closeNoteTagPopover({ restoreFocus: true });
      } else if (event.key === "Enter") {
        event.preventDefault();
        const typed = input.value.split(",").map((t) => t.replace(/^#/, "").trim()).filter(Boolean);
        if (!typed.length) return;
        closeNoteTagPopover();
        answerSuggestedTags(entry, { take: typed });
      }
    });
    panel.append(suggestions, input);
    const outside = (event) => {
      const t = event.target;
      if (panel.contains(t) || anchor.contains(t) || t.closest?.(".help-popover, .action-menu, .sheet-overlay")) return;
      closeNoteTagPopover();
    };
    panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !event.defaultPrevented) {
        event.stopPropagation();
        closeNoteTagPopover({ restoreFocus: true });
      }
    });
    document.addEventListener("pointerdown", outside, true);
    document.body.appendChild(panel);
    //: A redraw that replaced the chip closes it (L-ui-modernisation-1363).
    new IntersectionObserver(() => anchor.isConnected || closeNoteTagPopover({ restoreFocus: true })).observe(anchor);
    noteTagPop = { panel, anchor, outside, entryId: entry.id };
    anchor.setAttribute("aria-expanded", "true");
    wireHelpPopover(help, helpBody);
    placeHelpPopover(panel, anchor);
    input.focus({ preventScroll: true });
    if (!off && choices.length < 3 && !entry.is_private && entry.content) {
      const mine = noteTagPop;
      noteTagChoices(entry).then((more) => {
        if (noteTagPop !== mine) return;
        //: A list re-render (a search settling, a filter) can replace the card
        //: while the top-up is in flight. Its "+ Tag" is then detached and
        //: measures as an all-zero rect, which `placeHelpPopover` turns into the
        //: window's corner (INBOX 1620): close instead of re-placing.
        if (!anchor.isConnected) { closeNoteTagPopover(); return; }
        if (more.length <= choices.length) return;
        suggestions.replaceChildren();
        for (const tag of more) {
          const reason = entry.suggested_tag_reasons?.[tag];
          const pick = chip(`ph:plus ${tag}`, "tag suggested-tag", () => {
            closeNoteTagPopover();
            answerSuggestedTags(entry, { take: [tag] });
          });
          pick.title = reason ? `Add #${tag}. ${reason}` : `Add #${tag}`;
          suggestions.append(pick);
        }
        placeHelpPopover(panel, anchor);
      }).catch(() => {});
    }
  }
  //: Tag a note: one PUT, one toast, one undo. True when it took.
  async function addTagTo(entry, tag) {
    if (!tag || entry.tags.includes(tag)) return false;
    try {
      await api(`/entries/${entry.id}`, { method: "PUT", body: JSON.stringify({ tags: [...entry.tags, tag] }) });
      pushEntryPutUndo(entry.id, `Tagged a note “${tag}”`, { tags: [...entry.tags] }, { tags: [...entry.tags, tag] });
      toast(voiceLine("done", `Tagged “${tag}”`));
      refreshEntries([entry.id]);
      return true;
    } catch (error) {
      toast(error.message, true);
      return false;
    }
  }

  function renderReevaluateResult(entry, wrap) {
    const data = inlineAction.data;
    const head = document.createElement("p");
    head.className = "muted";
    head.textContent = data.recategorised_to
      ? `Read again, and moved to “${data.recategorised_to}”.`
      : `Read again: it stays in “${entry.category}”.`;
    wrap.appendChild(head);

    // Drop suggestions the user already applied (the card re-renders after each).
    const haveTags = new Set(entry.tags);
    const linkedIds = new Set((entry.links || []).map((l) => l.entry_id));
    const tags = (data.suggested_tags || []).filter((t) => !haveTags.has(t));
    const links = (data.suggested_links || []).filter((l) => !linkedIds.has(l.id));

    if (tags.length) {
      const tagRow = document.createElement("div");
      tagRow.className = "recent";
      const label = document.createElement("span");
      label.className = "muted";
      label.textContent = "Add tags:";
      tagRow.appendChild(label);
      for (const tag of tags) {
        const tagChip = chip(`ph:plus ${tag}`, "tag", async () => {
          if (await addTagTo(entry, tag)) tagChip.remove();
        });
        tagChip.title = data.suggested_tag_reasons?.[tag] || `Add the “${tag}” tag`;
        tagRow.appendChild(tagChip);
      }
      wrap.appendChild(tagRow);
    }

    if (links.length) {
      const label = document.createElement("p");
      label.className = "muted";
      label.textContent = "Link to related notes:";
      wrap.appendChild(label);
      for (const link of links) {
        const row = document.createElement("div");
        row.className = "row space-between reevaluate-link";
        const preview = document.createElement("span");
        renderInlineMarkdown(preview, link.preview, [], true);
        row.appendChild(preview);
        row.appendChild(
          smallButton("ph:link Link", "Link these two notes", async () => {
            try {
              const updated = await apiJson(`/entries/${entry.id}/links`, {
                method: "POST",
                body: JSON.stringify({ target_id: link.id }),
              });
              row.remove();
              toast("Notes linked.");
              refreshEntries([entry.id, link.id]);
              let liveLinkId = updated.links.find((l) => l.entry_id === link.id)?.link_id;
              pushUndo(
                "Linked two notes",
                async () => {
                  if (liveLinkId == null) return;
                  await api(`/entries/${entry.id}/links/${liveLinkId}`, { method: "DELETE" });
                  await refreshEntries([entry.id, link.id]);
                },
                async () => {
                  const redone = await apiJson(`/entries/${entry.id}/links`, {
                    method: "POST",
                    body: JSON.stringify({ target_id: link.id }),
                  });
                  liveLinkId = redone.links.find((l) => l.entry_id === link.id)?.link_id ?? liveLinkId;
                  await refreshEntries([entry.id, link.id]);
                }
              );
            } catch (error) {
              toast(error.message, true);
            }
          })
        );
        wrap.appendChild(row);
      }
    }

    //: Where else the note could live, with the reason on hover (owner,
    //: 2026-10-17: Tag with Atlas offered only links). One tap moves it, the
    //: same call and undo as the batch bar's Move to.
    const categories = (data.suggested_categories || []).filter((c) => c.name !== entry.category);
    if (categories.length) {
      const catRow = document.createElement("div");
      catRow.className = "recent";
      const catLabel = document.createElement("span");
      catLabel.className = "muted";
      catLabel.textContent = "Could also go in:";
      catRow.appendChild(catLabel);
      for (const option of categories) {
        const catChip = chip(option.name, "tag", async () => {
          await moveNotesToCategory([entry.id], option.name);
          inlineAction = null;
          renderEntries();
        });
        paintCategoryDot(catChip, option.name);
        catChip.title = option.why || `Move this note to “${option.name}”`;
        catRow.appendChild(catChip);
      }
      wrap.appendChild(catRow);
    }

    if (!tags.length && !links.length && !categories.length) {
      const none = document.createElement("p");
      none.className = "muted empty-line";
      none.textContent = "No new tags, links or categories to suggest right now.";
      wrap.appendChild(none);
    } else if (!tags.length) {
      const noTags = document.createElement("p");
      noTags.className = "muted empty-line";
      noTags.textContent = "No tags to suggest for this one.";
      wrap.appendChild(noTags);
    }

    //: A field of one's own, always: the suggestions can come back empty and
    //: the person still wants to tag the note from here.
    const own = document.createElement("form");
    own.className = "row";
    const ownInput = document.createElement("input");
    ownInput.placeholder = "Add a tag of your own";
    ownInput.setAttribute("aria-label", "Add a tag of your own");
    own.append(ownInput, smallButton("Add", "Add this tag to the note", () => {}));
    own.lastChild.type = "submit";
    own.addEventListener("submit", (event) => {
      event.preventDefault();
      addTagTo(entry, ownInput.value.trim().replace(/^#/, ""));
    });
    wrap.appendChild(own);

    wrap.appendChild(
      smallButton("Done", "Close", () => {
        inlineAction = null;
        renderEntries();
      })
    );
  }

  //: What other files call; the rest is this file's own.
  Object.assign(window, { answerSuggestedTags, openNoteTagPopover, openTagSuggest, renderReevaluateResult });
})();
