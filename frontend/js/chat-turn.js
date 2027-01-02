// One chat turn and what only it, or opening a saved chat, draws. Moved out of
// chat-attach.js, chat-agent.js and chat.js on 2026-11-01 for the gzip budget
// (boot diet, audit row 21 PF4): `chatSendTurn` (1,164 lines) is reached only by
// a Send, and `agentTimeline`, `addBubble`, the answer's follow-ups, reminder
// offer, memory and question cards, the run controls and the chat timer only by
// that turn, by `openConversation` (sheets-selects.js) or by the palette's agent
// (palette.js), each of which awaits `ensureModule("chatTurn")` first
// (lazy-entries.js). `sendChatMessage` does the same, and the chat box's first
// focus warms it, so Send finds the file in.
// The stream stage, the stages after it and the agent run timeline live in chat-turn-stream.js,
// chat-turn-after.js and chat-turn-agent.js, which share one ChatTurnKit object.

//: **A bare "undo" or "redo" typed in chat runs the app's own** (audit 1028
//: E13), as Ctrl+Z does: sent as a question it got the Help line, and the
//: change the person meant to take back stayed.
(() => {
  window.ChatTurnKit = window.ChatTurnKit || {};
  const Kit = window.ChatTurnKit;

  const CHAT_UNDO_WORDS = /^(undo|redo)( that| it| the (last |previous )?(change|delete|deletion|one))?( please| now)?[.!]*$/i;

  //: What the same words asked again go out with (`questionForBubble.again`): a skill run's settings, and the whole text the
  //: model read when more than the words shown went to it. That text has the added block in it already.
  const rerunOf = (opts, question) => ({
    ...Object.fromEntries(Object.entries(opts).filter(([key]) => key.startsWith("skill"))),
    ...(opts.displayText && question !== opts.displayText && { modelText: question, displayText: opts.displayText, appended: undefined }),
    ...((opts.skill || opts.displayText) && { skipPlanMode: true }),
  });
  const followsAPage = (opts) => !opts.modelText && chatWeb.lastUrl;
  //: A message that opens with thanks: Atlas's grateful moment (`atlasOn`).
  const CHAT_THANKS = /^\W*(?:many thanks|thanks|thank (?:you|u)|thx|cheers)\b/i;

  async function chatSendTurn(preset, opts = {}) {
    const input = $("chat-input");
    const status = $("chat-status");
    const prep = await chatSendTurn.stage.ask(preset, opts, input);
    if (prep.done) return prep.value;
    const { question, answeringAgent } = prep;
    opts = prep.opts;
    const committed = await chatSendTurn.stage.commit(opts, question, input, status);
    if (committed.done) return;
    const { sentAttachments, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentBoards, sentAttachmentCards } = committed;

    const t = chatSendTurn.stage.open({ opts, question, input, status, answeringAgent, sentAttachments, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentBoards, sentAttachmentCards });
    try {
      await chatSendTurn.stage.stream(t);
    } catch (error) {
      chatSendTurn.stage.fail(t, error);
    } finally {
      chatSendTurn.stage.teardown(t);
    }

    chatSendTurn.stage.paint(t);
    chatSendTurn.stage.settle(t);
    if (!t.answerRaw) {
      chatSendTurn.stage.empty(t);
      //: A turn stopped before its first word is still saved, so the question survives a reload (L-chat-535).
      if (t.stopped && !opts.replaceLast) await chatSendTurn.stage.persist(t);
      else if (!opts.replaceLast) await chatSendTurn.stage.unanswered(t);
      return;
    }
    await chatSendTurn.stage.persist(t);
    chatSendTurn.stage.afterAnswer(t);
    if (CHAT_THANKS.test(question)) window.atlasOn?.("thanked");
  }


  //: An answer nothing backs is saved with no rows, not with none asked: its count of none comes back on a reload.
  function groundingToSave(t) {
    return t.groundingSentences?.length || t.groundingSupport ? t.groundingSentences || [] : null;
  }

  // The row the finished turn is saved as: its answer and everything a reload redraws it from.
  function chatTurnPayload(t, turnRecord) {
    const { opts, question, sentAttachments, sentImages, sentDocuments, sentFiles, sentBoards, followupOf, sentPersona, bubble, timeline, toolEvents, effectiveUseTools, answerRaw, thinkingRaw, elapsedMs, resumeState, model } = t;
    return {
      question,
      turn_key: t.key,
      answer: answerRaw || (t.askedQuestion ? `Asked: ${t.askedQuestion}` : ""),
      thinking: thinkingRaw || null,
      tools: toolEvents.length ? toolEvents : null,
      // The run in the order it happened, so reopening the chat shows the
      // same step-by-step process rather than a flattened summary.
      steps: timeline.serialise(),
      // What this turn cost, so the conversation can show a running total.
      // Prompt + output, because both were sent through the model.
      tokens: t.stats
        ? (t.stats.prompt_tokens || 0) + (t.stats.output_tokens || 0)
        : null,
      // The whole metadata line, not just its total. `tokens` above is a sum,
      // which is right for the conversation's running total and useless for
      // rebuilding "3.9k/8k window · 12 tok/s · llama3.2", so on reload the
      // line used to vanish and the answer looked like it came from nowhere.
      stats: t.stats || null,
      // §89.4: which mode actually answered this turn (Ask vs. Agent): a
      // conversation can span mode switches, so this has to be per-turn, not
      // read off the toggle's current state on reload.
      used_tools: effectiveUseTools,
      //: Which persona wrote this reply, so reopening the chat draws its face
      //: and not whichever persona the picker shows by then.
      persona: savedPersona(sentPersona),
      //: What the Resume and Edit-step buttons need to exist again after a
      //: reload (`appendRunResumeControls`). Sent only for a turn that has
      //: somewhere to resume *to*: an ordinary answer would otherwise carry
      //: five null fields on every row for the sake of a button it never
      //: draws.
      resume:
        resumeState.stoppedAtStep !== null ||
        resumeState.stopped ||
        resumeState.ranOutOfRounds ||
        resumeState.skill
          ? resumeState
          : null,
      // How long the answer took, measured here because the client is the only
      // thing that saw the whole turn: the server reports per-round timings,
      // and an agent turn is several rounds plus the tool calls between them.
      elapsed_ms: elapsedMs,
      //: For a reload (W1).
      stopped: t.stopped,
      prior_versions: opts.priorVersions?.length ? opts.priorVersions : null,
      wrote: bubble.dataset.wrote,
      // The "N matching notes" disclosure's own data. Reported: "semantic
      // search results in chat messages keep disappearing" - true on every
      // reload, since none of this was ever saved. Only meaningful for a
      // grounded (non-conversational) turn that actually searched, so
      // omitted rather than sent empty when there's nothing to show.
      raw_results: t.meta?.raw_results?.length ? t.meta.raw_results : null,
      search_mode: t.meta?.search_mode || null,
      match_info: t.meta?.match_info && Object.keys(t.meta.match_info).length ? t.meta.match_info : null,
      connected_ids: t.meta?.connected_ids?.length ? t.meta.connected_ids : null,
      // The "Grounded in" chips' own data: same reasoning as raw_results
      // just above. Only meaningful alongside raw_results (renderAnswerGrounding
      // looks note content up in it), so there's nothing to persist without it.
      sentence_grounding: groundingToSave(t),
      related: t.related,
      support: t.meta?.composed ? t.groundingSupport : null,
      acts: t.actCards?.length ? t.actCards : null,
      chart: t.chart || null, panels: t.panels || null,
      //: What the answer showed and named, so a reopened chat still binds "and the other one" (O4).
      frame: t.turnFrame,
      objects: turnRecord.objects,
      held: t.held || null, //: the chat's held directives, so a reopened chat still holds them

      // Which uploads this turn actually used, asked for directly: without
      // this, a sent chat image had no record anywhere that anything still
      // used it, so the Library's "Clean orphaned media" tool (which can
      // only check notes, documents and whiteboard content for `/media/…`
      // references) would delete a real, sent attachment's file the moment
      // someone ran it. Persisting the ids here is what lets media_gc.py
      // recognise them as still in use.
      image_media_ids: sentImages.length ? sentImages : null,
      // Same reason as the ids above, one kind over: a document attached to a
      // message is what lets the bubble draw its chip again on reopen.
      document_ids: sentDocuments.length ? sentDocuments : null,
      file_ids: sentFiles.length ? sentFiles : null,
      // And the notes clipped with the paperclip, which until now were used to
      // build one prompt and then forgotten, the bubble showed no sign the
      // answer had been given a note to read.
      note_ids: sentAttachments.length ? sentAttachments : null,
      ...streamChatEvents.heldBody(sentBoards),
      followup_of: followupOf,
      //: Who wrote it and why, so a reload draws the badge, note card and Why trail (INBOX 1693).
      by: t.meta && { composed: t.meta.composed, model, source: t.source },
      why: t.whyLines,
      //: The thumbnails' words, so a reopened chat keeps them (INBOX 502).
      picture_alts: t.meta?.picture_alts && Object.keys(t.meta.picture_alts).length ? t.meta.picture_alts : null,
      picture_sizes: t.meta?.picture_sizes && Object.keys(t.meta.picture_sizes).length ? t.meta.picture_sizes : null,
    };
  }

  // The turn's stages, pulled out of `chatSendTurn` in the order it ran them (audit 1028 E44).
  // One object on the function rather than top-level names: the shared scope is capped.
  chatSendTurn.stage = {
    // The turn's bubbles, its live state and its place in the conversation: everything the stages after it share.
    open(p) {
      const { opts, question, input, status, answeringAgent, sentAttachments, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentBoards, sentAttachmentCards } = p;
      //: `key` names this turn, so sent twice it is saved once (conversation_late.py); `space` is where it was asked.
      const t = { ...p, key: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`, space: activeSpaceId() };
      createNoteSafely.ready?.();
      // Regenerate re-runs the same question without adding a duplicate "you".
      //
      // `displayText` is what the *user* said when the message carries an
      // instruction they did not type, Plan Plan appends one. Showing the appended
      // sentence back to them would read as the app putting words in their mouth,
      // and hiding the request entirely would leave the plan looking as though it
      // came from nowhere; the button they pressed is the explanation.
      //: What the person asks is shown, however far up they were reading; a message that waited its turn moves nothing.
      if (!opts.skipUserBubble && !opts.waited) $("chat-messages").dataset.stuck = "1";
      const userBubble = opts.skipUserBubble
        ? null
        : addBubble("user", opts.displayText || question, sentAttachmentCards);
      //: What asking it again carries (`questionForBubble.carried`); a reopened question has only its cards.
      if (userBubble) userBubble.sent = { noteIds: sentAttachments, imageMediaIds: sentImages, documentIds: sentDocuments, fileIds: sentFiles, mediaFileIds: sentMediaFiles, boardIds: sentBoards, attachmentCards: sentAttachmentCards, appended: opts.appended, rerun: rerunOf(opts, question) };
      //: A chip's question names the one it was offered under (INBOX 490); a regenerate keeps it.
      const followupOf = opts.followupOf || (opts.skipUserBubble ? [...$("chat-messages").querySelectorAll(".msg.user")].at(-1)?.dataset.followupOf : "") || null;
      markFollowup(userBubble, followupOf);
      //: **Who answers this question, captured once**, the way `effectiveUseTools`
      //: is below: the picker can move on while this reply is still streaming,
      //: and the bubble's face, the request and the saved turn must all name the
      //: persona that actually answered (the owner: "the avatars need to persist
      //: for what persona was used").
      //: A regenerate in another persona names it (`opts.persona`, E60): this answer only, the picker is left as it was.
      const sentPersona = opts.persona || $("persona-select").value || aiNameNow();
      const { bubble, stepsHolder, recordsHolder, groundingHolder, timeline, paintHooks } = addAssistantBubble(sentPersona);
      bubble.saving = []; // outcomes of cards pressed before the turn is saved wait here (`chatHistoryToSend.settle`)
      // The live counter rides in the bubble it is timing, and leaves with it.
      mountChatTimer(bubble);
      // A newer answer exists, so the previous one's chips stop being the end of
      // the thread: this bubble is, and it has none yet.
      refreshFollowupVisibility();
      // A placeholder until the first event arrives; the first real step evicts it.
      const pending = document.createElement("div");
      pending.className = "agent-step step-pending";
      const pendingLine = progressLine(null, { persona: sentPersona, words: true });
      pending.appendChild(pendingLine);
      stepsHolder.appendChild(pending);
      // The placeholder trails the work rather than vanishing at the first event,
      // so a turn that thinks for a while still shows one live line.
      //: `turnEnded`: `clearPending` appends, and appending a removed node puts it
      //: back, so a late delta after `finally` re-attached "Writing the answer"
      //: under a finished turn. The flag says the turn is over.
      t.turnEnded = false;
      //: Set by the model's first word; see the waiting line below (H8).
      t.heard = false;
      const clearPending = () => {
        t.heard = true;
        if (t.turnEnded) return;
        //: Only when not already last: `onAnswer` calls this per delta, and
        //: re-appending the last child restarts its CSS animation, which froze
        //: the three dots.
        if (stepsHolder.lastElementChild === pending) return;
        stepsHolder.appendChild(pending);
      };
      //: The line's words and shape are driven by `streamChat` itself (`progress:
      //: pendingLine` below), from the events that really arrive (INBOX 649), so
      //: no handler in this turn names a stage of its own.
      // **The turn is marked as generating for its whole length, not just until
      // the first event.** Reported as "none of the generating animations work",
      // and this is the mechanism: `clearPending` above runs on the first event
      // of *any* kind: including `meta`, which this app emits almost
      // immediately, well before the model has produced a word. So the dots
      // appeared for a few hundred milliseconds and then the bubble sat
      // completely still for however long the model actually took, which reads
      // as nothing happening at all.
      //
      // A class on the bubble, cleared in the `finally` that ends the stream, is
      // the state that genuinely lasts as long as the work does, every step
      // that arrives can still evict its own placeholder without taking the
      // "still working" signal down with it.
      bubble.classList.add("is-generating");
      t.meta = null;
      //: This turn's row in the Agent Activity panel, or null while the turn has
      //: done nothing worth a row. **Created lazily, on the first plan or the
      //: first tool call**, and that is deliberate: a plain question with a plain
      //: answer is not a "run", and a row per chat message would rebuild the wall
      //: of text this panel was just taken apart to stop being.
      t.activityRun = null;
      t.toolsActed = false;
      t.stats = null;
      // Captured so the final save below can persist it. Reported directly: the
      // "Grounded in" chips under a direct Q&A answer only ever existed for the
      // live stream: reopening the chat, or leaving the tab and coming back,
      // showed an answer with no sources at all. Same unfixed-until-now shape as
      // raw_results/search_mode/match_info a few lines below, which got exactly
      // this treatment already for the same reported-missing-on-reload reason.
      t.groundingSentences = null;
      t.chatOffer = t.chart = t.panels = null; // the chart and strips are saved with the turn (L-chat-380)
      //: The screen-aware next step (E52): drawn beside the answer, never in its text.
      t.chatTip = "";
      t.whyLines = null; // the why event (B30), drawn last
      t.groundingSupport = null; // the stream's own support, saved with a composed turn (INBOX 1706)
      t.composedNext = t.previewNext = []; // a composed answer's own next questions (INBOX 725), the draft's (L-chat-551)
      t.turnFrame = null; // what the composed answer showed, echoed with the next turn
      //: **Numbered while it streams, as the Ask tab is** (INBOX 320, the
      //: askcite row): the backend sends the rows so far each time a sentence
      //: completes (`grounding_live`), and the markers are put back after every
      //: live paint, which rebuilds the step. The numbering is the final pass's
      //: own (`chatSourcesFrom` over this turn's meta), so a digit that appears
      //: mid-answer is the digit it keeps. The `grounding` event still replaces
      //: these rows when the stream ends.
      t.liveSources = null;
      const placeLiveCitations = () => {
        if (t.groundingSentences?.length) {
          addInlineCitations(
            bubble.querySelectorAll(".bubble-answer"),
            t.groundingSentences,
            t.meta?.raw_results || [],
            t.liveSources
          );
        }
      };
      paintHooks.afterAnswerPaint = () => (placeLiveCitations(), chatScrollToEnd()); // a live paint lands after its delta, so it pins the pane itself (L-chat-859)
      // INBOX 272 part 1: set when the model couldn't call tools and the turn
      // was silently answered as plain Q&A instead. Captured here, rendered
      // once the stream is over (same reason `groundingSentences` waits: a
      // notice drawn mid-stream would be for a bubble the live renderer is
      // about to rebuild).
      t.toolsUnsupportedEvent = null;
      // Whether the user pressed Stop. An empty answer they asked for needs no
      // explanation; one they didn't ask for does.
      t.miss = undefined;
      t.failure = "";
      t.stopped = false;
      // Set when the agent ends its turn by handing the job to a saved skill.
      // The run can't start from inside the stream, this turn is still holding
      // the input box and the conversation, so it is remembered and started
      // once everything below has run.
      t.handoff = null;
      // Set when the turn ended by asking the person something: the question is
      // the answer, and "the model finished without writing anything" over a
      // question card (INBOX 169, with a screenshot) blamed the model for
      // doing what it was told.
      t.asked = false;
      t.askedQuestion = null;
      // Set when the turn stopped because it ran out of rounds, and, for a skill
      // run: the step it did not get past. Both become a button at the end of the
      // bubble rather than a sentence asking the user to type "carry on".
      t.ranOutOfRounds = false;
      t.stoppedAtStep = null;
      t.pausedForManual = false;
      t.waiting = false;
      const startedAt = performance.now();
      const toolEvents = []; // {label, ok}: persisted so chips survive a reload
      //: Everything this turn opened, deduped on kind+id, for the Sources panel.
      //: A Map rather than an array because a turn that reads the same note twice
      //: has one source, not two, and `touched` arrives per tool call.
      const touchedItems = new Map();
      chatController = new AbortController();
      const controller = chatController;
      //: Half-rendered markdown is not read out frame by frame while it streams (E68).
      $("chat-messages").setAttribute("aria-busy", "true");
      //: The app's mark lifts its cells while a turn runs (phone-shell.js).
      syncEmblemBusy();
      //: Atlas looks up to think while a turn runs (avatars.js).
      if (typeof setAtlasMood === "function") setAtlasMood("thinking");

      // --- the turn owns its conversation ----------------------------------------
      // `chatConv` is reassigned by every switch, and saves used to read it live,
      // so a turn that finished after a switch was written into whichever chat was
      // open. `convRef` pins the asking conversation; `viewing()` says whether it
      // is still on screen, the only time this turn may touch the pane.
      const convRef = chatConv;
      const viewing = () => chatConv === convRef;

      chatSendTurn.stage.goLive({ opts, question, userBubble, bubble, controller, convRef });
      t.status = chatSendTurn.stage.ownStatus(status, viewing);

      // --- checkpointing a long turn --------------------------------------------
      // A row for this turn already exists, so the save at the end has to update
      // it rather than append a second copy of the same exchange.
      t.checkpointed = false;
      t.checkpointInFlight = false;
      //: The checkpoint's own promise, so the save at the end can wait for it.
      //: Without it a fast model finished while the first checkpoint's create
      //: was still in flight, the end save saw no id yet and created a second
      //: conversation: the README's Chat shot listed "What is left before the
      //: Harbor launch?" twice, 43ms apart (INBOX 431 (g)).
      t.checkpointRun = null;

      Object.assign(t, { keepCard(card, mark = card) { mark.act_slot = (t.actCards ||= []).length; t.actCards.push(card); }, userBubble, followupOf, sentPersona, bubble, stepsHolder, recordsHolder, groundingHolder, timeline, paintHooks, pending, pendingLine, startedAt, toolEvents, touchedItems, controller, convRef, viewing, clearPending, placeLiveCitations });
      chatStreaming.turn = t; // for `keepLiveAnswers`
      //: **A new chat gets its row at send time, not at the first agent round.**
      //: A plain answer has no round boundary, so a chat started with one had no
      //: row, and so no entry in the list, until the reply finished: start a new
      //: chat, open another, and the first one could not be reached again until
      //: it was done (the owner, 2026-10-12). The row holds the question and an
      //: empty answer; `openConversation` already drops that partial turn and
      //: puts the live bubbles back (`isStreamingConversation`).
      if (convRef.id === null && !convRef.private) chatSendTurn.stage.checkpointTurn(t);

      // Captured once, not re-read at save time: the toggle can move on to the
      // next message while this one is still streaming, and the meta line and
      // the saved turn must both say what actually answered *this* question.
      //: Agent only when something can call tools: the saved toggle stays on with
      //: no model (renderChatModeSeg greys it), and a turn sent then is Ask's.
      const effectiveUseTools = opts.useTools ?? ($("tools-toggle").checked && !(aiIsOff() && !modelStatus?.tools_engine));
      t.effectiveUseTools = effectiveUseTools;
      return t;
    },
    // The live nodes, kept: `openConversation` rebuilds the transcript, so coming
    // back re-attaches these same still-streaming elements. Set once here, never
    // by a switch, or the notice names the wrong conversation.
    goLive({ opts, question, userBubble, bubble, controller, convRef }) {
      chatStreaming = {
        conv: convRef,
        question,
        title: $("chat-title").textContent || "that chat",
        //: The question with it, asked again or new: coming back draws the pair from here.
        nodes: [userBubble || [...$("chat-messages").querySelectorAll(".msg.user")].at(-1), bubble].filter(Boolean),
        replaces: Boolean(opts.replaceLast),
        controller,
        announced: false,
      };
      chatQueue.live.set(convRef, chatStreaming);
    },
    //: The status line belongs to the chat on screen: a turn answering another one writes nothing there ("The model is
    //: writing…" stood under a new, empty chat for good).
    ownStatus: (status, viewing) => ({
      classList: status.classList,
      get textContent() { return status.textContent; },
      set textContent(words) { if (viewing()) status.textContent = words; },
    }),
    // What was typed, joined with the selection and cited page, for the model only.
    async ask(preset, opts, input) {
      const typed = chatTidyTyped((preset ?? input.value).trim());
      if (!typed) {
        //: Pressing Send on an empty box did nothing at all (dog3-1026 row 12).
        if (preset == null) {
          toast("Type a message first.");
          input.focus();
        }
        return { done: true };
      }
      if (preset == null && CHAT_UNDO_WORDS.test(typed)) {
        input.value = "";
        return { done: true, value: chatWriteRecord("chatHistoryTyped", /^undo/i.test(typed), typed) };
      }

      opts = chatSendTurn.stage.keepDraft(preset, opts, input, typed);

      // Plan mode is applied here, on the way out, rather than by whatever control
      // was pressed: so Send, Enter and a suggestion chip all get planned when the
      // mode is on. `opts.plan` means this message IS a plan already (the plan
      // runner re-sends through here), so it must not be planned again.
      //
      // The user's own words go in the bubble; the planning instruction is appended
      // for the model only. `displayText` already exists for exactly this.
      //: Whatever is sent while a skill waits for an answer is that answer, and the run goes on (L-chat-10100).
      opts = withSkillAnswer(opts, typed);
      const planned = opts.plan || opts.skipPlanMode ? null : applyPlanMode(typed);
      let question = planned || typed;
      const base = question;
      if (planned && !opts.displayText) opts = { ...opts, displayText: typed };
      //: **The selection joins the question here, and only for the model.** It is
      //: appended after Plan mode's own rewrite for the same reason that rewrite
      //: exists at all: `displayText` is what the user said, and showing them a
      //: block of their own note quoted back at them under their question would
      //: read as the app putting words in their mouth. The chip above the box is
      //: what tells them it is going.
      //:
      //: Re-validated at this moment rather than reused from when it was attached
      //:, see `revalidateSelection` for what changes in between and why sending
      //: stale offsets is the worst of the three outcomes.
      const sentSelection = attachedSelection ? revalidateSelection(attachedSelection) : null;
      if (sentSelection) {
        if (!opts.displayText) opts = { ...opts, displayText: typed };
        question = `${question}\n\n${selectionContextBlock(sentSelection)}`;
      }
      //: A cited web page joins the same way and for the same reason: the model
      //: reads it, the bubble shows only what the user typed, and the chip above
      //: the box is what said it was going.
      if (attachedWebPage) {
        if (!opts.displayText) opts = { ...opts, displayText: typed };
        question = `${question}\n\n${webPageContextBlock(attachedWebPage)}`;
      } else if (followsAPage(opts) && (await ensureModule("webClip"))) {
        const page = await webFollowUp(typed, chatWeb.lastUrl);
        if (page) {
          if (!opts.displayText) opts = { ...opts, displayText: typed };
          question = `${question}\n\n${webPageContextBlock(page)}`;
        }
      }
      ({ question, opts } = Kit.withAppended(question, base, opts, typed));
      // Over the server's limit: say so, keep the draft (audit 1028 E8).
      if (question.length > prefs.limits.question_max) return { done: true, value: lazyScript("/js/chat-edit.js").then(() => chatTooLong(typed, !preset)) };
      lastChatQuestion = question;
      if (!opts.replaceLast && !opts.again) regenerateLastAnswer.retries = 0; // a new question is a first ask

      // Consumed once: this send, button click or free-typed reply alike, is
      // the answer to whatever question was pending, and the next one after it
      // is an ordinary message again.
      const answeringAgent = opts.answeringAgent ?? chatAwaitingAgentAnswer;
      chatAwaitingAgentAnswer = false;
      // Whatever is sent while a question card waits is its answer (INBOX 171):
      // the card folds into its chip and cannot send a second one.
      settlePendingAgentQuestion(opts.displayText ?? typed);
      return { typed, question, opts, answeringAgent };
    },

    // The send is committed: staged pictures uploaded, attachments snapshotted, the composer cleared.
    async commit(opts, question, input, status) {
      // **Staged images become real uploads here**, at the moment the message is
      // actually committed: see `attachImageFiles` for why nothing was uploaded
      // when they were attached.
      //
      // Before the snapshot below, because that snapshot reads `img.id` and a
      // staged image has none until this runs. A failure stops the send and says
      // so: a message arriving without the picture it was written about is worse
      // than one that refuses and explains.
      const importFiles = async () => {
        if (attachedDocuments.some((d) => d.file)) await commitStagedDocuments();
      };
      if (!(await chatSendTurn.stage.upload(opts, input, status, importFiles))) return { done: true };

      // Snapshot the attachments for this message. A regenerate re-uses the same
      // ones; a fresh send clears them, so they don't silently ride along on
      // every later question.
      const sentAttachments = opts.noteIds || attachedNoteIds.slice();
      const sentImages = opts.imageMediaIds || attachedImages.map((img) => img.id);
      const sentDocuments = opts.documentIds || attachedDocuments.map((d) => d.id);
      const sentFiles = opts.fileIds || attachedFiles.filter((f) => typeof f.id === "number").map((f) => f.id);
      const sentMediaFiles = opts.mediaFileIds || attachedFiles.filter((f) => typeof f.id === "string").map((f) => Number(f.id.slice(1)));
      const sentBoards = opts.boardIds || attachedBoards.map((b) => b.id);
      // What the bubble will draw. Built here, while the composer still knows the
      // names and urls: after the clear below there is nothing left to build it
      // from, and a round trip to re-fetch what we already had would show the
      // message without its pictures for as long as that took.
      const sentAttachmentCards = opts.attachmentCards || [
        ...attachedImages.map((img) => ({
          kind: "image",
          id: img.id,
          url: img.url,
          name: img.name || "Attached image",
          // A just-uploaded image has no caption yet, captioning runs in the
          // background once the message commits it. Reopening the chat picks the
          // caption up from `GET /conversations/{id}`, which is where it lands.
          caption: "",
          text: "",
          private: Boolean(img.private),
        })),
        ...attachedDocuments.map((d) => ({ kind: d.kind || "document", id: d.id, name: d.name })),
        // Library files: the same card list as the other kinds, so the bubble
        // shows every reference the question was given rather than three of four.
        ...attachedFiles.map((f) => ({ kind: "file", id: f.id, name: f.name })),
        // A mind map, same card list again, the bubble has to show every
        // reference the question was given, and a map is the one whose absence
        // would be least obvious (its outline is invisible in the transcript).
        ...attachedBoards.map((b) => ({ kind: b.kind, id: b.kind === "map" ? b.id : Number(b.id.split(":")[1]), name: b.name })),
        // The paperclip's own attachments. Same card list as the other two kinds
        // so the bubble shows every reference this question was given, not two of
        // the three.
        ...attachedNotes().map((entry) => ({
          kind: "note",
          id: entry.id,
          name: noteLabel(entry, 60),
        })),
      ];
      if (!opts.replaceLast && !opts.again) {
        // The staged bytes are on the server now, so the local Blob references
        // are dead weight: an object URL lives as long as the document unless it
        // is revoked, and a chat session sending several images would hold every
        // one of them in memory for the life of the tab. The upload's real url is
        // what the sent bubble draws from, so nothing on screen depends on these.
        for (const image of attachedImages) {
          if (image.objectUrl) URL.revokeObjectURL(image.objectUrl);
          image.objectUrl = null;
        }
        attachedNoteIds = [];
        attachedImages = [];
        attachedDocuments = [];
        attachedFiles = [];
        attachedBoards = [];
        //: Cleared with the rest, and for the same stated reason: a selection that
        //: rode along on every later question would be the app answering about a
        //: paragraph the user stopped talking about three messages ago.
        attachedSelection = null;
        attachedWebPage = null;
        renderAttachments();
        renderImageAttachments();
        renderDocumentAttachments();
        renderFileAttachments();
        renderBoardAttachments();
        renderSelectionAttachment();
        renderWebPageAttachment();
        closeNotePicker();
      }

      //: Same loan as in `openConversation`: `chatEmptyState` can have moved this
      //: element inside `#chat-messages`, and a caller that cleared the pane first
      //: would find it gone.
      $("chat-suggest")?.classList.add("hidden");
      //: The box stays open while the answer streams, so the next message can
      //: be written and queued (INBOX 1321); Escape still stops the answer.
      hide("chat-send");
      show("chat-stop");
      status.classList.remove("error");
      status.textContent = "Searching your notes…";
      startChatTimer();
      return { sentAttachments, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentBoards, sentAttachmentCards };
    },
  };

  //: **Re-validated at send, not trusted from when it was attached.** This is
  //: the part of odysseus's `getSelectionContext()` worth porting exactly
  //: (`static/js/document.js`, AGPL: this project is AGPL-3.0, see
  //: ANALYSIS.md): between selecting a passage and pressing send, the user can
  //: type above it, undo, or edit the note entirely, and stored offsets then
  //: point at *different words*. Sending those would hand the model text from a
  //: region the user is no longer looking at, attributed to a line number that
  //: is now someone else's line: wrong in the most confusing possible way.
  //:
  //: Three outcomes, and each is said plainly to the model rather than papered
  //: over: the offsets still hold; the passage moved (found elsewhere, so the
  //: line number is recomputed); or the passage is gone from the surface, in
  //: which case the text is still sent, the user asked about it, but with no
  //: position claimed at all.
  function revalidateSelection(context) {
    //: A reading is a copy of what was read, not a place in a surface.
    if (context.kind === "reading") return { ...context, position: "exact" };
    //: **Through `docSurfaceById`, never `getElementById` alone.** A document
    //: whose CodeMirror engine has mounted keeps `#doc-content` in the markup as
    //: the form's empty value carrier: it is still an `HTMLTextAreaElement` and
    //: its `.value` is still `""`, so reading it directly passed the type check
    //: and then told the model every document passage was `gone` while the
    //: passage was on screen (measured on the branch head by
    //: `scratchpad/ui-sweeps/docsel.js`: "gone" for an untouched selection).
    //: `docSurfaceById` resolves `doc-content` to whichever surface is editing,
    //: and a note box that has mounted the engine the same way.
    //:
    //: Guarded by `typeof`, because documents.js is in the Library's lazy bundle
    //: (`LAZY_MODULES`) and a selection taken from the capture box can be sent
    //: before that bundle has ever loaded; the textarea is the right answer
    //: there anyway.
    const el = document.getElementById(context.surfaceId);
    const surface =
      typeof docSurfaceById === "function"
        ? docSurfaceById(context.surfaceId)
        //: `{ text }` rather than the element itself, so the one line below that
        //: reads the words reads the same property in both branches.
        : el instanceof HTMLTextAreaElement
          ? { text: el.value }
          : null;
    if (!surface || typeof surface.text !== "string") {
      //: The note was closed or the document navigated away from. Nothing to
      //: check against, so nothing is claimed.
      return { ...context, position: "unknown" };
    }
    const value = surface.text;
    if (value.slice(context.start, context.end) === context.text) {
      return { ...context, position: "exact" };
    }
    const found = value.indexOf(context.text);
    if (found === -1) return { ...context, position: "gone" };
    const upToCaret = value.slice(0, found + context.text.length);
    return {
      ...context,
      start: found,
      end: found + context.text.length,
      line: upToCaret.split("\n").length,
      column: upToCaret.length - (upToCaret.lastIndexOf("\n") + 1) + 1,
      position: "moved",
    };
  }

  // --- "Make this a reminder" under the answer to a dated intention ------------
  //
  // "I need to call the dentist on Friday" is a reminder said aloud (the owner,
  // 2026-10-27; CHAT_PLAN decision 79). `POST /reminders/suggest` reads the
  // message by rules alone, so the chip is the same with a model up or down,
  // and it makes nothing: one press creates, with the usual Undo. Like the
  // follow-ups it is fired after the turn is saved, never awaited, silent on
  // every failure, and only drawn if its bubble is still on screen.
  async function offerReminder(bubble, question) {
    if (!bubble || !question || bubble.querySelector(".tool-confirm")) return; // a card is already the act
    let found = null;
    try {
      const read = await apiJson("/reminders/suggest", {
        method: "POST",
        silent: true,
        body: JSON.stringify({ text: String(question).slice(0, 4000), tz_offset_minutes: -new Date().getTimezoneOffset() }),
      });
      found = read?.suggestion || null;
    } catch {
      return; // an offer that fails is no offer, not an error on a fine answer
    }
    if (!found || !bubble.isConnected) return;
    bubble.querySelector(":scope > .chat-reminder-offer")?.remove();
    const row = document.createElement("div");
    row.className = "chat-reminder-offer";
    const offer = chip(`ph:alarm Make this a reminder: ${found.text}, ${relativeWhen(found.due_at)}${found.guess ? " (a guess)" : ""}`, "", async () => {
      offer.classList.add("hidden");
      try {
        const made = await apiJson("/reminders", {
          method: "POST",
          body: JSON.stringify({
            text: found.text,
            due_at: found.due_at,
            priority: found.priority || "normal",
            recurring: found.recurring || "none",
            alert_minutes: found.alert_minutes ?? null,
          }),
        });
        reminderMadeUndo(made);
        loadReminders();
        row.replaceChildren(Object.assign(document.createElement("span"), { className: "muted", textContent: `Reminder set: ${relativeWhen(made.due_at)}.` }));
      } catch (error) {
        offer.classList.remove("hidden");
        toast(error.message || voiceLine("failed", "make that reminder"), true);
      }
    });
    offer.title = "Makes a reminder when you press this";
    offer.setAttribute("aria-description", "Makes a reminder from what you wrote; nothing is made until you press this");
    row.appendChild(offer);
    bubble.appendChild(row);
    chatScrollToEnd();
  }

  // --- "what to ask next" chips under a finished answer -------------------------
  //
  // The empty-state chips (loadChatSuggestions) taught the feature for the first
  // question and then went away, which left every turn after it ending on a blank
  // box. These are the same idea for the turn you just read.
  //
  // Three things this must not do, all of which are why it lives out here rather
  // than inside the streaming loop:
  //
  // - **Delay the answer.** It fires after the turn is rendered and saved, and
  //   nothing awaits it.
  // - **Show an error.** `/chat/followups` returns [] on every failure path
  //   including the AI being off, and [] renders nothing at all. A row that says
  //   "couldn't suggest anything" is worse than no row.
  // - **Attach to the wrong bubble.** The reply can land after the reader has
  //   sent another message or opened a different conversation, so the bubble it
  //   was asked for has to still be on screen when it does.
  async function offerFollowups(bubble, question, answer, given = null) {
    if (!bubble || !question || !answer) return;
    //: `given`: a composed answer's own next questions, already in hand.
    let picks = given || [];
    //: Asks the turn brought (a call's, a persona's hello) stand: no model call to replace them (the owner 2026-12-13).
    //: "As typed: ..." is the way back from a slip, not a next question (L-chat-3247).
    const brought = JSON.parse(bubble.dataset.followups || "[]").some((pick) => !pick.startsWith("As typed: "));
    if (!given && !brought) {
      try {
        picks = await apiJson("/chat/followups", {
          method: "POST",
          silent: true,
          body: JSON.stringify({ question: clipFor("followQuestion", question), answer: clipFor("followAnswer", answer) }),
        });
      } catch {
        return; // no honest error state for a suggestion, see the module note
      }
    }
    //: A call's asks arrive mid-stream and are only drawn then (ask-compose.js);
    //: saved here, after the turn, so they cannot race its save (INBOX 1300 C42).
    //: Merged with them, as Ask does: a hello's own chip and the notebook's subjects are one strip (2026-12-13).
    picks = AnswerKit.nextPicks(JSON.parse(bubble.dataset.followups || "[]"), picks);
    if (!Array.isArray(picks) || !picks.length) return;
    // `isConnected` is the check that matters: a deleted turn, a cleared chat or
    // a switched conversation all detach the bubble, and appending to a detached
    // node is an invisible leak rather than a visible bug.
    if (!bubble.isConnected) return;
    renderFollowups(bubble, picks);
    // Saved, so they are still there next time. Reported directly: "suggested
    // repsponse continuation prompts in chat doesnt persist and disappears once
    // I switch chat sessions or quit the app", they never persisted because
    // nothing stored them; they lived only on this DOM node.
    //
    // Not awaited and silent, for the same reason the request above is: this is
    // bookkeeping behind a suggestion, and a failed save must not put an error
    // on screen over an answer that is fine.
    saveFollowups(bubble, picks);
  }

  //: What the model is actually told. Terse on purpose: it rides on every
  //: message that carries a selection, and the tool schemas are already the
  //: dominant fixed cost of a round (§R5 item 1).
  function selectionContextBlock(context) {
    if (context.kind === "reading") {
      return [`The user is asking about the text read (OCR) from ${context.title}:`, "", context.text, ""].join("\n");
    }
    const where =
      context.position === "gone" || context.position === "unknown"
        ? `${context.title} (the user has since edited it, so this passage may no longer be there)`
        : `${context.title}, line ${context.line}, column ${context.column}`;
    const parts = [`The user has selected this passage in ${where}:`, "", context.text, ""];
    const around = [context.before, context.after].some((t) => (t || "").trim());
    if (around) {
      parts.push(
        "Immediately around it, for context only, do not treat it as the question:",
        "",
        `…${context.before}⟦selection⟧${context.after}…`
      );
    }
    return parts.join("\n");
  }

  //: Upload whatever is still staged, and return the attachment list with real
  //: ids. Called at the moment a message is actually sent, the point where the
  //: user has committed to it and the server needs to know.
  //:
  //: A failure here has to stop the send rather than drop the picture quietly:
  //: a message that arrives without the image it was written about is worse
  //: than one that refuses to send and says why.
  async function commitStagedImages() {
    for (const image of attachedImages) {
      if (image.id) continue; // already on the server (a regenerate re-uses these)
      const form = new FormData();
      form.append("file", image.file);
      //: A picture pasted or dropped into a chat is private to it (L-chat-680): not listed in the
      //: Library, not searched, not read. The vision model still sees it for this reply; "Add to
      //: library" on the picture files it and starts its readers. Settings can file them instead (L-chat-1108).
      form.append("pasted", "true");
      // No explicit Content-Type: the browser sets its own multipart boundary
      // for a FormData body, and `api()`'s default JSON header would be wrong
      // here: the same reason the editor's own image-drop upload overrides
      // headers rather than merging.
      const uploaded = await apiJson("/media/upload", {
        method: "POST",
        headers: authHeaders(),
        body: form,
      });
      image.id = uploaded.id;
      image.url = uploaded.url;
      image.private = true;
      image.name = uploaded.filename || image.name;
    }
    return attachedImages;
  }

  async function saveFollowups(bubble, picks) {
    if (chatConv.id === null) return; // an unsaved chat has no turn to attach to
    // Which turn this bubble is: its index among the saved assistant bubbles, which is
    // exactly how every other per-turn endpoint in this file addresses one.
    const bubbles = [...$("chat-messages").querySelectorAll(".msg.assistant:not([data-unsaved])")];
    const index = bubbles.indexOf(bubble);
    if (index === -1) return;
    const conversationId = chatConv.id;
    await apiJson(`/conversations/${conversationId}/turns/${index}/followups`, {
      method: "PUT",
      silent: true,
      body: JSON.stringify({ followups: picks, question: chatConv.turns[index]?.question }),
    }).catch(() => {});
  }

  function paintChatTimer() {
    const box = chatTimerBox;
    if (!box || document.hidden) return; // a hidden tab paints nothing; the next tick catches up
    const seconds = Math.floor((performance.now() - chatTimerStartedAt) / 1000);
    // Plain seconds under a minute, m:ss above it, "97s" is a number you have
    // to convert, and by then it is the interesting case.
    box.textContent =
      seconds < 60
        ? `${seconds}s`
        : `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  }

  // Put the counter in the bubble this turn is being written into.
  function mountChatTimer(bubble) {
    if (!bubble) return;
    chatTimerBox?.remove();
    const box = document.createElement("span");
    box.className = "msg-timer";
    box.setAttribute("aria-hidden", "true"); // the status line already says it aloud
    chatTimerBox = box;
    // Beside the role label, which is the bubble's own header row, it reads as
    // "LIBRARIAN · 4s" rather than as a number floating in the answer.
    (bubble.querySelector(".msg-role") || bubble).appendChild(box);
    paintChatTimer();
  }

  function startChatTimer() {
    // Started before the bubble exists, the clock has to include the wait for
    // the first byte, which on a cold local model is most of it. `mountChatTimer`
    // gives it somewhere to draw a moment later.
    chatTimerStartedAt = performance.now();
    secondTick.add(paintChatTimer);
  }

  function stopChatTimer() {
    secondTick.remove(paintChatTimer);
    // Taken off screen, not left showing: the answer is finished, and its
    // metadata line already carries the final duration. A live-looking counter above a
    // finished answer is the bug this replaced.
    chatTimerBox?.remove();
    chatTimerBox = null;
  }

  function settlePendingAgentQuestion(answer) {
    if (pendingAgentQuestion) pendingAgentQuestion.settle(answer);
  }

  // The files a message carried, under the message that carried them.
  //
  // Reported directly: "images and files uploaded into a chat conversation
  // arent rendered with the chat messages, the captions arent viewable…and they
  // arent previewable or quick navigatable to their stored location in the
  // library or documents etc or viewable in a better environment". All of that
  // was true: the composer showed a thumbnail chip until you pressed send, and
  // then the picture vanished from the conversation entirely, the ids were
  // stored (for the model and for media_gc) and nothing ever drew them again.
  //
  // `attachments` comes hydrated from `GET /conversations/{id}` on reload and is
  // built locally on a live send, so both paths render the same thing.
  function chatAttachmentStrip(attachments) {
    if (!attachments || !attachments.length) return null;
    const strip = document.createElement("div");
    strip.className = "msg-attachments";
    const images = attachments.filter((a) => a.kind === "image");

    for (const item of attachments) {
      if (item.kind === "image") {
        const figure = document.createElement("figure");
        figure.className = "msg-attachment msg-attachment-image";
        const img = document.createElement("img");
        img.src = mediaSrc(item.url);
        img.alt = item.caption || item.name || "";
        img.loading = "lazy";
        img.title = "Click to view it full size";
        // An upload deleted from the Library long after this message was sent
        // resolves to a row that no longer has a file. Hiding the broken tile
        // is what the gallery does; saying so is better than a grey box.
        img.addEventListener("error", async () => {
          if (await keptAsLockedPicture(img)) return; // sealed, not deleted (L-general-970)
          figure.classList.add("msg-attachment-missing");
          img.remove();
          const gone = document.createElement("p");
          gone.className = "muted text-sm";
          gone.textContent = `“${item.name}” isn't in your library any more.`;
          figure.prepend(gone);
        });
        img.addEventListener("click", () =>
          openLightbox(
            images.map((i) => ({
              id: i.id,
              private: i.private,
              filename: i.name,
              getUrl: () => mediaSrc(i.url),
              caption: i.caption || "",
              text: i.text || "",
            })),
            images.indexOf(item)
          )
        );
        figure.appendChild(img);

        // The caption, which is the half the report names twice. Shown under
        // the thumbnail rather than only in the lightbox: a picture in a
        // conversation is often referred to by what it shows.
        if (item.caption) {
          const caption = document.createElement("figcaption");
          caption.className = "muted text-sm";
          caption.textContent = item.caption;
          figure.appendChild(caption);
        }

        //: **The other half nothing said out loud.** Asked for directly: "in
        //: the chat, when an image and/or document is captioned and ocr is
        //: used it should be tagged under the image in the chat bubble." The
        //: caption was already shown above; `item.text` (the vision-OCR or
        //: Tesseract reading) was resolved by the backend the whole time
        //: (`_hydrate_attachments` in routes_conversations.py) and handed to
        //: the lightbox on click, but nothing in the bubble itself said a
        //: reading existed at all, so the only way to learn one was there was
        //: to open the picture and look.
        //:
        //: A badge, not the text itself: this app has already learned that
        //: lesson once (`ai/embeddings.py`'s `MAX_MEDIA_TEXT_CHARS` note on why
        //: a whole page of transcription does not belong inline in a note), and
        //: a chat bubble is an even worse place for a page of OCR text to land
        //: uninvited. Same "Read · N words" shape the Files sub-tab's reading
        //: list already uses, so the same fact reads the same way everywhere it
        //: appears.
        if (item.text) {
          const words = wordCount(item.text);
          const badge = document.createElement("button");
          badge.type = "button";
          badge.className = "chip msg-attachment-read-badge";
          setLabel(badge, `ph:scan Read · ${words.toLocaleString()} words`);
          badge.title = "Text found in this picture";
          badge.setAttribute("aria-description", "Text was found in this picture. Press it to see the page");
          //: Same lightbox call the thumbnail itself uses, so "click the
          //: picture" and "click the badge that says there is text on it" land
          //: on the same place rather than becoming two different doors.
          badge.addEventListener("click", () =>
            openLightbox(
              images.map((i) => ({
                id: i.id,
                private: i.private,
                filename: i.name,
                getUrl: () => mediaSrc(i.url),
                caption: i.caption || "",
                text: i.text || "",
              })),
              images.indexOf(item)
            )
          );
          figure.appendChild(badge);
        }

        const actions = document.createElement("div");
        actions.className = "msg-attachment-actions";
        if (item.private) {
          // DELETE is the Undo: the picture is private to the chat again (L-chat-680).
          const put = (on) => apiJson(`/media/${item.id}/library`, { method: on ? "POST" : "DELETE" }).then(() => (item.private = !on));
          const keep = smallButton("ph:images Add to library", "Keep this picture in your Library: it is then searched and read", () =>
            put(true).then(() => {
              keep.remove();
              offerUndo("Added a picture to the Library", "Added to your Library. Its caption is written in the background.", () => put(false).then(() => actions.prepend(keep)), () => put(true).then(() => keep.remove()));
            }, () => toast("The picture could not be added to the Library.", true, { retry: () => keep.click() }))
          );
          actions.appendChild(keep);
        } else actions.appendChild(
          smallButton("ph:image Library", `Find “${item.name}” in your library`, () =>
            // One helper, because the media view is two sub-tabs now and a PDF
            // has to land on Files rather than on Images. See
            // `focusLibraryFile` in library.js.
            focusLibraryFile(item.name, item.url || item.name)
          )
        );
        figure.appendChild(actions);
        strip.appendChild(figure);
        continue;
      }

      strip.appendChild(notebookCard(item));
    }
    return strip;
  }

  //: **The way onward, built in one place so both paths draw the same buttons.**
  //:
  //: Reported: "the continue step and edit step buttons in the chat arent
  //: persistent and disappeared when I came back to the chat". They were built
  //: only while the stream was finishing, from local variables (`stopped`,
  //: `stoppedAtStep`, the skill and its inputs) that nothing wrote down, so a
  //: run you stopped offered Resume until the moment you changed tab and then
  //: silently stopped offering it, with the run's work still sitting there and
  //: no way back to it. The state is saved on the turn now (`resume` in the
  //: turn body) and `openConversation` calls this with it, which is the same
  //: shape the Sources panel, the grounding chips and the followups each had
  //: to be given for the same reason.
  //:
  //: One function rather than a copy in the reopen path: the comment on
  //: `assistantMessageActions` is about exactly this pair of paths drifting.
  function appendRunResumeControls(bubble, spec) {
    if (!bubble || !spec) return;
    const stopped = Boolean(spec.stopped);
    const stoppedAtStep = typeof spec.stoppedAtStep === "number" ? spec.stoppedAtStep : null;
    const pausedForManual = Boolean(spec.pausedForManual);
    const ranOutOfRounds = Boolean(spec.ranOutOfRounds);
    const editStepAction = (index) => ({
      label: `ph:pencil-simple Edit step ${index + 1}`,
      title: "Rewrite this step and run it", description: "Rewrite this step and run just it, leaving the rest for afterwards",
      onClick: async () => {
        const text = await promptDialog(
          `Rewrite step ${index + 1} and run just that step. Earlier steps are ` +
            "not repeated, and the rest of the skill is left to resume afterwards.",
          spec.timeline?.stepText?.(index) || "",
          { confirmLabel: "Run this step" }
        );
        if (!text || !text.trim()) return false;
        sendChatMessage(`${spec.skill}: step ${index + 1}`, {
          skill: spec.skill,
          skillInputs: spec.skillInputs || {},
          skillCleanSig: spec.cleanSig,
          skillOnlyStep: index,
          skillStepText: text.trim(),
          skipPlanMode: true,
        });
        return true;
      },
    });

    if (stopped && stoppedAtStep !== null && spec.skill) {
      bubble.appendChild(
        continueRunControls({
          also: editStepAction(stoppedAtStep),
          label: `ph:play Resume from step ${stoppedAtStep + 1}`,
          hint: "You stopped this. Earlier steps are not repeated.",
          onClick: () =>
            sendChatMessage(`${spec.skill}: from step ${stoppedAtStep + 1}`, {
              skill: spec.skill,
              skillInputs: spec.skillInputs || {},
              skillCleanSig: spec.cleanSig,
              skillFromStep: stoppedAtStep,
              skipPlanMode: true,
            }),
        })
      );
    } else if (stopped && (spec.skill || spec.hasTools || spec.cutWords)) {
      //: A stopped run with no step to name, a plain agent turn, or a skill
      //: stopped before its first step finished. It still did work worth not
      //: repeating, so the offer is the same one the round limit gets.
      //: Words with nothing done are one answer that grows: the question that was asked goes again with them
      //: (`continue_from`). The notes were searched for the canned sentence's own words.
      const words = !spec.skill && !spec.hasTools;
      bubble.appendChild(
        continueRunControls({
          label: words ? "ph:arrow-right Continue" : "ph:play Resume",
          hint: words ? "Picks up from where it stopped." : "Picks up from what it had already done.",
          onClick: () =>
            words
              ? regenerateFromBubble(bubble, { continueFrom: bubble.answerText })
              : sendChatMessage(
                  "Continue from where you stopped. Don't redo what you have " +
                    "already done: carry on with what is left, and say when it is " +
                    "all finished.",
                  { useTools: true }
                ),
        })
      );
    } else if (!stopped && stoppedAtStep !== null && spec.skill && pausedForManual) {
      bubble.appendChild(pausedControls(spec, stoppedAtStep));
    } else if (!stopped && stoppedAtStep !== null && spec.skill) {
      bubble.appendChild(
        continueRunControls({
          also: editStepAction(stoppedAtStep),
          label: `ph:arrow-clockwise Resume from step ${stoppedAtStep + 1}`,
          hint: "Earlier steps are not repeated.",
          onClick: () =>
            sendChatMessage(`${spec.skill}: from step ${stoppedAtStep + 1}`, {
              skill: spec.skill,
              skillInputs: spec.skillInputs || {},
              skillCleanSig: spec.cleanSig,
              skillFromStep: stoppedAtStep,
              skipPlanMode: true,
            }),
        })
      );
    } else if (!stopped && ranOutOfRounds) {
      bubble.appendChild(
        continueRunControls({
          label: "ph:arrow-right Continue",
          hint: "Picks up from what it had already done.",
          onClick: () =>
            sendChatMessage(
              "Continue from where you stopped. Don't redo what you have " +
                "already done: carry on with what is left, and say when it is " +
                "all finished.",
              { useTools: true }
            ),
        })
      );
    } else if (!stopped && spec.skill) {
      //: **Run again** (L-chat-831): a finished skill run, over a different scope. The same dialog the first run used,
      //: filled with that run's values; a skill with no inputs has no scope to change and runs as it was.
      bubble.appendChild(
        continueRunControls({
          label: "ph:arrow-clockwise Run again",
          hint: "Pick a different scope or run it as before.",
          onClick: async () => {
            await ensureModule("skills");
            const skill = (typeof skillsCache !== "undefined" && skillsCache.find((item) => item.name === spec.skill)) || null;
            if (!skill) return toast(`“${spec.skill}” is no longer a skill.`, "info"), false;
            if (!(skill.inputs || []).length) return startSkill(skill, {}), true;
            return new Promise((resolve) => askSkillInputs(skill, (values) => resolve(startSkill(skill, values) || true), spec.skillInputs || {}, () => resolve(false)));
          },
        })
      );
    }
  }

  function addBubble(role, text, attachments = null) {
    clearChatEmptyState();
    lazyScript("/js/chat-time.js"); // each message's time; the file stamps bubbles as they appear
    const bubble = document.createElement("div");
    bubble.className = `msg ${role}`;
    //: The words as sent, so ArrowUp in an empty composer can reopen the last
    //: question for editing without reading them back out of the rendered DOM.
    if (role === "user" && typeof text === "string") bubble.dataset.sent = text;
    //: The saved turn this question will be (E49): chat-edit.js cuts from it.
    bubble.attachments = attachments; // read by `questionForBubble.carried`
    if (role === "user") bubble.dataset.turn = String(chatConv.turns.length);

    const label = document.createElement("div");
    label.className = "msg-role";
    // **The user's turn is named for a screen reader only.** The owner once
    // asked for a user avatar in the label row, then later had the row hidden
    // (a component file (08-consistency.css until UI plan 13b): on your own side of your own conversation "You"
    // said nothing the alignment did not), so the label is read, not seen.
    if (role === "user") {
      const name = document.createElement("span");
      name.textContent = "You";
      label.append(name);
    } else {
      label.textContent = assistantLabel();
    }
    const body = document.createElement("div");
    body.className = "msg-body";
    //: **A long question is drawn clipped** (warm12-1101): a 20,000-character question reached its
    //: first token about 450 ms after a short one, all of it the browser laying out the whole text in
    //: this bubble. Past `BUBBLE_CLIP` characters the first part shows, cut at a space, with the
    //: notes' "Show more"; what reads the question back reads `dataset.sent`, never this body.
    const BUBBLE_CLIP = 2000;
    const long = role === "user" && typeof text === "string" && text.length > BUBBLE_CLIP * 1.2;
    //: Cut at the last space or line break before the limit; with none near it, never inside a surrogate pair.
    const space = long ? Math.max(text.lastIndexOf(" ", BUBBLE_CLIP), text.lastIndexOf("\n", BUBBLE_CLIP)) : -1;
    const hard = long && /[\ud800-\udbff]/.test(text[BUBBLE_CLIP - 1]) ? BUBBLE_CLIP - 1 : BUBBLE_CLIP;
    const clipped = long ? `${text.slice(0, space > BUBBLE_CLIP * 0.8 ? space : hard).trimEnd()}\u2026` : text;
    body.textContent = long ? clipped : text;
    if (role === "user") drawMentions(body);
    bubble.append(label, body);
    //: **A question past ten lines folds** (the owner, 2026-11-02, "auto collapse with the see more/see less
    //: at about like 10 lines", as Perplexity does): the body is the notes' clamp (`entry-clamped`, ten lines
    //: for a question in chat.css), faded at its foot, with the notes' "Show more" under it. Whether it
    //: overflows is read once, the frame after the bubble is in the page; a long text is also cut, above.
    if (role === "user" && typeof text === "string") {
      body.classList.add("entry-clamped");
      requestAnimationFrame(() => {
        const fits = !long && body.scrollHeight <= body.clientHeight + 1; // read now, write after the frame (L-general-2208)
        setTimeout(() => fold(fits));
      });
      const fold = (fits) => {
        if (fits) return body.classList.remove("entry-clamped");
        body.classList.add("is-folded");
        const more = document.createElement("button");
        more.type = "button";
        more.className = "entry-more";
        more.textContent = "Show more";
        more.setAttribute("aria-expanded", "false");
        more.addEventListener("click", () => {
          const open = more.getAttribute("aria-expanded") !== "true";
          if (long) body.textContent = open ? text : clipped;
          body.classList.toggle("entry-clamped", !open);
          body.classList.toggle("is-folded", !open);
          more.textContent = open ? "Show less" : "Show more";
          more.setAttribute("aria-expanded", String(open));
        });
        body.after(more);
      };
    }
    //: **The person's own mark** (INBOX 409: "auto generate other icons in
    //: other places like potentially the user chat bubbles"). Generated from
    //: the profile name the way a persona's is, so it is theirs and the same
    //: every time; "You" when no name is set. It sits on the bubble's top
    //: right corner, positioned rather than in the flow, so the bubble's size,
    //: padding and text are exactly what they were (chatmarks.js measures
    //: that): the label row that used to hold an avatar is hidden on purpose.
    if (role === "user") bubble.appendChild(userMarkEl());
    //: **Above the bubble, on its side** (INBOX 1460, the hub's decision: the
    //: way chat apps show what was attached). The strip is the bubble's
    //: previous sibling, not a child, because the bubble's fill is the bubble;
    //: `dropChatBubble` removes it when the bubble goes.
    const strip = chatAttachmentStrip(attachments);

    if (role === "user") {
      bubble.appendChild(
        chatMessageActions([
          { label: "ph:copy", title: "Copy", onClick: (e) => copyToClipboard(text, e.currentTarget) },
          { label: "ph:pencil-simple", title: "Edit this question", onClick: () => lazyScript("/js/chat-edit.js").then(() => editAndResend(bubble, text)) },
          { label: "ph:trash", title: "Delete this message", onClick: () => removeChatBubble(bubble) },
        ])
      );
    }
    if (strip) {
      $("chat-messages").appendChild(strip);
      bubble.cards = strip;
    }
    $("chat-messages").appendChild(bubble);
    chatScrollToEnd();
    return bubble;
  }

  //: Builds a reply's actions and puts them in its head row, at its end, in its
  //: flow (CHAT_PLAN B2: "actions in the head"): hung under the bubble or
  //: floated over its corner, a row lay over text (B2's review); a question's
  //: row stays under its bubble.
  //: L165: every version of an answer is kept; the pager (answer-versions.js) shows past one.
  assistantMessageActions.versionsOf = function (bubble) {
    if (bubble?.versions?.length) return bubble.versions;
    if (!bubble || bubble.answerText === undefined) return [];
    return [{ text: bubble.answerText, sources: bubble.answerSources || [], made_at: bubble.dataset.madeAt || new Date().toISOString() }];
  };

  assistantMessageActions.pager = function (bubble, versions) {
    bubble.versions = versions;
    bubble.querySelector(".answer-version-pager")?.remove();
    if (!(versions.length > 1)) return;
    const pager = document.createElement("div");
    pager.className = "answer-version-pager row";
    pager.setAttribute("role", "group");
    pager.setAttribute("aria-label", "Versions of this answer");
    const label = document.createElement("span");
    label.className = "muted";
    label.setAttribute("aria-live", "polite");
    let at = versions.length - 1;
    const show = (to) => {
      at = Math.max(0, Math.min(versions.length - 1, to));
      const version = versions[at];
      const el = [...bubble.querySelectorAll(".bubble-answer")].pop();
      if (el) {
        el.replaceChildren();
        renderMarkdown(el, answerLead(version.text));
      }
      bubble.answerText = version.text;
      const old = bubble.querySelector(".chat-sources");
      const panel = chatSourcesPanel({ meta: { raw_results: version.sources || [] }, sources: chatSourcesFrom({ meta: { raw_results: version.sources || [] } }) });
      if (old) (panel ? old.replaceWith(panel) : old.remove());
      else if (panel) bubble.querySelector(".msg-body, .agent-steps")?.after(panel);
      label.textContent = `${at + 1} of ${versions.length}`;
      previous.disabled = at === 0;
      next.disabled = at === versions.length - 1;
    };
    const previous = smallButton("ph:caret-left", "Earlier version", () => show(at - 1));
    const next = smallButton("ph:caret-right", "Later version", () => show(at + 1));
    pager.append(previous, label, next);
    bubble.appendChild(pager);
    show(at);
  };

  //: **Not right on an answer** (audit 1028 E59): one correction per note it cited, against
  //: the question; the next question like it reads those notes last (and leaves them out
  //: after a second mark), composed and model answers alike, since the search is shared.
  //: The undo is the corrections' own Delete; the redo marks again.
  async function markAnswerNotRight(bubble, question) {
    const ids = [...new Set([...bubble.querySelectorAll(".answer-source[data-note-id], .chat-source-card[data-note-id]")].map((card) => Number(card.dataset.noteId)).filter(Number.isInteger))].slice(0, 12);
    if (!ids.length) return;
    const post = () => apiJson("/learned/answer-verdict", { method: "POST", body: JSON.stringify({ question, entry_ids: ids }) });
    try {
      let made = await post();
      bubble.dataset.notRight = "1";
      //: Said once (L225): what is kept, where, and how to clear it.
      const first = !prefs.has("notRightNoted");
      prefs.set("notRightNoted", "1");
      offerUndo(
        "Marked an answer not right",
        first ? "Stored only on this device. Clear it in Settings, What it knows about you." : "Marked not right. Those notes come last for a question like this.",
        async () => {
          await Promise.all(made.ids.map((id) => api(`/learned/corrections/${id}`, { method: "DELETE" })));
          delete bubble.dataset.notRight;
        },
        async () => {
          made = await post();
          bubble.dataset.notRight = "1";
        }
      );
    } catch (error) {
      toast(error.message, true);
    }
  }

  //: The "Regenerate as…" submenu: one row per persona the picker offers. With no
  //: model the composer answers in the persona's voice too, so it works there as well;
  //: a running turn is refused by `regenerateFrom`.
  function regenerateAsItems(bubble) {
    const names = [...($("persona-select")?.options || [])].map((option) => option.value).filter(Boolean);
    if (names.length < 2) return null;
    return {
      label: "ph:users-three",
      title: "Regenerate as…",
      items: names.map((name) => ({
        label: `ph:user ${name}`,
        title: `Answer this question again as ${name}`,
        run: () => regenerateFromBubble(bubble, { persona: name }),
      })),
    };
  }

  //: Regenerate with (L165): this answer only, on the same model, another, or none.
  function regenerateWithItems(bubble) {
    const run = (oneModel) => () => regenerateFromBubble(bubble, { oneModel });
    //: What the Chat tab is on, its own model or the composer included, read at the press: the choice can move after the row is built.
    const now = () => featureModelRow("chat");
    const others = featureModelNames.filter((name) => ![name, name.replace(/:latest$/, "")].includes(now()?.model));
    return {
      label: "ph:cpu",
      title: "Regenerate with…",
      items: [
        {
          label: "ph:arrow-clockwise Same model",
          title: "Answer again with the same model",
          run: () => run(now()?.override_kind === "composer" ? "composer" : now()?.model || "")(),
        },
        ...others.map((name) => ({ label: `ph:cpu ${name}`, title: `Answer this once with ${name}`, run: run(name) })),
        { label: "ph:notebook {name:withoutModel}", title: "Answer from your notes alone, no model", run: run("composer") },
      ],
    };
  }

  function assistantMessageActions({ bubble, text, question, onEdit, message }) {
    const off = aiIsOff();
    //: What the row's buttons act on is read at the press: an edit or another version changes the words after it is built.
    bubble.answerText = text;
    const fullText = () => bubble.answerText;
    const row = chatMessageActions([
      {
        label: "ph:copy",
        title: "Copy message",
        onClick: async (e) => {
          const button = e.currentTarget;
          await ensureModule("gestureKit"); // chatTurnTranscript lives there, off the boot scripts
          copyToClipboard(chatTurnTranscript(bubble, fullText()), button);
        },
      },
      {
        label: "ph:arrow-clockwise",
        title: "Regenerate from here",
        onClick: () => regenerateFromBubble(bubble),
      },
      off ? null : {
        label: "ph:scissors",
        title: "Rewrite this shorter",
        onClick: () =>
          rewriteAnswerWith(
            "Rewrite your last answer to be shorter, keep every fact, cut the padding.",
            "Make that shorter.",
            bubble
          ),
      },
      off ? null : {
        label: "ph:student",
        title: "Explain it more simply",
        onClick: () =>
          rewriteAnswerWith(
            "Explain your last answer again in plain language, short sentences, no jargon.",
            "Explain that more simply.",
            bubble
          ),
      },
      {
        label: "ph:git-branch",
        title: "Fork the conversation from here",
        onClick: () => forkFromBubble(bubble),
      },
      //: **Regenerate in another persona** (audit 1028 E60): once, for this answer; the picker stays where it was.
      regenerateAsItems(bubble),
      regenerateWithItems(bubble),
      {
        label: "ph:speaker-high",
        title: "Read aloud",
        speak: true,
        //: Turns to Stop reading while it speaks, icon button and ⋯ menu item alike (`data-speak`, chatMessageActions).
        onClick: () => {
          const said = speakText(fullText());
          const paint = (on) => {
            for (const row of document.querySelectorAll("[data-speak]")) {
              row.title = on ? "Stop reading" : "Read aloud";
              setLabel(row, `ph:${on ? "stop" : "speaker-high"}${row.classList.contains("menu-item") ? ` ${row.title}` : ""}`);
              row.setAttribute("aria-label", row.title);
            }
          };
          if (said) said.onstart = () => paint(true);
          if (said) said.onend = said.onerror = () => paint(false);
        },
      },
      {
        label: "ph:note",
        title: "Save this answer as a draft note",
        onClick: () => saveChatAnswerAsNote(question, fullText()),
      },
      { label: "ph:file-doc", title: "Download this answer as Word", onClick: () => ensureModule("skills").then(() => downloadBlob.asWord(question ? noteNamePlain(question, 60) : "Answer", fullText())) },
      { label: "ph:printer", title: "Print this answer, or save it as a PDF", onClick: () => ensureModule("skills").then(() => downloadBlob.printText(question ? noteNamePlain(question, 60) : "Answer", fullText())) },
      //: Under a sentence there is no outline to draw (the server says 422).
      String(text || "").trim().split(/\s+/).length < 4 ? null : { label: "ph:tree-structure", title: "Mind map this", onClick: () => chatKeep("map", fullText()) },
      { label: "ph:alarm", title: "Set a reminder from this answer", onClick: () => reminderFromChatAnswer(fullText()) },
      //: **This answer is wrong, on the whole answer** (audit 1028 E59; not worded "Not right", that pair is status.js's): only where it cites a note, and never in a private chat (nothing is learned there).
      !chatConv?.private && question && bubble.querySelector(".answer-source[data-note-id], .chat-source-card[data-note-id]")
        ? { label: "ph:thumbs-down", title: "This answer is wrong", onClick: () => markAnswerNotRight(bubble, question) }
        : null,
      ...(onEdit ? [{ label: "ph:pencil-simple", title: "Edit this answer", onClick: onEdit }] : []),
      {
        label: "ph:trash",
        title: "Delete this message",
        danger: true,
        onClick: () => deleteChatTurn(bubble),
      },
    ]);
    //: A reopened turn (L165): its sources and, past one version, the pager.
    if (message) {
      bubble.answerSources = message.raw_results || [];
      if (message.versions?.length > 1) assistantMessageActions.pager(bubble, message.versions);
    }
    return (bubble.querySelector(":scope > .msg-role") || bubble).appendChild(row);
  }

  function renderRecordsDetails(holder, meta) {
    if (!meta.raw_results.length) return;
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.className = "muted";
    const label = SEARCH_MODE_LABELS[meta.search_mode] || meta.search_mode;
    //: "records": documents, recordings and other items are listed too, not only notes.
    summary.textContent = `${meta.raw_results.length} matching record${
      meta.raw_results.length === 1 ? "" : "s"
    } (${label}): click one to open it`;
    // The tune-sensitivity shortcut used to live here too, repeated on every
    // single message's own disclosure. Reported directly: it belongs as one
    // persistent control (`#chat-tune-search`, wired near the Chat dock's
    // other "how it answers" settings) instead of message metadata.
    details.appendChild(summary);
    const list = document.createElement("ul");
    //: The Ask tab's Matching records card (`replyRecordCards`), one card for
    //: both tabs; `.records-cards` lets its CSS reach this list too.
    list.className = "entry-list records-cards";
    // Same provenance badges as the Ask tab (matchReasonBadge / renderRawResults
    // above): the backend's "meta" SSE event already carries match_info and
    // connected_ids for a chat turn, same shape as an Ask turn's; this just
    // hadn't been wired up here, so a chat search result showed no reason at
    // all while the identical Ask result did.
    const connected = new Set(meta.connected_ids || []);
    const matchInfo = meta.match_info || {};
    const scored = everyRowScored(meta.raw_results, matchInfo, connected);
    for (const entry of meta.raw_results) {
      const row = clickableResult(entry);
      const badge = window.AnswerKit.isItemRow(entry) ? null : matchReasonBadge(matchInfo[entry.id], scored);
      if (badge) {
        if (connected.has(entry.id)) row.classList.add("result-connected");
        if (matchInfo[entry.id]?.type === "connected_2hop") row.classList.add("result-connected-2hop");
        placeResultBadge(row, badge);
      }
      list.appendChild(row);
    }
    details.appendChild(list);
    holder.appendChild(details);
    matchReasonBadge.hold(list);
    ensureModule("replyKit").then(() => replyRecordCards(list, meta.raw_results, matchInfo, scored)).then(() => matchReasonBadge.hold(list)).catch(() => {});
  }

  // Delete one Q&A exchange: its assistant bubble AND the user bubble just
  // above it, from the screen, memory, and the saved conversation.
  const letHeldGo = (bubble) => bubble.held?.drop();
  async function deleteChatTurn(assistantBubble) {
    if (chatQueue.busy()) return toast("Wait for the current answer to finish."); // don't edit a chat mid-stream
    //: A failed exchange is on screen and in no saved turn: it is not counted, and only the screen drops it.
    const unsaved = Boolean(assistantBubble.dataset.unsaved);
    const bubbles = [...$("chat-messages").querySelectorAll(".msg.assistant:not([data-unsaved])")];
    const index = bubbles.indexOf(assistantBubble);
    if (index === -1 && !unsaved) return;
    if (!(await confirmDialog("Delete this message?"))) return;
    letHeldGo(assistantBubble); // one still waiting for the app is never sent

    let result = null;
    if (chatConv.id !== null && !unsaved) {
      try {
        const id = chatConv.id;
        result = await apiJson(`/conversations/${id}/turns/${index}`, {
          method: "DELETE",
          body: JSON.stringify({ question: chatConv.turns[index]?.question }),
        });
        chatWriteRecord("chatTurnUndo", id, result.turn ?? index, result);
        if (result.conversation_deleted) {
          newChatConversation();
          loadConversationList();
          return restoreFocusTo($("chat-input"));
        }
        if (result.turn !== index) return openConversation(id); // another window changed it: what is on screen is behind
      } catch (error) {
        if (error.status === 409) {
          toast(error.message, true);
          return openConversation(chatConv.id);
        }
        toast(voiceLine("failed", "delete that message"), true, { action: ["Try again", () => deleteChatTurn(assistantBubble)] });
        return;
      }
    }
    // The user bubble is the one immediately before this assistant bubble.
    const userBubble = assistantBubble.previousElementSibling;
    //: Later questions move up one saved turn (E49).
    for (let node = assistantBubble; !unsaved && (node = node.nextElementSibling); ) {
      if (node.dataset.turn) node.dataset.turn -= 1;
      if (node.turnIndex) node.turnIndex -= 1;
    }
    if (userBubble?.classList.contains("user")) dropChatBubble(userBubble);
    assistantBubble.remove();
    if (!unsaved) chatConv.turns.splice(index, 1);
    //: The chat counts the turns that are left, said at once (L-chat-19, the owner: "the token
    //: usage I was at for that chat has lowered??"); the undo toast says the change.
    if (result && Number.isFinite(result.tokens)) renderChatUsage(result.tokens);
    else renderChatTurnCount();
    //: The meter read the last turn's prompt: with that turn gone it describes nothing left.
    if (!unsaved && index === bubbles.length - 1) renderChatContextMeter(null);
    // The turn below is the end of the thread now, so its saved chips come back.
    refreshFollowupVisibility();
    if (!$("chat-messages").querySelector(".msg")) renderChatEmptyState();
    loadConversationList();
    restoreFocusTo($("chat-input")); //: the opener went with the message (AI14)
  }

  // The offer to carry on, shown under a turn that stopped before it was done.
  //
  // Reported twice in the same breath: *"the agent struggles with long tasks
  // like skills then cuts out half way through and has to restart, or it hits a
  // limit for tool calls."* Both ended in a paragraph telling the user to ask it
  // to continue: so continuing meant typing the request out again from memory,
  // and resuming a six-step skill meant re-running the three steps that had
  // already changed the notebook. This is one button for each case.
  //: `also` is a second, quieter action on the same row (Phase D's "edit a
  //: step's text and re-run just that step"). A row rather than a menu because
  //: there are two of them and both are the answer to the same question, "this
  //: run stopped, now what": one carries on, the other changes the step that
  //: stopped it and tries that alone.
  function continueRunControls({ label, hint, onClick, also = null }) {
    const row = document.createElement("div");
    row.className = "run-continue";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small"; // Send is the one filled button on the page
    // continueRunControls is called with "ph:arrow-clockwise Resume from step N".
    setLabel(button, label);
    button.addEventListener("click", () => {
      // One press only: a second would start a duplicate run over the same
      // notes, and every step of it writes.
      button.disabled = true;
      //: A press that came to nothing (a cancelled dialog) answers `false` and leaves the offer standing.
      Promise.resolve(onClick()).then((ran) => {
        if (ran === false) button.disabled = false;
      });
    });
    row.appendChild(button);
    if (also) {
      const second = document.createElement("button");
      second.type = "button";
      second.className = "ghost small";
      setLabel(second, also.label);
      second.title = also.title || "";
      if (also.description) second.setAttribute("aria-description", also.description);
      second.addEventListener("click", () => {
        second.disabled = true;
        //: Re-enabled when the dialog is dismissed without a rewrite, because
        //: nothing ran and the offer is still good. The primary above cannot do
        //: this: pressing it starts a run there and then.
        Promise.resolve(also.onClick()).then((ran) => {
          if (!ran) second.disabled = false;
        });
      });
      row.appendChild(second);
    }
    if (hint) {
      const why = document.createElement("span");
      why.className = "muted";
      why.textContent = hint;
      row.appendChild(why);
    }
    return row;
  }

  //: **Fork from this point in the conversation.** The server already copies a
  //: conversation up to a turn (`POST /conversations/{id}/fork`, `up_to`), this
  //: is the door to it from the message you are actually looking at, which is
  //: where "try a different direction from here" is decided.
  async function forkFromBubble(bubble) {
    if (!chatConv || chatConv.id === null) {
      return toast("Nothing to fork yet, ask something first.");
    }
    //: Which turn this is: count the assistant bubbles before it. `up_to` is a
    //: turn index on the server (0-based, inclusive), and a turn is one question
    //: and its answer: the first answer is turn 0 (audit 2026-12-06: `index + 1` forked
    //: one turn too many and 422d on the last answer).
    const bubbles = [...$("chat-messages").querySelectorAll(".msg.assistant:not([data-unsaved])")];
    const index = bubbles.indexOf(bubble);
    if (index === -1) return toast("This answer is not saved, so there is nothing to fork.");
    try {
      const fork = await apiJson(`/conversations/${chatConv.id}/fork`, {
        method: "POST",
        body: JSON.stringify({ up_to: index }),
      });
      await loadConversationList();
      chatWriteRecord("chatForkUndo", fork);
      toastAction(`Forked at this message → “${fork.title}”.`, "Open it", () =>
        openConversation(fork.id), { go: { open: "conversation", id: fork.id } }
      );
    } catch (error) {
      toast(error.message || voiceLine("failed", "fork from here"), true);
    }
  }

  // Manual (step-through) mode's pause card: a text box to add what the agent
  // missed or answer a question it raised, and a Continue button, the answer
  // to "a manual mode" asked for directly, once the most-requested item on
  // the roadmap. `onContinue(note)` gets whatever was typed,
  // or an empty string if nothing was.
  function manualPauseControls({ onContinue }) {
    const row = document.createElement("div");
    row.className = "run-continue run-continue-manual";
    const note = Object.assign(document.createElement("textarea"), { rows: 1, className: "sentence" });
    note.dataset.lines = "";
    note.placeholder = "Add anything before the next step (optional)";
    note.maxLength = 500;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "small";
    setLabel(button, "ph:play Continue");
    button.addEventListener("click", () => {
      button.disabled = true;
      note.disabled = true;
      onContinue(note.value.trim());
    });
    note.addEventListener("keydown", (e) => {
      if (e.key === "Enter") button.click();
    });
    const why = document.createElement("span");
    why.className = "muted";
    why.textContent = "Paused: step by step mode.";
    row.append(why, note, button);
    return row;
  }

  //: A paused run: waiting on a question, or stopped between steps in step by step mode.
  function pausedControls(spec, step) {
    if (spec.waiting) return skillWaitControls(spec, step);
    return manualPauseControls({
      onContinue: (note) =>
        sendChatMessage(`${spec.skill}: from step ${step + 1}`, {
          skill: spec.skill,
          skillInputs: spec.skillInputs || {},
          skillCleanSig: spec.cleanSig,
          skillFromStep: step,
          skillManual: true,
          skillManualNote: note,
          skipPlanMode: true,
        }),
    });
  }

  //: A run that asked something (L-chat-10100): the next message answers it, by
  //: the composer or the question card, and the button carries on without one.
  function skillWaitControls(spec, step) {
    const row = document.createElement("div");
    row.className = "run-continue run-continue-waiting";
    row.skillWait = { skill: spec.skill, skillInputs: spec.skillInputs || {}, skillCleanSig: spec.cleanSig, skillFromStep: step };
    const why = document.createElement("span");
    why.className = "muted";
    why.textContent = "Waiting for your answer. Reply below.";
    const skip = document.createElement("button");
    skip.type = "button";
    skip.className = "small ghost";
    setLabel(skip, "ph:skip-forward Carry on without answering");
    skip.addEventListener("click", () => {
      skip.disabled = true;
      sendChatMessage(`${spec.skill}: from step ${step + 1}`, { ...row.skillWait, skipPlanMode: true });
    });
    row.append(why, skip);
    return row;
  }

  //: Only the newest answer can be waiting: a question somebody has talked past is over.
  function withSkillAnswer(opts, typed) {
    if (opts.skill || typed.startsWith("/")) return opts;
    const bubbles = document.querySelectorAll("#chat-messages .msg.assistant");
    const wait = bubbles[bubbles.length - 1]?.querySelector(".run-continue-waiting")?.skillWait;
    return wait ? { ...opts, ...wait, skillManualNote: typed, skipPlanMode: true } : opts;
  }

  function markFollowup(userBubble, ref) {
    if (!userBubble || !ref) return;
    userBubble.dataset.followupOf = ref;
    userBubble.querySelector(":scope > .chat-trail")?.remove();
    const chain = followupChain(userBubble);
    if (!chain.length) return;
    const trail = followupTrail(chain.map((b) => b.dataset.sent), (i) => {
      const target = chain[i];
      if (!target.isConnected) return;
      openConversation.earlier.show(target); // drawn again, when it is one of a long chat's older turns
      flashRevealed(target); // lit as a search hit in the chat is
    });
    userBubble.querySelector(":scope > .msg-body")?.before(trail);
  }

  // Remove a message from the live transcript. A saved conversation stores
  // question/answer pairs, so deleting either half drops the whole exchange, 
  // otherwise the missing half would reappear on reopening the chat.
  // Deleting from a user bubble drops the same exchange as deleting from the
  // answer below it, so both buttons route through one implementation.
  function removeChatBubble(bubble) {
    const assistant = bubble.classList.contains("user")
      ? bubble.nextElementSibling
      : bubble;
    if (!assistant?.classList.contains("assistant")) return;
    return deleteChatTurn(assistant);
  }

  Object.assign(Kit, { commitStagedImages, appendRunResumeControls, assistantMessageActions, chatSendTurn, chatTurnPayload, mountChatTimer, offerFollowups, offerReminder, removeChatBubble, stopChatTimer });
  Object.assign(window, { addBubble, appendRunResumeControls, assistantMessageActions, chatSendTurn, markFollowup, renderRecordsDetails });
})();
