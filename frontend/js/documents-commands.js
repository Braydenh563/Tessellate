// documents-commands.js: the command list, the outline, and moving a section or block.
// Moved out of documents.js whole (L335) and wrapped: only what other files call goes on `window`; nothing here runs at load.
(() => {
  //: The table. `keys` is the chord the editor already listens for, or "" where
  //: the action has no chord: the shortcut sheet draws the rows that have one
  //: and the palette draws all of them, which is the division the plan asks for
  //: ("every editor action with its shortcut").
  //: **Format painter** (L-documents-1544): "Copy format" reads the marks around the selection (or the word at the caret) and the line's
  //: heading level; "Paste format" wraps the selection in the same marks and gives its line the same heading. Kept here, not on window.
  let docPainted = null;
  const docPainterRange = (box) => {
    const text = String(box.value);
    let from = box.selectionStart;
    let to = box.selectionEnd;
    if (from === to) {
      while (from > 0 && /[\w'-]/.test(text[from - 1])) from -= 1;
      while (to < text.length && /[\w'-]/.test(text[to])) to += 1;
    }
    return { text, from, to };
  };
  const docFormatCopy = () => {
    const box = docSurface();
    if (!box) return;
    const { text, from, to } = docPainterRange(box);
    const marks = [];
    let a = from;
    let b = to;
    for (let again = true; again;) {
      again = false;
      for (const m of ["**", "~~", "==", "`", "*", "_"]) {
        if (a >= m.length && text.slice(a - m.length, a) === m && text.slice(b, b + m.length) === m) {
          marks.push(m);
          a -= m.length;
          b += m.length;
          again = true;
          break;
        }
      }
    }
    const lineStart = text.lastIndexOf("\n", from - 1) + 1;
    const heading = /^(#{1,6})\s/.exec(text.slice(lineStart, lineStart + 8));
    docPainted = { marks: marks.reverse(), heading: heading ? heading[1].length : 0 };
    toast(docPainted.marks.length || docPainted.heading ? "Format copied. Select text and choose Paste format." : "Nothing to copy: that text is plain.", "info");
  };
  const docFormatPaste = () => {
    const box = docSurface();
    if (!box || !docPainted) return void toast("Copy a format first.", "info");
    docUndoBreak();
    const { text, from, to } = docPainterRange(box);
    if (from === to) return;
    box.setRangeText(docPainted.marks.reduce((t, m) => m + t + m, text.slice(from, to)), from, to, "select");
    const lineStart = String(box.value).lastIndexOf("\n", from - 1) + 1;
    const head = /^#{1,6}[ \t]*/.exec(String(box.value).slice(lineStart));
    if (docPainted.heading) box.setRangeText(`${"#".repeat(docPainted.heading)} `, lineStart, lineStart + (head ? head[0].length : 0), "preserve");
    box.focus?.();
  };
  // DOC-COMMANDS-BEGIN
  const DOC_COMMANDS = appName.live([
    { id: "save", icon: "ph:floppy-disk", label: "Save this document", keys: "Ctrl+S",
      run: () => saveDocument() },
    { id: "find", icon: "ph:magnifying-glass", label: "Find and replace in this document", keys: "Ctrl+F",
      run: () => toggleDocFindBar(true) },
    { id: "bold", icon: "ph:text-b", label: "Bold", keys: "Ctrl+B", prose: true,
      run: () => wrapDocSelection("**", "bold text") },
    { id: "italic", icon: "ph:text-italic", label: "Italic", keys: "Ctrl+I", prose: true,
      run: () => wrapDocSelection("*", "italic text") },
    { id: "underline", icon: "ph:text-underline", label: "Underline", keys: "Ctrl+U", prose: true,
      run: () => applyMarkdown("underline") },
    { id: "strike", icon: "ph:text-strikethrough", label: "Strike through", keys: "Ctrl+Shift+S", prose: true,
      run: () => wrapDocSelection("~~", "struck through") },
    { id: "code", icon: "ph:code", label: "Inline code", keys: "Ctrl+E", prose: true,
      run: () => wrapDocSelection("`") },
    //: `alt` is a second chord for the same row (INBOX 1559): Ctrl+1 to 3 are the
    //: browser's tab switch, which a page cannot always take, so Ctrl+Alt+1 to 6
    //: (Google Docs' set) are the ones that work everywhere.
    { id: "h1", icon: "ph:text-h-one", label: "Heading 1", keys: "Ctrl+1", alt: "Ctrl+Alt+1", prose: true,
      run: () => applyMarkdown("h1") },
    { id: "h2", icon: "ph:text-h-two", label: "Heading 2", keys: "Ctrl+2", alt: "Ctrl+Alt+2", prose: true,
      run: () => applyMarkdown("h2") },
    { id: "h3", icon: "ph:text-h-three", label: "Heading 3", keys: "Ctrl+3", alt: "Ctrl+Alt+3", prose: true,
      run: () => applyMarkdown("h3") },
    { id: "h4", icon: "ph:text-h-four", label: "Heading 4", keys: "Ctrl+Alt+4", prose: true,
      run: () => applyMarkdown("h4") },
    { id: "h5", icon: "ph:text-h-five", label: "Heading 5", keys: "Ctrl+Alt+5", prose: true,
      run: () => applyMarkdown("h5") },
    { id: "h6", icon: "ph:text-h-six", label: "Heading 6", keys: "Ctrl+Alt+6", prose: true,
      run: () => applyMarkdown("h6") },
    { id: "comment", icon: "ph:chat-teardrop-text", label: "Comment on the selection", prose: true,
      run: () => applyMarkdown("annotate") },
    //: Ctrl+/ wraps the whole paragraph line in `<!-- -->`; it was listed as the remark above.
    { id: "hide-line", icon: "ph:eye-slash", label: "Hide the line as a comment", keys: "Ctrl+/", prose: true,
      run: () => toggleDocComment(docSurface()) },
    { id: "indent", icon: "ph:text-indent", label: "Indent the line or list item", keys: "Tab", run: null },
    { id: "outdent", icon: "ph:text-outdent", label: "Outdent the line or list item", keys: "Shift+Tab", run: null },
    { id: "move-section", icon: "ph:arrows-down-up", label: "Move the section, from the outline", keys: "Alt+↑ / Alt+↓", run: null },
    { id: "move-block-up", icon: "ph:arrow-up", label: "Move the block at {name:theCursor|low} up: a paragraph, list item, table or section", keys: "Alt+↑", prose: true,
      run: () => docBlockMoveRun.command(-1) },
    { id: "move-block-down", icon: "ph:arrow-down", label: "Move the block at {name:theCursor|low} down: a paragraph, list item, table or section", keys: "Alt+↓", prose: true,
      run: () => docBlockMoveRun.command(1) },
    { id: "turn-into", icon: "ph:swap", label: "Turn into: paragraph, heading, list, to-do, quote, callout or code", keys: "none", prose: true,
      run: () => docTurnIntoMenu() },
    { id: "ul", icon: "ph:list-bullets", label: "Bulleted list", keys: "Ctrl+Shift+8", prose: true, run: () => applyMarkdown("ul") },
    { id: "ol", icon: "ph:list-numbers", label: "Numbered list", keys: "Ctrl+Shift+7", prose: true, run: () => applyMarkdown("ol") },
    { id: "task", icon: "ph:check-square", label: "Task list", keys: "Ctrl+Shift+9", prose: true, run: () => applyMarkdown("task") },
    { id: "quote", icon: "ph:quotes", label: "Quote", keys: "none", prose: true, run: () => applyMarkdown("quote") },
    //: Ctrl+K with a selection makes the link; with none the chord is the palette's
    //: (`docLinkChord`, INBOX 1559). The row works from the palette either way.
    { id: "link", icon: "ph:link", label: "Link (Ctrl+K on selected text)", keys: "Ctrl+K", prose: true, run: () => applyMarkdown("link") },
    //: The insert panels (INBOX 1544): the picker on its three tabs, the equation
    //: editor and the calculator, pressed from here as from the Insert menu. The
    //: chords are bound for the document and every note box (`docCmKeymap.insert`).
    { id: "insert-emoji", icon: "ph:smiley", label: "Insert an emoji", keys: "Ctrl+;", prose: true,
      run: () => applyMarkdown("emoji") },
    { id: "insert-icon", icon: "ph:shapes", label: "Insert an icon", keys: "Ctrl+Shift+;", prose: true,
      run: () => applyMarkdown("icon") },
    { id: "insert-symbol", icon: "ph:pi", label: "Insert a symbol", keys: "Ctrl+'", prose: true,
      run: () => applyMarkdown("symbol") },
    { id: "insert-equation", icon: "ph:function", label: "Insert an equation", keys: "Alt+=", prose: true,
      run: () => applyMarkdown("equation") },
    //: L-documents-251, run by documents-notes.js. Ctrl+Alt+F is Replace's, so footnote takes Word's endnote key.
    //: L-documents-254. Ctrl+Enter is a table's exit and a code file's run-cell, so the page break has no chord.
    { id: "columns", icon: "ph:columns", label: "Columns: wrap the selected lines, or change the block {name:theCursor|low} is in", keys: "none", prose: true,
      run: () => applyMarkdown("columnsel") },
    { id: "format-copy", icon: "ph:paint-brush", label: "Format painter: copy the format of the selection or word", keys: "none", prose: true,
      run: () => docFormatCopy() },
    { id: "format-paste", icon: "ph:paint-brush-broad", label: "Format painter: apply the copied format to the selection", keys: "none", prose: true,
      run: () => docFormatPaste() },
    { id: "page-break", icon: "ph:file-dashed", label: "Page break: what follows starts a new page when printed", keys: "none", prose: true,
      run: () => applyMarkdown("pagebreak") },
    { id: "insert-footnote", icon: "ph:push-pin", label: "Insert a footnote", keys: "Ctrl+Alt+E", prose: true,
      run: () => applyMarkdown("footnote") },
    { id: "renumber-footnotes", icon: "ph:list-numbers", label: "Renumber footnotes in reading order", keys: "none", prose: true,
      run: () => applyMarkdown("renumber") },
    { id: "insert-source", icon: "ph:quotes", label: "Cite a source", keys: "none", prose: true, words: "citation reference bibliography footnote quote harvard apa mla",
      run: () => applyMarkdown("cite") },
    { id: "styles", icon: "ph:paint-brush", label: "Styles: title, headings, body, quote, caption, code", keys: "none", prose: true, words: "style gallery sets report academic font heading word",
      run: () => docStyles.open() },
    { id: "insert-citation", icon: "ph:quotes", label: "Insert a citation by key", keys: "none", prose: true,
      run: () => applyMarkdown("citekey") },
    { id: "insert-references", icon: "ph:books", label: "Bibliography", words: "references sources list", keys: "none", prose: true,
      run: () => applyMarkdown("references") },
    ...docRefs.paletteRows(),
    { id: "insert-signature", icon: "ph:signature", label: "Insert a signature block", keys: "none", prose: true,
      run: () => applyMarkdown("signature") },
    { id: "insert-sections", icon: "ph:graph", label: "Insert a graph of this document's linked sections", keys: "none", prose: true,
      run: () => applyMarkdown("sections") },
    { id: "insert-calculator", icon: "ph:calculator", label: "Open the calculator", keys: "Ctrl+Shift+'",
      prose: true, run: () => applyMarkdown("calculator") },
    { id: "view-edit", icon: "ph:pencil-simple", label: "Edit this document", keys: "none", prose: true,
      run: () => setDocView(lastEditView) },
    { id: "view-read", icon: "ph:book-open", label: "Read this document", keys: "none", prose: true,
      run: () => setDocView("rendered") },
    { id: "formatting", icon: "ph:text-aa", label: "Show or hide the formatting toolbar", keys: "Ctrl+Shift+X", prose: true,
      run: () => toggleDocToolbar() },
    { id: "focus", icon: "ph:corners-out", label: "Focus mode: only the page, the whole window", keys: "F11",
      run: () => docRunControl("doc-focus-toggle", "Focus mode") },
    { id: "typewriter", icon: "ph:arrows-in-line-horizontal", label: "Typewriter scrolling", keys: "none", prose: true,
      run: () => docRunControl("doc-typewriter", "Typewriter scrolling") },
    { id: "dim-others", icon: "ph:circle-half-tilt", label: "Dim every paragraph but this one", keys: "none", prose: true,
      run: () => docRunControl("doc-dim-others", "Dimming") },
    { id: "serif", icon: "ph:text-aa", label: "Serif reading face", keys: "none", prose: true,
      run: () => docRunControl("doc-serif", "The serif face") },
    { id: "copy-formatted", icon: "ph:copy", label: "Copy as formatted text, to paste into Word or an email", keys: "none", prose: true,
      run: () => docCopyFormatted() },
    { id: "paste-special", icon: "ph:clipboard-text", label: "Paste special: plain text, Markdown source, code, quote, table, link or checklist", keys: "none", prose: true,
      run: () => docPasteSpecialMenu() },
    { id: "paste-plain", icon: "ph:clipboard-text", label: "Paste as plain text", keys: "Ctrl+Shift+V",
      prose: true, run: () => docPasteSpecial("plain") },
    { id: "paste-source", icon: "ph:file-code", label: "Paste as Markdown source, no conversion", keys: "none", prose: true,
      run: () => docPasteSpecial("source") },
    { id: "paste-match", icon: "ph:text-indent", label: "Paste matching the surrounding text, list marks and quotes carried on", keys: "none", prose: true,
      run: () => docPasteSpecial("match") },
    { id: "paste-code", icon: "ph:code-block", label: "Paste as a code block", keys: "none", prose: true,
      run: () => docPasteSpecial("code") },
    { id: "paste-quote", icon: "ph:quotes", label: "Paste as a quote", keys: "none", prose: true,
      run: () => docPasteSpecial("quote") },
    { id: "paste-table", icon: "ph:table", label: "Paste as a table, from a spreadsheet or CSV", keys: "none", prose: true,
      run: () => docPasteSpecial("table") },
    { id: "paste-link", icon: "ph:link", label: "Paste as a link, over the selected words", keys: "none", prose: true,
      run: () => docPasteSpecial("link") },
    { id: "paste-checklist", icon: "ph:check-square", label: "Paste as a checklist, one line per item", keys: "none", prose: true,
      run: () => docPasteSpecial("checklist") },
    { id: "text-size", icon: "ph:text-aa", label: "Text size: small, medium or large", keys: "none", prose: true,
      run: () => docRunControl("doc-text-size", "Text size") },
    { id: "line-spacing", icon: "ph:arrows-vertical", label: "Line spacing: compact, comfortable or relaxed", keys: "none", prose: true,
      run: () => docRunControl("doc-line-spacing", "Line spacing") },
    //: Paragraph alignment (documents-md-actions.js). No chords: Ctrl+Shift+L, E and R are the theme, the selection menu and
    //: meeting recording app-wide, and Ctrl+Shift+J is the browser's console, which a page cannot take.
    { id: "align-left", icon: "ph:text-align-left", label: "Align left", keys: "none", prose: true,
      run: () => applyMarkdown("align-left") },
    { id: "align-center", icon: "ph:text-align-center", label: "Align centre", keys: "none", prose: true,
      run: () => applyMarkdown("align-center") },
    { id: "align-right", icon: "ph:text-align-right", label: "Align right", keys: "none", prose: true,
      run: () => applyMarkdown("align-right") },
    { id: "align-justify", icon: "ph:text-align-justify", label: "Justify", keys: "none", prose: true,
      run: () => applyMarkdown("align-justify") },
    { id: "stats", icon: "ph:chart-bar", label: "Document statistics: words, reading ease, repeated words", keys: "none",
      prose: true, run: () => docRunTextTool("stats") },
    { id: "case-upper", icon: "ph:text-aa", label: "Selection to UPPER CASE", keys: "none",
      run: () => docRunTextTool("upper") },
    { id: "case-lower", icon: "ph:text-aa", label: "Selection to lower case", keys: "none",
      run: () => docRunTextTool("lower") },
    { id: "case-title", icon: "ph:text-aa", label: "Selection to Title Case", keys: "none", prose: true,
      run: () => docRunTextTool("title") },
    { id: "case-sentence", icon: "ph:text-aa", label: "Selection to Sentence case", keys: "none", prose: true,
      run: () => docRunTextTool("sentence") },
    { id: "sort-asc", icon: "ph:sort-ascending", label: "Sort the selected lines A to Z", keys: "none",
      run: () => docRunTextTool("sort-asc") },
    { id: "sort-desc", icon: "ph:sort-descending", label: "Sort the selected lines Z to A", keys: "none",
      run: () => docRunTextTool("sort-desc") },
    { id: "unique", icon: "ph:funnel", label: "Remove duplicate lines from the selection", keys: "none",
      run: () => docRunTextTool("unique") },
    { id: "number-headings", icon: "ph:list-numbers", label: "Number the headings (1, 1.1, 1.2)", keys: "none", prose: true,
      run: () => docRunTextTool("number-headings") },
    { id: "unnumber-headings", icon: "ph:list-numbers", label: "Remove the heading numbers", keys: "none", prose: true,
      run: () => docRunTextTool("unnumber-headings") },
    { id: "date-iso", icon: "ph:calendar-blank", label: "Insert today's date as year-month-day", keys: "none",
      run: () => docRunTextTool("date-iso") },
    { id: "date-long", icon: "ph:calendar-blank", label: "Insert today's date in words", keys: "none",
      run: () => docRunTextTool("date-long") },
    { id: "time", icon: "ph:clock", label: "Insert the time", keys: "none",
      run: () => docRunTextTool("time") },
    { id: "goal", icon: "ph:target", label: "Set a word goal", keys: "none", prose: true,
      run: () => docRunControl("doc-word-goal", "The word goal") },
    { id: "ai", icon: "ph:sparkle", label: "Ask Atlas to edit this document", keys: "none",
      run: () => docRunControl("doc-ai", "AI editing") },
    { id: "extract", icon: "ph:scissors", label: "Extract notes from this document", keys: "none", prose: true,
      run: () => docRunControl("doc-extract", "Extracting notes") },
    { id: "map-headings", icon: "ph:tree-structure", label: "Map this document's headings", keys: "none", prose: true,
      run: () => docRunControl("doc-map-headings", "Mapping the headings") },
    { id: "history", icon: "ph:clock-counter-clockwise", label: "Every version this document has had", keys: "none",
      run: () => docRunControl("doc-history", "Version history") },
    { id: "connections", icon: "ph:graph", label: "What this document is joined to", keys: "none",
      run: () => docRunControl("doc-connections", "Connections") },
    { id: "page-view", icon: "ph:file-text", label: "Page view: the page as it prints", keys: "none", prose: true,
      run: () => docRunControl("doc-page-view-menu", "Page view") },
    { id: "export-md", icon: "ph:download-simple", label: "Download as .md", keys: "none", prose: true,
      run: () => docRunControl("doc-export-md", "The markdown export") },
    { id: "export-word", icon: "ph:file-doc", label: "Download as Word (.docx)", keys: "none", prose: true,
      run: () => docRunControl("doc-export-word", "The Word export") },
    { id: "export-txt", icon: "ph:text-t", label: "Download as .txt", keys: "none", prose: true,
      run: () => docRunControl("doc-export-txt", "The plain text export") },
    { id: "export-slides", icon: "ph:presentation-chart", label: "Download as a slide deck (.html)", keys: "none", prose: true,
      run: () => docRunControl("doc-export-slides", "The slide deck export") },
    { id: "export-pdf", icon: "ph:file-pdf", label: "Print or export (PDF, Word, HTML)", keys: "none",
      run: () => docRunControl("doc-export-pdf", "The PDF export") },
    //: `code: true` rows are offered by the palette only while a code
    //: document is open; the shortcut sheet lists them always, marked by
    //: their wording as being for code.
    //: What CodeMirror's keymaps already do in a code file; the rows put them in the shortcut sheet (L-documents-216).
    { id: "line-comment", icon: "ph:chat-teardrop-text", label: "Toggle a line comment", keys: "Ctrl+/", code: true, run: null },
    { id: "move-line", icon: "ph:arrows-down-up", label: "Move the line up or down", keys: "Alt+↑ / Alt+↓", code: true, run: null },
    { id: "copy-line", icon: "ph:copy", label: "Copy the line up or down", keys: "Shift+Alt+↑ / Shift+Alt+↓", code: true, run: null },
    { id: "delete-line", icon: "ph:trash", label: "Delete the line", keys: "Ctrl+Shift+K", code: true, run: null },
    { id: "next-match", icon: "ph:cursor-text", label: "Add the next match to the selection", keys: "Ctrl+D", code: true, run: null },
    { id: "add-cursor", icon: "ph:cursor-text", label: "Add a cursor", keys: "Alt+click", code: true, run: null },
    { id: "complete", icon: "ph:list-magnifying-glass", label: "Suggest completions", keys: "Ctrl+Space", code: true, run: null },
    { id: "format", icon: "ph:brackets-curly", label: "Format the code, or the selected lines", keys: "Shift+Alt+F",
      code: true, run: () => docRunControl("doc-code-format", "Formatting") },
    { id: "quick-fix", icon: "ph:wrench", label: "Quick fixes, or writing suggestions, at {name:theCursor|low}", keys: "Alt+Enter",
      code: true, run: () => docOpenCodeFixes() },
    //: CodeMirror's default keymap has always bound this chord; the row is what
    //: puts it in the palette and the shortcut sheet (INBOX 402).
    { id: "block-comment", icon: "ph:brackets-angle", label: "Block comment around the selection", keys: "Shift+Alt+A",
      code: true, run: () => docCodeCommentAtCaret(docSurface(), true) },
    //: Emmet's editing commands (INBOX 402). No chord: VS Code has none for
    //: them either, and every free one is spoken for by something commoner.
    { id: "emmet-wrap", icon: "ph:brackets-angle", label: "Wrap the selection with an Emmet abbreviation", keys: "none",
      code: true, run: () => docEmmetWrap() },
    { id: "emmet-balance-out", icon: "ph:arrows-out-line-horizontal", label: "Select the enclosing tag (Emmet balance outward)", keys: "none",
      code: true, run: () => docEmmetBalance(false) },
    { id: "emmet-balance-in", icon: "ph:arrows-in-line-horizontal", label: "Select the tag inside (Emmet balance inward)", keys: "none",
      code: true, run: () => docEmmetBalance(true) },
    //: VS Code's Ctrl+Shift+O works in the editor too; elsewhere the registry gives it to a
    //: new chat. The outline panel lists the same symbols.
    { id: "symbols", icon: "ph:list-magnifying-glass", label: "Go to a symbol in this file", keys: "Ctrl+Alt+O",
      code: true, run: () => docOpenSymbols() },
    { id: "run-timeout", icon: "ph:timer", label: "Set the run time limit", keys: "none",
      code: true, run: () => docSetRunTimeout() },
    { id: "definition", icon: "ph:arrow-square-in", label: "Go to where the name at {name:theCursor|low} is defined", keys: "F12",
      code: true, run: () => docGoToDefinition() },
    { id: "references", icon: "ph:list-magnifying-glass", label: "Find uses of the name at {name:theCursor|low}", words: "references usages list every use", keys: "Shift+F12",
      code: true, run: () => docShowReferences() },
    { id: "rename-symbol", icon: "ph:pencil-simple", label: "Rename the name at {name:theCursor|low} everywhere in this file", words: "symbol variable function refactor", keys: "F2",
      code: true, run: () => docShowReferences.rename() },
    //: Every find chord named in one list, since Ctrl+G reads by file type
    //: (VS Code's Go to line in code, find next in prose, where F3 does it
    //: too and is the key listed; audit 1028 D32).
    { id: "replace-here", icon: "ph:swap", label: "Find and replace in this document", keys: "Ctrl+H",
      run: () => docOpenReplace() },
    { id: "goto-line", icon: "ph:arrow-line-down", label: "Go to a line", keys: "Ctrl+G",
      code: true, run: () => docCmView && window.CM6.search.gotoLine(docCmView) },
    //: Prose has Ctrl+G for find next, so its Go to line takes Ctrl+Alt+G (DOCUMENTS_PLAN 23 L4).
    { id: "goto-line-text", icon: "ph:arrow-line-down", label: "Go to a line in this text", keys: "Ctrl+Alt+G",
      prose: true, run: () => docCmView && window.CM6.search.gotoLine(docCmView) },
    { id: "goto-heading", icon: "ph:text-h", label: "Go to a heading", keys: "none",
      prose: true, run: () => docGoToHeading() },
    { id: "find-next", icon: "ph:arrow-down", label: "Find the next match", keys: "F3",
      prose: true, run: () => docCmView && window.CM6.search.findNext(docCmView) },
    //: The listener near `docFindingKeyBox` takes the keys; these rows put them
    //: in the palette and the shortcut sheet (L-ui-modernisation-14).
    { id: "finding-next", icon: "ph:arrow-circle-down", label: "Go to the next writing suggestion", keys: "F8",
      prose: true, run: () => docGoToFinding(docFindingStep(docActiveBox() || docSurface(), false)) },
    { id: "finding-previous", icon: "ph:arrow-circle-up", label: "Go to the previous writing suggestion", keys: "Shift+F8",
      prose: true, run: () => docGoToFinding(docFindingStep(docActiveBox() || docSurface(), true)) },
    //: The chord is on the quick-fix row: one chord, one row (the shortcut sheet lists it once).
    { id: "finding-here", icon: "ph:lightbulb", label: "Suggestions for the word at {name:theCursor|low}", keys: "none",
      prose: true, run: () => {
        const finding = docFindingAtOffset(docOffsetOf(docActiveBox() || docSurface()) ?? -1);
        if (finding) docOpenSuggestFor(finding, true);
      } },
    { id: "find-documents", icon: "ph:magnifying-glass", label: "Find in every document", keys: "Ctrl+Shift+F",
      run: () => docFindInDocuments() },
    { id: "replace-documents", icon: "ph:swap", label: "Replace in every document", keys: "none",
      run: () => openDocReplace() },
    { id: "run", icon: "ph:play", label: "Run this file and show its output", keys: "Ctrl+Shift+Enter",
      code: true, runs: true, run: () => docRunCode() },
    { id: "run-tests", icon: "ph:flask", label: "Run the tests in this file", keys: "none",
      code: true, runs: true, run: () => docRunCode({ mode: "test" }) },
    { id: "run-selection", icon: "ph:text-indent", label: "Run the selected lines", keys: "Shift+Enter",
      code: true, runs: true, run: () => docRunSelection() },
    { id: "run-data", icon: "ph:notebook", label: "Pick the CSV file or tagged notes the next run may read", keys: "none",
      code: true, runs: true, run: () => docRunBits.data((data) => data.choose()) },
    //: The code panel (INBOX 788, documents-codekit.js).
    { id: "assistant", icon: "ph:sparkle", label: "Assistant: explain, fix, write tests or refactor", keys: "none",
      code: true, run: () => docCodeSideFrom("assist") },
    //: For prose too (INBOX 904 B18): there it lists the text sections.
    { id: "snippets", icon: "ph:puzzle-piece", label: "Snippets and sections: insert one, or save the selection as one", keys: "none",
      run: () => docCodeSideFrom("snippets") },
    { id: "run-cell", icon: "ph:rows", label: "Run the cell at {name:theCursor|low} (between # %% markers)", keys: "Ctrl+Enter",
      code: true, runs: true, run: () => docRunCell() },
    //: Brief 70 (DOCUMENTS_PLAN 23, I2): Debug on VS Code's own keys, bound in
    //: the editor by `docDebugExtension` for the kinds it steps.
    { id: "debug", icon: "ph:bug", label: "Debug this file, or continue to the next breakpoint", keys: "F5",
      code: true, run: () => docDebugAct("continue") },
    { id: "debug-breakpoint", icon: "ph:circle", label: "Add or remove a breakpoint on {name:theCursor|low}'s line", keys: "F9",
      code: true, run: () => docDebugToggleHere() },
    { id: "debug-over", icon: "ph:arrow-bend-down-right", label: "Step over the line (while debugging)", keys: "F10",
      code: true, run: () => docDebugAct("over") },
    //: F11 is Focus mode's ("focus" above) except while a session is paused,
    //: as VS Code shares it between Step into and Full screen.
    { id: "debug-in", icon: "ph:arrow-elbow-down-right", label: "Step into the call (while debugging)", keys: "F11 while debugging",
      code: true, run: () => docDebugAct("in") },
    { id: "debug-out", icon: "ph:arrow-elbow-left-up", label: "Step out of the function (while debugging)", keys: "Shift+F11",
      code: true, run: () => docDebugAct("out") },
    { id: "debug-stop", icon: "ph:stop", label: "Stop the run, or debugging", keys: "Shift+F5",
      code: true, run: () => docDebugAct("stop") },
    { id: "line-numbers", icon: "ph:list-numbers", label: "Show or hide line numbers", keys: "none", words: "line numbers gutter",
      run: () => docToggleLineNumbers() },
    { id: "code-wrap", icon: "ph:text-align-left", label: "Wrap long lines in a code file", keys: "Alt+Z",
      code: true, run: () => docToggleCodeDraw("codeWrap") },
    { id: "whitespace", icon: "ph:paragraph", label: "Show whitespace in a code file", keys: "none",
      code: true, run: () => docToggleCodeDraw("whitespace") },
    //: Brief 42 (documents-ide.js). The two fold chords are CodeMirror's
    //: `foldKeymap`, bound since Phase 2; Ctrl+Shift+M is VS Code's.
    { id: "fold-all", icon: "ph:arrows-in-line-vertical", label: "Fold every block in a code file", keys: "Ctrl+Alt+[",
      code: true, run: () => docIdeCall("docIdeFoldAll", false) },
    { id: "unfold-all", icon: "ph:arrows-out-line-vertical", label: "Unfold every block in a code file", keys: "Ctrl+Alt+]",
      code: true, run: () => docIdeCall("docIdeFoldAll", true) },
    { id: "toggle-fold", icon: "ph:caret-line-down", label: "Fold or unfold the block at {name:theCursor|low}", keys: "Ctrl+Alt+.",
      code: true, run: () => docIdeCall("docIdeFoldAll", "toggle") },
    { id: "problems", icon: "ph:warning-circle", label: "List every problem in this file", keys: "Ctrl+Shift+M",
      code: true, run: () => docPanelToggle("problems") },
    { id: "problems-inline", icon: "ph:list-bullets", label: "List every problem in this file, inside the editor", keys: "none",
      code: true, run: () => docIdeCall("docIdeProblemsInline") },
    //: Brief 71 (I3, D8): the panel and its Console on VS Code's chords, the
    //: editor's palette, the split and this table as a sheet. The chords are
    //: answered in documents-ide.js (`docIdeKeydown`), which stops them before
    //: the registry's own Ctrl+Shift+P and Ctrl+Shift+Y.
    { id: "panel", icon: "ph:terminal-window", label: "Show or hide the panel: Output, Problems, Tests, Console", keys: "Ctrl+J",
      code: true, run: () => docPanelToggle(null) },
    { id: "console", icon: "ph:terminal", label: "Open the console: a line of Python or JavaScript in what the last run left", keys: "Ctrl+Shift+Y",
      code: true, run: () => docPanelToggle("console") },
    { id: "debug-panel", icon: "ph:bug", label: "Open the Debug tab: variables, watches, the call stack and breakpoints", keys: "Ctrl+Shift+D",
      code: true, run: () => docPanelToggle("debug") },
    { id: "command-palette", icon: "ph:command", label: "Run an editor command by name (also F1)", keys: "Ctrl+Shift+P",
      code: true, run: () => docIdeCall("docIdeOpenPalette") },
    { id: "split", icon: "ph:columns", label: "Split the editor: this file again, beside itself", keys: "Ctrl+\\",
      code: true, run: () => docIdeCall("docIdeToggleSplit") },
    { id: "outline", icon: "ph:tree-view", label: "Show the outline: this file's symbols, following {name:theCursor|low}", keys: "none",
      code: true, run: () => showDocSidebarSection("outline") },
    { id: "keybindings", icon: "ph:keyboard", label: "Every editor command and its key", keys: "Ctrl+K Ctrl+S",
      code: true, run: () => docIdeCall("docIdeOpenKeys") },
    { id: "minimap", icon: "ph:sidebar-simple", label: "Show the minimap in a code file", keys: "none",
      code: true, run: () => docIdeCall("docIdeToggleMinimap") },
    { id: "compare-version", icon: "ph:git-diff", label: "Compare with a saved version", keys: "none",
      code: true, run: () => docIdeCall("docIdeCompareMenu") },
    { id: "compare-revert", icon: "ph:arrow-counter-clockwise", label: "{name:putBackChange} at {name:theCursor|low}", keys: "none",
      code: true, run: () => docIdeCall("docIdeRevertAtCaret") },
    { id: "compare-stop", icon: "ph:x", label: "Stop comparing with a saved version", keys: "none",
      code: true, run: () => docIdeCall("docIdeStopCompare") },
  ]);
  //: **Only while a document is open and on screen.** The palette is reachable
  //: from every tab, and "Bold" run from the Notes tab would wrap a selection in
  //: a document nobody is looking at. `activeTab` is where the app keeps which
  //: tab is showing (navigation.js's `switchTab` writes it), so this asks the same
  //: question the tab bar answers.
  //:
  //: A row with no `run` is a keyboard-only move (Tab, Alt with an arrow): it
  //: belongs in the shortcut sheet, which is a list of what the keys do, and not
  //: in a palette, which is a list of things a press can perform.
  // DOC-COMMANDS-END
  //: **The one predicate for which commands fit a file type** (L-documents-298):
  //: `code` rows are for code files, `prose` rows for prose ones, and `runs` rows
  //: for a type the sandbox can run. A row with none of the three fits every type.
  function docCommandFits(command, type) {
    const code = !type.previewable;
    return (!command.code || code) && (!command.prose || !code) && (!command.runs || !!window.docRunnable?.(type));
  }

  function docPaletteCommands() {
    let tab = "";
    try {
      tab = prefs.get("activeTab", null) || "";
    } catch {
      //: Private mode. One group missing from the palette is the right failure.
      return [];
    }
    if (tab !== "documents" || !currentDoc) return [];
    return DOC_COMMANDS.filter((command) => command.run && docCommandFits(command, docFileType())).map((command) => ({
      group: "This document",
      label: `${command.icon} ${command.label}`,
      keywords: command.words || "",
      keys: command.keys === "none" ? "" : (command.alt || command.keys),
      run: command.run,
    }));
  }
  //: The `?` sheet's editor section, from the same table, so the two cannot
  //: disagree. Called by `openShortcuts` (settings-wiring.js) rather than wired here,
  //: because this file is in the Library's lazy bundle and the dialog can be
  //: opened before it has ever loaded: the section then simply says so.
  function renderDocShortcutSheet(list) {
    if (!list) return;
    list.replaceChildren();
    for (const command of DOC_COMMANDS) {
      if (!command.keys || command.keys === "none") continue;
      const li = document.createElement("li");
      const keys = document.createElement("span");
      keys.className = "shortcut-keys";
      //: One `<kbd>` per key, the shape the hand-written rows above it use, so
      //: a generated row and a written one are the same thing on screen.
      for (const chord of [command.keys, command.alt].filter(Boolean)) {
        if (chord !== command.keys) keys.append(" or ");
        for (const part of chord.split(/\s*\+\s*/)) {
          const kbd = document.createElement("kbd");
          kbd.textContent = part;
          keys.appendChild(kbd);
        }
      }
      const label = document.createElement("span");
      appName.put(label, command.says);
      li.append(keys, label);
      list.appendChild(li);
    }
  }
  //: **Go to a heading** (L-documents-317): the outline's own scan and jump (`docScanHeadings`, `jumpToDocLine`) behind
  //: the picker recipe, so a long document is reached by typing a few letters of a heading and Enter.
  function docGoToHeading() {
    const box = docSurface();
    if (!box) return;
    const headings = docScanHeadings(box.text);
    const shell = pickerDialog({ title: "Go to a heading", placeholder: "Find a heading…", searchLabel: "Find a heading" });
    const list = pickerListbox(shell, "Headings");
    const paint = () => {
      const term = shell.search.value.trim();
      const items = headings
        .filter((heading) => !term || heading.text.toLowerCase().includes(term.toLowerCase()))
        .map((heading) => ({ icon: "ph:text-h", label: heading.text, about: `Level ${heading.level}, line ${heading.line + 1}`, value: heading.line }));
      list.fill(items, term, pickerEmpty("headings", term, "ph:text-h", "Start a line with # to make one."));
    };
    shell.search.addEventListener("input", paint);
    paint();
    shell.open((line) => {
      if (line === null || line === undefined) return;
      jumpToDocLine(line);
    });
  }

  //: **Reordering the document from its outline** (DOCUMENTS_PLAN Phase 4 item
  //: 3, PLAN D6). Dragging a row moves the *section*, the heading and everything
  //: under it down to the next heading at the same level or shallower, which is
  //: what a reader means by "move Results above Method".
  //:
  //: **The lines are re-scanned at the moment of the drop, never taken from the
  //: outline's own rows.** The outline is rebuilt on a pause in typing, so a row
  //: dragged a keystroke after an edit carries line numbers from the document as
  //: it was, and moving that run would cut the wrong paragraphs out of the
  //: middle of the text. `docScanHeadings` costs one pass over a string this
  //: file already holds.
  //:
  //: The write goes through the surface's own `text` setter, which diffs prefix
  //: and suffix and dispatches the smallest change that gets there, so a move is
  //: one undo step rather than a whole-document replacement.
  function docOutlineMoveSection(fromIndex, toIndex, after) {
    const box = docSurface();
    if (!box) return false;
    const text = box.text;
    const lines = text.split("\n");
    const headings = docScanHeadings(text);
    if (!headings[fromIndex] || !headings[toIndex]) return false;
    const src = docSectionRange(headings, fromIndex, lines.length);
    const dst = after
      ? docSectionRange(headings, toIndex, lines.length).to
      : headings[toIndex].line;
    //: **A section cannot be dropped inside itself**, which is what dragging a
    //: parent onto one of its own children asks for: the block would be cut out
    //: and put back into a hole that no longer exists. Refused rather than
    //: clamped, because there is no sensible place a reader could have meant.
    if (dst > src.from && dst < src.to) return false;
    if (dst === src.from) return false;
    const block = lines.slice(src.from, src.to);
    //: The last section of a document usually has no blank line after it, so
    //: moving it up would weld its last paragraph to the next heading. One
    //: blank line, and only when it is actually missing: everything else about
    //: the block's spacing is the writer's and is carried across untouched.
    if (block.length && block[block.length - 1].trim()) block.push("");
    const rest = [...lines.slice(0, src.from), ...lines.slice(src.to)];
    const at = dst > src.from ? dst - (src.to - src.from) : dst;
    rest.splice(at, 0, ...block);
    box.text = rest.join("\n");
    //: The outline is what was just dragged, so it is redrawn now rather than
    //: on the next pause: a list that still shows the old order for half a
    //: second reads as a drop that did not take.
    renderDocOutline();
    announce(`\u201c${headings[fromIndex].text}\u201d moved.`);
    return true;
  }
  //: Which side of a row the pointer is on. The midpoint, which is the rule
  //: every list with a drop line uses, and the only one that lets a reader
  //: place a section at the very end of a document.
  function docOutlineDropAfter(row, clientY) {
    const box = row.getBoundingClientRect();
    return clientY > box.top + box.height / 2;
  }
  function docOutlineClearDrop() {
    for (const row of document.querySelectorAll("#doc-outline .is-drop-before, #doc-outline .is-drop-after")) {
      row.classList.remove("is-drop-before", "is-drop-after");
    }
  }
  //: **The keyboard half, which a drag can never be.** Alt with an arrow moves
  //: the focused row's section past its neighbour, which is the same move the
  //: drag makes and the only one this panel can offer somebody who is not using
  //: a pointer. Alt because a bare arrow moves between rows and Ctrl+arrow is
  //: the browser's own word jump; the same chord Notion and Obsidian use for
  //: moving a block.
  //:
  //: Past its *neighbour in the outline*, not its sibling at the same level: the
  //: rows are what the reader can see, and a rule that skipped rows would move
  //: a section past things it looked like it was next to.
  function docOutlineNudge(index, direction) {
    const headings = docScanHeadings(docText());
    const to = index + direction;
    if (!headings[index] || !headings[to]) return false;
    //: Downwards the section has to land *after* the row below it, upwards
    //: *before* the row above: "after" and "before" are the same two words the
    //: drop uses, so both routes end in one move function.
    //: **Asked for before the move, not after.** The write dispatches a
    //: transaction, which schedules the facts pass, which redraws this outline
    //: again a beat later: focusing a row here would put the ring on an element
    //: that is replaced milliseconds afterwards, and the measurement of that is
    //: `document.activeElement` coming back as `<body>`. So the row is named and
    //: every render restores it until the reader moves on (`docOutlineFocusKey`
    //: at the end of `renderDocOutline`).
    docOutlineFocusKey = docOutlineFoldKey(headings[index]);
    return docOutlineMoveSection(index, to, direction > 0);
  }

  //: Drag to reorder: the listeners of one outline row, wired only when the row is a
  //: section that may move (see the call in `renderDocOutline`).
  function docOutlineWireDrag(li, heading, index) {
    li.draggable = true;
    li.addEventListener("dragstart", (event) => {
      docOutlineDragIndex = index;
      li.classList.add("is-dragging");
      event.dataTransfer.effectAllowed = "move";
      //: Something has to be set or Firefox refuses to start the drag, and
      //: the heading's own text is the honest thing to carry: dropped into
      //: any other editor it reads as what was dragged.
      event.dataTransfer.setData("text/plain", heading.text);
    });
    li.addEventListener("dragend", () => {
      docOutlineDragIndex = -1;
      li.classList.remove("is-dragging");
      docOutlineClearDrop();
    });
    li.addEventListener("dragover", (event) => {
      if (docOutlineDragIndex === -1 || docOutlineDragIndex === index) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
      const after = docOutlineDropAfter(li, event.clientY);
      docOutlineClearDrop();
      li.classList.add(after ? "is-drop-after" : "is-drop-before");
    });
    li.addEventListener("dragleave", () => li.classList.remove("is-drop-before", "is-drop-after"));
    li.addEventListener("drop", (event) => {
      if (docOutlineDragIndex === -1 || docOutlineDragIndex === index) return;
      event.preventDefault();
      const from = docOutlineDragIndex;
      const after = docOutlineDropAfter(li, event.clientY);
      docOutlineDragIndex = -1;
      docOutlineClearDrop();
      if (!docOutlineMoveSection(from, index, after)) {
        toast("That section cannot go inside itself.", "info");
      }
    });
  
  }
  //: **The parse in slices, not in one task** (L-documents-292). The parser only works ahead of the view by about 100,000 characters, so a 5,000-line file is never whole on its own, and asking for the whole tree here ran the rest of the parse as one task of up to 50 ms. 10 ms at a time the work is kept (the parse context is shared), the rows stay as they are, and the walk comes once the tree is whole.
  function docOutlineParsePending() {
    //: A file with no grammar (a CSV) has no tree to wait for: the wait ran its whole four seconds with the last document's trail on screen.
    if (!docCmView.state.facet(window.CM6.language.language)) return false;
    const waits = (renderDocOutline.waits || 0) + 1;
    if (waits <= 200 && !window.CM6.language.ensureSyntaxTree(docCmView.state, docCmView.state.doc.length, 10)) {
      renderDocOutline.waits = waits;
      clearTimeout(renderDocOutline.retry);
      renderDocOutline.retry = setTimeout(renderDocOutline, 20);
      return true;
    }
    renderDocOutline.waits = 0;
    return false;
  }
  //: The heading count and the filter box, which follow the headings and the filter text.
  renderDocOutline.chrome = function (headings, needle, shownCount) {
    const count = $("doc-outline-count");
    //: "3 of 18" while filtering, because a bare "3" over a list somebody has
    //: just narrowed reads as a document with three headings in it.
    if (count) {
      count.textContent = !headings.length
        ? ""
        : needle
          ? `${shownCount} of ${headings.length}`
          : String(headings.length);
    }
    //: The box appears with the headings that make it worth having, and takes
    //: its own text with it when it goes: a filter left set on a control nobody
    //: can see is an outline that is mysteriously short.
    const filterBox = $("doc-outline-filter");
    if (filterBox) {
      const wanted = headings.length >= DOC_OUTLINE_FILTER_FROM;
      if (!wanted && filterBox.value) filterBox.value = "";
      (filterBox.closest(".search-field") || filterBox).classList.toggle("hidden", !wanted);
    }
  };
  //: A code file has no headings to write: its outline is its functions and classes.
  renderDocOutline.emptyWords = () => (docFileType().previewable
    ? "Headings you write appear here, and each one jumps to its place in the document."
    : "Functions, classes and other named parts appear here, and each one jumps to its line.");
  function renderDocOutline() {
    const list = $("doc-outline");
    const wrap = $("doc-outline-wrap");
    if (!list || !wrap) return;
    //: Read first, before this writes a row (INBOX 1530 c): the caret's line was
    //: asked after the rows were rebuilt, so the editor's geometry was laid out
    //: again inside the open (18 to 107 ms forced, the 1530 sweep).
    const where = docWhereLine();
    const text = docText();
    const lines = text.split("\n");
    //: A code file's outline is its symbols (INBOX 402), a markdown file's its
    //: headings; the same rows, the same breadcrumb. Never a code file read
    //: as markdown: every `# comment` in a Python file was a heading here.
    const fileType = docFileType();
    let headings = [];
    if (fileType.previewable) headings = docScanHeadings(text);
    else if (docCmView && window.CM6) { if (docOutlineParsePending()) return; headings = docCodeSymbols(window.CM6, docCmView.state, fileType.ext); }
    //: Section links (L-documents-49): the `[[#^name|why]]` links between labelled sections, listed under Comments.
    docMathRender.sections.links(fileType.previewable ? text : "");

    //: **The tasks in each section, counted.** DOCUMENTS_PLAN Phase 3 item 2
    //: asks for "task lists with progress in the outline", and the outline is
    //: where it belongs rather than beside the list itself: a checklist knows
    //: how far along it is by being read, and what a reader cannot see from the
    //: text is how far along the *section* is without scrolling to the end of
    //: it.
    //:
    //: A heading counts its whole subtree, not the lines before the next
    //: heading of any level: "Release" showing 0/0 while the three sub-sections
    //: under it hold every task in the document would be a count that is
    //: accurate and useless. Fenced code is skipped, for the same reason the
    //: headings above skip it.
    headings.forEach((heading, index) => {
      let end = lines.length;
      for (let next = index + 1; next < headings.length; next += 1) {
        if (headings[next].level <= heading.level) {
          end = headings[next].line;
          break;
        }
      }
      let done = 0;
      let total = 0;
      let fenced = false;
      for (let at = heading.line + 1; at < end; at += 1) {
        if (lines[at].trim().startsWith("```")) {
          fenced = !fenced;
          continue;
        }
        if (fenced) continue;
        const task = mdList.task(lines[at]);
        if (!task) continue;
        total += 1;
        if (task[1] !== " ") done += 1;
      }
      heading.tasks = total ? { done, total } : null;
    });

    //: **The Outline tab always shows an outline section, even with nothing in
    //: it.** It used to hide itself below two headings, which meant that opening
    //: the tab called Outline on a document without them showed a "References"
    //: heading, a button and a help link, and nothing that mentioned outlines at
    //: all. Reported as "the empty state is a bare heading with nothing under
    //: it". An empty state that says what fills it is the difference between a
    //: panel that is empty and a panel that looks broken.
    wrap.classList.remove("hidden");
    //: The count belongs beside the word, the way every other counted list in
    //: this sidebar reads, so the heading answers "how deep is this document"
    //: without the eye having to run down the list.
    const folds = docOutlineFolds();
    const needle = docOutlineFilterText();
    const visible = docOutlineVisibility(headings, needle, folds);
    const shownCount = visible.filter((row) => row.shown).length;
    renderDocOutline.chrome(headings, needle, shownCount);
    //: **Nothing the rows show has changed, so the rows stay.** This runs on
    //: every pause in the typing, and typing inside a paragraph changes no
    //: heading: rebuilding every row and then re-marking and re-scrolling the
    //: current one (two forced layouts) was the largest cost of typing in a
    //: long document (INBOX 424). Anything a row is drawn from is in the key.
    const outlineKey = JSON.stringify([
      headings.map((h) => [h.level, h.line, h.text, h.tasks && h.tasks.done, h.tasks && h.tasks.total, Boolean(h.symbol)]),
      needle, [...folds], visible.map((row) => [row.shown, row.foldable]),
    ]);
    if (outlineKey === docOutlineKey && docOutlineRows.length === headings.length && list.isConnected) {
      docOutlineState.headings = headings;
      renderDocCrumbs(where);
      return;
    }
    docOutlineKey = outlineKey;
    list.replaceChildren();
    const empty = $("doc-outline-empty");
    if (empty) {
      empty.classList.toggle("hidden", headings.length > 0);
      empty.textContent = headings.length
        ? ""
        : renderDocOutline.emptyWords();
    }
    docOutlineRows = [];
    //: Built off the page and put in once (L-documents-26): the pass over a 20k-word document's
    //: 1,176 headings measured 23.6 ms appending each row to the live list and 16 ms through one
    //: fragment (median of nine, load 3.5 to 4). The `:has()` invalidations stay (about 3,500 a pass).
    const rows = document.createDocumentFragment();
    headings.forEach((heading, index) => {
      const li = document.createElement("li");
      li.className = `outline-h${heading.level} outline-row`;
      li.classList.toggle("hidden", !visible[index].shown);
      //: **The fold control is a gutter at the row's left edge, the same width
      //: on every row**, drawn as a button where the heading has children under
      //: it and as an empty slot where it does not. It cannot go inside the row
      //: itself, which is already a `<button>` that jumps to the heading, and a
      //: button inside a button is neither valid nor reachable. It cannot step
      //: with the indent either: `.outline-link`'s own padding is what carries
      //: depth (05-sidebars-themes.css spends a paragraph on why the left edges
      //: have to line up), and a caret that moved with it would put the deepest
      //: rows' controls in four different columns.
      const twist = document.createElement(visible[index].foldable ? "button" : "span");
      twist.className = "outline-twist";
      if (visible[index].foldable) {
        const folded = folds.has(docOutlineFoldKey(heading));
        twist.type = "button";
        twist.setAttribute("aria-expanded", folded ? "false" : "true");
        twist.title = folded
          ? `Show what is under \u201c${heading.text}\u201d`
          : `Hide what is under \u201c${heading.text}\u201d`;
        twist.setAttribute("aria-label", twist.title);
        const glyph = document.createElement("i");
        glyph.className = folded ? "ph ph-caret-right" : "ph ph-caret-down";
        glyph.setAttribute("aria-hidden", "true");
        twist.appendChild(glyph);
        twist.addEventListener("click", () => {
          const key = docOutlineFoldKey(heading);
          const next = docOutlineFolds();
          if (next.has(key)) next.delete(key);
          else next.add(key);
          docOutlineSetFolds(next);
          //: Redrawn rather than toggled in place: the rows a fold hides are
          //: decided by one pass over the whole list (`docOutlineVisibility`),
          //: and a second way of deciding it here would be a second answer.
          renderDocOutline();
        });
      } else {
        twist.setAttribute("aria-hidden", "true");
      }
      li.appendChild(twist);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "outline-link";
      //: The words in their own box, so a long heading ends in an ellipsis and its task count keeps its room
      //: (the owner, 2026-11-05: "outlines just get cut off with no ellipsis and the numbers on the right dont even show").
      const words = document.createElement("span");
      words.className = "outline-text";
      words.textContent = heading.text;
      button.appendChild(words);
      button.title = `Jump to “${heading.text}”`;
      if (heading.tasks) {
        const chip = document.createElement("span");
        const { done, total } = heading.tasks;
        chip.className = done === total ? "outline-tasks outline-tasks-done" : "outline-tasks";
        chip.textContent = `${done}/${total}`;
        //: The chip is a number on a row that is already a link, so the row's
        //: own name has to carry what the number means: a screen reader reading
        //: "Design notes 2/5" is reading a fraction with no unit.
        button.title = `Jump to “${heading.text}”: ${done} of ${nounCount(total, "task")} done`;
        chip.setAttribute("aria-label", `${done} of ${nounCount(total, "task")} done`);
        button.appendChild(chip);
      }
      button.addEventListener("click", () => jumpToDocLine(heading.line));
      //: **Drag to reorder.** On the `li` rather than on the button, because the
      //: gutter's caret is inside the row too and a reader who grabs the caret
      //: means the row. `draggable` only while nothing is being filtered: the
      //: rows on screen are then a search result rather than the document's
      //: order, and dropping one "between" two rows that are not next to each
      //: other in the document is a position nobody could have meant.
      //: A symbol is not a section: a function dragged by its first line would
      //: take the lines up to the next symbol with it, which is not the
      //: function. Code rows jump; only headings move.
      if (!needle && !heading.symbol) {
        docOutlineWireDrag(li, heading, index);
      }
      button.addEventListener("keydown", (event) => {
        if (!event.altKey || (event.key !== "ArrowUp" && event.key !== "ArrowDown")) return;
        if (heading.symbol) return;
        event.preventDefault();
        if (!docOutlineNudge(index, event.key === "ArrowDown" ? 1 : -1)) {
          announce("That section cannot move any further.");
        }
      });
      li.appendChild(button);
      rows.appendChild(li);
      //: `row` as well as `button`, because the scroll-spy has to know whether
      //: the heading it wants to mark is on screen at all: a fold or a filter
      //: can hide the row the caret is in, and marking a hidden row is a mark
      //: nobody sees followed by a scroll to nothing.
      docOutlineRows.push({ line: heading.line, button, row: li });
    });
    list.appendChild(rows);
    //: The rows are new elements, so whatever was marked a moment ago is gone
    //: with them. Marked again here rather than waiting for the next scroll:
    //: the outline is rebuilt on a pause in typing, and a table of contents
    //: that forgets where you are every time you stop typing is worse than one
    //: that never knew.
    docOutlineMarked = -1;
    markDocOutline(where);
    //: **The focus ring, restored after a move rewrote the rows.** Kept across
    //: renders rather than applied once, because a move schedules a second
    //: render of its own (see `docOutlineNudge`), and given up the moment focus
    //: is somewhere this panel does not own: a reader who has gone back to
    //: typing must not have the ring yanked into the sidebar by a redraw.
    if (docOutlineFocusKey) {
      const active = document.activeElement;
      const ours = !active || active === document.body || list.contains(active);
      const wanted = ours
        ? headings.findIndex((heading) => docOutlineFoldKey(heading) === docOutlineFocusKey)
        : -1;
      if (!ours || wanted === -1) docOutlineFocusKey = "";
      else docOutlineRows[wanted]?.button.focus();
    }
    //: The breadcrumb reads this list rather than the document, so it is set
    //: here and the trail is redrawn on the same beat the outline is.
    docOutlineState.headings = headings;
    docOutlineState.crumbsKey = "";
    renderDocCrumbs(where);
  }
  let docOutlineKey = "";
  //: The row a move asked to keep the focus ring on, as a fold key (level and
  //: text), because that is the one name for a heading that survives the
  //: document being rewritten around it.
  let docOutlineFocusKey = "";
  let docOutlineDragIndex = -1;
  //: The source line at the top of the rendered page, from the line each block
  //: carries. Halved rather than walked: this runs on scroll, and a long
  //: document has thousands of blocks in reading order.
  function docPreviewTopLine() {
    const preview = $("doc-preview");
    const blocks = preview?.children || [];
    const edge = (preview?.getBoundingClientRect().top || 0) + 8;
    let low = 0;
    let high = blocks.length;
    while (low < high) {
      const mid = (low + high) >> 1;
      if (blocks[mid].getBoundingClientRect().bottom <= edge) low = mid + 1;
      else high = mid;
    }
    for (let at = Math.min(low, blocks.length - 1); at >= 0; at -= 1) {
      const line = Number(blocks[at].dataset.srcLine) - docPreviewLineShift;
      if (Number.isFinite(line)) return Math.max(0, line);
    }
    return 0;
  }
  //: The first line of the document that is on screen, zero-based.
  //:
  //: CodeMirror is asked where the top-left of its own scroller lands, which is
  //: exact and costs one hit test. `posAtCoords` with `precise` false never
  //: returns null, so a coordinate above the first line or below the last still
  //: answers with the nearest position rather than with nothing.
  //:
  //: The textarea fallback has no line-to-pixel map at all, so it estimates
  //: from the scroll fraction. That is honestly approximate, and it is the
  //: surface nobody has when the engine loads; saying so here is cheaper than a
  //: reader wondering why one branch is exact and the other is not.
  function docVisibleTopLine() {
    const box = docSurface();
    if (!box) return 0;
    if (box.kind === "codemirror") {
      const view = box.view;
      const rect = view.scrollDOM.getBoundingClientRect();
      //: Read view: the editor is hidden and measures nothing, and the page
      //: being read is the preview, so the place is asked of that instead.
      if (rect.height < 1) return docPreviewTopLine();
      const pos = view.posAtCoords({ x: rect.left + 4, y: rect.top + 4 }, false);
      const at = Math.max(0, Math.min(Number(pos) || 0, view.state.doc.length));
      return view.state.doc.lineAt(at).number - 1;
    }
    const range = box.scrollHeight - box.clientHeight;
    if (range <= 0) return 0;
    const lines = box.text.split("\n").length;
    return Math.round((box.scrollTop / range) * Math.max(0, lines - 1));
  }

  //: The file's surface: what other files call (L335).
  Object.assign(window, { DOC_COMMANDS, docPaletteCommands, renderDocShortcutSheet, renderDocOutline, docVisibleTopLine });

  //: The filter box's own wiring, once. `input` rather than a debounce: the
  //: work behind it is a pass over the headings this file already holds, not a
  //: request, and a debounce on a list that redraws in under a millisecond is
  //: latency bought for nothing.
  //:
  //: Escape clears it rather than closing anything, which is what Escape means
  //: in every other search box in this app, and it is the only way back to the
  //: whole outline that does not involve selecting the text first.
  onDomReady(() => {
    const box = $("doc-outline-filter");
    if (!box) return;
    box.addEventListener("input", () => renderDocOutline());
    box.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !box.value) return;
      event.stopPropagation();
      box.value = "";
      renderDocOutline();
    });
  });

  // --- the code editor: line numbers, indent, comment toggle ---------------------
  //
  // Asked for directly: a code file should have "code lines as well as language
  // detection and ctrl + / commenting or equivalent as well as indenting and
  // dedenting". All three are keystroke-level, which is why the file-type table
  // is fetched and cached rather than queried, see `loadDocFileTypes`.
  //
  // Built on the existing textarea rather than on a third-party code editor.
  // This app has no build step (`frontend/js/app.js` is served as-is), so a real
  // editor component would mean either a vendored bundle or a CDN, and the
  // three behaviours that were actually asked for are a few dozen lines each
  // against a textarea. What is genuinely lost by not using one is syntax
  // *colouring*, which needs a tokeniser per language; that is a separate
  // decision with a real dependency behind it, and pretending otherwise by
  // half-highlighting a few keywords would look worse than plain monospace.

  // --- Live preview: the same editor, with decorations on -----------------------
  //
  // ROADMAP item 0, asked for again directly: "the notion/obsidian live md
  // rendering after typing hybrid kind of md". The model both of those use, and
  // the one implemented here: **the document renders in place, and the markdown
  // markers hide themselves until the caret enters the thing they mark.** So
  // `**bold**` is bold while you read it and `**bold**` while you edit it, and
  // you never lose sight of the syntax you are actually typing.
  //
  // **What this replaces, and why it had to.** Until Phase 2 the Live view was a
  // second editor: one `<textarea>` per paragraph, the rest of the document
  // rendered to HTML beside them, the whole pane rebuilt whenever the prose
  // check ran. It worked, and it was honest about its own limits, but the cost
  // was structural. Measured in Chromium on the plan's own 20k-word document
  // (`scratchpad/ui-sweeps/doctype.js`): a single keystroke in Live produced
  // 1,178 markdown renders and a keydown p50 of 160 ms against a 30 ms gate,
  // because every debounced prose pass tore down and rebuilt every block in the
  // document. There is no tuning that fixes that shape; the pane has to stop
  // being a thousand elements.
  //
  // Decorations are the fix and they are also the better editor. One document,
  // one caret, one selection, one undo history, no block boundaries to fall
  // between, and only the *visible* lines are ever decorated
  // (`view.visibleRanges`), so the work per keystroke is a screenful rather than
  // a document. It is Obsidian's own architecture, which is what was asked for.
  //
  // **What was lost, said plainly:** the Notion-style block handle, its drag to
  // reorder and its move/duplicate/delete menu went with the block DOM. The
  // drag is back (`docLiveExtensions.dragHandle`, DX29), a gutter grip over the
  // one document that reuses the Alt+Up and Alt+Down move; the menu is still
  // DOCUMENTS_PLAN Phase 3's.

  // -----------------------------------------------------------------------------
  // The table commands: what the editor does with the model above
  // -----------------------------------------------------------------------------
  //
  // Everything here reads the caret, asks the model for a list of edits and
  // dispatches them. There is no second copy of a table anywhere in it, which is
  // what keeps Live and Source the same document rather than two renderings of
  // one.

  // --- rich paste: HTML from a web page, Word or Google Docs, as Markdown -------
  //
  // **A paste keeps its headings, emphasis, lists and links** (audit FEAT-04,
  // 2026-10-05). The only HTML paste handler was the table's, so copying from a
  // web page, Word or Google Docs (the commonest way text arrives in a writing
  // app) put plain text in: headings, bold, lists and every link's address
  // were gone. This walks the clipboard's HTML through `DOMParser` (which runs
  // no script and loads nothing) over an allowlist, and writes Markdown, the
  // document's own format, so what lands is ordinary text the editor already
  // draws. Anything not on the list contributes its text and nothing else.
  // Ctrl+Shift+V pastes plain text, as everywhere else.
  //
  // It takes the paste only when the HTML carries something plain text cannot
  // (a heading, emphasis, a list, a link, a quote, code, a picture, a table):
  // a code editor's copy is coloured spans and divs, and turning those into
  // paragraphs would break the code it was copying.
})();
