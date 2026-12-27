// documents-cite.js: a document's citations on the page. Read view and the paper draw each one as its style says it,
// with the list of sources set as that style sets it; cite-engine.js holds the wording and touches no page.
//
// Loaded in the Library bundle after cite-engine.js. What other files call is `docCite`.
(() => {
  const Engine = window.CiteEngine;
  const KEY = "citations"; // the document's property that names its style
  //: Holds a citation's place through the Markdown renderer, as markdown.js's own two characters do for a footnote.
  const OPEN = "\uE004";
  const CLOSE = "\uE005";
  const HOLD = new RegExp(`${OPEN}(\\d+)${CLOSE}`, "g");
  let runs = 0;

  //: `[from, to)` in lines, blanked: every line below keeps its number, which a tick and the split view's scroll go by.
  function blankList(text) {
    const lines = text.split("\n");
    const found = Engine.listAt(lines);
    if (found) lines.fill("", found.head + 1, found.end);
    return lines.join("\n");
  }

  const keptBy = (facts) => (facts?.kept ? ` ${facts.kept}` : "");

  //: `raw` as the renderer should be given it, and `finish`, run on what it drew. `kept` links each source to what the
  //: notebook holds of it: on the page, never on paper.
  function forPage(raw, style, { kept = false } = {}) {
    const planned = Engine.plan(raw, style);
    if (!planned) return { text: raw, finish() {} };
    if (planned.style === "numbers") return { text: Engine.asNotes(raw, planned, kept ? keptBy : undefined), finish() {} };
    const text = Engine.spliced(raw, [
      ...planned.marks.map((mark, index) => [mark.from, mark.to, `${mark.pad}${OPEN}${index}${CLOSE}`]),
      ...planned.lines.map((line) => [line.from, line.to, ""]),
    ]);
    return { text: blankList(text), finish: (container) => finish(container, planned, kept) };
  }

  function finish(container, planned, kept) {
    const run = ++runs;
    const cited = new Set();
    for (const node of held(container)) {
      const parts = document.createDocumentFragment();
      let at = 0;
      for (const found of node.nodeValue.matchAll(HOLD)) {
        parts.append(node.nodeValue.slice(at, found.index), citation(planned.marks[Number(found[1])], run, cited));
        at = found.index + found[0].length;
      }
      parts.append(node.nodeValue.slice(at));
      node.replaceWith(parts);
    }
    placeList(container, planned, list(planned, run, cited, kept));
    container.docCiteJump ||= jump(container);
  }

  function held(container) {
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) if (walker.currentNode.nodeValue.includes(OPEN)) nodes.push(walker.currentNode);
    return nodes;
  }

  //: "(Smith, 2020; Lee, 2019)": each source a link of its own to its line in the list.
  function citation(group, run, cited) {
    const box = document.createElement("span");
    box.className = "doc-cite";
    if (!group.said.length) return box;
    box.append("(");
    group.said.forEach((one, index) => {
      if (index) box.append("; ");
      const link = document.createElement("a");
      link.href = `#cite-${run}-${slug(one.key)}`;
      if (!cited.has(one.key)) link.id = `cited-${run}-${slug(one.key)}`;
      cited.add(one.key);
      appendInline(link, one.text);
      box.append(link);
    });
    box.append(")");
    return box;
  }

  const slug = (key) => key.replace(/[^\w-]/g, "_");

  function list(planned, run, cited, kept) {
    const box = document.createElement("ul");
    box.className = "doc-cite-list";
    for (const one of planned.entries) {
      const item = document.createElement("li");
      item.id = `cite-${run}-${slug(one.key)}`;
      appendInline(item, one.text + (kept && one.kept ? ` ${one.kept}` : ""));
      fullAddresses(item);
      if (kept && cited.has(one.key)) item.append(" ", back(one, run));
      box.append(item);
    }
    return box;
  }

  //: A source gives its address in full: a reader of the paper has nothing to press.
  function fullAddresses(box) {
    for (const link of box.querySelectorAll("a[href^='http']")) if (link.textContent === readableUrl(link.href)) link.textContent = link.getAttribute("href");
  }

  function back(one, run) {
    const link = document.createElement("a");
    link.className = "md-fn-back";
    link.href = `#cited-${run}-${slug(one.key)}`;
    link.textContent = "Back";
    link.setAttribute("aria-label", "Back to where this is cited");
    return link;
  }

  //: Under the writer's own heading when there is one, else at the end under the style's.
  function placeList(container, planned, box) {
    const headings = [...container.querySelectorAll("h1, h2, h3, h4, h5, h6")];
    const own = headings.findLast((heading) => Engine.HEADING.test(`# ${heading.textContent.trim()}`));
    if (own) return own.after(box);
    const heading = document.createElement("h2");
    heading.className = "md-h2";
    heading.textContent = planned.heading;
    container.append(heading, box);
  }

  function jump(container) {
    container.addEventListener("click", (event) => {
      const link = event.target.closest?.("a[href^='#cite']");
      const target = link && container.querySelector(`#${CSS.escape(link.getAttribute("href").slice(1))}`);
      if (!target) return;
      event.preventDefault();
      target.scrollIntoView({ block: "center", behavior: reducedMotionWanted() ? "auto" : "smooth" });
    });
    return true;
  }

  //: The plan of a document as the editor holds it, worked out once per version of its text.
  const planned = new WeakMap();
  function planOf(doc) {
    if (!planned.has(doc)) {
      const plan = Engine.plan(docStr(doc));
      if (plan?.style === "numbers") numberMarks(docStr(doc), plan);
      planned.set(doc, plan);
    }
    return planned.get(doc);
  }

  function numberMarks(text, plan) {
    const numbers = Engine.numbers(text, plan);
    for (const group of plan.marks) {
      group.said = mdFootnoteRun(group.marks.map((mark) => ({ key: mark.key, n: Number(numbers.get(mark.key)), place: mark.locator && Engine.place(mark.locator, "apa") })))
        .map((one) => ({ key: one.key, sep: one.sep, text: one.shown ? String(one.n) : "", page: mdFootnotePlace(one.place) }));
    }
    for (const line of plan.lines) line.number = numbers.get(line.key) || "";
  }

  //: The editor's two pieces: a citation in its sentence, and its source at the foot set as the list sets it. A press on
  //: a press on either opens the source's form; the caret walking into one shows it as written.
  const AROUND = { words: ["(", "; ", ")"], numbers: ["", "", ""], entry: ["", "", ""] };
  function widgets(CM) {
    class DocCiteWidget extends CM.view.WidgetType {
      constructor(said, set, pad = "") {
        super();
        this.pad = pad;
        this.said = said;
        this.set = set;
        this.key = JSON.stringify([said, set, pad]);
      }
      eq(other) {
        return other.key === this.key;
      }
      ignoreEvent() {
        return true;
      }
      toDOM(view) {
        const box = document.createElement("span");
        box.className = `cm-md-cite is-${this.set}`;
        const [open, between, close] = AROUND[this.set];
        box.append(this.pad);
        this.said.forEach((one, index) => {
          box.append(one.sep ?? (index ? between : open));
          const source = document.createElement("span");
          source.className = "cm-md-cite-source";
          source.dataset.docCite = one.key;
          source.title = "Edit this source";
          appendInline(source, one.text);
          fullAddresses(source);
          box.append(source, one.page || "");
        });
        box.append(close);
        box.addEventListener("mousedown", (event) => {
          if (event.button !== 0) return;
          event.preventDefault();
          event.stopPropagation();
          const source = event.target.closest("[data-doc-cite]") || box.querySelector("[data-doc-cite]");
          edit(source.dataset.docCite, this.set === "entry" ? -1 : view.posAtDOM(box));
        });
        box.addEventListener("click", (event) => event.preventDefault());
        return box;
      }
    }
    return { DocCiteWidget };
  }

  //: Drawn over the lines in view: a citation as Read view writes it, and a source line as its entry. A source typed by
  //: hand under numbered notes keeps its own words after its key.
  function live(c, d, visible) {
    const plan = planOf(c.doc);
    if (!plan) return;
    const seen = (from) => from >= visible.from && from < visible.to;
    const draw = (from, to, said, set, pad = "") => {
      if (!c.widgetRevealed(from, to)) c.ranges.push(d.Decoration.replace({ widget: new d.DocCiteWidget(said, set, pad) }).range(from, to));
    };
    for (const group of plan.marks) if (group.said.length && seen(group.from)) draw(group.from, group.to, group.said, ...(plan.style === "numbers" ? ["numbers"] : ["words", group.pad]));
    for (const line of plan.lines) {
      if (!seen(line.from)) continue;
      const text = lineText(plan, line);
      const key = line.from + 2;
      if (text) draw(line.from, line.to, [{ key: line.key, sep: line.number ? `${line.number}. ` : "", text }], "entry");
      else c.ranges.push(d.Decoration.mark({ class: "cm-md-footnote" }).range(key, key + line.key.length));
      if (text || c.rangeRevealed(line.from, line.to)) continue;
      c.hide(line.from, key);
      c.hide(key + line.key.length, key + line.key.length + 2);
    }
  }

  //: A source line as its entry, or "" for one typed by hand under numbered notes.
  function lineText(plan, line) {
    const facts = Engine.parse(line.text);
    if (!facts && plan.style === "numbers") return "";
    const listed = plan.entries.find((one) => one.key === line.key)?.text;
    return listed || Engine.entry(facts || Engine.loose(line.text), plan.style);
  }

  //: The form for a source (documents-cite-form.js), fetched the first time one is opened.
  //: **The bar's Cite button.** From Read it goes back to editing; a box nobody has put the cursor in cites at the
  //: end of the writing, not before its first word.
  function atCursor() {
    if (docView === "rendered") setDocView("live");
    const box = docSurfaceById("doc-content");
    if (box && !box.selectionStart && !box.selectionEnd) {
      const lines = box.value.split("\n");
      const stop = lines.findIndex((line) => /^\[@[^\]\s]+\]:/.test(line) || Engine.HEADING.test(line));
      const at = lines.slice(0, stop < 0 ? lines.length : stop).join("\n").trimEnd().length;
      box.setSelectionRange(at, at);
    }
    applyMarkdown("cite");
  }

  async function form(then) {
    if (!(await lazyScript("/js/documents-cite-form.js"))) return toast("The form could not be loaded.", true, { action: ["Try again", () => form(then)] });
    return then(docCite.source);
  }

  const edit = (key, from = -1) => form((it) => it.edit(key, from));
  const write = (edits) => docInsertProperties.apply(edits);
  const setStyle = (style) => docInsertProperties.write(KEY, style === "numbers" ? "" : style, Engine.styleEdits(docText(), style));

  //: The style in the document's properties, a choice like its columns.
  function propsRow(host, fm, props) {
    docColumnsField.selectRow(host, fm, props, {
      name: KEY, title: "How sources are cited and listed", label: "Citation style", unset: "numbers",
      options: Engine.STYLES.map((one) => [one.id, one.name]), value: (text) => Engine.style(text).id,
      also: (style) => Engine.styleEdits(docText(), style),
    });
  }

  //: The styles to pick from, each shown on the document's own first citation, or on a made-up one before there is any.
  const SAMPLE = '[@a]\n\n[@a]: Lee, Kim; Ito, Ren (2020). "Short naps". In Sleep, 12(3), 44-59.';
  async function choose() {
    const text = docText();
    const now = Engine.styleOf(text).id;
    const from = Engine.plan(text)?.marks.length ? text : SAMPLE;
    const looks = (style) => (style.id === "numbers" ? "A raised number, its source at the foot" : Engine.plan(from, style.id).marks[0].words.replace(/\*/g, ""));
    const picked = await new Promise((resolve) => {
      const shell = pickerDialog({ title: "Citation style", placeholder: "Find a style", searchLabel: "Citation style" });
      const box = pickerListbox(shell, "Citation styles");
      const paint = () => {
        const term = shell.search.value.trim();
        const found = Engine.STYLES.filter((style) => style.name.toLowerCase().includes(term.toLowerCase()));
        box.fill(found.map((style) => ({ icon: style.id === now ? "ph:check" : "ph:quotes", label: style.name, about: looks(style), value: style.id })), term, pickerEmpty("styles", term, "ph:quotes", ""));
      };
      shell.search.addEventListener("input", paint);
      paint();
      shell.open(resolve);
    });
    if (picked && picked !== now) setStyle(picked);
  }

  window.docCite = { KEY, atCursor, choose, edit, forPage, form, fullAddresses, live, planOf, propsRow, setStyle, widgets, write };
})();
