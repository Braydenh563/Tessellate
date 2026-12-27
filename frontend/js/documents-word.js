// -----------------------------------------------------------------------------
// Word files in the browser: Mammoth reads a .docx, docx writes one
// -----------------------------------------------------------------------------
//
// The owner, 2026-10-10 (INBOX 765, DOCUMENTS_PLAN Phase 7, superseded row):
// Word files are read and written in the browser with Mammoth and docx, both
// vendored under frontend/vendor with their notices in THIRD_PARTY.md. This
// replaces the python-docx export (an optional extra most installs lacked, so
// Download as Word answered 501) and, for a .docx brought into the Library,
// the server's text extraction, which kept the words and lost the headings,
// lists, emphasis and tables.
//
// Loaded on demand, never at boot and never with the Library: the two
// libraries are 100 KB and 140 KB gzipped, paid only by a Word import or
// export. Everything here waits on `docWordLibs` first.

(() => {
  const DOC_WORD_LIBS = {
    mammoth: "/vendor/mammoth/mammoth.browser.min.js",
    docx: "/vendor/docx/docx.min.js",
  };

  async function docWordLib(name) {
    if (window[name]) return window[name];
    const loaded = await lazyScript(DOC_WORD_LIBS[name]);
    if (!loaded || !window[name]) throw new Error(`The Word ${name === "docx" ? "writer" : "reader"} could not be loaded.`);
    return window[name];
  }

  //: Word's paragraph styles that mean a code block: the one this writer uses
  //: (`DOC_WORD_CODE_STYLE`) and the two Word and pandoc write. Mammoth turns
  //: each run of them into one `<pre>`, which the paste converter fences.
  const DOC_WORD_CODE_STYLE = "Code";
  //: A fenced block's language rides in its style's name, "Code js" (OPEN
  //: 1097): Word shows it in the styles list, and the import maps each one to
  //: `pre.language-js`, which the paste converter fences as ```js. A style map
  //: cannot match a pattern, so the languages are a list; any other language
  //: is written in plain "Code" and comes back as a bare fence, as before.
  const DOC_WORD_CODE_LANGS = [
    "bash", "c", "cpp", "cs", "css", "diff", "go", "html", "java", "js", "json", "jsx", "kotlin", "lua",
    "md", "mermaid", "php", "py", "python", "r", "rb", "ruby", "rust", "sh", "shell", "sql", "swift",
    "text", "toml", "ts", "tsx", "xml", "yaml", "yml",
  ];
  const DOC_WORD_STYLE_MAP = [
    ...DOC_WORD_CODE_LANGS.map((lang) => `p[style-name='${DOC_WORD_CODE_STYLE} ${lang}'] => pre.language-${lang}:separator('\\n')`),
    ...["Code Char", "Verbatim Char", "HTML Code"].map((name) => `r[style-name='${name}'] => code`),
    "p[style-name='Code'] => pre:separator('\\n')",
    "p[style-name='Source Code'] => pre:separator('\\n')",
    "p[style-name='HTML Preformatted'] => pre:separator('\\n')",
  ];

  //: The language a rendered block was fenced with, when the list has it.
  function docWordCodeLang(pre) {
    const code = pre.querySelector("code");
    const named = code?.getAttribute("data-lang") || (/(?:^|\s)language-([\w+#-]+)/.exec(`${pre.className} ${code?.className || ""}`) || [])[1] || "";
    const lang = named.toLowerCase();
    return DOC_WORD_CODE_LANGS.includes(lang) ? lang : "";
  }

  //: A picture inside the .docx goes to the media store, as a pasted one
  //: does, so the imported document links it rather than losing it (the
  //: paste converter keeps only same-origin addresses, never `data:`).
  async function docWordUploadPicture(image) {
    try {
      const bytes = image.readAsArrayBuffer ? await image.readAsArrayBuffer() : await image.read();
      const type = image.contentType || "image/png";
      const ext = (type.split("/")[1] || "png").replace("jpeg", "jpg").replace(/[^a-z0-9]/g, "") || "png";
      const form = new FormData();
      form.append("file", new File([bytes], `word-picture.${ext}`, { type }));
      const uploaded = await apiJson("/media/upload", { method: "POST", headers: authHeaders(), body: form });
      return uploaded && uploaded.url ? { src: uploaded.url } : { src: "" };
    } catch {
      return { src: "" };
    }
  }

  //: **A .docx with tracked changes goes to the server's reader** (OPEN 1096).
  //: Mammoth takes an insertion as written and drops a deletion, accepting a
  //: reviewer's changes on the reader's behalf; `docview.docx_to_markdown`
  //: keeps them as suggestion mode's marks to accept or reject. Either way the
  //: file's fields are lines first (`docWordRead`), so a citation, a caption or
  //: a contents list in it is one here too. A file that cannot be read goes on
  //: as it came, and its reader says so.
  async function docWordOpen(file) {
    try {
      return (await docWordRead(file)) || { file, props: [], tracked: false };
    } catch {
      return { file, props: [], tracked: false };
    }
  }

  //: A .docx to a title and markdown: Mammoth's HTML (headings, nested lists,
  //: emphasis, tables, links, code blocks, pictures) through the editor's own
  //: paste converter, so an import reads as a paste of the same page does.
  //: `{ upload }` is the file to send to the server instead, when it carries changes.
  async function docWordImport(file) {
    if (!(await lazyScript("/js/documents-word-fields.js")) || !(await lazyScript("/js/documents-styles.js")) || !(await lazyScript("/js/documents-word-read.js"))) throw new Error("The Word reader could not be loaded.");
    const opened = await docWordOpen(file);
    if (opened.tracked) return { upload: opened.file };
    const mammoth = await docWordLib("mammoth");
    const result = await mammoth.convertToHtml(
      { arrayBuffer: await opened.file.arrayBuffer() },
      { styleMap: DOC_WORD_STYLE_MAP, convertImage: mammoth.images.imgElement(docWordUploadPicture) },
    );
    const content = docWordRead.tidied(docHtmlToMarkdown(result.value || ""), opened.props);
    const title = String(file.name || "Imported document").replace(/\.docx$/i, "").trim() || "Imported document";
    return { title, content, warnings: (result.messages || []).length };
  }

  //: Suggestion mode's marks (`{++…++}`, `{--…--}`) as private-use characters
  //: the renderer passes through untouched, so the walk below can write them
  //: as Word's own tracked changes rather than as braces. A mark may span
  //: blocks, which is why the walk carries its state in `ctx`, not per node.
  const DOC_WORD_INS_OPEN = "";
  const DOC_WORD_INS_CLOSE = "";
  const DOC_WORD_DEL_OPEN = "";
  const DOC_WORD_DEL_CLOSE = "";

  function docWordMarkSuggestions(text) {
    if (typeof docSuggestParse !== "function") return text;
    let out = text;
    const marks = docSuggestParse(text);
    for (let i = marks.length - 1; i >= 0; i -= 1) {
      const mark = marks[i];
      const [open, close] = mark.kind === "ins" ? [DOC_WORD_INS_OPEN, DOC_WORD_INS_CLOSE] : [DOC_WORD_DEL_OPEN, DOC_WORD_DEL_CLOSE];
      out = out.slice(0, mark.start) + open + mark.body + close + out.slice(mark.end);
    }
    return out;
  }

  //: The width a picture asked for (`![alt|300](src)`, the editor's own
  //: option), else its own, never wider than the page's text (6.27 in).
  const DOC_WORD_PAGE_PX = 600;

  async function docWordPicture(img) {
    const src = img.getAttribute("src") || "";
    //: Only this notebook's own pictures: the app is offline, and the page's
    //: CSP would refuse anything else anyway.
    if (!/^(\/(media|files)\/|blob:|data:image\/)/.test(src)) return null;
    try {
      //: The notebook's own pictures go through the one door; a `blob:` or
      //: `data:` address is this tab's, not a request.
      const response = src.startsWith("/") ? await api(src) : await fetch(src);
      if (!response.ok) return null;
      let blob = await response.blob();
      const bitmap = await createImageBitmap(blob);
      let type = { "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/bmp": "bmp" }[blob.type];
      if (!type) {
        //: Word reads PNG, JPEG, GIF and BMP; anything else (WebP) is redrawn.
        const canvas = document.createElement("canvas");
        canvas.width = bitmap.width;
        canvas.height = bitmap.height;
        canvas.getContext("2d").drawImage(bitmap, 0, 0);
        blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
        if (!blob) return null;
        type = "png";
      }
      const asked = Number((/\|(\d{1,4})\s*$/.exec(img.getAttribute("alt") || "") || [])[1]) || 0;
      const width = Math.max(1, Math.min(DOC_WORD_PAGE_PX, asked || bitmap.width));
      const height = Math.max(1, Math.round((bitmap.height * width) / Math.max(1, bitmap.width)));
      return { type, data: await blob.arrayBuffer(), width, height };
    } catch {
      return null;
    }
  }

  //: The open document to a .docx: the markdown rendered by the app's own
  //: renderer, then walked into docx's paragraphs, so a heading, a list or a
  //: table means in Word what it means on screen.
  //: The print dialog's page for the file (L-documents-316): its size and margins in twips (a millimetre is 56.693 of them),
  //: the same two tables the sheet and the print rule read. A portrait size is given and the orientation turns it.
  function docWordPage(D, setup) {
    if (!setup) return {};
    const sheet = Object.fromEntries(Object.entries(printPages.sheetOf(setup)).map(([side, mm]) => [side, Math.round(mm * 56.693)]));
    const { top, right, bottom, left } = sheet;
    const [width, height] = [sheet.width, sheet.height].sort((a, b) => a - b);
    return { page: { size: { width, height, orientation: setup.orientation === "landscape" ? D.PageOrientation.LANDSCAPE : D.PageOrientation.PORTRAIT }, margin: { top, right, bottom, left } } };
  }

  //: The dialog's style as Word's default styles: report rules the headings, academic sets a serif, open leading and justified lines.
  //: Under them all, the look a new Word document has (Calibri 11, space after a paragraph, a heading apart from what is above
  //: it): with none said the page was Times with no space anywhere. The way back reads these as nothing chosen.
  function docWordStyle(D, style) {
    const head = (before, after, size, color, italics) => ({
      run: { font: "Calibri Light", size, color, italics }, paragraph: { keepNext: true, spacing: { before, after } } });
    const base = {
      document: { run: { font: "Calibri", size: 22 }, paragraph: { spacing: { after: 160, line: 259, lineRule: "auto" } } },
      title: { run: { font: "Calibri Light", size: 56 }, paragraph: { spacing: { after: 160, line: 240, lineRule: "auto" } } },
      heading1: head(320, 80, 32, "2E74B5"), heading2: head(240, 80, 26, "2E74B5"), heading3: head(200, 80, 24, "1F4D78"),
      heading4: head(160, 40, 22, "2E74B5", true), heading5: head(160, 40, 22, "2E74B5"), heading6: head(160, 40, 22, "1F4D78"),
      listParagraph: { paragraph: { contextualSpacing: true } },
    };
    const over = docWordStyle.chosen(D, style);
    for (const [name, look] of Object.entries(over)) {
      const under = base[name];
      const spacing = { ...under.paragraph.spacing, ...look.paragraph?.spacing };
      base[name] = { run: { ...under.run, ...look.run }, paragraph: { ...under.paragraph, ...look.paragraph, spacing } };
    }
    return base;
  }
  docWordStyle.chosen = (D, style) => {
    const rule = { border: { bottom: { style: D.BorderStyle.SINGLE, size: 6, color: "888888", space: 2 } }, keepNext: true };
    if (style === "report") return { heading1: { paragraph: rule }, heading2: { paragraph: rule }, heading3: { paragraph: { keepNext: true } } };
    if (style !== "academic") return {};
    const serif = { run: { font: "Georgia" }, paragraph: { keepNext: true } };
    return { document: { run: { font: "Georgia" }, paragraph: { alignment: D.AlignmentType.JUSTIFIED,
      spacing: { line: 408, lineRule: "auto" } } }, heading1: serif, heading2: serif, heading3: serif };
  };

  async function docWordBlob(D, title, text, setup = null) {
    if (!(await lazyScript("/js/documents-word-fields.js"))) throw new Error("The Word writer could not be loaded.");
    const fields = docWordFields.prepare(text);
    const marked = docWordMarkSuggestions(fields.text);
    const holder = document.createElement("div");
    //: A table's bar is added when table-block.js is in; waited for here so the strip below takes it out.
    await ensureModule("tableBlock");
    renderMarkdown(holder, marked);
    docCite.fullAddresses(holder); // on paper an address is all there is of a link
    //: A `[[link]]` is its name, as on the page, and a table of notes' row its title: the words stay, the button goes.
    wikiLinkLabel.layer(holder);
    for (const link of holder.querySelectorAll("button.wiki-link, button.db-open")) link.replaceWith(link.textContent);
    //: The renderer's own chrome is not the document: a code block's and a
    //: table's bar (its label, Copy, Save), a remote picture's note and a
    //: footnote's "Back" would be written as text. The list is the one the
    //: HTML export and the print rule share (`DOC_EXPORT_STRIP`, documents.js).
    for (const chrome of holder.querySelectorAll(`${DOC_EXPORT_STRIP}, button`)) chrome.remove();
    //: A styled list of sources hangs as it does on screen (L-documents-9602); a numbered one is footnotes.
    const { planned } = fields;
    if (planned && planned.style !== "numbers") {
      let entry = [...holder.querySelectorAll("h1, h2, h3, h4, h5, h6")].findLast((h) => CiteEngine.HEADING.test(`# ${docWordFields.plain(h.textContent).trim()}`));
      for (let left = planned.entries.length; left-- && (entry = entry?.nextElementSibling); ) entry.dataset.hanging = 1;
    }
    const pictures = new Map();
    for (const img of holder.querySelectorAll("img")) {
      const picture = await docWordPicture(img);
      if (picture) pictures.set(img, picture);
    }
    //: A diagram is written as the picture the page shows, not as its source.
    const diagrams = new Map();
    for (const code of holder.querySelectorAll('pre code[data-lang="mermaid"]')) {
      const picture = await docWordBlob.diagram(code.textContent);
      if (picture) diagrams.set(code.closest("pre"), picture);
    }
    const ctx = {
      mode: "", revision: 1, date: new Date().toISOString(), marks: typeof docSuggestParse === "function" ? docSuggestParse(text) : [], seen: 0,
      pictures, diagrams, holder, footnotes: {}, lists: [], langs: new Set(), leadIns: docColumnsField.headings.keepLeadIns(text), fields,
      atEnd: docWordFields.notesAtEnd(text),
    };
    const children = docWordBlocks(D, holder, 0, ctx);
    //: The file says its own name on the page, as the Markdown export does, unless its text opens with a title or with the
    //: very words the name was taken from (a note with no title of its own).
    const opens = (words) => words.replace(/…$/, "").replace(/\s+/g, " ").trim().toLowerCase();
    if (title && !/^untitled\b/i.test(title) && !holder.firstElementChild?.matches("h1, .md-h1") && !opens(holder.textContent).startsWith(opens(title)))
      children.unshift(new D.Paragraph({ heading: D.HeadingLevel.TITLE, children: [new D.TextRun(title)] }));
    const levels = (kinds) => Array.from({ length: 9 }, (_, level) => ({
      level,
      format: { a: D.LevelFormat.LOWER_LETTER, i: D.LevelFormat.LOWER_ROMAN }[kinds[level]?.kind] || D.LevelFormat.DECIMAL,
      text: `%${level + 1}${kinds[level]?.kind === "paren" ? ")" : "."}`,
      start: kinds[level]?.start || 1,
      alignment: D.AlignmentType.START,
      style: { paragraph: { indent: { left: 720 * (level + 1), hanging: 360 } } },
    }));
    const doc = new D.Document({
      creator: "Tessellate",
      title: title || "Document",
      customProperties: fields.front ? [{ name: docWordFields.PROPERTIES, value: fields.front }] : [],
      styles: {
        default: docColumnsField.headings.word(text, docWordStyle(D, setup?.style)),
        characterStyles: [{ id: "CodeChar", name: "Code Char", basedOn: "DefaultParagraphFont", run: { font: "Consolas" } }],
        paragraphStyles: [
          { id: "TableofFigures", name: "table of figures", basedOn: "Normal", paragraph: { spacing: { after: 100 } } },
          { id: "TOCHeading", name: "TOC Heading", basedOn: "Heading1", next: "Normal", paragraph: { outlineLevel: 9 } },
          ...[1, 2, 3].map((n) => ({
            id: `TOC${n}`, name: `toc ${n}`, basedOn: "Normal", next: "Normal", paragraph: { spacing: { after: 100 }, indent: { left: 220 * (n - 1) } } })),
          //: Quote, Caption and the code style, with the document's own looks (documents-styles.js).
          ...docStyles.word.styles(text, {
            id: DOC_WORD_CODE_STYLE, name: DOC_WORD_CODE_STYLE, basedOn: "Normal", run: { font: "Consolas" }, paragraph: { spacing: { before: 0, after: 0 } } }),
          ...[...ctx.langs].map((lang) => ({ id: `${DOC_WORD_CODE_STYLE}-${lang}`, name: `${DOC_WORD_CODE_STYLE} ${lang}`, basedOn: DOC_WORD_CODE_STYLE })),
        ],
      },
      numbering: { config: ctx.lists.map((kinds, at) => ({ reference: `mm-numbered-${at}`, levels: levels(kinds) })) },
      [ctx.atEnd ? "endnotes" : "footnotes"]: ctx.footnotes,
      features: { updateFields: Boolean(ctx.toc) || /\[(?:List of|Index)/i.test(text) },
      sections: docWordSections(D, children, docColumnsField.apply.ofText(text)).map((section) => ({ ...section, properties: { ...section.properties, ...docWordPage(D, setup) } })),
    });
    return D.Packer.toBlob(doc, undefined, docWordFields.parts(doc, planned));
  }

  //: A diagram as a PNG for Word: the frame answers SVG (the page shows it as
  //: an <img>), so the SVG gets an explicit size from its viewBox and is drawn
  //: on a canvas at twice that, which keeps a label sharp when the page is
  //: zoomed. Null when the module, the frame or the canvas says no, and the
  //: fence stays the code lines it was.
  docWordBlob.diagram = async (source) => {
    try {
      if (!(await ensureModule("mermaid"))) return null;
      const result = await mermaidRequest(source);
      if (!result.svg) return null;
      //: The root tag is edited as text: parsing the SVG into this page's
      //: document would apply its `style` attributes under the page's policy.
      const root = /<svg\b[^>]*>/.exec(result.svg)?.[0] || "";
      const box = (/\sviewBox="([^"]+)"/.exec(root)?.[1] || "").trim().split(/[\s,]+/).map(Number);
      const width = box[2];
      const height = box[3];
      if (!(width > 0 && height > 0)) return null;
      const sized = result.svg.replace(root, `${root.replace(/\s(?:width|height)="[^"]*"/g, "").replace("<svg", `<svg width="${width}" height="${height}"`)}`);
      const url = URL.createObjectURL(new Blob([sized], { type: "image/svg+xml" }));
      try {
        const img = new Image();
        await new Promise((resolve, reject) => {
          img.onload = resolve;
          img.onerror = reject;
          img.src = url;
        });
        const scale = Math.min(2, 2400 / width);
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(width * scale);
        canvas.height = Math.round(height * scale);
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        const png = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
        if (!png) return null;
        const shown = Math.max(1, Math.min(DOC_WORD_PAGE_PX, width));
        return { type: "png", data: await png.arrayBuffer(), width: shown, height: Math.max(1, Math.round((height * shown) / width)), alt: mermaidAltFor(source) };
      } finally {
        URL.revokeObjectURL(url);
      }
    } catch {
      return null;
    }
  };

  //: A formula as Word's own maths (OMML): the renderer's MathML walked into
  //: docx's maths parts, so Word can edit it. Fractions, roots, scripts and
  //: sums and integrals, a binomial (a fraction with no bar, in brackets), a
  //: matrix and an accent are objects; anything else is its symbols in a row,
  //: which reads right and loses only the layout.
  docWordBlob.math = (D, node) => {
    const run = (text) => new D.MathRun(text);
    const some = (parts) => (parts.length ? parts : [run("")]);
    const NARY = { "\u2211": D.MathSum, "\u222B": D.MathIntegral };
    const BRACKETS = { "(": [")", D.MathRoundBrackets], "[": ["]", D.MathSquareBrackets], "{": ["}", D.MathCurlyBrackets] };
    //: An OMML element docx has no class for: its children, and an `m:val` when given.
    const part = (tag, kids, val) => {
      const x = new D.XmlComponent(tag);
      if (val !== undefined) {
        const attr = new D.XmlAttributeComponent({ val });
        attr.xmlKeys = { val: "m:val" };
        x.root.push(attr);
      }
      x.root.push(...kids);
      return x;
    };
    const noBar = (el) => el.localName === "mfrac" && el.getAttribute("linethickness") === "0";
    const walk = (kids) => {
      const out = [];
      for (let i = 0; i < kids.length; i += 1) {
        const el = kids[i];
        const tag = el.localName;
        const inner = [...el.children];
        const nary = /^(msub|msup|msubsup|munder|mover|munderover)$/.test(tag) && inner[0] && NARY[inner[0].textContent.trim()];
        if (nary) {
          //: The big operator takes what follows it in the row as its body.
          const lower = /^(msub|msubsup|munder|munderover)$/.test(tag) ? inner[1] : null;
          const upper = /^(msup|mover)$/.test(tag) ? inner[1] : /^(msubsup|munderover)$/.test(tag) ? inner[2] : null;
          out.push(new nary({ children: some(walk(kids.slice(i + 1))), subScript: lower ? walk([lower]) : undefined, superScript: upper ? walk([upper]) : undefined }));
          break;
        }
        const bracket = tag === "mrow" && inner.length === 3 && inner[0].localName === "mo" && BRACKETS[inner[0].textContent.trim()];
        if (bracket && bracket[0] === inner[2].textContent.trim() && (noBar(inner[1]) || inner[1].localName === "mtable")) {
          out.push(new bracket[1]({ children: walk([inner[1]]) }));
        } else if (tag === "mfrac" && noBar(el)) {
          const bar = part("m:fPr", [part("m:type", [], "noBar")]);
          out.push(part("m:f", [bar, part("m:num", some(walk([inner[0]]))), part("m:den", some(walk([inner[1]])))]));
        } else if (tag === "mtable") {
          const rows = inner.map((row) => part("m:mr", [...row.children].map((cell) => part("m:e", some(walk([cell]))))));
          out.push(part("m:m", rows));
        } else if (tag === "mover" && el.getAttribute("accent") === "true" && inner[1]) {
          out.push(part("m:acc", [part("m:accPr", [part("m:chr", [], inner[1].textContent.trim())]), part("m:e", some(walk([inner[0]])))]));
        } else if (tag === "mfrac") out.push(new D.MathFraction({ numerator: some(walk([inner[0]])), denominator: some(walk([inner[1]])) }));
        else if (tag === "msqrt") out.push(new D.MathRadical({ children: some(walk(inner)) }));
        else if (tag === "mroot") out.push(new D.MathRadical({ children: some(walk([inner[0]])), degree: some(walk([inner[1]])) }));
        else if (tag === "msup") out.push(new D.MathSuperScript({ children: some(walk([inner[0]])), superScript: some(walk([inner[1]])) }));
        else if (tag === "msub") out.push(new D.MathSubScript({ children: some(walk([inner[0]])), subScript: some(walk([inner[1]])) }));
        else if (tag === "msubsup") out.push(new D.MathSubSuperScript({ children: some(walk([inner[0]])), subScript: some(walk([inner[1]])), superScript: some(walk([inner[2]])) }));
        else if (tag === "mspace" || tag === "annotation") continue;
        else if (inner.length) out.push(...walk(inner));
        else if (el.textContent) out.push(run(el.textContent));
      }
      return out;
    };
    const math = node.localName === "math" ? node : node.querySelector("math");
    if (!math) return new D.TextRun({ text: node.dataset?.tex || node.textContent });
    return new D.Math({ children: some(walk([...math.children])) });
  };

  //: Markdown to a .docx saved under `title`: the document's own export, and a note or a chat answer (L-documents-183).
  async function docWordSave(title, text, setup = null) {
    try {
      const D = await docWordLib("docx");
      const blob = await docWordBlob(D, title, text, setup);
      await saveFile(docExportName(title, "docx"), blob);
      return true;
    } catch (error) {
      toast(voiceLine("failed", "write the Word file", error.message), true);
      return false;
    }
  }

  async function docWordExport(setup = null) {
    if (!currentDoc) return false;
    //: Remarks leave as footnotes, as in the .md and HTML exports: the raw `%%…%%` was written as text (L-documents-189).
    //: A mark for the index is written the same way and is no remark: it stays for the writer.
    const text = (docCmView ? docStr(docCmView.state.doc) : currentDoc.content || "").replace(/%%(index:[^%\n]*)%%/g, "\uE00B$1\uE00B");
    return docWordSave(currentDoc.title, docCommentFootnotes(text).replace(/\uE00B([^\uE00B]*)\uE00B/g, "%%$1%%"), setup);
  }

  //: A text node's words, split where a suggestion opens or closes.
  function docWordText(D, text, style, ctx) {
    const runs = [];
    for (const piece of text.split(/([-]|\uE008\d+\uE009)/)) {
      const event = docWordFields.EVENT.exec(piece);
      if (event) {
        runs.push(...docWordFields.runs(D, ctx.fields.events[event[1]], ctx));
        continue;
      }
      //: Each opening marker is the next mark of the text in order, which is where its author and date are (the stamp after it).
      if (piece === DOC_WORD_INS_OPEN || piece === DOC_WORD_DEL_OPEN) {
        ctx.mode = piece === DOC_WORD_INS_OPEN ? "ins" : "del";
        ctx.who = ctx.marks?.[ctx.seen] || null;
        ctx.seen = (ctx.seen || 0) + 1;
      } else if (piece === DOC_WORD_INS_CLOSE || piece === DOC_WORD_DEL_CLOSE) ctx.mode = "";
      else if (piece && !ctx.mode) runs.push(new D.TextRun({ text: piece, ...style }));
      else if (piece) {
        const Run = ctx.mode === "ins" ? D.InsertedTextRun : D.DeletedTextRun;
        const day = ctx.who?.date || "";
        runs.push(new Run({ text: piece, id: ctx.revision, author: ctx.who?.author || "Tessellate", date: day.length === 10 ? `${day}T00:00:00Z` : day || ctx.date, ...style }));
        ctx.revision += 1;
      }
    }
    return runs;
  }

  //: A footnote is a Word footnote: its reference here and its text at the foot of the page. A note cited twice is
  //: written twice, since Word numbers each reference. Word sets its numbers side by side, so notes that stand together
  //: get a raised comma between them.
  function docWordNote(D, mark, ctx) {
    const target = ctx.holder.querySelector(`#${CSS.escape(mark.dataset.note)}`);
    const id = Object.keys(ctx.footnotes).length + 1;
    ctx.footnotes[id] = { children: [new D.Paragraph({ children: target ? docWordRuns(D, target, {}, ctx) : [] })] };
    const beside = mark.previousSibling?.classList?.contains("md-fn-ref") ? [new D.TextRun({ text: ", ", superScript: true })] : [];
    return [...beside, ctx.atEnd ? new D.EndnoteReferenceRun(id) : new D.FootnoteReferenceRun(id)];
  }

  //: Where a link goes when Word can go there; a numbered citation keeps its address as words (`docWordFields.runs`).
  const docWordHref = (el, ctx) => (!ctx.flat && /^(https?:|mailto:)/i.test(el.getAttribute("href") || "") ? el.getAttribute("href") : "");

  function docWordRuns(D, node, style = {}, ctx = { mode: "", revision: 1, date: new Date().toISOString(), pictures: new Map() }) {
    const runs = [];
    for (const child of node.childNodes) {
      if (child.nodeType === 3) {
        if (child.nodeValue) runs.push(...docWordText(D, child.nodeValue, style, ctx));
        continue;
      }
      if (child.nodeType !== 1) continue;
      const tag = child.tagName.toLowerCase();
      if (tag === "br") runs.push(new D.TextRun({ text: "", break: 1 }));
      else if (tag === "strong" || tag === "b") runs.push(...docWordRuns(D, child, { ...style, bold: true }, ctx));
      else if (tag === "em" || tag === "i") runs.push(...docWordRuns(D, child, { ...style, italics: true }, ctx));
      else if (tag === "del" || tag === "s") runs.push(...docWordRuns(D, child, { ...style, strike: true }, ctx));
      else if (tag === "code") runs.push(...docWordRuns(D, child, { ...style, style: "CodeChar" }, ctx));
      else if (tag === "input" && child.type === "checkbox") {
        //: A task keeps its state: the box is a glyph Word can show, not a control.
        runs.push(new D.TextRun({ text: child.checked ? "\u2611 " : "\u2610 ", ...style }));
      } else if (/(?:^|\s)md-math-(inline|block)(?:\s|$)/.test(child.className || "")) {
        runs.push(docWordBlob.math(D, child));
      } else if (tag === "sup" && child.classList.contains("md-fn-ref") && ctx.holder) {
        runs.push(...docWordNote(D, child, ctx));
      } else if (tag === "img") {
        const alt = (child.getAttribute("alt") || "").replace(/\|.*$/, "").trim();
        const picture = ctx.pictures.get(child);
        runs.push(picture
          ? new D.ImageRun({ type: picture.type, data: picture.data, transformation: { width: picture.width, height: picture.height }, altText: { name: alt || "picture", title: alt, description: alt } })
          : new D.TextRun({ text: `[${alt || "picture"}]`, ...style }));
      } else if (tag === "a" && docWordHref(child, ctx)) {
        runs.push(new D.ExternalHyperlink({ link: docWordHref(child, ctx), children: docWordRuns(D, child, { ...style, style: "Hyperlink" }, ctx) }));
      } else runs.push(...docWordRuns(D, child, style, ctx));
    }
    return runs;
  }

  //: A callout's tint and edge in Word, by the colour family the page gives its
  //: kind (fill, then the left edge). Hex without "#", as Word writes it.
  const DOC_WORD_TONES = { blue: ["E3EDFB", "3B6FD4"], green: ["E1F3E6", "2E8B57"], amber: ["FFF2D9", "C98A0B"], red: ["FBE3E3", "C0392B"], grey: ["EEEEEE", "777777"] };
  const DOC_WORD_TONE_OF = { note: "blue", abstract: "blue", info: "blue", question: "blue", "todo": "green", tip: "green", success: "green", warning: "amber", example: "amber", failure: "red", danger: "red", bug: "red", quote: "grey", toggle: "grey" };

  //: `[TOC]` as Word's own contents field over the headings written below it
  //: (three levels, as the page's list shows). Word refreshes the page numbers
  //: when the file opens (`features.updateFields`, set by `docWordBlob`).
  //: Until then, and in a program that never does, it shows the headings, each a link: no dots leading to a number not known.
  function docWordToc(D, cachedEntries = []) {
    const Contents = class extends D.TableOfContents {
      buildCachedContentRun(entry) {
        return new D.TextRun(entry.title);
      }
    };
    return new Contents("Contents", { hyperlink: true, headingStyleRange: "1-3", cachedEntries });
  }

  //: A callout as a one-cell table: the cell takes the kind's tint and the
  //: table a thick left edge, which Word keeps when the file is edited. Word
  //: wants a paragraph last in a cell, so one is added after a nested table.
  function docWordCallout(D, kind, blocks) {
    const [fill, edge] = DOC_WORD_TONES[DOC_WORD_TONE_OF[kind] || "grey"];
    const none = { style: D.BorderStyle.NONE, size: 0, color: "auto" };
    const children = blocks.length ? [...blocks] : [new D.Paragraph("")];
    if (children[children.length - 1] instanceof D.Table) children.push(new D.Paragraph(""));
    return new D.Table({
      width: { size: 100, type: D.WidthType.PERCENTAGE },
      borders: { top: none, bottom: none, right: none, insideHorizontal: none, insideVertical: none, left: { style: D.BorderStyle.SINGLE, size: 24, color: edge } },
      rows: [new D.TableRow({ children: [new D.TableCell({ shading: { type: D.ShadingType.CLEAR, color: "auto", fill }, margins: { top: 80, bottom: 80, left: 160, right: 160 }, children })] })],
    });
  }

  //: A columns marker inside something that cannot hold a section (a callout's
  //: cell) is its columns one after another.
  function docWordFlat(blocks) {
    return blocks.flatMap((block) => (block.docWordColumns ? block.docWordColumns.flat() : [block]));
  }

  //: The blocks as Word sections: a `::: columns` block is its own continuous
  //: section with that many real columns, a column break between them so each
  //: starts at the top of its column; the text around it is one column.
  function docWordSections(D, children, wholeCols = 1) {
    const sections = [];
    //: `columns: 2` or 3 in the properties (L-documents-1104): the text around a columns block is set in that many columns too.
    const flow = wholeCols > 1 ? { column: { count: wholeCols, space: 720 } } : {};
    let run = [];
    const close = (properties) => {
      if (run.length || !sections.length) sections.push({ properties, children: run.length ? run : [new D.Paragraph("")] });
      run = [];
    };
    for (const block of children) {
      if (!block.docWordColumns) {
        run.push(block);
        continue;
      }
      close(sections.length ? { type: D.SectionType.CONTINUOUS, ...flow } : { ...flow });
      const inner = block.docWordColumns.flatMap((col, index) => (index ? [new D.Paragraph({ children: [new D.ColumnBreak()] }), ...col] : col));
      sections.push({ properties: { type: D.SectionType.CONTINUOUS, column: { count: block.docWordColumns.length, space: 720 } }, children: inner.length ? inner : [new D.Paragraph("")] });
    }
    close({ type: D.SectionType.CONTINUOUS, ...flow });
    return sections;
  }

  const DOC_WORD_HEADINGS = { h1: "HEADING_1", h2: "HEADING_2", h3: "HEADING_3", h4: "HEADING_4", h5: "HEADING_5", h6: "HEADING_6" };

  //: A paragraph ending in a colon stays with the one after it when the document keeps lead-ins together.
  function docWordKeepNext(el, ctx) {
    return Boolean(ctx.leadIns) && /:\s*$/.test(el.textContent);
  }

  //: An entry of a styled list of sources hangs (L-documents-9602).
  function docWordParagraph(D, el, ctx) {
    const hang = el.dataset.hanging && { indent: { left: 720, hanging: 720 } };
    ctx.style = "";
    const children = docWordRuns(D, el, {}, ctx);
    return new D.Paragraph({ ...hang, ...(ctx.style && { style: ctx.style }), keepNext: docWordKeepNext(el, ctx), children });
  }

  //: The Word list an `ol` is part of: the one it stands in, unless that has another kind of number at this depth.
  function docWordList(el, lvl, ctx, within) {
    const kind = /md-ol-([ai])-/.exec(el.className)?.[1] || (el.classList.contains("md-ol-1-paren") ? "paren" : "1");
    const mine = { kind, start: el.start || 1 };
    const there = ctx.lists[within]?.[lvl];
    if (!(within in ctx.lists) || (there && (there.kind !== mine.kind || there.start !== mine.start))) within = ctx.lists.push([]) - 1;
    ctx.lists[within][lvl] = mine;
    return within;
  }

  //: Headed as on the page, unless the writer has headed it.
  docWordToc.headed = (D, el, toc) => {
    const own = /^(?:table of )?contents$/i.test(docWordFields.plain(el.previousElementSibling?.textContent || "").trim());
    return own ? [toc] : [new D.Paragraph({ style: "TOCHeading", text: "Contents" }), toc];
  };
  function docWordBlocks(D, root, depth, ctx, instance = -1) {
    const out = [];
    for (const el of root.children) {
      //: The renderer draws `#` as an h3 for the page's scale and says the
      //: level the text wrote in its class (`md-h1`); Word wants that level.
      const level = /(?:^|\s)md-h([1-6])(?:\s|$)/.exec(el.className || "");
      const tag = level ? `h${level[1]}` : el.tagName.toLowerCase();
      if (el.classList.contains("md-footnotes")) continue;
      //: `\newpage` is a page break in Word too, not its label as a paragraph (L-documents-190).
      if (el.classList.contains("md-page-break")) {
        out.push(new D.Paragraph({ children: [new D.PageBreak()] }));
        continue;
      }
      if (el.classList.contains("md-math-block")) {
        out.push(new D.Paragraph({ alignment: D.AlignmentType.CENTER, children: [docWordBlob.math(D, el)] }));
      } else if (DOC_WORD_HEADINGS[tag]) out.push(new D.Paragraph({ heading: D.HeadingLevel[DOC_WORD_HEADINGS[tag]], children: docWordRuns(D, el, {}, ctx) }));
      else if (tag === "p") out.push(docWordParagraph(D, el, ctx));
      else if (tag === "hr") out.push(new D.Paragraph({ thematicBreak: true, children: [] }));
      else if (tag === "pre" && ctx.diagrams?.has(el)) {
        const { alt, ...picture } = ctx.diagrams.get(el);
        out.push(new D.Paragraph({ alignment: D.AlignmentType.CENTER, children: [new D.ImageRun({ type: picture.type, data: picture.data, transformation: { width: picture.width, height: picture.height }, altText: { name: "diagram", title: alt, description: alt } })] }));
      } else if (tag === "pre") {
        //: One paragraph per line in the code style, so Word keeps the lines
        //: and the import (`DOC_WORD_STYLE_MAP`) reads them back as one block.
        const lang = docWordCodeLang(el);
        if (lang) ctx.langs.add(lang);
        const style = lang ? `${DOC_WORD_CODE_STYLE}-${lang}` : DOC_WORD_CODE_STYLE;
        for (const line of el.textContent.replace(/\n$/, "").split("\n")) {
          out.push(new D.Paragraph({ style, children: [new D.TextRun({ text: line })] }));
        }
      } else if (tag === "blockquote") {
        //: Word's Quote style. A one-line quote is inline runs with no paragraph of its own (renderMarkdown), and was lost.
        const quote = (node) => new D.Paragraph({ style: "Quote", keepNext: docWordKeepNext(node, ctx), children: docWordRuns(D, node, {}, ctx) });
        const parts = el.querySelector(":scope > :is(p, ul, ol, pre, table, div, blockquote)") ? [...el.children] : [el];
        out.push(...parts.flatMap((kid) => (kid === el || kid.tagName === "P" ? [quote(kid)] : docWordBlocks(D, { children: [kid] }, depth, ctx, instance))));
      } else if (tag === "ul" || tag === "ol") {
        //: Word's own lists (bullets, and numbering that restarts per list), so a nested item is a level in Word and
        //: comes back nested: its level is how deep its list stands in the page's own.
        const lvl = Math.min(depth, 8);
        const own = tag === "ol" ? docWordList(el, lvl, ctx, instance) : instance;
        [...el.children].filter((node) => node.tagName === "LI").forEach((li) => {
          const holder = document.createElement("div");
          const nested = [];
          for (const part of li.childNodes) {
            if (part.nodeType === 1 && /^(ul|ol)$/i.test(part.tagName)) nested.push(part);
            else holder.append(part.cloneNode(true));
          }
          const runs = docWordRuns(D, holder, {}, ctx);
          out.push(tag === "ol"
            ? new D.Paragraph({ numbering: { reference: `mm-numbered-${own}`, level: lvl }, children: runs })
            : new D.Paragraph({ bullet: { level: lvl }, children: runs }));
          for (const list of nested) {
            const wrap = document.createElement("div");
            wrap.append(list.cloneNode(true));
            out.push(...docWordBlocks(D, wrap, lvl + 1, ctx, own));
          }
        });
      } else if (el.classList.contains("md-toc")) {
        ctx.toc = true;
        out.push(...docWordToc.headed(D, el, docWordToc(D, ctx.fields.contents)));
      } else if (el.classList.contains("callout")) {
        const title = el.querySelector(".callout-title");
        const head = title ? [new D.Paragraph({ children: docWordRuns(D, title, { bold: true }, ctx) })] : [];
        const kind = /callout-([a-z]+)/.exec(el.className)?.[1] || "note";
        const body = el.querySelector(".callout-body");
        out.push(docWordCallout(D, kind, docWordFlat([...head, ...(body ? docWordBlocks(D, body, depth, ctx, instance) : [])])));
      } else if (el.classList.contains("doc-cols")) {
        out.push({ docWordColumns: [...el.children].map((col) => docWordFlat(docWordBlocks(D, col, depth, ctx, instance))) });
      } else if (tag === "table") {
        const rows = [...el.querySelectorAll("tr")].map((tr) => new D.TableRow({
          children: [...tr.children].map((cell) => new D.TableCell({ children: [new D.Paragraph({
            spacing: { after: 0, line: 240, lineRule: "auto" }, children: docWordRuns(D, cell, cell.tagName === "TH" ? { bold: true } : {}, ctx) })] })),
        }));
        if (rows.length) out.push(new D.Table({ rows }));
      } else if (el.querySelector("p, h1, h2, h3, h4, ul, ol, table, pre")) {
        //: A wrapper the renderer adds (a callout, a column): its blocks.
        out.push(...docWordBlocks(D, el, depth, ctx, instance));
      } else if (el.textContent.trim() || el.querySelector("img")) {
        out.push(new D.Paragraph({ children: docWordRuns(D, el, {}, ctx) }));
      }
    }
    return out;
  }

  //: The text entry rides on the export (one name in the shared scope): a note and a chat answer save through it.
  docWordExport.save = docWordSave;
  Object.assign(window, { docWordExport, docWordImport });
})();
