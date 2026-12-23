// read-acts.js: what a person can do in a document's Read view besides ticking (read-tasks.js): fold a section, double-click
// to edit exactly there, press a date, run a code block; and the line that says where they were (L-documents-3256).
// Lazy (`lazyScript`): asked for by the first Read draw, or by opening a document with a kept place.
(() => {
  const isShelved = () => Boolean(currentDoc?.archived_at || currentDoc?.binned);
  const HEADING = /\bmd-h([1-6])\b/;
  const levelOf = (el) => Number(HEADING.exec(el.className)?.[1] || 0);
  const isHeading = (el) => levelOf(el) > 0 && !el.classList.contains("doc-preview-title");

  // --- fold a section --------------------------------------------------------
  //: Kept with the document's place, past a reload, as numbers of the heading's level and words: never the words.
  const folded = () => new Set(docRememberPosition.store.read()[currentDoc?.id]?.folds);
  const foldKey = (heading) => Array.from(`${levelOf(heading)} ${heading.textContent.trim()}`).reduce((sum, c) => (Math.imul(sum, 31) + c.codePointAt(0)) | 0, 0);

  function fold(keys, shut) {
    const map = docRememberPosition.store.read();
    const kept = (map[currentDoc.id] ||= {});
    const set = new Set(kept.folds);
    for (const key of keys) set[shut ? "add" : "delete"](key);
    kept.folds = set.size ? [...set] : undefined;
    kept.at = Date.now();
    docRememberPosition.store.write(map);
  }

  function sectionOf(heading) {
    const out = [];
    for (let el = heading.nextElementSibling; el && !(isHeading(el) && levelOf(el) <= levelOf(heading)) && !el.classList.contains("md-footnotes"); el = el.nextElementSibling) out.push(el);
    return out;
  }

  function paintFolds(preview) {
    const shut = folded();
    for (const el of preview.querySelectorAll(":scope > .read-away")) el.classList.remove("read-away");
    for (const button of preview.querySelectorAll(":scope > * > .read-fold")) {
      const heading = button.parentElement;
      const isShut = shut.has(foldKey(heading));
      button.setAttribute("aria-expanded", String(!isShut));
      heading.classList.toggle("read-shut", isShut);
      if (isShut) for (const el of sectionOf(heading)) el.classList.add("read-away");
    }
  }

  function wireFolds(preview) {
    for (const heading of [...preview.children].filter(isHeading)) {
      if (!sectionOf(heading).length) continue;
      const name = heading.textContent.trim();
      const button = smallButton("ph:caret-down", "Fold or open this section", () => {
        const key = foldKey(heading);
        fold([key], !folded().has(key));
        paintFolds(preview);
      });
      button.classList.add("read-fold");
      button.setAttribute("aria-label", `Section: ${name}`);
      heading.prepend(button);
    }
    paintFolds(preview);
  }

  //: A place asked for by name (the outline, a search hit, "Continue at") opens the folds it is under.
  function show(block) {
    const preview = $("doc-preview");
    const over = [...preview.querySelectorAll(":scope > .read-shut")].filter((heading) => sectionOf(heading).includes(block));
    if (over.length) fold(over.map(foldKey), false);
    paintFolds(preview);
  }

  // --- double-click to edit exactly there --------------------------------------
  //: The offset in `source` of the `nth` (from 0) time `word` is written in it, or its first line's start.
  function wordAt(source, word, nth) {
    let at = -1;
    for (let i = 0; word && i <= nth; i += 1) {
      const next = source.indexOf(word, at + 1);
      if (next < 0) break;
      at = next;
    }
    return Math.max(0, at);
  }

  const NOT_WORDS = "a, button, input, select, textarea, summary, iframe, svg, canvas, .code-bar, .chip, .read-run, .doc-props, .note-embed, .doc-embed-host";
  function editThere(event) {
    const preview = $("doc-preview");
    if (docView !== "rendered" || isShelved() || docFileType().ext === "mmd" || !(event.target instanceof Element) || event.target.closest(NOT_WORDS)) return;
    const block = event.target.closest("[data-src-line]");
    if (!block || !preview.contains(block)) return;
    const line = Number(block.dataset.srcLine) - docPreviewLineShift;
    const lines = docText().split("\n");
    if (line < 0 || line >= lines.length) return;
    const after = [...preview.querySelectorAll("[data-src-line]")].map((el) => Number(el.dataset.srcLine) - docPreviewLineShift).filter((n) => n > line);
    const source = lines.slice(line, Math.min(...after, lines.length)).join("\n");
    const picked = getSelection();
    const word = picked?.rangeCount && block.contains(picked.anchorNode) ? picked.toString().trim() : "";
    let nth = 0;
    if (word) {
      const before = document.createRange();
      before.setStart(block, 0);
      before.setEnd(picked.getRangeAt(0).startContainer, picked.getRangeAt(0).startOffset);
      nth = before.toString().split(word).length - 1;
    }
    const at = lines.slice(0, line).reduce((sum, each) => sum + each.length + 1, 0) + wordAt(source, word, nth);
    const y = event.clientY - preview.getBoundingClientRect().top;
    setDocView(lastEditView || "live");
    //: The line stays under the pointer: the words a person pressed are where they were.
    afterFrames(() => {
      const box = docSurface();
      box.focus();
      box.setSelectionRange(at, at);
      if (docCmView && window.CM6) docCmView.dispatch({ effects: window.CM6.view.EditorView.scrollIntoView(at, { y: "start", yMargin: Math.max(12, y - 12) }) });
    }, 2);
  }

  // --- press a date ------------------------------------------------------------
  const MONTH = "(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)";
  const ORDINAL = "(\\d{1,2})(?:st|nd|rd|th)?";
  //: In figures year first, or in words with a capital month ("30 December", "Dec 24, 2026"); 4/5 is two days, so no.
  const DATE = new RegExp(`\\b(?:(\\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\\d|3[01]))|(?:${ORDINAL}(?: of)? ${MONTH}|${MONTH} ${ORDINAL})\\b(?:,? (\\d{4})\\b)?)\\b`, "g");
  //: A match as YYYY-MM-DD; with no year, the one nearest today; "" for a day that month has not got.
  function dayKey([, iso, day, month, first, second, year], now = new Date()) {
    if (iso) return iso;
    const at = "janfebmaraprmayjunjulaugsepoctnovdec".indexOf((month || first).slice(0, 3).toLowerCase()) / 3;
    const date = Number(day || second);
    const days = (year ? [Number(year)] : [-1, 0, 1].map((step) => now.getFullYear() + step))
      .map((y) => new Date(y, at, date))
      .filter((d) => d.getDate() === date);
    const near = days.sort((a, b) => Math.abs(a - now) - Math.abs(b - now))[0];
    return near ? `${near.getFullYear()}-${String(at + 1).padStart(2, "0")}-${String(date).padStart(2, "0")}` : "";
  }
  const dayOf = (key) => new Date(`${key}T09:00:00`);
  async function remindOn(key, said) {
    const answer = await promptDialog(`Remind me on ${dayOf(key).toLocaleDateString(undefined, { day: "numeric", month: "long" })}`, said.slice(0, 200), { confirmLabel: "Set reminder" });
    const text = String(typeof answer === "string" ? answer : answer?.text || "").trim();
    if (!text) return;
    await lazyScript("/js/shell-reminders-late.js");
    addReminder(text, `${key}T${presetDate.time()}`, null, { documentId: currentDoc?.id }).catch((error) => toast(error.message, true));
  }

  function wireDates(preview) {
    const texts = [];
    const walker = document.createTreeWalker(preview, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) if (walker.currentNode.data.search(DATE) >= 0 && !walker.currentNode.parentElement.closest(`${NOT_WORDS}, code, pre`)) texts.push(walker.currentNode);
    for (const node of texts) {
      for (const found of [...node.data.matchAll(DATE)].reverse()) {
        const [written] = found;
        const key = dayKey(found);
        if (!key) continue;
        const tail = node.splitText(found.index);
        tail.splitText(written.length);
        const button = Object.assign(document.createElement("button"), { type: "button", className: "read-date", textContent: written, title: "Open this day, or set a reminder" });
        button.setAttribute("aria-haspopup", "menu");
        button.addEventListener("click", () => {
          const box = button.getBoundingClientRect();
          const said = (button.closest("li, p, td, h3, h4, h5, h6")?.textContent || "").replace(written, "").replace(/\s+/g, " ").trim();
          const items = [{ label: "ph:calendar-dot Open this day's page", run: () => openDayPage(key) }];
          if (dayOf(key) > new Date()) items.push({ label: "ph:alarm Remind me that day", run: () => remindOn(key, said) });
          openMenuAtPoint(items, key, box.left, box.bottom + 4, button);
        });
        tail.replaceWith(button);
      }
    }
  }

  // --- run a code block --------------------------------------------------------
  //: The code documents' own sandbox and languages (run-core.js, api/run_sandbox.py): another origin, no network, none of
  //: the notebook. A kind that draws a page shows it under the block until Stop; `input()` gets a line to type in the
  //: output. Ten seconds of running, as there.
  const RUNS = new Set(["js", "ts", "sql", "py", "html", "css", "svg"]);
  const ROWS = 200;
  const SECONDS = 10;

  function runner(block, ext, source) {
    const out = block.querySelector(":scope > .read-run") || block.appendChild(Object.assign(document.createElement("div"), { className: "read-run" }));
    out.setAttribute("role", "log");
    out.setAttribute("aria-label", "Output");
    out.replaceChildren();
    let busy = null;
    const row = (level, text) => {
      busy?.remove();
      busy = null;
      if (out.childElementCount >= ROWS) return;
      out.append(Object.assign(document.createElement("div"), { className: `read-run-row is-${level}`, textContent: out.childElementCount === ROWS - 1 ? "The rest is not shown." : text }));
    };
    const run = { frame: null, timer: 0, ended: null, shows: false };
    //: A line for `input()`, where the prompt is: Enter sends it, Escape sends none (`docRunAsk`'s answer).
    const ask = (prompt) => {
      clearTimeout(run.timer);
      busy?.remove();
      const label = Object.assign(document.createElement("label"), { className: "read-run-row read-run-ask", textContent: prompt.slice(0, 400) });
      const field = Object.assign(document.createElement("input"), { type: "text", spellcheck: false });
      field.setAttribute("aria-label", prompt.trim() ? `Input: ${prompt.trim().slice(0, 80)}` : "Input for input()");
      const answer = (line) => {
        if (!run.frame || !label.isConnected) return;
        label.replaceChildren(`${prompt.slice(0, 400)}${line ?? ""}`);
        run.frame.contentWindow.postMessage({ type: "reply", mmRun: 1, value: { line } }, "*");
        arm();
      };
      field.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== "Escape") return;
        event.preventDefault();
        event.stopPropagation();
        answer(event.key === "Enter" ? field.value : null);
      });
      label.append(field);
      out.append(label);
      field.focus();
    };
    const heard = (event) => {
      if (!run.frame || event.source !== run.frame.contentWindow) return;
      const data = event.data && typeof event.data === "object" ? event.data : {};
      if (data.t === "ready") run.frame.contentWindow.postMessage(run.message, "*");
      else if (data.t === "started") arm();
      else if (data.t === "log") (row(/^(error|warn|info)$/.test(data.level) ? data.level : "log", String(data.text ?? "")), data.uncaught && run.stop());
      else if (data.t === "table") for (const cells of [data.columns, ...(data.rows || [])]) row("log", (cells || []).join("\t"));
      else if (data.t === "input") ask(String(data.prompt || ""));
      else if (data.t === "idle" || (data.t === "done" && !(data.pending > 0))) run.shows ? (clearTimeout(run.timer), busy?.remove()) : run.stop();
    };
    const arm = (seconds = SECONDS) => {
      clearTimeout(run.timer);
      run.timer = setTimeout(() => (row("info", `Stopped after ${seconds} seconds.`), run.stop()), seconds * 1000);
    };
    run.stop = () => {
      clearTimeout(run.timer);
      busy?.remove();
      busy = null;
      window.removeEventListener("message", heard);
      run.frame?.remove();
      run.frame = null;
      for (const field of out.querySelectorAll("input")) field.remove();
      if (!out.childElementCount && !run.shows) row("info", "Finished. Nothing was printed.");
      run.ended?.();
      run.ended = null;
    };
    run.start = async () => {
      row("info", "Running…");
      busy = out.lastElementChild;
      try {
        if (!(await ensureModule("run"))) throw new Error("The runner did not load. Check the connection to the app and run again.");
        const ready = await runPrepare({ ext, source, lineOffset: 0, path: "", stdin: "" });
        if (ready.page === "python" && !(await docRunPythonReady())) {
          row("info", "Running Python needs the Python runner.");
          docRunOfferPython(out);
          return run.stop();
        }
        if (!run.ended) return;
        run.message = { ...ready.message, type: "run", mmRun: 1 };
        run.shows = ready.shows;
        run.frame = Object.assign(document.createElement("iframe"), { className: `read-run-frame${run.shows ? " is-page" : ""}`, title: run.shows ? "The page this code draws" : "Runs this code" });
        run.frame.setAttribute("sandbox", "allow-scripts");
        if (!run.shows) (run.frame.tabIndex = -1), run.frame.setAttribute("aria-hidden", "true");
        window.addEventListener("message", heard);
        run.frame.src = ready.page === "python" ? DOC_RUN_SANDBOX_PY_URL : DOC_RUN_SANDBOX_URL;
        block.append(run.frame);
        arm(ready.page === "python" ? 60 : SECONDS);
      } catch (error) {
        row("error", String(error?.message || error));
        run.stop();
      }
    };
    return run;
  }

  function wireRuns(preview) {
    for (const block of preview.querySelectorAll(".code-block:not(.md-table-block)")) {
      const code = block.querySelector(":scope > pre > code");
      const ext = code && docPairInput.fenceExt(code.dataset.lang);
      if (!RUNS.has(ext)) continue;
      let run = null;
      const say = () => {
        const shown = docRunSyncAvailability.shown[ext];
        setLabel(button, run ? "ph:stop Stop" : `ph:play ${shown?.word || "Run"}`);
        button.title = run ? "Stop this code" : shown?.title.replace("file", "block") || "Run in a sandbox, output below";
      };
      const button = smallButton("ph:play Run", "", () => {
        if (run) return run.stop();
        run = runner(block, ext, code.textContent);
        run.ended = () => ((run = null), say());
        say();
        run.start();
      });
      button.classList.add("code-copy", "read-run-go");
      say();
      //: The card head's order: the icon-only ones first, then words (DESIGN.md, code card).
      const bar = block.querySelector(".code-actions");
      bar?.insertBefore(button, bar.querySelector(":scope > button:not(.icon-only)"));
    }
  }

  // --- where you were ------------------------------------------------------------
  //: The editor's own places (`docRememberPosition.store`, sixty documents), with Read's line beside the editor's offsets. Only
  //: a number is kept, never words; a lock's purge drops both. `hushed` is the place whose line was closed: it is not
  //: offered again until the place changes.
  const store = docRememberPosition.store;
  let timer = 0;
  function remember() {
    clearTimeout(timer);
    timer = 0;
    const preview = $("doc-preview");
    if (docView !== "rendered" || !currentDoc?.id || !preview.clientHeight) return;
    const room = preview.scrollHeight - preview.clientHeight;
    //: The first screen is no place, and a glance at the top does not lose the one that was kept. The end is: it was read.
    if (preview.scrollTop <= preview.clientHeight) return;
    const map = store.read();
    const kept = map[currentDoc.id] || {};
    if (room - preview.scrollTop < 40) delete kept.read;
    else kept.read = renderDocCrumbs.read.line();
    kept.at = Date.now();
    map[currentDoc.id] = kept;
    store.write(map);
  }

  function hush(id, place) {
    const map = store.read();
    if (map[id]) (map[id].hushed = place), store.write(map);
  }

  let line = null;
  document.addEventListener("doc-shown", () => closeLine());
  function closeLine() {
    line?.remove();
    line = null;
  }

  //: One quiet line at the pane's foot: words, one action, a close. It goes when the reader scrolls, or after eight seconds
  //: that stop while it is pointed at or holds the focus. It never moves the page.
  function offer({ words, label, act, scroller, id, place }) {
    closeLine();
    const box = document.createElement("div");
    box.className = `read-place${docView === "rendered" ? " in-read" : ""}`;
    box.setAttribute("role", "status");
    if (words) box.append(Object.assign(document.createElement("span"), { className: "muted", textContent: words }));
    const go = smallButton(label, "", () => (closeLine(), hush(id, place), act()));
    go.title = go.textContent.trim();
    box.append(go, smallButton("ph:x", "Close", () => (closeLine(), hush(id, place))));
    box.addEventListener("keydown", (event) => event.key === "Escape" && (event.stopPropagation(), closeLine(), hush(id, place)));
    line = box;
    //: Before the page, so Tab comes to it before the page's own links and boxes; and it waits for a reader on the keyboard,
    //: who needs longer than eight seconds to reach it.
    $("doc-panes").prepend(box);
    const held = () => box.matches(":hover, :focus-within") || (docView === "rendered" && document.querySelector(":focus-visible"));
    const rest = () => setTimeout(() => line === box && (held() ? rest() : closeLine()), 8000);
    rest();
    //: The editor settles its restored place over a few frames; that is not the reader scrolling.
    setTimeout(() => {
      const from = scroller.scrollTop;
      const moved = () => {
        if (line === box && Math.abs(scroller.scrollTop - from) < 24) return;
        scroller.removeEventListener("scroll", moved);
        if (line === box) closeLine();
      };
      scroller.addEventListener("scroll", moved, { passive: true });
    }, 600);
  }

  function offerPlace(id) {
    if (currentDoc?.id !== id) return;
    closeLine();
    const kept = store.read()[id];
    if (!kept) return;
    if (docView === "rendered") {
      const { read } = renderDocCrumbs;
      const preview = $("doc-preview");
      const blocks = read.blocks();
      const block = kept.read > 0 && kept.hushed !== kept.read ? blocks.filter((each) => read.lineOf(each) <= kept.read).pop() : null;
      if (!block || preview.scrollTop > 24 || block.getBoundingClientRect().top - preview.getBoundingClientRect().top <= preview.clientHeight) return;
      const heading = blocks.slice(0, blocks.indexOf(block) + 1).filter(isHeading).pop();
      const label = `ph:arrow-down Continue ${heading ? `at ${heading.textContent.trim()}` : "where you left off"}`;
      return offer({ label, act: () => read.go(kept.read), scroller: preview, id, place: kept.read });
    }
    const scroller = docCmView?.scrollDOM;
    if (!scroller || kept.hushed === kept.top || scroller.scrollTop <= scroller.clientHeight) return;
    offer({ words: "Back where you were.", label: "ph:arrow-up Go to top", act: () => scroller.scrollTo({ top: 0 }), scroller, id, place: kept.top });
  }

  // --- a document that is put away ---------------------------------------------------
  //: Archived, or binned under an open window (the server says so by refusing a save): read, not written. Said above the
  //: page with the way back, and the editor takes no keys: words typed there were refused and stood as "Not saved".
  let lock = null;
  function freeze(on) {
    const CM = window.CM6;
    $("doc-title").disabled = on;
    $("doc-toolbar").inert = on;
    $("doc-content").readOnly = on;
    if (!docCmView || !CM) return;
    lock ||= new CM.state.Compartment();
    //: `readOnly` stops the keyboard alone: a Live box, the spelling menu and a table's tools write by dispatch, and their
    //: change was kept and saved on Unarchive. Only the saved text itself, or another document's, may be put in.
    const saved = (tr) => !isShelved() || tr.newDoc.eq(CM.state.Text.of((currentDoc.content || "").split(/\r\n?|\n/)));
    const rule = on ? [CM.state.EditorState.readOnly.of(true), CM.view.EditorView.editable.of(false), CM.state.EditorState.changeFilter.of(saved)] : [];
    const here = lock.get(docCmView.state) !== undefined;
    if (on || here) docCmView.dispatch({ effects: here ? lock.reconfigure(rule) : CM.state.StateEffect.appendConfig.of(lock.of(rule)) });
  }

  function shelfLine() {
    $("doc-shelved-note")?.remove();
    freeze(isShelved());
    if (!isShelved()) return;
    const { id, binned } = currentDoc;
    const [words, act, title, back, again, said, did] = binned
      ? ["ph:trash This document is in the bin, so it is read-only.", "Restore", "Take it out of the bin", [`/documents/${id}/restore`, "POST"], [`/documents/${id}`, "DELETE"], "Restored a document", "Restored"]
      : ["ph:archive This document is archived, so it is read-only.", "Unarchive", "Put it back with your documents", [`/documents/${id}/unarchive`, "PUT"], [`/documents/${id}/archive`, "PUT"], "Unarchived a document", "Unarchived"];
    const note = Object.assign(document.createElement("p"), { className: "notice" });
    note.id = "doc-shelved-note";
    note.setAttribute("role", "status");
    const line = document.createElement("span");
    setLabel(line, words);
    note.append(line, smallButton(act, title, async () => {
      try {
        await apiJson(back[0], { method: back[1] });
      } catch (error) {
        return toast(error.message, true);
      }
      pushRoutePairUndo(said, again, back, () => loadDocuments());
      toast(voiceLine("done", did));
      if (currentDoc?.id !== id) return;
      settle({ archived_at: null, binned: false });
      //: What was typed before it was put away, and refused since.
      if (docDirty) saveDocument({ silent: true });
      loadDocuments(id);
    }));
    $("doc-panes").before(note);
  }

  function settle(state) {
    Object.assign(currentDoc, state);
    shelfLine();
    renderDocPreview();
  }

  //: The server's word on the open document, after it refused a save or this window came back into view.
  async function recheck() {
    const id = currentDoc?.id;
    if (!id) return;
    const fresh = await apiJson(`/documents/${id}`, { silent: true }).catch((error) => (error.status === 404 ? { binned: true } : null));
    if (!fresh || currentDoc?.id !== id) return;
    const state = { archived_at: fresh.archived_at || null, binned: Boolean(fresh.binned) };
    if (Boolean(state.archived_at || state.binned) !== isShelved()) settle(state);
  }

  let wired = false;
  function wire(preview) {
    if (!wired) {
      wired = true;
      preview.addEventListener("dblclick", editThere);
      const soon = () => (timer ||= setTimeout(remember, 600));
      preview.addEventListener("scroll", soon, { passive: true });
      soon(); //: a page scrolled while this file was still loading has a place too
      window.addEventListener("pagehide", remember);
    }
    if (docFileType().ext === "mmd" || preview.querySelector(".read-fold")) return;
    wireFolds(preview);
    wireDates(preview);
    wireRuns(preview);
  }

  renderMarkdown.acts = { wire, show, remember, offerPlace, shelfLine, recheck, wordAt };
})();
