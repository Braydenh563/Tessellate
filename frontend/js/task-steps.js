// task-steps.js: one line per package of a bulk action, loaded with the two
// panels that show them (Settings, Tasks in chat-tasks.js and Settings,
// Packages in settings-packages.js). Moved out of ai-tools.js, a boot script,
// to win back the boot gzip budget (2026-10-27, INBOX 1412's Done verdict).

(() => {
  //: "45 s", "3 min 05 s", "1 h 12 min".
  function taskElapsed(seconds) {
    const s = Math.max(0, Math.round(seconds));
    if (s < 60) return `${s} s`;
    if (s < 3600) return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
    return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`;
  }

  //: One line per package of a bulk action: waiting, in hand, done or not.
  const TASK_STEP_ICONS = {
    queued: "ph:hourglass-medium",
    running: "ph:spin",
    completed: "ph:check-circle",
    failed: "ph:warning",
    skipped: "ph:minus-circle",
    cancelled: "ph:stop-circle",
  };
  const TASK_STEP_WORDS = { queued: "waiting", running: "installing", completed: "done" };
  //: `bars: false` where one bar already stands for the lot (`taskTotalBar`).
  function taskSteps(steps, { bars = true } = {}) {
    const list = document.createElement("ul");
    list.className = "task-steps";
    for (const step of steps) {
      const li = document.createElement("li");
      li.className = `task-step is-${step.outcome}`;
      setLabel(li, `${TASK_STEP_ICONS[step.outcome] || "ph:info"} ${step.label}: ${step.word || TASK_STEP_WORDS[step.outcome] || step.outcome}`);
      if (step.message) li.title = step.message;
      //: pip reports no fraction, so the package in hand has an indeterminate bar.
      if (bars && step.outcome === "running") {
        const bar = document.createElement("progress");
        bar.className = "task-progress task-step-bar";
        bar.setAttribute("aria-label", step.label);
        li.appendChild(bar);
      }
      list.appendChild(li);
    }
    return list;
  }

  //: One bar for a bulk action: packages done, plus how far the one in hand is. A lone package with no
  //: fraction gets the moving bar; an empty one that never filled sat over it (the owner, 2026-12-22).
  function taskTotalBar(steps, label, fraction) {
    const bar = document.createElement("progress");
    bar.className = "task-progress";
    const done = steps.filter((step) => step.outcome !== "queued" && step.outcome !== "running").length;
    const part = typeof fraction === "number" ? Math.min(1, Math.max(0, fraction)) : 0;
    bar.max = steps.length;
    if (done || part || steps.length > 1) bar.value = done + part;
    bar.setAttribute("aria-label", `${label}: ${done} of ${steps.length} done`);
    return bar;
  }

  // Which task logs the user has opened, kept across the 3-second re-render so
  // a fold doesn't slam shut under them.
  const taskLogsOpen = new Set(["searxng"]);
  const taskLogScrollStates = new Map();

  //: One run's lines as text, each with when it was said from the run's start
  //: ("+3 s  Called search_notes: ..."), the way a terminal log reads.
  function taskRunLinesText(lines, started) {
    return lines
      .map((line) => (line.at && started ? `+${taskElapsed(line.at - started)}  ${line.text}` : line.text))
      .join("\n");
  }

  //: The disclosure under a run (DESIGN.md list row with a `.task-log` fold):
  //: open while it runs if it was open before, closed once finished. Keyed on
  //: the run, so a fold someone opened stays open across the re-render, and
  //: `data-run-lines` lets the jobs stream refresh just its text.
  function taskRunFold(key, lines, started, state) {
    const fold = document.createElement("details");
    fold.className = "task-log";
    fold.open = taskLogsOpen.has(key);
    fold.addEventListener("toggle", () => {
      if (fold.open) taskLogsOpen.add(key);
      else taskLogsOpen.delete(key);
    });
    const summary = document.createElement("summary");
    const pre = document.createElement("pre");
    pre.className = "task-log-lines";
    pre.dataset.runLines = key;
    pre.dataset.started = started || "";
    fold.dataset.state = state;
    fold.append(summary, pre);
    paintTaskRunLines(fold, lines);
    pre.addEventListener("scroll", () => {
      const isAtBottom = Math.abs(pre.scrollHeight - pre.scrollTop - pre.clientHeight) < 5;
      taskLogScrollStates.set(key, isAtBottom);
    });
    return fold;
  }

  function paintTaskRunLines(fold, lines) {
    const pre = fold.querySelector("pre");
    const key = pre.dataset.runLines;
    const verb = fold.dataset.state === "running" ? "What it's doing" : "What it did";
    fold.querySelector("summary").textContent = `${verb} (${nounCount(lines.length, "line")})`;
    pre.textContent = taskRunLinesText(lines, Number(pre.dataset.started) || 0);
    //: Follow the tail, the way a terminal does, unless the reader scrolled up.
    if (fold.open && taskLogScrollStates.get(key) !== false) {
      requestAnimationFrame(() => {
        pre.scrollTop = pre.scrollHeight;
      });
    }
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { taskElapsed, taskSteps, taskTotalBar, taskRunFold, paintTaskRunLines });
})();
