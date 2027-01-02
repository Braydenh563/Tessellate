// Import from another app: Notion, Obsidian, Evernote, Apple Notes and a
// Tessellate notebook folder (WORLD_CLASS_PLAN H6, 5.7, row 25 and 25b).
// Settings, Import & export. Every import keeps a report, opened here
// (`openImportReport`) from the status line, the Activity panel and the
// Background jobs line.
// Loaded when that section opens (settings.js). The readers are
// entry/app_import.py behind `POST /import/app?source=`.
//
// Two steps, the recipe every multi-note import here follows (DESIGN.md,
// "Choosing files to bring in"; INBOX 1520, the owner): each button opens its
// picker, choosing shows the preview (`importPreview`: what will come in,
// every note a tick), and the press that follows runs it. The toast's Undo
// then bins exactly the notes it made (`undoImport`, settings-data.js).
// Importing the same export again makes nothing new: each note remembers
// where it came from, and the preview and the status line say how many were
// already here.

//: **The preview step** (audit 1031 S36). `rows` are `{key, title, snippet,
//: already}`; answers the keys the person left unticked, or null when they
//: closed it. A note already here starts unticked: the run would skip it.
(() => {
  //: The words of an import, and what each says of the rows ticked. A backup looked inside brings its own (`asks`).
  const importWords = (label, rows, more, moreHere = 0) => ({
    title: "Import preview",
    sub: `${notesAndBoards(rows.filter((row) => !row.board).length + more, rows.filter((row) => row.board).length)} from ${label}.`
      + (rows.length && rows.every((row) => row.already && !row.missing && !row.edited) ? "" : " Untick any you do not want."),
    verb: "Import", what: "note", stop: "Import nothing", off: false,
    //: Importing one already here would make nothing (the same files are one note, never a twin), so it cannot be ticked.
    locked: (row) => Boolean(row.already && !row.missing && !row.edited),
    count(ticked, query = "") {
      const changed = query.includes(UPDATE_OFF) ? 0 : rows.filter((row, at) => ticked[at] && row.edited).length;
      const mend = rows.filter((row, at) => ticked[at] && row.already && row.missing).length;
      const boards = rows.filter((row, at) => ticked[at] && row.board).length;
      const n = ticked.filter(Boolean).length + more - moreHere - boards;
      const back = mend ? ` ${nounCount(mend, "note")} already here ${mend === 1 ? "gets its" : "get their"} missing files.` : "";
      const over = changed ? ` ${nounCount(changed, "note")} here will be updated.` : "";
      const made = changed && n === mend + changed && !boards ? "" : `${notesAndBoards(n - mend - changed, boards)} will be imported.`;
      if (!n && rows.length && rows.every((row) => this.locked(row))) return "Everything here is already in your notes.";
      return `${made}${over}${back}`.trim() + (more > moreHere ? ` The ${more - moreHere} past the first ${rows.length} come too.` : "")
        + (moreHere ? ` ${moreHere} past the first ${rows.length} ${moreHere === 1 ? "is" : "are"} already here.` : "");
    },
    state: (row, query = "") => (row.edited ? (query.includes(UPDATE_OFF) ? "Changed in the files, so it comes in beside the one here. " : "Changed in the files: updates the note here, and its old words stay in History. ") : row.board ? `${row.already ? "Already here. " : ""}A canvas, which becomes a board: ${nounCount(row.items, "thing")} on it. ` : !row.already ? "" : row.missing ? `Already here, ${nounCount(row.missing, "file")} missing. ` : "Already here. "),
  });

  //: Read on a row that carries all its words (`asks.find`): they open under it, drawn at the first press.
  function readRow(row) {
    const whole = document.createElement("div");
    whole.className = "markdown-body import-read";
    whole.hidden = true;
    const button = smallButton("Read", `Read all of “${row.title || "Untitled"}”`, () => {
      whole.hidden = !whole.hidden;
      if (!whole.childNodes.length) renderMarkdown(whole, row.words);
      button.setAttribute("aria-expanded", String(!whole.hidden));
      setLabel(button, whole.hidden ? "Read" : "Close");
    });
    button.setAttribute("aria-expanded", "false");
    return [button, whole];
  }

  //: The words around what was looked for, for a row whose first ones do not hold it.
  function around(row, needle) {
    const words = (row.words || "").replace(/\s+/g, " ");
    const at = needle ? words.toLowerCase().indexOf(needle) : -1;
    if (at < 0) return plainText(row.snippet || "");
    const from = Math.max(0, at - 50);
    return `${from ? "…" : ""}${plainText(words.slice(from, at + needle.length + 90))}`;
  }

  //: The search over the rows (`asks.find` is its placeholder): `narrow(needle)` on each change.
  function findWell(placeholder, narrow) {
    const well = document.createElement("div");
    well.className = "search-field";
    const lens = document.createElement("i");
    lens.className = "ph ph-magnifying-glass search-field-icon";
    lens.setAttribute("aria-hidden", "true");
    const input = document.createElement("input");
    input.type = "search";
    input.className = "search-field-input";
    input.placeholder = placeholder;
    input.setAttribute("aria-label", placeholder);
    input.addEventListener("input", () => narrow(input.value.replace(/\s+/g, " ").trim().toLowerCase()));
    well.append(lens, input);
    return well;
  }

  const LOOSE_OFF = "&loose=0";
  const UPDATE_OFF = "&update=0";

  //: Resolves to the keys left unticked, or null when it was closed.
  function importPreview({ label, rows, more = 0, skipped = "", moreHere = 0, asks = importWords(label, rows, more, moreHere), choices = {}, loose = 0, looseNames = [], looseHere = 0, refused = [] }) {
    return new Promise((resolve) => {
      let answered = false;
      const answer = (value) => {
        if (answered) return;
        answered = true;
        resolve(value);
      };
      //: Each row's tick, read by Import and set by Select all; the boxes write it.
      const ticked = rows.map((row) => !row.already || row.missing > 0);
      if (asks.off) ticked.fill(false);
      const locked = (at) => Boolean(asks.locked?.(rows[at]));
      const boxes = [];
      //: What the search holds, and the rows it leaves: a tick stays while its row is out of sight.
      let needle = "";
      const hays = asks.find ? rows.map((row) => `${row.title}\n${row.words || row.snippet || ""}`.replace(/\s+/g, " ").toLowerCase()) : [];
      const shows = (at) => !needle || hays[at].includes(needle);
      const drawn = [];
      openSheet({
        label: asks.title,
        sub: asks.sub,
        name: "import-preview",
        onClose: () => answer(null),
        build: (card, close) => {
          card.classList.add("import-report-card", "import-preview-card");
          const summary = document.createElement("p");
          summary.className = "import-report-counts";
          summary.setAttribute("aria-live", "polite");
          const run = smallButton(`ph:check ${asks.verb}`, `Bring the ticked ${asks.what}s in`, () => {
            answer(rows.filter((row, at) => !ticked[at]).map((row) => row.key));
            close();
          }, false);
          run.classList.add("accent");
          const refresh = () => {
            const n = ticked.filter(Boolean).length + more - moreHere;
            const files = loose && !(choices.query || "").includes(LOOSE_OFF) ? loose : 0;
            summary.textContent = asks.count(ticked, choices.query);
            setLabel(run, [`ph:check ${asks.verb}`, n || (files ? nounCount(files, "file") : "")].filter(Boolean).join(" "));
            run.disabled = n + files === 0;
          };
          const all = (on) => () => {
            for (let at = 0; at < rows.length; at += 1) if ((!needle || shows(at)) && !locked(at)) ticked[at] = on;
            boxes.forEach((box, at) => { box.checked = ticked[at]; });
            refresh();
          };
          const tools = document.createElement("div");
          tools.className = "row import-report-tools";
          tools.append(
            smallButton("Select all", `Tick every ${asks.what}`, all(true)),
            smallButton("Select none", `Untick every ${asks.what}`, all(false)),
          );
          //: A switch that starts on; off, its word goes along with the import (`choices.query`).
          const choice = (words, off) => {
            const line = document.createElement("label");
            line.className = "row align-center checkbox-label small";
            const box = document.createElement("input");
            box.type = "checkbox";
            box.checked = true;
            box.addEventListener("change", () => {
              choices.query = (choices.query || "").replace(off, "") + (box.checked ? "" : off);
              for (const say of drawn) say();
              refresh();
            });
            line.append(box, words);
            tools.append(line);
          };
          //: The folders the notes were kept in are their categories unless this is off (L-general-4632).
          if (rows.some((row) => row.folder)) choice("Use folder names as categories", "&folders=0");
          if (loose) choice(`Add ${loose === 1 ? "the file" : `the ${loose} files`} no note shows to the Library`, LOOSE_OFF);
          if (rows.some((row) => row.edited)) choice("Update the notes here from the changed pages", UPDATE_OFF);
          const list = document.createElement("ul");
          list.className = "entry-list import-report-list";
          const item = (row, at) => {
            const li = document.createElement("li");
            const tick = document.createElement("label");
            //: Not `.checkbox-label`: that is the switch, and its knob was drawn inside the list's own tick box.
            tick.className = "row align-center small";
            const box = document.createElement("input");
            box.type = "checkbox";
            box.checked = ticked[at];
            box.disabled = locked(at);
            box.addEventListener("change", () => {
              ticked[at] = box.checked;
              refresh();
            });
            boxes.push(box);
            const name = document.createElement("strong");
            name.textContent = row.title || "Untitled";
            tick.append(box, name);
            const detail = document.createElement("p");
            detail.className = "muted task-detail";
            const say = () => {
              li.hidden = !shows(at);
              detail.textContent = asks.state(row, choices.query) + [row.folder, around(row, needle)].filter(Boolean).join(": ");
            };
            say();
            drawn.push(say);
            const [read, whole] = row.words ? readRow(row) : [];
            const top = document.createElement("div");
            top.className = "row space-between";
            top.append(tick, ...(read ? [read] : []));
            li.append(top, detail, ...(whole ? [whole] : []));
            return li;
          };
          const none = document.createElement("p");
          none.className = "muted small";
          none.setAttribute("role", "status");
          const narrow = (typed) => {
            needle = typed;
            for (const say of drawn) say();
            const left = hays.filter((_, at) => shows(at)).length;
            none.textContent = !needle ? "" : left ? `${left} of ${rows.length} shown.` : `Nothing here says “${typed}”.`;
          };
          //: A screenful now and the rest a hundred a task: a thousand rows built
          //: at once were one long task of 125 to 229 ms idle, 1.1 s on a loaded
          //: host (L-world-class-870). The ticks live in `ticked`, so Import and
          //: Select all are right before the last row lands.
          const IMPORT_PREVIEW_FIRST = 40;
          const IMPORT_PREVIEW_CHUNK = 100;
          const append = (from, to) => {
            const part = document.createDocumentFragment();
            for (let at = from; at < Math.min(to, rows.length); at += 1) part.appendChild(item(rows[at], at));
            list.appendChild(part);
            if (to < rows.length && !answered) setTimeout(() => append(to, to + IMPORT_PREVIEW_CHUNK));
          };
          append(0, IMPORT_PREVIEW_FIRST);
          const actions = document.createElement("div");
          actions.className = "row right space-dialog-actions";
          actions.append(smallButton("Cancel", asks.stop, close), run);
          const left = document.createElement("p");
          left.className = "muted small";
          const named = looseNames.length && `No note shows ${looseNames.join(", ")}${loose > looseNames.length ? ` and ${loose - looseNames.length} more` : ""}.`;
          const no = refused.length && `${refused.join(", ")} cannot be shown here, so ${refused.length === 1 ? "it stays" : "they stay"} in the folder.`;
          const here = looseHere && `${nounCount(looseHere, "file")} no note shows ${looseHere === 1 ? "is" : "are"} in the Library already.`;
          left.textContent = [skipped, named, here, no].filter(Boolean).join(" ");
          left.hidden = !left.textContent;
          card.append(summary, left, ...(asks.find ? [findWell(asks.find, narrow), none] : []), tools, list, actions);
          refresh();
        },
      });
    });
  }

  //: Why a picked file will not come in, or "" (the server's own tests, `read_markdown_upload`).
  async function markdownRefusal(file) {
    if (/\.zip$/i.test(file.name)) return "";
    if (!/\.(md|markdown|txt)$/i.test(file.webkitRelativePath || file.name)) return "is not Markdown";
    const mb = 1;
    if (file.size > mb * 1024 * 1024) return `is larger than ${mb} MB`;
    const bytes = new Uint8Array(await file.arrayBuffer().catch(() => new ArrayBuffer(0)));
    const wide = { 65534: "utf-16be", 65279: "utf-16le" }[bytes[1] * 256 + bytes[0]];
    const binary = wide ? new TextDecoder(wide).decode(bytes).includes("\0") : bytes.includes(0);
    return binary ? "is not a text file" : "";
  }

  //: The files that can come in, and a line naming the ones that cannot: none is dropped without a word.
  async function pickedMarkdown(picked) {
    const refusals = await Promise.all(picked.map(markdownRefusal));
    const chosen = picked.filter((file, at) => !refusals[at]);
    const left = picked.flatMap((file, at) => (refusals[at] ? [`${file.name} ${refusals[at]}`] : []));
    const more = left.length > 3 ? ` and ${left.length - 3} more` : "";
    const skipped = left.length ? `${nounCount(left.length, "file")} skipped: ${left.slice(0, 3).join("; ")}${more}.` : "";
    return { chosen, skipped };
  }

  //: What of a picked folder is sent. A vault goes whole, so a file no note shows is filed or named, never dropped
  //: here without a word. Another app's folder, and a vault of more files than one import takes, sends its notes, its
  //: canvases and every file they point at (L-general-4628); `unused` counts the rest. Dot folders stay where they are.
  const NOTE_FILE = /\.(md|markdown|txt|html?|canvas)$/i;
  const POINTS_AT = /\[\[([^\]|#]+)|\]\(<?([^()<>\s]+)|\bsrc="([^"]+)"|"file"\s*:\s*"([^"]+)"/g;
  async function pickedFolder(picked, whole) {
    const seen = picked.filter((file) => !/(^|\/)\./.test(file.webkitRelativePath || file.name));
    if (whole && seen.length <= prefs.limits.import_files) return { files: seen, unused: 0 };
    const base = (path) => path.split("/").pop().trim().toLowerCase();
    const named = new Set();
    for (const file of seen.filter((one) => NOTE_FILE.test(one.name))) {
      for (const [, wiki, link, src, shown] of (await file.text().catch(() => "")).matchAll(POINTS_AT)) {
        const target = wiki || link || src || shown;
        named.add(base(target));
        try { named.add(base(decodeURIComponent(target))); } catch { /* a bare % is only itself */ }
      }
    }
    const files = seen.filter((file) => NOTE_FILE.test(file.name) || named.has(base(file.name)));
    return { files, unused: seen.length - files.length };
  }

  const APP_IMPORTS = [
    { source: "notion", button: "import-notion", input: "import-notion-file", label: "Notion" },
    { source: "obsidian", button: "import-obsidian", input: "import-obsidian-file", label: "Obsidian", folder: true, whole: true },
    { source: "obsidian", button: "import-obsidian-zip", input: "import-obsidian-zip-file", label: "Obsidian", folder: false },
    { source: "evernote", button: "import-evernote", input: "import-evernote-file", label: "Evernote" },
    { source: "apple", button: "import-apple", input: "import-apple-file", label: "Apple Notes", folder: true },
    { source: "keep", button: "import-keep", input: "import-keep-file", label: "Google Keep" },
    { source: "readwise", button: "import-readwise", input: "import-readwise-file", label: "Readwise" },
    { source: "kindle", button: "import-kindle", input: "import-kindle-file", label: "Kindle" },
    { source: "tasks", button: "import-tasks", input: "import-tasks-file", label: "a task list", none: "No tasks" },
    { source: "memorymap", button: "import-memorymap", input: "import-memorymap-file", label: "Tessellate" },
  ];

  //: A running import's status line: its count from Activity's own row, and that row's Stop (L-general-3193: one request
  //: for a whole file said nothing until it was over). The words change in place, so Stop keeps the focus, and the
  //: ticking count is not read out. It ends when the line says something else. `stopped`: Stop was pressed.
  function watchImport(status, label) {
    const watch = { stopped: false };
    let count = null;
    let running = null;
    const stop = smallButton("ph:stop Stop", "Stop here. The notes already in stay, and the same files again bring the rest", async () => {
      watch.stopped = true;
      stop.disabled = true;
      if (await ensureModule("activity")) await ActivityKit.stopJob(running, "import");
    });
    setLabel(status, `ph:spin ${label}…`);
    const mark = status.firstChild;
    const look = async () => {
      const body = mark.isConnected && (await apiJson("/activity", { silent: true }).catch(() => null));
      if (!mark.isConnected) return;
      const job = (body?.jobs || []).find((row) => row.kind === "import" && row.stoppable);
      if (job) {
        running = job.id;
        if (!count) {
          count = document.createElement("span");
          count.setAttribute("aria-live", "off");
          status.append(" ", count, " ", stop);
        }
        count.textContent = job.detail;
      }
      setTimeout(look, 1000);
    };
    setTimeout(look, 1000);
    return watch;
  }

  //: What an import did, for its status line. `nothing`: the words for none found; `unused`: files of the folder no note points at.
  function importedLine(body, label, nothing, unused) {
    const parts = [`Imported ${notesAndBoards(body.imported, body.boards?.length || 0)} from ${label}.`];
    //: Only changed pages: "Imported 0 notes" says nothing, so their line leads.
    if (body.updated && !body.imported && !body.boards?.length) parts.length = 0;
    if (body.updated) parts.push(`${nounCount(body.updated, "note")} updated from the changed pages.`);
    if (body.reminders?.length) parts.push(`${nounCount(body.reminders.length, "reminder")} set.`);
    if (body.attachments) parts.push(`${nounCount(body.attachments, "file")} came in.`);
    if (body.library) parts.push(`${nounCount(body.library, "file")} no note shows ${body.library === 1 ? "is" : "are"} in the Library.`);
    if (body.already) parts.push(`${body.already} ${body.already === 1 ? "was" : "were"} already here.`);
    if (body.skipped && body.skipped.length) parts.push(`Left out ${body.skipped.length}: ${body.skipped.slice(0, 2).map((line) => line.replace(/\.+$/, "")).join("; ")}.`);
    if (unused) parts.push(`${nounCount(unused, "file")} no note points at stayed in the folder.`);
    if (!body.found && !body.library && !body.boards?.length && !body.already && !body.updated) parts.splice(0, parts.length, nothing);
    if (body.stopped) parts.unshift("Stopped part way.");
    return parts.join(" ");
  }

  //: What came in, its report, and the one Undo for all of it.
  async function importedWithUndo(body, status, line) {
    const ids = body.ids || [];
    if (body.source === "memorymap") body.imported -= body.boards?.length || 0; // counted with its notes; said apart, as a vault's are
    status.textContent = line(body);
    if (body.imported >= 50) window.atlasOn?.("haul");
    status.dataset.importLine = body.report || "";
    if (body.report) status.append(" ", importReportButton(body.report));
    if ((ids.length || body.undoable) && (await ensureModule("settingsData"))) undoImport(body, status);
    else toast(status.textContent); // nothing to take back, and no Undo toast to say it
    refreshEntries([...ids, ...(body.mended || [])]).catch(() => {});
    refreshJobRuns();
  }

  async function importFromApp(spec, handed = null, status = $("import-app-status")) {
    status.classList.remove("error"); //: a file chosen before this loaded skipped the button's own
    const input = $(spec.input);
    if (!handed) $(spec.button).closest(".setting-row").after(status); // said at the app chosen, not nine rows below it
    const picked = handed || [...input.files];
    const nothing = `${spec.none || `No ${spec.label} notes`} in what you chose.`;
    input.value = "";
    const { files, unused } = spec.folder ? await pickedFolder(picked, spec.whole) : { files: picked, unused: 0 };
    if (!files.length) {
      status.textContent = nothing;
      return;
    }
    //: **Sent in parts** (L-world-class-891): one body of 5,000 files took the
    //: page 1.4s to build, and it was built twice (the preview, then the
    //: import). Parts of `PART` go to a batch the server stages; the preview and
    //: the import both name it, so the files cross the wire once.
    const PART = 200;
    let batch = "";
    const drop = () => batch && api(`/import/app/batches/${batch}`, { method: "DELETE", silent: true }).catch(() => {});
    let left = [];
    let here = 0; //: already here and left unticked: not sent, so the server never counts them
    const choices = { query: "" };
    try {
      setLabel(status, `ph:spin Reading ${spec.label}…`);
      batch = (await (await api.upload("/import/app/batches")).json()).batch;
      for (let at = 0; at < files.length; at += PART) {
        if (files.length > PART) setLabel(status, `ph:spin Reading ${spec.label}: ${Math.min(at + PART, files.length)} of ${nounCount(files.length, "file")}…`);
        const part = new FormData();
        for (const file of files.slice(at, at + PART)) part.append("files", file, file.webkitRelativePath || file.name);
        await api.upload(`/import/app/batches/${batch}?source=${spec.source}`, part);
      }
      const seen = await (await api.upload(`/import/app?source=${spec.source}&dry_run=1&batch=${batch}`)).json();
      if (!seen.found && !seen.loose && !seen.refused?.length) {
        drop();
        status.textContent = nothing;
        return;
      }
      status.textContent = ""; // read: "300 of 300 files" is not said on under the preview
      const chosen = await importPreview({ label: spec.label, rows: seen.notes, more: seen.more, moreHere: seen.more_here, loose: seen.loose, looseNames: seen.loose_names, looseHere: seen.loose_here, refused: seen.refused, choices });
      if (chosen === null) {
        drop();
        status.textContent = "Nothing was imported.";
        return;
      }
      left = chosen;
      here = seen.notes.filter((row) => row.already && chosen.includes(row.key)).length;
    } catch (error) {
      drop();
      status.textContent = error.message || `Couldn't read ${spec.label}.`;
      status.classList.add("error");
      return;
    }
    const form = new FormData();
    if (left.length) form.append("exclude", JSON.stringify(left));
    watchImport(status, `Importing from ${spec.label}`);
    try {
      //: `api.upload` throws the server's own words on a refusal; the catch
      //: below shows them.
      const response = await api.upload(`/import/app?source=${spec.source}&batch=${batch}${choices.query}`, form);
      await importedWithUndo(await response.json().catch(() => ({})), status, (body) => importedLine({ ...body, already: (body.already || 0) + here }, spec.label, nothing, unused));
    } catch (error) {
      status.textContent = `Couldn't import from ${spec.label}. ${error.message || ""}`.trim();
      status.classList.add("error");
    }
  }

  for (const spec of APP_IMPORTS) {
    $(spec.button)?.addEventListener("click", () => {
      $("import-app-status").classList.remove("error");
      $(spec.input).click();
    });
    $(spec.input)?.addEventListener("change", () => importFromApp(spec));
    //: This file loads lazily when the Data pane opens, so a file chosen before
    //: it arrived fired its `change` with no listener and was dropped without a
    //: word. Whatever is already chosen is imported now.
    if ($(spec.input)?.files?.length) importFromApp(spec);
  }

  // --- The import report (WORLD_CLASS 25b) ------------------------------------
  // A sheet (the `openSheet` recipe): the counts, then every file or note left
  // out with its reason, then what came in with a caveat. The server keeps the
  // last twenty reports, so the page outlives the status line and a restart.

  function importReportButton(id) {
    const button = smallButton("ph:file-text See the report", "What this import read, wrote, left out and found already here", () => openImportReport(id));
    button.classList.add("import-report-open");
    return button;
  }

  function importReportSection(card, heading, items, empty) {
    const title = document.createElement("h3");
    title.textContent = `${heading} (${items.length})`;
    card.appendChild(title);
    if (!items.length) {
      const none = document.createElement("p");
      none.className = "muted";
      none.textContent = empty;
      card.appendChild(none);
      return;
    }
    const list = document.createElement("ul");
    list.className = "entry-list import-report-list";
    for (const item of items) {
      const li = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = item.name || "The import";
      const reason = document.createElement("p");
      reason.className = "muted task-detail";
      reason.textContent = item.reason ? item.reason[0].toUpperCase() + item.reason.slice(1) : "";
      li.append(name, reason);
      list.appendChild(li);
    }
    card.appendChild(list);
  }

  function importReportCounts({ counts, beside = {} }) {
    const line = document.createElement("p");
    line.className = "import-report-counts";
    const said = (n) => Number(n || 0).toLocaleString();
    const merged = counts.merged ? `, ${said(counts.merged)} already here` : "";
    const also = [beside.boards && nounCount(beside.boards, "board"), beside.reminders && nounCount(beside.reminders, "reminder"), beside.attached && `${nounCount(beside.attached, "file")} on notes`,
      beside.library && `${nounCount(beside.library, "file")} in the Library`].filter(Boolean).join(", ");
    line.textContent = `Read ${said(counts.read)}, wrote ${said(counts.written)}, skipped ${said(counts.skipped)}${merged}.${also ? ` Also ${also}.` : ""}`;
    return line;
  }

  //: The imports before and after this one, each opening its own report: the only way to the Undo of an older one.
  function importReportOthers(others, close) {
    const fold = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = `Other imports (${others.length})`;
    const list = document.createElement("ul");
    list.className = "entry-list import-report-list";
    for (const one of others) {
      const li = document.createElement("li");
      li.className = "row align-center";
      const words = document.createElement("span");
      words.className = "muted small";
      words.textContent = `${whenText(one.finished_at)}, ${nounCount(one.written, "note")}${one.undone ? ", undone since" : ""}`;
      const name = document.createElement("strong");
      name.textContent = one.label;
      const open = smallButton("Open", "", () => {
        close();
        openImportReport(one.id);
      });
      open.setAttribute("aria-label", `Open the report of ${one.label}, ${whenText(one.finished_at)}`);
      li.append(name, words, open);
      list.appendChild(li);
    }
    fold.append(summary, list);
    return fold;
  }

  //: The one press that takes an import back, or brings it again, from its report: there after a reload too. What stays is
  //: said beside it before the press (api/import_undo.py).
  async function importReportUndo(report) {
    const row = document.createElement("div");
    row.className = "row align-center";
    if (!(await ensureModule("settingsData"))) return row;
    const said = document.createElement("span");
    said.className = "muted small";
    said.setAttribute("role", "status");
    const { kept, names = [], beside = 0 } = report.undo;
    const which = names.map((name) => `“${name}”`).concat(names.length && kept > names.length ? `${kept - names.length} more` : []);
    if (kept) said.textContent = `${nounCount(kept, "item")} you changed since ${kept === 1 ? "stays as it is" : "stay as they are"}${which.length ? `: ${new Intl.ListFormat("en-GB").format(which)}` : ""}.${beside ? ` So ${beside === 1 ? "does" : "do"} ${nounCount(beside, "thing")} used with ${kept === 1 ? "it" : "them"}.` : ""}`;
    let { undone } = report.undo;
    const step = undoKept({ report: report.id }, said, (now) => {
      undone = now;
      say();
    });
    //: Made with its words: `smallButton` squares a button that has none, and it stayed square once worded.
    const words = () => (undone ? "ph:arrow-clockwise Bring this import back" : "ph:arrow-counter-clockwise Undo this import");
    const button = smallButton(words(), "", async () => {
      button.disabled = true;
      setLabel(button, undone ? "ph:spin Bringing it back…" : "ph:spin Undoing the import…");
      try {
        await step(undone);
      } catch (error) {
        said.textContent = voiceLine("failed", undone ? "bring that import back" : "undo that import", error.message);
      }
      button.disabled = false;
      say();
    });
    const say = () => {
      setLabel(button, words());
      button.title = undone ? "Restore what this import made" : "Bin the notes and files it brought in";
    };
    say();
    row.append(button, said);
    return row;
  }

  //: At a start: an import the app was closed in the middle of (api/import_resume.py). Said once it is seen, then
  //: watched to its end, so neither the gap nor the notes that arrive by themselves come as a surprise.
  async function watchLeftImports(left) {
    const from = (row) => `The import from ${row.label}`;
    const open = left.filter((row) => row.state === "waiting" || row.state === "finishing");
    if (!open.length) return;
    for (const row of open) {
      toastAction(`${from(row)} was cut off when the app closed. What came in is kept, and the rest is coming in now.`, "Show progress", () => openActivity(), {
        about: "import-left",
        sticky: true,
      });
    }
    let now = left;
    while (now.some((row) => row.state === "waiting" || row.state === "finishing")) {
      await new Promise((again) => setTimeout(again, 2000));
      now = await apiJson("/import/left", { silent: true }).catch(() => now);
    }
    toast.over("import-left");
    for (const row of now) {
      if (row.state === "done") toastAction(`${from(row)} is finished: ${nounCount(row.made, "note")} in all.`, "See the report", () => openImportReport(row.report));
      else if (row.again) toastAction(`${from(row)} could not be finished. What came in is kept, and the rest is tried again when the app next starts. ${row.why}`, "Show progress", () => openActivity());
      else if (row.report) toastAction(`${from(row)} could not be finished. What came in is kept. ${row.why}`, "See the report", () => openImportReport(row.report));
      else toastAction(`${from(row)} could not be finished. What came in is kept. ${row.why}`, "Import it again", () => openSettingsModal("data", "import-app-box"));
    }
    refreshEntries([]).catch(() => {});
  }


  async function openImportReport(id) {
    //: The sheet opens at once and says it is loading (L-ui-modernisation-2052: nothing showed for the whole wait of a slow read).
    let body = null;
    const close = openSheet({
      label: "Import report",
      name: "import-report",
      build: (card) => {
        card.classList.add("import-report-card");
        body = document.createElement("p");
        body.className = "muted";
        body.setAttribute("role", "status");
        setLabel(body, "ph:spin Loading the report…");
        card.appendChild(body);
      },
    });
    let report;
    try {
      report = await apiJson(`/import/reports/${encodeURIComponent(id)}`);
    } catch (error) {
      close();
      toastAction(voiceLine("failed", "open the report", error.message), "Try again", () => openImportReport(id));
      return;
    }
    if (!body?.isConnected) return; //: closed while it loaded
    const when = whenText(report.finished_at);
    //: Put in as one piece where "Loading" was: a row added to the card itself landed under its resize handle.
    const card = document.createDocumentFragment();
    const sub = document.createElement("p");
    sub.className = "muted sheet-sub";
    sub.textContent = `From ${report.label}, ${when}${report.stopped ? ", stopped part way" : ""}${report.resumed ? ", finished after the app closed on it" : ""}.`;
    card.appendChild(sub);
    card.appendChild(importReportCounts(report));
    if (report.undo) card.appendChild(await importReportUndo(report));
    importReportSection(card, "Skipped", report.skipped, "Nothing was left out.");
    if (report.notes.length) importReportSection(card, "Worth knowing", report.notes, "");
    if (report.others.length) card.appendChild(importReportOthers(report.others, close));
    body.replaceWith(card);
  }
  //: What Import files or Import a whole folder found to be a vault: From Obsidian's own run on the same pick. A zip
  //: takes its zip's way (the folder's would drop it unread).
  const importVault = (files, status) => importFromApp(APP_IMPORTS.find((spec) => spec.source === "obsidian" && spec.folder === Boolean(files[0]?.webkitRelativePath)), files, status);
  //: A picked folder holding more than notes (outside its dot folders).
  const vaultFolder = (files) => files.some((file) => /\//.test(file.webkitRelativePath) && !/(^|\/)\.|\.(md|markdown|txt)$/i.test(file.webkitRelativePath));
  Object.assign(window, { importPreview, openImportReport, watchLeftImports, importVault, vaultFolder, pickedMarkdown, watchImport });
})();
