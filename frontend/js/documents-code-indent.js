// documents-code-indent.js: the indent of a code document, shown and changed from its status bar (L-documents-1103).
//
// Read at run time by `docCodeEditing` (documents-code.js) and `docCodeTools` (documents-code-run.js), both after the
// documents bundle has loaded, so this file loads with them and adds one name to the shared scope.

//: **The indent, shown and changed per document** (L-documents-1103): VS Code's "Spaces: 4" in the
//: status bar. The file's own indent is read (`docDetectIndent`); a choice made from the button is kept
//: for that document in this browser (one prefs map, the 200 most recent), and Detect drops it.
const docIndent = {
  KEY: "doc-indents",
  read() {
    const map = prefs.json(docIndent.KEY, {});
    return map && typeof map === "object" && !Array.isArray(map) ? map : {};
  },
  unit(type) {
    const chosen = currentDoc?.id ? docIndent.read()[currentDoc.id] : null;
    return chosen === "\t" || /^ {2,8}$/.test(chosen || "") ? chosen : docDetectIndent(currentDoc?.content, type.indent || "  ");
  },
  choose(unit) {
    if (!currentDoc?.id) return;
    const map = docIndent.read();
    delete map[currentDoc.id];
    if (unit) map[currentDoc.id] = unit;
    const keys = Object.keys(map);
    for (const stale of keys.slice(0, Math.max(0, keys.length - 200))) delete map[stale];
    try {
      prefs.set(docIndent.KEY, JSON.stringify(map));
    } catch {
      // Storage blocked or full: the choice holds until the document is opened again.
    }
    docCmSyncCodeTools();
  },
  //: The button's label follows the unit in use; `null` (a prose or plain file) hides it.
  show(unit) {
    const slot = $("doc-indent-slot");
    if (!slot) return unit;
    slot.hidden = unit === null;
    if (unit === null) return unit;
    if (!slot.firstChild) {
      const row = (label, value) => ({ label, run: () => docIndent.choose(value) });
      const wrap = kebabMenu([
        row("ph:arrow-line-right Indent with tabs", "\t"),
        row("ph:text-indent Indent with 2 spaces", "  "),
        row("ph:text-indent Indent with 4 spaces", "    "),
        row("ph:text-indent Indent with 8 spaces", "        "),
        row("ph:magnifying-glass Detect from the file", null),
      ], "Indentation of this document");
      const opener = wrap.querySelector("button");
      opener.id = "doc-indent";
      opener.classList.remove("icon-only", "kebab-opener", "ghost", "small");
      opener.classList.add("doc-statusbar-item", "doc-statusbar-button");
      slot.replaceChildren(wrap);
    }
    const opener = slot.querySelector("#doc-indent");
    setLabel(opener, unit === "\t" ? "Tabs" : `Spaces: ${unit.length}`);
    opener.title = "Indentation: change or detect";
    return unit;
  },
  //: **A closing triple quote steps over the three the opener inserted** (L-documents-1550). CodeMirror inserts `""""""` for
  //: `"""` but only steps over a closer it tracked, so `"""Say hi."""` left two extra quotes. Here with the indent because it is
  //: the same kind of typing help and a method adds no name to the shared scope.
  tripleQuoteStep(CM) {
    return CM.view.EditorView.inputHandler.of((view, from, to, ch) => {
      if (from !== to || (ch !== '"' && ch !== "'")) return false;
      const doc = view.state.doc;
      if (doc.sliceString(from, from + 1) !== ch || doc.length > 200000) return false;
      //: Inside a triple-quoted string = an odd number of triple delimiters before the caret.
      if ((doc.sliceString(0, from).split(ch.repeat(3)).length - 1) % 2 !== 1) return false;
      view.dispatch({ selection: { anchor: from + 1 }, userEvent: "input.type" });
      return true;
    });
  },
};
