// documents-columns.js: the columns block (split out of documents.js, audit
// 1031 DC13 remainder).
//
// What is here: the `:::columns` parser (`docColumnsBlocks`, `docColumnsAt`,
// bracketed by `DOC-BLOCKS-BEGIN`/`END` for `tests/test_doc_columns.py`, which
// runs it in node) and the Live editor's half: the StateField that draws a
// block as columns while the caret is outside it (`docColumnsField`) and the
// arrow keys that step into it (`docColumnsArrowKeymap`). What stayed in
// documents.js: `docLiveExtensions`, which names both from inside a function,
// and the Read view's columns, which call `docColumnsBlocks` the same way.
//
// **Loaded in the Library bundle, before documents.js**, the way
// documents-props.js is: this file's own top level declares regular
// expressions and functions and reads nothing from documents.js. One closure;
// what other files call is the `Object.assign` at the foot.
(() => {
  // =============================================================================
  // Columns and image options (DOCUMENTS_PLAN Phase 3 item 5)
  // =============================================================================
  //
  // Two small parsers, both pure string work, both bracketed for
  // `tests/test_doc_columns.py` to run in node.
  //
  // **The syntax, decided here and written into the plan's decisions.**
  //
  // `:::columns` opens a block, `:::column` starts the next column inside it,
  // and `:::` closes it. Three reasons for that shape rather than another:
  // `:::` fenced divs are what Pandoc, Obsidian's community plugins and every
  // markdown-it-container setup already use, so the text stays readable
  // somewhere else; the opening word says what the block is rather than naming
  // an id the way the multi-column plugins do; and a break that is `:::column`
  // (singular) can never be confused with the `:::` that closes, which is the
  // ambiguity every other candidate had.
  //
  // An image's options are `|`-separated and recognised by *shape*, not by
  // position: `![[photo.png|300]]` is Obsidian's own width syntax and reads the
  // same here, `![[photo.png|300|center]]` adds the alignment, and any option
  // that is neither a number nor an alignment is the caption. Shape rather than
  // order, because `![[photo.png|A river at dusk|400]]` is what people actually
  // type once they know both exist, and an editor that then made the caption
  // four hundred pixels wide would be obeying its grammar instead of its author.
  // The same options work on a plain markdown image through its alt text,
  // `![A river|400|center](/media/river.jpg)`, which is the form that travels.

  // DOC-BLOCKS-BEGIN

  //: `:::columns`, `::: columns`, `:::columns 3`: the count is accepted and
  //: ignored, because the number of columns is how many there *are*, and a
  //: header that disagrees with the body is a lie the renderer would have to
  //: pick a side in.
  const DOC_COLS_OPEN = /^[ \t]*:::[ \t]*columns\b[ \t]*\d*[ \t]*$/i;
  const DOC_COLS_BREAK = /^[ \t]*:::[ \t]*column[ \t]*$/i;
  const DOC_COLS_CLOSE = /^[ \t]*:::[ \t]*$/;
  const DOC_CODE_FENCE = /^[ \t]*(?:```|~~~)/;

  //: Every columns block in a text, with each column's own span. Offsets are the
  //: document's, like every other model in this file, so a widget built from one
  //: can dispatch a selection into it without a second coordinate system.
  //:
  //: An unclosed block is not a block: it is somebody halfway through typing
  //: one, and rendering the rest of the document as a column while they do it is
  //: the behaviour that makes live preview feel unsafe.
  function docColumnsBlocks(text) {
    const source = String(text == null ? "" : text);
    const lines = source.split("\n");
    const starts = [];
    let at = 0;
    for (const line of lines) {
      starts.push(at);
      at += line.length + 1;
    }
    const blocks = [];
    let fenced = false;
    let open = -1;
    let breaks = [];
    for (let i = 0; i < lines.length; i += 1) {
      const line = lines[i];
      //: A code fence wins: `:::columns` inside one is an example of the syntax,
      //: not a use of it, and this file has already been bitten once by a
      //: scanner that could not tell the two apart.
      if (DOC_CODE_FENCE.test(line)) {
        fenced = !fenced;
        continue;
      }
      if (fenced) continue;
      if (open === -1) {
        if (DOC_COLS_OPEN.test(line)) {
          open = i;
          breaks = [];
        }
        continue;
      }
      if (DOC_COLS_BREAK.test(line)) {
        breaks.push(i);
        continue;
      }
      if (DOC_COLS_OPEN.test(line)) {
        //: A second opener before the close: the first one was never a block.
        open = i;
        breaks = [];
        continue;
      }
      if (!DOC_COLS_CLOSE.test(line)) continue;
      const edges = [open, ...breaks, i];
      const columns = [];
      for (let c = 0; c < edges.length - 1; c += 1) {
        const from = starts[edges[c]] + lines[edges[c]].length + 1;
        const to = Math.max(from, starts[edges[c + 1]] - 1);
        columns.push({ from, to, text: source.slice(from, to) });
      }
      blocks.push({
        from: starts[open],
        to: starts[i] + lines[i].length,
        openLine: open,
        closeLine: i,
        columns,
      });
      open = -1;
      breaks = [];
    }
    return blocks;
  }

  //: The block an offset is inside, or null. The whole block including its
  //: fences, because the caret being on the `:::` line is being in the block.
  function docColumnsAt(text, offset) {
    return docColumnsBlocks(text).find((block) => offset >= block.from && offset <= block.to) || null;
  }

  //: **Wrapping and re-counting (L-documents-254).** Pure text in, one `{from, to, insert}` edit out, so
  //: node can run them. Lines are split at the blank line nearest the middle of the run, the two halves
  //: keeping their own blank lines; with no blank line the split is the middle line.
  function docColumnsSplit(lines) {
    const trim = (rows) => {
      let a = 0;
      let b = rows.length;
      while (a < b && !rows[a].trim()) a += 1;
      while (b > a && !rows[b - 1].trim()) b -= 1;
      return rows.slice(a, b);
    };
    const rows = trim(lines);
    if (rows.length < 2) return [rows, []];
    const middle = (rows.length - 1) / 2;
    let best = -1;
    for (let i = 1; i < rows.length - 1; i += 1) {
      if (!rows[i].trim()) {
        if (best === -1 || Math.abs(i - middle) < Math.abs(best - middle)) best = i;
      }
    }
    if (best === -1) return [rows.slice(0, Math.ceil(rows.length / 2)), rows.slice(Math.ceil(rows.length / 2))];
    return [trim(rows.slice(0, best)), trim(rows.slice(best + 1))];
  }

  function docColumnsJoin(columns) {
    return `:::columns\n${columns.map((rows) => rows.join("\n")).join("\n:::column\n")}\n:::`;
  }

  //: The selected lines, whole, as two columns. A selection that ends at the start of a line leaves that
  //: line out, as every line command here does. Null for no selection or only blank lines.
  function docColumnsWrap(text, from, to) {
    const source = String(text == null ? "" : text);
    let a = Math.min(from, to);
    let b = Math.max(from, to);
    if (a === b) return null;
    if (source[b - 1] === "\n") b -= 1;
    a = source.lastIndexOf("\n", a - 1) + 1;
    const nl = source.indexOf("\n", b);
    b = nl === -1 ? source.length : nl;
    const [left, right] = docColumnsSplit(source.slice(a, b).split("\n"));
    if (!left.length) return null;
    return { from: a, to: b, insert: docColumnsJoin([left, right.length ? right : [""]]) };
  }

  //: The block at `offset` made `count` columns wide (2 or 3), or taken apart with 0: its text kept in
  //: order, columns joined by a blank line. Null where there is no block or nothing would change.
  function docColumnsSet(text, offset, count) {
    const block = docColumnsAt(text, offset);
    if (!block) return null;
    const cols = block.columns.map((c) => c.text.split("\n"));
    if (count === 0) {
      const kept = block.columns.map((c) => c.text.trim()).filter(Boolean);
      return { from: block.from, to: block.to, insert: kept.join("\n\n") };
    }
    if (count === cols.length) return null;
    while (cols.length > count) cols.splice(cols.length - 2, 2, [...cols[cols.length - 2], "", ...cols[cols.length - 1]]);
    while (cols.length < count) {
      let at = 0;
      cols.forEach((rows, i) => { if (rows.length > cols[at].length) at = i; });
      const [left, right] = docColumnsSplit(cols[at]);
      cols.splice(at, 1, left, right.length ? right : [""]);
    }
    return { from: block.from, to: block.to, insert: docColumnsJoin(cols) };
  }

  //: The `columns` property: 2 or 3, anything else is one column (off).
  function docColumnsCount(value) {
    const found = /^\s*([23])\s*$/.exec(String(value == null ? "" : value));
    return found ? Number(found[1]) : 1;
  }

  //: Document-wide heading styles (L-documents-1556): `heading-font` (serif, sans, mono), `heading-size` (small, large) and
  //: `heading-color` (a hex colour) in the front matter set every heading of the document, in Read, print, the HTML export and
  //: Word. The values are read from the entries, anything else is ignored, so a typo changes nothing.
  const DOC_HEADING_FONTS = { serif: 'Georgia, "Times New Roman", serif', sans: 'system-ui, "Segoe UI", sans-serif', mono: 'ui-monospace, Consolas, monospace' };
  const DOC_HEADING_SCALES = { small: 0.85, large: 1.2 };
  //: The same three in Word's words.
  const DOC_WORD_FONTS = { serif: "Georgia", sans: "Segoe UI", mono: "Consolas" };
  //: `keep-with-next` (L-documents-2035): `headings` (the default: a heading stays with the block after it), `lead-ins` (a paragraph
  //: that ends in a colon does too) or `off`. Read with columns, print, the HTML export and Word honour it; the plain screen has no
  //: page to break, so it shows nothing there.
  function docKeepOf(entries) {
    const entry = (entries || []).find((e) => e.key === "keep-with-next");
    const word = entry && entry.value ? String(entry.value.text).trim().toLowerCase() : "";
    return word === "off" || word === "lead-ins" ? word : "headings";
  }
  function docHeadingStyleOf(entries) {
    const get = (key) => {
      const entry = (entries || []).find((e) => e.key === key);
      return entry && entry.value ? String(entry.value.text).trim().toLowerCase() : "";
    };
    const font = get("heading-font"), size = get("heading-size"), color = get("heading-color");
    return {
      font: DOC_HEADING_FONTS[font] ? font : "",
      size: DOC_HEADING_SCALES[size] ? size : "",
      color: /^#([0-9a-f]{3}|[0-9a-f]{6})$/.test(color) ? color : "",
    };
  }

  //: `\newpage` as its own paragraph where the selection is: a blank line each side, the caret after it.
  //: This is the one line Read, print, Word and the HTML export already read (`MD_PAGE_BREAK`).
  function docPageBreakEdit(text, start, end) {
    const prior = text.slice(0, start);
    const next = text.slice(end);
    const lead = !prior.length || prior.endsWith("\n\n") ? "" : prior.endsWith("\n") ? "\n" : "\n\n";
    const trail = next.startsWith("\n\n") ? "" : next.startsWith("\n") ? "\n" : "\n\n";
    const insert = `${lead}\\newpage${trail}`;
    return { from: start, to: end, insert, caret: start + insert.length };
  }

  // DOC-BLOCKS-END

  //: One `:::` line of a block being written in, as a heading; the first carries the block's menu.
  function docColumnsEdge(WidgetType) {
    return class extends WidgetType {
      constructor(number) {
        super();
        this.number = number;
      }
      eq(other) {
        return other.number === this.number;
      }
      ignoreEvent(event) {
        return event.target instanceof Element && Boolean(event.target.closest("button"));
      }
      toDOM(view) {
        const edge = document.createElement("span");
        edge.className = "doc-cols-edge";
        const words = document.createElement("span");
        words.textContent = this.number ? `Column ${this.number}` : "End of columns";
        edge.append(words);
        if (this.number === 1) {
          const more = smallButton("ph:columns", "Change these columns", () => {
            const at = more.getBoundingClientRect();
            docColumnsMenu(docStr(view.state.doc), view.posAtDOM(edge), (changes) => {
              //: The caret in the first column, where its line is not one of the markup lines.
              const into = changes.insert.startsWith(":::") ? changes.insert.indexOf("\n") + 1 : 0;
              view.dispatch({ changes, selection: { anchor: changes.from + into } });
              view.focus();
            }, at.left, at.bottom + 4);
          });
          more.classList.add("quiet", "icon-only");
          edge.append(more);
        }
        return edge;
      }
    };
  }

  // -----------------------------------------------------------------------------
  // Columns in Live: a block widget from a StateField
  // -----------------------------------------------------------------------------
  //
  // **Why a StateField and not the view plugin every other construct here uses.**
  // A columns block spans lines by definition, and a `Decoration.replace` that
  // contains a line break may not come from a plugin: CodeMirror throws
  // "Decorations that replace line breaks may not be specified via plugin" and
  // the whole view stops updating. A state field may provide one, which is
  // exactly the escape hatch the library documents for block widgets, and this
  // is the one construct in this editor that needs it.
  //
  // **The block is replaced only while the caret is outside it.** Inside, the
  // fences and the two columns are the plain text you typed and every other
  // decoration in Live applies to them as usual; that is the same "reveal what
  // you are in" rule the rest of this view follows, one block wide instead of
  // one line wide. Clicking a rendered column puts the caret at the top of that
  // column, and ArrowDown/ArrowUp into the block step inside it rather than over
  // it (`docColumnsArrowKeymap`), because a block you can only reach with a
  // mouse is a block a keyboard user cannot edit.
  let docColumnsFieldCache = null;
  function docColumnsField(CM) {
    if (docColumnsFieldCache) return docColumnsFieldCache;
    const { StateField } = CM.state;
    const { Decoration, EditorView, WidgetType } = CM.view;

    class DocColumnsWidget extends WidgetType {
      constructor(source, from) {
        super();
        this.source = source;
        this.from = from;
      }
      eq(other) {
        return other.source === this.source && other.from === this.from;
      }
      //: The widget's own DOM handles its clicks; everything else (a drag that
      //: started outside it, a wheel) belongs to the editor.
      ignoreEvent(event) {
        return event.type !== "mousedown";
      }
      toDOM(view) {
        const box = document.createElement("div");
        box.className = "doc-cols";
        const blocks = docColumnsBlocks(this.source);
        const columns = blocks.length ? blocks[0].columns : [];
        box.style.setProperty("--doc-cols", String(Math.max(1, columns.length)));
        for (const column of columns) {
          const col = document.createElement("div");
          col.className = "doc-col";
          //: Through the app's one markdown renderer, so a column holds what a
          //: document holds: headings, lists, links, an image.
          renderMarkdown(col, column.text);
          //: Where the caret goes when this column is clicked. The offsets in
          //: `blocks` are relative to the block's own text, so the block's start
          //: is added back here rather than at every use of it.
          col.dataset.docColFrom = String(this.from + column.from);
          box.appendChild(col);
        }
        box.addEventListener("mousedown", (event) => {
          const target = event.target instanceof Element ? event.target.closest("[data-doc-col-from]") : null;
          //: A link inside a column is a link: let it be clicked.
          if (event.target instanceof Element && event.target.closest("a, button")) return;
          event.preventDefault();
          const at = target ? Number(target.dataset.docColFrom) : this.from;
          view.dispatch({ selection: { anchor: Math.min(at, view.state.doc.length) } });
          view.focus();
        });
        return box;
      }
    }

    //: **While you write in the block its `:::` lines are its headings** ("Column 1", with the menu that changes the block, and a
    //: plain end), so what is on screen is columns being filled and never markup (the owner, 2026-12-23). The caret on such a
    //: line shows the line itself, as every mark in Live does.
    const DocColumnsEdge = docColumnsEdge(WidgetType);

    const edges = (state, block, ranges) => {
      const sel = state.selection.main;
      const lines = [...block.columns.map((column) => state.doc.lineAt(column.from - 1)), state.doc.lineAt(block.to)];
      lines.forEach((line, i) => {
        if (sel.from <= line.to && sel.to >= line.from) return;
        ranges.push(Decoration.replace({ widget: new DocColumnsEdge(i < block.columns.length ? i + 1 : 0) }).range(line.from, line.to));
      });
    };

    const build = (state, tr) => {
      //: The cheap test first: a document with no `:::` in it at all is most of
      //: them, and this runs on every keystroke, so an edit asks only its own lines (`docStr.lacks`).
      if (docStr.lacks ? docStr.lacks(state, /:::/, tr) : !docStr(state.doc).includes(":::")) return Decoration.none;
      const text = docStr(state.doc);
      const sel = state.selection.main;
      const ranges = [];
      for (const block of docColumnsBlocks(text)) {
        if (sel.from <= block.to && sel.to >= block.from) {
          edges(state, block, ranges);
          continue;
        }
        ranges.push(
          Decoration.replace({
            widget: new DocColumnsWidget(text.slice(block.from, block.to), block.from),
            block: true,
          }).range(block.from, block.to)
        );
      }
      return Decoration.set(ranges, true);
    };

    docColumnsFieldCache = StateField.define({
      create: (state) => build(state),
      //: **`(value, tr)`, in that order**, which is the whole signature and cost
      //: an hour: written `(tr, value)` the field returned the *transaction* as
      //: its value on every update that was not an edit, the decorations facet
      //: was handed a Transaction where a RangeSet belonged, and the view died
      //: with "Cannot read properties of undefined (reading 'isEmpty')" on the
      //: next paint, nowhere near this line.
      update: (value, tr) => (tr.docChanged || tr.selection ? build(tr.state, tr) : value),
      provide: (field) => EditorView.decorations.from(field),
    });
    return docColumnsFieldCache;
  }

  //: Arrow into a rendered block rather than over it. CodeMirror moves the caret
  //: *across* a replaced block range, which is right for a widget with nothing
  //: to edit in it and wrong for this one: the block is the text you wrote.
  function docColumnsArrowKeymap(CM) {
    const step = (view, back) => {
      const state = view.state;
      const sel = state.selection.main;
      if (!sel.empty) return false;
      const text = docStr(state.doc);
      if (!text.includes(":::")) return false;
      const line = state.doc.lineAt(sel.head);
      const next = back ? line.from - 1 : line.to + 1;
      if (next < 0 || next > state.doc.length) return false;
      const block = docColumnsAt(text, next);
      //: Only when the caret is not already in one: inside the block the arrows
      //: are the editor's own again.
      if (!block || docColumnsAt(text, sel.head)) return false;
      const columns = block.columns;
      const at = back && columns.length ? columns[columns.length - 1].to : (columns[0] ? columns[0].from : block.from);
      view.dispatch({ selection: { anchor: Math.max(0, Math.min(at, state.doc.length)) }, scrollIntoView: true });
      return true;
    };
    return CM.view.keymap.of([
      { key: "ArrowDown", run: (view) => step(view, false) },
      { key: "ArrowUp", run: (view) => step(view, true) },
    ]);
  }

  //: What a block can become: the other count, or its text with no columns.
  function docColumnsMenu(text, offset, write, x, y) {
    const block = docColumnsAt(text, offset);
    if (!block) return;
    const rows = [[2, "Two columns"], [3, "Three columns"], [0, "Remove columns"]]
      .filter(([n]) => n === 0 || n !== block.columns.length)
      .map(([n, label]) => ({ label, run: () => { const edit = docColumnsSet(text, offset, n); if (edit) write(edit); } }));
    openMenuAtPoint(rows, "Columns", x, y);
  }

  //: The Columns and Page break commands, on the document's text box (`box.value`, as the notes' do).
  //: Columns on a selection wraps it; with the caret in a block it asks 2, 3 or remove.
  function docColumnsRun(kind, box, done) {
    const { selectionStart: start, selectionEnd: end, value } = box;
    const write = (edit) => {
      box.value = value.slice(0, edit.from) + edit.insert + value.slice(edit.to);
      const at = edit.from + edit.insert.length;
      box.setSelectionRange(at, at);
      done();
    };
    if (kind === "page-break") {
      const edit = docPageBreakEdit(value, start, end);
      box.value = value.slice(0, edit.from) + edit.insert + value.slice(edit.to);
      box.setSelectionRange(edit.caret, edit.caret);
      done();
      return;
    }
    if (docColumnsAt(value, start)) {
      const at = box.view ? box.view.coordsAtPos(box.view.state.selection.main.head) : null;
      docColumnsMenu(value, start, write, at ? at.left : window.innerWidth / 2, at ? at.bottom + 4 : window.innerHeight / 3);
      return;
    }
    const edit = docColumnsWrap(value, start, end);
    if (!edit) return toast("Select the lines to put in columns", "info");
    write(edit);
  }

  //: One property that is a choice of a few: always offered, written only when it is not `unset`, its default.
  function docPropsSelectRow(host, fm, props, { name, said = name, title, label, options, value, unset, also = () => [] }) {
    const entry = props.entry(fm, name);
    const row = document.createElement("div");
    row.className = entry ? "doc-prop-row" : "doc-prop-row doc-prop-unset";
    const key = document.createElement("span");
    key.className = "doc-prop-key";
    key.textContent = said;
    key.title = title;
    const box = document.createElement("div");
    box.className = "doc-prop-value";
    const select = document.createElement("select");
    select.className = "doc-prop-select";
    select.setAttribute("aria-label", label);
    for (const [id, text] of options) select.append(new Option(text, id));
    select.value = value(entry?.value?.text);
    select.addEventListener("change", () => {
      const now = props.now();
      if (!now) return;
      const edits = [...(select.value === unset ? props.remove(now, name) : props.set(now, name, select.value)), ...also(select.value)];
      if (edits.length) props.dispatch(edits);
      props.redraw();
    });
    box.append(select);
    const spacer = props.icon("trash", "");
    spacer.classList.add("doc-prop-spacer");
    spacer.removeAttribute("aria-label");
    spacer.removeAttribute("title");
    row.append(key, box, spacer);
    host.appendChild(row);
  }

  //: `columns: 2` or 3 sets the whole document in columns in Read and print (L-documents-254); one, or no line, is off.
  function docColumnsPropsRow(host, fm, props) {
    docPropsSelectRow(host, fm, props, {
      name: "columns", title: "Read view and print only", label: "Columns for the whole document", unset: "1",
      options: [["1", "One column"], ["2", "Two columns"], ["3", "Three columns"]], value: (text) => String(text ? docColumnsCount(text) : 1),
    });
  }

  //: Whole-document columns for Read and print: `columns: 2` or 3 in the properties is a class on the
  //: preview, which the stylesheet turns into CSS columns. Live editing stays one column.
  function docColumnsApply(preview, fm) {
    const entry = fm && fm.entries.find((e) => e.key === "columns");
    const count = entry && entry.value ? docColumnsCount(entry.value.text) : 1;
    preview.classList.toggle("doc-body-cols-2", count === 2);
    preview.classList.toggle("doc-body-cols-3", count === 3);
  }
  //: The same count from a document's text, for the HTML and Word exports (L-documents-1104): 1, 2 or 3.
  docColumnsApply.ofText = (text) => {
    const entry = docFrontmatterParse(text)?.entries.find((e) => e.key === "columns");
    return entry && entry.value ? docColumnsCount(entry.value.text) : 1;
  };

  const DOC_HEADING_KEYS = ["heading-font", "heading-size", "heading-color"];
  //: One "headings" row of three controls: font, size and colour. A control left at its default removes its key.
  function docHeadingsPropsRow(host, fm, props) {
    const now = docHeadingStyleOf(fm.entries);
    const row = document.createElement("div");
    row.className = now.font || now.size || now.color ? "doc-prop-row" : "doc-prop-row doc-prop-unset";
    const key = document.createElement("span");
    key.className = "doc-prop-key";
    key.textContent = "headings";
    key.title = "Font, size and colour of every heading";
    const value = document.createElement("div");
    value.className = "doc-prop-value doc-prop-headings";
    const write = (name, wanted) => {
      const at = props.now();
      if (!at) return;
      const edits = wanted ? props.set(at, name, wanted) : props.remove(at, name);
      if (edits.length) props.dispatch(edits);
      props.redraw();
    };
    const pick = (name, label, current, options) => {
      const select = document.createElement("select");
      select.className = "doc-prop-select";
      select.setAttribute("aria-label", label);
      for (const [id, text] of options) select.append(new Option(text, id));
      select.value = current;
      select.addEventListener("change", () => write(name, select.value));
      value.append(select);
    };
    pick("heading-font", "Heading font", now.font, [["", "Heading font"], ["serif", "Serif"], ["sans", "Sans"], ["mono", "Mono"]]);
    pick("heading-size", "Heading size", now.size, [["", "Heading size"], ["small", "Smaller"], ["large", "Larger"]]);
    const color = document.createElement("input");
    color.type = "color";
    color.className = "doc-prop-colour";
    color.setAttribute("aria-label", "Heading colour");
    color.value = now.color.length === 4 ? "#" + [...now.color.slice(1)].map((c) => c + c).join("") : now.color || "#000000";
    color.addEventListener("change", () => write("heading-color", color.value));
    value.append(color);
    const clear = props.icon("trash", "Clear heading styles");
    clear.addEventListener("click", () => {
      const at = props.now();
      if (!at) return;
      const edits = DOC_HEADING_KEYS.flatMap((name) => props.remove(at, name));
      if (edits.length) props.dispatch(edits);
      props.redraw();
    });
    row.append(key, value, clear);
    host.appendChild(row);
    //: Keep with next is its own row: it is about where a page may break, not how a heading looks.
    docPropsSelectRow(host, fm, props, {
      name: "keep-with-next", said: "keep with next", title: "Where a page or column may break", label: "Keep with next", unset: "headings",
      options: [["headings", "Headings stay with the next block"], ["lead-ins", "Headings and lines ending in a colon"], ["off", "Off"]], value: () => docKeepOf(fm.entries),
    });
  }

  //: The preview's side of the same setting, run after the body is drawn: written on each heading itself, because the
  //: stylesheet's custom-property budget has no room for three values it would only carry.
  function docHeadingsApply(preview, fm) {
    const keep = docKeepOf(fm && fm.entries);
    if (keep === "off") for (const head of preview.querySelectorAll(".md-h1, .md-h2, .md-h3, .md-h4, .md-h5, .md-h6")) head.style.breakAfter = "auto";
    if (keep === "lead-ins") for (const p of preview.querySelectorAll(":scope > p")) if (/:\s*$/.test(p.textContent)) p.style.breakAfter = "avoid";
    docHeadingsApply.all(preview, docHeadingStyleOf(fm && fm.entries));
    //: The eight named styles win over these (documents-styles.js), so they go on after.
    docStyles.apply(preview, fm);
  }
  docHeadingsApply.all = (preview, style) => {
    if (!style.font && !style.size && !style.color) return;
    const bases = docHeadingsApply.BASES;
    for (const head of preview.querySelectorAll(".md-h1, .md-h2, .md-h3, .md-h4, .md-h5, .md-h6")) {
      if (style.font) head.style.fontFamily = DOC_HEADING_FONTS[style.font];
      if (style.color) for (const said of [style.color, docStyles.pageColour(style.color)]) head.style.setProperty("color", said);
      if (style.size) head.style.fontSize = +(bases[head.className.match(/md-h(\d)/)[1]] * DOC_HEADING_SCALES[style.size]).toFixed(3) + "em";
    }
  };
  docHeadingsApply.BASES = { 1: 1.8, 2: 1.5, 3: 1.25, 4: 1.1, 5: 1, 6: 1 };
  //: The live editor's rules, `scope` naming the one editor; the colour reaches the spans the highlighter draws in a line.
  docHeadingsApply.live = (text, scope) => {
    const style = docHeadingStyleOf(docFrontmatterParse(text)?.entries);
    const heads = `${scope} .cm-line[class*="cm-md-h"]`;
    const rules = [];
    if (style.font) rules.push(`${heads} { font-family: ${DOC_HEADING_FONTS[style.font]}; }`);
    if (style.color) rules.push(`${heads}, ${heads} span { ${docStyles.inColour(style.color)} }`);
    for (const [level, em] of style.size ? Object.entries(docHeadingsApply.BASES) : []) {
      rules.push(`${scope} .cm-line.cm-md-h${level} { font-size: ${+(em * DOC_HEADING_SCALES[style.size]).toFixed(3)}em; }`);
    }
    return rules.join("\n");
  };
  //: The saved HTML's rules: that page's own h1 to h6 sizes times the scale.
  docHeadingsApply.css = (text) => {
    const style = docHeadingStyleOf(docFrontmatterParse(text)?.entries);
    const rules = [];
    const heads = "main :is(h1, h2, h3, h4, h5, h6)";
    if (style.font) rules.push(heads + " { font-family: " + DOC_HEADING_FONTS[style.font] + "; }");
    if (style.color) rules.push(heads + " { " + docStyles.inColour(style.color) + " }");
    if (style.size) {
      [2, 1.5, 1.17, 1, 0.83, 0.67].forEach((rem, i) => rules.push("main h" + (i + 1) + " { font-size: " + +(rem * DOC_HEADING_SCALES[style.size]).toFixed(3) + "rem; }"));
    }
    return (rules.length ? rules.join("\n") + "\n" : "") + docStyles.css(text);
  };
  //: Word's heading styles 1 to 3 laid over `base` (the print style's own): run sizes are half points (16, 13 and 12 pt).
  docHeadingsApply.keepLeadIns = (text) => docKeepOf(docFrontmatterParse(text)?.entries) === "lead-ins";
  docHeadingsApply.word = (text, base) => {
    const style = docHeadingStyleOf(docFrontmatterParse(text)?.entries);
    const out = { ...base };
    if (docKeepOf(docFrontmatterParse(text)?.entries) === "off") {
      for (const id of ["heading1", "heading2", "heading3"]) out[id] = { ...out[id], paragraph: { ...(out[id] && out[id].paragraph), keepNext: false } };
    }
    [32, 26, 24].forEach((half, i) => {
      const run = {};
      if (style.font) run.font = DOC_WORD_FONTS[style.font];
      if (style.color) run.color = style.color.length === 4 ? [...style.color.slice(1)].map((c) => c + c).join("") : style.color.slice(1);
      if (style.size) run.size = Math.round(half * DOC_HEADING_SCALES[style.size]);
      const id = "heading" + (i + 1);
      if (Object.keys(run).length) out[id] = { ...out[id], run: { ...(out[id] && out[id].run), ...run } };
    });
    return docStyles.word(text, out);
  };

  // -----------------------------------------------------------------------------
  // The page break in Live: a labelled rule instead of `\newpage`
  // -----------------------------------------------------------------------------
  //: A line of its own that is exactly `\newpage` is replaced by the rule while the caret is elsewhere;
  //: on it, the text shows so it can be edited. An inline replace inside one line, so a plugin may make it.
  const DOC_PAGE_BREAK_LINE = /^[ \t]*\\newpage[ \t]*$/;

  function docPageBreakPlugin(CM) {
    const { ViewPlugin, Decoration, WidgetType } = CM.view;
    class RuleWidget extends WidgetType {
      eq() { return true; }
      toDOM() {
        const rule = document.createElement("span");
        rule.className = "cm-page-break-rule";
        rule.setAttribute("role", "separator");
        rule.setAttribute("aria-label", "Page break");
        const label = document.createElement("span");
        label.className = "cm-page-break-label";
        label.textContent = "Page break";
        rule.append(label);
        return rule;
      }
      ignoreEvent() { return false; }
    }
    const build = (view) => {
      const ranges = [];
      const sel = view.state.selection.main;
      for (const { from, to } of view.visibleRanges) {
        for (let pos = from; pos <= to;) {
          const line = view.state.doc.lineAt(pos);
          if (DOC_PAGE_BREAK_LINE.test(line.text) && !(sel.from <= line.to && sel.to >= line.from)) {
            ranges.push(Decoration.line({ class: "cm-page-break" }).range(line.from));
            ranges.push(Decoration.replace({ widget: new RuleWidget() }).range(line.from, line.to));
          }
          pos = line.to + 1;
        }
      }
      return Decoration.set(ranges, true);
    };
    return ViewPlugin.fromClass(class {
      constructor(view) { this.decorations = build(view); }
      update(update) {
        if (update.docChanged || update.selectionSet || update.viewportChanged) this.decorations = build(update.view);
      }
    }, { decorations: (plugin) => plugin.decorations });
  }

  //: The file's whole surface: what documents.js and documents-cm.js call.
  Object.assign(window, { docColumnsBlocks, docColumnsField, docColumnsArrowKeymap });
  Object.assign(docColumnsField, {
    run: docColumnsRun, selectRow: docPropsSelectRow, apply: docColumnsApply, propsRow: docColumnsPropsRow, headingsRow: docHeadingsPropsRow,
    headings: docHeadingsApply, liveHeadings: docHeadingsApply.live, pageBreak: docPageBreakPlugin, fonts: DOC_HEADING_FONTS, wordFonts: DOC_WORD_FONTS,
  });
})();
