// documents-tablemenu.js: the table commands, their menu and the row and column grips.
// Moved out of documents.js whole (L335) and wrapped: only what other files call goes on `window`; nothing here runs at load.
(() => {
  const DOC_TABLE_COMMANDS = [
    {
      id: "row-above",
      group: "rows",
      label: "Insert row above",
      title: "Add an empty row above this one",
      run: (context) =>
        docTableGo(context, docTableAddRowEdits(context.table, context.cell.row - 1),
          Math.max(context.cell.row, context.table.delim + 1), 0),
    },
    {
      id: "row-below",
      group: "rows",
      label: "Insert row below",
      title: "Add an empty row below this one",
      run: (context) =>
        docTableGo(context, docTableAddRowEdits(context.table, context.cell.row),
          Math.max(context.cell.row, context.table.delim) + 1, 0),
    },
    {
      id: "row-delete",
      group: "rows",
      label: "Delete row",
      title: "Remove this row",
      danger: true,
      //: The header and the delimiter are the table's shape rather than its
      //: contents: deleting either is "delete table", which is its own command.
      enabled: (context) => context.cell.row > context.table.delim,
      run: (context) =>
        docTableGo(context, docTableRemoveRowEdits(context.table, context.cell.row),
          Math.min(context.cell.row, context.table.rows.length - 2), context.cell.col),
    },
    {
      id: "col-left",
      group: "columns",
      label: "Insert column left",
      title: "Add a column before this one",
      run: (context) =>
        docTableGo(context, docTableAddColumnEdits(context.table, context.cell.col, true),
          context.cell.row, context.cell.col),
    },
    {
      id: "col-right",
      group: "columns",
      label: "Insert column right",
      title: "Add a column after this one",
      run: (context) =>
        docTableGo(context, docTableAddColumnEdits(context.table, context.cell.col),
          context.cell.row, context.cell.col + 1),
    },
    {
      id: "col-delete",
      group: "columns",
      label: "Delete column",
      title: "Remove this column",
      danger: true,
      enabled: (context) => context.table.columns > 1,
      run: (context) =>
        docTableGo(context, docTableRemoveColumnEdits(context.table, context.cell.col),
          context.cell.row, Math.max(0, context.cell.col - 1)),
    },
    {
      id: "row-up",
      group: "arrange",
      label: "Move row up",
      title: "Swap this row with the one above",
      enabled: (context) => context.cell.row > context.table.delim + 1,
      run: (context) =>
        docTableGo(context, docTableMoveRowEdits(context.table, context.cell.row, -1),
          context.cell.row - 1, context.cell.col),
    },
    {
      id: "row-down",
      group: "arrange",
      label: "Move row down",
      title: "Swap this row with the one below",
      enabled: (context) =>
        context.cell.row > context.table.delim && context.cell.row < context.table.rows.length - 1,
      run: (context) =>
        docTableGo(context, docTableMoveRowEdits(context.table, context.cell.row, 1),
          context.cell.row + 1, context.cell.col),
    },
    {
      id: "col-move-left",
      group: "arrange",
      label: "Move column left",
      title: "Swap this column with the one before it",
      enabled: (context) => context.cell.col > 0,
      run: (context) =>
        docTableGo(context, docTableMoveColumnEdits(context.table, context.cell.col, -1),
          context.cell.row, context.cell.col - 1),
    },
    {
      id: "col-move-right",
      group: "arrange",
      label: "Move column right",
      title: "Swap this column with the one after it",
      enabled: (context) => context.cell.col < context.table.columns - 1,
      run: (context) =>
        docTableGo(context, docTableMoveColumnEdits(context.table, context.cell.col, 1),
          context.cell.row, context.cell.col + 1),
    },
    {
      id: "sort-up",
      group: "arrange",
      label: "Sort A to Z",
      title: "Order rows by this column", description: "Order the rows by this column, numbers as numbers",
      enabled: (context) => context.table.rows.length > context.table.delim + 2,
      run: (context) =>
        docTableGo(context, docTableSortEdits(context.table, context.cell.col, false),
          context.cell.row, context.cell.col),
    },
    {
      id: "sort-down",
      group: "arrange",
      label: "Sort Z to A",
      title: "Order rows the other way", description: "Order the rows by this column, the other way",
      enabled: (context) => context.table.rows.length > context.table.delim + 2,
      run: (context) =>
        docTableGo(context, docTableSortEdits(context.table, context.cell.col, true),
          context.cell.row, context.cell.col),
    },
    {
      id: "filter",
      group: "filter",
      label: "Filter rows…",
      title: "Show only rows with text here", description: "Show only the rows whose cell in this column holds some text. The markdown keeps every row",
      enabled: (context) => !!context.surface.view && context.table.rows.length > context.table.delim + 1,
      run: (context) => {
        docViewState.tableFilter.ask(context);
        return true;
      },
    },
    {
      id: "filter-clear",
      group: "filter",
      label: "Show all rows",
      title: "Remove this table's filter",
      enabled: (context) => !!docViewState.tableFilter.of(context.table),
      run: (context) => {
        docViewState.tableFilter.set(context.surface.view, context.table, null);
        return true;
      },
    },
    ...[["sum", "Sum", "SUM"], ["avg", "Average", "AVG"], ["count", "Count", "COUNT"]].map(([id, word, fn]) => ({
      id: `formula-${id}`,
      group: "formula",
      label: `${word} of this column`,
      title: `Write =${fn}(column) here`,
      enabled: (context) => context.cell.row > context.table.delim,
      run: (context) =>
        docTableGo(context, docTableApplyEdits.setCellEdits(context.table, [{ row: context.cell.row, col: context.cell.col,
          text: `=${fn}(${docViewState.tableFilter.letters(context.cell.col)})` }]), context.cell.row, context.cell.col),
    })),
    { id: "chart", group: "formula", label: "Chart this table", title: "Chart this table's numbers below it",
      enabled: (context) => !!docTableParse.chart(context), run: (context) => docTableDispatch(context, docTableParse.chart(context)) },
    {
      id: "select-row",
      group: "select",
      label: "Select row",
      title: "Select every cell of this row",
      enabled: (context) => context.cell.row !== context.table.delim,
      run: (context) => docTableSelect(context, "row"),
    },
    {
      id: "select-column",
      group: "select",
      label: "Select column",
      title: "Select this column's cells", description: "Select this column's cells, to copy or clear them",
      run: (context) => docTableSelect(context, "column"),
    },
    {
      id: "select-table",
      group: "select",
      label: "Select table",
      title: "Select the whole table",
      run: (context) => docTableSelect(context, "table"),
    },
    {
      id: "align-left",
      group: "alignment",
      label: "Align left",
      title: "Align this column to the left",
      run: (context) => docTableGo(context, docTableAlignEdits(context.table, context.cell.col, "left"),
        context.cell.row, context.cell.col),
    },
    {
      id: "align-centre",
      group: "alignment",
      label: "Align centre",
      title: "Centre this column",
      run: (context) => docTableGo(context, docTableAlignEdits(context.table, context.cell.col, "center"),
        context.cell.row, context.cell.col),
    },
    {
      id: "align-right",
      group: "alignment",
      label: "Align right",
      title: "Align this column to the right",
      run: (context) => docTableGo(context, docTableAlignEdits(context.table, context.cell.col, "right"),
        context.cell.row, context.cell.col),
    },
    {
      id: "table-caption",
      group: "table",
      label: "Caption",
      title: "Number and name this table",
      //: After the command gives the page its focus back, which would take it out of the dialog.
      run: () => void setTimeout(() => docRefs.run("caption")),
    },
    {
      id: "table-delete",
      group: "table",
      label: "Delete table",
      title: "Remove the whole table",
      danger: true,
      run: (context) => {
        docTableDispatch(context, docTableRemoveEdits(context));
        return true;
      },
    },
  ];
  function docTableCommand(id) {
    const command = DOC_TABLE_COMMANDS.find((item) => item.id === id);
    const context = docTableContext();
    if (!command || !context) return false;
    if (command.enabled && !command.enabled(context)) return false;
    const done = command.run(context);
    context.surface.focus();
    return done !== false;
  }
  function docTableMenuItems(context) {
    return DOC_TABLE_COMMANDS.map((command) => ({
      label: command.label,
      title: command.title,
      danger: command.danger,
      //: Rows, columns, alignment, the table itself. Ten rows read as one list
      //: of ten before this, and finding "Align centre" in it meant knowing the
      //: order. `kebabMenu` draws a hairline wherever this name changes
      //: (DOCUMENTS_PLAN section 16).
      group: command.group,
      disabled: command.enabled ? !command.enabled(context) : false,
      run: () => docTableCommand(command.id),
    }));
  }
  function docTableMenu(context) {
    if (typeof kebabMenu !== "function") return document.createElement("span");
    const wrap = kebabMenu(docTableMenuItems(context), "Table row and column actions");
    //: **Pressing it must not move the caret out of the table** (the owner: the
    //: kebab "does nothing and just deselects the row when I try to press that
    //: meatball button"). The menu only exists while the selection is inside the
    //: table: the decoration that draws it is rebuilt from the selection, so the
    //: moment a pointer-down moves the caret out of the header row, the widget
    //: is unmounted, taking the menu that was opening with it. Measured: after a
    //: press, the widget was gone.
    //:
    //: `mousedown` is where the caret moves, so that is where it is refused. The
    //: click still lands and the menu still opens, and every command below then
    //: runs against a selection that is still where the person left it, which is
    //: also what makes "Insert row above" mean a row.
    wrap.addEventListener("mousedown", (event) => event.preventDefault());
    return wrap;
  }
  const DOC_GRIP_DRAG_PX = 4;
  //: **Only the space the words above leave** (L-documents-10901): the column handles stand over the
  //: header, and over the sentence straight above it when nothing parts the two.
  function docTableRoom(view, first) {
    let above = first.row === 0 ? view.contentDOM.querySelector(".cm-line.cm-md-table-head") : null;
    const headTop = above?.getBoundingClientRect().top;
    do above = above?.previousElementSibling;
    while (above?.classList.contains("cm-line") && !above.textContent.trim());
    let words = above;
    if (above?.classList.contains("cm-line")) {
      words = document.createRange();
      words.selectNodeContents(above);
    }
    return words ? Math.floor(headTop - words.getBoundingClientRect().bottom) : 16;
  }

  //: Under 8px of room the column handle is a strip along the inside of the header's top instead.
  function docTableColBand(geo, band) {
    const inside = geo.room < 8;
    const high = inside ? 6 : Math.min(band, geo.room);
    return { inside, high, top: inside ? geo.box.top : geo.box.top - high };
  }

  function docTableGripsPlugin(CM) {
    if (docViewState.tableGrips) return docViewState.tableGrips;
    const { ViewPlugin } = CM.view;
    docViewState.tableGrips = ViewPlugin.fromClass(
      class {
        constructor(view) {
          this.view = view;
          this.geo = null;
          this.sig = "";
          this.press = null;
          this.layer = document.createElement("div");
          this.layer.className = "doc-table-grips";
          this.line = document.createElement("div");
          this.line.className = "doc-table-grip-line hidden";
          view.scrollDOM.appendChild(this.layer);
          this.measure = {
            key: this,
            read: (v) => this.read(v),
            write: (geo) => this.write(geo),
          };
          for (const type of ["pointerdown", "pointermove", "pointerup", "pointercancel"]) {
            this.layer.addEventListener(type, (event) => this[type](event));
          }
          view.requestMeasure(this.measure);
        }
        update(update) {
          //: The loop's own flags go through one request per frame, outside the loop.
          if (update.docChanged || update.selectionSet || update.focusChanged) update.view.requestMeasure(this.measure);
          else if (update.viewportChanged || update.geometryChanged || update.heightChanged) {
            docMeasureNextFrame(this, update.view, this.measure);
          }
        }
        destroy() {
          this.measureDead = true;
          this.layer.remove();
        }

        read(view) {
          const doc = view.state.doc;
          const head = view.state.selection.main.head;
          //: Cheap exit for the common case: a caret on a line with no pipe is not
          //: in a table, and reading the document to say so on every keystroke of a
          //: long page would be the cost of a feature most lines never use.
          if (!doc.lineAt(head).text.includes("|") && !doc.lineAt(view.state.selection.main.anchor).text.includes("|")) return null;
          const table = docTableParse.at(doc, head);
          if (!table) return null;
          const scroller = view.scrollDOM;
          const sr = scroller.getBoundingClientRect();
          const rect = (el) => {
            const b = el.getBoundingClientRect();
            return {
              x: Math.round(b.left - sr.left - scroller.clientLeft + scroller.scrollLeft),
              y: Math.round(b.top - sr.top - scroller.clientTop + scroller.scrollTop),
              w: Math.round(b.width),
              h: Math.round(b.height),
            };
          };
          const rows = [];
          let cols = [];
          for (const el of view.contentDOM.querySelectorAll(".cm-line.cm-md-table")) {
            const pos = view.posAtDOM(el);
            const index = table.rows.findIndex((row) => pos >= row.from && pos <= row.to);
            if (index < 0) continue;
            rows.push({ row: index, ...rect(el) });
            if (index === 0) cols = [...el.querySelectorAll(".cm-md-td")].map((cell, col) => ({ col, ...rect(cell) }));
          }
          if (!rows.length || !cols.length) return null;
          rows.sort((a, b) => a.row - b.row);
          const left = Math.min(...rows.map((r) => r.x));
          const right = Math.max(...rows.map((r) => r.x + r.w));
          const last = rows[rows.length - 1];
          return {
            room: docTableRoom(view, rows[0]),
            from: table.from,
            delim: table.delim,
            columns: table.columns,
            rows,
            cols,
            box: { left, top: rows[0].y, right, bottom: last.y + last.h },
            limit: scroller.clientWidth + scroller.scrollLeft,
          };
        }

        write(geo) {
          const signature = geo ? JSON.stringify([geo.from, geo.rows, geo.cols, geo.limit, geo.room]) : "";
          if (this.press && this.press.drag) return;
          if (signature === this.sig) return;
          this.sig = signature;
          this.geo = geo;
          this.layer.replaceChildren();
          if (!geo) return;
          const put = (cls, kind, index, box, label) => {
            const el = document.createElement("div");
            el.className = cls;
            el.dataset.kind = kind;
            el.dataset.index = String(index);
            el.title = label;
            el.setAttribute("aria-hidden", "true");
            el.style.left = `${box.x}px`;
            el.style.top = `${box.y}px`;
            el.style.width = `${box.w}px`;
            el.style.height = `${box.h}px`;
            this.layer.appendChild(el);
            return el;
          };
          //: Hit areas take the band the table's spacing leaves (16px above the header, the left
          //: padding beside the rows); the stylesheet draws the visible bar inside them.
          const band = 16;
          const { inside, high, top } = docTableColBand(geo, band);
          const side = Math.max(8, Math.min(band, geo.box.left));
          const lastCol = geo.cols[geo.cols.length - 1];
          geo.cols.forEach((c) => {
            const shorten = c === lastCol ? band + 2 : 0;
            put(`doc-table-grip doc-table-grip-col${inside ? " is-inside" : ""}`, "col", c.col, { x: c.x, y: top, w: Math.max(8, c.w - shorten), h: high },
              `Column ${c.col + 1}: click to select, drag to move, right-click for more`);
          });
          geo.rows.forEach((r) => {
            put("doc-table-grip doc-table-grip-row", "row", r.row, { x: geo.box.left - side, y: r.y, w: side, h: r.h },
              `${r.row === 0 ? "Header row" : `Row ${r.row - geo.delim}`}: click to select, drag to move, right-click for more`);
          });
          const addCol = put("doc-table-add doc-table-add-col", "add-col", 0,
            { x: lastCol.x + lastCol.w - band, y: geo.box.top - (inside ? 0 : high), w: band, h: inside ? band : high }, "Add a column at the end");
          const addRow = put("doc-table-add doc-table-add-row", "add-row", 0,
            { x: geo.box.left, y: geo.box.bottom, w: band, h: band }, "Add a row at the end");
          this.layer.appendChild(this.line);
        }

        pointerdown(event) {
          const grip = event.target instanceof Element ? event.target.closest(".doc-table-grip, .doc-table-add") : null;
          if (!grip || event.button !== 0 || !this.geo) return;
          //: Not a text press: the caret stays in the table, and the editor keeps
          //: its focus, which is what the commands read.
          event.preventDefault();
          this.press = { el: grip, kind: grip.dataset.kind, index: Number(grip.dataset.index), x: event.clientX, y: event.clientY, id: event.pointerId, drag: false, target: null };
          try {
            grip.setPointerCapture(event.pointerId);
          } catch {
            /* a pointer that is already gone: the release will not come, and the press is dropped below */
          }
        }

        pointermove(event) {
          const press = this.press;
          if (!press || event.pointerId !== press.id) return;
          //: The header is the table's shape, not a row that moves.
          const movable = press.kind === "col" || (press.kind === "row" && press.index > this.geo.delim);
          if (!press.drag && movable && Math.hypot(event.clientX - press.x, event.clientY - press.y) >= DOC_GRIP_DRAG_PX) {
            press.drag = true;
            this.layer.classList.add("is-dragging");
            press.el.classList.add("is-source");
          }
          if (!press.drag) return;
          const scroller = this.view.scrollDOM;
          const sr = scroller.getBoundingClientRect();
          const px = event.clientX - sr.left - scroller.clientLeft + scroller.scrollLeft;
          const py = event.clientY - sr.top - scroller.clientTop + scroller.scrollTop;
          const geo = this.geo;
          const line = this.line;
          line.classList.remove("hidden");
          if (press.kind === "col") {
            const slot = geo.cols.filter((c) => c.x + c.w / 2 < px).length;
            press.target = slot > press.index ? slot - 1 : slot;
            const edge = slot < geo.cols.length ? geo.cols[slot].x : geo.cols[geo.cols.length - 1].x + geo.cols[geo.cols.length - 1].w;
            line.className = "doc-table-grip-line doc-table-grip-line-col";
            line.style.left = `${edge}px`;
            line.style.top = `${geo.box.top}px`;
            line.style.height = `${geo.box.bottom - geo.box.top}px`;
            line.style.width = "";
          } else {
            const body = geo.rows.filter((r) => r.row > geo.delim);
            const slot = body.filter((r) => r.y + r.h / 2 < py).length;
            const slotRow = geo.delim + 1 + slot;
            press.target = slotRow > press.index ? slotRow - 1 : slotRow;
            const edge = slot < body.length ? body[slot].y : body[body.length - 1].y + body[body.length - 1].h;
            line.className = "doc-table-grip-line doc-table-grip-line-row";
            line.style.top = `${edge}px`;
            line.style.left = `${geo.box.left}px`;
            line.style.width = `${geo.box.right - geo.box.left}px`;
            line.style.height = "";
          }
        }

        pointerup(event) {
          const press = this.press;
          if (!press || event.pointerId !== press.id) return;
          this.finish();
          if (press.drag) {
            if (press.target != null && press.target !== press.index) this.commitMove(press);
            else this.view.requestMeasure(this.measure);
            return;
          }
          const grip = document.elementFromPoint(event.clientX, event.clientY);
          //: A release off the grip it began on is a cancelled press, as it is on
          //: every button.
          if (!(grip instanceof Element) || grip.closest(".doc-table-grip, .doc-table-add") !== press.el) return;
          this.click(press);
        }

        pointercancel() {
          if (this.press) this.finish();
          this.view.requestMeasure(this.measure);
        }

        finish() {
          const press = this.press;
          this.press = null;
          this.layer.classList.remove("is-dragging");
          this.line.classList.add("hidden");
          if (press && press.el) {
            press.el.classList.remove("is-source");
            try {
              press.el.releasePointerCapture(press.id);
            } catch {
              /* released already */
            }
          }
        }

        //: The live table the grips were drawn for, or null if the document moved
        //: under them.
        context() {
          const surface = asSurface(this.view.contentDOM) || docSurface();
          const context = surface && docTableContext(surface);
          return context && this.geo && context.table.from === this.geo.from ? context : null;
        }

        click(press) {
          const context = this.context();
          if (!context) return;
          const table = context.table;
          if (press.kind === "col" || press.kind === "row") {
            context.cell = press.kind === "row" ? { row: press.index, col: context.cell.col } : { row: context.cell.row, col: press.index };
            docTableSelect(context, press.kind === "col" ? "column" : "row");
          } else if (press.kind === "add-col") {
            context.cell = { row: context.cell.row === table.delim ? 0 : context.cell.row, col: table.columns - 1 };
            docTableCommandRun("col-right", context);
          } else if (press.kind === "add-row") {
            context.cell = { row: table.rows.length - 1, col: context.cell.col };
            docTableCommandRun("row-below", context);
          }
          this.view.focus();
        }

        commitMove(press) {
          const context = this.context();
          if (!context) return;
          const delta = press.target - press.index;
          const edits = press.kind === "col"
            ? docTableMoveColumnEdits(context.table, press.index, delta)
            : docTableMoveRowEdits(context.table, press.index, delta);
          docTableDispatch(context, edits);
          //: The moved row or column stays selected, so the person sees where it
          //: went and the next press acts on it.
          const table = docTableParse(context.surface.text, context.table.from);
          if (table) {
            const cell = press.kind === "col" ? { row: 0, col: press.target } : { row: press.target, col: 0 };
            docTableSelect({ surface: context.surface, table, cell }, press.kind === "col" ? "column" : "row");
          }
          this.view.focus();
        }
      }
    );
    return docViewState.tableGrips;
  }
  function docTableCommandRun(id, context) {
    const command = DOC_TABLE_COMMANDS.find((item) => item.id === id);
    if (!command || (command.enabled && !command.enabled(context))) return false;
    return command.run(context) !== false;
  }

  //: The file's surface: what other files call (L335).
  Object.assign(window, { docTableMenuItems, docTableMenu, DOC_GRIP_DRAG_PX, docTableGripsPlugin });
})();

// Folded in whole from documents-block-move.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// moving a block of a markdown document with Alt+Up and Alt+Down,
// and the palette's door to the same move. Moved out of documents-commands.js
// whole for the file size cap (L624); nothing here runs at load.
(() => {
  //: The blocks of a document from line `first` on: a fenced code block, a heading
  //: line, or a run of text lines up to the next blank, heading or fence.
  function docMoveBlocks(lines, first) {
    const fence = /^\s{0,3}(```|~~~)/;
    const atx = /^#{1,6}\s/;
    const blocks = [];
    for (let i = first; i < lines.length; ) {
      const line = lines[i];
      if (!line.trim()) {
        i += 1;
      } else if (fence.test(line)) {
        const mark = line.trim().slice(0, 3);
        let end = i + 1;
        while (end < lines.length && !lines[end].trim().startsWith(mark)) end += 1;
        end = Math.min(end + 1, lines.length);
        blocks.push({ from: i, to: end, kind: "code" });
        i = end;
      } else if (atx.test(line)) {
        blocks.push({ from: i, to: i + 1, kind: "heading" });
        i += 1;
      } else {
        let end = i + 1;
        while (end < lines.length && lines[end].trim() && !atx.test(lines[end]) && !fence.test(lines[end])) end += 1;
        blocks.push({ from: i, to: end, kind: "text" });
        i = end;
      }
    }
    return blocks;
  }

  //: **Alt+Up and Alt+Down in a markdown document move a block** (INBOX 904 B20,
  //: the owner's "manage mode for lined documents", taken as the keyboard half
  //: the owner's recommendation names). The editor's own line move is right for
  //: code and wrong for prose: it swaps a line with the *blank line* beside it,
  //: so `beta` moved up from under `alpha` lands between them and the next press
  //: welds the two paragraphs. The unit here is what a reader sees as one thing:
  //: a paragraph or quote or table (a run of lines), a fenced block (its blank
  //: lines included), a list item with everything nested under it, a heading's
  //: whole section. It swaps with the neighbour of the same kind and leaves the
  //: blank lines between them where they were, so a move is one edit and moving
  //: back is byte-exact.
  //:
  //: Pure: the text, the caret offset and a direction in; `{from, to, insert,
  //: caret}` out, `{noop: true}` for "there is nothing to swap with" (swallowed,
  //: so the default move cannot weld what this one refused), or null for "not
  //: mine" (a blank line, the frontmatter), which leaves the key to the default.
  //: Numbered items swap their *text* and keep their numbers.
  function docBlockMoveEdit(text, offset, delta) {
    const source = String(text == null ? "" : text);
    const lines = source.split("\n");
    const starts = [];
    let total = 0;
    for (const line of lines) {
      starts.push(total);
      total += line.length + 1;
    }
    let row = 0;
    while (row + 1 < lines.length && starts[row + 1] <= offset) row += 1;
    //: A `---` frontmatter block is metadata, not a block of the document:
    //: nothing moves into it or out of it, and the lines in it are the default's.
    let first = 0;
    if (lines[0] === "---") {
      const close = lines.indexOf("---", 1);
      if (close > 0) first = close + 1;
    }
    if (row < first) return null;
    const blocks = docMoveBlocks(lines, first);
    const at = blocks.findIndex((block) => row >= block.from && row < block.to);
    if (at < 0) return null;
    const noop = { noop: true };
    const ordered = /^(\s*)(\d+)([.)])(\s+)/;
    // `a` is the earlier run, `b` the later; the caret's run is `b` for Up.
    const swap = (a, b, pad, keepNumbers) => {
      const aLines = lines.slice(a.from, a.to);
      const bLines = lines.slice(b.from, b.to);
      const gap = lines.slice(a.to, b.from);
      //: Two sections that touch have no blank line between them, and the last
      //: one of a document often has none after it: moved up it would weld its
      //: last paragraph to the next heading. One blank line, and the one the
      //: other side no longer needs comes off the end.
      if (pad && !gap.length && bLines.length && bLines[bLines.length - 1].trim()) {
        bLines.push("");
        if (b.to === lines.length && aLines.length && !aLines[aLines.length - 1].trim()) aLines.pop();
      }
      const moverIsB = row >= b.from;
      let shift = 0;
      const pa = keepNumbers ? ordered.exec(aLines[0]) : null;
      const pb = keepNumbers ? ordered.exec(bLines[0]) : null;
      if (pa && pb) {
        aLines[0] = pb[0] + aLines[0].slice(pa[0].length);
        bLines[0] = pa[0] + bLines[0].slice(pb[0].length);
        const mover = moverIsB ? b : a;
        if (row === mover.from) {
          const was = moverIsB ? pb[0].length : pa[0].length;
          const now = moverIsB ? pa[0].length : pb[0].length;
          const col = offset - starts[row];
          shift = col >= was ? now - was : Math.min(col, now) - col;
        }
      }
      const head = [...bLines, ...gap];
      const base = starts[a.from];
      const caret = moverIsB
        ? base + (offset - starts[b.from]) + shift
        : base + head.join("\n").length + (head.length ? 1 : 0) + (offset - starts[a.from]) + shift;
      const more = b.to < lines.length;
      //: `unit` is what the caret's block spans and `hopFrom`/`hopTo` the neighbour
      //: it swaps with (offsets in this text): the drag handle shows beside the
      //: unit and decides how many neighbours a drop is past.
      const edge = (run) => (run.to < lines.length ? starts[run.to] : source.length);
      const mover = moverIsB ? b : a;
      const hop = moverIsB ? a : b;
      return {
        from: base,
        to: more ? starts[b.to] : source.length,
        insert: [...head, ...aLines].join("\n") + (more ? "\n" : ""),
        caret,
        unit: { from: starts[mover.from], to: edge(mover) },
        hopFrom: starts[hop.from],
        hopTo: edge(hop),
      };
    };
    const swapItems = (one, two) => swap(one, two, false, true);

    //: A heading moves with its section, among the headings of its own level
    //: and inside its own parent: past a shallower heading it would change what
    //: it belongs to, which a move should never do silently.
    if (blocks[at].kind === "heading") {
      const headings = docScanHeadings(source).filter((h) => h.line >= first);
      const index = headings.findIndex((h) => h.line === row);
      if (index >= 0) {
        const level = headings[index].level;
        const own = docSectionRange(headings, index, lines.length);
        let target = -1;
        if (delta < 0) {
          for (let k = index - 1; k >= 0 && headings[k].level >= level; k -= 1) {
            if (headings[k].level === level) {
              target = k;
              break;
            }
          }
        } else {
          const next = headings.findIndex((h) => h.line === own.to);
          if (next >= 0 && headings[next].level === level) target = next;
        }
        if (target < 0) return noop;
        const other = docSectionRange(headings, target, lines.length);
        return delta < 0 ? swap(other, own, true, false) : swap(own, other, true, false);
      }
    }

    //: A list item is its line plus every line indented under it (a blank line
    //: counts when something indented follows it), and swaps with the item of
    //: the same indent beside it; the end of the list is the end of the move.
    const marker = /^(\s*)([-*+]|\d+[.)])\s+/;
    const indentOf = (line) => /^\s*/.exec(line)[0].length;
    if (marker.test(lines[row])) {
      const itemAt = (start) => {
        const depth = indentOf(lines[start]);
        let end = start + 1;
        while (end < lines.length) {
          let next = end;
          while (next < lines.length && !lines[next].trim()) next += 1;
          if (next >= lines.length || indentOf(lines[next]) <= depth) break;
          end = next + 1;
        }
        return { from: start, to: end };
      };
      const depth = indentOf(lines[row]);
      const own = itemAt(row);
      if (delta > 0) {
        let next = own.to;
        while (next < lines.length && !lines[next].trim()) next += 1;
        if (next >= lines.length || indentOf(lines[next]) !== depth || !marker.test(lines[next])) return noop;
        return swapItems(own, itemAt(next));
      }
      let k = row - 1;
      while (k >= first && !lines[k].trim()) k -= 1;
      for (; k >= first; k -= 1) {
        const line = lines[k];
        if (!line.trim()) continue;
        const here = indentOf(line);
        if (here === depth && marker.test(line)) return swapItems(itemAt(k), own);
        if (here <= depth) break;
      }
      return noop;
    }

    const other = blocks[at + delta];
    if (!other) return noop;
    return delta < 0 ? swap(other, blocks[at], false, false) : swap(blocks[at], other, false, false);
  }
  //: **A selection moves as one** (L-documents-178): the whole blocks the selection touches swap
  //: with the neighbouring block, gap lines kept where they were. Same shape as `docBlockMoveEdit`
  //: plus `selFrom`/`selTo` (where the moved text sits after), `noop`, or null for "not mine".
  function docRangeMoveEdit(text, a, b, delta) {
    const source = String(text == null ? "" : text);
    const lines = source.split("\n");
    const starts = lines.map((_, k) => lines.slice(0, k).reduce((n, l) => n + l.length + 1, 0));
    const rowOf = (off) => Math.max(0, starts.findLastIndex((x) => x <= off));
    const close = lines[0] === "---" ? lines.indexOf("---", 1) : -1;
    const first = close > 0 ? close + 1 : 0;
    const r0 = rowOf(Math.min(a, b));
    let r1 = rowOf(Math.max(a, b));
    if (b !== a && Math.max(a, b) === starts[r1] && r1 > r0) r1 -= 1;
    const blocks = docMoveBlocks(lines, first);
    const ia = blocks.findIndex((x) => r0 >= x.from && r0 < x.to);
    if (r0 < first || ia < 0) return null;
    const ib = Math.max(ia, blocks.findIndex((x) => r1 >= x.from && r1 < x.to));
    const sel = { from: blocks[ia].from, to: blocks[ib].to };
    const nb = blocks[delta < 0 ? ia - 1 : ib + 1];
    if (!nb) return { noop: true };
    const [A, B] = delta < 0 ? [nb, sel] : [sel, nb];
    const part = (run) => lines.slice(run.from, run.to);
    const gap = lines.slice(A.to, B.from);
    const more = B.to < lines.length;
    const width = (arr) => (arr.length ? arr.join("\n").length + 1 : 0);
    const selFrom = starts[A.from] + (delta < 0 ? 0 : width([...part(B), ...gap]));
    const edge = (run) => (run.to < lines.length ? starts[run.to] : source.length);
    return {
      from: starts[A.from],
      to: edge(B),
      insert: [...part(B), ...gap, ...part(A)].join("\n") + (more ? "\n" : ""),
      caret: selFrom,
      selFrom,
      selTo: selFrom + part(sel).join("\n").length,
      unit: { from: starts[sel.from], to: edge(sel) },
      hopFrom: starts[nb.from],
      hopTo: edge(nb),
    };
  }
  //: The key's half: only a markdown document (a code file keeps the editor's
  //: own line move, which is what code wants), a caret moves its block and a selection
  //: moves the blocks it touches as one, and a
  //: decline hands the key back so the default still answers it.
  function docBlockMoveRun(view, delta) {
    if (!docFileType().previewable) return false;
    const selection = view.state.selection;
    if (selection.ranges.length !== 1) return false;
    const { from, to } = selection.main;
    const edit = selection.main.empty ? docBlockMoveEdit(docStr(view.state.doc), selection.main.head, delta) : docRangeMoveEdit(docStr(view.state.doc), from, to, delta);
    if (!edit) return false;
    if (edit.noop) return true;
    view.dispatch({
      changes: { from: edit.from, to: edit.to, insert: edit.insert },
      selection: edit.selFrom == null ? { anchor: edit.caret } : { anchor: edit.selFrom, head: edit.selTo },
      scrollIntoView: true,
      userEvent: "move.line",
    });
    return true;
  }
  //: The palette's door to the same move: focus is in the palette, so it aims at
  //: the editor and says what to do when the caret is not in a block.
  function docBlockMoveCommand(delta) {
    if (!docCmView) return;
    docCmView.focus();
    if (!docBlockMoveRun(docCmView, delta)) announce("Put the cursor in a paragraph, list item, table or section of a text document first.");
  }
  //: The palette rows in documents-commands.js reach the move through this.
  docBlockMoveRun.command = docBlockMoveCommand;
  Object.assign(window, { docBlockMoveEdit, docRangeMoveEdit, docBlockMoveRun });
})();
