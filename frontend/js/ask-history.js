// ask-history.js: the Ask history panel, every notes-only question with its
// answer, to read, search, pin, delete and reopen. A lazy piece (app.js
// LAZY_MODULES), moved out of capture-ask.js on 2026-10-03 (INBOX 432) to keep
// the boot scripts under their gzip total: nothing here runs until the panel
// is opened. Its state (`askHistoryOpen` and the paging counters) and the
// badge stay in capture-ask.js, since boot code reads them.

(() => {
  const ASK_HISTORY_PAGE = 20;

  let askHistoryOffset = 0;

  let askHistoryTotal = 0;

  let askHistoryLoad = 0;

  function askHistoryRow(turn) {
    const li = document.createElement("li");
    li.className = "ask-history-item";
    li.dataset.id = turn.id;
    li.tabIndex = 0;
    li.setAttribute("role", "button");
    li.title = "Open this question and its answer";

    const head = document.createElement("div");
    head.className = "ask-history-item-head";
    const question = document.createElement("span");
    question.className = "ask-history-question";
    question.textContent = turn.question;
    head.appendChild(question);

    const actions = document.createElement("span");
    actions.className = "ask-history-actions";
    const pinBtn = document.createElement("button");
    pinBtn.type = "button";
    pinBtn.className = "icon-btn ask-history-pin" + (turn.pinned ? " active" : "");
    pinBtn.title = turn.pinned ? "Unpin" : "Pin so this survives Clear";
    pinBtn.setAttribute("aria-label", turn.pinned ? "Unpin question" : "Pin question");
    setLabel(pinBtn, turn.pinned ? "ph:push-pin-slash" : "ph:push-pin");
    pinBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      toggleAskHistoryPin(turn.id, !turn.pinned);
    });
    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "icon-btn ask-history-delete";
    delBtn.title = "Delete this question";
    delBtn.setAttribute("aria-label", "Delete question");
    delBtn.innerHTML = '<i class="ph ph-trash" aria-hidden="true"></i>';
    delBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteAskHistoryTurn(turn.id);
    });
    actions.append(pinBtn, delBtn);
    head.appendChild(actions);
    li.appendChild(head);

    const meta = document.createElement("div");
    meta.className = "ask-history-meta muted";
    const parts = [relativeTime(turn.created_at)];
    if (turn.result_count) {
      parts.push(nounCount(turn.result_count, "note"));
    }
    meta.textContent = parts.join(" · ");
    li.appendChild(meta);

    if (turn.answer_preview) {
      const preview = document.createElement("p");
      preview.className = "ask-history-preview";
      preview.textContent = plainText(turn.answer_preview);
      li.appendChild(preview);
    }

    const open = () => viewAskHistoryTurn(turn.id);
    li.addEventListener("click", open);
    li.addEventListener("keydown", (e) => {
      if (e.target === li && (e.key === "Enter" || e.key === " ")) { // Pin and Delete keep their own
        e.preventDefault();
        open();
      }
    });
    return li;
  }

  //: `reset`: true for the first page, "again" after a row changed, which keeps the list as long as it was.
  async function loadAskHistoryPage(reset) {
    const load = ++askHistoryLoad;
    const from = reset ? 0 : askHistoryOffset;
    const list = $("ask-history-list");
    const params = new URLSearchParams({
      limit: String(reset === "again" ? Math.min(100, Math.max(ASK_HISTORY_PAGE, askHistoryOffset)) : ASK_HISTORY_PAGE),
      offset: String(from),
    });
    const q = $("ask-history-search")?.value.trim();
    if (q) params.set("q", q);
    if ($("ask-history-pinned-only")?.checked) params.set("pinned_only", "true");
    const body = await apiJson(`/ask-history?${params}`).catch(() => null);
    if (!body || load !== askHistoryLoad) return; // a newer page or search was asked for
    askHistoryTotal = body.total;
    const held = reset === "again" ? document.activeElement : null;
    const row = held?.closest?.(".ask-history-item");
    const at = row ? [...list.children].indexOf(row) : -1;
    if (reset) list.replaceChildren();
    for (const turn of body.turns) list.appendChild(askHistoryRow(turn));
    askHistoryOffset = from + body.turns.length;
    if (at >= 0) {
      //: The row that was changed, or the one now in its place, keeps the keyboard.
      const same = [...list.children].find((li) => li.dataset.id === row.dataset.id);
      const button = held.className.match(/ask-history-(?:pin|delete)/);
      (same && button ? same.querySelector(`.${button[0]}`) : same || list.children[Math.min(at, list.children.length - 1)])?.focus();
    }
    //: A search or the pinned filter that matches nothing is not the first-use
    //: state; it says so and names the way out (audit 1030 A29).
    const empty = $("ask-history-empty");
    empty.dataset.firstUse ??= empty.textContent;
    const filtered = Boolean(q) || Boolean($("ask-history-pinned-only")?.checked);
    empty.textContent = filtered ? "No saved question matches. Clear the search or the pinned filter to see them all." : empty.dataset.firstUse;
    empty.classList.toggle("hidden", askHistoryOffset > 0);
    $("ask-history-more").classList.toggle("hidden", askHistoryOffset >= askHistoryTotal);
  }

  function toggleAskHistoryPanel() {
    askHistoryOpen = !askHistoryOpen;
    $("ask-history-panel").classList.toggle("hidden", !askHistoryOpen);
    $("ask-history-toggle").setAttribute("aria-expanded", String(askHistoryOpen));
    if (askHistoryOpen) loadAskHistoryPage(true);
  }

  let askHistoryOpening = 0;

  //: The opened answer is the one in hand: its options keep and rate it, and a follow-up is asked after it.
  function askTurnInHand(turn) {
    askKept = {
      question: turn.question,
      text: turn.answer,
      noteIds: [...new Set((turn.grounding || []).map((row) => row.note_id).filter((id) => Number.isInteger(id)))],
    };
    if (conversation.at(-1)?.answer !== turn.answer) conversation.push({ question: turn.question, answer: turn.answer });
    askTrail = [];
    askTrailPending = null;
    renderAskTrail();
    show("ask-answer-more");
    show("retry-btn", "copy-btn", "speak-btn", "new-chat-btn");
    //: Its CSS carries the head buttons' pressed states too (INBOX 1423).
    ensureModule("askCompose").then(() => askQuestion.menu()).catch(() => {});
  }

  //: When, and from where (L-chat-7910): the app's own help marks its turns "app"; a turn with notes under it read them.
  function sayAskedWhen(turn) {
    const from = turn.search_mode === "app" ? "From the app, " : turn.raw_results?.length ? "From your notes, " : "";
    const when = relativeTime(turn.created_at);
    setAnsweredBy(`${from}asked ${when}`, from ? `${from}asked ${when}` : `Asked ${when}`);
  }

  //: The records column's own words: how many, and why it is short or empty.
  function askRecordsLeft(rawList, turn) {
    //: The count beside the heading is this answer's, not the last one's.
    $("ask-records-count").textContent = String(turn.raw_results.length || "");
    if (!turn.raw_results.length && !turn.omitted_results) {
      rawList.append(Object.assign(document.createElement("li"), { className: "muted", textContent: turn.shut ? "Hidden with the answer." : "No matching records." }));
    }
    if (turn.omitted_results) {
      const li = document.createElement("li");
      li.className = "muted";
      li.textContent =
        turn.omitted_results === 1
          ? "1 note from this answer is no longer available (deleted or made private since)."
          : `${turn.omitted_results} notes from this answer are no longer available (deleted or made private since).`;
      rawList.appendChild(li);
    }
  }

  // Reopen a past turn exactly where a live answer renders, no re-asking the
  // model, which is the whole point of this being a browser and not a search
  // box that happens to remember your last five questions.
  async function viewAskHistoryTurn(id) {
    const opening = ++askHistoryOpening;
    const turn = await apiJson(`/ask-history/${id}`).catch(() => null);
    if (opening !== askHistoryOpening) return; // another one was pressed since
    if (askController) return toast("An answer is being written. Stop it or wait, then open this one.", "info");
    if (!turn) {
      toast("That question is no longer in your history.", "info");
      return;
    }
    $("suggested-questions").classList.add("hidden");
    $("question").value = turn.question;
    lastQuestion = turn.question;
    const answerBox = $("ai-answer");
    renderMarkdown(answerBox, turn.answer);
    if (turn.shut) answerBox.append(smallButton("ph:lock-open Unlock", "Show this answer again", () => privateSpaces("unlock")));
    viewAskHistoryTurn.shown = turn;
    renderAnswerGrounding.clear($("chat-results"));
    $("ai-answer-grounding").replaceChildren();
    $("ai-answer-grounding").classList.add("hidden");
    clearAskAnswerFoot();
    $("thinking-box").classList.add("hidden");
    //: **A reopened turn is the answer object, not a paragraph of its text**
    //: (INBOX 241, the owner: "the grounding, intext numbered referencing, and
    //: sources that appeared in the ask subtab in notes, dissappeared on reload
    //: and didnt persist. they didnt persist when I reaccessed them through the
    //: history panel"). The two clears above are still right, they are what
    //: takes the *previous* answer's foot down, and until now nothing put this
    //: one's back up: the panel redrew the prose, the results and the badges and
    //: stopped, so every citation and every source card was lost the moment a
    //: turn was browsed rather than asked.
    //:
    //: Built from the same two calls the live path ends on,
    //: `renderAnswerGrounding` (which puts the numbered markers into the answer
    //: itself as well as drawing the chip row that is their key) and the foot
    //: from `answerObject`. The live path calls `addInlineCitations` a second
    //: time after those, and this deliberately does not: there it is a repair,
    //: its final `renderMarkdown` rebuilds the answer element and throws the
    //: markers away, whereas here the markdown is rendered *before* the
    //: grounding, so the markers are already the last thing written. Calling it
    //: again would mark every grounded sentence twice, the walker's `placed` set
    //: being per call and the guard only skipping text already inside a marker.
    //: `meta` carries only `raw_results` because that is all `chatSourcesFrom`
    //: reads for a notes-only turn, which every Ask turn is.
    //:
    //: What is deliberately *not* rebuilt: the next-question chips and the stats
    //: line. Both are a fresh model call and a live timing, neither belongs to
    //: the turn being reopened, and `setAnsweredBy` below already says this is
    //: a remembered answer rather than one just written.
    //: **The records first, then what reads them** (the owner, 2026-09-24: a
    //: reopened question lost its record numbers and grew a Sources box of
    //: the same notes). `numberMatchingRecords` and `askNotesOnTheRight`
    //: both read `#raw-results`, and this used to fill it after both ran.
    const rawList = $("raw-results");
    rawList.replaceChildren();
    //: A reopened turn draws no thread chips (the threads are not saved with it): clear the last answer's.
    $("ask-threads")?.classList.add("hidden");
    $("ask-records-shown")?.classList.add("hidden");
    // Same badges as a live Ask answer: this turn's own match_info/connected_ids
    // were saved alongside it (routes_chat.py's _save_ask_turn) for exactly
    // this reason: browsing back shouldn't lose the "why" a result showed up.
    const connected = new Set(turn.connected_ids || []);
    const matchInfo = turn.match_info || {};
    const scored = everyRowScored(turn.raw_results, matchInfo, connected);
    for (const entry of turn.raw_results) {
      const row = clickableResult(entry);
      const badge = window.AnswerKit.isItemRow(entry) ? null : matchReasonBadge(matchInfo[entry.id], scored);
      if (badge) {
        if (connected.has(entry.id)) row.classList.add("result-connected");
        if (matchInfo[entry.id]?.type === "connected_2hop") row.classList.add("result-connected-2hop");
        placeResultBadge(row, badge);
      }
      rawList.appendChild(row);
    }
    ensureModule("replyKit").then(() => replyRecordCards(rawList, turn.raw_results, matchInfo, scored)).catch(() => {});
    askRecordsLeft(rawList, turn);
    const groundingRows = turn.grounding || [];
    const historyMeta = { raw_results: turn.raw_results || [] };
    //: Built first, for its `sources`: a reopened turn numbers its markers,
    //: chips and panel rows together, the same way the live path does.
    const remembered = answerObject({
      question: turn.question,
      text: turn.answer,
      grounding: groundingRows,
      meta: historyMeta,
    });
    if (renderAnswerGrounding.due(groundingRows, turn.support)) {
      renderAnswerGrounding(
        $("ai-answer-grounding"),
        groundingRows,
        historyMeta.raw_results,
        answerBox,
        turn.question,
        remembered.sources,
        //: The stored turn's support (`routes_ask_history.py`), so a reopened
        //: answer keeps the low-support notice the live one had.
        turn.support || null
      );
    }
    placeAnswerFigures(answerBox, historyMeta, turn.question);
    renderAskAnswerFoot(remembered, historyMeta);
    $("thinking-box").replaceChildren();
    //: A remembered turn says *when* rather than *what by*: the model that
    //: answered it may not even be installed any more. The tooltip carries the
    //: same fact spelled out, since the chip is ellipsised.
    sayAskedWhen(turn);
    $("search-mode").textContent = SEARCH_MODE_LABELS[turn.search_mode] || turn.search_mode;
    document.querySelector(".chat-half:last-child")?.classList.remove("hidden");
    $("chat-results").classList.remove("hidden");
    $("ask-idle")?.classList.add("hidden");
    $("ask-status").textContent = "";
    askTurnInHand(turn);
  }

  //: As private things lock or open, the answer in hand that quotes one is drawn again: hidden at once, or whole
  //: (L-general-8440, as the open chat does in chat-list.js). What is half typed for the next question stays.
  async function askHistoryLockMoved(event) {
    const shown = viewAskHistoryTurn.shown;
    if (event.type === "private-spaces-closed" && shown?.private && shown.question === lastQuestion) $("ai-answer").replaceChildren("Hidden while locked.");
    if (askHistoryOpen) loadAskHistoryPage("again");
    if (!lastQuestion || askController || !$("ai-answer").textContent) return;
    //: One just asked was never opened from the history: found there by its question.
    const id = shown?.question === lastQuestion ? shown.id : (await apiJson("/ask-history?limit=30", { silent: true }).catch(() => null))?.turns.find((t) => t.question === lastQuestion)?.id;
    const mine = id && (await apiJson(`/ask-history/${id}`, { silent: true }).catch(() => null));
    if (!mine?.private) return;
    const typed = $("question").value;
    if (conversation.at(-1)?.question === mine.question) conversation.pop();
    await viewAskHistoryTurn(mine.id);
    $("question").value = typed;
  }
  for (const moved of ["private-notes-open", "private-spaces-open", "private-spaces-closed"]) document.addEventListener(moved, askHistoryLockMoved);

  async function toggleAskHistoryPin(id, pinned) {
    //: A failure is said, not swallowed (audit 2026-10-05, FE-12).
    const done = await apiJson(`/ask-history/${id}/pin?pinned=${pinned}`, { method: "PUT" }).catch((error) =>
      toast(error.message || voiceLine("failed", "change the pin"), true)
    );
    if (done !== undefined) {
      const setPin = (to) => async () => {
        await apiJson(`/ask-history/${id}/pin?pinned=${to}`, { method: "PUT" });
        loadAskHistoryPage("again");
      };
      pushUndo(pinned ? "Pinned a question" : "Unpinned a question", setPin(!pinned), setPin(pinned));
    }
    loadAskHistoryPage("again");
  }

  async function deleteAskHistoryTurn(id) {
    // Kept in the server's undo bin, so Undo can bring it back.
    // "Clear all" right next to this already confirms; a single turn deleted
    // by the same one-click miss deserves the same guard, not less.
    if (!(await confirmDialog("Delete this question and answer?"))) return;
    const gone = await apiJson(`/ask-history/${id}`, { method: "DELETE" }).catch((error) =>
      toast(error.message || voiceLine("failed", "delete that question"), true)
    );
    if (gone) pushTokenUndo("Deleted a question", [{ del: [`/ask-history/${id}`, "DELETE"], restore: "/ask-history/restore", token: gone.undo_token }], askHistoryRepaint, "Question deleted.");
    askHistoryRepaint();
  }

  //: What shows the history, repainted after a delete, a clear or either one's Undo.
  function askHistoryRepaint() {
    loadAskHistoryPage("again");
    loadAskHistoryBadge();
    loadRecentQuestions();
  }

  //: **The Ask again row's ⋯** (the owner, 2026-10-10: "There's no way to clear
  //: your ask history"; "no way to ... delete individual records??"). One
  //: `kebabMenu` at the row's end: forget one question, or clear them all
  //: (the history's own Clear, which also ends the row: routes_chat
  //: `_recent_questions` reads the audit log, and nothing is deleted from it).
  function askAgainMenu(box, questions) {
    if (!box.isConnected || !questions.length) return;
    box.querySelector(".menu-wrap")?.remove();
    const items = questions.map((question) => ({
      label: `ph:x Forget "${question.length > 32 ? `${question.slice(0, 31)}…` : question}"`,
      title: "Take this question off Ask again",
      run: () => forgetRecentQuestion(question),
    }));
    items.push({ label: "ph:trash Clear question history", title: "Clear all but pinned questions", description: "Clear every question you asked here (pinned ones are kept)", run: clearAskHistory });
    //: The ⋯ rides with the last question, so it never wraps to a line of its own (L-ui-modernisation-6556).
    let tail = box.querySelector(":scope > .ask-again-tail");
    if (!tail) {
      tail = document.createElement("span");
      tail.className = "ask-again-tail";
      tail.append(box.lastElementChild);
      box.appendChild(tail);
    }
    tail.appendChild(kebabMenu(items, "Ask again options"));
  }

  async function forgetRecentQuestion(question) {
    try {
      const gone = await apiJson(`/chat/recent?question=${encodeURIComponent(question)}`, { method: "DELETE" });
      //: The audit log is a history, so Undo writes a "remembered" row naming the
      //: forgetting (by id); Redo forgets again and keeps the new row's id.
      let marker = gone.marker_id;
      const forget = async () => {
        marker = (await apiJson(`/chat/recent?question=${encodeURIComponent(question)}`, { method: "DELETE" })).marker_id;
        loadRecentQuestions();
      };
      const remember = async () => {
        await apiJson("/chat/recent/restore", { method: "POST", body: JSON.stringify({ marker_id: marker }) });
        loadRecentQuestions();
      };
      offerUndo("Forgot a question", "Question forgotten.", remember, forget);
    } catch (error) {
      toast(error.message || voiceLine("failed", "forget that question"), true);
      return;
    }
    loadRecentQuestions();
    announce("Question forgotten.");
  }

  async function clearAskHistory() {
    const ok = await confirmDialog(
      "Clear your question history?\n\nPinned questions are kept. Undo brings the rest back.",
      { confirmLabel: "Clear history", danger: true }
    );
    if (!ok) return;
    const cleared = await apiJson("/ask-history", { method: "DELETE" }).catch((error) =>
      toast(error.message || voiceLine("failed", "clear the history"), true)
    );
    if (cleared) pushTokenUndo("Cleared the question history", [{ del: ["/ask-history", "DELETE"], restore: "/ask-history/restore", token: cleared.undo_token }], askHistoryRepaint, "Question history cleared.");
    askHistoryRepaint();
  }
  Object.assign(window, { askAgainMenu, clearAskHistory, loadAskHistoryPage, toggleAskHistoryPanel, viewAskHistoryTurn });
})();
