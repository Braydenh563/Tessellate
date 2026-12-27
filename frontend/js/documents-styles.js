// documents-styles.js: the Styles gallery (L-documents-10000 point 9). Eight named styles, each one optional property in the
// document's front matter (`style-heading-1: serif, 20pt, #1f3a5f, bold, center`), drawn by Edit, Read, print, the HTML export
// and Word. Loaded with the documents surface; `docStyles.fromWord` is the way back from a .docx.
(() => {
  // DOC-STYLES-BEGIN (pure; tests/test_doc_styles.py runs this region in node)

  //: The styles, in the gallery's order. `word` is Word's own name, `own` what Word draws with no words of ours (never read
  //: back), `em` the size of the row's sample in the gallery, `drawn` what a page draws with none chosen.
  const STYLES = [
    { id: "title", name: "Title", word: "Title", em: 1.6, own: { size: [28], lines: 1 } },
    { id: "heading-1", name: "Heading 1", word: "Heading 1", em: 1.4, own: { size: [16], color: ["#2e74b5", "#2f5496", "#0f4761"] } },
    { id: "heading-2", name: "Heading 2", word: "Heading 2", em: 1.25, own: { size: [13], color: ["#2e74b5", "#2f5496", "#0f4761"] } },
    { id: "heading-3", name: "Heading 3", word: "Heading 3", em: 1.1, own: { size: [12], color: ["#1f4d78", "#1f3763", "#0f4761"] } },
    { id: "body", name: "Body", word: "Normal", em: 1, own: { size: [11, 12], color: ["#000000"] } },
    { id: "quote", name: "Quote", word: "Quote", em: 1, own: { color: ["#404040"], italic: true }, base: { italic: true, color: "#404040" } },
    { id: "caption", name: "Caption", word: "Caption", em: 0.9, own: { size: [9], lines: 1, color: ["#44546a", "#0e2841"], italic: true }, base: { italic: true, color: "#44546a", size: 9 } },
    { id: "code", name: "Code", word: "Code", em: 0.95, own: { font: "mono", size: [10] }, drawn: { font: "mono" } },
  ];
  const styleKey = (id) => `style-${id}`;
  const styleOfId = (id) => STYLES.find((style) => style.id === id);

  //: The words a value may hold: word -> the part of the look it sets. A size is `<n>pt`, a colour a hex.
  const WORDS = {
    serif: ["font", "serif"], sans: ["font", "sans"], mono: ["font", "mono"], bold: ["weight", "bold"], regular: ["weight", "regular"],
    italic: ["italic", true], left: ["align", "left"], center: ["align", "center"], right: ["align", "right"], justify: ["align", "justify"],
    //: A line under the paragraph, what the report set puts under its headings. Read and kept; the dialog does not offer it.
    rule: ["rule", true],
  };
  const SIZE = /^(\d{1,2}(?:\.\d)?)pt$/;
  const HEX = /^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/;
  const SIZES = [6, 72];
  //: Line spacing in Word's own measure, `1.5 lines`: a multiple of the font's natural line, which a page draws as 1.2 em.
  const LINES = /^(\d(?:\.\d{1,2})?) lines?$/;
  const SPACINGS = [0.8, 4];
  const lineHeight = (lines) => String(+(lines * 1.2).toFixed(2));

  //: A property's words as a look. A word not known is kept in `other`, so changing one part never drops it.
  function read(value) {
    const spec = { other: [] };
    for (const raw of String(value == null ? "" : value).split(",")) {
      const word = raw.trim();
      if (!word) continue;
      const low = word.toLowerCase();
      const size = SIZE.exec(low);
      const lines = LINES.exec(low);
      if (size && +size[1] >= SIZES[0] && +size[1] <= SIZES[1]) spec.size = +size[1];
      else if (lines && +lines[1] >= SPACINGS[0] && +lines[1] <= SPACINGS[1]) spec.lines = +lines[1];
      else if (HEX.test(low)) spec.color = low;
      else if (Object.hasOwn(WORDS, low)) spec[WORDS[low][0]] = WORDS[low][1];
      else spec.other.push(word);
    }
    return spec;
  }

  //: The look back as words, in one order.
  function write(spec) {
    const words = [];
    const word = (part, value) => Object.keys(WORDS).find((w) => WORDS[w][0] === part && WORDS[w][1] === value);
    if (spec.font) words.push(word("font", spec.font));
    if (spec.size) words.push(`${spec.size}pt`);
    if (spec.color) words.push(spec.color);
    for (const part of ["weight", "italic", "align", "rule"]) if (spec[part]) words.push(word(part, spec[part]));
    if (spec.lines) words.push(spec.lines === 1 ? "1 line" : `${spec.lines} lines`);
    return [...words, ...(spec.other || [])].join(", ");
  }

  const isEmpty = (spec) => Object.keys(spec).every((part) => part === "other");

  //: The `style-*` properties of a document's entries: id -> look. A key holding nothing we read is left out.
  function ofEntries(entries) {
    const out = {};
    for (const style of STYLES) {
      const entry = (entries || []).find((e) => e.key === styleKey(style.id));
      const spec = entry && entry.value ? read(entry.value.text) : null;
      if (spec && !isEmpty(spec)) out[style.id] = spec;
    }
    return out;
  }

  //: A document's colour is chosen for white paper: on a dark page the same hue, light enough to read (Word's dark brown was
  //: 2.4 to 1 there). Written after the plain colour, which a browser without `light-dark` keeps; paper and Word have it as is.
  const pageColour = (hex) => `light-dark(${hex}, oklch(from ${hex} max(l, 0.76) min(c, 0.14) h))`;
  const inColour = (hex) => `color: ${hex}; color: ${pageColour(hex)};`;

  //: CSS declarations for a look, as `[property, value]`; `fonts` are the app's serif, sans and mono stacks.
  function declarations(spec, fonts) {
    const out = [];
    if (spec.font) out.push(["font-family", fonts[spec.font]]);
    if (spec.size) out.push(["font-size", `${spec.size}pt`]);
    if (spec.color) out.push(["color", spec.color], ["color", pageColour(spec.color)]);
    if (spec.weight) out.push(["font-weight", spec.weight === "bold" ? "700" : "400"]);
    if (spec.italic) out.push(["font-style", "italic"]);
    if (spec.align) out.push(["text-align", spec.align]);
    if (spec.lines) out.push(["line-height", lineHeight(spec.lines)]);
    if (spec.rule) out.push(["border-bottom", "1px solid #888888"]);
    return out;
  }
  const rule = (selector, spec, fonts) => `${selector} { ${declarations(spec, fonts).map(([p, v]) => `${p}: ${v};`).join(" ")} }`;

  //: The rules of a set of looks over a list of `[id, selector]`, in the order given.
  function sheet(looks, selectors, fonts) {
    return selectors.filter(([id]) => looks[id]).map(([id, selector]) => rule(selector, looks[id], fonts)).join("\n");
  }

  //: The saved HTML's rules. `.doc-title-line` and `.doc-caption` are put on by `apply`.
  const PAGE_SELECTORS = [
    ["body", "main > p, main li, main .doc-cols p"], ["quote", "main blockquote, main blockquote p"], ["code", "main pre, main pre code"],
    ["caption", "main .doc-caption"], ["heading-1", "main .md-h1:not(.doc-title-line)"], ["heading-2", "main .md-h2"], ["heading-3", "main .md-h3"],
    ["title", "main .doc-title-line"],
  ];
  //: The live editor's rules, under the view's own mark so two documents never share one. Body is every line that is no
  //: other style's.
  const LIVE_OTHER = ":not([class*=\"cm-md-h\"], .cm-md-quote, .cm-md-fence, .cm-md-callout, .cm-md-title, .cm-md-caption)";
  const LIVE_SELECTORS = [
    ["body", `.cm-line${LIVE_OTHER}`], ["quote", ".cm-line.cm-md-quote"], ["code", ".cm-line.cm-md-fence"], ["caption", ".cm-line.cm-md-caption"],
    ["heading-1", ".cm-line.cm-md-h1:not(.cm-md-title)"], ["heading-2", ".cm-line.cm-md-h2"], ["heading-3", ".cm-line.cm-md-h3"],
    ["title", ".cm-line.cm-md-title"],
  ];
  function liveSheet(looks, scope, fonts) {
    //: The colour reaches the spans the highlighter draws inside a line.
    const selectors = LIVE_SELECTORS.map(([id, selector]) => [id, `${scope} ${selector}`]);
    const colours = selectors.filter(([id]) => looks[id]?.color).map(([id, selector]) => `${selector} span { ${inColour(looks[id].color)} }`);
    return [sheet(looks, selectors, fonts), ...colours].filter(Boolean).join("\n");
  }

  //: A caption's own line, the design's syntax: `Figure: Words ^fig-words` or `Table: Words ^tab-words`.
  const CAPTION = /^(?:Figure|Table):\s.*\^(?:fig|tab)-[\w-]+\s*$/;

  //: The line(s) at the selection made this style: `{from, to, insert, caret}`, or `{note}` saying why not.
  const isFence = (line) => /^ {0,3}(```|~~~)/.test(line);
  //: A line without its heading or quote marks, or without a caption's label and mark.
  const plainLine = (line) =>
    line.replace(/^ {0,3}(?:#{1,6}[ \t]+|>[ \t]?)+/, "").replace(/^(?:Figure|Table):[ \t]+(.*?)[ \t]*\^(?:fig|tab)-[\w-]+[ \t]*$/, "$1");
  const replaced = (from, to, insert) => ({ from, to, insert, caret: from + insert.length });

  //: The title is the first line of the text, as `# words`: made there, or the line at the caret moved there.
  function titleEdit(text, head, from, line, inCode) {
    const first = text.indexOf("\n", head);
    const opening = text.slice(head, first === -1 ? text.length : first);
    if (/^#[ \t]/.test(opening)) return { note: from === head ? "This line is already the title." : "This document already has a title." };
    const words = plainLine(line).trim();
    if (!words) return { note: "Type the title first, then choose Title." };
    if (inCode) return { note: "A title cannot be inside a code block." };
    const title = `# ${words}`;
    if (from === head) return replaced(from, from + line.length, title);
    const rest = (text.slice(head, from) + text.slice(from + line.length + 1)).replace(/\n{3,}/g, "\n\n").replace(/^\n+/, "");
    return { from: head, to: text.length, insert: `${title}\n\n${rest}`, caret: head + title.length };
  }

  //: The whole block loses its fences: from the opening one above to the closing one below.
  function unfenceEdit(text, from) {
    const rows = text.split("\n");
    let open = text.slice(0, from).split("\n").length - 1;
    while (open > 0 && !(isFence(rows[open]) && rows.slice(0, open).filter(isFence).length % 2 === 0)) open -= 1;
    let close = open + 1;
    while (close < rows.length && !isFence(rows[close])) close += 1;
    const a = rows.slice(0, open).join("\n").length + (open ? 1 : 0);
    const b = rows.slice(0, Math.min(close + 1, rows.length)).join("\n").length;
    return replaced(a, b, rows.slice(open + 1, close).join("\n"));
  }

  function captionEdit(text, from, to, lines) {
    const words = lines.map((line) => plainLine(line).trim()).filter(Boolean).join(" ") || "Caption";
    const slug = words.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "") || "caption";
    const kept = text.slice(0, from) + text.slice(to);
    let mark = `fig-${slug}`;
    for (let n = 2; new RegExp(`\\^${mark}(?![\\w-])`).test(kept); n += 1) mark = `fig-${slug}-${n}`;
    return { from, to, insert: `Figure: ${words} ^${mark}`, caret: from + 8 + words.length };
  }

  function lineEdit(text, start, end, id) {
    const front = /^---[ \t]*\n[\s\S]*?\n---[ \t]*(?:\n|$)\n*/.exec(text);
    const head = front ? front[0].length : 0;
    if (start < head) return { note: "Put the caret in the text, not in the properties." };
    const from = text.lastIndexOf("\n", start - 1) + 1;
    const after = end > start && text[end - 1] === "\n" ? end - 1 : end;
    const stop = text.indexOf("\n", after);
    const to = stop === -1 ? text.length : stop;
    const lines = text.slice(from, to).split("\n");
    //: Inside a fence: an odd number of ``` above the first line.
    const fenced = (text.slice(head, from).match(/^ {0,3}(```|~~~)/gm) || []).length % 2 === 1;
    if (id === "title") return titleEdit(text, head, from, lines[0], fenced || isFence(lines[0]));
    if (id === "code") {
      if (fenced || lines.some(isFence)) return { note: "That is already a code block." };
      const insert = `\`\`\`\n${lines.join("\n")}\n\`\`\``;
      return { from, to, insert, caret: from + insert.length - 4 };
    }
    if (fenced || isFence(lines[0])) return id === "body" ? unfenceEdit(text, from) : { note: "Take it out of the code block first, with Body." };
    if (id === "caption") return captionEdit(text, from, to, lines);
    const level = /^heading-([1-6])$/.exec(id);
    const prefix = level ? `${"#".repeat(+level[1])} ` : id === "quote" ? "> " : "";
    const many = lines.length > 1;
    const insert = lines.map((line) => (many && !line.trim() ? line : prefix + plainLine(line))).join("\n");
    return replaced(from, to, insert);
  }

  //: The sets that ship, saying what the print styles of the same name say in these words.
  const serif = { font: "serif" };
  const BUILT_IN = [
    { name: "Plain", looks: {} },
    { name: "Report", looks: { "heading-1": { rule: true }, "heading-2": { rule: true } } },
    { name: "Academic", looks: { title: serif, "heading-1": serif, "heading-2": serif, "heading-3": serif, body: { font: "serif", align: "justify", lines: 1.4 } } },
  ];
  const builtInValues = (set) => Object.fromEntries(Object.entries(set.looks).map(([id, spec]) => [styleKey(id), write(spec)]));

  //: A Word font by its name. The fonts Word sets when nobody chose one say nothing.
  const WORD_DEFAULT_FONT = /^(calibri|calibri light|aptos|aptos display)$/i;
  const FONT_NAMES = [
    ["mono", /consolas|courier|mono|menlo|monaco|lucida console|cascadia|source code/i],
    ["sans", /sans|arial|helvetica|segoe|verdana|tahoma|trebuchet|gill|century gothic|franklin|inter\b|roboto|open sans/i],
    ["serif", /georgia|times|cambria|garamond|palatino|book antiqua|serif|baskerville|bookman|charter|literata|constantia|sitka/i],
  ];
  const fontOfName = (name) => (WORD_DEFAULT_FONT.test(name) ? undefined : FONT_NAMES.find(([, re]) => re.test(name))?.[0]);

  //: What a `<w:rPr>` and `<w:pPr>` say, as a look.
  function lookOfXml(xml) {
    const spec = {};
    const run = /<w:rPr>([\s\S]*?)<\/w:rPr>/.exec(xml)?.[1] || "";
    const para = /<w:pPr>([\s\S]*?)<\/w:pPr>/.exec(xml)?.[1] || "";
    const attr = (body, tag, name = "w:val") => new RegExp(`<w:${tag}(?=[\\s/>])[^>]*?\\b${name}="([^"]*)"`).exec(body)?.[1];
    const flag = (body, tag) => {
      const found = new RegExp(`<w:${tag}(?=[\\s/>])[^>]*>`).exec(body)?.[0];
      return found === undefined ? undefined : !/w:val="(?:0|false|off|none)"/.test(found);
    };
    const name = attr(run, "rFonts", "w:ascii") ?? attr(run, "rFonts", "w:hAnsi");
    const font = name && fontOfName(name);
    if (font) spec.font = font;
    const half = Number(attr(run, "sz"));
    if (half) spec.size = half / 2;
    const color = attr(run, "color");
    if (color && /^[0-9a-f]{6}$/i.test(color)) spec.color = `#${color.toLowerCase()}`;
    const bold = flag(run, "b");
    if (bold !== undefined) spec.weight = bold ? "bold" : "regular";
    const italic = flag(run, "i");
    if (italic !== undefined) spec.italic = italic;
    const jc = { left: "left", start: "left", center: "center", right: "right", end: "right", both: "justify", distribute: "justify" }[attr(para, "jc")];
    if (jc) spec.align = jc;
    //: 259, 276, 278 and 279 are what Word sets when nobody chose a spacing (1.08 to 1.16 lines).
    const line = /w:lineRule="(?:exact|atLeast)"/.test(para) ? 0 : Number(attr(para, "spacing", "w:line"));
    if (line && ![259, 276, 278, 279].includes(line)) spec.lines = Math.min(SPACINGS[1], Math.max(SPACINGS[0], +(line / 240).toFixed(2)));
    if (/<w:pBdr>[\s\S]*?<w:bottom\b(?![^>]*w:val="(?:none|nil)")/.test(para)) spec.rule = true;
    return spec;
  }

  //: A .docx's `word/styles.xml` as `[key, value]` pairs for the eight styles. A style's `basedOn` chain is followed as far as
  //: Normal, whose own words are Body's; what Word draws with nothing chosen is left out.
  //: The paragraph styles of a `word/styles.xml`, by id.
  function paragraphStylesOfXml(text) {
    const styles = new Map();
    for (const [, head, body] of text.matchAll(/<w:style\b([^>]*)>([\s\S]*?)<\/w:style>/g)) {
      if (/w:type="(?!paragraph")/.test(head)) continue;
      const id = /w:styleId="([^"]*)"/.exec(head)?.[1] || "";
      const name = /<w:name w:val="([^"]*)"/.exec(body)?.[1] || id;
      styles.set(id, { id, name: name.toLowerCase(), basedOn: /<w:basedOn w:val="([^"]*)"/.exec(body)?.[1] || "", look: lookOfXml(body), usual: /w:default="(?:1|true)"/.test(head) });
    }
    return styles;
  }

  //: A look without what Word's own styles say anyway.
  function sayingSomething(spec, own) {
    if (spec.align === "left") delete spec.align;
    if (spec.italic === false) delete spec.italic;
    if (own.size?.includes(spec.size)) delete spec.size;
    if (own.color?.includes(spec.color)) delete spec.color;
    if (own.italic && spec.italic) delete spec.italic;
    if (own.font === spec.font) delete spec.font;
    if (own.lines === spec.lines) delete spec.lines;
    return spec;
  }

  function fromWord(xml) {
    const text = String(xml || "");
    const styles = paragraphStylesOfXml(text);
    const all = [...styles.values()];
    const named = (...names) => all.find((style) => names.includes(style.name)) || all.find((style) => names.includes(style.id.toLowerCase()));
    const normal = named("normal") || all.find((style) => style.usual);
    const defaults = /<w:docDefaults>([\s\S]*?)<\/w:docDefaults>/.exec(text)?.[1] || "";
    const chain = (style, stop) => {
      const looks = [];
      for (let at = style, seen = 0; at && at !== stop && seen < 12; at = styles.get(at.basedOn), seen += 1) looks.unshift(at.look);
      return Object.assign({}, ...looks);
    };
    const out = [];
    for (const style of STYLES) {
      const found = style.id === "body" ? null : named(style.word.toLowerCase(), ...(style.id === "code" ? ["source code", "html preformatted"] : []));
      if (style.id !== "body" && !found) continue;
      const spec = style.id === "body" ? { ...lookOfXml(defaults.replace(/<\/?w:[rp]PrDefault\s*\/?>/g, "")), ...chain(normal) } : chain(found, normal);
      const value = write(sayingSomething(spec, style.own));
      if (value) out.push([styleKey(style.id), value]);
    }
    return out;
  }

  //: A look as docx.js options. `fonts` are Word's names for serif, sans and mono; `align` its AlignmentType values.
  function wordOptions(spec, fonts) {
    const run = {};
    const paragraph = {};
    if (spec.font) run.font = fonts[spec.font];
    if (spec.size) run.size = Math.round(spec.size * 2);
    if (spec.color) run.color = spec.color.length === 4 ? [...spec.color.slice(1)].map((c) => c + c).join("") : spec.color.slice(1);
    if (spec.weight) run.bold = spec.weight === "bold";
    if (spec.italic) run.italics = true;
    if (spec.align) paragraph.alignment = spec.align === "justify" ? "both" : spec.align;
    //: 1.15 lines is a hair under Word's own untouched 276, so a spacing chosen here is not taken for no choice on the way back.
    if (spec.lines) paragraph.spacing = { line: spec.lines === 1.15 ? 275 : Math.round(spec.lines * 240), lineRule: "auto" };
    if (spec.rule) paragraph.border = { bottom: { style: "single", size: 6, color: "888888", space: 2 } };
    return { run, paragraph };
  }
  const laid = (under, over) => {
    const paragraph = { ...under?.paragraph, ...over.paragraph };
    if (under?.paragraph?.spacing && over.paragraph?.spacing) paragraph.spacing = { ...under.paragraph.spacing, ...over.paragraph.spacing };
    return { ...under, ...over, run: { ...under?.run, ...over.run }, paragraph };
  };

  //: Word's default styles (Title, Heading 1 to 3, and Normal as the document's defaults) with the looks laid over `base`.
  function wordDefaults(looks, base, fonts) {
    const out = { ...base };
    for (const [id, name] of [["title", "title"], ["heading-1", "heading1"], ["heading-2", "heading2"], ["heading-3", "heading3"], ["body", "document"]]) {
      if (looks[id]) out[name] = laid(out[name], wordOptions(looks[id], fonts));
    }
    return out;
  }
  //: Word's Quote, Caption and code styles by name; `code` is the writer's own entry for its code style.
  function wordStyles(looks, code, fonts) {
    const own = (id) => {
      const style = styleOfId(id);
      return laid(wordOptions({ ...style.base }, fonts), wordOptions(looks[id] || {}, fonts));
    };
    const made = (id, extra) => ({ id: styleOfId(id).word, name: styleOfId(id).word, basedOn: "Normal", ...laid(extra, own(id)) });
    return [made("quote", { paragraph: { indent: { left: 720 } } }), made("caption", {}), laid(code, wordOptions(looks.code || {}, fonts))];
  }

  //: The property values as `[key, value]` over the whole document: every style and heading key given, "" for one to take out.
  const HEADING_KEYS = ["heading-font", "heading-size", "heading-color"];
  const ALL_KEYS = [...STYLES.map((style) => styleKey(style.id)), ...HEADING_KEYS];
  const setChanges = (values) => ALL_KEYS.map((key) => [key, values[key] || ""]);

  //: The text with several properties written, "" taking one out.
  function changed(text, changes) {
    let next = text;
    for (const [key, value] of changes) next = docTableApplyEdits(next, docFrontmatterParse.writeEdits(next, key, value));
    return next;
  }

  // DOC-STYLES-END

  const fontStacks = () => docColumnsField.fonts;

  //: The looks of the document being shown or written.
  const ofText = (text) => ofEntries(docFrontmatterParse(text)?.entries);

  //: Read, print and the HTML export's page: written on each element, after the heading properties' own.
  function apply(preview, fm) {
    const looks = ofEntries(fm?.entries);
    const first = [...preview.children].find((node) => !node.matches(".doc-read-props, .md-front"));
    const title = looks.title && first?.matches(".md-h1") ? first : null;
    const captions = looks.caption ? [...preview.querySelectorAll("p")].filter((p) => /^(?:Figure|Table)(?: \d+)?:\s/.test(p.textContent)) : [];
    title?.classList.add("doc-title-line");
    for (const caption of captions) caption.classList.add("doc-caption");
    if (!Object.keys(looks).length) return;
    const on = (nodes, id) => {
      for (const node of looks[id] ? nodes : []) for (const [property, value] of declarations(looks[id], fontStacks())) node.style.setProperty(property, value);
    };
    const all = (selector) => preview.querySelectorAll(selector);
    on(all(":scope > p, :scope > ul li, :scope > ol li, .doc-cols p"), "body");
    on(all("blockquote, blockquote p"), "quote");
    on(all("pre, pre code"), "code");
    on(captions, "caption");
    for (const level of [1, 2, 3]) on([...all(`.md-h${level}`)].filter((node) => node !== title), `heading-${level}`);
    on(title ? [title] : [], "title");
  }

  const css = (text) => {
    const rules = sheet(ofText(text), PAGE_SELECTORS, fontStacks());
    return rules ? rules + "\n" : "";
  };
  const word = (text, base) => wordDefaults(ofText(text), base, docColumnsField.wordFonts);
  word.styles = (text, code) => wordStyles(ofText(text), code, docColumnsField.wordFonts);

  // ---- The live editor ----------------------------------------------------------

  let liveViews = 0;
  //: One constructed stylesheet per editor (the CSP refuses a style attribute, not the CSSOM), and a class on the title and
  //: caption lines, which the highlighter does not name.
  function plugin(CM) {
    const { ViewPlugin, Decoration } = CM.view;
    return ViewPlugin.fromClass(class {
      constructor(view) {
        this.scope = String((liveViews += 1));
        this.sheet = new CSSStyleSheet();
        this.text = "";
        document.adoptedStyleSheets = [...document.adoptedStyleSheets, this.sheet];
        view.dom.dataset.docStyles = this.scope;
        this.draw(view);
      }
      update(update) {
        if (update.docChanged || update.viewportChanged) this.draw(update.view);
      }
      draw(view) {
        const { doc } = view.state;
        //: Only the head of the document is read for the properties, so a long one costs a keystroke nothing.
        let text = "";
        if (doc.line(1).text.trimEnd() === "---") {
          for (let n = 2; n <= Math.min(doc.lines, 200); n += 1) {
            if (doc.line(n).text.trimEnd() !== "---") continue;
            text = doc.sliceString(0, doc.line(n).to);
            break;
          }
        }
        this.head = text.length;
        const looks = ofText(text);
        const scope = `.cm-editor[data-doc-styles="${this.scope}"]`;
        const next = [docColumnsField.liveHeadings(text, scope), liveSheet(looks, scope, fontStacks())].filter(Boolean).join("\n");
        if (next !== this.text) {
          this.text = next;
          this.sheet.replaceSync(next);
          view.requestMeasure();
        }
        const marks = [];
        const mark = (line, cls) => marks.push(Decoration.line({ class: cls }).range(line.from));
        if (looks.title) {
          let n = this.head ? doc.lineAt(this.head).number + 1 : 1;
          while (n <= doc.lines && !doc.line(n).text.trim()) n += 1;
          if (n <= doc.lines && /^#[ \t]/.test(doc.line(n).text)) mark(doc.line(n), "cm-md-title");
        }
        if (looks.caption) {
          for (const { from, to } of view.visibleRanges) {
            for (let at = from; at <= to;) {
              const line = doc.lineAt(at);
              if (CAPTION.test(line.text)) mark(line, "cm-md-caption");
              at = line.to + 1;
            }
          }
        }
        this.decorations = Decoration.set(marks, true);
      }
      destroy() {
        document.adoptedStyleSheets = document.adoptedStyleSheets.filter((one) => one !== this.sheet);
      }
    }, { decorations: (value) => value.decorations });
  }

  // ---- Writing the document ------------------------------------------------------

  //: The document made to read `text`, as one edit of the one stretch that differs (one Undo).
  function replaceText(text) {
    const old = docText();
    if (text === old) return false;
    let from = 0;
    while (from < old.length && old[from] === text[from]) from += 1;
    let tail = 0;
    while (tail < old.length - from && old[old.length - 1 - tail] === text[text.length - 1 - tail]) tail += 1;
    docInsertProperties.apply([{ from, to: old.length - tail, insert: text.slice(from, text.length - tail) }]);
    renderDocProperties(true);
    return true;
  }
  const writeKeys = (changes) => replaceText(changed(docText(), changes));

  //: The values the document holds now, for saving as a set or putting back.
  function valuesNow() {
    const entries = docFrontmatterParse(docText())?.entries || [];
    return Object.fromEntries(entries.filter((e) => ALL_KEYS.includes(e.key) && e.value?.text).map((e) => [e.key, e.value.text]));
  }

  function applyLine(id) {
    if (docView === "rendered") setDocView("live");
    const box = docSurfaceById("doc-content");
    if (!box) return;
    const edit = lineEdit(box.value, box.selectionStart, box.selectionEnd, id);
    if (edit.note) return toast(edit.note, "info");
    box.focus();
    if (box.value.slice(edit.from, edit.to) !== edit.insert) docInsertProperties.apply([{ from: edit.from, to: edit.to, insert: edit.insert }]);
    box.setSelectionRange(edit.caret, edit.caret);
  }

  // ---- The dialog ----------------------------------------------------------------

  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const savedSets = () => prefsCache?.style_sets || [];
  async function saveSets(list) {
    prefsCache = await apiJson("/preferences", { method: "PUT", body: JSON.stringify({ style_sets: list }) });
  }

  //: A look drawn on a node, at the gallery's own size for that style when it names none.
  function dress(node, style, spec) {
    node.style.cssText = "";
    node.style.fontSize = `${style.em}em`;
    if (style.id === "title" || style.id.startsWith("heading")) node.style.fontWeight = "700";
    const drawn = { ...style.drawn, ...style.base, ...spec, size: undefined, lines: undefined };
    for (const [property, value] of declarations(drawn, fontStacks())) node.style.setProperty(property, value);
    if (spec.size) node.style.fontSize = `${Math.min(spec.size, 28)}pt`;
  }

  //: The controls under a row, with a live sample; `changeLook(id, change, control)` writes one of them.
  function styleEditor(style, spec, changeLook) {
    const form = el("div", "doc-styles-editor");
    form.id = `doc-styles-editor-${style.id}`;
    const sample = el("p", "doc-styles-sample", "The quick brown fox jumps over the lazy dog, then sits down in the shade to wait for the evening.");
    dress(sample, { ...style, em: 1 }, spec);
    if (spec.lines) sample.style.lineHeight = lineHeight(spec.lines);
    const field = (label, control) => {
      const wrap = el("label", "doc-styles-field");
      control.dataset.part = label;
      wrap.append(el("span", "muted", label), control);
      form.append(wrap);
      return control;
    };
    const choose = (label, part, options) => {
      const select = document.createElement("select");
      for (const [value, words] of options) select.append(new Option(words, value));
      select.value = spec[part] || "";
      const chosen = () => (part === "lines" ? Number(select.value) : select.value) || undefined;
      select.addEventListener("change", () => changeLook(style.id, { [part]: chosen() }, label));
      field(label, select);
    };
    choose("Font", "font", [["", "As is"], ["serif", "Serif"], ["sans", "Sans"], ["mono", "Mono"]]);
    const size = el("input");
    size.type = "number";
    [size.min, size.max] = SIZES;
    size.placeholder = "As is";
    size.value = spec.size || "";
    size.addEventListener("change", () => changeLook(style.id, { size: size.value ? Math.min(SIZES[1], Math.max(SIZES[0], Number(size.value))) : undefined }, "Size (pt)"));
    field("Size (pt)", size);
    const colour = el("input");
    colour.type = "color";
    colour.value = spec.color ? (spec.color.length === 4 ? `#${[...spec.color.slice(1)].map((c) => c + c).join("")}` : spec.color) : "#000000";
    colour.addEventListener("change", () => changeLook(style.id, { color: colour.value }, "Colour"));
    field("Colour", colour);
    choose("Weight", "weight", [["", "As is"], ["bold", "Bold"], ["regular", "Regular"]]);
    choose("Alignment", "align", [["", "As is"], ["left", "Left"], ["center", "Centre"], ["right", "Right"], ["justify", "Justified"]]);
    const spacings = [["", "As is"], ["1", "Single"], ["1.15", "1.15"], ["1.5", "1.5"], ["2", "Double"]];
    if (spec.lines && !spacings.some(([value]) => value === String(spec.lines))) spacings.push([String(spec.lines), String(spec.lines)]);
    choose("Line spacing", "lines", spacings);
    const italic = el("input");
    italic.type = "checkbox";
    italic.checked = Boolean(spec.italic);
    italic.addEventListener("change", () => changeLook(style.id, { italic: italic.checked || undefined }, "Italic"));
    const tick = el("label", "checkbox-label");
    italic.dataset.part = "Italic";
    tick.append(italic, el("span", "", "Italic"));
    form.append(tick, sample);
    return form;
  }

  //: The Sets row: the built-in ones, the saved ones with their menus, and saving. `paint` redraws the dialog.
  function setsControls(setsRow, paint) {
  const useSet = (name, values) => {
    const old = docText();
    const before = valuesNow();
    if (!writeKeys(setChanges(values))) return toast(`The document already has the ${name} styles.`, "info");
    const now = docText();
    paint();
    toast(`${name} styles applied.`, false, {
      action: ["Undo", () => {
        //: The very text back when nothing was typed since; else only the styles.
        if (docText() === now) replaceText(old);
        else writeKeys(setChanges(before));
        paint();
      }],
    });
  };
  //: A change to the saved list, with the list it replaced one Undo away.
  const keep = async (next, said) => {
    const before = savedSets();
    await saveSets(next);
    paint();
    toast(said, false, {
      action: ["Undo", async () => {
        await saveSets(before);
        paint();
      }],
    });
  };
  const named = async (message, initial) => {
    const name = (await promptDialog(message, initial, { required: true })).trim().slice(0, 40);
    if (!name) return "";
    const taken = [...BUILT_IN.map((set) => set.name), ...savedSets().map((set) => set.name)]
      .some((other) => other.toLowerCase() === name.toLowerCase() && other !== initial);
    if (taken) toast(`There is already a set called ${name}.`, "info");
    return taken ? "" : name;
  };
  const saveAs = async () => {
    const values = valuesNow();
    if (!Object.keys(values).length) return toast("Change a style first, then save the set.", "info");
    if (savedSets().length >= 20) return toast("Twenty sets are kept. Delete one first.", "info");
    const name = await named("Name this set", "");
    if (name) await keep([...savedSets(), { name, values }], `Saved the set ${name}.`);
  };
  const rename = async (set) => {
    const name = await named("Rename the set", set.name);
    if (name && name !== set.name) await keep(savedSets().map((one) => (one.name === set.name ? { ...one, name } : one)), `Renamed to ${name}.`);
  };

  const paintSets = () => {
    setsRow.replaceChildren();
    for (const set of BUILT_IN) setsRow.append(smallButton(set.name, `Use the ${set.name} styles`, () => useSet(set.name, builtInValues(set))));
    for (const set of savedSets()) {
      const group = el("span", "doc-styles-set");
      group.append(smallButton(set.name, `Use the ${set.name} styles`, () => useSet(set.name, set.values)));
      group.append(kebabMenu([
        { label: "ph:pencil-simple Rename", run: () => rename(set) },
        { label: "ph:trash Delete", danger: true, run: () => keep(savedSets().filter((one) => one.name !== set.name), `Deleted the set ${set.name}.`) },
      ], `More for the set ${set.name}`));
      setsRow.append(group);
    }
    setsRow.append(smallButton("Save as a set", "Keep these styles by name", saveAs));
  };
    return paintSets;
  }

  async function openGallery() {
    if (!currentDoc) return toast("Write something first, and the page becomes a document.", "info");
    if (docIsCodeFile()) return toast("A code file has no styles.", "info");
    const overlay = el("div", "modal-overlay confirm-overlay");
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "Styles");
    const card = el("div", "card modal-card space-dialog doc-styles-card");
    const body = el("div", "doc-styles-body");
    const list = el("ul", "doc-styles-list");
    list.setAttribute("aria-label", "Styles");
    const setsRow = el("div", "row doc-styles-sets");
    setsRow.setAttribute("role", "group");
    setsRow.setAttribute("aria-label", "Sets");
    const { close, open: show } = dialogLife(overlay);
    let editing = "";
    //: `paint` is declared below and hoisted.
    const paintSets = setsControls(setsRow, () => paint());

    const changeLook = (id, change, label) => {
      const spec = { ...(ofText(docText())[id] || read(valuesNow()[styleKey(id)])), ...change };
      writeKeys([[styleKey(id), write(spec)]]);
      paint(id, `[data-part="${label}"]`);
    };

    const row = (style, looks) => {
      const spec = looks[style.id] || { other: [] };
      const item = el("li", "doc-styles-row");
      const line = el("div", "doc-styles-line");
      const pick = el("button", "ghost doc-styles-pick", style.name);
      pick.type = "button";
      pick.dataset.style = style.id;
      pick.title = `Make the line at the caret ${style.name}`;
      dress(pick, style, spec);
      pick.addEventListener("click", () => {
        close();
        applyLine(style.id);
      });
      //: The new design's list is the styles, with one pencil a row: eight pairs of worded buttons stood over them.
      const change = smallButton(document.documentElement.dataset.design ? "ph:pencil-simple" : "Change", `Change ${style.name}`, () => {
        editing = editing === style.id ? "" : style.id;
        paint(style.id, ".doc-styles-change");
      });
      change.classList.add("doc-styles-change", "quiet");
      change.setAttribute("aria-label", `Change ${style.name}`);
      change.setAttribute("aria-expanded", String(editing === style.id));
      line.append(pick, change);
      //: Drawn on every row and off where there is nothing to reset, so the rows line up.
      const reset = smallButton("Reset", `Reset ${style.name}`, () => {
        writeKeys([[styleKey(style.id), ""]]);
        paint(style.id, ".doc-styles-change");
      });
      reset.classList.add("quiet");
      reset.setAttribute("aria-label", `Reset ${style.name}`);
      reset.disabled = !looks[style.id];
      line.append(reset);
      item.append(line);
      if (editing === style.id) item.append(styleEditor(style, spec, changeLook));
      return item;
    };

    //: `focus`: the style and the control to hand the keyboard back to after a repaint.
    function paint(focus = "", selector = "") {
      const active = document.activeElement;
      const was = focus || active?.closest(".doc-styles-row")?.querySelector(".doc-styles-pick")?.dataset.style || "";
      const part = selector || (active?.dataset.part ? `[data-part="${active.dataset.part}"]` : "");
      const scrolled = body.scrollTop;
      const looks = ofText(docText());
      list.replaceChildren(...STYLES.map((style) => row(style, looks)));
      paintSets();
      //: Now, not when the observer gets to it, so the focus can go to the control that is drawn.
      list.querySelectorAll("select").forEach(enhanceSelect);
      body.scrollTop = scrolled;
      const node = was && part ? list.querySelector(`[data-style="${was}"]`)?.closest(".doc-styles-row").querySelector(part) : null;
      (node?.closest(".select-shell")?.querySelector(".select-opener") || node)?.focus();
    }

    list.addEventListener("keydown", (event) => {
      if (!event.target.matches(".doc-styles-pick") || (event.key !== "ArrowDown" && event.key !== "ArrowUp")) return;
      event.preventDefault();
      const picks = [...list.querySelectorAll(".doc-styles-pick")];
      picks[(picks.indexOf(event.target) + (event.key === "ArrowDown" ? 1 : picks.length - 1)) % picks.length].focus();
    });
    body.append(list, el("h3", "doc-styles-heading", "Sets"), setsRow);
    //: `dialogHead` gives the `.dialog-head` the dialog is dragged and resized by.
    card.append(dialogHead("Styles", () => close()), el("p", "muted", "Press a style to make the line at the caret that style."), body);
    overlay.appendChild(card);
    paint();
    show();
    list.querySelector(".doc-styles-pick").focus();
  }

  window.docStyles = { STYLES, apply, css, word, plugin, open: openGallery, fromWord, lineEdit, changed, pageColour, inColour };
})();
