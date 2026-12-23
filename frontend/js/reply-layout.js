// reply-kit.js, part 4: **answer layouts** (L-chat-633, the owner 2026-12-13: "show it to me in a cool ui
// layout. the ai should be able to do the same and better in the same cool ui layouts"). The `panel: "layout"`
// event carries one block (`ai/answer_layout.py` has the shape): tiles, a table, note cards, a timeline or a
// single record, drawn from the reply panel's shell and the recipes the rest of the app already uses (the
// Statistics tile, the markdown table with its Copy and CSV bar, the document embed's note card). The words
// above it stand without it; whoever wrote them, the block is the same (CHAT_PLAN decision 75).
(() => {
  const Kit = window.ReplyKit;
  const ICONS = { tiles: "ph:chart-bar", table: "ph:table", cards: "ph:note", timeline: "ph:clock-counter-clockwise", record: "ph:note" };

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const figure = (value) => (typeof value === "number" ? value.toLocaleString() : String(value ?? ""));
  const openNote = (id) => () => openNoteAtPassage(id, "");
  //: A note named in a row or on a line: the link-style press (`button.linklike`) that opens it.
  const noteButton = (id, words) => {
    const b = el("button", "linklike reply-layout-open", words);
    b.type = "button";
    b.title = "Open this note";
    b.addEventListener("click", openNote(id));
    return b;
  };

  //: The Statistics tile (`.reply-stat`), a figure that may be words ("Nov") as well as a count.
  function tilesBody(layout) {
    const grid = el("div", "reply-stat-grid");
    for (const item of layout.items) {
      const tile = el("div", "reply-stat");
      tile.setAttribute("role", "group");
      tile.setAttribute("aria-label", `${figure(item.value)} ${item.label}${item.line ? `, ${item.line}` : ""}`);
      const top = el("div", "reply-stat-top");
      top.appendChild(el("strong", "reply-stat-value", figure(item.value)));
      tile.append(top, el("span", "reply-stat-label", item.label));
      if (item.line) tile.appendChild(el("span", "muted reply-stat-line", item.line));
      grid.appendChild(tile);
    }
    return grid;
  }

  //: The markdown table (`.md-table` in its keyboard-reachable scroller) and its bar (`buildTableBlock`:
  //: Copy, Markdown, CSV, Full view). A column of figures sits at the end edge in tabular figures.
  function tableBody(layout) {
    const cols = layout.columns;
    const table = el("table", "md-table");
    const head = el("tr");
    for (const c of cols) {
      const th = el("th", c.align === "end" ? "is-num" : "", c.label || c.key);
      th.scope = "col";
      head.appendChild(th);
    }
    table.appendChild(el("thead")).appendChild(head);
    const body = table.appendChild(el("tbody"));
    for (const row of layout.rows) {
      const tr = body.appendChild(el("tr"));
      cols.forEach((c, i) => {
        const td = tr.appendChild(el("td", c.align === "end" ? "is-num" : ""));
        if (i === 0 && Number.isInteger(row.id)) td.appendChild(noteButton(row.id, figure(row[c.key])));
        else td.textContent = figure(row[c.key]);
      });
    }
    const scroller = openNavHistoryMenu.tableScroller();
    scroller.setAttribute("aria-label", layout.title || "Table");
    scroller.appendChild(table);
    const shell = el("div", "code-block md-table-block");
    shell.appendChild(scroller);
    const headers = cols.map((c) => c.label || c.key);
    const rows = layout.rows.map((row) => cols.map((c) => figure(row[c.key])));
    const raw = [headers, headers.map(() => "---"), ...rows].map((r) => `| ${r.join(" | ")} |`);
    ensureModule("tableBlock").then((ok) => ok && buildTableBlock(scroller, headers, rows, raw, shell));
    return shell;
  }

  //: The document embed's note card (`.embed-card`, `replyNoteCard`'s look) from the block's own words, so a
  //: card needs no note in the page's cache: the whole card is the one button that opens the note.
  function cardsBody(layout) {
    const grid = el("div", "reply-layout-cards");
    for (const item of layout.items) {
      const card = el("button", "embed-card reply-note-card");
      card.type = "button";
      card.title = "Open this note";
      const tile = el("span", "embed-card-tile");
      tile.setAttribute("aria-hidden", "true");
      tile.appendChild(el("i", "ph ph-note"));
      const text = el("span", "embed-card-text");
      text.appendChild(el("span", "embed-card-title", item.title));
      if (item.meta) text.appendChild(el("span", "embed-card-meta", item.meta));
      if (item.snippet) text.appendChild(el("span", "embed-card-preview", item.snippet));
      const go = el("i", "ph ph-arrow-square-out embed-card-go");
      go.setAttribute("aria-hidden", "true");
      card.append(tile, text, go);
      if (Number.isInteger(item.id)) card.addEventListener("click", openNote(item.id));
      else card.disabled = true;
      grid.appendChild(card);
    }
    return grid;
  }

  //: A dated list, oldest at the top as time runs: the date in its own column, the thing beside it.
  function timelineBody(layout) {
    const list = el("ol", "reply-layout-timeline");
    for (const item of layout.items) {
      const li = list.appendChild(el("li"));
      const when = li.appendChild(el("time", "reply-layout-when muted", formatLayoutDate(item.at)));
      when.dateTime = item.at;
      li.appendChild(Number.isInteger(item.id) ? noteButton(item.id, item.label) : el("span", "", item.label));
    }
    return list;
  }

  function recordBody(layout) {
    const list = el("dl", "reply-layout-record");
    for (const field of layout.fields) list.append(el("dt", "muted", field.label), el("dd", typeof field.value === "number" ? "is-num" : "", figure(field.value)));
    return list;
  }

  //: The month in full, as the answer above it says its days (L-general-4735).
  function formatLayoutDate(iso) {
    const day = new Date(String(iso).length === 10 ? `${iso}T00:00:00` : iso);
    return Number.isNaN(day.getTime()) ? String(iso) : day.toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
  }

  const BODIES = { tiles: tilesBody, table: tableBody, cards: cardsBody, timeline: timelineBody, record: recordBody };

  function replyLayoutPanel(event) {
    const layout = event.layout || {};
    const build = BODIES[layout.kind];
    if (!build) return null;
    const { panel, head } = Kit.replyPanelShell("reply-layout", layout.title || "Answer", ICONS[layout.kind]);
    panel.dataset.layout = layout.kind;
    if (layout.kind === "record" && Number.isInteger(layout.id)) {
      const open = el("button", "ghost quiet small reply-panel-open");
      open.type = "button";
      setLabel(open, "ph:arrow-square-out Open");
      open.addEventListener("click", openNote(layout.id));
      head.appendChild(open);
    }
    panel.appendChild(build(layout));
    return panel;
  }

  Kit.panels = { ...(Kit.panels || {}), layout: replyLayoutPanel };
})();
