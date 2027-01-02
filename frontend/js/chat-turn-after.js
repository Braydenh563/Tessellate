// chat-turn.js, part 3: the stages after the stream (failure, teardown, painting the answer, saving it, the checkpoint). Shares the ChatTurnKit object with chat-turn.js.
(() => {
  const Kit = window.ChatTurnKit;


  //: A turn stopped before its first word offers the next step: ask again, or
  //: edit the question, which goes back in the box if the box is empty (L-chat-517).
  function stoppedNextSteps({ bubble, question, viewing }) {
    const input = $("chat-input");
    if (viewing() && input && !input.value.trim()) input.value = question;
    const edit = () => { input.value = question; restoreFocusTo(input); };
    (bubble.querySelector(":scope > .msg-role") || bubble).appendChild(
      chatMessageActions([
        { label: "ph:arrow-clockwise", title: "Try again", onClick: () => regenerateLastAnswer(bubble) },
        { label: "ph:pencil-simple", title: "Edit the question", onClick: edit },
        { label: "ph:trash", title: "Delete this message", onClick: () => Kit.removeChatBubble(bubble) },
      ])
    );
  }

  //: A new chat's first save (the checkpoint or the finished turn) makes the address #/chat/<id>,
  //: so a reload reopens it rather than a new chat (L-chat-549).
  function chatAddressFor(created) {
    recordTabVisit("chat", `conv:${created.id}`, created.title || "", { refine: true });
  }

  //: **Next questions need no model** (CHAT_PLAN decision 21, L-chat-551): a composed answer's own, else the
  //: composer's draft's from this same turn, else none after a fallback; null (one model call) only when the
  //: composer had nothing to offer a model answer that stood.
  function followupsInHand(t) {
    if (t.meta?.composed) return t.composedNext || [];
    if (t.composedNext?.length) return t.composedNext;
    if (t.previewNext?.length) return t.previewNext;
    return t.stats?.composition?.fallback ? [] : null;
  }
  Kit.followupsInHand = followupsInHand;

  //: A row made as the message went out is named once there is an answer to go by, unless it was renamed meanwhile.
  function newChatNeedsName(t, saved) {
    const due = Boolean(t.madeTitle && t.answerRaw && saved.title === t.madeTitle);
    t.madeTitle = null;
    return due;
  }

  //: A chat whose first answer still waits on this device gets its id from that one, or this turn would begin another.
  async function chatBegun(conv) {
    await flushNoteOutbox();
    if (conv.id === null) throw new TypeError("its first answer still waits");
  }

  //: Where a turn is saved: a new chat, over the chat's last turn, or after it.
  const turnAddress = (id, over) => (id === null ? ["POST", "/conversations"] : over ? ["PUT", `/conversations/${id}/turns/last`] : ["POST", `/conversations/${id}/turns`]);

  //: The chat was deleted meanwhile, or the answer saved as the page went.
  const savedElsewhere = (t) => t.convRef.gone || (chatQueue.leaving && t.left);

  //: **A page left mid-answer** (a reload, a close, a phone putting it away) keeps the words that had come. Asked at
  //: `beforeunload`, not only `pagehide`: the browser cuts the stream between the two, and the save its error made was
  //: cut off with the page. Staying, the answer goes on and its finished turn replaces this one.
  const keepLiveAnswers = () => {
    for (const { turn } of chatQueue.live.values()) if (turn && !turn.checkpointInFlight) {
      turn.leaving = true;
      Kit.chatSendTurn.stage.checkpointTurn(turn);
      turn.leaving = false;
    }
  };
  addEventListener("beforeunload", () => {
    chatQueue.leaving = true;
    keepLiveAnswers();
    setTimeout(() => (chatQueue.leaving = false), 2000); // timers stand still while the browser asks
  });
  addEventListener("pagehide", keepLiveAnswers);
  document.addEventListener("visibilitychange", () => document.hidden && keepLiveAnswers());

  //: A question the app never got is on this page alone, and every restart of the app ends in the lock, which loads
  //: the page afresh: it goes back in the box, whose words the lock seals and gives back (vault-unlock.js).
  const takeAsked = () => {
    const input = $("chat-input");
    for (const bubble of document.querySelectorAll("#chat-messages [data-unsaved]")) {
      const asked = bubble.asked;
      bubble.asked = "";
      if (!input || !asked || input.value.includes(asked)) continue;
      input.value = input.value.trim() ? `${input.value}\n${asked}` : asked;
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }
  };
  document.addEventListener("typed-words-keep", takeAsked);
  //: On the way out of a space too, while the box is still that space's: a private one's is sealed there (chat-list.js),
  //: where a lock in the next space put it in that one's box (the security read of 2026-12-27).
  document.addEventListener("spaceleave", takeAsked, true);

  //: Stop before the model's first word keeps the answer from the notes already on screen, as the composed answer
  //: it is: it was dropped for "Stopped before an answer." (audit 2026-12-22 a1 harness).
  function keepDraft(t) {
    if (!t.draft?.isConnected || t.timeline.hasAnswer()) return;
    t.draft.remove();
    t.draft = null;
    t.timeline.answer(t.draftEvent.text);
    t.meta = { ...t.meta, composed: true, answered_by: null };
    t.groundingSentences = t.draftEvent.grounding || [];
    t.groundingSupport = t.draftEvent.support || null;
    t.composedNext = t.previewNext || [];
    renderAnswerGrounding(t.groundingHolder, t.groundingSentences, t.meta.raw_results || [], t.bubble.querySelectorAll(".bubble-answer"), t.question, null, t.groundingSupport);
    t.keptDraft = { cutWords: false }; // a whole answer: nothing to continue
  }

  // The stages after the stream: failure, teardown, painting, saving and the checkpoint.
  Object.assign(Kit.chatSendTurn.stage, {
    // The stream threw: a Stop is quiet, anything else is marked on the timeline and the status line.
    fail(t, error) {
      const { status, timeline, viewing } = t;
      if (error.name === "AbortError" || chatQueue.leaving) {
        t.stopped = true;
        if (chatQueue.leaving) chatQueue.held = true; // as Stop: the next waiting message is not sent by a page that is going
        keepDraft(t);
        if (viewing()) status.textContent = "Stopped.";
      } else {
        // The timeline is this turn's own, detached or not, so it is always
        // marked failed; only the shared status line is conditional.
        //: The step names what failed, in the server's own plain sentence
        //: (owner, 2026-10-17: the old fixed line said nothing). A message
        //: too long to be a sentence, or none, falls back to a line that still
        //: says what to do next.
        t.miss = error instanceof TypeError;
        const said = String(error.message || "").trim();
        timeline.failRunningStep(
          said && said.length <= 160 ? said : "The model stopped before it finished. Try again, or check Settings, Models."
        );
        t.failure = said && said.length <= 160 ? said : "The model stopped before it finished.";
        if (viewing()) {
          status.textContent = error.message;
          status.classList.add("error");
        }
      }
    },
    // Runs however the stream ended: queue released, chrome reset, the run closed.
    teardown(t) {
      const { opts, input, bubble, timeline, pending, controller, convRef, viewing } = t;
      clearTimeout(t.slowLoad);
      //: Until `sendChatMessage` returns, a message sent here is queued, not a second turn racing this save.
      chatQueue.finishing.add(convRef);
      //: On the object, not on `opts`: a turn that copied its options (Plan mode, a cited page) never freed its chat.
      if (opts.finishing) opts.finishing.conv = convRef;
      chatQueue.live.delete(convRef);
      // Whatever happened, answered, stopped, errored, the turn is no longer
      // generating, so the signal that says it is has to come down here rather
      // than on any one success path.
      bubble.classList.remove("is-generating");
      // The one place the trailing progress line is taken down, the turn is
      // genuinely over here, whether it ended, errored or was aborted. The flag
      // goes up *first*: see `clearPending` for the callback that used to run
      // after this line and put the node straight back.
      t.turnEnded = true;
      pending.remove();
      //: **Every visual "still working" state comes down here, on every exit.**
      //:
      //: Reported with a screenshot of a finished skill run still showing both
      //: the streaming caret and "Writing the answer…". `finalise()` was called
      //: on the success path only, so a turn that ended any other way, an
      //: error, a stop, the round limit, kept the caret blinking on prose that
      //: had stopped arriving. It is idempotent, so calling it here as well
      //: costs nothing and closes every path at once, which is the property the
      //: success-path-only version could never have.
      timeline.finalise?.();
      //: Whatever step group is unfinished stops saying "Working", see
      //: `agentTimeline.finish`.
      timeline.finish?.();
      //: …and the same for this turn's row in the activity panel, on the same
      //: every-exit reasoning: a row still saying "Running" after the turn
      //: errored or was stopped is the panel telling a lie for the rest of the
      //: session. `stoppedAtStep`/`pausedForManual` come from the `result`
      //: event, so the row can say *how* it ended rather than only that it did.
      const endState = t.stopped
        ? "stalled"
        : t.pausedForManual
          ? "paused"
          : typeof t.stoppedAtStep === "number"
            ? t.activityRun?.steps?.[t.stoppedAtStep]?.state === "failed"
              ? "failed"
              : "stalled"
            : "done";
      endAgentRun(t.activityRun, { state: endState });
      //: The transcript is not a live region (deltas every 66 ms would be read
      //: word by word), so a finished answer is said once (audit 1028 E35).
      //: Plain text: "**Also:**" was read out as asterisks (deep audit 1212 ai row 17).
      if (endState === "done" && viewing()) announce(plainText(timeline.text()));
      //: …and Atlas's face says how it went, for a moment.
      if (typeof setAtlasMood === "function") {
        setAtlasMood(endState === "done" ? "happy" : endState === "failed" ? "surprised" : "calm", 5000);
      }
      if (!chatController || chatController === controller) matchReasonBadge.reveal();
      // Only if it is still ours. Switching away and sending a second message
      // installs a new controller, and this line firing late would null it, 
      // leaving Stop wired to nothing while a stream was genuinely running.
      if (chatController === controller) {
        chatController = null;
        $("chat-messages").removeAttribute("aria-busy"); // end, error and Stop all land here
        Kit.stopChatTimer();
        // The turn is over: it is saved (or about to be) and a reload of this
        // thread will render it like any other. Re-attaching these nodes after
        // that point would show it twice.
        if (chatStreaming?.conv === convRef) chatStreaming = null;
      }
      syncEmblemBusy();
      // The composer belongs to whatever conversation is on screen. A turn that
      // finishes after the reader has moved on must not re-enable, refocus or
      // re-label the box they are now typing into, releaseChatComposer already
      // put it back when they switched.
      if (viewing()) {
        input.disabled = false;
        show("chat-send");
        //: The focus goes back to the box only from the Stop button (which
        //: took it when the answer began, `sendChatMessage`) or from nowhere:
        //: a reader who moved to the search box or the sidebar while the
        //: answer streamed keeps their place, rather than having the box take
        //: it as the answer ends (the review, 2026-09-27).
        const fromStop = document.activeElement === $("chat-stop") || document.activeElement === document.body;
        hide("chat-stop");
        //: Without a scroll (L-ui-modernisation-353): the box is in the dock, always on screen, and a focus
        //: that scrolls lays out the page the answer has just grown, in the turn's last task.
        if (fromStop) input.focus({ preventScroll: true });
      }
    },
    // The finished answer drawn: sources, citations, why trail, footer, resume controls.
    paint(t) {
      const { opts, question, bubble, recordsHolder, timeline, startedAt, toolEvents, touchedItems, effectiveUseTools, clearPending } = t;
      clearPending();
      timeline.finalise();
      //: **The citations go back in after the final render.** Same defect as the
      //: Ask box's, one surface over and for the same reason: `onGrounding` writes
      //: the markers straight into the answer during the stream, and `finalise()`
      //: re-renders every prose step from its raw markdown, throwing all of them
      //: away a few milliseconds later. The grounding event always arrives before
      //: `done`, so this was true of every answer that had any.
      //: Built once, here, and handed to both the citation pass and the panel,
      //: so the digit in the prose and the digit on the row are the same number
      //: by construction rather than by two functions agreeing about order.
      const turnSources = chatSourcesFrom({
        meta: t.meta,
        toolEvents,
        touched: [...touchedItems.values()],
        sentences: t.groundingSentences,
        composed: Boolean(t.meta?.composed),
      });
      Kit.chatSendTurn.stage.pageRead(t, turnSources);
      if (t.groundingSentences?.length) {
        addInlineCitations(
          bubble.querySelectorAll(".bubble-answer"),
          t.groundingSentences,
          t.meta?.raw_results || [],
          turnSources
        );
      }
      const answerEls = bubble.querySelectorAll(".bubble-answer");
      placeAnswerFigures(answerEls, t.meta, question);
      renderAnswerGrounding.settle(bubble);
      //: Who wrote it (INBOX 1300 C14), as a badge beside the name in the head.
      const head = bubble.querySelector(".msg-role");
      const model = t.stats?.model || t.meta?.answered_by;
      finishReply(answerEls, { composed: t.meta?.composed, source: t.source, head, model, engine: Boolean(t.meta), bubble, unsupported: t.toolsUnsupportedEvent, trimmed: t.stats?.composition?.history_dropped, clipped: t.stats?.composition?.question_clipped });
      //: An answer's one acting offer, the Ask box's (`digestOffer`): a place's link.
      if (t.chatOffer) ensureModule("askCompose").then(() => digestOffer([...bubble.querySelectorAll(".bubble-answer")].pop(), t.chatOffer)).catch(() => {});
      const answerRaw = timeline.text();
      const thinkingRaw = timeline.thinkingText();
      //: **The Sources panel replaces the old "N matching notes" disclosure here.**
      //: It is a superset, it carries the same retrieved notes and adds the
      //: files and pages the turn read and the things it opened, which had no
      //: home at all. `renderRecordsDetails` stays for the Ask tab, which has one
      //: answer rather than a thread and no tool events to fold in.
      const sourcesPanel = chatSourcesPanel({
        meta: t.meta,
        toolEvents,
        touched: [...touchedItems.values()],
        sources: turnSources,
        sentences: t.groundingSentences,
      });
      //: A stop before the first word cites nothing (L-chat-819).
      const citesNothing = t.stopped && !answerRaw && !toolEvents.length;
      if (sourcesPanel && !citesNothing) recordsHolder.appendChild(sourcesPanel);
      if (t.chatTip) {
        const tip = document.createElement("p");
        tip.className = "muted answer-tip";
        tip.textContent = t.chatTip;
        recordsHolder.prepend(tip);
      }
      //: Why this answer (B30), the Ask box's own fold, after the sources.
      if (t.whyLines) ensureModule("askCompose").then(() => drawWhyTrail(recordsHolder, t.whyLines)).catch(() => {});
      // INBOX 272 part 1: drawn once the stream is over, same reason
      // `groundingSentences` waits (a notice inserted mid-stream is inside a
      // bubble the live renderer is about to rebuild from raw markdown).
      //: Drawn by `replyFinish` (`finishReply` above), above the facts line.
      // What this answer cost: model, wall-clock time, tokens, speed.
      const elapsedMs = Math.round(performance.now() - startedAt);
      //: For the status bar's AI dot (Placed 2026-09-09 item 99 (c)).
      if (t.stats) {
        lastAnswerFacts = { model: model || "", ms: elapsedMs, used: Number(t.stats.prompt_tokens) || 0, window: Number(t.stats.context_tokens) || 0 };
        renderAiPill();
      }
      // A turn that only ran tools still cost time and tokens, so it gets a meta
      // line too: previously an agent turn with no prose showed nothing at all.
      //: **Who wrote it, in the head** (the owner, 2026-10-10: "should say if the
      //: composer or a specific ai model generated it"; INBOX 1300 C14: "a badge
      //: or smnth similar"): the `replyByline` chip through `finishReply` above,
      //: From your notes, the model, or Composer when the app answered itself.
      //: Stop before the first word left a bubble with a name and no body
      //: (HR9); it says what happened where the answer would have been.
      if (t.stopped && !answerRaw && !toolEvents.length) {
        bubble.append(Object.assign(document.createElement("div"), { className: "msg-meta", textContent: "Stopped before an answer." }));
      }
      if (answerRaw || toolEvents.length) {
        bubble.appendChild(
          messageMetaLine({
            //: Named once: not again under a head whose badge says it (L-chat-3657).
            model: messageMetaLine.unnamed(bubble, model),
            elapsedMs,
            stats: t.stats,
            toolCount: toolEvents.length,
            rounds: t.stats?.round || 0,
            usedTools: effectiveUseTools,
            stopped: t.stopped,
          })
        );
      }
      // A turn that stopped short offers the way onward, in the two shapes it can
      // take. Not shown when the user pressed Stop, they know why it ended, and
      // not when a skill run finished every step it had.
      // A run that stopped early is exactly the kind of thing you find out about
      // ten minutes later, having walked away from a long job (§36E). The Resume
      // button below is the fix in the moment; this is the record afterwards.
      // A deliberate manual-mode pause is not a failure and not something to
      // notify about ten minutes later, the person is sitting right here
      // waiting for the Continue button, which is the whole point of asking for
      // it. Only an *unplanned* stop (a real failure, or running out of rounds)
      // earns the notification.
      if (!t.stopped && !t.pausedForManual && (t.stoppedAtStep !== null || t.ranOutOfRounds)) {
        recordNotification({
          kind: "run",
          title: opts.skill ? `“${opts.skill}” stopped early` : "A long answer stopped early",
          detail:
            t.stoppedAtStep !== null
              ? `Got as far as step ${t.stoppedAtStep + 1}. Reopen the chat to resume.`
              : "It reached its step limit. Reopen the chat to continue.",
          key: `run:${opts.skill || "answer"}:${Date.now()}`,
          action: { tab: "chat" },
        });
      }
      //: **A run you stopped can be picked up again** ("cant continue canceled
      //: skills??"): the `!stopped` guard belongs on the notification above, not on
      //: the resume button; Stop means "not right now". A rewrite of the step that
      //: stalled (Phase D) runs that step alone, so the rest can still resume.
      //: Built from this turn's state or, on reopen, the copy saved with the turn.
      const resumeState = {
        skill: opts.skill || null,
        skillInputs: opts.skillInputs || {},
        stopped: t.stopped,
        stoppedAtStep: t.stoppedAtStep,
        cleanSig: t.cleanSig,
        pausedForManual: t.pausedForManual,
        waiting: t.waiting,
        ranOutOfRounds: t.ranOutOfRounds,
        hasTools: toolEvents.length,
        cutWords: Boolean(answerRaw), // a plain stopped answer offers Continue (E60)
        ...t.keptDraft,
        useTools: effectiveUseTools,
      };
      Kit.appendRunResumeControls(bubble, { ...resumeState, timeline });
      chatScrollToEnd();
      Object.assign(t, { answerRaw, thinkingRaw, turnSources, elapsedMs, resumeState, model });
    },
    // What the turn started or changed: refresh after tool writes, and a skill handed over to the page.
    settle(t) {
      const { recordsHolder } = t;
      if (t.toolsActed) refreshAfterToolChanges(); // the AI changed real data
      if (t.handoff) {
        // Start the run as its own message, down the same path the Skill dropdown
        // uses: so the plan, the ticked steps, the change list and every Undo
        // work here exactly as they do when the user picks the skill themselves.
        // Run in a later task because this turn is still finishing: it re-enables
        // the input box in `finally`, and the run needs to disable it again.
        //: A plan the model drew waits for Run the plan (row 3: approved once,
        //: with each step's writes listed); a skill the person saved starts.
        const plan = t.handoff;
        //: A skill by sentence or by the model asks the same way (decision 75): a press or a typed yes is the consent.
        //: A typed yes already agreed (`consented`, `ai/consent.py`), so it starts with no card.
        const start = plan.type === "run_plan" ? () => startPlannedRun(plan.goal, plan.steps) : () => startSkill({ name: plan.skill }, plan.inputs || {});
        const ask = plan.type === "run_plan" ? plan : { goal: `Run the skill “${plan.skill}”?`, steps: plan.changes_notes ? ["It can change your notes. Each change can be undone."] : [], runLabel: "Run the skill", running: `Starting “${plan.skill}”`, consent_id: plan.consent_id, ask_label: plan.ask_label };
        if (plan.consented) start();
        else showWaiting(recordsHolder, planProposalCard, ask, start);
      }
    },
    // The model returned nothing: restore the old answer, or say why and offer a way forward.
    empty(t) {
      const { opts, bubble, timeline, model } = t;
      // The model returned nothing. This used to return early and leave the
      // bubble sitting there with the notes disclosure, no answer, no error and
      // no buttons: a dead end with nothing to click and nothing explaining it.
      if (opts.replaceLast) {
        //: No new answer: the old one goes back (audit 1029 H7).
        bubble.remove();
        //: Only in its own chat: left meanwhile, the answer was put under the next one opened, and that chat, come
        //: back to, is drawn from its saved copy.
        if (opts.restore && t.viewing()) $("chat-messages").appendChild(opts.restore);
        if (!t.stopped) toast("The model returned nothing that time. Try again.", "info");
        return;
      }
      // A turn that ended by starting a skill said nothing on purpose, the run
      // below is the answer. Complaining that the model wrote nothing would be
      // wrong, and the retry button would re-run the choosing turn rather than
      // the skill.
      if (t.stopped && !t.handoff && !t.asked && !t.toolEvents.length) stoppedNextSteps(t);
      if (!t.stopped && !t.handoff && !t.asked) {
        const note = document.createElement("p");
        note.className = "muted";
        //: A failed turn says why (the server's own sentence) and offers the
        //: way out: Try again, and Settings, Models (audit 1031 HR2, AI6).
        note.textContent = t.miss
          ? "Can't reach the app. Is it open?"
          : t.failure || "The model wrote nothing. Try again, or ask it another way.";
        timeline.ensureAnswerBox().replaceChildren(note);
        // Retry and delete at minimum, so there's always a way forward.
        (bubble.querySelector(":scope > .msg-role") || bubble).appendChild(
          chatMessageActions([
            { label: "ph:arrow-clockwise", title: "Try again", onClick: () => regenerateLastAnswer(bubble) },
            ...(t.failure ? [{ label: "ph:gear", title: "Open Settings, Models", onClick: () => openSettingsModal("models") }] : []),
            { label: "ph:trash", title: "Delete this message", onClick: () => Kit.removeChatBubble(bubble) },
          ])
        );
        chatScrollToEnd();
      }
    },
    //: An exchange that ended with no answer is saved as its own turn, as a new chat's first one is: the question was
    //: gone once another chat was opened. One the server never got is marked, so Try again adds a turn and never writes over the answer before it (`regenerateLast`).
    async unanswered(t) {
      if (t.checkpointRun) await t.checkpointRun;
      if (!t.checkpointed && !t.handoff) await Kit.chatSendTurn.stage.checkpointTurn(t);
      if (t.checkpointed) return Kit.chatSendTurn.stage.persist(t);
      t.bubble.dataset.unsaved = "1";
      const from = spacesCache.find((space) => space.id === t.space);
      //: Its private space was left while it waited: sealed for there, never on the page of the next.
      if (from?.is_private && t.space !== activeSpaceId()) typedWords("away", { "chat-input": t.question, "@in": t.space });
      else t.bubble.asked = t.question;
    },
    //: The page this turn went out to read, for a spoken ask about that page
    //: (`webFollowUp`, web-clip.js).
    pageRead(t, turnSources) {
      if (t.viewing()) chatWeb.lastUrl = turnSources.find((source) => source.kind === "web" && source.url)?.url || null;
    },
    //: A chip, a retry or a skill sends its own words: what is half typed in the box is not theirs to clear, unless
    //: the skill was offered for that very draft (`renderChatNudge.taken`).
    keepDraft(preset, opts, input, typed) {
      const draft = input.value.trim();
      const its = preset == null || !draft || chatTidyTyped(draft) === typed || draft === window.renderChatNudge?.taken;
      return its ? opts : { ...opts, keepBox: true };
    },
    //: The words leave the box and the chat is busy before the uploads: a second Enter during a slow one sent the same
    //: message twice, and one sent as another chat was opened landed in that chat. Neither sent, the words come back.
    async upload(opts, input, status, importFiles) {
      const conv = chatConv;
      const words = input.value;
      //: A queued send (`keepBox`) leaves the box to what is being typed now.
      if (!opts.keepBox) {
        input.value = "";
        autoGrow(input); // a cleared box must not keep the height of what was in it
        // The draft is gone, so the suggestions about it are too, including the
        // ones that were dismissed, which belonged to that draft and not to the
        // next one.
        resetChatNudge();
      }
      const images = !opts.imageMediaIds && attachedImages.some((image) => !image.id);
      //: Staged files become documents only now, on send (the owner, 2026-11-22). The guard keeps the
      //: lazy chat-docs bundle unfetched for a message with none.
      const files = !opts.documentIds && attachedDocuments.some((d) => d.file);
      if (!images && !files) return true;
      chatQueue.finishing.add(conv);
      status.textContent = "Uploading what you attached…";
      try {
        if (images) await Kit.commitStagedImages();
        if (files) await importFiles();
        if (chatConv === conv) return true;
        toast("You opened another chat before the upload ended, so that message was not sent. Its words are in the box.");
      } catch (error) {
        toast(error.message || voiceLine("failed", "upload the attached image"), true);
      } finally {
        chatQueue.finishing.delete(conv);
        status.textContent = "";
      }
      if (!opts.keepBox) {
        input.value = [words, input.value].filter((part) => part.trim()).join("\n");
        autoGrow(input);
      }
      return false;
    },
    // The turn as the open conversation keeps it, and as the next question's history sends it.
    record: ({ turnSources, ...t }) => ({ question: t.question, answer: t.answerRaw || (t.askedQuestion ? `Asked: ${t.askedQuestion}` : ""), objects: chatTurnObjects(turnSources), ...(t.turnFrame ? { frame: t.turnFrame } : {}), ...(t.held ? { held: t.held } : {}), ...(t.source ? { used: t.source.used } : {}) }),
    //: A private chat is never stored: what Copy and Save need stays on the turn (chat-copy.js).
    keepInMemory(t, turnRecord, payload) {
      Object.assign(turnRecord, { kept: { ...payload, at: new Date().toISOString() }, cards: t.userBubble?.sent?.attachmentCards });
    },
    //: Not on the server, so no saved turn is this one's: counted as one, a delete or an edit would land on another.
    //: While the app is away the answer waits on this device (`createNoteSafely.turn`) and goes in once it is back.
    async saveFailed(t, turnRecord, payload, replaces, error) {
      const counted = !replaces && !t.checkpointed;
      if (counted) {
        t.convRef.turns.splice(t.convRef.turns.indexOf(turnRecord), 1);
        t.bubble.dataset.unsaved = "1";
      }
      const landed = (saved, made) => {
        if (counted) {
          delete t.bubble.dataset.unsaved;
          t.convRef.turns.push(turnRecord);
        }
        Kit.chatSendTurn.stage.saved(t, saved, made);
      };
      const copyAnswer = () => copyToClipboard(t.answerRaw);
      const shut = error.status === 423;
      if ((shut || api.later(error)) && createNoteSafely.turn) t.bubble.held = await createNoteSafely.turn(payload, { conv: t.convRef, replaces: replaces && !t.checkpointed, space: t.space, landed });
      if (t.bubble.held) toast(`This answer is kept on this device. It goes into the chat as soon as ${shut ? "its private space is unlocked" : heldUntil(error) || "the app answers"}.`, "info", { action: ["Copy the answer", copyAnswer] });
      else toast(voiceLine("failed", "save this chat turn"), true, { action: ["Copy the answer", copyAnswer] });
    },
    // The saved turn's part on screen: the chat's address and name when this made it, its usage, its place in the list.
    saved(t, saved, made) {
      const { bubble, convRef, viewing } = t;
      const nameChat = (id) =>
        apiJson(`/conversations/${id}/retitle`, { method: "POST", silent: true })
          .then((named) => {
            if (chatConv.id === id) $("chat-title").textContent = named.title;
            loadConversationList();
          })
          .catch(() => {});
      if (saved && viewing()) renderChatUsage(saved.tokens);
      if (made) {
        if (viewing()) {
          chatAddressFor(saved);
          $("chat-title").textContent = saved.title;
        }
        // A name typed before the first message was sent beats both the
        // question-derived title and the model's. See `renameCurrentConversation`.
        // Else the AI names the thread now there is something to name. Silent
        // best-effort: the question-derived title stays if the model can't.
        if (!applyPendingChatTitle(saved.id, viewing())) nameChat(saved.id);
      } else if (saved && newChatNeedsName(t, saved)) nameChat(convRef.id);
      bubble.turnIndex = convRef.turns.length - 1;
      chatHistoryToSend.saved(bubble);
      loadConversationList();
    },
    // The finished turn kept in memory and saved to the conversation, replacing or appending.
    async persist(t) {
      const { opts, question, bubble, convRef, viewing, answerRaw } = t;
      // Per-message actions: one shared list with the reopened-conversation path,
      // see `assistantMessageActions` for why that matters (it places the row).
      //: A turn stopped before its first word has its own short row (`stoppedNextSteps`).
      if (answerRaw) Kit.assistantMessageActions({ bubble, text: answerRaw, question, onEdit: () => editChatAnswer(t) });
      bubble.answerSources = t.meta?.raw_results || [];
      if (opts.priorVersions?.length) {
        Kit.assistantMessageActions.pager(bubble, [...opts.priorVersions, { text: answerRaw, sources: bubble.answerSources, made_at: new Date().toISOString() }]);
      }

      // Regenerate replaces the last turn; a normal send appends a new one.
      if (viewing()) chatHistoryToSend.heldOffer = t.groundingSupport?.offer?.offer_id || "";
      const turnRecord = Kit.chatSendTurn.stage.record(t);
      if (opts.replaceLast && convRef.turns.length) convRef.turns[convRef.turns.length - 1] = turnRecord;
      else convRef.turns.push(turnRecord);
      // Persist the finished turn so the chat survives restarts. A checkpoint
      // still on its way is let land first, so this sees its id and replaces its
      // row rather than racing it to create a second conversation.
      if (t.checkpointRun) await t.checkpointRun;
      if (savedElsewhere(t)) return;
      const payload = Kit.chatTurnPayload(t, turnRecord);
      if (convRef.private) {
        Kit.chatSendTurn.stage.keepInMemory(t, turnRecord, payload);
        return Kit.chatSendTurn.stage.saved(t);
      }
      //: Another try at an answer that waited here: over it if it has gone in since, in its place if not.
      const earlier = opts.restore?.held;
      const replaces = Boolean(opts.replaceLast || earlier?.landed);
      earlier?.drop();
      try {
        if (convRef.id === null && convRef.began) await chatBegun(convRef);
        const made = convRef.id === null;
        // `checkpointed` matters as much as `replaces` here: a long agent
        // turn has already written a row for this exchange (see checkpointTurn),
        // so appending would leave the conversation holding the same question
        // twice: once half-finished and once complete.
        const [method, path] = turnAddress(convRef.id, replaces || t.checkpointed);
        const saved = await apiJson(path, { method, body: JSON.stringify(payload) });
        if (made) convRef.id = saved.id;
        Kit.chatSendTurn.stage.saved(t, saved, made);
      } catch (error) {
        await Kit.chatSendTurn.stage.saveFailed(t, turnRecord, payload, replaces, error);
      }
    },
    afterAnswer(t) {
      const { question, bubble, answerRaw } = t;
      // Last, and deliberately not awaited: the answer is already on screen and
      // saved, and this is a second model call. See offerFollowups. A composed
      // answer (no model running) brings its own next questions (INBOX 725). One
      // frame later (`CLIP_LIMITS.afterAnswer`), not in the task that painted the answer.
      CLIP_LIMITS.afterAnswer(() => {
        loadRecentQuestions();
        loadMostUsed();
        if (!t.waiting) Kit.offerFollowups(bubble, question, answerRaw, followupsInHand(t)); // its question is what waits for you
        Kit.offerReminder(bubble, question);
      });
    },

    // A long turn is written as it goes, so a dropped connection loses minutes, not the turn.
    // Write what the turn has so far. Called at each agent round boundary, so a
    // ten-minute run that dies at minute nine leaves nine minutes of work in the
    // conversation instead of nothing.
    //
    // One in flight at a time: rounds can finish close together, and two
    // creates racing each other would make two conversations out of one thread.
    checkpointTurn(t) {
      if (t.checkpointInFlight || t.convRef.private) return t.checkpointRun;
      t.checkpointInFlight = true;
      t.checkpointRun = Kit.chatSendTurn.stage.writeCheckpoint(t);
      return t.checkpointRun;
    },
    //: `t.leaving`: the page is going. What had arrived is saved as a stopped answer, so it comes back with Continue; if
    //: the page lives on, the finished turn replaces it.
    async writeCheckpoint(t) {
      const { question, opts, timeline, toolEvents, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentAttachments, sentBoards, followupOf, sentPersona, convRef, viewing } = t;
      try {
        //: Asked again and nothing written yet: the saved answer stays until there is one, or Stop would leave it empty.
        if (convRef.gone || (opts.replaceLast && !timeline.text())) return;
        const partial = {
          prior_versions: opts.priorVersions?.length ? opts.priorVersions : null,
          question,
          turn_key: t.key,
          // A turn that ended by asking saves the question as its answer, so a
          // reloaded thread shows what was asked rather than an empty bubble
          // (INBOX 171: "all the ai responses dissappeared"; the question
          // lives in the bubble's output area, which is not a serialised step).
          answer: timeline.text() || (t.askedQuestion ? `Asked: ${t.askedQuestion}` : ""),
          thinking: timeline.thinkingText() || null,
          tools: toolEvents.length ? toolEvents : null,
          steps: timeline.serialise(),
          // No stats or elapsed yet, the turn is not over, and a half-turn's
          // numbers reported as final would be wrong rather than incomplete.
          image_media_ids: sentImages.length ? sentImages : null,
          document_ids: sentDocuments.length ? sentDocuments : null,
          file_ids: sentFiles.length ? sentFiles : null,
          media_file_ids: sentMediaFiles.length ? sentMediaFiles : null,
          note_ids: sentAttachments.length ? sentAttachments : null,
          ...streamChatEvents.heldBody(sentBoards),
          followup_of: followupOf,
          persona: savedPersona(sentPersona),
        };
        const send = { silent: true };
        if (t.leaving) {
          t.left = true;
          Object.assign(partial, { stopped: true, used_tools: t.effectiveUseTools });
          partial.resume = { stopped: true, stoppedAtStep: null, hasTools: toolEvents.length, cutWords: Boolean(partial.answer), useTools: t.effectiveUseTools };
          //: A request that outlives its page may carry 64 KB at most; a longer one is sent plainly and may still land.
          send.keepalive = new Blob([JSON.stringify(partial)]).size < 60000;
        }
        if (convRef.id === null && convRef.began) await chatBegun(convRef);
        if (convRef.id === null) {
          const created = await apiJson("/conversations", {
            method: "POST",
            body: JSON.stringify(partial),
            ...send,
          });
          convRef.id = created.id;
          if (chatQueue.live.has(convRef)) chatQueue.live.get(convRef).title = created.title; // the notice names it, not "New chat"
          if (viewing()) chatAddressFor(created), ($("chat-title").textContent = created.title);
          if (!applyPendingChatTitle(created.id, viewing())) t.madeTitle = created.title; // for `newChatNeedsName`
          loadConversationList();
        } else if (t.checkpointed || opts.replaceLast) {
          await apiJson(`/conversations/${convRef.id}/turns/last`, {
            method: "PUT",
            body: JSON.stringify(partial),
            ...send,
          });
        } else {
          await apiJson(`/conversations/${convRef.id}/turns`, {
            method: "POST",
            body: JSON.stringify(partial),
            ...send,
          });
        }
        t.checkpointed = true;
      } catch {
        // Deliberately silent. This is insurance running behind a live answer;
        // a toast here would interrupt the thing it exists to protect, and the
        // save at the end of the turn reports its own failure.
      } finally {
        t.checkpointInFlight = false;
      }
    },
  });

  //: The queue's own part of leaving, entering and locking (`chatQueue`, chat.js), here for the boot scripts' gzip
  //: ratchet: nothing waits before a turn has run, and that brings this file.
  Object.assign(chatQueue, {
    parked: new Map(), // conversation -> its waiting messages while another chat is on screen
    //: Waiting messages stay with their chat: left mid-answer, they were sent into the next one opened.
    leave() {
      if (chatQueue.items.length) chatQueue.parked.set(chatConv, chatQueue.items);
      Object.assign(chatQueue, { items: [], held: false }).show();
    },
    //: A deleted chat's answer is stopped and saved nowhere: it went on, was announced as coming, and failed to save.
    end(id) {
      for (const turn of chatQueue.live.values()) {
        if (turn.conv.id !== id) continue;
        turn.announced = turn.conv.gone = true;
        turn.controller.abort();
      }
      chatQueue.items = chatConv.id === id ? [] : chatQueue.items;
    },
    //: A lock: every chat still answered is stopped, and nothing waits.
    drop() {
      for (const turn of chatQueue.live.values()) turn.controller.abort();
      chatQueue.parked.clear();
      chatQueue.items = [];
    },
    //: Back in it they wait on; held if its answer has ended since, so nothing goes out unasked.
    enter() {
      for (const [conv, items] of chatQueue.parked) {
        if (conv !== chatConv && (conv.id === null || conv.id !== chatConv.id)) continue;
        chatQueue.parked.delete(conv);
        Object.assign(chatQueue, { items, held: !chatQueue.live.has(chatConv) }).show();
      }
    },
  });

  //: Moved from skills.js (boot) for the gzip ratchet: `runSkill` awaits this bundle first.
  // One dialog for everything a skill asks for. Two window.prompt boxes in a
  // row is how this started, and the second one gave no clue which skill it
  // belonged to or what the first answer had been.
  function askSkillInputs(skill, done, prior = {}, cancelled = null) {
    const overlay = $("skill-run-overlay");
    const fields = $("skill-run-fields");
    $("skill-run-title").textContent = skill.name;
    $("skill-run-description").textContent = skill.description || skill.prompt;
    fields.replaceChildren();
    const inputs = [];
    for (const item of skill.inputs || []) {
      const label = document.createElement("label");
      label.className = "field";
      const text = document.createElement("span");
      text.textContent = item.label || item.name;
      const box = document.createElement("input");
      box.type = "text";
      box.value = prior[item.name] ?? (item.default || "");
      box.maxLength = 200;
      box.placeholder = item.required ? "" : "optional";
      label.append(text, box);
      fields.appendChild(label);
      inputs.push({ item, box });
    }

    const close = () => {
      overlay.classList.add("hidden");
      document.removeEventListener("keydown", onKey);
    };
    const cancel = () => {
      close();
      if (cancelled) cancelled();
    };
    const submit = () => {
      const values = {};
      for (const { item, box } of inputs) {
        const value = box.value.trim();
        if (!value && item.required && !item.default) {
          box.focus();
          // Nothing is sent half-filled: a skill run with a blank {{topic}}
          // searches the whole notebook for nothing and reads as being ignored.
          toast(`“${skill.name}” needs ${item.label || item.name}.`, "info");
          return;
        }
        values[item.name] = value;
      }
      close();
      done(values);
    };
    const onKey = (event) => {
      if (event.key === "Escape") cancel();
      else if (event.key === "Enter" && event.target.tagName === "INPUT") submit();
    };

    $("skill-run-go").onclick = submit;
    $("skill-run-cancel").onclick = cancel;
    document.addEventListener("keydown", onKey);
    overlay.classList.remove("hidden");
    inputs[0]?.box.focus();
  }
  Object.assign(window, { askSkillInputs });
})();
