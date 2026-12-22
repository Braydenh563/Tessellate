// activity-runs.js: what each row of the Activity panel's Agent runs tab can do and say (L-chat-860).
// Lazy (LAZY_MODULES.activity, beside activity-panel.js). The rows themselves are agent-activity.js's:
// it calls `paintRunExtras(run)` whenever a run's summary is drawn, and this file is where that lands.
//
// Three things live here: a ⋯ on every run (the `kebabMenu` recipe: Stop while it runs, Copy its details,
// Open its log, Remove this run), a facts block as every run's body (so a background job with no steps still
// opens to something), and the filter above the list (running, finished, failed) with Clear failed.
(() => {
  //: What a run is, and who started it, from its kind (the kinds `addAgentRun` is called with).
  const RUN_KINDS = {
    agent: ["An agent turn: the model answering with the notebook's tools", "A chat turn you sent"],
    skill: ["A skill, run step by step", "You, from the chat"],
    plan: ["A plan, run step by step", "You, from the chat"],
    job: ["A background job", "The app, in the background"],
  };
  const FINISHED_WORDS = { done: "Done", failed: "Failed", stalled: "Stopped before it finished", paused: "Waiting for you", running: "Running" };
  const runFilter = { value: "all" };

  const clock = (ms) => ActivityKit.clock(ms / 1000);

  function runDuration(run) {
    const seconds = ((run.endedAt || Date.now()) - run.startedAt) / 1000;
    return seconds < 1 ? "under a second" : taskElapsed(seconds);
  }

  //: Why a failed or stopped run ended: the words it was given, else the step that stopped it.
  function runReason(run) {
    if (run.state !== "failed" && run.state !== "stalled") return "";
    if (run.detail) return run.detail[0].toUpperCase() + run.detail.slice(1);
    const step = run.steps.find((item) => item.state === "failed" || item.state === "stalled");
    if (step) return `Step ${step.index + 1}, ${step.text}: ${step.state}`;
    return run.state === "failed" ? "It stopped with an error and gave no reason." : "";
  }

  //: [label, value] pairs: the one list the facts block draws and Copy its details writes.
  function runFacts(run) {
    const [what, who] = RUN_KINDS[run.kind] || [run.kind, run.origin || "The app"];
    const state = FINISHED_WORDS[run.state] || run.state;
    const reason = runReason(run);
    const facts = [
      ["What it is", `${what}: ${run.name}`],
      ["Started by", run.origin || who],
      ["State", reason ? `${state}. ${reason}` : state],
      ["Started", clock(run.startedAt)],
    ];
    if (run.endedAt) facts.push(["Finished", clock(run.endedAt)]);
    facts.push([run.endedAt ? "Took" : "Running for", runDuration(run)]);
    if (run.stepCount) facts.push(["Steps", `${run.steps.filter((step) => step.state === "done").length} of ${run.stepCount} done`]);
    return facts;
  }

  function runDetailsText(run) {
    return [run.name, ...runFacts(run).map(([label, value]) => `${label}: ${value}`)].join("\n");
  }

  function paintRunFacts(run) {
    if (!run.facts) {
      run.facts = document.createElement("dl");
      run.facts.className = "agent-run-facts";
      run.body.prepend(run.facts);
    }
    run.facts.replaceChildren(
      ...runFacts(run).flatMap(([label, value]) => {
        const term = document.createElement("dt");
        term.textContent = label;
        const desc = document.createElement("dd");
        desc.textContent = value;
        return [term, desc];
      }),
    );
  }

  function runMenuItems(run) {
    const items = [];
    if (run.state === "running" && run.stop) {
      items.push({ label: "ph:stop-circle Stop", title: "Stop this run at its next step", run: () => run.stop() });
    }
    items.push(
      { label: "ph:copy Copy its details", title: "Copy its facts as text", run: () => copyToClipboard(runDetailsText(run)) },
      { label: "ph:terminal-window Open its log", title: "Show the log this run wrote to", run: () => setAgentMonitorLogVisible(true) },
      {
        label: "ph:trash Remove this run",
        title: run.state === "running" ? "A run still going cannot be removed" : "Take this run out of the list",
        danger: true,
        disabled: run.state === "running",
        group: "remove",
        run: () => {
          if (run.state !== "running") removeAgentRuns((item) => item === run);
        },
      },
    );
    return items;
  }

  //: The ⋯ is rebuilt when the run's state changes (Stop is there only while it can be pressed).
  function paintRunKebab(run) {
    const key = `${run.state}:${Boolean(run.stop)}`;
    if (run.kebabKey === key) return;
    run.kebabKey = key;
    const menu = kebabMenu(runMenuItems(run), `Actions for ${run.name}`);
    menu.classList.add("agent-run-kebab");
    if (run.kebab) run.kebab.replaceWith(menu);
    else run.el.append(menu);
    run.kebab = menu;
  }

  //: "7:22 pm · 12 s" ahead of the steps or the detail: the second line every row in this panel has.
  function paintRunWhen(run) {
    if (!run.whenEl) {
      run.whenEl = Object.assign(document.createElement("span"), { className: "agent-run-when" });
      run.progressWrap.prepend(run.whenEl);
    }
    run.whenEl.textContent = run.endedAt ? `${clock(run.startedAt)} · ${ActivityKit.took(run.endedAt - run.startedAt)}` : clock(run.startedAt);
    run.progressWrap.classList.remove("hidden");
  }

  //: The list, newest first, each day's runs under its name. While the pointer or the keyboard is on it a new run waits.
  const dayHeads = new Map();
  function arrangeRuns() {
    const list = $("agent-monitor-runs");
    if (!list || (ActivityKit.held(list) && list.childElementCount)) return;
    const nodes = [];
    let day = "";
    for (const run of [...agentRuns].reverse()) {
      const words = ActivityKit.dayWords(run.startedAt / 1000);
      if (words !== day && !run.el.classList.contains("hidden")) {
        day = words;
        if (!dayHeads.has(day)) dayHeads.set(day, Object.assign(document.createElement("h4"), { className: "activity-day", textContent: day }));
        nodes.push(dayHeads.get(day));
      }
      nodes.push(run.el);
    }
    ActivityKit.settle(list, nodes);
  }

  function paintRunExtras(run) {
    if (!run.body || !run.el) return;
    paintRunWhen(run);
    paintRunFacts(run);
    paintRunKebab(run);
    applyRunFilter();
  }

  //: Which of the three words a run answers to: the filter's "finished" is every end that is not a failure.
  const runBucket = (run) => (run.state === "running" ? "running" : run.state === "failed" ? "failed" : "finished");

  function applyRunFilter() {
    const shown = agentRuns.filter((run) => runFilter.value === "all" || runBucket(run) === runFilter.value);
    for (const run of agentRuns) run.el.classList.toggle("hidden", !shown.includes(run));
    //: A filter that matches nothing says so, in its own line, so the "nothing has run yet" one stays true.
    const none = $("agent-runs-none");
    none.textContent = runFilter.value === "all" ? "" : `No ${runFilter.value} runs.`;
    none.classList.toggle("hidden", Boolean(shown.length) || !agentRuns.length || !$("agent-monitor-logs").classList.contains("hidden"));
    const failed = agentRuns.filter((run) => run.state === "failed").length;
    $("agent-runs-clear-failed")?.classList.toggle("hidden", !failed);
    arrangeRuns();
  }

  //: Takes the runs `match` names out of the list (a run still going is never one), then repaints what counts them.
  //: Undo puts each back where it was, in the list and in the server's copy (L-chat-1113).
  function removeAgentRuns(match, offer = true) {
    const gone = agentRuns.filter((run) => run.state !== "running" && match(run));
    const at = gone.map((run) => agentRuns.indexOf(run));
    for (const run of gone) {
      run.el.remove();
      agentRuns.splice(agentRuns.indexOf(run), 1);
      //: And from the server's copy, or the next reload brings it back.
      apiJson(`/activity/runs/${run.id}`, { method: "DELETE", silent: true }).catch((error) => toast(error.message));
    }
    repaintRunCount();
    if (!offer || !gone.length) return;
    const undo = () => {
      for (const [index, run] of gone.entries()) {
        agentRuns.splice(at[index], 0, run);
        ActivityKit.saveRun(run);
      }
      repaintRunCount();
    };
    const said = gone.length === 1 ? `Removed ${gone[0].name}` : `Cleared ${nounCount(gone.length, "run")}`;
    offerUndo("Remove runs", said, undo, () => removeAgentRuns((run) => gone.includes(run), false));
  }

  function repaintRunCount() {
    $("activity-count-runs").textContent = agentRuns.length ? String(agentRuns.length) : "";
    $("agent-monitor-empty")?.classList.toggle("hidden", agentRuns.length > 0 || !$("agent-monitor-logs")?.classList.contains("hidden"));
    ActivityKit.statusItem();
    applyRunFilter();
  }

  //: "Clear finished" leaves a failed run for "Clear failed" (or its own Remove): what went wrong is worth keeping a moment longer.
  Object.assign(ActivityKit, {
    paintRunExtras,
    applyRunFilter,
    arrangeRuns,
    clearFinished: () => removeAgentRuns((run) => run.state !== "failed"),
    clearFailedRuns: () => removeAgentRuns((run) => run.state === "failed"),
  });

  $("agent-runs-filter")?.addEventListener("change", (event) => {
    runFilter.value = event.target.value;
    applyRunFilter();
  });
  $("agent-runs-clear-failed")?.addEventListener("click", () => ActivityKit.clearFailedRuns());

  //: Runs that began before this file loaded have no kebab or facts yet.
  for (const run of agentRuns) paintRunExtras(run);
  ActivityKit.whenLeft($("agent-monitor-runs"), arrangeRuns);
})();
