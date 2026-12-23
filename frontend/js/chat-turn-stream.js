// chat-turn.js, part 2: the stream stage of a chat turn (the request goes out and the answer streams in, one handler per event). Shares the ChatTurnKit object with chat-turn.js.
(() => {
  const Kit = window.ChatTurnKit;


  // The stream stage: the request goes out and the answer streams in (its handlers are one per event the server sends).
  //: A skill run's own settings, kept on its question so asking again runs the skill (L-chat-3243).
  Kit.skillRunOf = ({ skill, skillInputs, skillCleanSig, skillFromStep, skillOnlyStep, skillStepText }) =>
    skill ? { skill, skillInputs, skillCleanSig, skillFromStep, skillOnlyStep, skillStepText, skipPlanMode: true } : {};
  //: What was added to the words this time, else what was added last time, added again.
  Kit.withAppended = (question, base, opts, typed) => {
    if (question !== base) return { question, opts: { ...opts, appended: question.slice(base.length) } };
    if (!opts.appended) return { question, opts };
    return { question: question + opts.appended, opts: { ...opts, displayText: opts.displayText || typed } };
  };

  Object.assign(Kit.chatSendTurn.stage, {
    // The request goes out and the answer streams in, one handler per event the server sends.
    async stream(t) {
      const { opts, question, status, answeringAgent, sentAttachments, sentImages, sentDocuments, sentFiles, sentMediaFiles, sentBoards, sentPersona, pendingLine, controller, convRef, viewing, effectiveUseTools } = t;
      //: A silent model used to leave "Waking the model..." up forever (H8).
      t.slowLoad = setTimeout(() => {
        if (!t.heard && viewing()) status.textContent = "Waiting for the model… Stop, or ask again.";
      }, 8e3);
      await streamChat({
        progress: pendingLine,
        question,
        history: opts.continueFrom ? chatHistoryToSend().slice(0, -1) : chatHistoryToSend(), // the stopped turn is the one being asked
        attempt: opts.attempt,
        continueFrom: opts.continueFrom,
        persona: sentPersona,
        personaAsked: Boolean(opts.persona),
        oneModel: opts.oneModel,
        mode: $("response-mode-select").value || null,
        useTools: effectiveUseTools,
        isPrivate: convRef.private,
        noteIds: sentAttachments,
        imageMediaIds: sentImages,
        documentIds: sentDocuments,
        fileIds: sentFiles,
        mediaFileIds: sentMediaFiles,
        boardIds: sentBoards,
        guides: [...chatGuides.attached],
        skill: opts.skill,
        skillInputs: opts.skillInputs,
        skillFromStep: opts.skillFromStep,
        skillOnlyStep: opts.skillOnlyStep,
        skillStepText: opts.skillStepText,
        skillCleanSig: opts.skillCleanSig,
        // Read live rather than captured at launch: a run that started
        // straight-through and is now being Resumed can still be switched to
        // step-by-step, and vice versa.
        skillManual: opts.skillManual ?? Boolean($("skill-manual-toggle")?.checked),
        skillManualNote: opts.skillManualNote,
        plan: opts.plan,
        attachedNotesOnly: opts.attachedNotesOnly,
        pathSteps: opts.pathSteps,
        answeringAgent,
        signal: controller.signal,
        ...Kit.chatSendTurn.stage.onStreamStart(t),
        ...Kit.chatSendTurn.stage.onStreamTools(t),
        ...Kit.chatSendTurn.stage.onStreamExtras(t),
      });
      if (viewing()) status.textContent = "";
    },
    // Handlers for the opening events: meta, grounding, plan, steps, result.
    onStreamStart(t) {
      const { question, status, bubble, groundingHolder, timeline, toolEvents, clearPending, placeLiveCitations } = t;
      return {
        onMeta: (m) => {
          t.meta = m;
          //: No model runs: the answer is composed from the notes (INBOX 725).
          //: A web reply's second meta (`chat_web.NOT_NOTES`) wakes no model.
          if (!m?.web) status.textContent = m?.composed ? "Composing from your notes, no AI…" : "Waking the model…";
        },
        onRelated: (event) => {
          ensureModule("replyKit").then(() => renderRelatedElsewhere(groundingHolder, event.items)).catch(() => {});
        },
        onUnsupported: (event) => {
          t.toolsUnsupportedEvent = event;
        },
        onGroundingLive: (event) => {
          t.groundingSentences = event.sentences || [];
          t.liveSources = chatSourcesFrom({ meta: t.meta, toolEvents: [], touched: [], sentences: t.groundingSentences });
          placeLiveCitations();
        },
        onGrounding: (event) => {
          t.groundingSentences = event.sentences;
          t.composedNext = Array.isArray(event.next) ? event.next : [];
          t.groundingSupport = event.support || null;
          if (["note", "checklist", "reminder"].includes(t.groundingSupport?.offer?.kind)) t.keepCard({ type: "offer", offer: t.groundingSupport.offer }, t.groundingSupport.offer);
          renderAnswerGrounding(
            groundingHolder,
            event.sentences,
            t.meta?.raw_results || [],
            //: Every prose block of this turn, not the first: see
            //: `addInlineCitations`. A skill run has one per step.
            bubble.querySelectorAll(".bubble-answer"),
            //: The turn's own question, so opening a source here teaches the
            //: search the same thing it learns from the Ask tab.
            question,
            null,
            event.support || null,
            t.meta?.picture_alts || null
          );
          //: Each insight line the answer said carries Confirm and Not right
          //: (CHAT_PLAN decision 60), under the answer, one row each.
          for (const insight of event.insights || []) {
            if (insight.confirmed && insight.rule !== "drift") continue;
            const line = insightLine(insight, insight.in_answer ? (insight.rule === "drift" ? "Is that open plan right?" : "Is that pattern right?") : `Pattern: ${insight.short}.`, (row, verdict, result) => {
              row.textContent = verdict === "confirmed" ? `Confirmed: ${result.line}` : verdict === "done" ? "Marked done" : "Not right: it will not be shown again.";
            }, "muted");
            groundingHolder.appendChild(line);
            //: A digest answer hides this holder (its marks are inline), and the
            //: rows are not citations: show it for them.
            groundingHolder.classList.remove("hidden");
          }
        },
        onPlan: (event) => {
          clearPending();
          timeline.plan(event);
          //: A turn's own card: its tool rows are already in the panel's run.
          if (event.kind === "turn") return chatScrollToEnd();
          // …and the same run as one row in the activity panel. Both are drawn
          // from this one event, so they cannot disagree about how many steps
          // there are or what the run is called.
          t.activityRun = addAgentRun({
            kind: event.kind === "plan" ? "plan" : "skill",
            name: event.skill || "Run",
            icon: event.kind === "plan" ? "ph:compass" : "ph:lightning",
            steps: event.steps || [],
            stop: () => t.controller?.abort(),
          });
          openPanelForRun(t.activityRun);
          status.textContent =
            event.kind === "plan"
              ? `Working through ${(event.steps || []).length} steps…`
              : `Running “${event.skill}”…`;
          chatScrollToEnd();
        },
        onStep: (event) => {
          clearPending();
          timeline.step(event);
          if (event.kind !== "turn") agentRunStep(t.activityRun, event);
          if (event.state === "running") {
            status.textContent = `Step ${event.index + 1}: ${event.text}`;
          }
          chatScrollToEnd();
        },
        onResult: (event) => {
          clearPending();
          timeline.result(event);
          // Where the run stopped, if it did. A number here means the steps
          // after it never ran.
          t.stoppedAtStep = typeof event.stopped_at === "number" ? event.stopped_at : null;
          t.pausedForManual = Boolean(event.paused);
          t.cleanSig = event.clean_sig || null;
          // A skill that changed notes has just made the list on screen stale.
          if ((event.changes || []).length) loadEntries();
          chatScrollToEnd();
        },
      };
    },
    // Handlers for the limit, the thinking and answer text, and each tool call.
    onStreamTools(t) {
      const { question, status, bubble, recordsHolder, timeline, toolEvents, touchedItems, clearPending } = t;
      //: Written only when it changes: rewriting the same words a delta made a new text node each time, and the status
      //: sits inside `.chat-dock`, whose `:has()` rules then restyled the dock on every streamed frame (L-general-1561).
      const statusTo = (text) => status.textContent !== text && (status.textContent = text);
      return {
        onLimit: () => {
          // Out of rounds with tools still in flight. Only remembered here: the
          // offer to continue belongs beneath the answer that says it stopped,
          // and that answer has not been written yet.
          t.ranOutOfRounds = true;
        },
        onThinking: (delta) => {
          clearPending();
          timeline.thinking(delta);
          //: Reasoning is still waiting, as far as the reader is concerned:
          //: `streamChat` sets the "thinking" phase (dots) before this runs, so
          //: a turn that thinks *after* writing goes back to dots.
          statusTo("The model is thinking…");
          chatScrollToEnd();
        },
        onAnswer: (delta) => {
          clearPending();
          t.draft?.remove(); // the model's first words replace the composed draft (L-chat-59)
          t.draft = null;
          timeline.answer(delta);
          statusTo("The model is writing…");
          chatScrollToEnd();
        },
        onAnswerFinal: (event) => event.text && timeline.hasAnswer() && timeline.replaceAnswer(event.text), // the server's trimmed or one-line-lead text stands (L-chat-641)
        onTool: (event) => {
          clearPending();
          //: The server's own words, a failed call's too ("Could not open a private note"): its `error` is
          //: written for the model.
          const label = event.label;
          timeline.tool(toolChip(label, event.ok, event));
          pushAgentChangeUndo(event.change, event);
          //: The same call, filed in the panel under the step that made it. A
          //: second `toolChip` rather than the same node: one element cannot be
          //: in two places, and the panel's copy has to survive the chat being
          //: cleared or the conversation being closed.
          if (!t.activityRun) {
            // An agent turn with no plan is still a run, it is what the report
            // called "agent model activity", and its first tool call is the
            // moment it becomes one.
            t.activityRun = addAgentRun({
              kind: "agent",
              name: agentRunTitle(question),
              icon: "ph:strategy",
              stop: () => t.controller?.abort(),
            });
            openPanelForRun(t.activityRun);
          }
          agentRunTool(t.activityRun, toolChip(label, event.ok, event));
          toolEvents.push(event); // remember for persistence
          for (const item of event.touched || []) {
            touchedItems.set(`${item.kind}:${item.id}`, item);
          }
          if (event.proposal) {
            // Asked where it was suggested, not in a settings page nobody opens.
            showWaiting(recordsHolder, Kit.renderMemoryProposal, event.proposal);
          }
          if (event.ok) t.toolsActed = true;
          if (event.ok && event.client) chatOpenActTarget.client(event.client);
          if (event.wrote) bubble.dataset.wrote = "1";
          //: A page the model read, or the results of a search it ran, are one
          //: web fold under their step (INBOX 1300 C06, decision 66): the same
          //: fold and in-place reader a composed answer's results use, folded
          //: shut. The Sources panel still lists each page for the citations.
          if (event.ok && event.tool === "read_url") drawAnswerPanels(timeline.holder, [{ web: event.sources, read: true }]);
          if (event.ok && event.tool === "web_search") drawAnswerPanels(timeline.holder, [{ web: event.sources }]);
          //: A browser tool opened or moved the page: the web panel shows the same page the model reads.
          if (event.ok && /^https?:\/\//.test(event.panel_url || "") && event.tool !== "browser_read") ensureModule("webClip").then(() => { toggleWebPanel(true); openWebReader(event.panel_url); });
          statusTo("The model is making changes…");
          chatScrollToEnd();
        },
      };
    },
    // Handlers for web sources, charts, panels, the questions the AI asks, offers, tips and stats.
    onStreamExtras(t) {
      const { status, bubble, recordsHolder, timeline, toolEvents, clearPending, viewing } = t;
      return {
        //: The composer's answer, drawn as a muted draft while the model starts (L-chat-59, CHAT_PLAN handoff);
        //: `onAnswer` removes it at the first token, so a slow model shows something quoted at once.
        onPreview: (event) => {
          if (Array.isArray(event.next)) t.previewNext = event.next;
          if (t.draft || !event.text) return;
          clearPending();
          t.draft = document.createElement("div");
          t.draft.className = "muted answer-draft";
          renderMarkdown(t.draft, event.text);
          t.draftEvent = event;
          timeline.holder.appendChild(t.draft);
          chatScrollToEnd();
        },
        //: The web pages an answer from no model read (CHAT_PLAN decision 37).
        onWebSources: (event) => ensureModule("askCompose").then(() => renderWebSources(timeline.holder, event.sources)),
        //: A bar of counts from a no-model answer (CHAT_PLAN decision 59, step
        //: 2), drawn by the Ask box's chart recipe under the answer's line.
        //: Kept on the turn (`chart`), so a reopened chat draws it again (L-chat-380).
        onChart: (event) => { t.chart = event.chart; ensureModule("askHistory").then(() => { drawAskChart.inChat(timeline.holder, event.chart); chatScrollToEnd(); }); },
        //: The notebook's cards or the calculator (INBOX 1300 C06), drawn by
        //: the one reply renderer every answer surface shares.
        onPanel: (event) => { replyOpenNow(event); if (event.panel === "timeline" || event.panel === "layout" || event.panel === "statistics" || event.panel === "items") (t.panels ||= []).push(event); drawAnswerPanels(timeline.holder, [event]).then(chatScrollToEnd); },
        onConfirm: (event) => {
          clearPending();
          //: Waiting cards are output (`showWaiting`); an act's is the answer's own.
          if ((event.type === "act" && !event.cancel && (!event.settle || event.done)) || event.type === "confirm") t.keepCard(event);
          showWaiting(event.type === "act" ? timeline.holder : recordsHolder, renderToolConfirm, event);
          if (event.done) bubble.dataset.wrote = "1"; // an act that ran at once wrote
          if (!event.cancel && !event.done && !event.settle) status.textContent = "Waiting for your confirmation…";
        },
        onAsk: (event) => {
          clearPending();
          showWaiting(recordsHolder, Kit.renderAgentQuestion, event);
          status.textContent = "Waiting for your answer…";
          chatAwaitingAgentAnswer = viewing() || chatAwaitingAgentAnswer; // only the chat on screen is typed into
          t.asked = true;
          t.askedQuestion = event.question;
        },
        onRunSkill: (event) => {
          // The model picked a saved skill for this job (§33). Its turn is over;
          // the run starts below, once this one has finished tidying up.
          clearPending();
          timeline.tool(toolChip(event.label, true));
          toolEvents.push({ label: event.label, ok: true });
          status.textContent = `Waiting for you to run “${event.skill}”…`;
          t.handoff = event;
          chatScrollToEnd();
        },
        onRunPlan: (event) => {
          // The model decided the job has several parts and planned it (§35K).
          // Same handover as a skill: the turn is over and the steps run one at
          // a time below, so nothing is left half-done.
          clearPending();
          timeline.tool(toolChip(event.label, true));
          toolEvents.push({ label: event.label, ok: true });
          status.textContent = "Working out the steps…";
          t.handoff = event;
          chatScrollToEnd();
        },
        onCompressReview: (event) => {
          // The model asked to compress the chat (§37I). Unlike run_skill/
          // run_plan this isn't a run to start, it opens the same review
          // panel the manual Compress button fills in, and the summary is
          // used only if the user presses Apply there. Not set on `handoff`:
          // that path always starts something; this one waits for a person.
          clearPending();
          const label = "ph:arrows-in Suggested compressing the earlier messages";
          timeline.tool(toolChip(label, true));
          toolEvents.push({ label, ok: true });
          if (viewing()) showCompressReview(event, event.turns); // it would be applied to the chat on screen
          status.textContent = "Waiting for you to review the summary…";
          chatScrollToEnd();
        },
        onOffer: (event) => { t.chatOffer = event.offer || null; },
        onFrame: (frame) => { t.turnFrame = frame || null; },
        onHeld: (held) => { t.held = Array.isArray(held) ? held : null; },
        onTip: (event) => { t.chatTip = event.text || ""; },
        onWhy: (event) => { t.whyLines = event.lines; },
        onWaiting: (event) => { if (!t.heard && viewing()) status.textContent = `Still waiting for the model, ${event.seconds} s. Stop, or ask again.`; },
        onStats: (event) => {
          // A round finished. Asked for directly: *"a new chat should be saved
          // after agent turns as well, not after the whole response is
          // complete."* Correct, and the reason is that an agent turn is minutes
          // of work on a local model, closing the window, a stall, or the
          // server going away halfway through used to lose **the entire
          // conversation**, because nothing was written until the last round
          // returned. A checkpoint per round means the worst case is losing the
          // round in progress rather than the thread.
          //
          // Fire-and-forget, and silent: a checkpoint that interrupts the answer
          // to complain about the network would be worse than the data loss it
          // is preventing. The turn's real save still happens at the end and
          // overwrites this with the finished version.
          if (event.round) Kit.chatSendTurn.stage.checkpointTurn(t);
          //: The header's context meter, updated live rather than at the end of
          //: the turn: on a long agent run the window fills round by round, and
          //: the number is only useful while there is still a decision to make
          //: about it.
          if (t.viewing()) renderChatContextMeter(event);
          // An agent turn reports once per round, so these accumulate: output
          // tokens and generation time add up, while the prompt size is the
          // largest context the model was given rather than the sum.
          if (!t.stats) {
            t.stats = { ...event };
            return;
          }
          t.stats.model = event.model || t.stats.model;
          t.stats.prompt_tokens = Math.max(t.stats.prompt_tokens || 0, event.prompt_tokens || 0);
          t.stats.output_tokens = (t.stats.output_tokens || 0) + (event.output_tokens || 0);
          t.stats.eval_ms = (t.stats.eval_ms || 0) + (event.eval_ms || 0);
          // The agent tags each round; the highest is how many it took.
          t.stats.round = Math.max(t.stats.round || 0, event.round || 0);
          // The window doesn't change between rounds, but the peak prompt does, 
          // and the peak is the one worth reporting, because it is the round
          // that came closest to overflowing.
          t.stats.context_tokens = event.context_tokens || t.stats.context_tokens;
          // One estimated round makes the whole total an estimate. Reporting a
          // mixed figure as measured would be the dishonest way round.
          if (event.usage_source === "estimated") t.stats.usage_source = "estimated";
        },
      };
    },
  });

  //: **A long answer is read from its start** (audit b1, 2026-12-22: it finished four screens down on a
  //: phone). The chat follows the end only until the question reaches the top, then holds. The question is
  //: kept past the stream (the foot lands after it); a redrawn thread has another one, so it opens at its end.
  keepAtBottom.holdTop = function (pane) {
    if (pane.id !== "chat-messages") return Infinity;
    let asked = pane.lastElementChild;
    while (asked && !asked.classList.contains("user")) asked = asked.previousElementSibling;
    if (chatStreaming) pane.heldQuestion = asked;
    if (!asked || asked !== pane.heldQuestion || asked === pane.liftedQuestion) return Infinity;
    const at = (node) => node.getBoundingClientRect().top - pane.getBoundingClientRect().top + pane.scrollTop;
    //: What was attached sits above the question (`cards`), so the view starts there. A question taller than the
    //: view shows its end, with the answer under it.
    const reply = asked.nextElementSibling;
    return Math.max(at(asked.cards || asked) - 8, reply ? at(reply) - pane.clientHeight * 0.4 : 0);
  };

  //: The reader asked for the end (the pill, or scrolled there): follow it for the rest of this answer.
  keepAtBottom.lift = function (pane, at) {
    if (!(at <= keepAtBottom.holdTop(pane) + SCROLL_STICK_SLACK)) pane.liftedQuestion = pane.heldQuestion; // no `at`: the pill
  };
})();
