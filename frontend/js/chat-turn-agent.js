// chat-turn.js, part 4: the agent run's timeline, its budget line, the questions it asks and the memories it proposes. Shares the ChatTurnKit object with chat-turn.js.
(() => {
  const Kit = window.ChatTurnKit;


  //: **What the run spent against its budget** (L55): the result event's `budget`, one muted line under the
  //: changes: "Used 2 of 12 steps, 3,100 of 20,000 tokens, 8 of 90 s." A cap of 0 is no cap and is left out.
  function budgetRow(budget) {
    const caps = budget?.caps || {};
    const part = (used, cap, unit) => (cap > 0 ? `${used.toLocaleString("en")} of ${cap.toLocaleString("en")} ${unit}` : null);
    const parts = [part(budget?.steps ?? 0, caps.steps, "steps"), part(budget?.tokens ?? 0, caps.tokens, "tokens"), part(budget?.seconds ?? 0, caps.seconds, "seconds")].filter(Boolean);
    if (!parts.length) return null;
    const row = document.createElement("div");
    row.className = "skill-budget muted";
    row.textContent = `Used ${parts.join(", ")}.`;
    return row;
  }

  // The "What changed" card of a finished skill run, or null when it changed and checked nothing.
  function skillResultBox(event, options) {
    const changes = event.changes || [];
    //: **The verification is shown even when nothing changed**, which is
    //: most of the time: half the shipped skills are reports, and "this run
    //: changed nothing" is exactly the claim their verify block checks
    //: (Brief 13). A read-only run used to render nothing at all here, so
    //: the only evidence it had done its job was its own prose.
    const check = event.verification || null;
    if (!changes.length && !check) return null;
    const box = document.createElement("div");
    box.className = "skill-result";
    box.dataset.changes = JSON.stringify(changes);
    if (check) box.dataset.verification = JSON.stringify(check);
    const span = event.undo_span || null;
    if (span) box.dataset.undoSpan = JSON.stringify(span);
    if (changes.length) {
      const title = document.createElement("div");
      title.className = "skill-result-title";
      title.textContent = `What changed (${changes.length})`;
      //: **The run's own Undo** (AGENT_SKILLS_REFORM): everything the run
      //: wrote, as one plan to confirm (`undoSkillRun`, note-history.js).
      //: One change has its row's own Undo, so it is offered from two.
      if (span && changes.length > 1) {
        //: The run's Undo puts everything back at once, so the per-write
        //: entries on the app's stack and the rows' own Undo buttons come
        //: off too: left, a later Ctrl+Z (or a row's Undo) would run an
        //: inverse that is already applied (Brief 101b).
        const settleRun = () => {
          for (const change of changes) {
            const action = change.undo ? agentUndoActions.get(JSON.stringify(change.undo)) : null;
            if (action && undoStack.includes(action)) settleUndoFromToast(action);
          }
          for (const row of box.querySelectorAll(".skill-change")) {
            row.classList.add("skill-change-undone");
            row.querySelectorAll("[data-change-undo]").forEach((button) => button.remove());
          }
        };
        const all = smallButton("ph:arrow-counter-clockwise Undo the run", "Put back every note this run changed", () => undoSkillRun(span, all, settleRun));
        title.append(" ", all);
      }
      box.appendChild(title);
      for (const change of changes) box.appendChild(changeRow(change, options));
  }
  if (check) box.appendChild(verificationRow(check));
  const spent = budgetRow(event.budget);
  if (spent) box.appendChild(spent);
  return box;
  }

  //: The one line that stands for a run's steps, and its counting words.
  function stepGroup() {
    const el = document.createElement("details");
    el.className = "agent-step agent-step-group";
    el.open = true;
    const summary = document.createElement("summary");
    summary.className = "fold-summary";
    const body = document.createElement("div");
    body.className = "agent-step-group-body";
    el.append(summary, body);
    return { el, summary, body, count: 0, failed: 0, done: false };
  }

  function groupSummary(entry) {
    const steps = `${entry.count} ${entry.count === 1 ? "step" : "steps"}`;
    setLabel(
      entry.summary,
      entry.stopped
        ? `ph:warning Stopped after ${steps}: ${entry.stopped}`
        : entry.done
          ? entry.failed === entry.count
            ? `ph:x-circle ${steps} failed`
            : entry.failed
              ? `ph:warning Finished ${steps}, ${entry.failed} failed`
              : `ph:check-circle Finished ${steps}`
          : `ph:spin Working: ${steps}`,
    );
  }

  //: One round of an ordinary turn: kept for saving, and said by the group's line when the turn ended on it (a
  //: `reason`). A round whose calls all failed has none: the turn went on, and `entry.failed` counts them.
  function markTurn(entry, index, state, reason, text) {
    if (text) entry.plan.steps[index] = text;
    entry.plan.states[index] = { state, reason };
    if (state !== "failed" || !reason || !entry.group) return;
    entry.group.stopped = reason;
    groupSummary(entry.group);
  }

  // --- the agent's run, as an ordered timeline --------------------------------------
  // A turn used to render into three fixed slots, thinking, then every tool chip,
  // then the answer: regardless of when those things actually happened. For a
  // multi-step agent run that destroys the one thing worth seeing: the order. A
  // model that thought, searched, thought again and then answered looked
  // identical to one that answered immediately.
  //
  // So steps are appended as the events arrive. Consecutive deltas of the same
  // kind extend the current step; a different kind starts a new one, which is
  // what produces the thinking → tool → tool → answer chain the user follows.
  //: `options.afterAnswerPaint` runs after every live paint of a prose step: a
  //: paint rebuilds the step from raw markdown, so the citation numbers placed
  //: while the answer streams (`grounding_live`, INBOX 320) have to be written
  //: again each time, as the Ask tab's own renderer does.
  function agentTimeline(holder, options = {}) {
    let current = null; // the step still being written into
    const answerSteps = []; // every prose step, in order
    let tryFrom = 0; // where in answerSteps the plan step's present try begins
    const thinkingSteps = [];
    const record = []; // a serialisable copy, for persistence

    //: **The step group** ("Finished 5 steps", asked for as Perplexity's):
    //: tool calls behind one line, open while running, closed once the answer
    //: starts. A new group after each answer, so order stays true.
    let group = null;
    let lastGroup = null;

    const ensureGroup = () => {
      if (group) return group;
      group = lastGroup = stepGroup();
      holder.appendChild(group.el);
      groupSummary(group);
      return group;
    };

    //: Closed and relabelled, not removed. The steps stay reachable, that is
    //: the difference between a summary and a spinner that ate the evidence.
    const closeGroup = () => {
      if (!group) return;
      group.done = true;
      groupSummary(group);
      group.el.open = false;
      group = null;
    };

    const foldEarlierThinking = () => {
      // Reasoning that has produced output is finished, collapse it so the
      // answer isn't buried under it, but leave it there to reopen.
      for (const step of thinkingSteps) step.el.open = false;
    };

    const startThinking = () => {
      const el = thinkingFold();
      const body = el.querySelector(".thinking");
      holder.appendChild(el);
      current = { kind: "thinking", el, body, raw: "" };
      thinkingSteps.push(current);
      return current;
    };

    const startAnswer = () => {
      //: **Only the step being written wears the caret.** Reported with a
      //: screenshot of an agent run: "the blinking cursor bubbles at the end of
      //: the text stayed at the end of each paragraph and didnt disappear" --
      //: every finished answer step in the run still carried one, so a five-step
      //: run showed five carets and only the last of them meant anything.
      //:
      //: `finalise()` cleared them, but only once the whole run ended. A step is
      //: finished the moment the next one starts, which is here.
      for (const step of answerSteps) step.el.classList.remove("is-streaming", "is-generating");
      foldEarlierThinking();
      //: The steps that led here fold up as the prose begins, which is exactly
      //: what Perplexity does and why its answers read as answers rather than
      //: as logs. Anything the model does *after* this opens a fresh group.
      closeGroup();
      const el = document.createElement("div");
      // **`is-streaming` is the only thing on screen that says the answer is
      // still arriving.** Reported directly: "there are no animations for chat
      // generation." The typing dots that run before the first token are
      // removed the moment one arrives (`clearPending`), and from then until
      // the turn ends the text simply grows, no caret, no cursor, nothing.
      // Every chat interface has this affordance because without it a slow
      // local model producing a token a second is indistinguishable from a
      // finished short answer.
      //
      // A class plus a CSS `::after`, not an appended element: the answer body
      // is re-rendered from scratch on every frame by `liveMarkdownRenderer`,
      // so a real node would be destroyed and recreated ~30 times a second (and
      // would land inside whatever block the markdown happened to end with).
      // A pseudo-element is untouched by that and is removed by `finalise`.
      //: **No `is-generating` on the answer itself.** Reported: "the text is
      //: right up against the overly animated borders as well", with a
      //: screenshot of an answer inside a pulsing ring *inside* a bubble
      //: already wearing one. Two rings around one sentence is one too many,
      //: and the inner one is the redundant one: the bubble's rail says the
      //: turn is working and the caret says this answer is still arriving.
      //: `is-streaming` stays, because that is the caret.
      el.className = "agent-step step-answer bubble-answer is-streaming";
      holder.appendChild(el);
      current = {
        kind: "answer",
        el,
        body: el,
        raw: "",
        render: liveMarkdownRenderer(el, options.afterAnswerPaint || null),
      };
      answerSteps.push(current);
      return current;
    };

    // The plan a skill declared, drawn before anything runs. The timeline has
    // always shown what happened; a skill is the first thing that knows what is
    // *meant* to happen, so it says so up front (roadmap §18).
    const plans = [];

    //: **An ordinary turn's rounds (`kind: "turn"`, agent.py `_TurnCard`) are the
    //: step group's own rows.** They had a second card under it, titled with the
    //: question the person had just sent and listing the same calls again. Now
    //: the record is kept for saving, and the group's line says how it ended.
    const turnPlan = (plan) => {
      const entry = { el: lastGroup?.el || null, group: lastGroup, items: [], plan: { ...plan, steps: [...(plan.steps || [])], states: {} } };
      plans.push(entry);
      for (const [index, state] of Object.entries(plan.states || {})) markTurn(entry, Number(index), state.state, state.reason);
      return null;
    };
    const startPlan = (plan) => {
      if (plan.kind === "turn") return turnPlan(plan);
      const el = document.createElement("details");
      el.className = "agent-step step-plan";
      el.open = true;
      const summary = document.createElement("summary");
      // A saved skill and a plan the model drew for this one request run through
      // the same code, so the card has to say which it is, "Skill Weekly review" is
      // a job the user set up, "Plan fix my categories" is one the model worked out
      // just now, and confusing the two makes the skill list look like it has
      // entries nobody added.
      const icon = plan.kind === "plan" ? "ph:compass" : "ph:lightning";
      setLabel(summary, `${icon} ${plan.skill}`);
      el.appendChild(summary);
      const items = [];
      if (plan.steps?.length) {
        const list = document.createElement("ol");
        list.className = "plan-steps";
        plan.steps.forEach((step, index) => {
          const item = document.createElement("li");
          item.textContent = step;
          if (plan.writes) item.appendChild(planStepWrites(plan.writes[index]));
          list.appendChild(item);
          items.push(item);
        });
        el.appendChild(list);
      }
      if (plan.tools?.length) {
        const line = document.createElement("div");
        line.className = "plan-tools";
        line.textContent = `This run can: ${(plan.tools_said || plan.tools.map((name) => name.replace(/_/g, " "))).join(", ")}`;
        el.appendChild(line);
      }
      holder.appendChild(el);
      const entry = { el, items, plan: { ...plan, states: plan.states || {} } };
      plans.push(entry);
      // Replaying a finished run: paint the states it ended with.
      for (const [index, state] of Object.entries(entry.plan.states)) {
        markStep(entry, Number(index), state.state, state.reason, state);
      }
      current = null;
      return el;
    };

    //: A step that is a whole sentence is followed by another, never by ".,".
    const afterStep = (step, said) => {
      const whole = /[.!?]$/.test((step || "").trim());
      return whole ? ` ${said.charAt(0).toUpperCase()}${said.slice(1)}` : `, ${said}`;
    };

    // A step's state, shown on the plan itself. The timeline records what
    // happened; this is the only place that says how far through it got.
    const markStep = (entry, index, state, reason, event = {}) => {
      if (entry.plan.kind === "turn") return markTurn(entry, index, state, reason, event.text);
      const item = entry.items[index];
      if (!item) return;
      //: `attempt`/`of` ride along with the state so a replayed run shows the
      //: same "attempt 2 of 3" a live one did. They are only present on a
      //: `retrying` event, and an older saved run has neither, which
      //: `stepStateWords` renders as attempt 1 of 1 rather than as a crash.
      entry.plan.states[index] = {
        state,
        reason,
        attempt: event.attempt,
        of: event.of,
        //: The rewritten step travels with the state so a replayed run shows the
        //: instruction that actually ran, not the one that failed.
        text: state === "replanned" ? event.text : entry.plan.states[index]?.text,
      };
      item.className = `plan-step plan-step-${state}`;
      item.dataset.state = state;
      const note = item.querySelector(".plan-step-reason");
      if (note) note.remove();
      //: **A re-planned step is a different step, so the checklist says so.**
      //: The runner rewrites a step it could not finish and runs it again at
      //: the same index; leaving the old wording on screen would make the next
      //: `running` look like a repeat of a step that had already failed, with
      //: no sign that anything changed. `textContent`, never markup: this is
      //: model-written text.
      if (state === "replanned" && event.text) {
        item.textContent = event.text;
        entry.plan.steps = entry.plan.steps.map((old, i) => (i === index ? event.text : old));
      }
      //: **`retrying` says why, in the same words the activity panel uses.**
      //: Phase A's runner re-prompts a step whose contract was not met and emits
      //: this state for each attempt; without the sentence, a step being
      //: re-prompted for the third time is indistinguishable on screen from one
      //: quietly running, which is the "it ran no tools and moved on" report all
      //: over again one layer up. `stalled` gets it for the same reason: it is
      //: the state that *ends* a run, and "why did this stall?" should not need
      //: a second click.
      //: **A finished step with a caveat says it on the row.** `done` carries a
      //: reason in two cases and neither was drawn: a step that ran out of
      //: pages with notes left unread, and one whose change turned out not to
      //: be needed (`no_change`). Both are the same class of thing the states
      //: below already explain: a green tick that means less than it looks
      //: like. The owner's report is the reason this matters, a step that says
      //: "I unlinked the ones that did not hold up" over an untouched notebook
      //: reads exactly like one that did the work.
      if (
        (state === "failed" ||
          state === "stalled" ||
          state === "retrying" ||
          state === "replanned" ||
          state === "done" ||
          state === "paging") &&
        (reason || state === "retrying" || state === "replanned" || state === "paging")
      ) {
        const why = document.createElement("span");
        why.className = "plan-step-reason";
        const said = state === "retrying" || state === "replanned" || state === "paging" ? stepStateWords(state, { ...event, reason }) : reason;
        why.textContent = afterStep(entry.plan.steps[index], said);
        //: Right after the step's own words: after the writes line it began a line with its comma.
        item.insertBefore(why, item.querySelector(".plan-step-writes"));
      }
      //: Each step's diff after (row 3): what it wrote, each with its Undo.
      if (state === "done" && event.changes?.length) {
        const box = document.createElement("div");
        box.className = "plan-step-changes";
        for (const change of event.changes) box.appendChild(changeRow(change));
        item.appendChild(box);
      }
    };

    return {
      holder,
      //: What a step currently says, for Phase D's "edit a step's text and
      //: re-run just that step": the re-planned wording when the runner rewrote
      //: it, the original otherwise, so the box opens on the instruction that
      //: actually ran rather than on the one in the catalogue.
      stepText(index) {
        const entry = plans.at(-1);
        if (!entry) return "";
        return entry.plan.states?.[index]?.text || entry.plan.steps?.[index] || "";
      },
      plan(event) {
        startPlan(event);
      },
      step(event) {
        const entry = plans.at(-1);
        if (entry) markStep(entry, event.index, event.state, event.reason, event);
        //: A try the runner refused takes its words with it: eight tries at one step left one sentence eight times (1222).
        if (event.state === "retrying" || event.state === "replanned") {
          for (const step of answerSteps.splice(tryFrom)) (step.render?.stop?.(), step.el.remove());
        } else if (event.state === "running" || event.state === "done") tryFrom = answerSteps.length;
        // Each step's prose is its own block. Without this, step 2's first
        // sentence lands on the end of step 1's paragraph ("…with no tags.Read
        // them.") because nothing between them closed the step.
        current = null;
      },
      failRunningStep(reason) {
        const entry = plans.at(-1);
        if (!entry) return;
        for (const [index, state] of Object.entries(entry.plan.states)) {
          if (state.state === "running") markStep(entry, Number(index), "failed", reason);
        }
      },
      // What the run actually changed, with the call that puts each one back.
      // Prose claiming something happened is exactly what this replaces.
      result(event, options = {}) {
        const box = skillResultBox(event, options);
        if (!box) return;
        holder.appendChild(box);
        current = null;
      },
      thinking(delta) {
        const step = current?.kind === "thinking" ? current : startThinking();
        step.raw += delta;
        // The pane has its own max-height and scrollbar; `thinkingPaint` keeps
        // the newest line in view after each paint.
        thinkingPaint(step.el, step.raw);
      },
      answer(delta) {
        const step = current?.kind === "answer" ? current : startAnswer();
        step.raw += delta;
        step.render(step.raw);
      },
      // A tool call is a row inside the current step group, see `ensureGroup`.
      tool(node) {
        foldEarlierThinking();
        const entry = ensureGroup();
        entry.body.appendChild(node);
        entry.count += 1;
        if (node.toolStep?.ok === false) entry.failed += 1;
        groupSummary(entry);
        current = null; // whatever comes next begins a fresh step
      },
      //: The turn is over: whatever group is unfinished stops saying "Working".
      //: Called from the stream's `finally`, so it runs on an error and an
      //: abort too: a group left mid-sentence is how a stopped turn ends up
      //: looking like a running one forever.
      finish() {
        closeGroup();
        //: Any trailing progress line still in this holder goes with it. The
        //: turn's own `pending` node is removed by the stream, but a skill run
        //: replayed into a rebuilt bubble can leave one behind, and a "Writing
        //: the answer…" under a finished answer is the exact thing reported.
        for (const stale of holder.querySelectorAll(".step-pending, .answer-draft")) stale.remove();
      },
      // Replay a saved run (reopening a conversation).
      replay(steps) {
        for (const step of steps || []) {
          //: `serialise` spreads the plan over `kind`, so a skill's card saves
          //: as "skill" and a turn's as "turn"; both were dropped on reopen.
          if (["plan", "skill", "turn"].includes(step.kind) && Array.isArray(step.steps)) {
            startPlan(step);
            if (plans.at(-1).el) plans.at(-1).el.open = false;
          } else if (step.kind === "result") {
            this.result(step);
          } else if (step.kind === "thinking" && step.text) {
            this.thinking(step.text);
            if (current) current.el.open = false;
            current = null;
          } else if (step.kind === "answer" && step.text) {
            const node = startAnswer();
            node.raw = step.text;
            renderMarkdown(node.body, answerLead(step.text));
            //: A replayed answer has already finished. `startAnswer` builds the
            //: node in its live, mid-stream state, so without this a reloaded
            //: conversation blinks a caret at the end of every answer in it, 
            //: and, now that the two travel together, pulses the generating ring
            //: around all of them forever.
            node.el.classList.remove("is-streaming", "is-generating");
            current = null;
          } else if (step.kind === "tool") {
            //: `step` is passed through, so a replayed tool row keeps the
            //: arguments/result disclosure the live one had. Without it a
            //: reloaded conversation silently lost what each call actually did
            //:, the same turn showed less of itself the second time you looked
            //: at it, which is the shape behind "tools render fine in the chat
            //: initially but then I come back to them after reloading".
            this.tool(toolChip(step.label, step.ok !== false, step));
          }
        }
      },
      noteStep(entry) {
        record.push(entry);
      },
      // Everything the model actually said, for copying, reading aloud and the
      // history sent with the next question.
      text() {
        return answerSteps.map((s) => s.raw).join("\n\n").trim();
      },
      thinkingText() {
        return thinkingSteps.map((s) => s.raw).join("\n\n").trim();
      },
      // Re-render each prose step properly once streaming has finished.
      finalise() {
        //: The live renderer's armed paint is cancelled first: see its own
        //: `stop`. Anything the caller adds to this prose afterwards (the
        //: citation markers) would otherwise be wiped by a timer that was
        //: scheduled before the turn ended.
        for (const step of answerSteps) step.render?.stop?.();
        for (const step of answerSteps) renderMarkdown(step.body, answerLead(step.raw));
        // The caret goes out with the stream that justified it. Called from
        // every exit path this timeline has, a finished turn, an error, and
        // Stop: because a caret left blinking on an answer that stopped
        // arriving is a worse lie than never having shown one.
        for (const step of answerSteps) step.el.classList.remove("is-streaming", "is-generating");
        foldEarlierThinking();
      },
      // The box to put a message into when the model produced nothing at all.
      ensureAnswerBox() {
        const step = answerSteps.at(-1) || startAnswer();
        //: **Whatever goes in here is already finished.**
        //:
        //: Reported: *"the blinker animation still shows at the end of finished
        //: responses"*, with a screenshot of the caret blinking after "The
        //: model finished without writing anything." That message is written by
        //: the app, after `finalise()` has already run, and `startAnswer` builds
        //: its node in the live, mid-stream state: a caret on a sentence that
        //: was never streaming and nothing after it to take it down.
        step.el.classList.remove("is-streaming", "is-generating");
        return step.body;
      },
      // Editing an answer replaces the model's prose with the user's own, so the
      // separate prose steps collapse into the one block they typed. The
      // reasoning and tool steps around them are left alone, those record what
      // actually happened and aren't the user's to rewrite.
      replaceAnswer(markdown) {
        // Same race as `finalise`: an armed paint would put the model's prose
        // back over the text the user just typed.
        for (const step of answerSteps) step.render?.stop?.();
        for (const step of answerSteps.slice(1)) step.el.remove();
        answerSteps.length = Math.min(answerSteps.length, 1);
        const step = answerSteps[0] || startAnswer();
        step.raw = markdown;
        renderMarkdown(step.body, answerLead(markdown));
        current = null;
        return step.body;
      },
      // The element answer-editing hides while its textarea is open.
      answerElement() {
        return (answerSteps.at(-1) || startAnswer()).el;
      },
      hasAnswer() {
        return answerSteps.some((s) => s.raw.trim());
      },
      // The timeline in the order it happened, for saving with the turn.
      serialise() {
        const out = [];
        //: **Groups are walked into, not over.** Tool rows used to be direct
        //: children of the holder; they are inside a `<details>` now, and a
        //: loop over `holder.children` alone would have silently stopped
        //: saving every tool call, the exact shape of the `.tool-chip-wrap`
        //: regression this function's own comment below already records.
        const walk = (parent) => {
        for (const node of parent.children) {
          if (node.classList.contains("agent-step-group")) {
            walk(node.querySelector(".agent-step-group-body") || node);
            const turn = plans.find((p) => p.el === node);
            if (turn) out.push({ kind: "plan", ...turn.plan });
            continue;
          }
          if (node.classList.contains("step-plan")) {
            const entry = plans.find((p) => p.el === node);
            // The states go with it, so reopening a chat shows how far the run
            // got rather than an untouched plan.
            if (entry) out.push({ kind: "plan", ...entry.plan });
          } else if (node.classList.contains("skill-result")) {
            out.push({
              kind: "result",
              changes: JSON.parse(node.dataset.changes || "[]"),
              verification: JSON.parse(node.dataset.verification || "null"),
              undo_span: JSON.parse(node.dataset.undoSpan || "null"),
            });
          } else if (node.classList.contains("thinking-fold")) {
            const step = thinkingSteps.find((s) => s.el === node);
            if (step?.raw) out.push({ kind: "thinking", text: step.raw });
          } else if (node.classList.contains("step-answer")) {
            const step = answerSteps.find((s) => s.el === node);
            if (step?.raw) out.push({ kind: "answer", text: step.raw });
          } else if (node.toolStep) {
            //: **Anything that carried its own saved form is saved**, whatever
            //: it is drawn as. The class checks below only know the shapes that
            //: existed when they were written, and a card added later, a
            //: confirmation, a proposal, a question, was silently dropped from
            //: the saved turn, which is one half of "a lot of the steps and
            //: agent process disappears when I come back to it".
            out.push(node.toolStep);
          } else if (node.classList.contains("tool-chip") || node.classList.contains("tool-chip-wrap")) {
            //: `.tool-chip-wrap` has to be matched as well as `.tool-chip`:
            //: `classList.contains` is an exact token match, so once a row that
            //: touched something got wrapped with its chips, this branch stopped
            //: seeing it at all and the call vanished from the reopened chat.
            out.push(
              node.toolStep || {
                kind: "tool",
                label: node.textContent,
                ok: !node.classList.contains("tool-chip-error"),
              },
            );
          }
        }
        };
        walk(holder);
        return out;
      },
    };
  }

  function renderAgentQuestion(holder, event) {
    const card = document.createElement("div");
    card.className = "tool-confirm agent-ask";
    const text = document.createElement("p");
    setLabel(text, `ph:question ${event.question}`);
    const row = document.createElement("div");
    row.className = "row agent-ask-options";

    let chosen = null;
    let settled = false;
    const buttons = [];
    const other = document.createElement("input");
    other.type = "text";
    other.className = "agent-ask-other-input";
    other.placeholder = "Or write your own answer";
    other.setAttribute("aria-label", "Your own answer");
    const send = smallButton("ph:paper-plane-right Send answer", "Send this answer", () => submit(), false);
    send.disabled = true;
    const sync = () => {
      send.disabled = !(chosen || other.value.trim());
      for (const button of buttons) {
        button.setAttribute("aria-pressed", button.dataset.option === chosen ? "true" : "false");
      }
    };
    for (const option of event.options || []) {
      const button = smallButton(option, `Choose: ${option}`, () => {
        // A second click on the chosen one clears it, as a toggle does.
        chosen = chosen === option ? null : option;
        if (chosen) other.value = "";
        sync();
      });
      button.dataset.option = option;
      button.setAttribute("aria-pressed", "false");
      buttons.push(button);
      row.appendChild(button);
    }
    other.addEventListener("input", () => {
      if (other.value.trim()) chosen = null;
      sync();
    });
    other.addEventListener("keydown", (keyEvent) => {
      if (keyEvent.key === "Enter") {
        keyEvent.preventDefault();
        submit();
      }
    });
    const settle = (answer) => {
      if (settled) return;
      settled = true;
      if (pendingAgentQuestion?.card === card) pendingAgentQuestion = null;
      card.replaceWith(toolChip(`ph:question ${event.question} → ${answer}`));
    };
    const submit = () => {
      const answer = other.value.trim() || chosen;
      if (!answer || settled) return;
      settle(answer);
      sendChatMessage(answer);
    };
    const otherRow = document.createElement("div");
    otherRow.className = "row agent-ask-other";
    otherRow.append(other, send);
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = "Pick one or write your own, then send. Typing in the chat bar answers it too.";
    card.append(text, row, otherRow, note);
    holder.appendChild(card);
    pendingAgentQuestion = { card, settle };
    chatScrollToEnd();
  }

  // The model would like to remember something about you (§39B).
  //
  // This card is the whole point of the change behind it. `save_user_preference`
  // used to write a standing instruction straight into every future system
  // prompt: no confirmation, no notice, and the only trace was a list in
  // Settings nobody had a reason to open. A model that over-read one sentence
  // ("use British English for this one, actually") gave itself a permanent rule
  // its user never agreed to, and would then keep obeying it for weeks.
  //
  // So the tool now *proposes*: the row is written inactive and flagged, it is
  // excluded from the prompt, and this card is where it becomes real. Declining
  // keeps the row (switched off) on purpose, the tool's duplicate check reads
  // every preference, so a kept "no" is what stops the model suggesting the same
  // thing again an hour later.
  function renderMemoryProposal(holder, proposal) {
    const card = document.createElement("div");
    card.className = "tool-confirm memory-proposal";

    const text = document.createElement("p");
    setLabel(text, "ph:brain Remember this for next time?");

    const quote = document.createElement("blockquote");
    quote.className = "memory-proposal-text";
    quote.textContent = proposal.content;

    const note = document.createElement("p");
    note.className = "muted";
    note.textContent =
      "Saved preferences are added to Atlas's instructions in every later " +
      "conversation. Nothing is in force until you say yes.";

    const row = document.createElement("div");
    row.className = "row";

    let answered = false;
    const answer = async (accept) => {
      if (answered) return;
      answered = true;
      try {
        await apiJson(`/memory/${proposal.id}/answer`, {
          method: "POST",
          body: JSON.stringify({ accept }),
        });
        pushRequestUndo(accept ? "Remembered a preference" : "Declined a preference", `/memory/${proposal.id}`, "PATCH", { proposed: true, active: false }, { proposed: false, active: accept }, () => renderMemorySettings());
      } catch (error) {
        answered = false;
        toast(error.message, true);
        return;
      }
      card.replaceWith(
        toolChip(
          accept
            ? `ph:check-circle Remembered: “${proposal.content}”`
            : "ph:x Not remembered."
        )
      );
      // The Settings list is the other view of the same row; if it happens to
      // be open behind the chat, leaving it stale shows a pending question the
      // user has already answered.
      renderMemorySettings().catch(() => {});
    };

    row.appendChild(
      smallButton("Remember it", "Add this to Atlas's standing instructions", () => answer(true), false)
    );
    row.appendChild(smallButton("No thanks", "Don't save this preference", () => answer(false)));

    card.append(text, quote, note, row);
    holder.appendChild(card);
    chatScrollToEnd();
  }
  Object.assign(Kit, { renderAgentQuestion, renderMemoryProposal });
  Object.assign(window, { agentTimeline });
})();
