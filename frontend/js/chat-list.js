// chat-list.js: the chat switcher's list and the opening of one chat. Moved
// out of sheets-selects.js on 2026-11-21 (the boot-script gzip budget, ratchet
// in tests/test_static_compression.py): both are async and reached by a chat
// tab, a search hit or a press, so `LAZY_ENTRY_POINTS.chatList` (lazy-entries.js)
// stands in for them until the first call fetches this file.

//: The empty-state recipe (icon, title, one sentence, one action), drawn here and not
//: shipped in the page (the boot element cap); the grey line it replaces had none of them.
function chatListEmptyState(empty, term) {
  const icon = document.createElement("span");
  icon.className = "empty-icon";
  icon.setAttribute("aria-hidden", "true");
  setLabel(icon, "ph:chats");
  const title = document.createElement("p");
  title.className = "empty-title";
  title.textContent = term ? "No chats match" : "No saved chats yet";
  const hint = document.createElement("p");
  hint.textContent = term ? "The search reads titles and what was said." : "Ask something to start one.";
  empty.replaceChildren(icon, title, hint);
  if (!term) {
    const start = document.createElement("button");
    start.type = "button";
    start.className = "ghost small";
    start.dataset.emptyAction = "new-chat";
    setLabel(start, "ph:plus New chat");
    empty.appendChild(start);
  }
}

//: The ⋯ menu's rows for one saved chat, pin to delete (`loadConversationList`).
//: A property of the list's loader, not a name of its own (the global-scope ratchet, L-chat-1654).
loadConversationList.menuItems = function conversationMenuItems(conversation) {
  const items = [];
  items.push(
    makeMenuItem(
      conversation.pinned ? "ph:push-pin-slash Unpin" : "ph:push-pin Pin",
      conversation.pinned ? "Let this chat sort by date again" : "Keep this chat at the top",
      async () => {
        await apiJson(`/conversations/${conversation.id}/pin`, {
          method: "PUT",
          body: JSON.stringify({ pinned: !conversation.pinned }),
        });
        chatWriteRecord("chatPinUndo", conversation.id, !conversation.pinned);
        loadConversationList();
      }
    )
  );
  items.push(
    makeMenuItem("ph:pencil-simple Rename", "Rename this chat", async () => {
      const next = await promptTitle("Rename this chat", conversation.title);
      if (!next) return;
      await apiJson(`/conversations/${conversation.id}`, {
        method: "PUT",
        body: JSON.stringify({ title: next }),
      });
      chatWriteRecord("chatTitleUndo", conversation.id, conversation.title, next);
      if (chatConv.id === conversation.id) $("chat-title").textContent = next;
      loadConversationList();
    })
  );
  items.push(
    makeMenuItem("ph:folder Move to folder", "File this chat in a folder, make one, or manage folders", async () => {
      if (await lazyScript("/js/chat-order.js")) ChatOrder.move(conversation);
    }),
    makeMenuItem("ph:stack Move to space…", "Move this chat to another space", () => moveThingsToSpace("chat", [conversation.id], loadConversationList))
  );
  items.push(
    makeMenuItem("ph:sparkle Name with Atlas", "Let Atlas name this chat", async () => {
      //: Asked for, so answered directly: the activity notice below obeys
      //: "AI activity: panel only", and with that set the click showed
      //: nothing at all, start or finish (the owner at release).
      toast("Atlas is naming this chat…");
      const named = await apiJson(`/conversations/${conversation.id}/retitle`, {
        method: "POST",
      }).catch((e) => {
        toast(e.message, true);
        return null;
      });
      if (!named) return;
      if (chatConv.id === conversation.id) $("chat-title").textContent = named.title;
      if (named.title === conversation.title) toast(voiceLine("done", "Kept the first question as the title"));
      else chatWriteRecord("chatTitleUndo", conversation.id, conversation.title, named.title, named.ai_named ? `Named “${named.title}”.` : "Used the first question as the title.");
      loadConversationList();
    })
  );
  items.push(appLinkMenuItem("chat", conversation.id));
  items.push(
    // Not destructive, so not grouped with Delete below, same "keep it,
    // but out of the way" action Notes already has for entries (BACKLOG
    // §30b's named remaining scope: chats and documents). Reachable
    // again from the Library's Shelved filter.
    makeMenuItem("ph:archive Archive", "Keep it, but out of the way, not deleted", async () => {
      await apiJson(`/conversations/${conversation.id}/archive`, { method: "PUT" });
      if (chatConv.id === conversation.id) newChatConversation();
      //: Awaited, so the row is gone by the time the toast says where it went (AI21).
      await loadConversationList();
      chatWriteRecord("chatArchiveUndo", conversation.id, conversation.title);
    })
  );
  items.push(
    makeMenuItem("ph:trash Delete", "Delete this chat", async () => {
      if (!(await confirmDialog(`Delete the chat “${conversation.title || "Untitled"}”?`))) return;
      const gone = await apiJson(`/conversations/${conversation.id}`, { method: "DELETE" });
      chatDeleteUndo(gone);
      if (chatConv.id === conversation.id) newChatConversation();
      loadConversationList();
    })
  );
  return items;
};

//: Which sidebar row is the open chat, read from `chatConv` (a new, unsaved chat has no row, so none is marked).
loadConversationList.current = function () {
  for (const li of $("conversation-list").children) {
    const open = chatConv.id !== null && li.dataset.convId === String(chatConv.id);
    li.classList.toggle("active-conv", open);
    li.setAttribute("aria-current", open ? "true" : "false");
  }
};

async function loadConversationList() {
  //: Placeholders while the list is on its way, and no "no saved chats"
  //: until the answer says so (INBOX 435 (6), skeletons.js).
  const list = $("conversation-list");
  showSkeletons(list, 4, "li");
  if (!list.children.length || list.querySelector(".skeleton")) $("conv-empty").classList.add("hidden");
  //: A failed read says so with Try again; "No saved chats yet" is for a list that came back empty.
  //: The search box asks the server, which reads titles and message text (E47).
  const term = $("chat-sidebar-search").value.trim();
  const asked = (loadConversationList.n = -~loadConversationList.n); // the newest read owns the list
  //: The sort and grouping are `chat-order.js`'s (lazy): the server holds the view, so a typed "sort my chats by name" changes it too.
  const ordering = lazyScript("/js/chat-order.js").then((ok) => ok && ChatOrder.load());
  //: Folders (chat-folders.js, L-chat-300): none while searching, where a hit is a flat list.
  const foldering = lazyScript("/js/chat-folders.js").then((ok) => ok && (term ? [] : ChatFolders.load()));
  const loaded = await loadSurface($("conv-empty"), "your chats", () => apiJson(`/conversations?q=${encodeURIComponent(term)}`));
  const [view, kept] = await Promise.all([ordering, foldering]).catch(() => []);
  clearSkeletons(list); //: with the rows: taken out before these waits, the list stood empty and was measured empty
  if (asked !== loadConversationList.n) return;
  if (!loaded) return list.replaceChildren();
  if (view && !$("chat-sidebar-view").firstChild) ChatOrder.mount();
  //: A folder is every name a chat wears and every empty one kept; its chats leave the sorted list below.
  const filed = new Map();
  if (kept) for (const chat of loaded) if (chat.folder) filed.set(chat.folder, [...(filed.get(chat.folder) || []), chat]);
  const folders = kept ? [...new Map([...kept.map((f) => [f.name, f.count]), ...[...filed].map(([n, rows]) => [n, rows.length])])].map(([name, count]) => ({ name, count })).sort((a, b) => a.name.localeCompare(b.name)) : [];
  const unfiled = kept ? loaded.filter((chat) => !chat.folder) : loaded;
  const conversations = view ? ChatOrder.rows(unfiled, { ...view, group: view.group === "folder" ? "none" : view.group }, ChatOrder.limit(term)) : unfiled.slice(0, RECENT_CHATS_SHOWN);
  //: Rows keyed by id (L462): an unchanged chat is the node already drawn; one that arrives or goes after the first paint fades.
  list.dataset.group = "chats";
  //: A deleted or archived chat takes the focused row with it: the next one gets it, not the page's body.
  const held = reminderFocusHeld(list);
  loadConversationList.rows.begin(term, list);
  list.replaceChildren();
  const empty = $("conv-empty");
  empty.classList.toggle("hidden", conversations.length > 0 || folders.length > 0);
  if (!conversations.length && !folders.length) chatListEmptyState(empty, term);
  //: One row of the list, keyed by id; `inFolder` indents it under its folder.
  const rowOf = (conversation, inFolder = false) => {
    const sig = `${conversation.id === chatConv.id}|${relativeTime(conversation.last_at)}|${JSON.stringify(conversation)}`;
    const node = loadConversationList.rows.row(conversation.id, sig, () => loadConversationList.row(conversation));
    node.classList.toggle("conv-in-folder", inFolder);
    return node;
  };
  if (kept) {
    ChatFolders.mount();
    const mine = view ? { ...view, group: "none" } : null;
    for (const [name, rows] of filed) filed.set(name, mine ? ChatOrder.rows(rows, mine) : rows);
    ChatFolders.draw(list, folders, filed, rowOf);
  }

  let sawUnpinned = !!view && !["none", "folder"].includes(view.group); // a heading marks each group, so no divider
  for (const conversation of conversations) {
    if (conversation.heading) {
      list.appendChild(ChatOrder.groupRow(conversation.heading));
      continue;
    }
    // One divider between the pinned block and the rest, so "pinned" reads as
    // a section rather than as an unexplained reordering.
    if (!conversation.pinned && !sawUnpinned && list.children.length) {
      const rule = document.createElement("li");
      rule.className = "conv-divider";
      rule.setAttribute("aria-hidden", "true");
      list.appendChild(rule);
    }
    if (!conversation.pinned) sawUnpinned = true;

    list.appendChild(rowOf(conversation));
  }
  loadConversationList.rows.end(list);
  reminderFocusBack(list, held, "chat-sidebar-search");
}

loadConversationList.rows = windowRows.keyed();

//: One saved chat's row (`loadConversationList`).
loadConversationList.row = function (conversation) {
  const li = document.createElement("li");
  if (conversation.id === chatConv.id) li.classList.add("active-conv");
  if (conversation.pinned) li.classList.add("pinned-conv");
  Object.assign(li.dataset, { at: conversation.last_at, turns: conversation.turns, convId: conversation.id });

  //: **The whole row opens the chat, not just the words in it.** Reported:
  //: "I clicked on other chat conversations in the chat sidebar but the
  //: conversations didnt visibly select in the sidebar." Measured: the
  //: `<li>` is 268x48 and `.conv-title`, which carried the only click
  //: handler: is 211x35. The 6.4px/9.6px padding ring and the gutter kept
  //: clear for the ⋯ are dead: `elementFromPoint` returns the `<li>` at the
  //: row's top edge, bottom edge, left edge and right-hand side alike. So
  //: roughly a third of every row did nothing when clicked, which reads
  //: exactly like a selection that failed rather than a click that missed.
  //:
  //: On the `<li>`, with the actions cluster excluded: a click on the ⋯ (or
  //: on anything inside the menu it opens) is not a request to switch
  //: conversations. `aria-current` says which row is the open one to a
  //: screen reader, which the accent fill says to everyone else.
  li.addEventListener("click", (event) => {
    if (event.target instanceof Element && event.target.closest(".entry-actions, .conv-fork-mark")) return;
    openConversation(conversation.id);
  });
  li.setAttribute("aria-current", conversation.id === chatConv.id ? "true" : "false");
  window.ChatFolders?.wireRow(li, conversation);

  const title = document.createElement("span");
  title.className = "conv-title";
  title.title = "Open this chat";
  //: The row opened on a click only (audit 1028 E36): the title is the
  //: keyboard's way in, Enter or Space, beside the row's own ⋯ button.
  title.tabIndex = 0;
  title.setAttribute("role", "button");
  title.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    openConversation(conversation.id);
  });

  const name = document.createElement("span");
  name.className = "conv-name";
  setLabel(name, `${conversation.pinned ? "ph:push-pin " : ""}${conversation.title}`);
  const meta = document.createElement("span");
  meta.className = "conv-meta muted";
  const bits = [relativeTime(conversation.last_at)];
  if (conversation.turns) {
    bits.push(`${conversation.turns} ${conversation.turns === 1 ? "exchange" : "exchanges"}`);
  }
  meta.textContent = bits[0]; // the time alone (L-ui-modernisation-6970); the count is in the hover, with the date
  //: The hover holds the exact time (OPEN #593); the row reads relative.
  meta.title = [parseServerTime(conversation.last_at)?.toLocaleString(undefined, { dateStyle: "full", timeStyle: "short", ...clockOptions() }), ...bits.slice(1), conversation.tokens && `${formatTokens(conversation.tokens)} tokens`].filter(Boolean).join(" · ");
  title.append(name, meta);
  // The title often isn't the subject: show what was actually asked.
  if (conversation.preview && conversation.preview !== conversation.title) {
    title.title = conversation.preview;
  }
  // One ⋯ instead of three buttons. In a sidebar this narrow they were
  // taking most of the row, leaving a few characters of the chat's name.
  const actions = document.createElement("span");
  actions.className = "entry-actions";
  //: The fork mark (L-chat-1654) leads the title, outside the ⋯ cluster: that one is absolute and hidden at rest.
  if (conversation.forked_from || conversation.forks) {
    const forks = conversation.forks === 1 ? "1 fork" : `${conversation.forks} forks`;
    const mark = smallButton("ph:git-branch", conversation.forked_from ? "Forked from another chat: show the tree" : `${forks}: show the tree`, () => chatForks("tree", conversation.id));
    mark.classList.add("conv-fork-mark");
    mark.setAttribute("aria-label", `Forks of ${conversation.title}`);
    li.append(mark);
  }
  const items = loadConversationList.menuItems(conversation);
  //: Six rows is past the ceiling (DESIGN.md): what you do to it, its address, and the two that put it away.
  const group = (item) => (/Copy app link/.test(item.label) ? "copy" : /Archive|Delete/.test(item.label) ? "end" : "act");
  actions.appendChild(kebabMenu(items.map((item) => ({ ...item, group: group(item) })), `Actions for ${conversation.title}`));
  li.append(title, actions);
  return li;
};

//: "Elsewhere in your notebook" under an answer opened again (L-chat-8506); reply-kit.js loads only for one that had it.
function drawSavedRelated(holder, items) {
  if (items?.length) ensureModule("replyKit").then(() => renderRelatedElsewhere(holder, items)).catch(() => {});
}

//: One saved assistant turn drawn back into the pane: its run, badge, sources, chips and actions (`openConversation`).
function replaySavedAssistantMessage(message, lastQuestionText) {
  const handles = addAssistantBubble(message.persona || null);
  // Replay the run in the order it happened when the turn recorded one.
  // Older turns (saved before steps existed) only have the flattened
  // thinking/tools/answer, so they're rebuilt in that fixed order, 
  // everything is still shown, just without the interleaving.
  if (message.steps?.length) {
    handles.timeline.replay(message.steps);
  } else {
    if (message.thinking) handles.timeline.thinking(message.thinking);
    // Re-draw the tool-activity chips (Wave G) so they don't vanish on
    // reload the way they used to (user-reported).
    for (const t of message.tools || []) {
      handles.timeline.tool(toolChip(t.label, t.ok !== false, t));
    }
    if (message.content) handles.timeline.answer(message.content);
  }
  replaySavedAssistantMessage.ended(message, handles.bubble);
  replaySavedAssistantMessage.shut(message, handles.bubble);
  handles.timeline.finalise();
  //: …and the step group, so a replayed turn does not reopen with
  //: "Working: 3 steps" over a conversation that finished yesterday.
  handles.timeline.finish?.();
  // Rebuild the metadata line. Reported in the retired IDEAS.md as "chat message
  // metadata disappears on reload": it was only ever built from the live
  // stream, so reopening a chat showed answers with nothing to say which
  // model wrote them or what they cost. Turns saved before this stored no
  // stats and correctly get no line, rather than a row of "?"s.
  //: Badge and note card as the live answer drew them (INBOX 1693): `by` is saved with the reply.
  const by = message.by;
  if (by) finishReply(null, { ...by, bubble: handles.bubble, why: message.why, records: handles.recordsHolder });
  //: A reopened conversation gets its meter back from the last turn that recorded one.
  if (message.stats) renderChatContextMeter(message.stats);
  if (message.wrote) handles.bubble.dataset.wrote = "1";
  if (message.stats || by) {
    handles.bubble.appendChild(
      messageMetaLine({
        ...message, // stats and stopped, as saved
        //: Named once: not again under a head whose badge says it (L-chat-3657).
        model: messageMetaLine.unnamed(handles.bubble, (message.stats || by).model),
        elapsedMs: message.elapsed_ms,
        toolCount: (message.tools || []).length,
        rounds: (message.stats || by).round || 0,
        usedTools: message.used_tools,
      })
    );
  }
  //: The Sources panel is rebuilt, not the old "N matching notes" disclosure; `touched` comes off the saved tool events.
  const savedInput = {
    meta: {
      raw_results: message.raw_results || [],
      search_mode: message.search_mode,
    },
    toolEvents: message.tools || [],
    touched: (message.tools || []).flatMap((t) => t.touched || []),
    sentences: message.sentence_grounding,
    composed: Boolean(message.by?.composed),
  };
  //: The panel's order, built once and handed to the citation pass below
  //: as the live path does (chat-attach.js, `turnSources`). Reopening
  //: passed `null` there, so the marks fell back to "order first cited"
  //: and a note that was 8 in the panel read 1 in the prose while its
  //: peek showed source 8 (the owner, INBOX 430).
  const savedOrder = chatSourcesFrom(savedInput);
  const savedSources = chatSourcesPanel({ ...savedInput, sources: savedOrder });
  if (savedSources) {
    handles.recordsHolder.appendChild(savedSources);
  } else if (message.raw_results) {
    renderRecordsDetails(handles.recordsHolder, { ...message, match_info: message.match_info || {}, connected_ids: message.connected_ids || [] });
  }
  // Same reload-reconstruction fix as raw_results just above, for the
  // "Grounded in" chips: reported directly as disappearing once the chat
  // tab was left or the session ended, since nothing rebuilt this on
  // reopen either.
  if (message.sentence_grounding) {
    renderAnswerGrounding(
      handles.groundingHolder,
      message.sentence_grounding,
      message.raw_results || [],
      handles.bubble?.querySelectorAll(".bubble-answer") || null,
      "",
      savedOrder,
      //: Saved on the turn by the server from the same counter the live
      //: stream used, so the notice survives reopening the chat.
      message.support || null,
      message.picture_alts || null
    );
  }
  drawSavedRelated(handles.groundingHolder, message.related);
  placeAnswerFigures(handles.bubble?.querySelectorAll(".bubble-answer"), message, lastQuestionText);
  renderToolConfirm.saved(handles, message);
  //: The chart the answer drew, again (L-chat-380); the live path's own recipe.
  if (message.panels?.length) drawAnswerPanels(handles.timeline.holder, message.panels);
  if (message.chart) ensureModule("askHistory").then(() => drawAskChart.inChat(handles.timeline.holder, message.chart));
  //: And the Resume and Edit-step buttons, which disappeared on reopen for
  //: the same reason and are rebuilt through the same function the live
  //: path uses, from the state saved with the turn.
  if (message.resume) {
    appendRunResumeControls(handles.bubble, {
      ...message.resume,
      timeline: handles.timeline,
    });
  }
  // And the same shape again for the "what to ask next" chips, reported
  // separately: "suggested repsponse continuation prompts in chat doesnt
  // persist and disappears once I switch chat sessions or quit the app".
  // Rendered through the same function the live path uses, so a restored
  // chip is not a slightly different chip, and under Resume as it is live.
  if (message.followups) {
    renderFollowups(handles.bubble, message.followups);
  }
  if (message.edited) handles.bubble.appendChild(editedMarker());
  //: The same list the live stream builds, see `assistantMessageActions`.
  //: These two paths had already drifted (this one had Edit and no fork or
  //: rewrite; the live one the reverse), which is how a fix lands on half
  //: the app's messages.
  assistantMessageActions({
    bubble: handles.bubble,
    text: message.content,
    question: lastQuestionText,
    message,
    onEdit: () => editChatAnswer(handles),
  });
  if (lastQuestionText !== null) {
    chatConv.turns.push(replaySavedAssistantMessage.turn(message, lastQuestionText));
  }
}

//: What the next question tells the AI of a turn. An answer that quotes something private is read here and never told to it
//: again (`private_answers.shown`).
replaySavedAssistantMessage.turn = (message, question) => ({ question, answer: message.stand_in || message.content, objects: message.objects, frame: message.frame, held: message.held, used: AnswerKit.sourceUsed(message) });

//: An answer hidden while private things are locked opens them from where it is (L-general-8440).
replaySavedAssistantMessage.shut = function (message, bubble) {
  if (message.stand_in) bubble.dataset.private = "1";
  if (message.shut) bubble.append(smallButton("ph:lock-open Unlock", "Show this answer again", () => privateSpaces("unlock")));
};

//: As private things lock or open, the answers on screen that quote one are drawn again in place: hidden at once, or whole.
//: The rest of the chat stays as it is, a file staged on the next message too.
replaySavedAssistantMessage.again = async function (event) {
  const { id } = chatConv;
  const box = $("chat-messages");
  if (event.type === "private-spaces-closed") for (const bubble of box.querySelectorAll("[data-private]")) bubble.classList.add("hidden");
  const full = id && (await apiJson(`/conversations/${id}`, { silent: true }).catch(() => null));
  if (!full || chatConv.id !== id) return;
  const rows = box.querySelectorAll(":scope > .msg.user, :scope > .msg.assistant");
  const turns = chatConv.turns;
  full.messages.forEach((message, at) => {
    if (!(message.shut || message.stand_in) || !rows[at]) return;
    chatConv.turns = [];
    replaySavedAssistantMessage(message, full.messages[at - 1]?.content ?? null);
    rows[at].replaceWith(box.lastElementChild);
    const turn = full.messages.slice(0, at).filter((m) => m.role !== "user").length;
    if (chatConv.turns.length && turns[turn]) turns[turn] = chatConv.turns[0];
    chatConv.turns = turns;
  });
  lazyScript("/js/chat-time.js").then(() => stampChatTimes(full.messages));
  $("chat-title").textContent = full.title;
  loadConversationList();
};
for (const moved of ["private-notes-open", "private-spaces-open", "private-spaces-closed"]) document.addEventListener(moved, replaySavedAssistantMessage.again);

//: A turn that ended before its first word says so (L-chat-535), with only its thinking saved too: the fold alone read as an answer still to come.
//: One a reload or an error ended there has nothing saved at all; it was an empty card.
replaySavedAssistantMessage.ended = function (message, bubble) {
  if (message.content || message.chart || [message.tools, message.acts, message.panels].some((part) => part?.length)) return;
  const begun = message.stopped || message.thinking || message.steps?.length;
  const textContent = begun ? "Stopped before an answer." : "This question got no answer. Regenerate asks it again.";
  bubble.append(Object.assign(document.createElement("div"), { className: "msg-meta", textContent }));
};

//: The saved chat, with the lazy file that draws it in; an answer that ended while it was read left a half-written row
//: in what was read, so it is read again once that turn is saved.
openConversation.read = async (id) => {
  //: The last chat asked for wins: a slow one answered late took the screen from the one opened after it.
  const mine = (releaseChatComposer.opening = {});
  const wanted = (row) => (releaseChatComposer.opening === mine ? row : null);
  const saving = () => [...chatQueue.finishing].some((c) => c.id === id);
  const streaming = [...chatQueue.live.keys()].some((c) => c.id === id); // answer-kit.js may not be in yet
  const full = await apiJson(`/conversations/${id}`).catch((error) => {
    if (error.status === 404 && tabHistory.navigating) openHistoryEntry.gone = true;
    return null;
  });
  if (!full) return null;
  //: The replayed run is drawn by `agentTimeline`, in the chat turn's lazy file.
  if (!(await ensureModule("chatTurn"))) return lazyLoadFailed(), null;
  if (!(streaming || saving()) || isStreamingConversation(id)) return wanted(full);
  while (saving()) await new Promise((go) => setTimeout(go, 60));
  return wanted(await apiJson(`/conversations/${id}`).catch(() => full));
};
//: **A long chat draws its last 20 turns** (L-general-3101): 40 turns took 0.5s more than 8 to appear at 4x, all of it
//: their style and layout. The older ones are in the page, undrawn (`data-earlier`, 02-chat-graph.css), so a count of
//: messages (an edit, a rating, a stamp) still holds. Show earlier draws the next 20 where the reader is; a jump to one
//: (`show(message)`) draws down from it.
openConversation.earlier = {
  KEEP: 40, // messages: 20 turns
  //: Where a run of `KEEP` messages ending before `end` starts: at a question, so no answer stands without its own.
  from(rows, end = rows.length) {
    let at = Math.max(0, end - this.KEEP);
    while (at > 0 && !(rows[at].matches(".msg.user"))) at -= 1;
    return at;
  },
  fold(pane) {
    const rows = [...pane.querySelectorAll(":scope > .msg")], at = this.from(rows);
    if (at < this.KEEP / 4) return; // two or three turns are not worth a press
    for (let el = rows[at].previousElementSibling; el; el = el.previousElementSibling) el.dataset.earlier = "";
    this.row(pane);
  },
  row(pane) {
    pane.querySelector(":scope > .chat-earlier")?.remove();
    const left = pane.querySelectorAll(":scope > .msg.user[data-earlier]").length;
    if (!left) return;
    const row = document.createElement("div");
    row.className = "chat-earlier";
    row.append(smallButton("ph:clock-counter-clockwise Show earlier", `Draw older messages above these: ${left} more question${left === 1 ? "" : "s"} and their answers`, () => this.show()));
    pane.prepend(row);
  },
  show(message = null) {
    const pane = $("chat-messages"), rows = [...pane.querySelectorAll(":scope > .msg[data-earlier]")];
    const asked = document.activeElement?.closest(".chat-earlier"), fromEnd = pane.scrollHeight - pane.scrollTop;
    const first = message ? rows.find((row) => row === message) : rows[this.from(rows)];
    if (!first) return; // drawn already
    const all = first === rows[0];
    for (const el of [...pane.querySelectorAll(":scope > [data-earlier]")]) {
      if (all || el === first || first.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) delete el.dataset.earlier;
    }
    this.row(pane);
    pane.scrollTop = pane.scrollHeight - fromEnd;
    if (!asked) return;
    first.tabIndex = -1; //: the press's own button is gone: on to the first message it drew
    first.focus({ preventScroll: true });
  },
};
async function openConversation(id, turn = null) {
  //: A leave held for a reply is resumed on the same turn the call named.
  if (turn !== null && chatLeaveHeld(() => openConversation(id, turn))) return;
  if (chatLeaveHeld(() => openConversation(id))) return;
  const full = await openConversation.read(id);
  if (!full) return;
  const live = isStreamingConversation(id);
  if (live?.conv === chatConv && turn === null) return; // already on screen, being answered
  // Before the pane is rebuilt, not after: this reads the composer state that
  // belongs to the conversation being left.
  releaseChatComposer();
  // ROADMAP.md item 13: switching between saved chats was invisible to
  // back/forward. Recorded here rather than at each of this function's
  // call sites (the sidebar, the Library) so neither has to remember to.
  recordTabVisit("chat", `conv:${full.id}`, full.title || "");
  chatConv = { id: full.id, turns: [], space: full.workspace_id };
  loadConversationList.current();
  //: The thread still being answered is the same object its turn holds, so the turn knows it is on screen again.
  if (live) chatConv = live.conv;
  const held = chatConv.turns;
  chatConv.turns = [];
  chatQueue.enter();
  syncChatPrivate();
  chatAwaitingAgentAnswer = false; // a saved thread's own pending ask, if any, isn't answerable live
  // Not carried across conversations, and not persisted: re-deriving it is one
  // click, and a summary restored against the wrong thread would be worse than
  // no summary at all.
  chatSummary = null;
  renderCompressionState();
  $("chat-title").textContent = full.title;
  renderChatUsage(full.tokens);
  //: **Give the starter chips back before clearing the pane, not after.**
  //:
  //: Reported with a screenshot: *"I cant view older chat sessions, the
  //: panel/page just appears blank."* The title, model and token count in the
  //: header were all correct, only the transcript was empty, which is what
  //: made it look like a rendering problem with the messages rather than a
  //: crash.
  //:
  //: `#chat-suggest` is **on loan**. `chatEmptyState` *moves* that element out
  //: of the dock and into `.chat-empty` inside `#chat-messages` (see its own
  //: comment on why the starters belong with the welcome). So on any chat that
  //: was showing the empty state, every fresh load of the tab, the element
  //: is a child of the very thing being wiped here: `replaceChildren()`
  //: destroyed it, and the next line dereferenced `null` and threw.
  //:
  //: The throw landed exactly between "clear the transcript" and "render the
  //: messages", so the pane was emptied and then nothing was drawn. Every
  //: saved conversation opened blank, and the console error was the only
  //: sign.
  //:
  //: `clearChatEmptyState` already knows how to return the chips to the dock, 
  //: it exists for this, so the fix is to let it run first rather than to
  //: null-guard the symptom.
  clearChatEmptyState();
  $("chat-messages").replaceChildren();
  //: Optional-chained regardless: this element is moved between two parents at
  //: runtime, and a second caller that clears the pane should degrade to a
  //: stale chip strip rather than to a blank conversation.
  $("chat-suggest")?.classList.add("hidden");
  let lastQuestionText = null;
  const before = live ? full.messages.slice(0, 2 * (held.length - Number(live.replaces))) : full.messages; // the turn in flight is drawn from its own nodes, not from its half-written row
  for (const message of before) {
    if (message.role === "user") {
      lastQuestionText = message.content;
      const asked = addBubble("user", message.content, message.attachments);
      if (message.followup_of) markFollowup(asked, message.followup_of);
    } else {
      replaySavedAssistantMessage(message, lastQuestionText);
    }
  }
  openConversation.earlier.fold($("chat-messages"));
  if (live) {
    chatConv.turns = held;
    reattachStreamingTurn(live);
  } else if (!full.messages.length) {
    renderChatEmptyState();
  }
  if (lastQuestionText && !live) lastChatQuestion = lastQuestionText;
  renderChatTurnCount();
  lazyScript("/js/chat-time.js").then(() => stampChatTimes(full.messages));
  loadConversationList();
  //: Where it was left, not always its end (Placed 2026-09-09 item 99 (b)).
  if (live) chatScrollToEnd();
  else if (Number.isInteger(turn) && $("chat-messages").querySelectorAll(".msg")[turn]) {
    //: A Library hit inside the chat opens at the message that has the words (L78).
    openConversation.earlier.show($("chat-messages").querySelectorAll(".msg")[turn]);
    flashRevealed($("chat-messages").querySelectorAll(".msg")[turn]);
  } else restoreChatPosition(full.id);
}

//: **The box after a reload**: half-written words are kept for this tab as the page goes and put back once, as
//: Capture's are. A private chat's never leave the page; what is typed in a private space is sealed as its notes'
//: drafts are (kept-words.js), leaves the box with the space and comes back in one.
onSurface("chat", () => {
  const box = $("chat-input"), key = "chat-box";
  try {
    if (!box.value) box.value = sessionStorage.getItem(key) || "";
    sessionStorage.removeItem(key);
  } catch {} // storage is off: nothing is kept
  if (box.value) autoGrow(box); // an empty box has its size from the sheet, and asking settles the whole page
  const isPrivate = (id) => Boolean(spacesCache.find((space) => space.id === id)?.is_private);
  const words = () => [...(chatQueue.items || []), box.value].filter((said) => said.trim()).join("\n\n"); // the waiting messages first
  let shut = false; // typed on in a private space
  let timer = null;
  const seal = (said = words()) => {
    clearTimeout(timer);
    if (shut && isPrivate(activeSpaceId())) keepWords(key, said, !chatConv.private);
  };
  const put = (text) => {
    box.value = text;
    box.dispatchEvent(new Event("input", { bubbles: true }));
  };
  box.addEventListener("input", () => {
    clearTimeout(timer);
    shut = isPrivate(activeSpaceId());
    if (shut) timer = setTimeout(() => seal(), box.value ? 400 : 0);
  });
  document.addEventListener("spaceleave", () => seal(box.value)); // the waiting ones stay with their chat
  document.addEventListener("spacechange", ({ detail }) => {
    if (shut && isPrivate(detail.from) && detail.from !== detail.id) put("");
  });
  document.addEventListener("words-back", (event) => {
    if (event.detail.key !== key || box.value === event.detail.text) return;
    if (box.value.trim()) return event.preventDefault(); // other words are in it: these wait
    put(event.detail.text);
  });
  const held = globalThis.keepWords?.read?.(key); // back before Chat was opened
  if (held && !box.value) put(held);
  //: **The chat that was open comes back after a reload**, from wherever the reload was pressed; a new chat forgets it.
  const open = "chat-open";
  try {
    const id = Number(sessionStorage.getItem(open));
    if (id && !chatConv.id && !chatConv.turns.length && !/^#\/chat\/\d/.test(location.hash)) openConversation(id);
  } catch {}
  addEventListener("pagehide", () => {
    try {
      if (chatConv.id && !chatConv.private) sessionStorage.setItem(open, chatConv.id);
      else sessionStorage.removeItem(open);
    } catch {}
    if (shut) return seal();
    try {
      if (words() && !chatConv.private) sessionStorage.setItem(key, words());
    } catch {}
  });
});
