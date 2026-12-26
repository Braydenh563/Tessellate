// documents-print.js: a document made ready for paper (split out of documents.js, audit 1031 DC13 remainder).
//
// The pages themselves are print-pages.js's, for every surface; this file gives it the document: the text drawn by Read's own
// renderer into a box of its own (`docPaper`), a code file's listing, the part that is selected, and the print a browser starts by
// itself (its menu, or its own shortcut), which leaves no time to fetch anything. `docPrintComments`, the remarks as footnotes, is
// what the HTML export sets while it draws the pane.
//
// **Loaded in the Library bundle, before documents.js**, the way documents-props.js is: this file's own top level declares
// functions and binds the two print listeners.
(() => {
  //: State that moved here from documents.js (L-documents-118).
  let docPrintComments = false;

  function docPrintIsOurs() {
    if (!currentDoc) return false;
    try {
      return prefs.get("activeTab", null) === "documents";
    } catch {
      //: Private mode: the tab the reader is on is still knowable from the DOM,
      //: and printing the chrome is worse than printing the document.
      return !$("tab-documents")?.classList.contains("hidden");
    }
  }

  //: The lines a code file prints: one row per line, and the newline that ends
  //: the last one is not a row of its own.
  function docCodePrintRows(text) {
    const value = String(text || "").replace(/\r\n?/g, "\n");
    if (!value) return [];
    const rows = value.split("\n");
    if (rows[rows.length - 1] === "") rows.pop();
    return rows;
  }

  //: **A code file prints as code** (the owner's dogfood, 2026-10-26: "no print or export path for code files"): one row per line,
  //: the line number in a column of its own, the text monospaced and wrapping inside its row. Each row is a block of its own, so a
  //: long file is cut between two lines and a sheet copies only the lines it shows. `first` is the number of the first line.
  function docCodePrintLines(text, first = 1) {
    const rows = docCodePrintRows(text);
    //: The number column is as wide as the last number, set on each row (the stylesheet's own 3ch is the width before it is known).
    const columns = `${String(rows.length + first - 1).length}ch minmax(0, 1fr)`;
    return rows.map((line, index) => {
      const row = document.createElement("div");
      row.className = "doc-code-print-line";
      row.style.gridTemplateColumns = columns;
      const number = document.createElement("span");
      number.className = "doc-code-print-no";
      number.textContent = String(index + first);
      const words = document.createElement("span");
      words.className = "doc-code-print-text";
      words.textContent = line;
      row.append(number, words);
      return row;
    });
  }

  //: A diagram's source is a property of its figure, which a copy does not take.
  function sourcesOver(from, to, within = () => true) {
    const figures = [...from.querySelectorAll("figure.md-mermaid")].filter(within);
    [...to.querySelectorAll("figure.md-mermaid")].forEach((figure, at) => { figure.mermaidSource = figures[at]?.mermaidSource; });
  }

  //: **What is selected now**, or null: the text itself while writing, a copy of the drawn page in Read. Taken when the dialog
  //: opens, since the dialog takes the selection away.
  function docPaperPicked() {
    const pane = $("doc-preview");
    const range = getSelection()?.rangeCount ? getSelection().getRangeAt(0) : null;
    if (range && !range.collapsed && pane.contains(range.commonAncestorContainer)) {
      let part = range.cloneContents();
      sourcesOver(pane, part, (figure) => range.intersectsNode(figure));
      //: Some items of a list, or some rows of a table, stay in one: the elements round the selection come with it.
      for (let node = range.commonAncestorContainer; node !== pane; node = node.parentNode) {
        if (node.nodeType !== 1) continue;
        const shell = node.cloneNode(false);
        if (node.matches("ol")) shell.start = node.start + [...node.children].findIndex((item) => range.intersectsNode(item));
        shell.append(part);
        part = document.createDocumentFragment();
        part.append(shell);
      }
      return { part };
    }
    const surface = docSurface();
    if (docView === "rendered" || !surface || surface.selectionStart === surface.selectionEnd) return null;
    const text = docText();
    const picked = text.slice(surface.selectionStart, surface.selectionEnd);
    return picked.trim() ? { text: picked, line: docCodePrintRows(text.slice(0, surface.selectionStart)).length || 1 } : null;
  }

  //: The text drawn into `host`, all but what is fetched.
  function docPaperFill(host, setup, picked) {
    const text = picked?.text ?? docText();
    //: A diagram file is its picture, the part chosen of one the lines chosen (half a diagram draws nothing).
    if (docFileType().ext === "mmd" && !picked) renderDocPreview.fill(host, `\`\`\`mermaid\n${text}\n\`\`\``);
    else if (docIsCodeFile()) host.replaceChildren(...docCodePrintLines(text, picked?.line));
    else if (picked?.part) {
      host.replaceChildren(picked.part.cloneNode(true));
      sourcesOver(picked.part, host);
    }
    else renderDocPreview.fill(host, text, { comments: setup.comments, suggestions: setup.suggestions, ...(picked ? { title: "" } : {}) });
    //: What comes into view is fetched, and nothing here ever does.
    for (const img of host.querySelectorAll("img")) img.loading = "eager";
  }

  function docPaperHost() {
    const host = document.createElement("div");
    host.className = "print-live markdown-body";
    host.setAttribute("aria-hidden", "true");
    document.body.append(host);
    return host;
  }

  //: Everything that arrives later is in: the diagrams (in the paper's colours), the tables of notes, the notes a document shows
  //: inside it, the pictures. Four seconds at most, so one slow picture never holds the page back.
  async function docPaperSettled(host) {
    if (host.querySelector('code[data-lang="mermaid"], figure.md-mermaid') && await ensureModule("mermaid")) await mermaidDrawIn(host);
    let last = -1;
    for (let tries = 0; tries < 40; tries += 1) {
      const waiting = [...host.querySelectorAll(".db-empty")].some((node) => node.textContent === "Reading the notes") || host.querySelector(".md-mermaid-pending");
      if (!waiting && last === host.innerHTML.length) break;
      last = host.innerHTML.length;
      await new Promise((done) => setTimeout(done, 100));
    }
    for (const figure of host.querySelectorAll("figure.md-mermaid")) if (figure.mermaidSource) await mermaidFill(figure, figure.mermaidSource);
    const drawn = Promise.all([...host.querySelectorAll("img")].map((img) => ((img.loading = "eager"), img.decode().catch(() => {}))));
    await Promise.race([drawn, new Promise((done) => setTimeout(done, 4000))]);
  }

  //: **The document as paper's source** (print-dialog.js asks for it again when a choice changes what the text says): a box the pages
  //: are built from, never the pane on the screen, so the view that is open and the theme it wears change nothing.
  async function docPaper(setup, picked = null) {
    const host = docPaperHost();
    try {
      docPaperFill(host, setup, picked);
      await docPaperSettled(host);
      return docExportClean.paper(host);
    } finally {
      host.remove();
    }
  }
  docPaper.picked = docPaperPicked;
  //: **Markdown that is not the open document** (a note, or several): the same paper, filled from the text itself. `clean` is what
  //: takes the controls out while it is still on the page: a file (web-copy.js) needs another cleaner than paper.
  docPaper.text = async (markdown, clean = docExportClean.paper) => {
    const host = docPaperHost();
    try {
      renderDocPreview.fill(host, markdown, { title: "" });
      await docPaperSettled(host);
      return clean(host);
    } finally {
      host.remove();
    }
  };
  //: What the pages are told about it.
  docPaper.facts = () => ({ title: ($("doc-title").value || currentDoc?.title || "").trim(), columns: docIsCodeFile() ? 1 : docColumnsField.apply.ofText(docText()) });

  //: **A print the browser starts by itself prints the document, not the application** (DOCUMENTS_PLAN Phase 5 item 4), on the
  //: page last chosen (decision 7). There is no time to fetch: a diagram seen before is there, one never drawn prints as its text.
  //: A print started from anywhere else in the app is somebody printing a different surface, and is left alone.
  window.addEventListener("beforeprint", () => {
    if (document.body.classList.contains("printing-pages") || !docPrintIsOurs()) return;
    const setup = printPages.read();
    const host = docPaperHost();
    docPaperFill(host, setup, null);
    if (typeof mermaidDrawIn === "function") mermaidDrawIn(host);
    printPages.mount(printPages.build(docExportClean.paper(host), setup, docPaper.facts()));
    host.remove();
    window.addEventListener("afterprint", printPages.unmount, { once: true });
  });

  Object.assign(window, { docPaper });

  //: These lets keep their bare names for the other files as window accessors, so one store answers every reader and writer (L-documents-118).
  for (const [name, get, set] of [
    ["docPrintComments", () => docPrintComments, (value) => { docPrintComments = value; }],
  ]) Object.defineProperty(window, name, { get, set, configurable: true });
})();
