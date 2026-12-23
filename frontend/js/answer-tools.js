// Ask answers, part 4: the tool-call cards and their results. Shares the AnswerKit object with answer-kit.js.
(() => {
  const Kit = window.AnswerKit;

  //: **The live action line: which notes a tool call actually reached for.**
  //:
  //: Asked for: "is it also possible to have live action lines show on the chat
  //: ui, to show and visually show as the ai accesses specific notes, files and
  //: stuff??"
  //:
  //: The transcript already said *that* a tool ran, and hid what it returned in
  //: a JSON disclosure. What it could not say is *which note*, and an id inside
  //: a blob of JSON is not something a person can act on, which is the same
  //: complaint that produced the command palette's note links.
  //:
  //: The backend reads these from the tool's own result rather than from the
  //: arguments it was called with, so this row says what happened rather than
  //: what the model asked for. Chips open the note, like every other note chip
  //: in this app; nothing renders when a call touched nothing.
  // Notes and documents share an id space only by accident, id 12 is a
  // different object in each table, so the chip has to carry the kind the
  // backend decided (`_touched_kind`) and route on it. Clicking a document
  // chip through `flashEntry` would open an unrelated note, or nothing.
  const TOUCHED_KINDS = {
    note: { icon: thingIcon("note"), title: "Open this note", open: (id) => openThing("note", id) },
    document: { icon: thingIcon("document"), title: "Open this document", open: (id) => openThing("document", id) },
    //: A mind map the turn read or built (MINDMAP_PLAN.md §5 item 12: "the chat
    //: transcript"). Deliberately a row in *this* table rather than a new panel:
    //: the four map tools already report what they touched through the same
    //: `touched` channel every other tool uses, so a map becomes a chip in the
    //: line that already exists. `preview: false` because a map's preview is a
    //: picture, not markdown: `toolPreviewBody` fetches `/entries/{id}` and
    //: renders it, which for a board would render the string "# My map".
    map: {
      icon: thingIcon("map"),
      title: "Open this mind map",
      open: (id) => openThing("map", id),
      preview: false,
    },
  };

  //: **A tool result as things with actions, one renderer per kind** (PLAN.md
  //: §4 A1). `TOUCHED_KINDS` above covers the two kinds the backend's `touched`
  //: list has ever carried; `cards.py` now sends five, because a file, a board
  //: and a reminder are equally openable and had no representation at all, a
  //: `search_files` result was a JSON blob behind a disclosure, and every
  //: reminder the agent set was a sentence.
  //:
  //: Deliberately the *same* chip-opens-a-card interaction the touched row
  //: already had, rather than a second strip beside it: the chip is the handle
  //: and the panel it opens is the card, with that kind's real actions under
  //: it. `toolTouchedRow` is now a thin adapter onto this, so an old saved
  //: transcript (which has only `touched`) renders through exactly one code
  //: path, not a fork that ages differently.
  //:
  //: Nothing here interpolates user text into markup, every label goes through
  //: `setLabel`/`textContent`, and the note and document bodies go through the
  //: app's own markdown renderer, the same as everywhere else.
  const CARD_KINDS = {
    note: {
      icon: thingIcon("note"),
      title: "Open this note",
      open: (item) => openThing("note", item.id),
      actions: (item) => [
        smallButton("ph:pencil-simple Edit", "Open this note with the editor on", () => {
          //: The same two steps the note list's own Edit does, in the order that
          //: works from here: `flashEntry` switches tab and re-renders, and
          //: the note slice (`appState.get("note")`) is what that render reads to open the editor. Set it
          //: first and the jump would clear it.
          flashEntry(item.id);
          openNoteEditor(item.id);
        }),
      ],
    },
    document: {
      icon: thingIcon("document"),
      title: "Open this document",
      open: (item) => openThing("document", item.id),
    },
    file: {
      icon: thingIcon("file"),
      title: "Find this file in the Library",
      //: `focusLibraryFile` (library.js) picks Images or Files from the url and
      //: searches for the name, the three steps this would otherwise be.
      open: (item) => focusLibraryFile(item.label, item.url || item.label),
      actions: (item) =>
        isPictureName(item.url)
          ? [
              smallButton("ph:image View", "Open the full-size image", () =>
                openLightbox([{ filename: item.label, getUrl: () => mediaSrc(item.url) }], 0),
              ),
            ]
          : [],
      //: No fetch: a file's own reading is already on the card as `snippet`
      //: (the OCR/caption line `search_files` returned), and re-reading a
      //: scanned PDF to show one line of it would be the expensive way to say
      //: the same thing. An image gets the lightbox instead, which is the real
      //: full-size view rather than a thumbnail.
      preview: (item, holder) => cardTextPreview(item, holder, "Nothing was read out of this file."),
    },
    board: {
      icon: thingIcon("board"),
      title: "Open this board",
      //: `id` is genuinely nullable here and that is not sloppiness: `null` is
      //: the default board, which is what every whiteboard tool means when it
      //: is given no `board_id` (see `_whiteboard_board_filter` in
      //: ai/tools/whiteboard.py). `?? null` keeps that meaning intact.
      open: (item) => openWhiteboardBoard(item.id ?? null),
      preview: (item, holder) => cardTextPreview(item, holder, "An empty board."),
    },
    //: A mind map the turn read or built (MINDMAP_PLAN.md §5 item 12). Opens
    //: the board; its "preview" is one line, because a board's Entry content is
    //: the single line `# My map` and rendering that as the map would look like
    //: an empty map. `cards.py` sends these as `board`, this entry covers the
    //: `touched` fallback, which names the kind `map`.
    map: {
      icon: thingIcon("map"),
      title: "Open this mind map",
      open: (item) => openWhiteboardBoard(item.id ?? null),
      preview: (item, holder) => cardTextPreview(item, holder, "A mind map: open it to see the tree."),
    },
    reminder: {
      icon: thingIcon("reminder"),
      title: "Open this reminder",
      open: (item) => openThing("reminder", item.id),
      //: Always made, and hidden while the reminder is settled, so an undo anywhere brings it back.
      actions: (item) => {
        const done = smallButton("ph:check-circle Mark done", "Complete this reminder", () =>
          lazyScript("/js/reminder-follow.js").then(() => followReminder.done(item.id)));
        done.classList.add("reminder-card-done");
        done.classList.toggle("hidden", Boolean(item.done || item.gone));
        return [done];
      },
      preview: (item, holder) => {
        const line = document.createElement("div");
        line.className = "tool-preview-body";
        const draw = () => {
          const due = item.due_at ? new Date(item.due_at) : null;
          const when = due && !Number.isNaN(due.valueOf()) ? ` ${whenText(due)}` : "";
          line.textContent = item.gone ? "In the bin." : item.done ? `Done${when}` : when ? `Due${when}` : "No due date.";
          holder.parentElement?.querySelector(".reminder-card-done")?.classList.toggle("hidden", Boolean(item.done || item.gone));
        };
        draw();
        holder.replaceChildren(line);
        lazyScript("/js/reminder-follow.js").then(() => followReminder(item.id, holder, (now) => { Object.assign(item, now); draw(); }, item)).catch(() => {});
      },
    },
  };

  //: The preview for a kind whose text the card already carries. `empty` is
  //: said out loud rather than left blank: a panel that opens on nothing reads
  //: as a failure to load, which is a different fact from "this file had no
  //: text in it".
  function cardTextPreview(item, holder, empty) {
    holder.replaceChildren();
    const body = document.createElement("div");
    body.className = "tool-preview-body";
    body.textContent = item.snippet || empty;
    if (!item.snippet) body.classList.add("muted");
    holder.appendChild(body);
  }

  //: The writes a plan's step will make, said before it runs (row 3, the
  //: server's `plan_writes`): the exact act, the tool it names, or that it reads.
  function planStepWrites(writes) {
    //: A div, not a styled span: the boot stylesheet is at its byte cap.
    const line = document.createElement("div");
    line.className = "plan-step-writes muted";
    line.textContent = writes?.length ? `Writes: ${writes.join("; ")}` : "Reads only";
    return line;
  }

  function pushAgentChangeUndo(change, call) {
    if (!change?.undo) return;
    let inverse = change.undo;
    const exec = (body) => apiJson("/chat/tools/execute", { method: "POST", body: JSON.stringify(body) });
    const key = JSON.stringify(change.undo);
    agentUndoActions.set(key, pushUndo(
      (change.label || change.tool).replace(/^ph:[\w-]+\s*/, ""),
      () => exec({ name: inverse.tool, arguments: inverse.arguments, steps: inverse.steps, sig: inverse.sig }).then(refreshAfterToolChanges),
      async () => {
        const again = await exec({ name: call.name, arguments: call.arguments, sig: change.redo_sig });
        inverse = again.undo || inverse;
        refreshAfterToolChanges();
      }
    ));
  }

  //: **The plan, approved once** (row 3, the Copilot agent panel's shape): the
  //: steps and what each will write, then Run the plan or Not now. Nothing runs
  //: until it is pressed; a destructive step still asks on its own card.
  function planProposalCard(holder, event, run) {
    const card = document.createElement("div");
    card.className = "tool-confirm plan-proposal";
    const head = document.createElement("p");
    setLabel(head, `ph:compass ${event.goal}`);
    const list = document.createElement("ol");
    list.className = "plan-steps";
    event.steps.forEach((step, index) => {
      const item = document.createElement("li");
      item.textContent = step;
      item.appendChild(planStepWrites(event.writes?.[index]));
      list.appendChild(item);
    });
    const row = document.createElement("div");
    row.className = "row";
    row.append(
      smallButton(event.runLabel || "Run the plan", "Run every step; each one's writes are listed above and can be undone", () => {
        card.replaceWith(toolChip(`ph:play ${event.running || `Running ${nounCount(event.steps.length, "step")}`}`));
        run();
      }, false),
      smallButton("Not now", "Run nothing", () => card.replaceWith(toolChip("ph:x Not run: nothing was changed.")))
    );
    card.append(head, list, row);
    //: Open until a press settles it; the page tells the server so a typed yes or no reaches it (`chatHistoryToSend`, `ai/consent.py`).
    if (event.consent_id) {
      card.dataset.pendingAct = card.dataset.askedAct = event.ask_label || "";
      card.consentId = event.consent_id;
    }
    holder.appendChild(card);
    return card;
  }

  //: **What the tool touched, shown rather than named.** Asked for: "the chat
  //: and agent should be the ultimate notebook handler, drafting and previewing
  //: notes … showing rendered note previews then user can edit".
  //:
  //: A chip alone could only take you away from the conversation: press it and
  //: you are in the Notes tab, having lost the answer you were reading. So the
  //: chip *opens the thing in place*, rendered with the app's own markdown
  //: renderer, with Open and Edit under it, and pressing it again closes it.
  //: Leaving is now a decision rather than the only option.
  //:
  //: Fetched on demand, never carried in the tool event: a replayed transcript
  //: (a conversation reopened days later) then previews the note as it is now,
  //: not as it was, and a turn that touched six notes does not put six note
  //: bodies into the message that stores it.
  async function toolPreviewBody(item, holder) {
    setLabel(holder, "ph:spin Loading the preview…");
    try {
      if (item.kind === "document") {
        const doc = await apiJson(`/documents/${item.id}`);
        holder.replaceChildren();
        const title = document.createElement("strong");
        title.textContent = doc.title || `Document #${item.id}`;
        const body = document.createElement("div");
        body.className = "tool-preview-body";
        renderMarkdown(body, doc.content || "");
        holder.append(title, body);
      } else {
        const entry = await apiJson(`/entries/${item.id}`);
        holder.replaceChildren();
        const body = document.createElement("div");
        body.className = "tool-preview-body";
        renderMarkdown(body, entry.content || "");
        holder.appendChild(body);
      }
    } catch (error) {
      holder.replaceChildren();
      const failed = document.createElement("p");
      failed.className = "muted";
      //: The real reason, not a euphemism: a deleted note and an unreachable
      //: backend are different problems and only one of them is worth retrying.
      failed.textContent = error?.message || "That note could not be loaded.";
      holder.appendChild(failed);
    }
  }

  //: **A tool result as things with actions, one renderer per kind** (PLAN.md
  //: §4 A1). `TOUCHED_KINDS` above covers the two kinds the backend's `touched`
  //: list has ever carried; `cards.py` now sends five, because a file, a board
  //: and a reminder are equally openable and had no representation at all, a
  //: `search_files` result was a JSON blob behind a disclosure, and every
  //: reminder the agent set was a sentence.
  //:
  //: Deliberately the *same* chip-opens-a-card interaction the touched row
  //: already had, rather than a second strip beside it: the chip is the handle
  //: and the panel it opens is the card, with that kind's real actions under
  //: it. `toolTouchedRow` is now a thin adapter onto this, so an old saved
  //: transcript (which has only `touched`) renders through exactly one code
  //: path, not a fork that ages differently.
  //:
  //: Nothing here interpolates user text into markup, every label goes through
  //: `setLabel`/`textContent`, and the note and document bodies go through the
  //: app's own markdown renderer, the same as everywhere else.
  const CARD_KINDS = {
    note: {
      icon: "ph:note",
      title: "Open this note",
      open: (item) => flashEntry(item.id),
      actions: (item) => [
        smallButton("ph:pencil-simple Edit", "Open this note with the editor on", () => {
          //: The same two steps the note list's own Edit does, in the order that
          //: works from here: `flashEntry` switches tab and re-renders, and
          //: the note slice (`appState.get("note")`) is what that render reads to open the editor. Set it
          //: first and the jump would clear it.
          flashEntry(item.id);
          openNoteEditor(item.id);
        }),
      ],
    },
    document: {
      icon: "ph:file-text",
      title: "Open this document",
      open: (item) => openDocumentFromNote(item.id),
    },
    file: {
      icon: "ph:paperclip",
      title: "Find this file in the Library",
      //: `focusLibraryFile` (library.js) picks Images or Files from the url and
      //: searches for the name, the three steps this would otherwise be.
      open: (item) => focusLibraryFile(item.label, item.url || item.label),
      actions: (item) =>
        isPictureName(item.url)
          ? [
              smallButton("ph:image View", "Open the full-size image", () =>
                openLightbox([{ filename: item.label, getUrl: () => mediaSrc(item.url) }], 0),
              ),
            ]
          : [],
      //: No fetch: a file's own reading is already on the card as `snippet`
      //: (the OCR/caption line `search_files` returned), and re-reading a
      //: scanned PDF to show one line of it would be the expensive way to say
      //: the same thing. An image gets the lightbox instead, which is the real
      //: full-size view rather than a thumbnail.
      preview: (item, holder) => cardTextPreview(item, holder, "Nothing was read out of this file."),
    },
    board: {
      icon: "ph:squares-four",
      title: "Open this board",
      //: `id` is genuinely nullable here and that is not sloppiness: `null` is
      //: the default board, which is what every whiteboard tool means when it
      //: is given no `board_id` (see `_whiteboard_board_filter` in
      //: ai/tools/whiteboard.py). `?? null` keeps that meaning intact.
      open: (item) => openWhiteboardBoard(item.id ?? null),
      preview: (item, holder) => cardTextPreview(item, holder, "An empty board."),
    },
    //: A mind map the turn read or built (MINDMAP_PLAN.md §5 item 12). Opens
    //: the board; its "preview" is one line, because a board's Entry content is
    //: the single line `# My map` and rendering that as the map would look like
    //: an empty map. `cards.py` sends these as `board`, this entry covers the
    //: `touched` fallback, which names the kind `map`.
    map: {
      icon: "ph:tree-structure",
      title: "Open this mind map",
      open: (item) => openWhiteboardBoard(item.id ?? null),
      preview: (item, holder) => cardTextPreview(item, holder, "A mind map: open it to see the tree."),
    },
    reminder: {
      icon: "ph:alarm",
      title: "Open this reminder",
      open: (item) => flashReminder(item.id),
      //: Always made, and hidden while the reminder is settled, so an undo anywhere brings it back.
      actions: (item) => {
        const done = smallButton("ph:check-circle Mark done", "Complete this reminder", () =>
          lazyScript("/js/reminder-follow.js").then(() => followReminder.done(item.id)));
        done.classList.add("reminder-card-done");
        done.classList.toggle("hidden", Boolean(item.done || item.gone));
        return [done];
      },
      preview: (item, holder) => {
        const line = document.createElement("div");
        line.className = "tool-preview-body";
        const draw = () => {
          const due = item.due_at ? new Date(item.due_at) : null;
          const when = due && !Number.isNaN(due.valueOf()) ? ` ${whenText(due)}` : "";
          line.textContent = item.gone ? "In the bin." : item.done ? `Done${when}` : when ? `Due${when}` : "No due date.";
          holder.parentElement?.querySelector(".reminder-card-done")?.classList.toggle("hidden", Boolean(item.done || item.gone));
        };
        draw();
        holder.replaceChildren(line);
        lazyScript("/js/reminder-follow.js").then(() => followReminder(item.id, holder, (now) => { Object.assign(item, now); draw(); }, item)).catch(() => {});
      },
    },
  };

  //: One card. `spec` is the `CARD_KINDS` entry for its kind, so the actions
  //: under it are that kind's own: Open plus Edit for a note, Open plus View
  //: for an image, Open plus Mark done for a reminder. Open is the one every
  //: kind has, which is why it is built here rather than in each entry.
  function toolPreviewPanel(item, spec) {
    const panel = document.createElement("div");
    panel.className = "tool-preview";
    const holder = document.createElement("div");
    holder.className = "tool-preview-content";
    const actions = document.createElement("div");
    actions.className = "row tool-preview-actions";
    actions.appendChild(
      smallButton("ph:arrow-square-out Open", spec.title, () => spec.open(item)),
    );
    for (const button of spec.actions?.(item) || []) actions.appendChild(button);
    panel.append(holder, actions);
    //: A kind with no `preview` of its own is one whose body has to be fetched
    //:, notes and documents, which are read fresh so a conversation reopened
    //: days later previews the note as it is *now*.
    (spec.preview || toolPreviewBody)(item, holder);
    return panel;
  }

  //: The chip strip under a tool call. Takes card items that already carry
  //: their `kind`, so both callers: the typed `cards` envelopes and an old
  //: transcript's `touched` list: end up in the same renderer.
  function toolCardChips(items) {
    const row = document.createElement("div");
    row.className = "tool-touched-wrap";
    const chips = document.createElement("div");
    chips.className = "row tool-touched";
    const previews = document.createElement("div");
    previews.className = "tool-previews";
    for (const item of items) {
      // Older transcripts (stored before `kind` existed) have notes only.
      const spec = CARD_KINDS[item.kind] || CARD_KINDS.note;
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip result-reason-chip result-reason-connected tool-touched-chip";
      //: The label is the thing's own first words, straight off the tool event,
      //: so it is Markdown and is rendered as such. 120 rather than a tight cut:
      //: the strip already ellipsises in CSS, and cutting here would flatten
      //: every label long enough to need it.
      setNoteLabel(chip, spec.icon, item.label || `#${item.id}`, 120);
      //: A kind with `preview: false` opens rather than expands, because there
      //: is nothing sensible to inline. A map's content as an Entry is the
      //: single line `# My map`, so the in-place preview every other kind gets
      //: would show that string and call it the map, worse than no preview,
      //: because it looks like the map is empty.
      if (spec.preview === false) {
        chip.title = spec.title;
        chip.addEventListener("click", (clickEvent) => {
          clickEvent.stopPropagation();
          spec.open(item.id);
        });
        chips.appendChild(chip);
        continue;
      }
      chip.setAttribute("aria-expanded", "false");
      chip.title = `${spec.title}: press to preview it here`;
      let panel = null;
      chip.addEventListener("click", (clickEvent) => {
        clickEvent.stopPropagation();
        if (panel) {
          panel.remove();
          panel = null;
          chip.setAttribute("aria-expanded", "false");
          chip.classList.remove("active");
          return;
        }
        panel = toolPreviewPanel(item, spec);
        previews.appendChild(panel);
        chip.setAttribute("aria-expanded", "true");
        chip.classList.add("active");
      });
      chips.appendChild(chip);
    }
    row.append(chips, previews);
    return row;
  }

  //: The typed envelopes `ai/cards.py` sends: `[{kind, items:[…]}]`, already in
  //: kind order and already capped per kind. Flattened onto one strip on
  //: purpose: a tool call that touched a note, its board and a reminder is one
  //: action, and three headed sections would make it read as three.
  function toolCardsRow(cards) {
    if (!Array.isArray(cards)) return null;
    const items = [];
    for (const group of cards) {
      if (!group || !Array.isArray(group.items)) continue;
      for (const item of group.items) {
        if (item && (item.id !== undefined || group.kind === "board")) {
          items.push({ ...item, kind: group.kind });
        }
      }
    }
    return items.length ? toolCardChips(items) : null;
  }

  function toolTouchedRow(touched) {
    if (!Array.isArray(touched) || !touched.length) return null;
    return toolCardChips(touched);
  }

  //: What `serialise` needs to write this row back out, parked on the node
  //: itself. The transcript is rebuilt by walking the DOM, and a chip's
  //: arguments, result summary and touched items have no representation there, 
  //: scraping `textContent` recovered the label and lost everything else, so a
  //: reopened conversation showed less of itself the second time you looked at
  //: it. Stored as a property rather than a `data-` attribute because a result
  //: summary runs to 4000 characters and does not belong in an attribute.
  function markToolStep(node, step) {
    node.toolStep = step;
    return node;
  }

  function toolChip(label, ok = true, event = null) {
    //: A web search that failed because SearXNG is down gets the same row the
    //: web panel shows (INBOX 1556), told by the event's `reason`, not its words.
    if (!ok && event?.reason === "searxng_down" && !event.downDrawn) {
      const chip = toolChip(label, ok, { ...event, downDrawn: true });
      const wrap = document.createElement("div");
      wrap.className = "tool-chip-wrap";
      wrap.append(chip);
      ensureModule("webClip").then(() => searxngDownRow()).then((row) => wrap.append(row));
      return markToolStep(wrap, chip.toolStep);
    }
    //: A failed web step that is not SearXNG being down gets its own Try again:
    //: a search runs again in the web panel (the panel's own retry), a page is
    //: fetched again and kept (`/websearch/stored/refetch`).
    const webTool = event?.tool === "web_search" ? "query" : event?.tool === "read_url" ? "url" : "";
    if (!ok && webTool && event.reason !== "searxng_down" && !event.retryDrawn && event.arguments?.[webTool]) {
      const chip = toolChip(label, ok, { ...event, retryDrawn: true });
      const wrap = document.createElement("div");
      wrap.className = "tool-chip-wrap";
      const again = smallButton("ph:arrow-clockwise Try again", "Try this web step again", async () => {
        const value = String(event.arguments[webTool]);
        if (webTool === "query") {
          await ensureModule("webClip");
          $("web-query").value = value;
          toggleWebPanel(true);
          return runWebSearch();
        }
        again.disabled = true;
        try {
          await apiJson("/websearch/stored/refetch", { method: "POST", body: JSON.stringify({ url: value }) });
          again.replaceWith(Object.assign(document.createElement("span"), { className: "muted", textContent: "Fetched again." }));
        } catch (error) {
          again.disabled = false;
          toast(error.message || voiceLine("failed", "fetch that page"), "info");
        }
      });
      wrap.append(chip, again);
      return markToolStep(wrap, chip.toolStep);
    }
    const step = {
      kind: "tool",
      label,
      ok,
      arguments: event?.arguments || null,
      result_summary: event?.result_summary || null,
      touched: event?.touched || null,
      //: Saved with the turn, so a reopened conversation gets its cards back, 
      //: the same reason `touched` is here. Both are kept: a transcript written
      //: before `cards` existed still has `touched`, and `cardsRow` below falls
      //: back to it rather than showing a call that touched things as one that
      //: touched nothing.
      cards: event?.cards || null,
    };
    //: **Cards first, `touched` as the fallback.** They describe the same call,
    //: so drawing both would list every note twice; `cards` is the superset
    //: (five kinds against two), and `touched` is what an old saved turn has.
    const cardsRow = () => toolCardsRow(event?.cards) || toolTouchedRow(event?.touched);
    if (event && (event.arguments || event.result_summary)) {
      const details = document.createElement("details");
      details.className = `tool-chip ${ok ? "" : "tool-chip-error"}`.trim();
    
      const summary = document.createElement("summary");
      setLabel(summary, label);
      details.appendChild(summary);

      const body = document.createElement("div");
      body.className = "tool-chip-body";
      if (event.arguments && Object.keys(event.arguments).length > 0) {
        const argsPre = document.createElement("pre");
        argsPre.className = "tool-chip-args";
        argsPre.textContent = JSON.stringify(event.arguments, null, 2);
        body.appendChild(argsPre);
      }
      if (event.result_summary) {
        const resPre = document.createElement("pre");
        resPre.className = "tool-chip-result";
        resPre.textContent = event.result_summary;
        body.appendChild(resPre);
      }
      details.appendChild(body);
      //: Outside the disclosure on purpose: the whole point is that it is
      //: visible while the call is happening, without a click.
      const touched = cardsRow();
      if (touched) {
        const wrap = document.createElement("div");
        wrap.className = "tool-chip-wrap";
        wrap.append(details, touched);
        return markToolStep(wrap, step);
      }
      return markToolStep(details, step);
    }

    const item = document.createElement("div");
    item.className = `tool-chip ${ok ? "" : "tool-chip-error"}`.trim();
    setLabel(item, label);
    const touched = cardsRow();
    if (touched) {
      const wrap = document.createElement("div");
      wrap.className = "tool-chip-wrap";
      wrap.append(item, touched);
      return markToolStep(wrap, step);
    }
    return markToolStep(item, step);
  }

  //: A reopened turn's saved cards; an offer is drawn from the answer's support.
  renderToolConfirm.saved = (handles, { acts }) => {
    for (const act of acts || []) if (act.type !== "offer") renderToolConfirm(act.type === "act" ? handles.timeline.holder : handles.recordsHolder, act);
  };

  // A destructive tool call parked for approval (Wave G). Nothing has
  // happened yet: Allow (tool-consent.js) runs it through the server's guard.
  function renderToolConfirm(holder, event) {
    //: An act's card lives with the composer's page code (ask-compose.js).
    if (event.type === "act") return ensureModule("askCompose").then(() => renderActCard(holder, event));
    if (event.state === "cancelled" || event.state === "done") return void holder.appendChild(toolChip(event.state === "done" ? `ph:check-circle ${event.summary || event.label || event.name}` : "ph:x Cancelled: nothing was changed."));
    const card = document.createElement("div");
    card.className = "tool-confirm";
    //: Open until Allow or Decline settles it; a typed yes or no reaches it through the next turn (`chatHistoryToSend`).
    card.dataset.pendingAct = card.dataset.askedAct = event.label || event.name;
    card.consentId = event.consent_id || "";
    holder.appendChild(card);
    Kit.chatScrollToEnd();
    //: The asking itself (what, why, the three answers, the suggested edit) is
    //: tool-consent.js, fetched with the first card. A failed fetch leaves the card's sentence and
    //: a typed yes or no, which `chatHistoryToSend` still carries.
    return lazyScript("/js/tool-consent.js").then((loaded) => {
      if (loaded) return drawToolConsent(card, event);
      setLabel(card.appendChild(document.createElement("p")), `ph:warning Atlas wants to: ${event.label || event.name}. Type yes or no.`);
    });
  }

  //: "open settings", "go to the graph" (decision 38): the place, opened.
  function actNavigate(surface, detail = {}) {
    if (surface === "clock") {
      //: A length said starts the timer, with Undo (L-general-4731): a timer harms nothing.
      ensureModule("utilities").then(() => {
        openClockPanel(detail.tab || "timer");
        if (!detail.minutes || detail.tab === "stopwatch") return;
        let clock = startUtilityTimer(detail.minutes);
        offerUndo("Start a timer", `${clock.name} timer started`, () => utilityOps.drop(clock), () => {
          clock = startUtilityTimer(detail.minutes);
        });
      });
    } else if (surface === "settings") openSettingsModal();
    else if (surface === "goals") switchTab("notes").then(() => showNotesSection("goals"));
    else if (PLACES[surface]) PLACES[surface](detail);
    //: A part smaller than a tab ("open backup settings", "go to the bin"): `place_acts` names the feature.
    else if (surface.startsWith("reveal:")) revealFeature(surface.slice(7));
    else switchTab(surface);
  }

  //: Things made where they live (L-chat-1112, `place_acts`): the press there is the consent.
  const PLACES = {
    "todays-note": () => openTodaysPage(),
    dictate: () => $("mic-chat")?.click(),
    screensaver: (detail) => screensaverDo("start", detail.scene),
    "board-create": () => revealFeature("board-create"),
    "doc-new": (detail) =>
      detail.title
        ? createDocumentNamed(detail.title).then((doc) => doc && chatOpenActTarget({ kind: "document", id: doc.id }))
        : revealFeature("doc-new"),
    //: The page is fetched only on the toast's press, and only with the web on (quick-note.js `clipPastedLink`).
    clip: (detail) =>
      prefsCache?.web_search_enabled
        ? toastAction("Save this page as a note of its own?", "Clip the page", () => clipPastedLink(detail.url))
        : toast("Clipping a page needs the web on: Settings, Web search."),
  };

  function refreshAfterToolChanges() {
    loadEntries().catch(() => {});
    loadReminders().catch(() => {});
    loadMostUsed();
    //: A Chat act may have changed a preference the page reads live (the
    //: template picker reads prefsCache.custom_templates, L-chat-289).
    apiJson("/preferences").then((prefs) => { prefsCache = prefs; }).catch(() => {});
  }

  //: Turn every control inside a rendered fragment into inert markup, keeping
  //: its text and its classes. Used where a rendered preview is placed inside a
  //: card that is itself clickable: the preview should still *look* like the
  //: note, and must not contain a second thing to press.
  function deactivateControls(root) {
    for (const node of root.querySelectorAll("a, button, input, [tabindex]")) {
      if (node.tagName === "INPUT") {
        node.disabled = true;
        node.tabIndex = -1;
        continue;
      }
      const flat = document.createElement("span");
      flat.className = node.className;
      while (node.firstChild) flat.appendChild(node.firstChild);
      node.replaceWith(flat);
    }
  }
  Object.assign(Kit, { actNavigate, deactivateControls });
  //: After an act card is settled, focus goes to the box it was asked in, never the card's Undo: the next Space took the
  //: change back (blind test 1222). A finger keeps `left`, or the keyboard would open over it. `gone` is what `left` replaces.
  toolChip.settled = settledFocus;
  function settledFocus(holder, left, gone) {
    gone?.replaceWith(left);
    const box = document.getElementById(holder.closest("#command-palette-overlay") ? "command-palette-input" : holder.closest("#tab-notes") ? "question" : "chat-input");
    left.tabIndex = -1;
    (box?.checkVisibility() && !matchMedia("(pointer: coarse)").matches ? box : left).focus({ preventScroll: true });
  }

  Object.assign(window, { TOUCHED_KINDS, actNavigate, planProposalCard, planStepWrites, pushAgentChangeUndo, refreshAfterToolChanges, renderToolConfirm, toolChip });
})();
