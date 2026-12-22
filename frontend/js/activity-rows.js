// activity-rows.js: the one row every tab of the Activity panel draws a run with (owner, 2026-12-22: "the
// activity panel needs an improved redesign and it keeps changing in height"). Lazy (LAZY_MODULES.activity).
//
// A row is two lines at rest: what it was, then when, how long and how it ended. Opening it says why it ran
// and what it did. Its open button, Stop and Try again sit outside the <summary>. Rows are kept by their
// run's id and changed in place, so a poll never swaps the element under the pointer or closes an open row,
// and a list the pointer or the keyboard is in takes no new rows until it is left (`held`).
(() => {
  const clock = (seconds) => new Date(seconds * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
  const cap = (text) => (text ? text[0].toUpperCase() + text.slice(1) : "");
  const sentence = (text) => (/[.?]$/.test(text) ? cap(text) : `${cap(text)}.`);

  function took(ms) {
    if (typeof ms !== "number") return "";
    if (ms < 1000) return `${Math.max(1, Math.round(ms))} ms`;
    return ms < 10000 ? `${(ms / 1000).toFixed(1)} s` : taskElapsed(ms / 1000);
  }

  //: "Today", "Yesterday", a weekday, then the date, counted in local midnights.
  function dayWords(seconds, now = new Date()) {
    const at = new Date(seconds * 1000);
    const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const days = Math.round((midnight(now) - midnight(at)) / 86400000);
    if (days <= 0) return "Today";
    if (days === 1) return "Yesterday";
    if (days < 7) return at.toLocaleDateString(undefined, { weekday: "long" });
    return at.toLocaleDateString(undefined, { day: "numeric", month: "long", ...(at.getFullYear() === now.getFullYear() ? {} : { year: "numeric" }) });
  }

  //: Whether somebody is on a row of this list: a pointer over one (the blank under them, or an empty tab, holds
  //: nothing), or the keyboard in it.
  function held(list) {
    const at = document.activeElement;
    return (window.matchMedia("(hover: hover)").matches && Boolean(list.querySelector(":is(li, .agent-run-row):hover"))) || (list.contains(at) && at.matches(":focus-visible"));
  }

  //: Runs `paint` once the pointer or the keyboard has left `list`: what waited is drawn then.
  function whenLeft(list, paint) {
    const later = () => setTimeout(() => held(list) || paint(), 0);
    list.addEventListener("pointerleave", later);
    list.addEventListener("focusout", later);
  }

  //: Makes `list` hold exactly `nodes`, moving only the ones out of place (a moved node drops its focus).
  function settle(list, nodes) {
    const keep = new Set(nodes);
    for (const node of [...list.children]) if (!keep.has(node)) node.remove();
    for (const [index, node] of nodes.entries()) if (list.children[index] !== node) list.insertBefore(node, list.children[index] || null);
  }

  const ABOUT_OPENERS = {
    note: (item) => flashEntry(item.id),
    board: (item) => openWhiteboardBoard(item.id),
    document: (item) => openDocumentFromNote(item.id),
    file: (item) => focusLibraryFile(item.name, item.name),
    chat: (item) => {
      switchTab("chat");
      openConversation(item.id);
    },
  };

  function openAbout(item) {
    //: A phone's panel is a sheet over the page: it steps aside for what it opened.
    if (window.matchMedia("(max-width: 599.98px)").matches) $("agent-monitor-close").click();
    ABOUT_OPENERS[item.kind](item);
  }

  //: The run's own words, and what it worked on once: a chat's title is the question the words already quote.
  function rowName(run) {
    const words = run.title || run.label;
    const only = (run.about || []).length === 1 ? run.about[0] : null;
    return only && only.name && only.kind !== "chat" && !words.includes(only.name) ? `${words}: ${only.name}` : words;
  }

  //: `ended` and `left` are the panel's own: a job that went while somebody was on the list, with no record of how.
  const ENDINGS = { completed: "Done", failed: "Failed", cancelled: "Stopped", stalled: "Stopped", ended: "Ended", left: "No longer waiting" };
  const isLive = (run) => !run.outcome || run.outcome === "running";

  //: "7:22 pm · Done in 2.4 s · Filed in Errands", or "Working · 40% · 12 s" while it runs.
  function rowFacts(run, now) {
    const said = cap(run.result || run.detail || "");
    if (isLive(run)) {
      const share = typeof run.progress === "number" ? `${Math.round(run.progress * 100)}%` : "";
      const since = run.started ? taskElapsed(Math.max(0, now - run.started)) : "";
      return [run.queued ? "Waiting" : "Working", share, since, said];
    }
    const length = took(run.duration_ms);
    const ended = ENDINGS[run.outcome] || cap(run.outcome);
    const joined = length ? `${ended} ${run.outcome === "completed" ? "in" : "after"} ${length}` : ended;
    return [clock(run.finished || run.started), joined, run.count > 1 ? `${run.count.toLocaleString()} times` : "", said];
  }

  const GLYPHS = { completed: "ph:check-circle", failed: "ph:x-circle", cancelled: "ph:stop-circle", stalled: "ph:pause-circle" };

  //: Repeated housekeeping is one line a day (the server says which runs are: `fold`). `runs` come newest first.
  function foldRuns(runs, group = "") {
    const items = [];
    const folds = new Map();
    const seen = new Map();
    for (const run of runs) {
      //: Two jobs waiting for one thing share an id: the second is `id#1`.
      const twin = seen.get(run.id) || 0;
      seen.set(run.id, twin + 1);
      const key = run.fold ? `${group}:${run.fold}` : run.run_id || `${run.id}#${twin}`;
      const item = run.fold ? folds.get(key) : null;
      if (item) item.runs.push(run);
      else items.push({ key, runs: [run] });
      if (run.fold && !item) folds.set(key, items.at(-1));
    }
    return items;
  }

  const timesOf = (runs) => runs.reduce((sum, run) => sum + (run.count || 1), 0);

  function aboutButton(item, words) {
    const button = smallButton(words ? `ph:arrow-square-out ${item.name}` : "ph:arrow-square-out", `Open ${item.name}`, () => openAbout(item));
    button.dataset.about = item.kind;
    return button;
  }

  //: Tells the app to start or stop some work (no note is written), says the answer, and offers the same again when it fails.
  async function askWork(path, doing, said) {
    try {
      const result = await apiJson(path, { method: "POST" });
      toast(said || result.detail, "info");
    } catch (e) {
      toastAction(voiceLine("failed", doing, e.message), "Try again", () => askWork(path, doing, said));
    }
    ActivityKit.refresh();
  }

  //: New contents for `box`; the keyboard, if it was inside, goes to the same button again or to the row.
  function refill(box, nodes) {
    const at = document.activeElement;
    const words = box.contains(at) ? at.getAttribute("aria-label") || at.textContent : null;
    box.replaceChildren(...nodes);
    if (words === null) return;
    const same = [...box.querySelectorAll("button, summary")].find((one) => (one.getAttribute("aria-label") || one.textContent) === words);
    (same || box.closest(".activity-row").querySelector("summary")).focus();
  }

  //: The buttons a row keeps in sight: open what it worked on, stop it, open its report, try it again.
  function rowActs(run, folded, acts) {
    const about = folded ? [] : (run.about || []).filter((item) => item.id !== null);
    const key = JSON.stringify([folded, about, run.stoppable && isLive(run), run.report, run.retry]);
    if (acts.dataset.key === key) return;
    acts.dataset.key = key;
    const name = rowName(run);
    const buttons = [];
    if (about.length === 1) buttons.push(aboutButton(about[0], false));
    if (run.report) buttons.push(smallButton("ph:file-text Report", `Open the report of ${name}`, () => ActivityKit.openReport(run.report)));
    if (run.retry) buttons.push(smallButton("ph:arrow-clockwise Try again", `Try again: ${name}`, () => askWork(run.retry, "try that again", "Trying it again.")));
    if (run.stoppable && isLive(run)) buttons.push(smallButton("ph:stop-circle Stop", `Stop ${name}`, () => ActivityKit.stopRow(run)));
    refill(acts, buttons);
  }

  function line(text, className = "activity-line") {
    return Object.assign(document.createElement("p"), { className, textContent: text });
  }

  //: Why it ran, in one sentence: its own reason, or who started it when that is all there is.
  function whyLine(run) {
    const why = run.why || run.origin || (run.yours ? "you started it" : "the app started it on its own");
    return sentence(why);
  }

  //: What to do about a run that failed and cannot be sent again from here.
  function failedHelp(run) {
    if (run.outcome !== "failed" || run.retry) return [];
    if (run.kind === "generation") return [line("Ask again in the chat, or check that the model is running.")];
    return [smallButton("ph:terminal-window Show the log", "Show the log this run wrote to", () => {
      setActivityTab("runs");
      setAgentMonitorLogVisible(true);
    })];
  }

  function paintBody(row) {
    const { item, body } = row;
    const [run] = item.runs;
    const lines = run.lines || [];
    //: A fold already drawn takes the new lines; drawing it again would lose its place.
    const log = body.querySelector(".task-log");
    const state = isLive(run) ? "running" : run.outcome;
    if (log && lines.length && item.runs.length === 1 && body.dataset.state === state) {
      paintTaskRunLines(log, lines);
      return;
    }
    //: What the body says, so a poll that brings nothing new leaves it (and the keyboard in it) alone.
    const drawn = JSON.stringify([state, item.runs, lines.length]);
    if (body.dataset.drawn === drawn) return;
    body.dataset.drawn = drawn;
    body.dataset.state = state;
    const parts = [line(whyLine(run))];
    const things = new Map(item.runs.flatMap((one) => one.about || []).map((thing) => [`${thing.kind}:${thing.id}:${thing.name}`, thing]));
    if (item.runs.length > 1) {
      const each = document.createElement("ul");
      each.className = "activity-each";
      each.append(...item.runs.slice(0, 12).map((one) => Object.assign(document.createElement("li"), {
        textContent: [rowName(one), ...rowFacts(one, 0)].filter(Boolean).join(" · "),
      })));
      if (item.runs.length > 12) each.append(Object.assign(document.createElement("li"), { textContent: `And ${nounCount(item.runs.length - 12, "earlier run")}` }));
      parts.push(each);
    }
    if (things.size > 1) {
      const row = document.createElement("div");
      row.className = "row activity-things";
      row.append(...[...things.values()].slice(0, 12).map((thing) => (thing.id === null ? line(thing.name) : aboutButton(thing, true))));
      parts.push(row);
    }
    if (lines.length && item.runs.length === 1) {
      const fold = taskRunFold(run.run_id || run.id, lines, run.started, state === "running" ? state : "finished");
      fold.open = true;
      parts.push(fold);
    }
    refill(body, [...parts, ...failedHelp(run)]);
  }

  function buildRow() {
    const li = document.createElement("li");
    li.className = "activity-row";
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    const glyph = Object.assign(document.createElement("span"), { className: "activity-glyph" });
    const name = Object.assign(document.createElement("span"), { className: "activity-name" });
    const facts = Object.assign(document.createElement("span"), { className: "activity-facts" });
    summary.append(glyph, name, facts);
    const body = Object.assign(document.createElement("div"), { className: "activity-body" });
    const acts = Object.assign(document.createElement("span"), { className: "activity-acts" });
    details.append(summary, body);
    li.append(details, acts);
    const row = { li, details, glyph, name, facts, body, acts, bar: null, item: null };
    details.addEventListener("toggle", () => details.open && paintBody(row));
    return row;
  }

  function paintBar(row, run) {
    const share = isLive(run) && typeof run.progress === "number" ? run.progress : null;
    if (share === null) {
      row.bar?.remove();
      row.bar = null;
      return;
    }
    if (!row.bar) {
      row.bar = Object.assign(document.createElement("progress"), { className: "task-progress activity-bar-line", max: 1 });
      row.li.append(row.bar);
    }
    row.bar.value = share;
    row.bar.setAttribute("aria-label", rowName(run));
  }

  function paintRow(row, item, now) {
    row.item = item;
    const [run] = item.runs;
    const times = timesOf(item.runs);
    const folded = Boolean(run.fold) && times > 1;
    row.li.dataset.runId = run.run_id || run.id;
    row.li.className = `activity-row is-${isLive(run) ? "running" : run.outcome}${run.yours ? "" : " is-own"}`;
    row.name.textContent = folded ? `${run.fold}, ${times.toLocaleString()} times` : rowName(run);
    row.facts.textContent = (folded ? [`Last at ${clock(run.finished || run.started)}`] : rowFacts(run, now)).filter(Boolean).join(" · ");
    const glyph = isLive(run) ? (run.queued ? "ph:clock" : "ph:spin") : GLYPHS[run.outcome] || "ph:minus-circle";
    if (row.glyph.dataset.glyph !== glyph) {
      row.glyph.dataset.glyph = glyph;
      setLabel(row.glyph, glyph);
    }
    rowActs(run, folded, row.acts);
    paintBar(row, run);
    if (row.details.open) paintBody(row);
  }

  //: One list's rows by key: `draw` hands back the <li> of each item, made once and changed in place after.
  function rowBook() {
    const rows = new Map();
    return {
      rows,
      draw(items, now) {
        return items.map((item) => {
          if (!rows.has(item.key)) rows.set(item.key, buildRow());
          const row = rows.get(item.key);
          paintRow(row, item, now);
          return row.li;
        });
      },
      prune(items) {
        const keep = new Set(items.map((item) => item.key));
        for (const key of [...rows.keys()]) if (!keep.has(key)) rows.delete(key);
      },
    };
  }

  Object.assign(ActivityKit, { rowBook, foldRuns, askWork, settle, held, whenLeft, dayWords, clock, took });
})();
