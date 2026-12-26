// documents-edit-keys.js: indent, comment toggle and table keys in the plain editor.
// Moved out of documents.js whole (L335) and wrapped: only what other files call goes on `window`; nothing here runs at load.
(() => {
  //: State that moved here from documents.js (L-documents-118).
  //: **The way out of an editor that takes the Tab key.** Owner: "on the
  //: documents editor, I can't press tab to indent without it selecting an
  //: element." Tab now indents in every document, prose as well as code, which
  //: is what every writing tool does and what the report asks for; the reason
  //: it was restricted to code files was never indentation, it was the exit:
  //: a Tab the editor always swallows leaves a keyboard user inside it with no
  //: way to reach the toolbar, the dock or the rest of the page.
  //:
  //: So the exit moves to the chord CodeMirror's own documentation recommends
  //: for exactly this trade (its `indentWithTab` carries the same warning):
  //: press Escape, then Tab, and the Tab is the browser's again. Escape is
  //: already this app's "leave what you are in" key everywhere else, so it is
  //: the one key a reader is most likely to try first, and it costs a writer
  //: nothing because nothing else in the editor consumes a plain Tab.
  //:
  //: The second way out is unchanged and needs nothing learned: Shift+Tab on a
  //: line with no indentation to remove falls through to the browser's own
  //: focus-backwards rather than doing nothing.
  let docTabEscapes = false;
  //: The lines a selection touches, as [firstLine, lastLine] and the character
  //: offsets that bracket them. Indent, dedent and comment-toggle all work on
  //: whole lines, and all three need exactly this.
  function docSelectedLines(box) {
    const value = box.value;
    const start = value.lastIndexOf("\n", box.selectionStart - 1) + 1;
    let end = value.indexOf("\n", box.selectionEnd);
    if (end === -1) end = value.length;
    // A selection ending exactly at a line start has not touched that line, 
    // without this, selecting one whole line by dragging comments out two.
    if (box.selectionEnd > box.selectionStart && box.selectionEnd === start) {
      end = box.selectionEnd;
    }
    return { start, end, text: value.slice(start, end) };
  }
  //: Replace a run of the textarea through the browser's own edit pipeline, so
  //: the native undo stack keeps working. Assigning `.value` wipes it, which
  //: would make Ctrl+Z stop working in exactly the editor where people press it
  //: most: the single most important detail in this whole section.
  function docReplaceRange(box, start, end, text) {
    //: CodeMirror has its own history and its own transaction pipeline, so the
    //: `execCommand` dance below is not only unnecessary there, it is wrong:
    //: `insertText` on a contenteditable goes through the browser rather than
    //: through the state, and the two would disagree about the document.
    if (box.kind === "codemirror") {
      box.replaceRange(start, end, text);
      return;
    }
    box.focus();
    box.setSelectionRange(start, end);
    if (!document.execCommand || !document.execCommand("insertText", false, text)) {
      // execCommand is deprecated and may be gone. Falling back to a direct
      // write loses native undo for that one edit, which beats the edit not
      // happening: and `markDocDirty` still runs, so nothing is lost.
      const value = box.value;
      box.value = value.slice(0, start) + text + value.slice(end);
    }
  }
  //: Reads the arming *and* clears it, so one Escape buys one Tab: an armed
  //: flag left standing would make the next Tab after any Escape, minutes and
  //: paragraphs later, throw the writer out of the editor.
  function docTakeTabEscape() {
    const armed = docTabEscapes;
    docTabEscapes = false;
    return armed;
  }
  //: Shift+Tab has something to do only when there is indentation under the
  //: selection (or a selection at all, which re-indents its lines). Otherwise
  //: it is the browser's, which is what keeps a flush-left caret from being a
  //: keyboard trap.
  //: A markdown list item, at whatever depth. Tab and Shift+Tab treat one of
  //: these as a *block* rather than as a run of characters: pressing Tab with
  //: the caret in the middle of "- alpha" indents the bullet, it does not push
  //: two spaces into the middle of the word, which is what every editor a
  //: writer has used does and what this one did not (measured, 2026-09-12:
  //: "- al|pha" plus Tab gave "- al  pha").
  const DOC_LIST_LINE = /^([ \t]*)([-*+]|\d+[.)])(\s)/;
  //: The number an ordered item at `indent` columns should carry, from the
  //: lines above `start`: its previous sibling's plus one, or 1 when a shallower
  //: line (the parent) or a break in the list comes first. Deeper lines are the
  //: sibling's children and are skipped over.
  function docOrderedNumberAt(value, start, indent) {
    const above = value.slice(0, Math.max(0, start - 1)).split("\n");
    for (let i = above.length - 1; i >= 0; i--) {
      const line = above[i];
      if (!line.trim()) continue;
      const m = /^([ \t]*)(?:(\d+)[.)]|[-*+])\s/.exec(line);
      if (!m) {
        if (/^\s/.test(line)) continue;
        return 1;
      }
      if (m[1].length > indent) continue;
      return m[1].length === indent && m[2] ? Number(m[2]) + 1 : 1;
    }
    return 1;
  }
  //: Only the document's own box is the document's edit: Tab in a note made an
  //: empty "Untitled document" (L-general-4600).
  function docEdited(box) {
    if (box.isDocument === false) return;
    markDocDirty();
    renderDocGutter();
  }
  function docCanOutdent(box) {
    if (!box) return false;
    if (box.selectionEnd > box.selectionStart) return true;
    return /^[ \t]/.test(docSelectedLines(box).text);
  }
  function indentDocSelection(box, outdent) {
    //: One undo step per Tab, not one per burst, see `docUndoBreak`.
    docUndoBreak();
    const type = docFileType();
    const unit = type.indent || "  ";
    const { start, end, text } = docSelectedLines(box);
    const multiline = text.includes("\n") || box.selectionEnd > box.selectionStart;
    //: Read before anything is replaced: an edit moves the surface's own
    //: selection, so a caret read afterwards is the engine's guess rather than
    //: where the writer was.
    const caretWas = box.selectionStart;

    // A list item is indented as a whole, from wherever the caret sits in it,
    // and Shift+Tab pulls it back the same way. `DOC_LIST_LINE` carries the
    // reason. The caret is kept where it was in the text rather than being
    // dropped at the line start or spread over the line: an indent that moves
    // the caret is an indent you have to recover from.
    if (!multiline && DOC_LIST_LINE.test(text)) {
      const caret = caretWas;
      const leading = text.match(/^[ \t]*/)[0];
      let next = leading;
      if (!outdent) {
        next = leading + unit;
      } else if (leading.startsWith(unit)) {
        next = leading.slice(unit.length);
      } else {
        next = leading.slice(Math.min(leading.length, unit.length));
      }
      if (next === leading) return; // nothing to remove: the caller lets Tab go
      //: A numbered item that changes level takes its place in the new list:
      //: indented under "1. a" it is the first of a nested list ("1."), and
      //: brought back out it is the parent's next number. Left alone it kept
      //: "2." in a list of one, which renders as "2." and counts from there.
      const digits = /^\d+/.exec(text.slice(leading.length))?.[0] || "";
      const number = digits ? String(docOrderedNumberAt(box.value, start, next.length)) : "";
      docReplaceRange(box, start, start + leading.length + digits.length, next + number);
      const moved = next.length - leading.length + number.length - digits.length;
      const at = Math.max(start + next.length, caret + moved);
      box.setSelectionRange(at, at);
      docEdited(box);
      return;
    }

    // A plain Tab with no selection inserts one indent at the caret, which is
    // what Tab does in every editor. Only a selection (or Shift+Tab) means
    // "re-indent these lines".
    if (!multiline && !outdent) {
      const at = box.selectionStart;
      docReplaceRange(box, at, box.selectionEnd, unit);
      //: **After the indent, said rather than assumed.** The textarea's
      //: `insertText` leaves the caret after what it inserted; the engine's
      //: `replaceRange` maps a caret sitting exactly at the insertion point to
      //: *before* it. Measured 2026-09-23 in both a code and a markdown
      //: document: Tab then "a" at the start of `int x;` gave `a    int x;`,
      //: so every Tab in the editor since the engine landed put the next
      //: keystroke on the wrong side of the indent it had just made.
      box.setSelectionRange(at + unit.length, at + unit.length);
      docEdited(box);
      return;
    }

    const lines = text.split("\n");
    const changed = lines.map((line) => {
      if (!outdent) return line ? unit + line : line;
      // Dedent removes one indent unit, or, for a line indented with the
      // wrong-width whitespace, which happens constantly in a pasted file, 
      // up to that many leading spaces. Removing nothing when the line is
      // flush left is correct, not a failure.
      if (line.startsWith(unit)) return line.slice(unit.length);
      const leading = line.match(/^[ \t]+/);
      if (!leading) return line;
      return line.slice(Math.min(leading[0].length, unit.length));
    });
    const joined = changed.join("\n");
    docReplaceRange(box, start, end, joined);
    if (box.selectionEnd > box.selectionStart || multiline) {
      box.setSelectionRange(start, start + joined.length);
    } else {
      //: A Shift+Tab with no selection is a caret gesture, so it leaves a
      //: caret. Selecting the whole line here (what this did until 2026-09-12)
      //: meant the next character typed replaced the line the writer had just
      //: dedented.
      const moved = joined.length - text.length;
      const at = Math.min(Math.max(start, caretWas + moved), start + joined.length);
      box.setSelectionRange(at, at);
    }
    docEdited(box);
  }
  function toggleDocComment(box) {
    if (docCodeCommentAtCaret(box)) return;
    docUndoBreak();
    const type = docFileType();
    const { start, end, text } = docSelectedLines(box);
    const lines = text.split("\n");

    if (type.line_comment) {
      const marker = type.line_comment;
      const real = lines.filter((line) => line.trim());
      // Uncomment only when *every* non-blank line is already commented. The
      // other way round (any line commented -> uncomment all) silently strips
      // a real comment that happened to be inside the selection.
      const allCommented =
        real.length > 0 && real.every((line) => line.trimStart().startsWith(marker));
      const changed = lines.map((line) => {
        if (!line.trim()) return line;
        if (allCommented) {
          const at = line.indexOf(marker);
          // Drop one following space if this put one there, so a round trip
          // of comment-then-uncomment gives back exactly the original line.
          const after = line.slice(at + marker.length);
          return line.slice(0, at) + (after.startsWith(" ") ? after.slice(1) : after);
        }
        // Inserted after the existing indentation, not at column zero: a
        // comment marker flush left inside an indented block is legal and ugly,
        // and is not what any editor does.
        const indent = line.match(/^[ \t]*/)[0];
        return `${indent}${marker} ${line.slice(indent.length)}`;
      });
      docReplaceRange(box, start, end, changed.join("\n"));
      box.setSelectionRange(start, start + changed.join("\n").length);
    } else if (type.block_comment) {
      // No line-comment form at all (HTML, XML, CSS). Toggling a line means
      // wrapping it: a prefix would produce a file that no longer parses.
      const [open, close] = type.block_comment;
      const trimmed = text.trim();
      const wrapped = trimmed.startsWith(open.trim()) && trimmed.endsWith(close.trim());
      const changed = wrapped
        ? trimmed.slice(open.trim().length, trimmed.length - close.trim().length).trim()
        : `${open}${text}${close}`;
      docReplaceRange(box, start, end, changed);
      box.setSelectionRange(start, start + changed.length);
    } else {
      // Plain text genuinely has no comment syntax. Doing nothing quietly is
      // right: there is no sensible thing to insert.
      return;
    }
    docEdited(box);
  }
  //: **A code document comments by the language at the caret** (INBOX 402),
  //: as VS Code does: one HTML file is three languages, so a line inside its
  //: `<script>` takes `//`, inside `<style>` `/* */`, and the markup
  //: `<!-- -->`; a JSX child takes `{/* */}`. The file-type table above has one
  //: marker per file and cannot know that; CodeMirror's own command reads the
  //: `commentTokens` of the grammar at the cursor. It keeps this function's
  //: rules (uncomment only when every non-blank line is commented, the marker
  //: after the indentation, a round trip exact; `tests/test_code_vscode.py`),
  //: with one difference, VS Code's: a block of lines takes its marker at the
  //: block's own indent, so the block keeps its shape. A grammar with no tokens
  //: falls through to the file-type marker; prose, Plain and the textarea
  //: fallback never come here.
  function docCodeCommentRun(CM, target, block) {
    return block ? CM.commands.toggleBlockComment(target) : CM.commands.toggleComment(target);
  }
  function docCodeCommentAtCaret(box, block = false) {
    const CM = window.CM6;
    const type = docFileType();
    if (!CM || !docCmView || box?.view !== docCmView || type.previewable || docView === "plain") return false;
    const view = docCmView;
    const target = { state: view.state, dispatch: (tr) => view.dispatch(tr) };
    if (!docCodeCommentRun(CM, target, block)) return false;
    markDocDirty();
    return true;
  }
  //: The table the caret is in, with the cell it is in, or null.
  function docTableContext(box = null) {
    const surface = box || docSurface();
    if (!surface) return null;
    const text = surface.text;
    const at = surface.selectionStart;
    const table = docTableParse(text, at);
    if (!table) return null;
    return { surface, text, table, cell: docTableCellAt(table, at) || { row: 0, col: 0 } };
  }
  //: One transaction for a whole operation, so Ctrl+Z takes back "insert a
  //: column" rather than the seven cell edits it was made of.
  function docTableDispatch(context, edits) {
    if (!edits || !edits.length) return false;
    const surface = context.surface;
    docUndoBreak();
    if (surface.kind === "codemirror") {
      surface.view.dispatch({
        changes: edits.map((edit) => ({ from: edit.from, to: edit.to, insert: edit.insert })),
        scrollIntoView: true,
        annotations: docCmIsolate(),
      });
      return true;
    }
    surface.value = docTableApplyEdits(surface.text, edits);
    finishMarkdownEdit(surface, surface.isDocument === false ? surface.id : "doc-content");
    return true;
  }
  //: Run an operation and put the caret in a named cell, with that cell's text
  //: selected so the next keystroke replaces it, which is what Tab does in every
  //: table editor the plan names.
  //:
  //: The selection is worked out *after* the edits have landed rather than
  //: predicted from the edits themselves: an insertion earlier in the table
  //: moves every offset after it, and a caret computed in the old coordinates is
  //: the classic way a table editor drops the caret a column to the left.
  function docTableGo(context, edits, row, col) {
    docTableDispatch(context, edits);
    const surface = context.surface;
    let table = docTableParse(surface.text, context.table.from);
    if (!table || !table.rows[row]) return true;
    if (col >= table.rows[row].cells.length) {
      //: The cell GFM pads into existence but the text does not have yet. It has
      //: to be real before the caret can sit in it, or the next keystroke lands
      //: at the end of the previous cell.
      docTableDispatch({ surface, text: surface.text }, docTableFillRowEdits(table, row, col));
      table = docTableParse(surface.text, context.table.from);
    }
    const span = table && docTableCellSpan(table, row, col);
    if (!span) return true;
    const raw = table.rows[row].cells[col];
    //: **An empty cell takes the caret after its first space, not its last.**
    //: A new row is written `|  |  |`, two spaces a cell, and the caret was put
    //: after both: measured, Tab out of the last cell and "Three" typed gave
    //: `|  Three|`, a cell that no longer matched a single other one in the
    //: table. One space in is where a person would have typed it by hand.
    if (!raw.trim()) {
      const at = span.from + Math.min(1, raw.length);
      surface.setSelectionRange(at, at);
      return true;
    }
    const lead = (/^[ \t]*/.exec(raw) || [""])[0].length;
    const tail = (/[ \t]*$/.exec(raw) || [""])[0].length;
    surface.setSelectionRange(span.from + lead, Math.max(span.from + lead, span.to - tail));
    return true;
  }
  //: Tab moves to the next cell and Shift+Tab to the previous one, which is the
  //: one gesture every editor in the plan's competitor table shares. Tab in the
  //: last cell adds a row, for the same reason: a table you have to reach for a
  //: menu to extend is a table people stop extending. The keydown listener at
  //: the end of this file is what calls it (`docTableTab`), because that
  //: listener already covers both surfaces.
  function docTableTabStep(backwards, from = null) {
    const context = from || docTableContext();
    if (!context) return false;
    const step = docTableStepCell(context.table, context.cell.row, context.cell.col, backwards ? -1 : 1);
    if (step) return docTableGo(context, [], step.row, step.col);
    if (backwards) return false;
    const rows = context.table.rows.length;
    return docTableGo(context, docTableAddRowEdits(context.table, rows - 1), rows, 0);
  }
  //: The caret at the end of a cell's words, for the gestures that move rather
  //: than select (Enter and the arrows): Tab selects the cell it lands in so
  //: typing replaces it, and an arrow that did the same would turn the next
  //: keystroke into a deletion.
  function docTableCaretTo(context, row, col) {
    const surface = context.surface;
    let table = context.table;
    if (!table.rows[row]) return false;
    if (col >= table.rows[row].cells.length) {
      docTableDispatch({ surface, text: surface.text }, docTableFillRowEdits(table, row, col));
      table = docTableParse(surface.text, table.from);
      if (!table) return true;
    }
    const span = docTableCellSpan(table, row, Math.min(col, table.rows[row].cells.length - 1));
    if (!span) return true;
    const raw = surface.text.slice(span.from, span.to);
    const tail = (/[ \t]*$/.exec(raw) || [""])[0].length;
    const at = raw.trim() ? span.to - tail : span.from + Math.min(1, raw.length);
    surface.setSelectionRange(at, at);
    return true;
  }
  //: Leave a table downwards through `docTableExitEdit`, the way out as data.
  function docTableExit(view, table, dropLast) {
    const out = docTableExitEdit(table, docStr(view.state.doc), dropLast);
    view.dispatch({ changes: out.changes, selection: { anchor: out.anchor }, scrollIntoView: true, userEvent: "input" });
    return true;
  }
  function docTableCtrlEnter(view) {
    const context = docTableContext();
    if (!context || context.surface.kind !== "codemirror" || context.surface.view !== view) return false;
    return docTableExit(view, context.table, false);
  }
  //: **Enter and the arrows in a Live table** (INBOX 425 i: "tables are still
  //: really annoying to use and edit in the documents live view"). Measured
  //: before this in `scratchpad/ui-sweeps/doctablework.js`: ArrowDown from the
  //: third column landed in the fourth and ArrowUp into the header a column
  //: off, because the editor moves by pixels over cells a grid has laid out;
  //: Enter in the last row made a row but sent the caret to its first column;
  //: and a table that ended the document (or began it) could not be left by
  //: the arrows at all, so the only way to write under it was Source view.
  //:
  //: Now, in Live, the arrows keep the column from row to row (a cell whose
  //: words wrap over several lines is walked through first, as any paragraph
  //: is), Enter goes to the same column one row down and adds the row at the
  //: end, and past the table's edge the arrows leave it, making the blank line
  //: markdown needs when there is nothing on that side yet. Source keeps the
  //: plain editor's keys: there the rows are text, and moving by column over
  //: unaligned pipes would be the surprise.
  function docTableKeyMove(view, key) {
    if (docView !== "live") return false;
    const sel = view.state.selection.main;
    if (!sel.empty || view.state.selection.ranges.length > 1) return false;
    const context = docTableContext();
    if (!context || context.surface.kind !== "codemirror" || context.surface.view !== view) return false;
    const { table, cell } = context;
    if (key === "Enter") {
      const last = table.rows[table.rows.length - 1];
      if (cell.row === table.rows.length - 1 && table.rows.length > 2 && !last.cells.some((c) => c.trim())) return docTableExit(view, table, true);
      //: A row typed by hand ends with its closing pipe: Enter there is the
      //: plain newline, so the next line is typed rather than found inside a
      //: cell (typed line by line, `| --- |` then Enter used to add an empty
      //: row and park the next line inside it).
      const line = view.state.doc.lineAt(sel.head);
      if (sel.head === line.to && line.text.trimEnd().endsWith("|")) return false;
      const next = docTableStepRow(table, cell.row, 1);
      if (next !== null) return docTableCaretTo(context, next, cell.col);
      const rows = table.rows.length;
      return docTableGo(context, docTableAddRowEdits(table, rows - 1), rows, cell.col);
    }
    const down = key === "ArrowDown";
    const moved = view.moveVertically(sel, down);
    const landed = docTableCellAt(table, moved.head);
    if (moved.head !== sel.head && landed && landed.row === cell.row && landed.col === cell.col) return false;
    const next = docTableStepRow(table, cell.row, down ? 1 : -1);
    if (next !== null) return docTableCaretTo(context, next, cell.col);
    if (down) return docTableExit(view, table, false);
    const doc = view.state.doc;
    if (table.from > 0) {
      view.dispatch({ selection: { anchor: table.from - 1 }, scrollIntoView: true });
    } else {
      view.dispatch({
        changes: { from: 0, insert: "\n\n" },
        selection: { anchor: 0 },
        scrollIntoView: true,
        userEvent: "input",
      });
    }
    return true;
  }
  //: **What a key may touch in a Live table cell** (bug hunt 2026-12-22). The grid hides the pipes, and the keys that work
  //: on a line of text ran through them: Home went in front of the row's first pipe and End past the next column, so the
  //: next word landed in another cell; Backspace held a moment too long ate the border and moved every value after it one
  //: column over; Delete joined the paragraph below onto the row; a typed `|` made a column only that row had; and a press
  //: never became a drag, so a word in a cell could not be selected with the mouse.
  docTableKeyMove.cell = {
    //: The words of the cell at `offset`, `{ from, to }` without the padding, or null where no cell holds the caret: past
    //: the closing pipe, before the first, on the delimiter line, or in a row still being typed by hand (no closing pipe
    //: yet), where the pipes are the text being written.
    words(table, offset) {
      const cell = docTableCellAt(table, offset);
      if (!cell || cell.row === table.delim || !table.rows[cell.row].trail || offset < cell.from || offset > cell.to) return null;
      const raw = table.rows[cell.row].cells[cell.col];
      const blank = cell.from + Math.min(1, raw.length);
      if (!raw.trim()) return { from: blank, to: blank };
      return { from: cell.from + /^[ \t]*/.exec(raw)[0].length, to: cell.to - /[ \t]*$/.exec(raw)[0].length };
    },
    //: What clearing `from`..`to` takes when it runs over several cells: the selected words of each, the grid kept, as
    //: every other table editor does. Null when it does not: inside one cell, or past the table's edge.
    clear(table, from, to) {
      const [first, last] = [docTableCellAt(table, from), docTableCellAt(table, to)];
      if (!this.words(table, from) || !this.words(table, to) || (first.row === last.row && first.col === last.col)) return null;
      const edits = [];
      table.rows.forEach((line, row) => line.cells.forEach((_raw, col) => {
        const words = this.words(table, docTableCellSpan(table, row, col).from);
        const edit = words && { from: Math.max(from, words.from), to: Math.min(to, words.to), insert: "" };
        if (edit && edit.from < edit.to) edits.push(edit);
      }));
      return edits;
    },
    //: The table under the caret of a Live view, or null everywhere these rules do not hold.
    at(view) {
      if (docView !== "live" || view !== docCmView || view.state.selection.ranges.length > 1) return null;
      return docTableParse.at(view.state.doc, view.state.selection.main.head);
    },
    edge(view, end, extend) {
      const sel = view.state.selection.main;
      const table = this.at(view);
      const words = table && this.words(table, sel.head);
      if (!words) return false;
      const head = end ? words.to : words.from;
      view.dispatch({ selection: { anchor: extend ? sel.anchor : head, head }, scrollIntoView: true, userEvent: "select" });
      return true;
    },
    remove(view, forward) {
      const sel = view.state.selection.main;
      const table = this.at(view);
      if (!table) return false;
      if (sel.empty) {
        const words = this.words(table, sel.head);
        return !!words && (forward ? sel.head >= words.to : sel.head <= words.from);
      }
      const changes = this.clear(table, sel.from, sel.to);
      if (!changes) return false;
      view.dispatch({ changes, selection: { anchor: changes[0]?.from ?? sel.from }, scrollIntoView: true, userEvent: "delete.selection" });
      return true;
    },
    //: Words typed over several cells go in the first of them; a pipe typed in a cell is one of its characters.
    typed: (CM) => CM.state.Prec.high(CM.view.EditorView.inputHandler.of((view, from, to, text) => {
      const cell = docTableKeyMove.cell;
      const table = view.composing || text.includes("\n") ? null : cell.at(view);
      const words = table && cell.words(table, from);
      if (!words) return false;
      const cleared = from === to ? null : cell.clear(table, from, to);
      if (!cleared && text !== "|") return false;
      const insert = text === "|" && view.state.sliceDoc(from - 1, from) !== "\\" ? "\\|" : text;
      const at = cleared?.[0]?.from ?? Math.min(from, words.to);
      const changes = cleared ? [{ from: at, insert }, ...cleared] : { from, to, insert };
      view.dispatch({ changes, selection: { anchor: (cleared ? at : from) + insert.length }, scrollIntoView: true, userEvent: "input.type" });
      return true;
    })),
  };
  docTableKeyMove.cell.keys = [
    ...["ArrowDown", "ArrowUp"].map((key) => ({ key, run: (view) => docTableKeyMove(view, key) })),
    ...["Home", "End"].map((key) => ({
      key,
      run: (view) => docTableKeyMove.cell.edge(view, key === "End", false),
      shift: (view) => docTableKeyMove.cell.edge(view, key === "End", true),
    })),
    ...["Backspace", "Delete"].flatMap((key) => {
      const run = (view) => docTableKeyMove.cell.remove(view, key === "Delete");
      return [{ key, run, shift: run }, { key: `Mod-${key}`, mac: `Alt-${key}`, run }];
    }),
  ];

  //: **A click in a live-view table cell lands where it was pressed** (owner:
  //: "I can't edit specific boxes in tables in the document editor live
  //: view"). The cells are laid out as a CSS grid over one line of source, and
  //: CodeMirror's own coordinate mapping reads that line as if it were flowing
  //: text: measured, a click at the end of "r2b" put the caret at the cell's
  //: start and a click inside "r1a" put it in the next cell. The browser's own
  //: caret resolver does know the grid, so the press is resolved with it and
  //: handed to the view as a position. Focus is taken explicitly because a
  //: handled mousedown skips CodeMirror's own focus step: the first version of
  //: this returned `true` without it, and every keystroke after the click went
  //: nowhere. The drag that follows is resolved the same way. A Shift or Alt
  //: click, and anything but the main button stay CodeMirror's.
  function docTableCellClick(event, view) {
    if (event.button !== 0 || event.shiftKey || event.altKey || event.detail > 1) return false;
    if (!event.target.closest?.(".cm-md-td, .cm-md-th")) return false;
    const pos = docTableCellClick.at(event, view);
    if (pos === null) return false;
    event.preventDefault();
    view.focus();
    const select = (head) => view.dispatch({ selection: { anchor: pos, head }, scrollIntoView: false, userEvent: "select.pointer" });
    select(pos);
    const letGo = new AbortController();
    const { signal } = letGo;
    window.addEventListener("mousemove", (move) => {
      if (!move.buttons || !view.dom.isConnected) return letGo.abort();
      const head = docTableCellClick.at(move, view);
      if (head !== null && head !== view.state.selection.main.head) select(head);
    }, { signal });
    window.addEventListener("mouseup", () => letGo.abort(), { signal });
    return true;
  }
  //: The document position under a pointer, by the browser's resolver, or null. A press on a cell's empty part resolves
  //: past the padding, where the next word was written two spaces out and against the border: the end of its words is it.
  docTableCellClick.at = (event, view) => {
    let node = null;
    let offset = 0;
    if (document.caretPositionFromPoint) {
      const hit = document.caretPositionFromPoint(event.clientX, event.clientY);
      if (hit) ({ offsetNode: node, offset } = hit);
    } else if (document.caretRangeFromPoint) {
      const hit = document.caretRangeFromPoint(event.clientX, event.clientY);
      if (hit) ({ startContainer: node, startOffset: offset } = hit);
    }
    if (!node || !view.contentDOM.contains(node)) return null;
    try {
      const pos = view.posAtDOM(node, offset);
      const table = docTableParse.at(view.state.doc, pos);
      const words = table && docTableKeyMove.cell.words(table, pos);
      return words ? Math.max(words.from, Math.min(pos, words.to)) : pos;
    } catch {
      return null;
    }
  };

  //: A paste that is a spreadsheet's rows. Into a table, it fills cells from
  //: the caret's (`docTablePasteEdits`); anywhere else in a markdown document,
  //: it becomes a table of its own when the clipboard also carries an HTML
  //: table (which every spreadsheet puts there) and the rows are a rectangle
  //: of at least two by two, so tab-indented text pasted from a code editor is
  //: still pasted as the text it was. Never in a code file.
  function docTablePasteEvent(event, view) {
    if (view.dom.classList.contains("doc-content-code")) return false;
    const data = event.clipboardData;
    if (!data) return false;
    const grid = docTableGridFromText(data.getData("text/plain"));
    if (!grid) return false;
    const context = docTableContext();
    if (context && context.surface.kind === "codemirror" && context.surface.view === view) {
      const result = docTablePasteEdits(context.text, context.table, context.cell.row, context.cell.col, grid);
      if (!result) return false;
      event.preventDefault();
      docUndoBreak();
      view.dispatch({ changes: result.edit, userEvent: "input.paste", scrollIntoView: true });
      const table = docTableParse(docStr(view.state.doc), context.table.from);
      if (table) docTableCaretTo({ surface: context.surface, table }, result.row, result.col);
      return true;
    }
    const html = data.getData("text/html") || "";
    const square = grid.length >= 2 && grid[0].length >= 2 && grid.every((row) => row.length === grid[0].length);
    if (!/<table[\s>]/i.test(html) || !square) return false;
    event.preventDefault();
    const { state } = view;
    const sel = state.selection.main;
    const startLine = state.doc.lineAt(sel.from);
    const endLine = state.doc.lineAt(sel.to);
    //: A table is a block: it needs a blank line between it and the text on
    //: either side, or the line after it would be read as one more row.
    const textBefore = state.doc.sliceString(startLine.from, sel.from).trim();
    const lineAbove = startLine.number > 1 ? state.doc.line(startLine.number - 1).text.trim() : "";
    const textAfter = state.doc.sliceString(sel.to, endLine.to).trim();
    const lineBelow = endLine.number < state.doc.lines ? state.doc.line(endLine.number + 1).text.trim() : "";
    const before = textBefore ? "\n\n" : lineAbove ? "\n" : "";
    const after = textAfter ? "\n\n" : lineBelow ? "\n" : "";
    const table = docTableFromGrid(grid);
    docUndoBreak();
    view.dispatch({
      changes: { from: sel.from, to: sel.to, insert: before + table + after },
      selection: { anchor: sel.from + before.length + table.length },
      userEvent: "input.paste",
      scrollIntoView: true,
    });
    docPasteOfferTable(view, sel.from, before + table + after, data.getData("text/plain"));
    return true;
  }

  //: The file's surface: what other files call (L335).
  //: The editor's whole-line copy, cut and paste (was documents-line-clip.js, out of documents-view.js for the L624 size cap; joined here so the Library and boards packs are one request fewer).
  //: documents-wiring.js and documents-view.js call `docLineClipboardExtension` at run time; documents-prose.js reads `DOC_LINE_CLIP` behind a typeof.

  //: **Copy and cut with nothing selected take the whole line, as VS Code
  //: does** (INBOX 652, the owner: "whole line copying or cutting ... quality
  //: of life stuff"). CodeMirror already does the same inside the view (a
  //: linewise copy is remembered and a paste of it goes above the current
  //: line), measured on :8797 with `scratchpad/ui-sweeps/linecopy.js`; what
  //: differed from VS Code was the clipboard text, `bravo` where VS Code puts
  //: `bravo\n`, so pasting into any other app joined the line onto whatever
  //: sat at the caret, and cutting the last line left an empty one behind.
  //: This handler writes the line with its newline, remembers that text, and
  //: pastes it as a whole line above the caret's own. One caret only: with
  //: several, or any selection, CodeMirror's own behaviour is untouched.
  const DOC_LINE_CLIP = { text: null };

  function docLineClipboardRange(state) {
    const sel = state.selection;
    if (sel.ranges.length !== 1 || !sel.main.empty) return null;
    const line = state.doc.lineAt(sel.main.head);
    //: The last line has no newline after it, so cutting it takes the one
    //: before, which leaves the caret on the line above like VS Code.
    const last = line.to >= state.doc.length;
    const from = last && line.from > 0 ? line.from - 1 : line.from;
    const to = last ? line.to : line.to + 1;
    return { text: `${line.text}\n`, from, to };
  }

  function docLineClipboardEvent(event, view) {
    const hit = docLineClipboardRange(view.state);
    const data = event.clipboardData;
    if (!hit || !data) return false;
    data.clearData();
    data.setData("text/plain", hit.text);
    DOC_LINE_CLIP.text = hit.text;
    if (event.type === "cut" && !view.state.readOnly) {
      view.dispatch({ changes: { from: hit.from, to: hit.to }, scrollIntoView: true, userEvent: "delete.cut" });
    }
    return true;
  }

  function docLinePasteEvent(event, view) {
    const text = event.clipboardData?.getData("text/plain");
    const sel = view.state.selection;
    if (!DOC_LINE_CLIP.text || text !== DOC_LINE_CLIP.text || sel.ranges.length !== 1 || !sel.main.empty || view.state.readOnly) return false;
    const line = view.state.doc.lineAt(sel.main.head);
    view.dispatch({
      changes: { from: line.from, insert: text },
      selection: { anchor: sel.main.head + text.length },
      scrollIntoView: true,
      userEvent: "input.paste",
    });
    return true;
  }

  function docLineClipboardExtension(CM) {
    return CM.view.EditorView.domEventHandlers({
      copy: docLineClipboardEvent,
      cut: docLineClipboardEvent,
      paste: docLinePasteEvent,
    });
  }

  Object.assign(window, { docReplaceRange, docTakeTabEscape, docCanOutdent, indentDocSelection, toggleDocComment, docCodeCommentAtCaret, docTableContext, docTableDispatch, docTableGo, docTableTabStep, docTableCtrlEnter, docTableKeyMove, docTableCellClick, docTablePasteEvent, DOC_LINE_CLIP, docLineClipboardExtension });

  //: These lets keep their bare names for the other files as window accessors, so one store answers every reader and writer (L-documents-118).
  for (const [name, get, set] of [
    ["docTabEscapes", () => docTabEscapes, (value) => { docTabEscapes = value; }],
  ]) Object.defineProperty(window, name, { get, set, configurable: true });
})();
