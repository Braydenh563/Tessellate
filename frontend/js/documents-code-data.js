// documents-code-data.js: what a code file's run is given, and a name it did not find (DOCUMENTS_PLAN 21, L-documents-2685, 2690).
// Loaded on the first press of Run's Notebook data, or the first name a run or the console could not find.
(() => {
  "use strict";

  const FILE = "ph:table";
  const TAG = "ph:tag";
  //: One pick, for one run of one document: { doc, kind, key, label }. Never stored.
  let pick = null;
  //: The last pick, offered first the next time.
  let last = null;

  const here = () => (pick && currentDoc && pick.doc === currentDoc.id ? pick : null);
  const field = (kind) => `notebook.${kind}`;

  //: The line above the output: what the next run reads, and the way to drop it. Drawn only while something is picked.
  function show() {
    if (!docRun) return;
    const old = docRun.dom.querySelector(".cm-run-data");
    const chosen = here();
    if (!chosen) return void old?.remove();
    const line = document.createElement("div");
    line.className = "cm-run-data";
    const words = document.createElement("span");
    const code = document.createElement("code");
    code.textContent = field(chosen.kind);
    words.append(`The next run reads ${chosen.label} as `, code, ".");
    const drop = document.createElement("button");
    drop.type = "button";
    drop.className = "ghost small";
    drop.textContent = "Remove";
    drop.setAttribute("aria-label", `Remove ${chosen.label} from the next run`);
    drop.addEventListener("click", () => {
      pick = null;
      show();
      $("doc-code-run")?.focus();
    });
    line.append(words, example(chosen.kind), drop);
    if (old) old.replaceWith(line);
    else docRun.stdinWrap.before(line);
  }

  //: The lines that read it, written where the caret is: the name alone did not say it holds rows.
  const EXAMPLES = {
    csv: { py: "for row in notebook.csv:\n    print(row)\n", js: "for (const row of notebook.csv) {\n  console.log(row);\n}\n" },
    notes: { py: "for note in notebook.notes:\n    print(note.title)\n", js: "for (const note of notebook.notes) {\n  console.log(note.title);\n}\n" },
  };
  function example(kind) {
    const press = document.createElement("button");
    press.type = "button";
    press.className = "ghost small";
    press.textContent = "Add an example";
    press.title = `Write the lines that go through ${field(kind)}, under the caret's line`;
    press.addEventListener("click", () => {
      const view = docCmView;
      if (!view) return;
      const lines = EXAMPLES[kind][docFileType().ext === "py" ? "py" : "js"];
      const at = view.state.doc.lineAt(view.state.selection.main.head);
      const insert = at.text.trim() ? `\n${lines}` : lines;
      const from = at.text.trim() ? at.to : at.from;
      view.dispatch({ changes: { from, insert }, selection: { anchor: from + insert.length }, scrollIntoView: true, userEvent: "input.complete" });
      view.focus();
    });
    return press;
  }

  function rows(choices) {
    const all = [
      ...choices.csv.map((file) => ({ kind: "csv", key: file.id, label: file.title || "Untitled", about: "CSV file", icon: FILE })),
      ...choices.tags.map((tag) => ({ kind: "notes", key: tag.name, label: `#${tag.name}`, about: nounCount(tag.notes, "note"), icon: TAG })),
    ];
    const at = last ? all.findIndex((row) => row.kind === last.kind && row.key === last.key) : -1;
    if (at > 0) all.unshift(...all.splice(at, 1));
    return all.map((row) => ({ icon: row.icon, label: row.label, about: row.about, value: row }));
  }

  //: Pick a CSV file or a tag. The app reads it when Run is pressed; the server leaves out everything private.
  async function choose() {
    const doc = currentDoc?.id;
    const shell = pickerDialog({
      title: "Notebook data",
      about: "The next run can read what you pick, and can’t change it. Private notes are left out.",
      placeholder: "Search your CSV files and tags…",
      searchLabel: "Search your CSV files and tags",
    });
    const box = pickerListbox(shell, "CSV files and tags");
    const load = apiJson("/documents/run-data/choices", { silent: true }).then(rows, () => null);
    const paint = async () => {
      const found = await load;
      const term = shell.search.value.trim();
      const want = term.toLowerCase();
      if (!found) return void box.fill([], "", { icon: "ph:warning", title: "Your files and tags did not load", text: "Check the connection to the app and try again." });
      box.fill(found.filter((row) => row.label.toLowerCase().includes(want)).slice(0, 60), term, pickerEmpty("CSV files or tags", term, FILE, "Make a CSV file, or tag a note, and it shows up here."));
    };
    shell.search.addEventListener("input", paint);
    box.loading("Loading your files and tags…");
    paint();
    const chosen = await new Promise((resolve) => shell.open(resolve));
    if (!chosen || currentDoc?.id !== doc) return false;
    pick = { doc, ...chosen };
    last = pick;
    if (!docRun || docRun.tab !== "output") docPanelToggle("output");
    show();
    for (const row of docRun.dom.querySelectorAll(".cm-run-hint-pick")) row.remove();
    $("doc-code-run")?.focus();
    return true;
  }

  const SKETCH = "A p5.js sketch draws in a page, so it can’t read notebook data.";

  //: The pick, read for this run and then let go: { data, note }, or null when nothing is picked. A sketch is a page,
  //: and a page can build frames that reach further than a worker can, so it is given nothing.
  async function take(kind) {
    const chosen = here();
    if (!chosen) return null;
    if (kind === "p5") {
      pick = null;
      show();
      return null;
    }
    let data;
    let note;
    if (chosen.kind === "csv") {
      const file = await apiJson(`/documents/run-data/csv/${chosen.key}`, { silent: true });
      const table = docSqlCsvTable("csv", file.content);
      data = { csv: table ? [table.columns, ...table.rows] : [], notes: [] };
      note = `${field("csv")} is ${chosen.label}, ${nounCount(table ? table.rows.length : 0, "row")} under its headings.${table?.cut ? " The rest did not fit." : ""}`;
    } else {
      const found = await apiJson(`/documents/run-data/notes?tag=${encodeURIComponent(chosen.key)}`, { silent: true });
      data = { csv: [], notes: found.notes };
      note = `${field("notes")} is ${nounCount(found.notes.length, "note")} tagged ${chosen.label}.${found.left_out ? ` ${nounCount(found.left_out, "more note")} did not fit.` : ""}`;
    }
    if (pick === chosen) pick = null;
    show();
    return { data, note };
  }

  //: Puts the pick in the run's message; false when the run went, or could not be given what was picked.
  async function give(message, id) {
    const gone = () => !docRun || docRun.id !== id;
    try {
      const given = await take(message.kind);
      if (gone()) return false;
      if (given) message.data = given.data;
      if (given) docRunRow("info", given.note, null);
      return true;
    } catch (error) {
      if (gone()) return false;
      docRunRow("error", String(error?.message || error), null);
      docRunSetStatus("Not run.", false);
      return false;
    }
  }

  const missing = (text) => /(?:ReferenceError: |^|\s)([A-Za-z_$][\w$]*) is not defined/.exec(text)?.[1] || /name '(\w+)' is not defined/.exec(text)?.[1] || "";

  //: The line that makes a name in this file (`def add`, `const add =`), or 0.
  function madeAt(name) {
    const word = name.replace(/\$/g, "\\$");
    const made = new RegExp(`^\\s*(?:export\\s+)?(?:default\\s+)?(?:async\\s+)?(?:def|class|function\\*?|const|let|var)\\s+${word}(?![\\w$])|^${word}\\s*(?::[^=]+)?=(?!=)`);
    const lines = docCmView ? docStr(docCmView.state.doc).split("\n") : [];
    return lines.findIndex((line) => made.test(line)) + 1;
  }

  //: A name nothing has made yet, with the press that makes it: `notebook` needs a pick, and a name of this file needs a run.
  function hint(text, log, typed = "") {
    const name = missing(String(text || ""));
    if (!name || !docRun) return;
    if (name === "notebook" && docRun.preview) return void docRunRow("info", SKETCH, null, log, false);
    if (name === "notebook") return void offer("A run reads your notebook only when you pick what it may read.", "Pick notebook data", choose, log, "cm-run-hint-pick");
    if (!madeAt(name)) return;
    //: Run this statement, Run selection and Run cell leave the rest of the file out.
    if (!typed && docRun.options?.range) return void offer(`${name} is made elsewhere in this file, and only the part you chose ran.`, "Run the whole file", () => docRunCode(), log);
    if (!typed) return;
    offer(`${name} is in this file, which has not run yet.`, "Run the file, then this line", () => runThen(typed), log);
  }

  function offer(text, label, run, log, kind = "") {
    docRunRow("info", text, null, log, false);
    const press = document.createElement("button");
    press.type = "button";
    press.className = "ghost small";
    press.textContent = label;
    press.addEventListener("click", run);
    const row = log.lastElementChild;
    row?.classList.add("cm-run-hint", ...(kind ? [kind] : []));
    row?.appendChild(press);
    log.scrollTop = log.scrollHeight;
  }

  //: Run the file, wait for it to end, then ask the console the same line again.
  async function runThen(typed) {
    if (!(await docRunCode())) return;
    const id = docRun?.id;
    const wait = () => {
      if (!docRun || docRun.id !== id) return;
      if (docRun.running) return void setTimeout(wait, 150);
      docRunShowTab("console", true);
      docConsoleEval(typed);
    };
    wait();
  }

  window.docRunData = { choose, give, show, hint };
})();
