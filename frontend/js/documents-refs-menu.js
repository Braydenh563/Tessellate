// documents-refs-menu.js: the References menu, Word's tab of the same name, and the commands behind its rows. One list:
// the toolbar menu, the "/" menu and the command palette are all drawn from it. What other files call is `docRefs`.
(() => {
  const Refs = window.RefsEngine;

  const done = () => finishMarkdownEdit(docSurface(), "doc-content");

  //: The whole text in one assignment, so one Undo takes it back.
  function write(value, caret) {
    const box = docSurface();
    box.value = value;
    box.focus();
    box.setSelectionRange(caret, caret);
    done();
  }

  const insertBlock = (line, pos = docSurface().selectionEnd, above = false) => {
    const put = Refs.blockAt(docSurface().value, pos, line, above);
    write(put.value, put.next);
  };

  const lineStart = (value, index) => value.split("\n").slice(0, index).reduce((sum, line) => sum + line.length + 1, 0);

  //: A table of contents or a list is wanted once: the one already there is gone to, else its line is written here.
  function oneList(kind, line) {
    const box = docSurface();
    const there = Refs.scan(box.value).lists.find((one) => one.kind === kind);
    if (!there) return insertBlock(line, undefined, true);
    const from = lineStart(box.value, there.line);
    box.focus();
    const end = box.value.indexOf("\n", from);
    box.setSelectionRange(from, end < 0 ? box.value.length : end);
  }

  //: Which of the two the caret stands beside: a table's rows, else a picture or a diagram.
  function captionKind(value, pos) {
    const lines = value.split("\n");
    const at = value.slice(0, pos).split("\n").length - 1;
    for (const step of [0, -1, -2, 1, 2]) {
      const line = lines[at + step] || "";
      if (/^[ \t]*\|/.test(line)) return "Table";
      if (/!\[|^[ \t]*(?:```|~~~)/.test(line)) return "Figure";
    }
    return "Figure";
  }

  async function addCaption() {
    const { value, selectionEnd: pos } = docSurface();
    const answer = await promptDialog("Caption", "", {
      confirmLabel: "Insert",
      segment: { value: captionKind(value, pos), options: ["Figure", "Table"].map((one) => ({ value: one, label: one })) }, leave: null,
    });
    if (!answer || answer.text === null) return;
    const taken = [...Refs.scan(value).ids.keys()];
    const id = Refs.freeId(answer.choice === "Table" ? "tab" : "fig", answer.text, taken);
    insertBlock(`${answer.choice}: ${answer.text} ^${id}`, pos);
  }

  //: Everything a reference can point at, in the order of the groups and then of the page.
  function targets(found) {
    const row = (icon, label, about, line) => ({ icon, label, about, value: line });
    return [
      ...found.captions.map((one) => row(one.kind === "table" ? "ph:table" : "ph:image", Refs.figureLine(one), "Caption", one.line)),
      ...found.headings.map((one) => row("ph:text-h", one.words || "Untitled heading", "Heading", one.line)),
      ...found.items.map((one) => row("ph:list-numbers", `${one.label} ${one.words}`, "Numbered line", one.line)),
    ];
  }

  function pickTarget(found) {
    return new Promise((resolve) => {
      const shell = pickerDialog({ title: "Cross-reference", placeholder: "Search captions, headings and numbered lines", searchLabel: "Search" });
      const box = pickerListbox(shell, "Places in this document");
      const all = targets(found);
      const paint = () => {
        const term = shell.search.value.trim();
        const wanted = term.toLowerCase();
        const items = all.filter((one) => `${one.label} ${one.about}`.toLowerCase().includes(wanted));
        box.fill(items, term, pickerEmpty("places", term, "ph:link-simple", "Add a heading, a caption or a numbered list first."));
      };
      shell.search.addEventListener("input", paint);
      paint();
      shell.open(resolve);
    });
  }

  //: `range` is a reference being repaired; else it goes where the selection ends.
  async function crossref(range) {
    const box = docSurface();
    const { value } = box;
    const from = range?.from ?? box.selectionEnd;
    const to = range?.to ?? from;
    const line = await pickTarget(Refs.scan(value));
    if (line === null || line === undefined) return;
    const put = Refs.refTo(value, from, to, line);
    write(put.value, put.caret);
  }

  //: The sources manager (documents-sources.js), fetched the first time it is opened.
  async function sources() {
    if (!(await lazyScript("/js/documents-sources.js"))) return toast("Sources could not be loaded.", true, { action: ["Try again", sources] });
    docSources.open();
  }

  function mark() {
    const { value, selectionStart: from, selectionEnd: to } = docSurface();
    //: A comma starts a sub-entry, so one inside the selected words is dropped.
    const term = value.slice(from, to).replace(/[*_`=~%[\]]/g, "").replace(/\s*,\s*|\s+/g, " ").trim();
    if (!term) return toast("Select the words to mark first", "info");
    const put = ` %%index: ${term}%%`;
    write(value.slice(0, to) + put + value.slice(to), to + put.length);
  }

  function selectionBibliography() {
    const { value, selectionStart: from, selectionEnd: to } = docSurface();
    const keys = [...new Set([...value.slice(from, to).matchAll(/\[-?@([^\]\s,]{1,40})/g)].map((hit) => hit[1]))];
    if (!keys.length) return toast("Select text with a citation in it first", "info");
    insertBlock(`[Bibliography: ${keys.join(", ")}]`, to);
  }

  function notesPlace() {
    const end = Refs.notesAtEnd(docText());
    docInsertProperties.write("notes", end ? "" : "end");
    done();
    toast(end ? "Notes stay at the foot" : "Notes are headed Endnotes, at the end", "info");
  }

  const md = (name) => () => applyMarkdown(name);
  //: `own` rows already have a "/" row and a palette row of their own that run this same action.
  const COMMANDS = [
    { group: "Citations", id: "cite", label: "Cite a source", icon: "ph:quotes", run: () => docCite.atCursor(), own: true },
    { group: "Citations", id: "sources", label: "Sources", icon: "ph:list-magnifying-glass", run: sources, about: "Every source in your documents" },
    { group: "Citations", id: "citestyle", label: "Citation style", icon: "ph:student", run: md("citestyle"), own: true },
    { group: "Citations", id: "bibliography", label: "Bibliography", icon: "ph:books", run: md("references"), own: true },
    { group: "Citations", id: "bibselection", label: "Bibliography of the selection", icon: "ph:list-checks", run: selectionBibliography, about: "Only the sources cited in the selected text" },
    { group: "Contents", id: "toc", label: "Table of contents", icon: "ph:list-dashes", run: () => oneList("toc", "[TOC]"), ownRow: true },
    { group: "Contents", id: "figures", label: "List of figures", icon: "ph:images", run: () => oneList("figures", "[List of figures]"), about: "Every figure caption, as links" },
    { group: "Contents", id: "tables", label: "List of tables", icon: "ph:table", run: () => oneList("tables", "[List of tables]"), about: "Every table caption, as links" },
    { group: "Contents", id: "styles", label: "Styles", icon: "ph:paint-brush", run: () => docStyles.open(), own: true },
    { group: "Notes", id: "footnote", label: "Footnote", icon: "ph:push-pin", run: md("footnote"), own: true },
    { group: "Notes", id: "notesplace", label: "Notes at the foot or the end", icon: "ph:arrow-line-down", run: notesPlace, about: "Head the footnotes Endnotes, or not" },
    { group: "Captions", id: "caption", label: "Caption", icon: "ph:text-aa", run: addCaption, about: "Number a figure or a table" },
    { group: "Captions", id: "crossref", label: "Cross-reference", icon: "ph:link-simple", run: crossref, about: "Point at a caption, heading or numbered line" },
    { group: "Index", id: "mark", label: "Mark for the index", icon: "ph:bookmark-simple", run: mark, about: "Add the selected words to the index" },
    { group: "Index", id: "index", label: "Index", icon: "ph:sort-ascending", run: () => oneList("index", "[Index]"), about: "The marked words, A to Z" },
  ];

  const run = (id, extra) => COMMANDS.find((one) => one.id === id)?.run(extra);

  const slashRows = () =>
    COMMANDS.filter((one) => !one.own && !one.ownRow).map((one) => ({
      id: `refs-${one.id}`, group: "References", icon: one.icon, label: one.label, about: one.about, keys: "",
      keywords: ["reference", "references", one.group.toLowerCase(), ...one.label.toLowerCase().split(" ")], run: () => one.run(),
    }));

  const paletteRows = () =>
    COMMANDS.filter((one) => !one.own).map((one) => ({ id: `refs-${one.id}`, icon: one.icon, label: one.label, keys: "none", prose: true, run: () => one.run() }));

  //: Every row but Sources and Styles writes in the document, so a press in Read goes back to editing first.
  function press(one) {
    if (!["sources", "styles"].includes(one.id) && docView === "rendered") setDocView("live");
    one.run();
  }

  //: The menu's rows, group by group, into the button the toolbar already holds.
  function fill() {
    const list = document.querySelector("#doc-toolbar-refs > .doc-dock-menu-list");
    if (!list || list.childElementCount) return;
    list.classList.add("doc-refs-list");
    let box;
    for (const one of COMMANDS) {
      if (box?.dataset.group !== one.group) {
        box = document.createElement("div");
        box.setAttribute("role", "group");
        box.setAttribute("aria-label", one.group);
        box.dataset.group = one.group;
        const head = document.createElement("p");
        head.className = "doc-ref-group";
        head.textContent = one.group;
        box.append(head);
        list.append(box);
      }
      const button = document.createElement("button");
      button.type = "button";
      button.className = "doc-dock-menu-item";
      button.dataset.ref = one.id;
      const icon = document.createElement("i");
      icon.className = `${one.icon.replace("ph:", "ph ph-")} ph-lead`;
      icon.setAttribute("aria-hidden", "true");
      button.append(icon, ` ${one.label}`);
      //: The caret stays where it is while the menu is pressed.
      button.addEventListener("mousedown", (event) => event.preventDefault());
      button.addEventListener("click", () => {
        button.closest("details").open = false;
        press(one);
      });
      box.append(button);
    }
  }
  //: The phone's ⋯ row, where the dock's other worded buttons go: the same rows, as a menu of their own.
  document.addEventListener("click", (event) => {
    if (!event.target.closest?.("#doc-phone-refs")) return;
    openMenuAtPoint(COMMANDS.map((one) => ({ label: one.label, icon: one.icon, run: () => press(one) })), "References", window.innerWidth / 2, window.innerHeight / 6);
  });
  fill();
  document.addEventListener("toggle", (event) => event.target.id === "doc-toolbar-refs" && fill(), true);

  Object.assign(window, { docRefs: Object.assign(window.docRefs || {}, { commands: COMMANDS, fill, paletteRows, run, slashRows, write }) });
})();
