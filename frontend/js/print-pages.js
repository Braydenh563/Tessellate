// print-pages.js: the printed page. One builder makes the sheets the preview shows and the sheets the printer gets, for a
// document, a note, a chat answer and the manual (the owner, 2026-12-22: "a preview??").
//
// **How a page is cut.** The whole text is laid out once in a multi-column flow whose columns are the size of the page's text
// box, so the browser's own fragmentation decides where a page ends (widows, a heading kept with its text, a table row kept
// whole). A sheet is then a window on one of those columns: it holds copies of the blocks that touch it, at the place they
// had. Printing puts those same sheets on `@page { margin: 0 }`, so what is printed is what was shown, header and footer
// included, in every browser and not only in one that draws page-margin boxes.
//
// `frontend/css/print-lazy.css` is the look of the paper. Loaded in the Library bundle (a plain Ctrl+P has no time to fetch
// it) and by `lazyScript` elsewhere. One closure, one export.
(() => {
  const KEY = "docPrintSetup";
  const SETS_KEY = "printSets";
  //: The sheets in millimetres: the dialog, the Word page and the editor's Page view read this one table (L-documents-315).
  const PAPER = { A3: [297, 420], A4: [210, 297], A5: [148, 210], Letter: [215.9, 279.4], Legal: [215.9, 355.6] };
  const MARGINS = { narrow: 12, normal: 20, wide: 28 };
  //: Between two columns of the flow, so what hangs out of one page's text box never shows in the next one's.
  const GAP = 40;
  const SIDES = ["top", "right", "bottom", "left"];

  //: The page-number formats (L-documents-251): the words in the dialog and the text for page `n` of `all`.
  // PRINT-FORMATS-BEGIN
  const FORMATS = {
    "1": { label: "1, 2, 3", text: (n) => String(n) },
    i: { label: "i, ii, iii", text: (n) => roman(n) },
    a: { label: "a, b, c", text: (n) => letters(n) },
    of: { label: "Page 1 of 3", text: (n, all) => `Page ${n} of ${all}` },
  };
  function roman(n) {
    let left = n;
    let out = "";
    for (const [value, sign] of [[1000, "m"], [900, "cm"], [500, "d"], [400, "cd"], [100, "c"], [90, "xc"], [50, "l"], [40, "xl"], [10, "x"], [9, "ix"], [5, "v"], [4, "iv"], [1, "i"]])
      for (; left >= value; left -= value) out += sign;
    return out;
  }
  function letters(n) {
    let out = "";
    for (let left = n; left > 0; left = Math.floor((left - 1) / 26)) out = String.fromCharCode(97 + ((left - 1) % 26)) + out;
    return out;
  }
  // PRINT-FORMATS-END

  //: Export styles (L-documents-246): plain is the page as it reads on screen; report puts a rule under headings; academic sets
  //: the body in a serif with open leading and justified lines. `SCOPE` is the sheet's text here and the file's `main` in the
  //: HTML export, so the two are one set of rules (L-documents-316).
  const STYLES = {
    plain: "",
    report: "SCOPE :is(h1, h2) { border-bottom: 0.75pt solid #888; padding-bottom: 2pt; } SCOPE :is(h1, h2, h3) { break-after: avoid; }",
    academic: 'SCOPE { font-family: Georgia, "Times New Roman", serif; line-height: 1.7; text-align: justify; }' +
      ' SCOPE :is(h1, h2, h3) { font-family: Georgia, "Times New Roman", serif; break-after: avoid; }',
  };
  const styleCss = (style, scope) => (STYLES[style] || "").replaceAll("SCOPE", scope);

  //: What each choice may be, the first the one a new person gets. A saved value that is not one of these falls back to it, so an
  //: old or broken setup never reaches the page.
  const CHOICES = {
    size: ["A4", "A3", "A5", "Letter", "Legal", "own"],
    orientation: ["portrait", "landscape"],
    margin: ["normal", "narrow", "wide", "own"],
    style: ["plain", "report", "academic"],
    font: ["style", "sans", "serif", "mono"],
    spacing: ["style", "1.15", "1.5", "2"],
    columns: ["doc", "1", "2", "3"],
    numberFormat: ["of", "1", "i", "a"],
    images: ["full", "small", "off"],
    tasks: ["as", "plain", "open"],
  };
  const SWITCHES = { numbers: true, firstPage: false, mirror: false, showTitle: true, cover: false, contents: false, h1Page: false, numberHeadings: false, links: true, comments: true, suggestions: true, mono: false };
  const NUMBERS = { width: [210, 60, 1200], height: [297, 60, 1200], textSize: [11, 6, 24] };
  const SLOTS = ["none", "title", "date", "page", "words"];

  function clean(saved = {}) {
    const setup = {};
    for (const [key, options] of Object.entries(CHOICES)) setup[key] = options.includes(String(saved[key])) ? String(saved[key]) : options[0];
    //: Letter where the reader's own locale says it (the US and Canada print on it), A4 everywhere else, until they choose.
    if (!CHOICES.size.includes(saved.size) && /-(US|CA)$/i.test(navigator.language || "")) setup.size = "Letter";
    for (const [key, usual] of Object.entries(SWITCHES)) setup[key] = typeof saved[key] === "boolean" ? saved[key] : usual;
    const within = (value, [usual, low, high]) => (Number.isFinite(Number(value)) && value !== "" && value !== null ? Math.min(high, Math.max(low, Number(value))) : usual);
    for (const [key, range] of Object.entries(NUMBERS)) setup[key] = within(saved[key], range);
    setup.margins = SIDES.map((_, at) => within(saved.margins?.[at], [MARGINS.normal, 0, 150]));
    const slots = (row, usual) => usual.map((word, at) => (SLOTS.includes(row?.[at]) ? row[at] : word));
    setup.head = slots(saved.head, ["none", "title", "none"]);
    setup.foot = slots(saved.foot, ["none", "page", "none"]);
    setup.words = typeof saved.words === "string" ? saved.words.slice(0, 120) : "";
    return setup;
  }
  const read = () => clean(prefs.json(KEY, {}));
  //: The format, the pages and the selection are this one print's, so `clean` leaves them out of what is kept.
  const save = (setup) => prefs.set(KEY, JSON.stringify(clean(setup)));

  //: Named sets of choices, the way a map's saved looks are kept (whiteboard-map-dialogs.js).
  const sets = {
    all: () => prefs.json(SETS_KEY, {}),
    keep(name, setup) { return prefs.setJSON(SETS_KEY, { ...sets.all(), [name]: clean(setup) }); },
    forget(name) {
      const { [name]: _gone, ...rest } = sets.all();
      return prefs.setJSON(SETS_KEY, rest);
    },
  };

  //: The sheet of a setup in millimetres: its size as it is turned, and its four margins, each leaving some page to write on.
  function sheetOf(setup) {
    const [w, h] = PAPER[setup.size] || [setup.width, setup.height];
    const [width, height] = setup.orientation === "landscape" ? [Math.max(w, h), Math.min(w, h)] : [Math.min(w, h), Math.max(w, h)];
    const edge = MARGINS[setup.margin];
    const sides = edge === undefined ? setup.margins : [edge, edge, edge, edge];
    const fit = (mm, side) => Math.min(mm, side * 0.4);
    return { width, height, top: fit(sides[0], height), right: fit(sides[1], width), bottom: fit(sides[2], height), left: fit(sides[3], width) };
  }

  const el = (tag, className = "", text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  // --- the text, made ready for paper ---------------------------------------------------------------------------------------

  const same = (a, b) => a.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim() === b.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  //: A name with no spaces and an ending, or joined by dashes and underscores, is a file's and not a title.
  const isFileName = (name) => /^\S+\.\w{1,8}$/.test(name) || (!/\s/.test(name) && /[_-]/.test(name)) || /\.(md|txt|docx?|pdf|html?)$/i.test(name);

  //: **The name once** (the owner's print of 2026-12-22 had it as header, as title and as the first heading). `line` is the title
  //: the renderer put above the text; it goes when the text opens on a heading that says the same, or when the name is only a
  //: file's. Answers what the header calls the document.
  function titleOnce(flow, title, setup) {
    const line = flow.querySelector(":scope > .doc-preview-title");
    const first = line ? line.nextElementSibling : flow.firstElementChild;
    const heading = first?.matches("h1, .md-h1") ? first.textContent.trim() : "";
    const name = heading && isFileName(title) ? heading : title;
    if (line && (!setup.showTitle || setup.cover || (heading && (same(heading, title) || isFileName(title))))) line.remove();
    const opens = flow.firstElementChild;
    if (setup.cover && opens?.matches("h1, .md-h1") && same(opens.textContent, name)) opens.remove();
    return { name, onFirst: setup.cover || (!!opens?.matches("h1, .md-h1, .doc-preview-title") && same(opens.textContent, name)) };
  }

  //: A box drawn in ink, where a form control took the app's accent and stood on its own line. The item's own words sit in a span,
  //: so a finished task's line runs through them and not through what is listed under it.
  function taskBoxes(flow, tasks) {
    for (const input of [...flow.querySelectorAll('input[type="checkbox"]')]) {
      const item = input.closest("li");
      const own = item && item.contains(input) && [...item.childNodes].find((node) => node.nodeType === 1 || node.data?.trim())?.contains?.(input);
      const on = input.checked || input.hasAttribute("checked");
      if (own && on && tasks === "open") {
        const list = item.parentElement;
        item.remove();
        if (!list.children.length) list.remove();
        continue;
      }
      const box = el("span", on ? "print-box print-box-on" : "print-box");
      box.setAttribute("role", "img");
      box.setAttribute("aria-label", on ? "Done" : "Not done");
      (input.closest(".cm-md-task-hit") || input).replaceWith(box);
      if (!own) continue;
      const words = el("span", on && tasks === "as" ? "print-task-words print-done" : "print-task-words");
      box.after(words);
      while (words.nextSibling && !(words.nextSibling.nodeType === 1 && words.nextSibling.matches("ul, ol, p, blockquote, pre, div, table"))) words.append(words.nextSibling);
      words.prepend(box);
      item.classList.replace("md-task", "print-task") || item.classList.add("print-task");
    }
  }

  //: Nothing opens on paper: a fold is a plain box, its head a plain line.
  function unfold(flow) {
    for (const node of [...flow.querySelectorAll("details, summary")]) {
      const box = el("div", node.className);
      box.append(...node.childNodes);
      node.replaceWith(box);
    }
  }

  function numberHeadings(headings) {
    const count = [0, 0, 0, 0, 0, 0];
    const top = Math.min(...headings.map((h) => h.level));
    for (const { node, level } of headings) {
      const at = level - top;
      count[at] += 1;
      count.fill(0, at + 1);
      node.prepend(el("span", "print-heading-no", `${count.slice(0, at + 1).join(".")}${at ? "" : "."} `));
    }
  }

  const headingsOf = (flow) => [...flow.querySelectorAll("h1, h2, h3, h4, h5, h6")]
    .filter((node) => !node.closest(".doc-preview-title, .print-contents, .callout") && node.textContent.trim())
    .map((node) => ({ node, level: Number(/md-h(\d)/.exec(node.className)?.[1] || node.tagName[1]) }));

  function contentsList(headings) {
    const nav = el("nav", "print-contents");
    nav.append(el("p", "print-contents-head", "Contents"));
    const top = Math.min(...headings.map((h) => h.level));
    for (const { node, level } of headings) {
      if (level - top > 2) continue;
      node.id ||= `print-h-${nav.children.length}`;
      const row = el("a", `print-contents-row print-contents-${level - top}`);
      row.setAttribute("href", `#${node.id}`);
      row.append(el("span", "print-contents-words", node.textContent.trim()), el("span", "print-contents-dots"), el("span", "print-contents-no"));
      nav.append(row);
    }
    return nav;
  }

  //: Pictures get the size they have on screen as attributes, so the pages are cut the same before and after they are drawn.
  function pictures(flow, live, setup) {
    const sizes = [...live.querySelectorAll("img")].map((img) => [img.naturalWidth, img.naturalHeight]);
    [...flow.querySelectorAll("img")].forEach((img, at) => {
      if (setup.images === "off" && !img.closest(".md-mermaid")) {
        const frame = img.closest("figure, .cm-md-image-frame, .md-picture") || img;
        const holder = frame.parentElement;
        frame.remove();
        if (holder !== flow && holder?.matches("p, div") && !holder.textContent.trim() && !holder.querySelector("img")) holder.remove();
        return;
      }
      img.removeAttribute("loading");
      const [w, h] = sizes[at] || [];
      if (w && h && !img.hasAttribute("width")) [img.width, img.height] = [w, h];
    });
  }

  //: How many columns the text takes: the one chosen, or the document's own (`columns: 2` in its properties).
  const columnsOf = (setup, own) => (setup.columns === "doc" ? own || 1 : Number(setup.columns));

  //: Columns on a page, under the title. A new page ends one pair of columns and starts another: inside a pair, a break would only
  //: move to the next column.
  function inColumns(flow, count, lead, titled) {
    const line = titled && flow.firstElementChild;
    if (line) lead.push(line);
    let cols = null;
    for (const node of [...flow.childNodes]) {
      if (node === line) continue;
      const turns = node.nodeType === 1 && node.matches(".md-page-break, .print-new-page");
      if (!cols || turns) {
        cols = el("div", turns ? "print-cols print-new-page" : "print-cols");
        cols.style.columnCount = String(count);
        flow.append(cols);
      }
      if (turns && node.matches(".md-page-break")) node.remove();
      else (node.nodeType === 1 && node.classList.remove("print-new-page"), cols.append(node));
    }
  }

  //: An address after each link that does not already say it, when asked for. Its own ids: the page behind holds the same ones, and
  //: a link on paper would go to that hidden copy.
  function linksAndIds(flow, addresses) {
    const bare = (words) => words.trim().replace(/\/$/, "");
    if (addresses) for (const link of flow.querySelectorAll('a[href^="http"]')) {
      const href = link.getAttribute("href");
      if (!link.querySelector("img") && bare(link.textContent) !== bare(href)) link.after(el("span", "print-link", ` (${href})`));
    }
    for (const node of flow.querySelectorAll("[id]")) if (!node.closest("svg")) node.id = `print-${node.id}`;
    for (const link of flow.querySelectorAll('a[href^="#"]')) link.setAttribute("href", `#print-${link.getAttribute("href").slice(1)}`);
  }

  function coverOf(name, date) {
    const cover = el("div", "print-cover");
    cover.append(el("p", "print-cover-title", name || "Untitled"), el("p", "print-cover-date", date));
    return cover;
  }

  //: The app's text as paper's: `live` is the rendered text (never changed here), the answer a flow ready to be laid out.
  function compose(live, setup, { title = "", date = "", columns = 1 }) {
    const flow = el("div", "print-flow markdown-body");
    for (const node of live.childNodes) flow.append(node.cloneNode(true));
    pictures(flow, live, setup);
    const { name, onFirst } = titleOnce(flow, title, setup);
    unfold(flow);
    taskBoxes(flow, setup.tasks);
    linksAndIds(flow, setup.links);
    const headings = headingsOf(flow);
    if (headings.length && setup.numberHeadings) numberHeadings(headings);
    if (setup.h1Page) for (const { node, level } of headings) if (level === 1 && node.parentElement === flow && node !== flow.firstElementChild) node.classList.add("print-new-page");
    for (const end of ["firstElementChild", "lastElementChild"]) while (flow[end]?.matches(".md-page-break")) flow[end].remove();
    const lead = setup.cover ? [coverOf(name, date)] : [];
    const contents = setup.contents && headings.length ? contentsList(headings) : null;
    if (contents) lead.push(contents);
    const across = columnsOf(setup, columns);
    if (across > 1) inColumns(flow, across, lead, onFirst && !setup.cover && !contents);
    flow.prepend(...lead);
    for (const head of flow.querySelectorAll("h1, h2, h3, h4, h5, h6")) head.nextElementSibling?.classList.add("print-after"); // what follows a heading starts at it (print-lazy.css)
    return { flow, name, onFirst, contents };
  }

  // --- the pages --------------------------------------------------------------------------------------------------------------

  //: The words of one slot of the header or the footer.
  function slotWords(kind, n, job) {
    const { setup } = job;
    if (kind === "page") return FORMATS[setup.numberFormat].text(n, job.count);
    if (kind === "title") return n === 1 && job.onFirst ? "" : job.name;
    return kind === "date" ? job.date : kind === "words" ? setup.words : "";
  }

  //: The three slots as they stand on page `n`. Mirrored, a number in the middle moves to the outer side and the row turns over on
  //: a left-hand page, where a bound copy shows it.
  function slotsFor(row, n, mirror) {
    if (!mirror) return row;
    const out = row[1] === "page" && row[2] === "none" ? [row[0], "none", "page"] : row;
    return n % 2 ? out : [...out].reverse();
  }

  function margin(job, n, where) {
    const line = el("div", `print-${where}`);
    const { setup } = job;
    const bare = !setup.numbers || (n === 1 && (setup.firstPage || setup.cover));
    for (const kind of slotsFor(setup[where], n, setup.mirror)) line.append(el("span", "", bare ? "" : slotWords(kind, n, job)));
    return line;
  }

  //: The first block stands where it was measured, whatever turned the page before it or holds it off its neighbour: written on the
  //: block, since any rule for a kind of block outranks one for its place, and 11 px of margin counted twice moved a table's rows.
  function leads(node, depth = 1) {
    node.style.breakBefore = "auto";
    for (let at = node, left = depth; at && left; at = at.firstElementChild, left -= 1) at.style.marginBlockStart = "0";
  }

  //: How many first children deep a block's top edge is shared: their margins run out through it, so they go with its own.
  function sharedTop(node, top) {
    let depth = 1;
    for (let at = node; at.firstElementChild && Math.abs(at.firstElementChild.getBoundingClientRect().top - top) < 0.5; at = at.firstElementChild) depth += 1;
    return depth;
  }

  //: A sheet's own size and margins, read by print-lazy.css.
  function measure(node, { width, height, top, bottom }, left, right) {
    const sides = { "--print-w": width, "--print-h": height, "--print-t": top, "--print-b": bottom, "--print-l": left, "--print-r": right };
    for (const [name, mm] of Object.entries(sides)) node.style.setProperty(name, `${mm}mm`);
  }

  //: One sheet: the paper, its header and footer, and the window on column `k` of the flow (counted from 0).
  function page(job, k) {
    const { box, setup, stride } = job;
    const n = k + 1;
    const sheet = el("div", "print-page");
    if (setup.mono) sheet.classList.add("print-mono");
    sheet.dataset.page = String(n);
    const [left, right] = setup.mirror && n % 2 === 0 ? [box.right, box.left] : [box.left, box.right];
    measure(sheet, box, left, right);
    const pane = el("div", "print-window");
    const flow = job.flow.cloneNode(false);
    const mine = job.blocks.filter((block) => block.from <= k && block.to >= k);
    if (mine.length) {
      const base = mine[0].from;
      if (mine[0].top > 0.01) {
        const room = el("div", "print-room");
        room.style.height = `${mine[0].top}px`;
        flow.append(room);
      }
      mine.forEach((block, at) => {
        const copy = block.node.cloneNode(true);
        if (!at) leads(copy, block.shared);
        ownIds(copy, `-sheet-${n}`);
        flow.append(copy);
      });
      flow.style.marginInlineStart = `${-(k - base) * stride}px`;
    }
    pane.append(flow);
    sheet.append(margin(job, n, "head"), pane, margin(job, n, "foot"));
    return sheet;
  }

  //: A drawing names its own arrowheads and shades by id, and a name leads to the first drawing in the page that has it: on paper that
  //: one is the app's, which is not shown, so the arrows lost their heads. Each sheet's copy names its own.
  function ownIds(copy, mark) {
    for (const svg of copy.matches("svg") ? [copy] : copy.querySelectorAll("svg")) {
      const ids = new Set([...svg.querySelectorAll("[id]")].map((node) => node.id));
      if (!ids.size) continue;
      for (const node of [svg, ...svg.querySelectorAll("*")]) {
        if (ids.has(node.id)) node.id += mark;
        for (const { name, value } of [...node.attributes]) {
          const said = /^url\(["']?#(.+?)["']?\)$/.exec(value) || (/href$/.test(name) && /^#(.+)$/.exec(value));
          if (said && ids.has(said[1])) node.setAttribute(name, value.replace(said[1], said[1] + mark));
        }
      }
    }
  }

  //: Where each block of the laid-out flow stands: its first and last column and how far down the first it starts.
  function blocksOf(flow, stride) {
    const at = flow.getBoundingClientRect();
    const blocks = [];
    for (const node of flow.children) {
      const rects = [...node.getClientRects()];
      if (!rects.length) continue;
      const column = (rect) => Math.max(0, Math.floor((rect.left - at.left + 1) / stride));
      blocks.push({ node, from: column(rects[0]), to: column(rects[rects.length - 1]), top: rects[0].top - at.top, shared: sharedTop(node, rects[0].top) });
    }
    return blocks;
  }

  //: Words stay whole in a table for as long as it fits; one that is wider than the page breaks them instead of running off it.
  function fitTables(flow) {
    for (const table of flow.querySelectorAll("table")) {
      const room = table.parentElement.getClientRects()[0]?.width;
      if (room && table.getClientRects()[0]?.width > room + 1) table.classList.add("print-tight");
    }
  }

  //: **Kept whole while it is small.** A table, a listing or a quotation of over half a page may be cut (between rows or lines);
  //: moved whole to the next page it left a hole the size of itself.
  function allowLong(flow, height) {
    for (const node of flow.querySelectorAll("pre, .code-block, table, .md-table-block, blockquote, .callout, .md-base, .print-contents")) {
      const tall = [...node.getClientRects()].reduce((sum, rect) => sum + rect.height, 0);
      if (tall > height / 2) node.classList.add("print-long");
    }
  }

  //: **A long table says its head again at the top of every page it reaches.** Written into the text, page after page, because a
  //: browser repeats a head only when it prints: the preview would show one row more on a page than the paper holds. (The style sheet
  //: turns the browser's own repeat off.) A table with cells over several rows is left as it is.
  function repeatHeads(flow) {
    for (const table of flow.querySelectorAll("table")) {
      if (table.getClientRects().length < 2 || !table.tHead || table.querySelector("[rowspan]")) continue;
      const rows = [...table.tBodies].flatMap((body) => [...body.rows]);
      let last = table.tHead.getBoundingClientRect().left;
      for (const row of rows) {
        const { left } = row.getBoundingClientRect();
        if (left - last > 1) {
          const again = el("tbody", "print-head-again");
          for (const line of table.tHead.rows) again.append(line.cloneNode(true));
          const rest = el("tbody");
          for (let next = row; next;) {
            const after = next.nextElementSibling;
            rest.append(next);
            next = after;
          }
          const body = table.tBodies[table.tBodies.length - 1];
          body.after(again, rest);
        }
        last = row.getBoundingClientRect().left;
      }
    }
  }

  //: **The light theme's values, whatever the app is wearing**: every custom property the app's plain `:root` rules declare, put on the
  //: paper again (a value that names another resolves there), with `rem` as the 16px it means, since a larger app is no larger paper.
  //: Read from the stylesheets once, so no colour is written down twice.
  function paperTokens() {
    if (paperTokens.css) return paperTokens.css;
    const found = new Map();
    const layered = [];
    const plain = [];
    for (const sheet of document.styleSheets) {
      let rules = [];
      try { rules = sheet.cssRules; } catch { /* another origin's sheet is no theme of ours */ }
      for (const rule of rules) (rule instanceof CSSLayerBlockRule ? layered.push(...rule.cssRules) : plain.push(rule));
    }
    //: A rule outside every layer wins over one inside, wherever it stands.
    for (const rule of [...layered, ...plain]) {
      if (rule.selectorText !== ":root") continue;
      for (const name of rule.style) if (name.startsWith("--")) found.set(name, rule.style.getPropertyValue(name));
    }
    const body = [...found].map(([name, value]) => `${name}: ${value.replace(/([\d.]+)rem\b/g, (_, n) => `${n * 16}px`)};`).join(" ");
    paperTokens.found = found;
    return (paperTokens.css = `:where(.print-desk, .print-page) { ${body} } `);
  }

  //: One of those values resolved (a name that stands for another one followed), for what draws its own colours: a diagram.
  function token(name) {
    paperTokens();
    let value = paperTokens.found.get(name) || "";
    for (let hops = 0; hops < 6 && value.includes("var("); hops += 1) value = value.replace(/var\((--[\w-]+)(?:,[^()]*)?\)/g, (_, other) => paperTokens.found.get(other) || "");
    return value.trim();
  }

  let paperSheet = null;
  //: What a class cannot carry: the page's size for the printer, and the chosen style's rules. A constructed sheet, since the CSP
  //: refuses a `<style>` element.
  function paperRules(job) {
    if (!paperSheet) {
      paperSheet = new CSSStyleSheet();
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, paperSheet];
    }
    paperSheet.replaceSync(paperTokens() + pageCss(job.setup, job.box, document.body.classList.contains("printing-pages")));
  }
  function pageCss(setup, box, printing) {
    const rule = printing ? `@page { size: ${box.width}mm ${box.height}mm; margin: 0; } ` : "";
    return `${rule}${styleCss(setup.style, ".print-flow")}`;
  }

  //: **Black and white**: every colour the laid-out text shows, as the grey of the same lightness, written on the element that has it.
  function greys(flow) {
    const probe = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d", { willReadFrequently: true });
    const known = new Map();
    const grey = (css) => {
      if (known.has(css)) return known.get(css);
      probe.clearRect(0, 0, 1, 1);
      probe.fillStyle = css;
      probe.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = probe.getImageData(0, 0, 1, 1).data;
      const light = Math.round(0.2126 * r + 0.7152 * g + 0.0722 * b);
      const out = !a || (r === g && g === b) ? "" : `rgb(${light} ${light} ${light} / ${(a / 255).toFixed(3)})`;
      known.set(css, out);
      return out;
    };
    const wanted = [];
    for (const node of flow.querySelectorAll("*")) {
      const now = getComputedStyle(node);
      for (const name of ["color", "backgroundColor", "borderTopColor", "borderRightColor", "borderBottomColor", "borderLeftColor", "textDecorationColor", "fill", "stroke"]) {
        const to = grey(now[name]);
        if (to) wanted.push([node, name, to]);
      }
    }
    for (const [node, name, to] of wanted) node.style[name] = to;
  }

  //: The whole job: the text made ready, laid out once and cut into pages. `job.page(k)` makes sheet `k`; nothing else is drawn
  //: until it is asked for, so a long document's preview costs one sheet at a time.
  function build(live, setup, { title = "", date = new Date(), columns = 1 } = {}) {
    const box = sheetOf(setup);
    const job = { setup, box, date: date.toLocaleDateString([], { dateStyle: "long" }), count: 0 };
    Object.assign(job, compose(live, setup, { title, date: job.date, columns }));
    const { flow } = job;
    Object.assign(flow.dataset, { font: setup.font, images: setup.images });
    flow.style.setProperty("--print-size", `${setup.textSize}pt`);
    if (setup.spacing !== "style") flow.style.lineHeight = setup.spacing;
    paperRules(job);
    const desk = el("div", setup.mono ? "print-desk print-mono" : "print-desk");
    measure(desk, box, box.left, box.right);
    if (flow.firstElementChild) leads(flow.firstElementChild);
    desk.append(flow);
    document.body.append(desk);
    if (setup.mono) greys(flow);
    fitTables(flow);
    allowLong(flow, flow.getBoundingClientRect().height);
    repeatHeads(flow);
    job.stride = flow.getBoundingClientRect().width + (GAP * 96) / 25.4;
    job.blocks = blocksOf(flow, job.stride);
    job.count = Math.max(1, ...job.blocks.map((block) => block.to + 1));
    if (job.contents) fillContents(job);
    desk.remove();
    job.page = (k) => page(job, k);
    return job;
  }

  //: The contents page's numbers, read from where each heading was laid (the number column has a set width, so filling it moves nothing).
  function fillContents(job) {
    const left = job.flow.getBoundingClientRect().left;
    for (const row of job.contents.querySelectorAll(".print-contents-row")) {
      const heading = job.flow.querySelector(`#${CSS.escape(row.getAttribute("href").slice(1))}`);
      const at = heading?.getClientRects()[0];
      const format = job.setup.numberFormat === "of" ? "1" : job.setup.numberFormat;
      if (at) row.lastElementChild.textContent = FORMATS[format].text(Math.floor((at.left - left + 1) / job.stride) + 1, job.count);
    }
  }

  //: "2-4, 7" as page indexes from 0, in order and inside the document; an empty or unreadable range is every page.
  function pagesIn(range, count) {
    const wanted = new Set();
    for (const part of String(range || "").split(/[,;\s]+(?![-\d]*$)|[,;]/)) {
      const [, from, dash, to] = /^\s*(\d*)\s*(-|–)?\s*(\d*)\s*$/.exec(part) || [];
      if (!from && !to) continue;
      const first = Number(from) || 1;
      const last = dash ? Number(to) || count : first;
      for (let n = Math.max(1, first); n <= Math.min(count, last); n += 1) wanted.add(n - 1);
    }
    return wanted.size ? [...wanted].sort((a, b) => a - b) : Array.from({ length: count }, (_, k) => k);
  }

  // --- the printer ------------------------------------------------------------------------------------------------------------

  let sheets = null;
  function mount(job, range = "") {
    unmount();
    sheets = el("div", "print-paper");
    sheets.append(...pagesIn(range, job.count).map((k) => job.page(k)));
    document.body.append(sheets);
    document.body.classList.add("printing-pages");
    paperRules(job);
    return sheets;
  }
  function unmount() {
    sheets?.remove();
    sheets = null;
    document.body.classList.remove("printing-pages");
    paperSheet?.replaceSync("");
  }

  //: The job on paper: the sheets go in the page, the browser's own print (or `send`, the desktop window's) is called, and they
  //: come out again when it has finished.
  async function print(job, { range = "", send } = {}) {
    const on = mount(job, range);
    await Promise.all([...on.querySelectorAll("img")].map((img) => img.decode().catch(() => {})));
    await new Promise((done) => setTimeout(done, 50));
    if (!send) {
      window.addEventListener("afterprint", unmount, { once: true });
      return window.print();
    }
    try {
      return await send();
    } finally {
      unmount();
    }
  }

  window.printPages = { token, columnsOf, PAPER, MARGINS, FORMATS, CHOICES, SLOTS, clean, read, save, sets, sheetOf, styleCss, pageCss, build, pagesIn, mount, unmount, print };
})();
