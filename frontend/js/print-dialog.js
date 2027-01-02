// print-dialog.js: the one print and export dialog (the owner, 2026-12-22: "a preview??", "more options"). Its options stand
// beside the real pages: the sheets print-pages.js makes for the printer, one at a time, so the preview cannot say one thing and
// the paper another. A document, a note, a chat answer and the manual all open it (`printDialog(source)`).
//
// A source is `{ heading, live(setup), facts(), relive, picked, formats, format, only, without, start }`: `live` answers the text drawn for paper, asked for again
// only when a choice in `relive` changes what the text says; `picked` is true when something was selected as the dialog opened;
// `without` names the options this text has no use for. Loaded on the first press (`lazyScript`). One closure, one export.
(() => {
  const el = (tag, className = "", text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
  const ZOOMS = [0.5, 0.75, 1, 1.5, 2];
  //: The tray's room over the sheet's size, whichever way is tighter: the tray is a size container, so no script measures it.
  const FIT = "min(tan(atan2(100cqw, var(--print-w))), tan(atan2(100cqh, var(--print-h))))";

  //: What each format can carry. A file with no pages (HTML, Markdown, plain text) has no page rows and no preview; Word keeps the
  //: page and the style and breaks its own pages, so a preview of ours would not be its pages.
  const ALL = null;
  const KINDS = {
    pdf: { carries: ALL, words: "Print or PDF" },
    docx: { carries: ["size", "own-size", "orientation", "margin", "own-margins", "style"], words: "Word", says: "A .docx for Word, Pages or LibreOffice." },
    html: { carries: ["style"], words: "HTML", says: "One web page, pictures included, that opens in any browser." },
    md: { carries: [], words: "Markdown", says: "The document as you typed it, markdown and all." },
    txt: { carries: [], words: "Plain text", says: "The words alone, with no markdown." },
  };
  const SIZES = { own: "Own size" };
  const SLOT_WORDS = { none: "Nothing", title: "Title", date: "Date", page: "Page number", words: "Own words" };

  // --- one row of the form ----------------------------------------------------------------------------------------------------

  //: A row's control reads and writes the dialog's one setup; `when` says whether the row has anything to act on now.
  function row(d, key, label, control, when) {
    const node = el("div", "doc-print-row");
    const name = el(control.matches("select, input") ? "label" : "span", "doc-print-label", label);
    if (name.tagName === "LABEL") name.htmlFor = control.id ||= `doc-print-${key}`;
    node.append(name, control);
    d.rows.push({ node, key, when });
    return node;
  }

  function seg(d, key, label, options, get, set, when) {
    const group = el("div", "seg");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", label);
    const paint = () => {
      for (const b of group.children) {
        const on = b.dataset.value === get();
        b.setAttribute("aria-pressed", String(on));
        b.classList.toggle("active", on);
      }
    };
    for (const [value, words] of options) {
      const b = el("button", "", words);
      b.type = "button";
      b.dataset.value = value;
      b.addEventListener("click", () => {
        set(value);
        paint();
        changed(d, key);
      });
      group.append(b);
    }
    d.paints.push(paint);
    return row(d, key, label, group, when);
  }
  const choice = (d, key, label, options, when) => seg(d, key, label, options, () => d.setup[key], (value) => { d.setup[key] = value; }, when);

  function select(d, key, label, options, get, set) {
    const box = el("select");
    box.setAttribute("aria-label", label);
    for (const [value, words] of options) box.add(new Option(words, value));
    d.paints.push(() => { box.value = get(); });
    box.addEventListener("change", () => {
      set(box.value);
      changed(d, key);
    });
    return box;
  }
  const pick = (d, key, label, options, when) => row(d, key, label, select(d, key, label, options, () => d.setup[key], (value) => { d.setup[key] = value; }), when);

  function check(d, key, words, hint, when) {
    const label = el("label", "setting-check");
    const box = Object.assign(el("input"), { type: "checkbox", id: `doc-print-${key}` });
    d.paints.push(() => { box.checked = d.setup[key]; });
    box.addEventListener("change", () => {
      d.setup[key] = box.checked;
      changed(d, key);
    });
    const text = el("span", "", words);
    if (hint) text.append(el("br"), el("small", "muted", hint));
    label.append(box, text);
    d.rows.push({ node: label, key, when });
    return label;
  }

  //: A typed number (the app's value field): it counts when it is entered or left, never while it is typed.
  function number(d, key, label, { unit, min, max, presets }, get, set) {
    const host = el("span", "doc-print-number");
    const field = valueField(host, {
      value: get(), min, max, presets, label,
      format: (v) => `${Math.round(v * 10) / 10} ${unit}`,
      onCommit: (v) => {
        set(v);
        changed(d, key);
      },
    });
    d.paints.push(() => field.set(get()));
    return host;
  }

  const several = (...nodes) => {
    const box = el("div", "doc-print-several");
    box.append(...nodes);
    return box;
  };
  const named = (words, control) => {
    const box = el("span", "doc-print-named");
    box.append(el("small", "muted", words), control);
    return box;
  };

  // --- the options, most used first -------------------------------------------------------------------------------------------

  function pagesRow(d) {
    const range = Object.assign(el("input"), { type: "text", id: "doc-print-range", placeholder: "1-3, 7", autocomplete: "off" });
    range.setAttribute("aria-label", "Which pages");
    range.addEventListener("change", () => {
      d.range = range.value.trim();
      showPage(d);
    });
    const node = seg(d, "pages", "Pages", [["all", "All"], ["range", "Some"], ...(d.source.picked ? [["picked", "Selection"]] : [])],
      () => d.pages, (value) => {
        d.pages = value;
        if (value === "range") setTimeout(() => range.focus());
      });
    d.rows.push({ node: range, key: "pages", when: () => d.pages === "range" });
    node.lastElementChild.after(range);
    node.classList.add("doc-print-pages");
    return node;
  }

  function usual(d) {
    const s = d.setup;
    const side = (at, words) => named(words, number(d, "margin", `${words} margin`, { unit: "mm", min: 0, max: 150 }, () => s.margins[at], (v) => { s.margins[at] = v; }));
    const edge = (key, words) => named(words, number(d, "size", words, { unit: "mm", min: 60, max: 1200 }, () => s[key], (v) => { s[key] = v; }));
    return [
      ...deskRows(d),
      pagesRow(d),
      pick(d, "size", "Paper", printPages.CHOICES.size.map((size) => [size, SIZES[size] || size])),
      row(d, "own-size", "Size", several(edge("width", "Width"), edge("height", "Height")), () => s.size === "own"),
      choice(d, "orientation", "Orientation", [["portrait", "Portrait"], ["landscape", "Landscape"]]),
      choice(d, "margin", "Margins", [["narrow", "Narrow"], ["normal", "Normal"], ["wide", "Wide"], ["own", "Own"]]),
      row(d, "own-margins", "From the edge", several(side(0, "Top"), side(2, "Bottom"), side(3, "Left"), side(1, "Right")), () => s.margin === "own"),
      choice(d, "style", "Style", [["plain", "Plain"], ["report", "Report"], ["academic", "Academic"]]),
      row(d, "textSize", "Text size", number(d, "textSize", "Text size", { unit: "pt", min: 6, max: 24, presets: [9, 10, 11, 12, 14, 16] }, () => s.textSize, (v) => { s.textSize = v; })),
      check(d, "numbers", "Header and footer", "The title at the head and the page number at the foot, unless you choose others."),
      setsRow(d),
    ];
  }

  function slots(d, where, words) {
    const boxes = ["Left", "Middle", "Right"].map((place, at) => select(d, where, `${words}, ${place.toLowerCase()}`, printPages.SLOTS.map((slot) => [slot, SLOT_WORDS[slot]]),
      () => d.setup[where][at], (value) => { d.setup[where][at] = value; }));
    return row(d, where, words, several(...boxes.map((box, at) => named(["Left", "Middle", "Right"][at], box))), () => d.setup.numbers);
  }

  function more(d) {
    const s = d.setup;
    const uses = (slot) => s.numbers && [...s.head, ...s.foot].includes(slot);
    const own = Object.assign(el("input"), { type: "text", id: "doc-print-words", maxLength: 120, autocomplete: "off" });
    d.paints.push(() => { own.value = d.setup.words; });
    own.addEventListener("change", () => {
      d.setup.words = own.value;
      changed(d, "words");
    });
    return [
      pick(d, "font", "Font", [["style", "The style's own"], ["sans", "Sans serif"], ["serif", "Serif"], ["mono", "Monospaced"]]),
      pick(d, "spacing", "Line spacing", [["style", "The style's own"], ["1.15", "1.15"], ["1.5", "1.5"], ["2", "Double"]]),
      choice(d, "columns", "Columns", [["doc", "As written"], ["1", "1"], ["2", "2"], ["3", "3"]]),
      slots(d, "head", "Header"),
      slots(d, "foot", "Footer"),
      row(d, "words", "Own words", own, () => uses("words")),
      pick(d, "numberFormat", "Number format", ["1", "i", "a", "of"].map((key) => [key, printPages.FORMATS[key].label]), () => uses("page")),
      check(d, "firstPage", "Different first page", "No header or footer on page one.", () => s.numbers && !s.cover),
      check(d, "mirror", "Mirror odd and even pages", "Inner and outer margins, and the number on the outer side."),
      check(d, "showTitle", "Title above the text", "", () => !s.cover),
      check(d, "cover", "Cover page", "The title and the date on a page of their own."),
      check(d, "contents", "Contents page", "The headings and the page each is on."),
      check(d, "h1Page", "New page for each main heading"),
      check(d, "numberHeadings", "Number the headings"),
      check(d, "links", "Web addresses after links"),
      check(d, "comments", "Comments", "As footnotes."),
      check(d, "suggestions", "Suggested changes"),
      choice(d, "images", "Pictures", [["full", "Full size"], ["small", "Smaller"], ["off", "None"]]),
      pick(d, "tasks", "Finished tasks", [["as", "With a line through"], ["plain", "Without the line"], ["open", "Leave them out"]]),
      check(d, "mono", "Black and white"),
      resetRow(d),
    ];
  }

  function moreFold(d) {
    const head = el("button", "ghost disclosure-row");
    head.type = "button";
    head.id = "doc-print-more";
    setLabel(head, "ph:caret-right More options");
    const body = el("div", "doc-print-form hidden");
    body.id = "doc-print-more-body";
    body.append(...more(d));
    head.setAttribute("aria-controls", body.id);
    head.setAttribute("aria-expanded", "false");
    head.addEventListener("click", () => head.setAttribute("aria-expanded", String(!body.classList.toggle("hidden"))));
    d.rows.push({ node: head, key: "more" });
    return [head, body];
  }

  // --- the desktop window's own printing ---------------------------------------------------------------------------------------

  //: In the desktop window the app saves the PDF and sends to a printer itself, so Windows' print window (which no page can dress)
  //: stays away. Its printers are asked for once the dialog is up; until they answer, and in every browser, Print is the browser's.
  const WINDOWS = "";
  function deskRows(d) {
    d.to = { printer: WINDOWS, copies: 1, sides: "one" };
    const there = () => Boolean(d.desk);
    const sent = () => there() && d.to.printer !== WINDOWS;
    const box = select(d, "printer", "Printer", [], () => d.to.printer, (value) => { d.to.printer = value; });
    desktopShell().then((shell) => shell && apiJson("/desktop/print", { silent: true })).then((state) => {
      if (!state?.available || d.closed) return;
      d.desk = true;
      for (const name of state.printers) box.add(new Option(name, name));
      box.add(new Option("Choose in the Windows print window", WINDOWS));
      box.value = d.to.printer = state.default;
      showRows(d);
    }).catch(() => {});
    return [
      row(d, "printer", "Printer", box, there),
      row(d, "printer", "Copies", number(d, "printer", "Copies", { unit: "", min: 1, max: 99, presets: [1, 2, 3, 5, 10] }, () => d.to.copies, (v) => { d.to.copies = Math.round(v); }), sent),
      seg(d, "printer", "Both sides", [["one", "No"], ["long", "Long edge"], ["short", "Short edge"]], () => d.to.sides, (value) => { d.to.sides = value; }, sent),
    ];
  }

  //: The page as it stands to the window: a PDF in the exports folder, or the printer chosen. A refusal says why and leaves
  //: Windows' own window one press away; nothing is printed twice or by itself.
  function toWindow(d, setup, range, asPdf) {
    const { width, height } = printPages.sheetOf(setup);
    const { title } = d.source.facts();
    const body = asPdf ? { width, height, filename: `${title || "Untitled"}.pdf` } : { width, height, printer: d.to.printer, copies: d.to.copies, sides: d.to.sides, colour: !setup.mono };
    const send = () => apiJson(asPdf ? "/desktop/print/pdf" : "/desktop/print", { method: "POST", body: JSON.stringify(body) });
    return printPages.print(d.job, { range, send }).then(async (answer) => {
      if (!asPdf) return void toast(`Sent to ${answer.sent}.`);
      if (await ensureModule("skills")) saveFile.tell(answer);
    }).catch((error) => {
      toast(error.message || voiceLine("failed", asPdf ? "save the PDF" : "print"), true, { action: ["Use the Windows print window", () => printPages.print(d.job, { range })] });
    });
  }

  // --- named sets and Reset ---------------------------------------------------------------------------------------------------

  //: Every choice at once: a saved set or the usual ones, put on the controls and drawn.
  function wear(d, setup) {
    Object.assign(d.setup, printPages.clean(setup));
    for (const paint of d.paints) paint();
    changed(d, "all");
  }

  function setsRow(d) {
    const box = el("select");
    box.setAttribute("aria-label", "Apply a saved set of choices");
    const fill = (picked = "") => {
      const names = Object.keys(printPages.sets.all());
      box.replaceChildren(new Option(names.length ? "Choose one to apply" : "None saved yet", ""), ...names.map((name) => new Option(name, name)));
      box.value = picked;
      forget.disabled = !box.value;
    };
    const keep = smallButton("ph:floppy-disk", "Save these choices as a set", async () => {
      const name = String((await promptDialog("What should this set be called?", "", { confirmLabel: "Save the set" })) ?? "").trim().slice(0, 40);
      if (!name) return;
      const saved = printPages.sets.all(), most = 20;
      if (!(name in saved) && Object.keys(saved).length >= most) return void toast(`There is room for ${most} saved sets. Forget one first.`, "info");
      if (!printPages.sets.keep(name, d.setup)) return void toast("This browser would not keep the set.", "info");
      fill(name);
      toast(voiceLine("done", `Saved the set “${name}”`));
    });
    const forget = smallButton("ph:trash", "Forget the chosen set", () => {
      printPages.sets.forget(box.value);
      fill();
    });
    for (const [button, words] of [[keep, "Save these choices as a set"], [forget, "Forget the chosen set"]]) {
      button.classList.add("icon-only");
      button.setAttribute("aria-label", words);
    }
    box.addEventListener("change", () => {
      forget.disabled = !box.value;
      const chosen = printPages.sets.all()[box.value];
      if (chosen) wear(d, chosen);
    });
    fill();
    const both = several(box, keep, forget);
    both.classList.add("doc-print-sets");
    return row(d, "sets", "Saved sets", both);
  }

  //: The options by the words the question asks them in.
  const RESET_GROUPS = [
    ["Paper size", ["size", "width", "height"]],
    ["Orientation", ["orientation"]],
    ["Margins", ["margin", "margins"]],
    ["Style and text", ["style", "textSize", "font", "spacing"]],
    ["Columns", ["columns"]],
    ["Header and footer", ["numbers", "head", "foot", "words", "numberFormat", "firstPage", "mirror"]],
    ["Title, cover and contents", ["showTitle", "cover", "contents"]],
    ["Headings", ["h1Page", "numberHeadings"]],
    ["Links, comments and changes", ["links", "comments", "suggestions"]],
    ["Pictures and tasks", ["images", "tasks"]],
    ["Black and white", ["mono"]],
  ];

  async function resetChoices(d) {
    const first = printPages.clean(d.source.start || {});
    const changed = (key) => !d.source.without?.includes(key) && JSON.stringify(d.setup[key]) !== JSON.stringify(first[key]);
    const items = RESET_GROUPS.filter(([, keys]) => keys.some(changed)).map(([label]) => ({ key: label, label }));
    const picked = await askReset("Reset the print options", items, { same: "Every option is already as it started." });
    if (!picked) return;
    const keys = RESET_GROUPS.filter(([label]) => picked.includes(label)).flatMap(([, own]) => own);
    const take = (from) => Object.fromEntries(keys.map((key) => [key, from[key]]));
    const was = take(d.setup);
    wear(d, { ...d.setup, ...take(first) });
    toast("Print options reset.", false, { action: ["Undo", () => wear(d, { ...d.setup, ...was })] });
  }

  function resetRow(d) {
    const reset = smallButton("ph:arrow-counter-clockwise Reset", "Put the options back to how they started", () => resetChoices(d));
    reset.id = "doc-print-reset";
    reset.classList.add("doc-print-reset");
    d.rows.push({ node: reset, key: "sets" });
    return reset;
  }

  // --- the preview ------------------------------------------------------------------------------------------------------------

  function previewPane(d) {
    const pane = el("div", "doc-print-preview");
    d.tray = el("div", "doc-print-tray");
    d.tray.tabIndex = 0;
    d.tray.setAttribute("role", "group");
    d.tray.setAttribute("aria-label", "Preview of the page");
    const bar = el("div", "doc-print-nav");
    const step = (icon, words, by) => {
      const b = smallButton(icon, words, () => showPage(d, d.at + by));
      b.classList.add("icon-only");
      b.setAttribute("aria-label", words);
      return b;
    };
    d.before = step("ph:caret-left", "Previous page", -1);
    d.after = step("ph:caret-right", "Next page", 1);
    const at = el("span", "doc-print-at");
    d.pageField = valueField(at, { value: 1, min: 1, max: () => d.shown.length || 1, label: "Page", onCommit: (n) => showPage(d, n - 1) });
    d.of = el("span", "muted text-sm");
    d.of.setAttribute("role", "status");
    const zoom = el("span", "doc-print-zoom");
    const setZoom = (value) => {
      d.zoom = value || FIT;
      d.tray.firstElementChild?.style.setProperty("--print-scale", d.zoom);
    };
    const field = valueField(zoom, {
      value: 0, min: 0.25, max: 3, label: "Zoom",
      format: (v) => (v ? `${Math.round(v * 100)}%` : "Fit"),
      parse: (text) => (Number.parseFloat(text) > 0 ? Number.parseFloat(text) / 100 : null),
      presets: [{ label: "Fit the page", run: () => { field.set(0); setZoom(0); } }, ...ZOOMS],
      onCommit: setZoom,
    });
    setZoom(0);
    bar.append(d.before, at, d.of, d.after, zoom);
    pane.append(d.tray, bar);
    d.rows.push({ node: pane, key: "preview" });
    return pane;
  }

  function showPage(d, at = d.at) {
    if (!d.job) return;
    d.shown = printPages.pagesIn(d.pages === "range" ? d.range : "", d.job.count);
    d.at = Math.min(d.shown.length - 1, Math.max(0, at));
    const sheet = d.job.page(d.shown[d.at]);
    sheet.setAttribute("inert", "");
    const frame = el("div", "doc-print-frame");
    for (const side of ["w", "h"]) frame.style.setProperty(`--print-${side}`, sheet.style.getPropertyValue(`--print-${side}`));
    frame.style.setProperty("--print-scale", d.zoom);
    frame.append(sheet);
    d.tray.replaceChildren(frame);
    d.pageField.set(d.at + 1);
    d.of.textContent = `of ${d.shown.length}`;
    d.before.disabled = d.at === 0;
    d.after.disabled = d.at === d.shown.length - 1;
  }

  //: The choices this text can use: one it has no use for goes back to its usual value for these pages, and stays as chosen for others.
  function worn(d) {
    const usual = printPages.clean({});
    return printPages.clean({ ...d.setup, ...Object.fromEntries((d.source.without || []).map((key) => [key, usual[key]])) });
  }

  //: What is remembered for the next print: how this one source started (`start`, a month's grid turned on its side) is its own.
  function keptOf(d, setup) {
    const before = printPages.read();
    return { ...setup, ...Object.fromEntries(Object.keys(d.source.start || {}).map((key) => [key, before[key]])) };
  }

  //: The pages made again. The text is drawn afresh only when a choice changed what it says; what comes back late, after a newer
  //: choice, is dropped.
  async function draw(d, relive) {
    const turn = (d.turn = (d.turn || 0) + 1);
    if (relive || !d.live) d.live = d.source.live(d.setup, d.pages === "picked");
    let live;
    try {
      live = await d.live;
    } catch {
      d.live = null;
      if (turn === d.turn) d.tray.replaceChildren(el("p", "muted", "The pages could not be made. Change an option to try again."));
      return;
    }
    if (turn !== d.turn || d.closed) return;
    d.job = printPages.build(live, worn(d), d.source.facts());
    showPage(d);
  }

  //: A choice changed: the rows that hang on it, then the pages.
  function changed(d, key) {
    showRows(d);
    if (key === "format" || key === "printer") return;
    if (d.setup.format === "pdf") d.drawn = draw(d, key === "all" || key === "pages" ? d.wasPicked !== (d.wasPicked = d.pages === "picked") || key === "all" : (d.source.relive || []).includes(key));
  }

  function showRows(d) {
    const { carries, says } = KINDS[d.setup.format];
    const can = (key) => key === "format" || (carries === ALL ? !d.source.without?.includes(key) : carries.includes(key));
    for (const { node, key, when } of d.rows) node.classList.toggle("hidden", !can(key) || (when ? !when() : false));
    if (carries !== ALL) d.moreBody.classList.add("hidden");
    else d.moreBody.classList.toggle("hidden", d.moreHead.getAttribute("aria-expanded") !== "true");
    d.card.classList.toggle("doc-print-wide", carries === ALL);
    d.says.textContent = says || "";
    d.says.classList.toggle("hidden", !says);
    setLabel(d.go, d.setup.format === "pdf" ? "ph:printer Print" : "ph:download-simple Download");
    d.save.classList.toggle("hidden", !d.desk || d.setup.format !== "pdf");
  }

  // --- the dialog -------------------------------------------------------------------------------------------------------------

  function formOf(d) {
    const form = el("div", "doc-print-form");
    d.says = el("p", "muted text-sm doc-print-says");
    const formats = d.source.formats || [];
    if (formats.length > 1) form.append(pick(d, "format", "Format", formats.map((kind) => [kind, KINDS[kind].words])), d.says);
    form.append(...usual(d));
    [d.moreHead, d.moreBody] = moreFold(d);
    form.append(d.moreHead, d.moreBody);
    return form;
  }

  function buttons(d, close) {
    const foot = el("div", "row space-dialog-actions");
    const cancel = Object.assign(el("button", "ghost", "Cancel"), { type: "button" });
    cancel.addEventListener("click", () => close(null));
    d.go = Object.assign(el("button"), { type: "button", id: "doc-print-go" });
    const press = async (how) => {
      if (d.setup.format !== "pdf") return close(d.setup);
      d.go.disabled = d.save.disabled = true;
      await d.drawn;
      d.go.disabled = d.save.disabled = false;
      if (d.job) close(d.setup, how);
    };
    d.go.addEventListener("click", () => press(d.desk && d.to.printer !== WINDOWS ? "printer" : "browser"));
    d.save = Object.assign(el("button", "ghost"), { type: "button", id: "doc-print-save", title: "Save a PDF in the exports folder" });
    setLabel(d.save, "ph:file-pdf Save as PDF");
    d.save.addEventListener("click", () => press("file"));
    foot.append(cancel, d.save, d.go);
    return foot;
  }

  //: Opens the dialog. Printing is done here (nothing prints without the press); any other format is the answer, for the caller to
  //: write, and null is a dialog that was closed or a print that went.
  function printDialog(source) {
    return new Promise((resolve) => {
      const d = { source, setup: { ...printPages.read(), ...source.start, format: source.format || "pdf" }, rows: [], paints: [], pages: source.picked ? "picked" : "all", range: "", at: 0, shown: [] };
      d.wasPicked = d.pages === "picked";
      const overlay = el("div", "modal-overlay confirm-overlay");
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      const heading = source.heading || "Print or export";
      overlay.setAttribute("aria-label", heading);
      d.card = el("div", "card modal-card space-dialog doc-print-card");
      const life = dialogLife(overlay, ({ setup = null, how } = {}) => {
        d.closed = true;
        printPages.unmount();
        if (setup) printPages.save(keptOf(d, setup));
        const prints = setup?.format === "pdf";
        const range = d.pages === "range" ? d.range : "";
        if (prints && how === "browser") printPages.print(d.job, { range });
        else if (prints) toWindow(d, setup, range, how === "file");
        resolve(prints ? null : setup);
      }, {
        //: A name being asked for, or an open list, over this dialog takes the key itself.
        keys: () => [...document.querySelectorAll(".modal-overlay")].pop() !== overlay || Boolean(document.querySelector(".value-field-list:popover-open, .action-menu:not(.hidden)")),
      });
      const close = (setup, how) => life.close({ setup, how });
      const split = el("div", "doc-print-split");
      split.append(formOf(d), previewPane(d));
      const foot = buttons(d, close);
      for (const paint of d.paints) paint();
      showRows(d);
      d.card.append(dialogHead(heading, () => close(null)), split, foot);
      overlay.append(d.card);
      life.open();
      d.go.focus({ preventScroll: true });
      d.tray.append(el("p", "muted", "Making the pages"));
      changed(d, "open");
    });
  }

  window.printDialog = printDialog;
})();
