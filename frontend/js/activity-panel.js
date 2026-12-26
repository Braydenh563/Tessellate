// activity-panel.js: the Running and History tabs of the Activity panel (WORLD_CLASS_PLAN
// 28.1 rule 5, decision 70), its tab strip and its ⋯. Lazy (LAZY_MODULES.activity):
// agent-activity.js opens the panel and loads this the first time a tab is shown.
//
// The lists are the server's (`GET /activity`, `GET /activity/history`), and this file
// renders whatever it is given, so a new kind of job needs no edit here. How a row looks
// and why it stays still is activity-rows.js's.

//: Polled while the tab is in view, every two seconds: the bar is the answer
//: to "is it still working?", and a slower bar reads as frozen.
(() => {
  const ACTIVITY_POLL_MS = 2000;
  const running = { timer: null, body: null, book: ActivityKit.rowBook() };
  const { foldRuns, settle, held, whenLeft, dayWords } = ActivityKit;

  //: A quiet number on a tab, and nothing at all for none.
  function paintCount(tab, count) {
    tab.textContent = count ? count.toLocaleString() : "";
  }

  //: The panel, not the Running tab: that tab's count shows from every tab.
  function activityPanelShown() {
    return !$("agent-monitor").classList.contains("hidden");
  }

  async function renderActivity() {
    clearTimeout(running.timer);
    if (!activityPanelShown()) return;
    const body = await apiJson("/activity", { silent: true }).catch(() => null);
    if (body) paintActivity(body);
    running.timer = setTimeout(renderActivity, ACTIVITY_POLL_MS);
  }

  function activityModelLine(model) {
    const line = $("activity-model");
    const where = model?.loaded === true ? "ready now" : model?.loaded === false ? "loads when you ask" : "state unknown";
    line.textContent = model?.model ? `Model: ${model.model}, ${where}.` : "No chat model is set.";
    line.title = line.textContent;
  }

  //: While somebody is on the list, a run that ends changes its words where it is; nothing is added or moved.
  //: A waiting job that started has a run of its own by now, so it is looked for by its id too.
  function paintInPlace(items, now) {
    const byKey = new Map(items.map((item) => [item.key, item]));
    for (const [key, row] of running.book.rows) {
      const item = byKey.get(key);
      const [run] = row.item.runs;
      const same = item || items.find((one) => one.runs[0].id === run.id && !running.book.rows.has(one.key));
      if (same) running.book.draw([{ key, runs: same.runs }], now);
      else if (row.li.isConnected && !run.outcome) {
        running.book.draw([{ key, runs: [{ ...run, outcome: run.queued ? "left" : "ended", finished: now, progress: null, stoppable: false }] }], now);
      }
    }
  }

  function paintActivity(body) {
    running.body = body;
    activityModelLine(body.model);
    const jobs = foldRuns(body.jobs || []);
    const finished = foldRuns(body.finished || [], "finished");
    paintCount($("activity-count-running"), jobs.length);
    if (held($("activity-running-scroll"))) {
      paintInPlace([...jobs, ...finished], body.now);
      return;
    }
    settle($("activity-list"), running.book.draw(jobs, body.now));
    settle($("activity-finished"), running.book.draw(finished, body.now));
    running.book.prune([...jobs, ...finished]);
    $("activity-empty").classList.toggle("hidden", jobs.length > 0);
    $("activity-finished-head").classList.toggle("hidden", !finished.length);
  }

  //: The History tab (L669): every run, newest first, by day. Read once per opening and on a
  //: click of the tab, not polled: it is a record.
  //:
  //: **A filter, not "yours first"**: a day list with yours lifted out of it is no longer newest
  //: first, and the same day would head two groups. The app's own runs are quieter and fold.
  const HISTORY_PAGE = 60;
  const HISTORY_FILTERS = {
    all: [() => true, "Nothing has run yet."],
    yours: [(run) => run.yours, "Nothing you asked for yet."],
    app: [(run) => !run.yours, "The app has done nothing on its own yet."],
    failed: [(run) => run.outcome === "failed", "Nothing failed."],
  };
  const past = { runs: [], shown: HISTORY_PAGE, filter: "all", book: ActivityKit.rowBook(), days: new Map() };

  function historyDay(day) {
    if (!past.days.has(day)) {
      const head = Object.assign(document.createElement("h4"), { className: "activity-day", textContent: day });
      const list = document.createElement("ul");
      list.className = "activity-rows";
      list.setAttribute("aria-label", day);
      past.days.set(day, { head, list });
    }
    return past.days.get(day);
  }

  function paintHistory() {
    const [match, none] = HISTORY_FILTERS[past.filter];
    const byDay = new Map();
    for (const run of past.runs.filter(match)) {
      const day = dayWords(run.started);
      if (!byDay.has(day)) byDay.set(day, []);
      byDay.get(day).push(run);
    }
    let room = past.shown;
    let total = 0;
    const nodes = [];
    for (const [day, runs] of byDay) {
      const items = foldRuns(runs, day);
      total += items.length;
      if (room <= 0) continue;
      const { head, list } = historyDay(day);
      settle(list, past.book.draw(items.slice(0, room), Date.now() / 1000));
      room -= items.length;
      nodes.push(head, list);
    }
    settle($("activity-history-list"), nodes);
    $("activity-history-more").classList.toggle("hidden", total <= past.shown);
    $("activity-history-empty").textContent = none;
    $("activity-history-empty").classList.toggle("hidden", total > 0);
  }

  async function renderActivityHistory() {
    const body = await apiJson("/activity/history", { silent: true }).catch(() => null);
    if (!body) {
      if (past.runs.length) return;
      $("activity-history-empty").textContent = "The history did not load. Press History again to retry.";
      $("activity-history-empty").classList.remove("hidden");
      return;
    }
    past.runs = body.runs || [];
    paintCount($("activity-count-history"), past.runs.length);
    paintHistory();
  }

  //: The report sheet lives with the importers (app-import.js, lazy).
  async function openActivityReport(id) {
    if (await ensureModule("appImport")) openImportReport(id);
  }

  async function stopActivityJob(id, kind) {
    try {
      const result = await apiJson(`/activity/${encodeURIComponent(id)}/stop`, { method: "POST" });
      toast(result.detail || (result.stopped ? "Stopping." : "It had already finished."), "info");
      //: A view that shows this job's work (the OCR workspace's partial pages) repaints now.
      if (result.stopped) window.dispatchEvent(new CustomEvent("activity-stopped", { detail: { id, kind } }));
    } catch (e) {
      toastAction(voiceLine("failed", "stop that job", e.message), "Try again", () => stopActivityJob(id, kind));
    }
    renderActivity();
  }
  function stopActivityModel() {
    return ActivityKit.askWork("/activity/model/stop", "stop the model");
  }

  async function stopAllActivity() {
    const body = await apiJson("/activity", { silent: true }).catch(() => null);
    const jobs = ((body && body.jobs) || []).filter((job) => job.stoppable);
    if (!jobs.length) {
      toast("Nothing running can stop part way.", "info");
      return;
    }
    let error = null;
    const asked = await Promise.all(
      jobs.map((job) =>
        apiJson(`/activity/${encodeURIComponent(job.id)}/stop`, { method: "POST" }).then(
          () => 1,
          (caught) => {
            error = error || caught;
            return 0;
          },
        ),
      ),
    );
    const stopped = asked.reduce((sum, one) => sum + one, 0);
    if (stopped) toast(`Asked ${nounCount(stopped, "job")} to stop.`, "info");
    if (error) toast(error.message, true);
    renderActivity();
  }
  window.stopAllActivity = stopAllActivity;

  // --- The panel's tabs and its ⋯, wired once when this file loads ----------

  function setActivityTab(name) {
    for (const tab of document.querySelectorAll("#activity-tabs [role=tab]")) {
      const on = tab.dataset.value === name;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
    }
    $("activity-running").classList.toggle("hidden", name !== "running");
    $("activity-runs").classList.toggle("hidden", name !== "runs");
    $("activity-history").classList.toggle("hidden", name !== "history");
    //: The broom and the log are the runs' own controls. Their place is kept, so the head stands still.
    for (const id of ["agent-monitor-clear", "agent-monitor-log-toggle"]) $(id)?.classList.toggle("is-away", name !== "runs");
    //: Both lists are read on every tab: each tab shows the other's count.
    renderActivity();
    renderActivityHistory();
  }
  window.setActivityTab = setActivityTab;

  for (const tab of document.querySelectorAll("#activity-tabs [role=tab]")) {
    tab.addEventListener("click", () => setActivityTab(tab.dataset.value));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      const names = [...document.querySelectorAll("#activity-tabs [role=tab]")].map((t) => t.dataset.value);
      const step = event.key === "ArrowRight" ? 1 : -1;
      const next = names[(names.indexOf(tab.dataset.value) + step + names.length) % names.length];
      setActivityTab(next);
      document.querySelector(`#activity-tabs [data-value="${next}"]`)?.focus();
    });
  }

  whenLeft($("activity-running-scroll"), () => running.body && paintActivity(running.body));
  $("activity-history-filter").addEventListener("change", (event) => {
    Object.assign(past, { filter: event.target.value, shown: HISTORY_PAGE });
    paintHistory();
    $("activity-history-scroll").scrollTop = 0;
  });
  $("activity-history-more").addEventListener("click", () => {
    past.shown += HISTORY_PAGE;
    paintHistory();
  });

  //: The panel's ⋯ (the `kebabMenu` recipe): what acts on the whole panel.
  {
    const slot = $("activity-more");
    const menu = kebabMenu([
      { label: "ph:stop-circle Stop the model", title: "Stop answers, unload the model", description: "Stop any answer and unload the model from memory", run: stopActivityModel },
      { label: "ph:stop Stop everything", title: "Stop every job that can stop part way", run: stopAllActivity },
      { label: "ph:terminal-window Show the log", title: "Agent log lines, on the Agent tab", description: "The agent's log lines, on the Agent tab", group: "runs", run: () => {
        setActivityTab("runs");
        setAgentMonitorLogVisible(true);
      } },
      { label: "ph:broom Clear finished runs", title: "Clear finished runs", group: "runs", run: () => $("agent-monitor-clear")?.click() },
      { label: "ph:x-circle Clear failed runs", title: "Remove every failed run from the list", group: "runs", run: () => ActivityKit.clearFailedRuns?.() },
      { label: "ph:gear Background tasks settings", title: "History, last runs and schedules", group: "settings", run: () => openSettingsModal("tasks") },
    ], "More activity actions");
    menu.id = "activity-more";
    menu.querySelector("button")?.classList.add("dialog-head-btn");
    slot?.replaceWith(menu);
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(ActivityKit, {
    refresh: renderActivity,
    stopJob: stopActivityJob,
    stopRow: (job) => (job.kind === "ai-call" ? stopActivityModel() : stopActivityJob(job.id, job.kind)),
    openReport: openActivityReport,
  });
  document.addEventListener("names-changed", () => { if (!$("activity-history").classList.contains("hidden")) renderActivityHistory(); });
  Object.assign(window, { setActivityTab, stopActivityModel });
})();
