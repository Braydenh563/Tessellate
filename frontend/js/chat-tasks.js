// chat-tasks.js: Settings, Tasks (the running and recent jobs, with the live
// output lines), moved out of ai-tools.js on 2026-10-12 for the boot gzip
// budget. It draws only when the Tasks pane is open, and every caller ignores
// the return value, so `LAZY_ENTRY_POINTS.chatTasks` (app.js) stands in for
// `renderTasks` and `renderTaskHistory` until this loads. `taskLineStream`
// stays in ai-tools.js; `taskElapsed`, `taskSteps` and `taskRunFold` are task-steps.js:
// the activity panel reads them too.

// The list is built by the server (GET /tasks), not assembled here from
// whatever happened to be in the model status. It used to know about exactly
// two jobs, a re-index and a model download, so the embedding model loading
// at startup and the SearXNG install, which is minutes long, ran with nothing
// on this screen to say so. Rendering whatever the server sends means the
// next background job appears here without touching this file.
// `payload` is the /tasks body when the caller has already fetched it, the
// status poll has, once, for the bar. Opening the panel passes nothing and
// fetches, so the list is filled the moment you get there rather than at the
// next tick.
(() => {
  //: **A finished task's log** (Background tasks' history, its Logs button):
  //: Logs, with the filter set to the most particular words the row has, the
  //: package or model in its brackets ("fastembed"), else the
  //: model it names, else its label. A log line names what it worked on, not
  //: the sentence the row says, so the brackets are tried first.
  function taskLogButton(item) {
    return rowActions([{ label: "ph:scroll Logs", title: "Open the log, filtered to this run", run: () => openTaskLog(item) }], "Logs");
  }

  //: Who started a run, after its time: ", you started it" (INBOX 805).
  const TASK_ORIGIN_WORDS = {
    you: "you started it",
    schedule: "on its schedule",
    "start-up": "at start-up",
    app: "the app",
  };

  // What has stopped, newest first. Separate from the running list on purpose:
  // mixing them means a finished job and a running one look alike at a glance,
  // and the question this screen answers most often is "is it still going?".
  const TASK_OUTCOMES = {
    completed: { icon: "ph:check-circle", className: "" },
    failed: { icon: "ph:warning", className: "task-failed" },
    // Not an error. Reporting a user's own decision in red is how people learn
    // to ignore red.
    cancelled: { icon: "ph:x", className: "muted" },
  };

  async function renderTasks(payload) {
    const list = $("task-list");
    const body = payload || (await apiJson("/tasks", { silent: true }).catch(() => null));
    const jobs = (body && body.tasks) || [];
    list.replaceChildren();
    $("tasks-empty").classList.toggle("hidden", jobs.length > 0);
    $("tasks-count").textContent = String(jobs.length);
    for (const job of jobs) {
      const li = document.createElement("li");
      // The heading row is the job and its Quit button; everything else stacks
      // underneath at full width. The bar used to sit inline after the label,
      // where it ran off the right edge of the card on a long job name.
      const row = document.createElement("div");
      row.className = "entry-meta";
      const name = document.createElement("strong");
      name.textContent = job.label;
      row.appendChild(name);
      //: How long it has run, on the server's clock (INBOX 696); a waiting row
      //: says how long it has waited.
      if (job.started && body.now) {
        const took = document.createElement("span");
        took.className = "muted task-elapsed";
        took.textContent = `${job.queued ? "waiting " : ""}${taskElapsed(body.now - job.started)}${taskOriginWords(job.origin)}`;
        row.appendChild(took);
      }
      if (job.run_id) li.dataset.runId = job.run_id;

      if (job.cancellable) {
        const actions = document.createElement("span");
        actions.className = "entry-actions";
        actions.appendChild(
          //: "Stop" (INBOX 713, the owner: "manually stop or cancel them").
          smallButton("ph:stop-circle Stop", "Stop this job at its next step", async () => {
            // `/tasks/cancel`, not `/models/jobs/cancel`: the old endpoint knew
            // about a re-index and a model pull and nothing else, so this
            // button only ever appeared on two of the eight kinds this panel
            // lists. The server now answers for all of them and says what it
            // actually did: a pip install is terminated, an autonomous pass
            // stops at its next safe point and stays off for a while, an
            // embedding download stops after the file it is on. Reporting the
            // server's own sentence rather than a fixed "asked it to stop"
            // is the difference between the three.
            try {
              const result = await apiJson("/tasks/cancel", {
                method: "POST",
                body: JSON.stringify({ kind: job.kind, name: job.name || "" }),
              });
              toast(result.detail || (result.stopped ? "Stopping." : "It had already finished."));
            } catch (e) {
              toast(e.message, true);
            }
            renderTasks();
            refreshModelStatus();
          })
        );
        row.appendChild(actions);
      }
      li.appendChild(row);

      if (job.detail) {
        const detail = document.createElement("p");
        detail.className = "muted task-detail";
        detail.textContent = job.detail;
        li.appendChild(detail);
      }

      //: Every running row has a bar (INBOX 696, the owner: "they are just flat
      //: rows"): the real fraction where the job reports one, else an
      //: indeterminate bar, which guesses nothing; the elapsed time beside the
      //: name is what keeps moving under reduced motion. A waiting row has none.
      if (!job.queued) {
        const bar = document.createElement("progress");
        bar.className = "task-progress";
        if (typeof job.progress === "number") {
          bar.max = 1;
          bar.value = job.progress;
        }
        bar.setAttribute("aria-label", job.label);
        li.appendChild(bar);
      }
      //: A bulk install's packages, each with where it is.
      if ((job.steps || []).length) li.appendChild(taskSteps(job.steps));

      // What the job itself is printing. A bar answers "is it working?" only
      // while it moves, and pip can sit on one number for minutes, the output
      // is the thing that keeps changing, so it is the real answer to "has it
      // frozen?". Open by default while a job is running; there is nothing to
      // be spared from here.
      const lines = job.lines || (job.log || []).map((text) => ({ text }));
      if (lines.length) li.appendChild(taskRunFold(job.run_id || job.kind, lines, job.started, "running"));
      list.appendChild(li);
    }
    renderTaskHistory((body && body.history) || []);
    followTaskLines();
  }

  function taskOriginWords(origin) {
    return TASK_ORIGIN_WORDS[origin] ? `, ${TASK_ORIGIN_WORDS[origin]}` : "";
  }

  function taskLinesWanted() {
    return settingsModalOpen() && currentSettingsSection === "tasks" && !document.hidden;
  }

  async function followTaskLines() {
    if (taskLineStream.controller || !taskLinesWanted()) return;
    const controller = new AbortController();
    taskLineStream.controller = controller;
    try {
      while (taskLinesWanted() && !controller.signal.aborted) {
        const response = await api.stream("/jobs/stream?seconds=60", { silent: true, signal: controller.signal });
        if (!response.body) break;
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffered = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done || !taskLinesWanted()) break;
          buffered += decoder.decode(value, { stream: true });
          const blocks = buffered.split("\n\n");
          buffered = blocks.pop();
          for (const block of blocks) {
            const isRuns = block.startsWith("event: runs\n");
            if (!isRuns && !block.startsWith("event: tasks\n")) continue;
            try {
              const body = JSON.parse(block.slice(block.indexOf("data: ") + 6));
              if (isRuns) paintLiveRunLines(body);
              else renderTasks(body);
            } catch {
              /* a torn block is not worth dropping the stream over */
            }
          }
        }
        reader.cancel().catch(() => {});
      }
    } catch {
      /* closed on purpose, or the server went: the poll still paints the rows */
    } finally {
      controller.abort();
      if (taskLineStream.controller === controller) taskLineStream.controller = null;
    }
  }

  function paintLiveRunLines(body) {
    for (const run of body.running || []) {
      const pre = document.querySelector(`#task-list pre[data-run-lines="${CSS.escape(run.id)}"]`);
      if (pre && (run.lines || []).length) paintTaskRunLines(pre.closest("details"), run.lines);
    }
  }

  function renderTaskHistory(history) {
    const box = document.getElementById("task-history-box");
    const list = document.getElementById("task-history");
    if (!box || !list) return;
    box.classList.toggle("hidden", history.length === 0);
    const foldOpen = list.querySelector(".task-turns")?.open; // the page repaints every few seconds
    list.replaceChildren();
    //: **Work, then turns** (audit 1031 HR4): 61 rows of "AI request to ...",
    //: "Chat followups" and "Model info" buried the backup and the warm-ups.
    //: Background work is the list; the turns a person started, and the app's
    //: own AI calls, sit in one closed fold under it with their count.
    const folded = taskRepeatsFolded(history);
    const turns = folded.filter((item) => item.lane === "user");
    for (const item of folded) if (item.lane !== "user") list.appendChild(taskHistoryRow(item));
    if (!turns.length) return;
    const fold = document.createElement("details");
    fold.className = "task-turns";
    fold.open = Boolean(foldOpen);
    const summary = document.createElement("summary");
    summary.className = "fold-summary";
    summary.textContent = `Requests and answers (${turns.length})`;
    const inner = document.createElement("ul");
    inner.className = "entry-list";
    for (const item of turns) inner.appendChild(taskHistoryRow(item));
    fold.append(summary, inner);
    const holder = document.createElement("li");
    holder.appendChild(fold);
    list.appendChild(holder);
  }

  //: The same job finishing again with the same words is one row with a count
  //: (fifteen "Model info" lines, thirty "Warming up: the search model").
  function taskRepeatsFolded(history) {
    const seen = new Map();
    const out = [];
    for (const item of history) {
      const key = [item.kind, item.label, item.outcome, item.detail].join("|");
      const first = seen.get(key);
      if (first) first.count += item.count || 1;
      else {
        const copy = { ...item, count: item.count || 1 };
        out.push(copy);
        seen.set(key, copy);
      }
    }
    return out;
  }


  function taskHistoryRow(item) {
    const style = TASK_OUTCOMES[item.outcome] || TASK_OUTCOMES.completed;
    const li = document.createElement("li");
    if (style.className) li.className = style.className;
    const row = document.createElement("div");
    row.className = "entry-meta";
    const name = document.createElement("strong");
    setLabel(name, `${style.icon} ${item.label}`);
    const when = document.createElement("span");
    when.className = "muted";
    //: When, how long, how many times and who started it (INBOX 805), and the
    //: model that did the work (`name`, BACKLOG 95 A.3).
    const took = jobDurationWords(item.duration_ms);
    when.textContent = [
      relativeTime(item.at),
      took ? `took ${took}` : "",
      item.count > 1 ? `${item.count} times` : "",
      TASK_ORIGIN_WORDS[item.origin] || "",
      item.name || "",
    ]
      .filter(Boolean)
      .join(" · ");
    //: Its log (the owner, 2026-10-10): Settings, Logs, filtered to this task.
    row.append(name, taskLogButton(item));
    li.append(row, when);
    //: The reason, which is the whole point for a failure.
    if (item.detail) {
      const detail = document.createElement("p");
      detail.className = "muted task-detail";
      setLabel(detail, item.detail);
      li.appendChild(detail);
    }
    if ((item.lines || []).length) li.appendChild(taskRunFold(item.run_id || item.at, item.lines, item.started, "finished"));
    return li;
  }
  Object.assign(window, { renderTaskHistory, renderTasks });
})();
