// settings-log.js: the log console: rows, filters, terminal view, stream and the support bundle.
// Split out of settings.js (L-world-class-914): wrapped, loaded after settings-controls.js in the
// `settingsControls` bundle (lazy-entries.js), so it is here before the Settings window can be drawn.
// Shared `let`s stay in settings.js; this file reads and writes them as globals.

(() => {
  const LOG_WINDOW = 200; // rows drawn at once; "Show earlier" draws the next window
  //: The first draw of an empty list is the newest rows only (a pane shows about 30); the rest of the window is added above in
  //: idle chunks, so the response callback lays out 50 rows, not 200 (L-general-651: 114 ms forced at 4x).
  const LOG_FIRST_ROWS = 50;
  const LOG_CHUNK_ROWS = 50;
  let logWidenToken = 0;
  let logOpening = false; // the next list draw is the screen opening (`renderLogs`), not a filter or a new record
  let logWidening = false; // older rows of the window are still to come


  // The ring buffer discards its oldest record silently once it is full, which
  // makes a busy hour and a quiet one look identical: the same rows either way,
  // with no way to tell whether the top row is the start of the story or the
  // middle. That is worst in exactly the case the viewer exists for, chasing
  // something that keeps failing, where the repetition is what pushed the first
  // occurrence out of the window.
  function renderLogGap(stats) {
    const note = $("logs-dropped");
    if (!stats || !stats.dropped) {
      note.classList.add("hidden");
      note.textContent = "";
      return;
    }
    const since = stats.oldest_kept
      ? ` The oldest record still kept is from ${new Date(stats.oldest_kept).toLocaleTimeString(undefined, clockOptions())}.`
      : "";
    setLabel(note, `ph:warning ${stats.dropped.toLocaleString()} earlier record${stats.dropped === 1 ? "" : "s"} ` +
      `dropped: this log keeps the most recent ${stats.capacity.toLocaleString()}.${since}`);
    note.classList.remove("hidden");
  }

  function browserLogRecords() {
    return browserLogs.map((r, index) => ({
      ...r,
      source: "browser",
      logger: r.logger || "browser",
      key: `b${index}-${r.time}`,
    }));
  }

  function serverLogRecord(record) {
    return { ...record, source: "server", key: `s${record.seq}` };
  }

  function logMatchesFilters(record) {
    if (!record) return false;
    const source = $("log-source").value;
    if (source !== "all" && record.source !== source) return false;

    //: One line per HTTP request (uvicorn.access) is a server's diary, not the
    //: app's: forty of them on every start buried the records a person opens
    //: this pane to read (INBOX 472). Off unless asked for.
    if (record.logger === "uvicorn.access" && !$("log-requests").checked) return false;

    const level = $("log-level").value;
    if (level === "warning" && logLevelRank(record.level) < 2) return false;
    if (level === "error" && logLevelRank(record.level) < 3) return false;

    const needle = $("log-filter").value.trim().toLowerCase();
    if (!needle) return true;
    return (
      String(record.message || "").toLowerCase().includes(needle) ||
      String(record.logger || "").toLowerCase().includes(needle)
    );
  }

  //: A row is built once per record, not once per draw (L607): under load the stream feeds ~80
  //: records a second and the list redrew four times a second, each draw rebuilding up to 200
  //: rows (`toLocaleTimeString`, a button and its icon each): 113 draws cost 5,046 ms, 45 ms
  //: each, 18% of the main thread. A WeakMap, so a record that leaves the buffer takes its
  //: nodes with it. The signature is what a row's look depends on beyond the record: the
  //: source tag shows only in the merged view, and the clock format is a setting.
  const logNodeCache = new WeakMap();

  function logRowSignature() {
    return `${$("log-source").value}|${JSON.stringify(clockOptions())}`;
  }

  function cachedLogNode(record, kind, sig, build) {
    let slot = logNodeCache.get(record);
    if (!slot) logNodeCache.set(record, (slot = {}));
    const hit = slot[kind];
    if (hit && hit.sig === sig) return hit.node;
    const node = build(record);
    slot[kind] = { sig, node };
    return node;
  }

  function logRow(record) {
    const li = document.createElement("li");
    const rank = logLevelRank(record.level);
    if (rank >= 3) li.classList.add("log-error");
    else if (rank === 2) li.classList.add("log-warn");

    const when = document.createElement("span");
    when.className = "when";
    when.textContent = new Date(record.time).toLocaleTimeString(undefined, clockOptions());

    const level = document.createElement("span");
    level.className = "what";
    level.textContent = record.level;

    // Which side of the app said it. Only worth showing in the merged view, 
    // in a single-source view every row would carry the same tag.
    const line = document.createElement("span");
    line.className = "log-line";
    if ($("log-source").value === "all") {
      const tag = document.createElement("span");
      tag.className = `log-source-tag log-source-${record.source}`;
      tag.textContent = record.source === "browser" ? "browser" : "server";
      line.appendChild(tag);
    }
    const text = document.createElement("span");
    text.textContent = record.logger ? `${record.logger}: ${record.message}` : record.message;
    line.appendChild(text);

    // One record, copyable on its own. "Copy all" plus the filters can already
    // narrow to a single error, but that is a three-step answer to "send me that
    // error", and hand-selecting a row whose traceback lives in its own
    // scrolling box is worse. This copies the record AND its traceback together,
    // which is the thing anyone actually wants to paste.
    const copy = document.createElement("button");
    copy.type = "button";
    copy.className = "log-copy ghost small";
    setLabel(copy, "ph:clipboard");
    copy.title = "Copy this record (with its traceback)";
    copy.setAttribute("aria-label", `Copy this ${record.level} record`);
    copy.addEventListener("click", async (event) => {
      event.stopPropagation(); // never toggles the fold it sits beside
      if (await copyToClipboard(logRecordText(record), copy)) toast("Record copied.");
    });

    li.append(when, level, line, copy);

    // A traceback is the difference between "something failed" and knowing
    // what. Folded, because it is many lines and most rows do not have one.
    if (record.trace) {
      const fold = document.createElement("details");
      fold.className = "log-trace";
      const summary = document.createElement("summary");
      summary.textContent = "Traceback";
      const pre = document.createElement("pre");
      pre.textContent = record.trace; // real newlines here: it is not a row
      const copyTrace = document.createElement("button");
      copyTrace.type = "button";
      copyTrace.className = "ghost small";
      copyTrace.textContent = "Copy traceback";
      copyTrace.addEventListener("click", async () => {
        if (await copyToClipboard(record.trace, copyTrace)) toast("Traceback copied.");
      });
      fold.append(summary, pre, copyTrace);
      li.appendChild(fold);
    }
    return li;
  }

  // One record as the text you would paste into a bug report. The source tag is
  // always included here even though the row only shows it in the merged view, 
  // out of context, "which half of the app said this" is the first question.
  function logRecordText(record) {
    const head =
      `${record.time} [${record.source}] ${record.level} ` +
      `${record.logger || ""} ${record.message}`.trimEnd();
    return record.trace ? `${head}\n${record.trace}` : head;
  }

  function activeLogContainer() {
    return $(logView === "terminal" ? "log-terminal" : "log-list");
  }

  function scrollLogToBottom() {
    const list = activeLogContainer();
    list.scrollTop = list.scrollHeight;
  }

  // Shared by both views: the empty state, the "N hidden by filters" note, and
  // the copy-button label all describe the filtered set, not how it is drawn.
  function renderLogSharedUI(visibleCount) {
    //: The empty state recipe (Library, Bookmarks): shown instead of an empty
    //: bar, in place of the list and the terminal. "Nothing matches" and
    //: "nothing happened" are different answers, and only the first one is
    //: fixed by changing the filter.
    const none = visibleCount === 0;
    const hiddenCount = logRecords.length - visibleCount;
    $("log-list").classList.toggle("log-none", none);
    $("log-terminal").classList.toggle("log-none", none);
    $("logs-empty").classList.toggle("hidden", !none);
    if (none) {
      const nothing = logRecords.length === 0;
      $("logs-empty-title").textContent = nothing
        ? "No log records yet"
        : settingsLook.logFilterFromRun ? "This job wrote no log lines" : "No log lines match";
      $("logs-empty-text").textContent = nothing
        ? "Records appear here as the app runs."
        : settingsLook.logFilterFromRun
          ? "Only runs since the app last started write lines here. Clear the filters to see every record."
          : `${nounCount(hiddenCount, "record")} hidden by the filters above, not deleted.`;
      setLabel($("logs-empty-clear"), "ph:eye Show them");
      $("logs-empty-clear").classList.toggle("hidden", nothing);
    }
    const filtered = $("logs-filtered-out");
    if (hiddenCount > 0 && !none) {
      const show = smallButton("Show them", "Clear the filters", () => $("logs-empty-clear").click());
      filtered.replaceChildren(`${hiddenCount.toLocaleString()} record${hiddenCount === 1 ? "" : "s"} hidden by the filters above. `, show);
      filtered.classList.remove("hidden");
    } else {
      filtered.classList.add("hidden");
    }
    renderCopyLogsLabel();
  }

  function earlierLogRow(list, cap, more) {
    const li = document.createElement("li");
    li.className = "log-earlier";
    li.appendChild(smallButton(`Show ${more} earlier records`, "Draw older records above these", () => {
      list.dataset.window = cap + more;
      logFollowPinned = false;
      const top = list.scrollHeight;
      renderLogList();
      list.scrollTop += list.scrollHeight - top;
    }));
    return li;
  }

  //: Both views: the drawn nodes stay, those off the top go and the new ones join at the end; false when they don't line up.
  function appendLogNodes(el, cur, nodes) {
    if (!cur.length || !nodes.length) return false;
    const dropped = cur.indexOf(nodes[0]);
    if (dropped < 0 || cur.length - dropped > nodes.length) return false;
    for (let i = dropped; i < cur.length; i++) if (cur[i] !== nodes[i - dropped]) return false;
    for (let i = 0; i < dropped; i++) cur[i].remove();
    const fresh = nodes.slice(cur.length - dropped);
    if (fresh.length) el.append(...fresh);
    return true;
  }

  //: A new record appends to the rows already drawn instead of rebuilding the list (L-general-1626:
  //: replaceChildren relaid every row on each live record, 70 to 190 ms forced layout at 4x, 200 rows).
  //: Only when the drawn rows are the wanted ones in order, less any that fell off the top, and the
  //: "earlier" line is unchanged; anything else (a filter, the clock format, a wider window) returns
  //: false and the caller redraws everything.
  function appendLogRows(list, wanted, sig, earlierCount, cap) {
    const head = list.firstElementChild;
    const hasEarlier = !!head?.classList.contains("log-earlier");
    if (hasEarlier !== (earlierCount > 0)) return false;
    const cur = Array.from(list.children).filter((el) => !el.classList.contains("log-earlier"));
    if (!appendLogNodes(list, cur, wanted.map((record) => cachedLogNode(record, "row", sig, logRow)))) return false;
    //: The count on the "earlier" line grows with each record, and its click reads the cap it was drawn with.
    if (hasEarlier && head.textContent !== `Show ${earlierCount} earlier records`) head.replaceWith(earlierLogRow(list, cap, earlierCount));
    return true;
  }

  function renderLogList() {
    const list = $("log-list");
    const shouldStick = $("log-follow").checked && logFollowPinned;
    const visible = logRecords.filter(logMatchesFilters);

    //: Only the newest `LOG_WINDOW` rows are built (500 rows were 90 to 126 ms
    //: on open, HR23); a row at the top draws the next window. The newest stays
    //: last, so follow mode is unchanged.
    const cap = Number(list.dataset.window) || LOG_WINDOW;
    const windowRows = visible.slice(-cap);
    const opening = logOpening || !list.firstElementChild;
    logOpening = false;
    //: A redraw while the window is still filling (the stream's first record) keeps the rows drawn so far, not the whole window.
    const drawn = logWidening ? list.querySelectorAll(":scope > li:not(.log-earlier)").length : 0;
    const sig = logRowSignature();
    if (!opening && !logWidening && appendLogRows(list, windowRows, sig, visible.length > cap ? Math.min(LOG_WINDOW, visible.length - cap) : 0, cap)) {
      ++logWidenToken;
      renderLogSharedUI(visible.length);
      if (shouldStick) scrollLogToBottom();
      return;
    }
    list.replaceChildren();
    if (visible.length > cap) list.appendChild(earlierLogRow(list, cap, Math.min(LOG_WINDOW, visible.length - cap)));
    // **Deliberately not `renderIncrementally`, unlike every other list here.**
    // Two reasons, and the second is the disqualifying one. This list is already
    // bounded, `MAX_LOG_ROWS` (1000) is a real cap, not an unbounded notebook , 
    // so the problem the incremental renderer solves is one the cap has already
    // solved. And the log's "follow" mode scrolls to the *newest* row, which
    // sits at the end: a renderer that paints the first chunk and fills in
    // towards the end as you scroll would leave follow mode scrolling to the
    // bottom of whatever happened to be painted, not to the newest line. Making
    // this incremental would mean inverting the window, which is a different
    // mechanism built to fix a cost that is already capped. (What `widenLogList` does is that inversion, on the
    // first draw only: the newest rows first, the older ones above in idle chunks.)
    const token = ++logWidenToken;
    const partial = opening && !list.dataset.window ? LOG_FIRST_ROWS : logWidening ? drawn : windowRows.length;
    const first = Math.min(Math.max(partial, LOG_FIRST_ROWS), windowRows.length);
    logWidening = first < windowRows.length;
    for (const record of windowRows.slice(windowRows.length - first)) list.appendChild(cachedLogNode(record, "row", sig, logRow));

    renderLogSharedUI(visible.length);
    if (shouldStick) scrollLogToBottom();
    if (first < windowRows.length) widenLogList(list, windowRows.slice(0, windowRows.length - first), sig, token, shouldStick);
  }

  //: Older rows go in above, a chunk per idle slice; the one layout read per chunk is of that chunk only (the rest is laid out),
  //: and it keeps the reader's place. A newer draw (`logWidenToken`) ends this one, having drawn the whole window itself.
  function widenLogList(list, older, sig, token, pinned) {
    const step = () => {
      if (token !== logWidenToken) return;
      const chunk = older.splice(Math.max(0, older.length - LOG_CHUNK_ROWS));
      const head = list.firstElementChild;
      const anchor = head?.classList.contains("log-earlier") ? head.nextSibling : head;
      const before = list.scrollHeight;
      const top = list.scrollTop;
      const fragment = document.createDocumentFragment();
      for (const record of chunk) fragment.appendChild(cachedLogNode(record, "row", sig, logRow));
      list.insertBefore(fragment, anchor);
      if (pinned) list.scrollTop = top + list.scrollHeight - before;
      if (older.length) schedule();
      else logWidening = false;
    };
    const schedule = () => (window.requestIdleCallback ? requestIdleCallback(step, { timeout: 400 }) : setTimeout(step, 50));
    schedule();
  }

  // One line the way it would print to a real console: "HH:MM:SS LEVEL   logger
  //, message", level padded like uvicorn's own default formatter pads
  // "INFO:"/"WARNING:"/"ERROR:" so a column of mixed levels still lines up.
  function logTerminalParts(record) {
    const when = new Date(record.time).toLocaleTimeString(undefined, clockOptions());
    const level = `${record.level}:`.padEnd(9);
    const body = record.logger ? `${record.logger}: ${record.message}` : record.message;
    return [`${when} ${level}`, body];
  }

  function logTerminalRow(record) {
    const line = document.createElement("div");
    line.className = "log-term-line";
    const rank = logLevelRank(record.level);
    if (rank >= 3) line.classList.add("is-error");
    else if (rank === 2) line.classList.add("is-warn");
    // Two cells, so a long message wraps under where the message starts, not
    // under the time (owner, 2026-10-12).
    const [lead, body] = logTerminalParts(record);
    const head = document.createElement("span");
    head.className = "log-term-head";
    head.textContent = lead;
    const text = document.createElement("span");
    text.className = "log-term-body";
    text.textContent = body;
    line.append(head, text);
    return line;
  }

  // A real terminal never folds a traceback behind a click, so this view
  // doesn't either: every line prints, indented, right under the record that
  // raised it. That is the one real advantage this view has over List, not
  // just a different coat of paint on the same data.
  function logTerminalTraceRow(record) {
    const trace = document.createElement("div");
    trace.className = "log-term-trace";
    trace.textContent = record.trace;
    return trace;
  }

  function renderLogTerminal() {
    const el = $("log-terminal");
    const shouldStick = $("log-follow").checked && logFollowPinned;
    const visible = logRecords.filter(logMatchesFilters);

    const sig = logRowSignature();
    const nodes = [];
    for (const record of visible) {
      nodes.push(cachedLogNode(record, "line", sig, logTerminalRow));
      if (record.trace) nodes.push(cachedLogNode(record, "trace", sig, logTerminalTraceRow));
    }
    if (!appendLogNodes(el, Array.from(el.children), nodes)) el.replaceChildren(...nodes);

    renderLogSharedUI(visible.length);
    if (shouldStick) scrollLogToBottom();
  }

  //: What the badge's menu says for each state, and its one row.
  const LOG_LIVE_MENU = {
    live: ["New records show here as they happen.", "ph:pause Pause live updates"],
    paused: ["Paused. New records are kept and show when you resume.", "ph:play Resume live updates"],
    offline: ["The app stopped answering. Trying again every two seconds.", "ph:arrow-clockwise Try again now"],
    connecting: ["Connecting to the log.", "ph:pause Pause live updates"],
  };

  function setLogLive(state, detail) {
    //: Not built until Logs is visited (L675); its markup starts paused.
    const pill = document.getElementById("log-live");
    if (!pill) return;
    setLabel(pill, detail);
    pill.dataset.state = state;
    const [note, act] = LOG_LIVE_MENU[state];
    $("log-live-note").textContent = note;
    setLabel($("log-live-toggle"), act);
  }

  //: Pausing closes the stream; the cursor stays, so resuming reads what was missed. The browser's own
  //: records keep arriving in `logRecords`, and `renderActiveLogView.soon` leaves them undrawn while paused.
  //: (wired beside the console's other controls, settings-controls-appearance.js)
  renderLogs.toggleLive = () => {
    $("log-live-menu").open = false;
    const state = $("log-live").dataset.state;
    if (state === "live" || state === "connecting") {
      stopLogStream();
      setLogLive("paused", "ph:pause paused");
      return;
    }
    renderActiveLogView();
    startLogStream();
  };

  // NDJSON over fetch rather than an EventSource, for one blunt reason:
  // EventSource cannot set request headers, and this app authenticates with
  // X-Auth-Token. The usual workaround is to put the token in the query string,
  // which would write it into the very log this stream is serving.
  async function startLogStream() {
    stopLogStream();
    const controller = new AbortController();
    logStreamAbort = controller;
    setLogLive("connecting", "connecting…");
    try {
      // `api.stream` (F5), silent: a refusal throws into the reconnect below.
      const response = await api.stream(`/logs/stream?after=${logStreamCursor}`, {
        silent: true,
        signal: controller.signal,
      });
      if (!response.body) throw new Error("stream failed");
      setLogLive("live", "ph:broadcast live");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffered = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffered += decoder.decode(value, { stream: true });
        const lines = buffered.split("\n");
        buffered = lines.pop();
        for (const line of lines) {
          if (!line.trim()) continue;
          let event;
          try {
            event = JSON.parse(line);
          } catch {
            continue; // a torn line is not worth dropping the stream over
          }
          if (event.type === "open") {
            logStreamCursor = Math.max(logStreamCursor, event.cursor || 0);
          } else if (event.type === "record") {
            logStreamCursor = event.record.seq || logStreamCursor;
            logRecords.push(serverLogRecord(event.record));
            bumpLogErrorBadge(event.record);
            sortLogRecords();
            if (logScreenOpen) renderActiveLogView.soon();
          } else if (event.type === "ping") {
            logStreamCursor = event.cursor || logStreamCursor;
          } else if (event.type === "reconnect") {
            break; // the server handed back; reconnect below picks up the cursor
          }
        }
      }
    } catch (error) {
      if (controller.signal.aborted) return; // we closed it on purpose
      setLogLive("offline", "reconnecting…");
    }
    if (controller.signal.aborted) return;
    // Reconnect while the screen is open. The cursor means the gap is closed on
    // the way back rather than left as a hole in the middle of the log.
    if (logScreenOpen) {
      logStreamRetry = setTimeout(startLogStream, 2000);
    } else {
      setLogLive("paused", "ph:pause paused");
    }
  }

  function stopLogStream() {
    if (logStreamRetry) {
      clearTimeout(logStreamRetry);
      logStreamRetry = null;
    }
    if (logStreamAbort) {
      logStreamAbort.abort();
      logStreamAbort = null;
    }
  }

  async function renderLogs() {
    logScreenOpen = true;
    logErrorsSinceOpened = 0;
    renderLogErrorBadge();

    //: The first open has an empty list and a fetch ahead of it; a reopen finds
    //: its rows already there and `showSkeletons` leaves them alone.
    showSkeletons($("log-list"), 4, "li");
    const [records, stats] = await Promise.all([
      apiJson("/logs?limit=500").catch(() => null),
      apiJson("/logs/stats?limit=500").catch(() => null),
    ]);
    clearSkeletons($("log-list"));
    if (!records) {
      const note = $("logs-dropped");
      setLabel(note, "ph:warning Couldn't load the server log. The records from this browser are shown.");
      note.classList.remove("hidden");
    }
    const served = records || [];
    logStreamCursor = served.length ? served[served.length - 1].seq || 0 : 0;
    logRecords = [...served.map(serverLogRecord), ...browserLogRecords()];
    sortLogRecords();
    renderLogGap(stats);
    logOpening = true;
    renderActiveLogView();
    scrollLogToBottom();
    logFollowPinned = true;
    startLogStream();
  }

  // Leaving the screen closes the connection. A stream held open by a tab
  // nobody is looking at is the kind of thing that is invisible until it is a
  // hundred of them.
  function closeLogs() {
    logScreenOpen = false;
    stopLogStream();
    //: A draw still due is dropped: up to 500 rows laid out behind the closed window (24ms forced at 4x). Opening Logs draws them.
    clearTimeout(renderActiveLogView.frame);
    renderActiveLogView.frame = 0;
    // Said here rather than left to the stream's own exit path: a deliberate
    // abort returns early from there, so the pill would still read "● live"
    // with nothing behind it, a status that lies is worse than none.
    setLogLive("paused", "ph:pause paused");
  }

  // The button copies what is ON SCREEN, not the whole buffer, so it has to say
  // which. "Copy all" while a filter hides 400 records is a promise it does not
  // keep: and the reader would not find out until they pasted it.
  function renderCopyLogsLabel() {
    const button = $("logs-copy");
    if (!button) return;
    const shown = logRecords.filter(logMatchesFilters).length;
    const filtering = shown !== logRecords.length;
    //: `setLabel`, not `textContent`: this is a row in the Logs dock's kebab
    //: now, so the label carries an icon, and writing the text directly would
    //: delete it the first time a filter changed. The same trap the Support
    //: bundle button was already in (it restored `textContent` after a run and
    //: dropped its own icon), fixed the same way.
    setLabel(button, filtering ? `ph:copy Copy ${shown} shown` : "ph:copy Copy all");
    button.title = filtering
      ? "Copies only the shown records"
      : "Copies every record, tracebacks too";
  }

  // Jump straight from "something failed while I was elsewhere" to the failures
  // themselves. The badge is the only place an error announces itself, so it
  // should also be the way to reach one.
  async function clearLogs() {
    const source = $("log-source").value;
    if (source !== "browser") {
      //: Said when it fails (audit 2026-10-05, FE-12).
      const cleared = await api("/logs", { method: "DELETE" }).then(
        () => true,
        (error) => {
          toast(error.message || voiceLine("failed", "clear the server log"), true);
          return false;
        }
      );
      if (!cleared) return;
    }
    if (source !== "server") {
      browserLogs.length = 0;
    }
    logRecords = [];
    await renderLogs();
  }

  // The bundle is built server-side and downloaded straight to disk. Nothing is
  // transmitted anywhere: that is the whole difference between this and the
  // crash reporting the roadmap turned down.
  Object.assign(window, { activeLogContainer, clearLogs, closeLogs, logMatchesFilters, logRecordText, renderLogList, renderLogTerminal, renderLogs, scrollLogToBottom });
})();
