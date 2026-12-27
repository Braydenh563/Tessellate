(() => {
  // entry-card.js: a note's card (`entryItem`: the row's text, facts line, tag chips,
  // actions, meeting glance and every control on it), with `tagAddChipKind` and
  // `meetingGlance` that only it reads. Moved out of note-cards.js on 2026-11-01
  // for the boot gzip budget (tests/test_static_compression.py, audit row 21).
  // Lazy (bundle `entryCard`, lazy-entries.js): `renderEntries` (notes-list.js)
  // waits for it and draws once it is in, the phone's note page and a document's
  // embedded note wait the same way, and the bundles that carry answer-kit.js list
  // it first (`clickableResult` draws a card).

  //: Measure a card again after its text or its fold changed: a ResizeObserver only speaks on a change of size.
  function noteClampRefit(content) {
    noteClampFit.unobserve(content);
    noteClampFit.observe(content);
  }

  //: **One listener per kind on the host, not one per control per row** (L-general-507, 509: a row carried 15 and
  //: a search repaint added 865). Controls file their handlers here; the host runs them from the target outwards,
  //: stopping where one stops the event, as the browser did. A tag chip's hold rides one `wireLongPress` per host.
  const rowHandlers = new WeakMap(), rowHosts = new WeakSet();
  const ROW_EVENTS = ["click", "keydown", "change", "dragstart", "contextmenu", "remove-inline-image"];
  const rowOn = (el, type, fn) => { const kinds = rowHandlers.get(el) || {}; rowHandlers.set(el, kinds); (kinds[type] ||= []).push(fn); };
  //: A note's colour: a swatch key, or one of the person's own as the shade of it that shows in this mode.
  const noteSwatch = (colour) => CATEGORY_PALETTE[colour] || (hexRgb.six(colour) && readableTone.both(colour));

  function rowRun(event, host, type = event.type, ...rest) {
    for (let el = event.target; el; el = el === host ? null : el.parentNode) {
      for (const fn of rowHandlers.get(el)?.[type] || []) fn(event, ...rest);
      if (event.cancelBubble) return event.stopImmediatePropagation();
    }
  }
  function rowHost(host) {
    if (rowHosts.has(host)) return;
    rowHosts.add(host);
    for (const type of ROW_EVENTS) host.addEventListener(type, (event) => rowRun(event, host));
    wireLongPress(host, (event, point) => rowRun(event, host, "hold", point), { selector: "[data-row-hold]" });
  }
  //: The shared `chip` and `smallButton`, with their handlers filed on the row rather than on each control.
  const chip = (text, cls, onClick, span = window.chip(text, cls)) => !onClick ? span : (span.classList.add("chip-interactive"), span.setAttribute("role", "button"), (span.tabIndex = 0),
    rowOn(span, "click", onClick), rowOn(span, "keydown", (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onClick(e))), span);
  const smallButton = (label, title, onClick, ghost, b = window.smallButton(label, title, null, ghost)) => (onClick && rowOn(b, "click", onClick), b);

  //: Brief 89: which add-tags chip a card draws. "add" is the empty note's
  //: "Add tags" (the edit form, cursor in the tags field), "more" the quiet
  //: "+ Tag" for a note with one or two tags, or with none but suggestions
  //: showing; null from three tags up, on a board or draft, and on a read-only
  //: row (a fact only, drawn by the empty-state branch).
  const TAG_ADD_BELOW = 3;
  function tagAddChipKind(entry, options) {
    if (!options.actions || entry.is_board || entry.is_draft) return null;
    const tags = (entry.tags || []).length;
    if (tags >= TAG_ADD_BELOW) return null;
    return !tags && !(entry.suggested_tags || []).length ? "add" : "more";
  }

  //: How many notes carry a tag, counted from the notes already loaded (no request), for a
  //: tag chip's hover. Rebuilt only when the list is replaced or its length moves. A property
  //: of `tagAddChipKind`, not a new global (tests/test_global_scope_ratchet.py).
  tagAddChipKind.carrying = (tag) => {
    const memo = tagAddChipKind;
    if (memo.source !== allEntries || memo.size !== allEntries.length) {
      memo.counts = new Map();
      for (const note of allEntries) for (const name of new Set(note.tags || [])) memo.counts.set(name, (memo.counts.get(name) || 0) + 1);
      memo.source = allEntries;
      memo.size = allEntries.length;
    }
    return memo.counts.get(tag) || 0;
  };

  //: **A meeting card shows what the meeting settled, not its raw headings**
  //: (libr-1011 row 1238: `## Agenda` and `## Notes` printed as text). The four
  //: sections of `entry/meetings.py` read for one line each: the first agenda
  //: item, the decisions, and the action items not yet ticked. Null for anything
  //: that is not a meeting, so every other card is unchanged.
  const MEETING_GLANCE_SECTIONS = {
    agenda: "agenda", notes: "notes", discussion: "notes", transcript: "notes",
    decisions: "decisions", decided: "decisions",
    "action items": "actions", actions: "actions", "action points": "actions", "to do": "actions", "todo": "actions", "next steps": "actions",
  };

  const MEETING_EMPTY_ITEM = /^[ \t]*(?:(?:[-*+]|\d{1,3}[.)])[ \t]*)?(?:\[[ xX]\][ \t]*)?$/;

  //: Measure a card again after its text or its fold changed: a ResizeObserver only speaks on a change of size.
  function noteClampRefit(content) {
    noteClampFit.unobserve(content);
    noteClampFit.observe(content);
  }

  //: The first point without its time, and how many more.
  function meetingAgendaGlance([first, ...more]) {
    return first.replace(/\s*\((?:\d+ min|done|took \d+)(?:, (?:done|took \d+))*\)$/, "") + (more.length ? ` (+${more.length})` : "");
  }

  const meetingByTypeOrTag = (entry) => entry?.tags?.includes("meeting") || (entry?.properties?.type || []).some((value) => String(value).toLowerCase() === "meeting");

  function meetingGlance(entry) {
    if (!meetingByTypeOrTag(entry)) return null;
    const sections = { agenda: [], decisions: [], actions: [] };
    let current = "";
    for (const line of stripFrontmatter(entry.content || "").split("\n")) {
      const heading = /^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$/.exec(line);
      if (heading) {
        current = MEETING_GLANCE_SECTIONS[heading[1].toLowerCase()] || "";
        continue;
      }
      //: A bare "- " or "- [ ] " is a list's blank placeholder, not a decision or an action.
      if (current && sections[current] && !MEETING_EMPTY_ITEM.test(line)) sections[current].push(line);
    }
    const plain = (line) => line.replace(/^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(?:\[[ xX]\][ \t]*)?/, "").trim();
    const rows = [];
    //: When and who from the note's own properties (L662), above what was settled.
    const when = String(entry.properties?.date?.[0] || "").trim();
    const day = when ? new Date(when.replace(" ", "T")) : null;
    if (when) {
      const said = day && !Number.isNaN(day.getTime())
        ? clockOptions.day(day, { weekday: "short", day: "numeric", month: "short" })
          + (/\d:\d/.test(when) ? `, ${day.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", ...clockOptions() })}` : "")
        : when;
      rows.push({ label: "When", text: said });
    }
    const whenRow = rows.length;
    const who = (entry.properties?.attendees || []).map((name) => String(name).trim()).filter(Boolean);
    const withWho = [...thingKind.people(who.slice(0, 3)), ...(who.length > 3 ? [` and ${who.length - 3} more`] : [])];
    //: One line for both, so a card grows by one row, not two.
    if (who.length && whenRow) rows[0].text = [`${rows[0].text} · with `, ...withWho];
    else if (who.length) rows.push({ label: "With", text: withWho });
    const framed = rows.length;
    if (sections.agenda.length) rows.push({ label: "Agenda", text: meetingAgendaGlance(sections.agenda.map(plain)) });
    if (sections.decisions.length) rows.push({ label: "Decisions", text: `${sections.decisions.length}: ${plain(sections.decisions[0])}` });
    const marks = sections.actions.map((line) => mdList.task(line)?.[1]);
    const open = sections.actions.filter((_line, at) => marks[at] === " ");
    const done = marks.filter((mark) => mark === "x" || mark === "X").length;
    if (open.length) rows.push({ label: "Open actions", text: `${open.length}: ${plain(open[0])}` });
    else if (done) rows.push({ label: "Actions", text: `all ${done} done` });
    return rows.length > framed ? rows : [...rows, { label: "", text: "Nothing written yet." }];
  }

  //: **Copy a note's text** (INBOX 1525 review). A clipped list row holds 300 characters, so the whole text is read first,
  //: and the clipboard takes a promise of it inside the press itself (a write after an await loses the press in Safari).
  //: A read that fails says why; with no `ClipboardItem` the text is read, then copied by `copyToClipboard`.
  entryItem.copyText = async (entry) => {
    const clipped = entry.content_truncated;
    const text = clipped ? fullEntry(entry.id).then((whole) => whole.content) : entry.content;
    try {
      if (!clipped || typeof ClipboardItem === "undefined" || !navigator.clipboard?.write) throw 0;
      const blob = text.then((t) => new Blob([t], { type: "text/plain" }));
      blob.catch(() => {});
      await navigator.clipboard.write([new ClipboardItem({ "text/plain": blob })]);
      toast("Note copied.");
    } catch {
      try {
        if (await copyToClipboard(await text)) toast("Note copied.");
      } catch (error) {
        toast(error.message, true);
      }
    }
  };

  //: Moved here from lightbox.js (unslop 1103, boot gzip): its one caller is below, in the lazy note card.
  // The inline result of a re-evaluate: new confidence, plus tag and link
  // suggestions the user applies with a click (nothing is applied on its own).
  function renderInlineAction(entry) {
    const wrap = document.createElement("div");
    wrap.className = "inline-action";

    if (inlineAction.kind === "reevaluate") {
      renderReevaluateResult(entry, wrap);
      return wrap;
    }

    if (inlineAction.kind === "document") {
      renderAttachToDocument(entry, wrap);
      return wrap;
    }

    if (inlineAction.kind === "board") {
      renderAttachToBoard(entry, wrap);
      return wrap;
    }

    if (inlineAction.kind === "remind") {
      const textInput = document.createElement("input");
      textInput.type = "text";
      textInput.value = noteNamePlain.followUp(entry);
      const dueInput = document.createElement("input");
      dueInput.type = "datetime-local";
      dueInput.value = defaultDueValue();
      const row = document.createElement("div");
      row.className = "row";
      row.appendChild(
        smallButton("Set reminder", "", async () => {
          //: A refusal (a time already gone) is said, not an unhandled rejection.
          try {
            if (!(await addReminder(textInput.value.trim(), dueInput.value, entry.id))) return;
          } catch (error) {
            if (!error.isLockout) toast(error.message || voiceLine("failed", "set that reminder"), true);
            return;
          }
          inlineAction = null;
          renderEntries();
        }, false)
      );
      row.appendChild(
        smallButton("Cancel", "", () => {
          inlineAction = null;
          renderEntries();
        })
      );
      wrap.append(textInput, dueInput, row);
      setTimeout(() => textInput.focus(), 0);
      return wrap;
    }

    const isContext = inlineAction.kind === "context";

    const textarea = document.createElement("textarea");
    textarea.rows = 2;
    textarea.placeholder = isContext
      ? "Add detail: Atlas re-reads the whole note and may refile it…"
      : "Continue this train of thought…";
    wrap.appendChild(textarea);

    const row = document.createElement("div");
    row.className = "row";
    row.appendChild(
      smallButton(
        isContext ? "Add context" : "Add to thread",
        "",
        async () => {
          const text = textarea.value.trim();
          if (!text) return;
          const touched = [entry.id];
          try {
            if (isContext) {
              const updated = await apiJson(`/entries/${entry.id}/context`, {
                method: "POST",
                body: JSON.stringify({ text }),
              });
              toast(
                updated.category === entry.category
                  ? `Context added: still filed under “${updated.category}”.`
                  : `Context added: refiled under “${updated.category}”.`
              );
            } else {
              touched.push((await apiJson("/entries", {
                method: "POST",
                body: JSON.stringify({ content: text, parent_id: entry.id, defer_filing: true }),
              })).id);
              toast("Thread continued.");
            }
            inlineAction = null;
            await refreshEntries(touched);
          } catch (error) {
            toast(error.message, true);
          }
        },
        false
      )
    );
    row.appendChild(
      smallButton("Cancel", "", () => {
        inlineAction = null;
        renderEntries();
      })
    );
    wrap.appendChild(row);
    setTimeout(() => textarea.focus(), 0);
    return wrap;
  }

  //: **An open edit form is never redrawn** (the notes.spec.js edit-form flake). A redraw
  //: (filing event, change poll, late refresh) built the form again: a bare textarea whose
  //: editor mounts only on a focus nobody gave it, a click on it losing its target. The
  //: form's row is kept here and handed back, unless the redraw is a fresh open (a focus
  //: request pending) or the form was closed since (the note slice (`appState.get("note")`) moved).

  //: **The dates a note mentions, said as mentions** (owner: the meta row is
  //: "a bit hard to read, especially in regards to the date parsing"). Two
  //: calendar chips beside "3 days ago" read as three dates of the same kind;
  //: they are different facts: when the note was written is at the card's
  //: corner, and the days its words point at are one labelled item here.
  function entryMentionedDatesChip(entry) {
    const mentioned = [];
    for (const when of entry.dates || []) {
      const day = new Date(`${when.at}T00:00:00`);
      const dayLabel = clockOptions.day(day, { day: "numeric", month: "short" });
      //: UX-02: a clock said with the day, shown as written.
      const clock = when.precision === "minute" && /^\d{2}:\d{2}$/.test(when.time || "")
        ? new Date(`${when.at}T${when.time}:00`).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() })
        : "";
      //: A month or a year is shown as that, not as a day in it (audit 1031 N8:
      //: "month of Nov 30" read as a date).
      const label = clock
        ? `${dayLabel}, ${clock}`
        : when.precision === "month"
          //: With its year when that is another one: "Dec" for December 2027 read as this December.
          ? clockOptions.day(day, { month: "short" })
          : when.precision === "year"
            ? String(day.getFullYear())
            : when.precision === "week"
              ? `week of ${dayLabel}`
              : dayLabel;
      //: The date alone, the phrase on hover (owner, with a screenshot of
      //: "Tonight → 21 Sept on Friday → 25 Sept" in one meta line: "clean up
      //: the notes metadata and badges a bit more"). What a reader scans for is
      //: the day; the words the note used for it are the explanation.
      mentioned.push({
        label,
        title: `“${when.phrase}” meant ${day.toLocaleDateString(undefined, {
          weekday: "long", day: "numeric", month: "long", year: "numeric",
        })}`,
      });
    }
    if (!mentioned.length) return null;
    const shown = mentioned.slice(0, 3).map((m) => m.label).join(", ");
    const more = mentioned.length > 3 ? ` +${mentioned.length - 3}` : "";
    const mark = chip(`ph:calendar-blank Mentions ${shown}${more}`, "when");
    mark.title = "Dates this note mentions";
    mark.setAttribute("aria-description", `${mentioned.map((m) => m.title).join("; ")}. Worked out from the day this note was written.`);
    return mark;
  }

  //: Where the note came from, one chip before `before` (L-general-13): a clipped page, imported file, document section or recording; a clipped page's chip opens the page (BACKLOG §65).
  function sourceProvenanceChip(entry, meta, before) {
    if (!entry.source_kind || !entry.source_label) return;
    const icon = { url: "globe", document: "file-text", file: "file-arrow-down", audio: "waveform" }[entry.source_kind] || "file";
    const open = entry.source_kind === "url" && entry.source_url ? () => window.open(safeHref(entry.source_url), "_blank", "noopener,noreferrer") : null;
    const provenance = chip(`ph:${icon} ${entry.source_label}`, "source-path", open);
    provenance.dataset.sourceKind = entry.source_kind;
    provenance.title = open ? `Open the source: ${entry.source_url}` : entry.source_path || entry.source_label;
    meta.insertBefore(provenance, before);
  }

  //: **The category leads every note's line, its state follows** (draft, meeting, favourite, private): a state in
  //: front pushed the category along, so no two rows' categories lined up.
  function entryStateChips(entry, options, meta, after) {
    let stateSpot = after?.nextSibling || meta.firstChild;
    const addState = (mark) => (stateSpot = meta.insertBefore(mark, stateSpot));
    if (entry.is_private) {
      // With the vault known to be locked (sign-in off, INBOX 426 aa), the
      // chip is the way in: it asks for the password and redraws the list.
      const lockedChip = vaultOpen === false
        ? chip("ph:lock-key unlock to read", "", () => unlockPrivateNotes())
        : chip("ph:lock private");
      addState(lockedChip);
    }
    if (entry.pinned) addState(chip("ph:star favourite", "favourite")).title = "A favourite";
    //: **A meeting says so, and the chip is its way in** (INBOX 644): the
    //: meeting page, with its action items as reminders, its decisions,
    //: Summarise and Record. The draft chip's shape: a fact you press.
    if (options.actions && !entry.is_board && noteIsMeeting(entry)) {
      const meetingChip = chip("ph:users-three meeting", "meeting", (event) => {
        event.stopPropagation();
        openMeetingSheet(entry.id);
      });
      meetingChip.title = "Open the meeting";
      addState(meetingChip);
    } else if (options.actions && !entry.is_board && noteIsMeeting.steps(entry, false) > 2) {
      //: A recipe or a how-to: its chip opens it one step at a time (follow-along.js).
      const stepsChip = chip(`ph:list-numbers ${noteIsMeeting.steps(entry, false)} steps`, "steps", (event) => {
        event.stopPropagation();
        ensureModule.follow("note", entry.id);
      });
      stepsChip.title = "Follow along, one step at a time";
      addState(stepsChip);
    }
    // A draft (the selection popup's "Save as draft note", the Writing Room's
    // "Save as note"): the Drafts filter finds them, and **the chip publishes**,
    // said on it, since "click to clear the label" read as no way to publish.
    if (entry.is_draft) {
      const draftChip = chip("ph:pencil-simple-line draft", "draft", (event) => {
        event.stopPropagation();
        publishDraft(entry);
      });
      draftChip.title =
        "A draft: press to publish it";
      addState(draftChip);
    }
  }

  //: Last of the facts: a mouse sees it on the card it points at, and an unseen chip mid-line would be a gap.
  function entryTagAddChip(entry, options, meta, date) {
    if (tagAddChipKind(entry, options) !== "more") return;
    const more = chip("ph:plus Tag", "untagged tag-add", (event) => {
      event.stopPropagation();
      ensureModule("tagSuggest").then(() => openNoteTagPopover(entry, more));
    });
    more.title = "Add or pick a tag";
    more.setAttribute("aria-haspopup", "dialog");
    more.setAttribute("aria-expanded", "false");
    meta.insertBefore(more, date);
  }

  //: L-general-615: a held note (nothing could file it) read only "Uncategorised". The category chip itself says it
  //: waits on you: "Uncategorised" and "Needs a category" side by side was one fact twice, with one menu behind both.
  function heldCategoryMark(entry, categoryChip) {
    if (!(entry.category === "Uncategorised" && entry.filing_state !== "pending" && !entry.user_filed && categoryChip)) return;
    categoryChip.classList.add("review", "held-mark");
    categoryChip.querySelector(".ph-text").textContent = "Needs a category";
    categoryChip.title = "Nothing could file it yet";
    if (categoryChip.hasAttribute("aria-label")) categoryChip.setAttribute("aria-label", "Needs a category: move or manage");
  }

  //: What the list item is called: without it, a focused card is named by every word on it.
  function rowName(entry) {
    const first = stripFrontmatter(entry.content || "").split("\n").find((line) => line.trim()) || "";
    return entry.title ? stripMarkdownPreview(entry.title) : noteLabel({ content: first.trim() }, 80);
  }

  //: A note's words as its card draws them, sketches, pictures and embeds among them. `files` are what it has attached.
  function noteCardText(host, text, files, terms = []) {
    renderNoteInline.files = files;
    //: Heading hashes are source, not words (dogfood item 18). Run on the
    //: prose only, not the whole note: a code fence keeps its own `#` and `-`.
    renderNoteText(host, text, terms, (prose) => footnoteMarks(prose).replace(/^#{1,6}[ \t]+/gm, "").replace(/^( *)-(?= \w)/gm, "$1•"));
    renderNoteInline.files = null;
  }

  //: Everything a note holds, drawn in `host` under a `title` said already, for a preview outside the list: false when
  //: it holds nothing else (L-ui-modernisation-8504: a preview of its own said "Only a title" of a note with a sketch).
  function noteCardBody(host, entry, title) {
    const lines = stripFrontmatter(entry.content).trimStart().split("\n");
    if (plainText(lines[0]) === title) lines.shift();
    const text = lines.join("\n").trim();
    host.classList.add("entry-content");
    noteCardText(host, text, entry.attachments);
    const files = entry.attachments?.length > 0;
    if (files) host.append(renderAttachmentCards(entry, false));
    return Boolean(text || files);
  }

  function entryItem(entry, options = {}) {
    if (entryItem.live?.dataset.id == entry.id) {
      if (appState.get("note") !== entry.id) entryItem.live = null;
      else if (options.actions && focusBodyAfterRender !== entry.id && focusTagsAfterRender !== entry.id
        && (!entryItem.live.isConnected || entryItem.live.parentElement.id === "entry-list")) return entryItem.live;
    }
    const li = document.createElement("li");
    li.dataset.id = li.dataset.noteId = entry.id; //: `noteIdOf`, in whatever list the row stands
    if (rowEnterIds && rowEnterIds.size && !rowEnterIds.has(String(entry.id))) li.classList.add("row-enter");
    //: `options.host`, the list or sheet the card goes into, runs its controls; else the card does.
    rowHost(options.host || li);
    if (entry.id === linkSource) li.classList.add("link-source");
    // The phone's swipe underlays read their words from the row (`initRowSwipe`,
    // 10-responsive.css): what a swipe right and a swipe left will do to it.
    if (entry.pinned) li.classList.add("is-favourite-row");
    const swatch = noteSwatch(entry.colour);
    if (swatch) {
      li.dataset.colour = entry.colour;
      li.style.setProperty("--swatch", swatch);
    }
    if (!entry.is_board && !entry.is_draft && options.actions) {
      li.dataset.swipeRight = entry.pinned ? "Unfavourite" : "Favourite";
      li.dataset.swipeLeft = "Bin";
    }
    // An opened-out row renders as the full card, see `expandedRows`. The
    // class does nothing in card view, where every note is already this shape.
    if (expandedRows.has(entry.id)) li.classList.add("row-expanded");

    if (appState.get("note") === entry.id && options.actions) {
      //: **Placeholders while the form's own file arrives** (qa-1005). Before
      //: app.js's preload, or on a slow disk, `renderEditForm` is the lazy
      //: stand-in, which answers with a promise and draws later: the card fell
      //: to a 15px empty strip and the notes under it jumped up and back
      //: (188px, then 15, then 277, with note-edit-panels.js held 3s). The
      //: real function draws at once and answers nothing, so only the
      //: stand-in's promise puts placeholders up.
      entryItem.live = li;
      const drawn = renderEditForm(li, entry);
      if (drawn instanceof Promise) {
        showSkeletons(li, 2);
        drawn.finally(() => clearSkeletons(li));
      }
      return li;
    }

    li.setAttribute("aria-label", rowName(entry));
    // The row's own open/close control. Rendered always and only *shown* in
    // rows view (CSS), since the view can change without a re-render. A direct
    // child of `<li>`, pinned to the card's top-left (`.row-expand`,
    // 01-forms-settings.css): inside `.entry-meta` it jumped from the row's
    // right edge to the card's bottom on every expand (owner: "keep its
    // position even when expanded").
    {
      const open = expandedRows.has(entry.id);
      const expand = document.createElement("button");
      expand.type = "button";
      expand.className = "ghost small icon-only row-expand";
      //: One glyph in both states; `.row-expanded` turns it (INBOX 676).
      setLabel(expand, "ph:caret-down");
      expand.title = open ? "Show less of this note" : "Show the whole note here";
      expand.setAttribute("aria-label", expand.title);
      expand.setAttribute("aria-expanded", String(open));
      rowOn(expand, "click", (event) => {
        event.stopPropagation();
        toggleRowExpanded(entry.id);
        //: A pointer press leaves no focus behind: kept, it held the row's
        //: :focus-within actions open until a click elsewhere (the owner,
        //: 2026-10-07). A keyboard press (detail 0) keeps its focus.
        if (event.detail) expand.blur();
      });
      li.appendChild(expand);
    }

    // Click on a row's own body toggles it, as the button does (owner's ask).
    // Rows view only (`.entry-list.is-rows`, checked live: the view can change
    // after this card was built), and not when the click landed on something
    // with its own job: a link, button, image, selected text, the checkbox.
    rowOn(li, "click", (event) => {
      if (event.target.closest("a, button, input, textarea, .chip, img, .unlink")) return;
      if (window.getSelection()?.toString()) return; // a text selection, not a click
      // **In select mode the whole card is the checkbox.** Direct instruction:
      // "when I have selected on the 'select' button in the notes tab, I want
      // to be able to click on the whole body of the note to select it, not
      // the select radiobutton in the corner." Asking someone to hit a 16px
      // box in the corner of a card they are already pointing at is the
      // slowest possible way to tick twenty notes, and every list that has a
      // batch mode (Finder, Gmail, Photos) lets the row itself carry it.
      //
      // Checked before the rows-view guard below, and in every view: the
      // expand-on-click behaviour is a *rows* affordance, but selecting is
      // what the card means while this mode is on, so it takes precedence
      // wherever it is shown.
      if (selectMode && options.actions) {
        const check = li.querySelector(".select-check");
        if (check) {
          check.checked = !check.checked;
          // `change` does not fire for a programmatic `.checked`, and the
          // checkbox's own listener is the single place that owns the set.
          check.dispatchEvent(new Event("change", { bubbles: true }));
          li.classList.toggle("is-selected", check.checked);
        }
        return;
      }
      if (!li.closest(".entry-list.is-rows")) return;
      toggleRowExpanded(entry.id);
    });

    // Batch select mode (Wave M): a checkbox leads each card.
    if (options.actions && selectMode) {
      const check = document.createElement("input");
      check.type = "checkbox";
      check.className = "select-check";
      check.checked = selectedIds.has(entry.id);
      check.setAttribute("aria-label", "Select this note");
      rowOn(check, "change", () => {
        if (check.checked) selectedIds.add(entry.id);
        else selectedIds.delete(entry.id);
        // The card carries the selected look, so it has to follow the box
        // whichever of the two was actually clicked.
        li.classList.toggle("is-selected", check.checked);
        updateBatchCount();
      });
      li.appendChild(check);
      li.classList.add("selectable");
      li.classList.toggle("is-selected", check.checked);
    }

    // A note's own leading `# Heading` becomes its title (asked for directly).
    // Not a separate field to edit, the body below is shown with that line
    // taken out, so the title isn't just the same text shown twice.
    if (entry.title) {
      // A <p>, not <h3>, `.card h3` is this app's small-caps *section label*
      // treatment (DESIGN.md's hierarchy), which is the wrong voice for a
      // note's own title: it read as a muted, uppercase eyebrow instead of
      // the prominent heading a title should be. `.entry-title` below defines
      // its own look rather than inheriting one built for a different job.
      const titleEl = document.createElement("p");
      titleEl.className = "entry-title"; titleEl.dir = "auto"; // a note in Arabic or Hebrew lays out right to left (L-general-479)
      titleEl.textContent = stripMarkdownPreview(entry.title);
      li.appendChild(titleEl);
      //: A daily note's title is its day (timeline.js, `dailyNoteTitle`), and
      //: the day before and after are one press away (WORLD_CLASS_PLAN D6).
      if (/^\d{4}-\d{2}-\d{2}$/.test(entry.title) && typeof dailyNotePair === "function") {
        li.appendChild(dailyNotePair(entry.title));
      }
    }
    //: GRAPH_PLAN KG4: the note's properties, a quiet table under its title
    //: (the `---` block in its text, which the body below leaves out).
    //: A meeting's When line says its date and people, and its chip says the type.
    const glance = meetingGlance(entry);
    const props = Object.entries(entry.properties || {}).filter(([key]) => !(glance && /^(type|date|attendees)$/.test(key)));
    if (props.length) {
      const table = Object.assign(document.createElement("dl"), { className: "note-props" });
      //: Each value finds its notes (`prop:key=value` in the filter box).
      notePropRows(table, props, (key, shown) => filterNotesBy(propQuery(key, shown)), "Find");
      li.appendChild(table);
    }

    const content = document.createElement("p");
    content.className = "entry-content"; content.dir = "auto";
    // One long note used to push everything else off the screen, so the list
    // stopped being a list. Anything past this is clamped with a "Show more".
    //
    // The trigger is the character count, not a measured height: this list
    // renders inside a `display: none` sub-tab, where every measurement comes
    // back 0: the trap that has caught four separate features here already.
    //: Pictures, sketches and attachment links are shown whole (a thumbnail,
    //: a file chip), so they never count toward "long": a note that is only a
    //: sketch, or a title and a PDF, has nothing hidden to show more of.
    const textOnly = stripFrontmatter(entry.content)
      .split("\n")
      .filter((line) => line.trim() && !/^\s*!?\[[^\]]*\]\([^)]*\)\s*$/.test(line))
      .join("\n");
    //: A row holding only a preview (`content_truncated`) is long by definition: there is more behind it.
    const isLong = !glance && (
      entry.content_truncated ||
      textOnly.length > LONG_NOTE_CHARS ||
      textOnly.split("\n").length > LONG_NOTE_LINES);
    if (isLong) { content.classList.add("entry-long"); content.tabIndex = content.classList.toggle("entry-clamped", !expandedNotes.has(entry.id)) ? -1 : 0; } // opened: scrolls in its card (467)
    // Mark the matched words while filtering, so it's obvious WHY a note is in
    // the list. Built with createElement/textContent rather than innerHTML, 
    // note text is user content and must never be parsed as markup.
    //: A clamped card's two lines are text, not the blank line between its
    //: paragraphs (INBOX 458: "Tonight, I have work." then a lone "..."):
    //: folded, the paragraphs run on one line each; opened, the note as written.
    //: `body` is set again when a clipped row's card is filled with the whole note (INBOX 1525).
    const bodyOf = (note) => (note.title ? bodyWithoutTitleLine(note.content) : stripFrontmatter(note.content));
    let body = bodyOf(entry); const foldBlankLines = (text) => text.replace(/\n[ \t\r]*(?:\n[ \t\r]*)+/g, "\n");
    const fillContent = () => { noteCardText(content, content.classList.contains("entry-clamped") ? foldBlankLines(body) : body, entry.attachments, searchHighlightTerms(entry.id)); noteRowGlance(content, li, entry); };
    fillContent();
    //: **A card drawn open fills itself with the whole note** (INBOX 1525 review). A clipped row's card read the rest only
    //: on a "Show more" press, so an opened-out card, row or phone note page drawn again showed 300 characters with no
    //: way on. One way in for all of them: drawn open, the row's chevron, a press. The card's own `entry` becomes the
    //: whole note, so its menus and Copy read it too; "note-whole" tells a host that changed the text (the note page).
    //: `clipped` is how the card was drawn: another reader's `fullEntry` fills the shared row, not this card's text.
    let clipped = entry.content_truncated;
    content.fillWhole = () => clipped && (content.whole ||= fullEntry(entry.id).then((whole) => {
      clipped = false; content.wholeWords = 0;
      entry = whole;
      body = bodyOf(whole);
      fillContent();
      if (content.unclip) noteClampRefit(content);
      content.dispatchEvent(new Event("note-whole"));
    }, () => void (content.whole = null)));
    if (expandedNotes.has(entry.id) || expandedRows.has(entry.id)) content.fillWhole();
    rowOn(content, "remove-inline-image", async (e) => {
      e.stopPropagation();
      if (!(await confirmDialog("Remove this image from the note?"))) return;
      //: The PUT sends the whole text back, so it is built from the note `fullEntry` read, never the card's own row,
      //: which a list refresh can have swapped for a clipped one meanwhile (INBOX 1525).
      const whole = await fullEntry(entry.id).catch((error) => void toast(error.message, true));
      if (!whole) return;
      const contentBefore = whole.content;
      const contentAfter = contentBefore.replace(e.detail.originalText, "").replace(/\n{3,}/g, "\n\n").trim();
      try {
        await apiJson(`/entries/${entry.id}`, { method: "PUT", body: JSON.stringify({ content: contentAfter, base_hash: whole.content_hash }) });
        pushEntryPutUndo(entry.id, "Removed an image from a note", { content: contentBefore }, { content: contentAfter });
        await refreshEntries([entry.id]);
        flashEntry(entry.id);
        toast("Image removed.");
      } catch(err) {
        //: Changed in another window since the card read it: nothing was written; say so and let the list catch up.
        if (isEditConflict(err)) {
          toast("This note changed in another window. Nothing was removed; try again.", "info");
          refreshEntries([entry.id]).catch(() => {});
          return;
        }
        toast(err.message || voiceLine("failed", "remove that image"), true);
      }
    });
    if (glance) {
      //: The glance and the body are both in the card; the card's class says
      //: which shows (note-cards CSS), so a search, the caret in rows view and
      //: "Show the whole note" all land on the body.
      const box = document.createElement("div");
      box.className = "meeting-glance";
      for (const row of glance) {
        const line = document.createElement("p");
        line.className = "meeting-glance-row";
        if (row.label) {
          const label = document.createElement("span");
          label.className = "meeting-glance-label";
          label.textContent = row.label;
          line.append(label, " ");
        }
        line.append(...[row.text].flat());
        box.appendChild(line);
      }
      li.classList.add("meeting-card");
      li.classList.toggle("meeting-open", expandedNotes.has(entry.id) || searchHighlightTerms(entry.id).length > 0);
      li.append(box, content);
      const more = document.createElement("button");
      more.type = "button";
      more.className = "entry-more";
      const sayMore = () => (li.classList.contains("meeting-open") ? "Show the glance" : "Show the whole note");
      more.textContent = sayMore();
      more.say = () => (more.textContent = sayMore());
      rowOn(more, "click", () => {
        const open = li.classList.toggle("meeting-open");
        if (open) expandedNotes.add(entry.id);
        else expandedNotes.delete(entry.id);
        more.textContent = sayMore();
      });
      li.appendChild(more);
    } else {
      //: A long note says what it is about before its clamped lines (CHAT_PLAN B22):
      //: the gist is the server's (`composer_gist`), under 90 characters.
      if (entry.gist && isLong && !gistRepeatsOpening(entry.gist, entry.content)) {
        const gist = document.createElement("p");
        gist.className = "entry-gist muted text-sm";
        gist.textContent = stripMarkdownPreview(entry.gist);
        li.appendChild(gist);
      }
      li.appendChild(content);
    }
    if (isLong) {
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "entry-more";
      const label = () => (toggle.setAttribute("aria-expanded", String(expandedNotes.has(entry.id))), expandedNotes.has(entry.id) ? "Show less" : "Show more");
      toggle.textContent = label();
      rowOn(toggle, "click", () => {
        if (expandedNotes.has(entry.id)) expandedNotes.delete(entry.id);
        else expandedNotes.add(entry.id);
        content.tabIndex = content.classList.toggle("entry-clamped", !expandedNotes.has(entry.id)) ? -1 : 0;
        fillContent();
        toggle.textContent = label(); noteClampRefit(content);
        if (expandedNotes.has(entry.id)) content.fillWhole();
        //: Rows view: the closed row holds the one-line clamp, so this press is the chevron's (owner bug, lane sm); Show less closes it.
        if (li.closest("#entry-list.is-rows") && expandedRows.has(entry.id) !== expandedNotes.has(entry.id)) toggleRowExpanded(entry.id);
      });
      li.appendChild(toggle);
      // **Then check whether it was actually needed.** Reported: "a show
      // more/less button appears when it isnt needed sometimes", and
      // "notes shouldnt be truncated".
      //
      // `isLong` above is a character and line count, not a measurement, and
      // the comment there explains why: this list renders inside a
      // `display: none` sub-tab where every measured height comes back 0, 
      // the trap that has caught four features in this codebase. But a count
      // is a guess, and it is wrong in both directions: a note of 700 short
      // words wrapped narrow really is long, while 700 characters of one
      // paragraph in a wide card is three lines that fit with room to spare,
      // and gets a "Show more" that expands nothing.
      //
      // So: guess first, then measure once the text has a size (`noteClampFit`, note-cards.js: a ResizeObserver, so
      // a card built hidden is measured when it is laid out) and take the control off when nothing was clipped.
      content.unclip = () => {
        noteClampFit.unobserve(content);
        content.classList.remove("entry-clamped", "entry-long");
        //: Hidden, not removed: a removal restyled later siblings (L-general-1114).
        if (foldBlankLines(body) !== body) fillContent(); toggle.hidden = true;
      };
      content.wholeWords = entry.content_truncated ? entry.word_count : 0; noteClampFit.observe(content);
    }

    const meta = document.createElement("div");
    //: `note-meta` scopes the one-line facts styling (a component file (08-consistency.css until UI plan 13b)) to a
    //: note card: `.entry-meta` alone is also the chip row of the skills, the
    //: personas and the extras in Settings, which that styling flattened.
    meta.className = "entry-meta note-meta";
    // A note saved with filing put off is in its holding category, not its
    // real one, and saying "Uncategorised" for the second or two before the
    // background pass lands reads as the AI having failed. Say what is
    // actually happening instead.
    if (entry.filing_state === "pending") {
      //: L-world-class-6: the first note waits on the search model loading,
      //: and "Filing…" for those seconds read as an AI filing it.
      const warming = modelStatus && modelStatus.embedding_ready === false;
      const filing = chip(warming ? "ph:spin Search model loading…" : "ph:spin Filing…", "filing");
      filing.title = warming
        ? "Loading the search model. Already saved"
        : "Atlas is filing it. Already saved";
      meta.appendChild(filing);
      //: Any pending card is watched, not only the one just saved: a note
      //: left filing when the app closed, or listed after a reload, would
      //: otherwise say "Filing…" until something else re-read the list.
      //: Quiet, because a toast for a note saved minutes ago is noise, and
      //: deduped by id inside `watchFiling`.
      watchFiling(entry, { quiet: true });
      //: **Stop it by hand** (owner, 0.3.31: "a manual way to stop note
      //: filing ... accessible on the filing note"). The same stop is on the
      //: filing rows of Settings, Background tasks and the activity popup.
      if (options.actions) {
        const stop = (action, done) => async () => {
          try {
            const result = await apiJson(`/entries/${entry.id}/filing/stop`, {
              method: "POST",
              body: JSON.stringify({ action }),
            });
            toast(done(result.category));
          } catch (error) {
            toast(error.message, true);
          }
          await refreshEntries([entry.id]);
        };
        meta.appendChild(
          kebabMenu(
            [
              {
                label: "ph:sparkle File by meaning now",
                title: "File it by meaning now", description: "Stop waiting for Atlas and file it by what it's about",
                run: stop("fallback", (category) => `Filed under “${category}” by meaning.`),
              },
              {
                label: "ph:hand-palm Leave it where it is",
                title: "Stop filing; keep its category", description: `It stays in “${entry.category}”`,
                run: stop("keep", (category) => `Left in “${category}”.`),
              },
              {
                label: "ph:folder-simple File it myself",
                title: "Stop filing and pick a category", description: "Stop filing, then pick its category yourself",
                run: stop(
                  "keep",
                  () => "Filing stopped. Drag it onto a category in the sidebar, or edit it to pick one."
                ),
              },
            ],
            "Stop filing this note"
          )
        );
      }
    } else if (entry.board_kind) {
      //: A board or a mind map says so where a note says its category (the
      //: owner: "a whitebaord showed as a note"); it has none of its own.
      meta.appendChild(chip(entry.board_kind === "map" ? `${thingIcon("map")} Mind map` : `${thingIcon("board")} Board`, "category"));
    } else {
      //: `category` names the chip for the meta line's styles (08-consistency.css): the old rule, "a chip with none of these
      //: variants", caught every later variant ("No tags yet", "Linked by 5 notes") as accent pills too.
      //: The name in a `.ph-text` span, so a narrow line can ellipsise it.
      const categoryEl = chip("", "category");
      categoryEl.append(Object.assign(document.createElement("span"), { className: "ph-text", textContent: entry.category }));
      paintCategoryDot(categoryEl, entry.category);
      //: The drag handle for moving this note to another category (INBOX 431
      //: (e), `wireCategoryDropTarget`): only in a list with actions.
      if (options.actions && !entry.is_board) {
        categoryEl.draggable = true;
        categoryEl.title = `Category: ${entry.category}`;
        rowOn(categoryEl, "dragstart", (event) => {
          event.dataTransfer.setData("text/x-memorymap-note", String(entry.id));
          event.dataTransfer.effectAllowed = "move";
        });
      }
      //: A click opens its menu (INBOX 432, 447): the chip is the category, so it is the
      //: obvious place to change it, and it was a label that did nothing.
      if (options.actions && !entry.is_board && entry.id && !entry.deleted_at) {
        categoryEl.classList.add("is-action", "chip-interactive");
        categoryEl.setAttribute("role", "button");
        categoryEl.tabIndex = 0;
        categoryEl.setAttribute("aria-haspopup", "menu");
        categoryEl.setAttribute("aria-label", `Category ${entry.category}: show notes, move or manage`);
        //: A click opens a menu (INBOX 447 (5)): show the notes in this
        //: category, move this note, manage categories. It went straight to
        //: Move before (INBOX 432), which left no way to just look.
        const move = (event) => {
          event.stopPropagation();
          openCategoryChipMenu(categoryEl, entry);
        };
        rowOn(categoryEl, "click", move);
        rowOn(categoryEl, "keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            move(event);
          }
        });
      }
      meta.appendChild(categoryEl);
      //: The categories a person also put it in, and its groups (L-world-class-172, 173).
      for (const name of entry.also_in || []) {
        const also = chip("", "category");
        also.append(Object.assign(document.createElement("span"), { className: "ph-text", textContent: name }));
        paintCategoryDot(also, name);
        meta.appendChild(also);
      }
      for (const name of entry.groups || []) meta.appendChild(chip(`ph:folders ${name}`, "tag"));
    }
    //: `hashtag` marks a real tag: `tag` alone is also the quiet look the
    //: documents, the source and the space borrow, and only a tag gets the #.
    for (const tag of entry.tags) {
      //: The meeting chip says it, and opens the meeting (INBOX 644): a
      //: "#meeting" beside it was the same fact twice on one line.
      if (options.actions && tag === "meeting" && !entry.is_board) continue;
      const tagChip = options.actions
        ? chip(tag, "tag hashtag", (event) => {
          event.stopPropagation();
          filterNotesByTag(tag);
        })
        : chip(tag, "tag hashtag");
      if (options.actions) {
        const carrying = tagAddChipKind.carrying(tag);
        tagChip.title = `Notes tagged #${tag}${carrying ? ` (${carrying})` : ""}`;
        tagChip.setAttribute("aria-haspopup", "menu");
        //: The chip's own menu (INBOX 447 (4)): Show notes, Rename, Remove from
        //: this note. Right-click and the menu keys; a plain click still filters.
        rowOn(tagChip, "contextmenu", (event) => {
          event.preventDefault();
          event.stopPropagation();
          openTagChipMenu(tagChip, entry, tag, event.clientX, event.clientY);
        });
        //: A hold on a phone is the same menu, and takes the hold away from the
        //: note's own menu (`rowMenuAtEvent` leaves `[data-chip-menu]` alone).
        tagChip.dataset.chipMenu = "tag";
        tagChip.dataset.rowHold = "1";
        rowOn(tagChip, "hold", (event, point) => openTagChipMenu(tagChip, entry, tag, point.x, point.y));
        rowOn(tagChip, "keydown", (event) => {
          if (event.key !== "ContextMenu"&& !(event.key === "F10" && event.shiftKey)) return;
          event.preventDefault();
          event.stopPropagation();
          openTagChipMenu(tagChip, entry, tag);
        });
      }
      tagChip.dataset.tag = tag;
      meta.appendChild(tagChip);
    }
    //: Where the tags that do not fit go (INBOX 455 (1), `fitNoteMetas`).
    meta.appendChild(noteMetaMore(entry));
    //: Tags filing suggested, kept on the note (INBOX 440): a split chip, its
    //: first half takes the tag, its x half dismisses it for good.
    const suggestions = options.actions && !entry.is_board ? entry.suggested_tags || [] : [];
    for (const tag of suggestions) {
      //: Two sibling buttons in one chip, take and discard, not a button
      //: holding a button (axe nested-interactive, found by the density pass).
      const group = chip("", "tag suggested-tag");
      group.replaceChildren();
      group.dataset.tag = tag;
      //: Real buttons (N37), not spans with a role: a keyboard, a screen reader and a
      //: finger all meet a control. The look is the chip's own (01-forms-settings.css).
      const take = document.createElement("button");
      take.type = "button";
      take.className = "suggested-tag-take";
      setLabel(take, `ph:plus ${tag}`);
      //: Each suggestion says what in the note backs it (WORLD_CLASS 23,
      //: decision 5): "It mentions “exam”."
      const reason = entry.suggested_tag_reasons?.[tag];
      take.title = reason ? `Add tag ${tag}. ${reason}` : `Add tag ${tag}`;
      rowOn(take, "click", (event) => {
        event.stopPropagation();
        answerTags(entry, { take: [tag] });
      });
      //: A short name: the reason belongs to the hover, not to a screen reader's every pass.
      take.setAttribute("aria-label", `Add tag ${tag}`);
      group.appendChild(take);
      const discard = document.createElement("button");
      discard.type = "button";
      //: Its own half of the chip, not `.unlink`'s glyph after the words
      //: (INBOX 1583: "those x button on the suggested tags are badly designed").
      discard.className = "suggested-tag-dismiss";
      setLabel(discard, "ph:x");
      discard.title = `Stop suggesting #${tag}`;
      rowOn(discard, "click", (event) => {
        event.stopPropagation();
        answerTags(entry, { discard: [tag] });
      });
      discard.setAttribute("aria-label", `Dismiss tag ${tag}`);
      group.appendChild(discard);
      meta.appendChild(group);
    }
    answerFilingOffer.chips(entry, meta, rowOn, options); // L-general-604 (draws only on a note card with an offer)
    //: **A note with no tags says so, where the tags would be** (INBOX 162),
    //: and the chip is the fix: the edit form, cursor in the tags field.
    //: **Fewer than three tags: a quiet "+ Tag" after them** (brief 89, the
    //: owner: "should add tags show for notes with 0-2/3 tags on them??"). It
    //: opens a small popover with up to three suggested tags, the field, and a
    //: menu that turns suggestions off for this note (tag-suggest.js).
    if (tagAddChipKind(entry, options) === "add"
        || (!options.actions && options.facts && !entry.tags.length && !entry.is_board && !entry.is_draft)) {
      //: On a read-only row it is a fact only (INBOX 297).
      const untagged = options.actions
        ? chip("ph:tag Add tags", "untagged", (event) => {
          event.stopPropagation();
          openNoteEditor(entry.id, { focusTags: true });
        })
        : chip("ph:tag No tags yet", "untagged");
      untagged.title = options.actions
        ? "Add tags to this note"
        : "This note has no tags yet";
      meta.appendChild(untagged);
      //: **And the offer to have them written** (INBOX 292). Left out rather
      //: than gated with no model answering: `disabled` does nothing to a
      //: span, and an offer that cannot be honoured is worse than none.
      //: Not on a private note: the route refuses it (sweep 1004 item 7), so the
      //: chip's only answer would be a refusal toast.
      if (options.actions && !entry.is_private && !aiIsOff(true)) {
        const askAtlas = chip("ph:sparkle Tag with Atlas", "untagged-ai", (event) => {
          event.stopPropagation();
          reevaluateEntry(entry);
        });
        askAtlas.title = "Atlas suggests tags to approve";
        meta.appendChild(askAtlas);
      }
    }
    //: **What points at this note, on the card** (INBOX 246's third gap).
    //: Only when the counts for this page have landed; `ensureCardCounts`
    //: patches the chip in afterwards for cards rendered before they had.
    const refs = referenceCountChip(entry, options);
    if (refs) meta.appendChild(refs);
    const topicMark = options.actions || options.facts ? noteTopicChip(entry) : null;
    if (topicMark) meta.appendChild(topicMark);
    //: **And what it made you promise to do** (INBOX 309). Same cache, same
    //: patch-in, same line: a reminder that came out of this note is a fact
    //: about the note in exactly the way "on 1 board" is.
    const alarms = reminderCountChip(entry, options);
    if (alarms) meta.appendChild(alarms);

    //: A sure filing says nothing; an unsure one asks, beside the category (L-general-3201). The number is in the
    //: category's own menu and History, for who wants it.
    const categoryChip = meta.querySelector(".chip.category");
    const checkChip = filingChoiceChips.check(entry, options);
    if (checkChip) categoryChip ? categoryChip.after(checkChip) : meta.appendChild(checkChip);
    // Flash once when a re-read moved this note or changed its verdict (user request).
    const flashed = checkChip || categoryChip;
    if (flashed && entry.id === flashConfidenceId) {
      flashed.classList.add("badge-flash");
      flashConfidenceId = null;
    }
    heldCategoryMark(entry, categoryChip);
    filingChoiceChips(entry, checkChip || categoryChip, rowOn, options);

    // The documents this note feeds: notes and documents are separate on purpose; this says they are about the same one.
    for (const doc of entry.documents || []) {
      const mark = chip(`ph:file-text ${doc.title}`, "tag", () => openDocumentFromNote(doc.id));
      mark.title = `Open “${doc.title}”`;
      if (options.actions) {
        // Detach from the note's side too. The document editor has had this
        // since the link existed; from here it took going and finding the
        // document first, which is the wrong way round when the note is what
        // you are already looking at.
        const unlink = document.createElement("span");
        unlink.className = "unlink";
        setLabel(unlink, "ph:x"); // raw "×" glyph vs Phosphor icon font mismatch mis-centers the icon
        unlink.title = `Detach from “${doc.title}”`;
        rowOn(unlink, "click", async (event) => {
          event.stopPropagation(); // the chip itself opens the document
          await api(`/documents/${doc.id}/notes/${entry.id}`, { method: "DELETE" });
          pushRoutePairUndo(`Detached from “${doc.title}”`, [`/documents/${doc.id}/notes`, "POST", { entry_id: entry.id }], [`/documents/${doc.id}/notes/${entry.id}`, "DELETE"], () => refreshEntries([entry.id]));
          await refreshEntries([entry.id]);
          toast(voiceLine("done", `Detached from “${doc.title}”`));
        });
        makeUnlinkAccessible(unlink);
        mark.appendChild(unlink);
      }
      meta.appendChild(mark);
    }

    // What this note's own "tomorrow" meant on the day it was written (§10A).
    // A chip rather than a mark inside the text: `renderNoteText` already
    // layers wiki links, inline markdown and filter highlighting through each
    // other, and a fourth pass over the same string is where that breaks.
    //: The dates a note mentions, said as mentions: one labelled chip (`entryMentionedDatesChip`).
    const mentionedChip = entryMentionedDatesChip(entry);
    if (mentionedChip) meta.appendChild(mentionedChip);

    //: **Which space this note is filed in (INBOX 1a/38)**, wherever the
    //: picker does not already say it. An empty `spacesCache` means "not
    //: loaded yet" (`loadSpaces` re-renders), not "no spaces": without the
    //: guard 57 cards said "a space that no longer exists" in a README shot.
    //: Only when the notes in view span spaces (INBOX 432): "Default Space"
    //: on every card told nobody anything.
    if (entry.workspace_id && spacesCache.length > 1 && notesSpanSpaces()) {
      const active = activeSpaceId();
      if (active === SPACE_ALL || entry.workspace_id !== active) {
        const space = spacesCache.find((s) => s.id === entry.workspace_id);
        // Stored as a class name ("ph-house"), not the `setLabel` "ph:house".
        const iconName = (space?.icon || "ph-circles-four").replace(/^ph-/, "");
        const spaceName = space ? space.name : "a space that no longer exists";
        const spaceChip = chip(`ph:${iconName} ${spaceName}`, "tag", () =>
          setActiveSpace(entry.workspace_id)
        );
        spaceChip.title = `Filed in ${spaceName}`;
        meta.appendChild(spaceChip);
      }
    }

    // While the AI is re-evaluating this note, show a live spinner chip so
    // it's obvious something is running on this specific card.
    if (entry.id === busyEntryId) {
      li.classList.add("entry-busy");
      const busy = chip("ph:spin Atlas is reading…", "busy");
      busy.classList.add("chip-busy");
      meta.appendChild(busy);
    }

    //: The actions' corner (`.entry-meta-end`, 07-whiteboard-misc.css).
    const metaEnd = document.createElement("span");
    metaEnd.className = "entry-meta-end";

    const date = document.createElement("span");
    date.className = "entry-date";
    const stamp = entry.created_at;
    //: Sorted by "Recently edited", the date is the edit's (INBOX 432); the
    //: tooltip always carries both when they differ.
    const edited = entry.edited_at && entry.edited_at !== stamp ? entry.edited_at : null;
    const byEdit = edited && noteSort === "edited";
    date.textContent = byEdit ? `edited ${relativeTime(edited)}` : relativeTime(stamp);
    date.title = `Written ${whenText(stamp)}` + // exact on hover
      (edited ? `, edited ${whenText(edited)}` : "");
    //: **The time ends the details line, on every card** (INBOX 446: the
    //: corner faded it whenever the card was pointed at; INBOX 455 (1): a line
    //: that wrapped put it on a line of its own). The line never wraps now
    //: (`fitNoteMetas`), so this is the line's last fact at its right edge.
    //: The suffix its own span: a phone drops it before the category (UX-13).
    if (edited && !byEdit) date.append(Object.assign(document.createElement("span"), { className: "entry-edited", textContent: " · edited" }));
    meta.appendChild(date);
    meta.appendChild(metaEnd);

    if (options.actions) {
      // Wave L rework: two everyday actions stay visible; the rest live in
      // one ⋯ menu: the old row of nine icons was unscannable noise.
      const actions = document.createElement("span");
      actions.className = "entry-actions";
      actions.appendChild(
        //: **Star, not pin, and "Favourites", not "pinned".** The flag does two
        //: things: floats a note to the top of a list *and* collects it into
        //: the Favourites row in the sidebar, and it was named for only the
        //: first, so the app showed one concept under two names with two icons.
        //: Asked for: "make sure the favourites feature is actually integrated
        //: everywhere." The tooltip keeps the sort behaviour, since that is the
        //: half a star does not imply on its own.
        favouriteButton(entry)
      );
      actions.appendChild(
        smallButton("ph:clipboard", "Copy this note's text", () => entryItem.copyText(entry))
      );
      actions.appendChild(
        //: `openNoteEditor` scrolls the form into view after the redraw (the
        //: nearest scroller, DESIGN.md) and asks before dropping another
        //: note's unsaved changes.
        smallButton("ph:pencil-simple", "Edit this note", () => openNoteEditor(entry.id))
      );
      // And a button beside Edit, since the chip alone was not read as one.
      if (entry.is_draft) {
        actions.appendChild(smallButton("ph:check-circle", "Publish this draft as a proper note", () => publishDraft(entry)));
      }
      actions.appendChild(entryOverflowMenu(entry));
      //: **The icon buttons say which note they act on** (audit 1029 N17): a list
      //: of buttons read "Edit this note" once per card. The note's name after
      //: the verb tells them apart; `title` stays (notes-list.js finds Edit by it).
      const cardName = (entry.title || noteNamePlain(entry.content || "", 60) || "").trim();
      if (cardName) {
        for (const button of actions.querySelectorAll("button")) {
          const verb = (button.getAttribute("aria-label") || button.title || "").trim();
          if (verb) button.setAttribute("aria-label", `${verb}: ${cardName}`);
        }
      }
      metaEnd.appendChild(actions);
      //: A draft's strip holds a fifth target (Publish): the card's first
      //: lines and the row's lane keep that much more clear for it
      //: (01-forms-settings.css, "The strip's own width, kept clear").
      li.classList.toggle("has-wide-strip", actions.childElementCount > 4);
    }
    entryStateChips(entry, options, meta, checkChip || categoryChip);
    sourceProvenanceChip(entry, meta, date);
    entryTagAddChip(entry, options, meta, date);
    li.appendChild(meta);
    noteMetaFit.observe(meta);

    //: What a later note changed here, or this one in an earlier (moved-lines.js), under the words it is about.
    movedLines.card(meta, entry, options);

    searchLines(li, entry, options, meta);
    //: **A row is handed back for the next query** (L-general-509): what a query draws in it is drawn again.
    li.repaint = () => {
      li.classList.toggle("row-enter", Boolean(rowEnterIds?.size && !rowEnterIds.has(String(entry.id))));
      fillContent();
      if (glance) li.classList.toggle("meeting-open", expandedNotes.has(entry.id) || searchHighlightTerms(entry.id).length > 0);
      li.querySelector(":scope > .entry-more")?.say?.();
      searchLines(li, entry, options, meta);
    };

    // A note's own files, as attachment cards (INBOX 440 (2)). Before `meta`
    // (the category/date/pin/actions footer), not after, reported directly: a
    // sketch or attached image sat below the note's own metadata row rather
    // than reading as part of the note's own content.
    if (entry.attachments.length > 0) li.insertBefore(renderAttachmentCards(entry, options.actions), meta);

    // Inline add-context / continue-thought forms (Wave B).
    if (options.actions && inlineAction && inlineAction.id === entry.id) {
      li.appendChild(renderInlineAction(entry));
    }

    const drawLinks = () => {
      if (!entry.links.length) return;
      const linkRow = document.createElement("div");
      linkRow.className = "entry-links";
      for (const link of entry.links) {
        // **A link is navigation, not content**: clipped to a glanceable length, quiet, the full text on hover.
        //: An image in the other note's first line is markdown a chip cannot draw (it showed as raw `![...](...)`,
        //: the owner's screenshot), and the server's clip can cut one, or a heading's `#`, in half: all go, words stay.
        //: **Plain words** (INBOX 474: a chip showed "[something](https://..."):
        //: the server clips at 60 characters, so a token arrives half open and
        //: the inline renderer printed it as typed. The last rule takes a `[`
        //: whose `]` was cut off.
        const label = plainText(
          (link.preview || "").replace(/!\[[^\]]*(?:\](?:\([^)]*\)?)?)?/g, "")
        )
          .replace(/\[([^\]]*)$/, "$1")
          .trim();
        const short = label.length > LINK_CHIP_CHARS
          ? `${label.slice(0, LINK_CHIP_CHARS - 1).trimEnd()}…`
          : label;
        // Plain text, so it needs no rendering and cannot show half a token.
        //
        // The click handler is built first and passed into chip()'s own
        // onClick param: every sibling chip() call site in this file does
        // the same and gets keyboard support (Enter/Space, role="button",
        // tabindex) for free. This one used to build a bare chip and attach a
        // plain `click` listener after the fact instead, which quietly opted
        // this specific "Go to note" chip out of keyboard operability while
        // every other chip stayed reachable (Web Interface Guidelines pass).
        const goToLinkedNote = (e) => {
          if (e.target.classList.contains("unlink")) return;
          flashEntry(link.entry_id, { from: entry.id });
        };
        const linkChip = chip("", "link", goToLinkedNote);
        // **Which way the link points.** Every link used to draw the same
        // bidirectional glyph, because the API merged both directions into one
        // list and never said which was which, so a note could show what it
        // was connected to and never whether it had reached out or been
        // reached for. Those are different facts, and telling them apart is
        // most of what a Connections list is for (asked for by way of
        // Kortex's own, which arrows every row).
        const outgoing = link.direction !== "in";
        linkChip.classList.add(outgoing ? "link-out" : "link-in");
        //: The arrow and the words are the label grammar's own pair, so the
        //: arrow is a `.ph-lead` straight in the chip and lands on the words'
        //: cap height like every other label's icon (INBOX 592). It sat in a
        //: span of its own, inline on that span's baseline in a 12px line box
        //: its 13.8px glyph overflowed: 1.1px above the words, measured.
        //: The words are a note's own text, so they never go through the label
        //: grammar (a preview ending in "ph:x" would draw an icon).
        setLabel(linkChip, outgoing ? "ph:arrow-up-right" : "ph:arrow-down-left");
        linkChip.firstElementChild.classList.add("ph-lead");
        const linkPreview = document.createElement("span");
        linkPreview.className = "ph-text";
        linkPreview.textContent = short;
        linkChip.appendChild(linkPreview);
        const reasonNote = link.reason
          ? link.reason_confidence != null
            ? `${link.reason} (deduced, ${deducedStrength(link.reason_confidence)})`
            : link.reason
          : null;
        //: KG3: a kind of link is named on the chip from this end ("Has part"
        //: on the whole, "Part of" on the piece); "Related" says nothing.
        const kindName = link.link_label && link.link_type !== "related" ? link.link_label : "";
        //: A moved note keeps its links; the chip names the other space (L-world-class-22).
        if (link.space_name) {
          const where = document.createElement("span");
          where.className = "link-kind";
          where.textContent = link.space_name;
          linkChip.insertBefore(where, linkPreview);
        }
        if (kindName) {
          const kind = document.createElement("span");
          kind.className = "link-kind";
          kind.textContent = kindName;
          linkChip.insertBefore(kind, linkPreview);
        }
        //: A title is a short name; the reason, kind and space are the description, and the Connections column shows the reason to a touch (L-ui-modernisation-600).
        linkChip.title = `${outgoing ? "Links to" : "Linked from"} ${label.length > 26 ? `${label.slice(0, 25).trimEnd()}…` : label}`;
        linkChip.setAttribute("aria-description", [reasonNote && `Reason: ${reasonNote}`, kindName && `Kind: ${kindName}`, link.space_name && `In the space ${link.space_name}`].filter(Boolean).join(". "));
        //: **One chip and one menu per connection** (INBOX 319): three round buttons in every chip made nine identical
        //: circles of three connections. They are the `kebabMenu` recipe now (DESIGN.md, standing order 11).
        const connection = document.createElement("span");
        connection.className = "link-connection";
        connection.appendChild(linkChip);
        if (options.actions) {
          connection.appendChild(linkKebab(linkMenuItems(entry, link), `Actions for the link to ${label || "a note without a title"}`));
        }
        linkRow.appendChild(connection);
      }
      //: **Three links, then a count** (INBOX 424 q): a well-linked note drew
      //: every connection as a chip, measured at 109 controls on the Notes tab
      //: with 19 under 24px, and the chips outweighed the note. The first
      //: three show; the rest wait behind "+N more links", which opens them
      //: in place (and stays open for this render). The Notes list's card
      //: view asks for two (`options.linksShown`, L-world-class-95): there the
      //: row shares the details line, which two pills and the count fit and
      //: three mostly did not (2 of 9 showcase cards at 1093x614), and the
      //: count always replaces the rest, never a lone hidden pill's worth.
      const LINKS_SHOWN = options.linksShown || 3;
      const connections = [...linkRow.children];
      if (connections.length > LINKS_SHOWN + (options.linksShown ? 0 : 1)) {
        for (const extra of connections.slice(LINKS_SHOWN)) extra.classList.add("entry-link-extra");
        const more = document.createElement("button");
        more.type = "button";
        more.className = "ghost small entry-links-more";
        const hidden = connections.length - LINKS_SHOWN;
        //: A toggle (INBOX 474): it stays and reads "Show less" while open.
        const label = () => linkRow.classList.contains("show-all")
          ? "Show less"
          : `+${hidden} more link${hidden === 1 ? "" : "s"}`;
        more.textContent = label();
        more.setAttribute("aria-expanded", "false");
        rowOn(more, "click", (event) => {
          event.stopPropagation();
          const open = linkRow.classList.toggle("show-all");
          more.textContent = label();
          more.setAttribute("aria-expanded", String(open));
        });
        linkRow.appendChild(more);
      }
      li.appendChild(linkRow);
    };
    drawLinks();
    if (entry.trimmed) answerFilingOffer.rest(entry, () => (drawLinks(), answerFilingOffer.late(entry, meta, rowOn, options)));
    return li;
  }

  //: What a connection's ⋯ offers: its reason, its kind, and taking the link away, each with its undo.
  function linkMenuItems(entry, link) {
    const putReason = async (reason) => {
      await api(`/entries/${entry.id}/links/${link.link_id}/reason`, {
        method: "PUT",
        body: JSON.stringify({ reason }),
      });
      await refreshEntries([entry.id, link.entry_id]);
    };
    const editReason = async () => {
      const next = await promptDialog("Why are these notes connected?", link.reason || "");
      if (!next) return;
      const was = link.reason || null;
      await putReason(next);
      pushUndo("Edited why two notes are connected", () => putReason(was), () => putReason(next));
    };
    const clearReason = async () => {
      const was = link.reason || null;
      await putReason(null);
      pushUndo("Cleared why two notes are connected", () => putReason(was), () => putReason(null));
    };
    const unlink = async () => {
      const otherId = link.entry_id;
      const reason = link.reason;
      let liveLinkId = link.link_id;
      await api(`/entries/${entry.id}/links/${liveLinkId}`, { method: "DELETE" });
      await refreshEntries([entry.id, otherId]);
      pushUndo(
        "Removed a link between notes",
        async () => {
          const updated = await apiJson(`/entries/${entry.id}/links`, {
            method: "POST",
            body: JSON.stringify({ target_id: otherId, reason }),
          });
          liveLinkId = updated.links.find((l) => l.entry_id === otherId)?.link_id ?? liveLinkId;
          await refreshEntries([entry.id, otherId]);
        },
        async () => {
          await api(`/entries/${entry.id}/links/${liveLinkId}`, { method: "DELETE" });
          await refreshEntries([entry.id, otherId]);
        }
      );
    };
    const items = [
      {
        label: link.reason ? "ph:pencil-simple Edit the reason" : "ph:pencil-simple Add a reason",
        title: link.reason ? "Edit why these notes are connected" : "Say why these notes are connected",
        run: editReason,
        group: "reason",
      },
    ];
    if (link.reason) {
      items.push({ label: "ph:eraser Clear the reason", title: "Keep the link, drop its reason", run: clearReason, group: "reason" });
    }
    items.push({ label: "ph:tag Kind and properties…", title: "Link kind and properties", description: "What kind of link this is (Part of, Supports…) and its properties", run: () => openLinkTypeSheet(entry.id, link), group: "kind" });
    items.push({ label: "ph:link-break Remove the link", title: "Remove this link (undoable)", run: unlink, group: "remove" });
    return items;
  }

  //: Take a note to the graph and put it in the middle, lit. The graph is its
  //: own lazy bundle and lays itself out after the tab opens, so this waits for
  //: the node to exist and to have a position rather than guessing a delay.
  //: Accept keeps the janitor's category and makes it the person's (the note
  //: leaves the queue, with Undo); Refile is the Move to category sheet, and a
  //: move is a decision already; Split is Extract notes over the whole note,
  //: which needs the model, so it is disabled with the reason when it is off.
  //: A link's ⋯ is a stub until pressed (`kebabMenu(null)`, as the model cards): built, it was 12 listeners a link.
  function linkKebab(items, named) {
    const stub = kebabMenu(null, named);
    stub.rowMenu = { items, ariaLabel: named };
    //: Filled in place once (`kebabMenu.fill`), so the opener keeps its node and focus.
    let built = 0;
    rowOn(stub.firstElementChild, "click", (event) => {
      if (built++) return;
      event.stopPropagation();
      kebabMenu.fill(stub, items, named).press();
    });
    return stub;
  }

  function noteReviewActions(entry) {
    const row = document.createElement("div");
    //: `.night-questions-row` is the wrapping line of small buttons this is.
    row.className = "row night-questions-row entry-review";
    const where = entry.category || "Uncategorised";
    const accept = smallButton("ph:check Accept", `Keep it in ${where}`, () => filingChoiceChips.keep(entry));
    const refile = smallButton("ph:folder-open Refile…", `Now in ${where}; choose another`, () => chooseNoteCategory([entry.id], entry.category));
    const split = smallButton(
      "ph:scissors Split…",
      "Split it into linked notes, with a preview first",
      () => fullEntry(entry.id).then((whole) => openExtractPreview(whole.content || "", { sourceEntryIds: [entry.id] }), (error) => toast(error.message, true))
    );
    row.append(accept, refile, split);
    return row;
  }

  function favouriteButton(entry) {
    //: `.favourite-btn` names the control for the phone's swipe (`initRowSwipe`),
    //: which presses it rather than carrying a second copy of the toggle.
    const button = smallButton(
      "ph:star",
      entry.pinned ? "Remove from Favourites" : "Add to Favourites (floats to top)",
      async () => {
        const was = Boolean(entry.pinned);
        //: Flipped at once and put back if the server refuses (L-ui-modernisation-333: the star took 0.7 to
        //: 1.0 s to answer a press).
        const show = (on) => {
          button.classList.toggle("is-favourite", on);
          button.setAttribute("aria-pressed", on);
          button.title = on ? "Remove from Favourites" : "Add to Favourites (floats to top)";
        };
        show(!was);
        try {
          await api(`/entries/${entry.id}`, {
            method: "PUT",
            body: JSON.stringify({ pinned: !was }),
          });
        } catch (error) {
          show(was);
          throw error;
        }
        //: On the global stack, because a mis-click here is silent: the star changes and the note moves, and nothing put it back.
        pushEntryPutUndo(
          entry.id,
          was ? "Removed a favourite" : "Added a favourite",
          { pinned: was },
          { pinned: !was }
        );
        await refreshEntries([entry.id]);
        announce(was ? "Unfavourited." : "Favourited, moved up.");
        noteRowFor(entry.id)?.classList.add("flash");
      }
    );
    button.classList.add("favourite-btn");
    button.classList.toggle("is-favourite", Boolean(entry.pinned));
    button.setAttribute("aria-pressed", Boolean(entry.pinned));
    return button;
  }

  //: A note's own attached files (the `Attachment` table, `/files/{id}`), one
  //: card each, in a wrapping grid. Pictures page through the lightbox
  //: together; the bytes need the auth header, so a picture's src is a blob url
  //: (`attachmentObjectUrl`). `editable` is the note list's own actions flag:
  //: a card on a read-only surface offers no Rename or Remove.
  function renderAttachmentCards(entry, editable) {
    const row = document.createElement("div");
    row.className = "att-cards";
    const images = entry.attachments.filter((a) => a.is_image);
    //: A picture the words already show keeps its row, for what can be done with it, without a second copy of itself.
    const shownAbove = new Set(Array.from((entry.content || "").matchAll(/!\[\[([^\]|#]+)/g), (m) => m[1].split("/").pop().trim().toLowerCase()));
    for (const attachment of entry.attachments) {
      row.append(attachmentCard({
        name: attachment.filename,
        url: `/files/${attachment.id}`,
        size: attachment.size,
        added: attachment.created_at,
        attachment,
        onChange: editable ? () => refreshEntries([entry.id]) : null,
        thumb: attachment.is_image ? () => attachmentObjectUrl(attachment) : null,
        shownAbove: shownAbove.has(attachment.filename.toLowerCase()),
        gallery: attachment.is_image
          ? () => ({
            items: images.map((a) => ({ filename: a.filename, about: `/files/${a.id}`, getUrl: () => attachmentObjectUrl(a) })),
            index: images.indexOf(attachment),
          })
          : null,
      }));
    }
    return row;
  }

  //: The "+N" itself: a press lists what folded, each row doing what its chip does (a tag shows its notes, a suggestion is taken).
  function noteMetaMore(entry) {
    const more = chip("+0", "note-meta-more", (event) => {
      event.stopPropagation();
      const at = more.getBoundingClientRect();
      const items = [...more.parentElement.querySelectorAll(":scope > :is([data-tag], [data-offer])[hidden]")].map((el) => {
        const tag = el.dataset.tag;
        return el.menuItem || (el.classList.contains("suggested-tag") // an offer's chip carries its row (answerFilingOffer.chips)
          ? { label: `ph:plus ${tag}`, title: `Suggested: add #${tag}`, group: "Suggested", run: () => answerTags(entry, { take: [tag] }) }
          : { label: `ph:hash ${tag}`, title: `Show every note tagged #${tag}`, group: "Tags", run: () => filterNotesByTag(tag) });
      });
      openMenuAtPoint(items, "More tags", at.left, at.bottom);
    });
    more.setAttribute("aria-haspopup", "menu");
    more.hidden = true;
    return more;
  }

  //: Moved here from the boot files (W27): only this file calls them.
  function notesSpanSpaces() {
    if (notesSpanMemo.list !== allEntries) {
      const first = allEntries[0]?.workspace_id;
      notesSpanMemo = { list: allEntries, many: allEntries.some((e) => e.workspace_id && e.workspace_id !== first) };
    }
    return notesSpanMemo.many;
  }

  //: "Why this result" is a line of its own under the meta lane, not a chip in it: a chip naming two signals pushed the
  //: date and actions 57 to 84px out of the rows view's lane (`scratchpad/ui-sweeps/searchwhy.js`). With it the review
  //: queue's answers (WORLD_CLASS_PLAN section 17), which go with `is:review`. Drawn again for a reused row (`li.repaint`).
  function searchLines(li, entry, options, meta) {
    for (const old of li.querySelectorAll(":scope > .entry-why, :scope > .entry-review")) old.remove();
    const lines = [whyThisResultChip(entry)].filter(Boolean).map((why) => Object.assign(document.createElement("div"), { className: "entry-why" }).appendChild(why).parentNode);
    if (options.actions && !entry.is_board && entryNeedsReview(entry) && parseNoteQuery(noteSearch || "").flags.includes("review")) lines.push(noteReviewActions(entry));
    meta.after(...lines);
  }

  // The words worth highlighting in a result, operators aren't text to find.
  //: With no filter typed, the note a finder result opened keeps the finder's words marked.
  function searchHighlightTerms(id = null) {
    if (!noteSearch) return id !== null && noteEngine.opened.id === id ? noteEngine.opened.terms : [];
    const query = parseNoteQuery(noteSearch);
    return [...query.phrases, ...query.words].filter((t) => t.length > 1);
  }

  //: The note card's "..." menu, moved here from menus.js (boot gzip budget): only this lazy file builds it.
  function entryOverflowMenu(entry) {
    const wrap = document.createElement("span");
    wrap.className = "menu-wrap";

    const menu = document.createElement("div");
    menu.className = "action-menu hidden";
    menu.setAttribute("role", "menu");

    //: The icon font's `ph:dots-three`, as `kebabMenu` draws: the text glyph U+22EF sat on the font's
    //: baseline and rode high in its 28px button ("the ellipse kebab icons ... are not centred").
    const opener = smallButton("ph:dots-three", "More actions", async () => {
      //: Built now, and given the card rows (Copy, Move, Add to tray) as `kebabMenu` gives them.
      //: The rows and their arrow keys arrive together, on first open (L-general-507: a listener per card).
      filled ||= ensureModule("entryMenu").then((ok) => ok && (fillEntryMenu(menu, entry), wireMenuKeyboard(menu, opener), true));
      if (!(await filled)) return ((filled = null), lazyLoadFailed());
      window.objKebabRows?.(menu);
      // The phone's action sheet, as `kebabMenu` opens (`openKebabSheet`).
      if (window.matchMedia(PHONE_ACTION_SHEET).matches) {
        openKebabSheet(menu, opener, "Note actions");
        return;
      }
      if (menu.classList.contains("hidden")) openActionMenu(menu, opener);
      else closeActionMenus();
    });
    opener.classList.add("icon-only");
    opener.setAttribute("aria-haspopup", "menu");
    opener.setAttribute("aria-expanded", "false");

    // **Built on first open, not on render: a scale fix.** This menu is about 50
    // nodes and `entryItem()` builds one per note card, on every renderEntries()
    // (every search keystroke, sort, filter and save); a 2,500-note notebook built
    // over a hundred thousand hidden nodes nobody opens. The opener renders eagerly
    // (it carries the aria state and a tab stop); the rows are `fillEntryMenu`
    // (entry-menu.js, lazy), awaited by the opener so `openActionMenu` finds a first item.
    let filled = null;

    wrap.append(opener, menu);
    return wrap;
  }

  //: The draft's Publish button and menu row are this file's only callers (moved from note-cards.js for the boot gzip budget, 2026-11-11).
  async function publishDraft(entry) {
    try {
      await apiJson(`/entries/${entry.id}`, { method: "PUT", body: JSON.stringify({ is_draft: false }) });
      entry.is_draft = false;
      pushEntryPutUndo(entry.id, "Published a draft", { is_draft: true }, { is_draft: false });
      await refreshEntries([entry.id]);
      toast(voiceLine("done", "Published"));
    } catch (error) {
      toast(error.message || voiceLine("failed", "publish that draft"), true);
    }
  }
  //: The sheet's head already says the note's name, so the card inside does
  //: not say it again (audit 1031 N14): its own `.entry-title`, or the opening
  //: heading of a note that has no stored title. Text compared with the
  //: clipped head, so a long heading still matches.
  function dropRepeatedTitle(root, title) {
    root.querySelector(".entry-title")?.remove();
    const shown = root.querySelector(".entry-content");
    //: A clipped note's card fills in the whole text once it arrives (`fillWhole`, entry-card.js): its heading again.
    if (shown && !shown.titled) shown.titled = shown.addEventListener("note-whole", () => dropRepeatedTitle(shown.parentNode, title)) || 1;
    const first = shown?.firstElementChild;
    const said = (first?.textContent || "").replace(/\s+/g, " ").trim();
    if (first && /^H[1-6]$/.test(first.tagName) && said && title.startsWith(said.slice(0, 80))) first.remove();
  }
  entryItem.dropRepeatedTitle = dropRepeatedTitle;

  entryItem.heldMark = heldCategoryMark;
  Object.assign(window, { entryItem, noteCardBody });
})();
