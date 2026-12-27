// documents-word-fields.js: what Word keeps as fields, both ways: citations and their list, captions and the references
// to them, a table of contents, the lists of figures and tables, the index.
//
// The owner, 2026-12-26: "replicate the ms word referencing, bibliography, references, table of contents, styles etc."
// (row L-documents-10001). A field carries what it stands for (`CITATION smith-2020 \p 12`) and the words it last read
// as, so a file written here opens in Word with its References tab working on it: a source is corrected in the source
// manager, a figure is moved and every "Figure 2" follows. The words shown are this app's own.
//
//   Out: `prepare` turns the document's lines into the same lines with **events** in them, a number between two private
//   characters, which the renderer passes through; `runs` writes each event as Word's part. `parts` adds the sources.
//   In:  `read` takes a .docx and gives back one whose fields are the lines they came from, so both readers (Mammoth
//   here, the server's for a file with tracked changes) meet plain words.
//
// Loaded by documents-word.js only, with a Word file in hand.
(() => {
  // WORD-FIELDS-BEGIN
  const OPEN = "\uE008";
  const CLOSE = "\uE009";
  const EVENT = /\uE008(\d+)\uE009/;
  const plain = (words) => words.replace(new RegExp(EVENT, "g"), "");
  const CAPTION = /^(Figure|Table): (.*?)(?:[ \t]+\^([A-Za-z0-9][A-Za-z0-9-]{0,31}))?[ \t]*$/;
  const NAMED = /^(.*\S)[ \t]+\^([A-Za-z0-9][A-Za-z0-9-]{0,31})[ \t]*$/;
  //: What stands before a line's own words: heads, quotes, list markers and a box, as the page's own reader takes them.
  function leadOf(line) {
    let rest = line;
    for (let next = line; next !== undefined; ) {
      rest = next;
      next = /^[ \t]*(?:#{1,6}|>)[ \t]+(.*)$/.exec(rest)?.[1] ?? (mdList.item(rest, false) || mdList.item(rest))?.text;
    }
    return line.slice(0, line.length - (mdList.box(rest) ? rest.slice(3).trimStart() : rest).length);
  }
  //: The document's own properties are not words of it: they ride in the file's, under this name.
  const FRONT = /^---[ \t]*\n((?:\s*\n)*[\w-]+[ \t]*:(?:(?!^---)[\s\S])*?)^---[ \t]*(?:\n|$)/m;
  const PROPERTIES = "Tessellate properties";
  const LISTS = /^\[List of (figures|tables)\]\s*$/i;
  const INDEX_MARK = /%%index:[ \t]*([^%\n]{1,200}?)[ \t]*%%/g;

  //: --- out --------------------------------------------------------------------

  const quoted = (words) => `"${String(words).replace(/["\\]/g, "'")}"`;
  //: A block's id has letters, digits and hyphens; a Word bookmark letters, digits and underscores. One leading "_"
  //: hides it from Word's own list, as Word's cross-references are.
  const bookmarkOf = (id) => `_Ref_${id.replace(/-/g, "_")}`;

  //: `CITATION key \p 12 \m other`: a page as Word's page switch, any other place as words after it.
  function citation(marks) {
    return marks.map((mark, index) => {
      const place = String(mark.locator || "").trim();
      const page = /^(?:pp?\.? ?)?(\d[\d\s,–-]*)$/i.exec(place)?.[1].trim().replace(/–/g, "-");
      const said = page ? ` \\p ${/\s/.test(page) ? quoted(page) : page}` : place ? ` \\s ${quoted(`, ${place}`)}` : "";
      return `${index ? "\\m " : "CITATION "}${mark.key}${said}${mark.quiet ? " \\n" : ""}`;
    }).join(" ");
  }

  //: `notes: end` in the properties: the notes stand together at the end.
  const notesAtEnd = (text) => /^notes[ \t]*:[ \t]*["']?end\b/im.test(FRONT.exec(text)?.[1] || "");

  //: The document's lines with every field in them as events. `text` goes on to the renderer, `events` to `runs`.
  function prepare(source) {
    const events = [];
    const put = (event) => `${OPEN}${events.push(event) - 1}${CLOSE}`;
    const field = (instr, words, locked) => put({ begin: instr, locked }) + words + put({ end: true });
    //: One field over several lines, a paragraph each: a list of sources, of figures, the index.
    const over = (instr, lines) => lines.map((line, i) => (i ? "" : put({ begin: instr })) + line + (i === lines.length - 1 ? put({ end: true }) : ""));
    const planned = CiteEngine.plan(source);
    //: A numbered note is the whole source in this app's words, which Word would shorten to its own on an update.
    //: A note is one whichever way its mark was typed, so `[-@key]` is said to the mark that points at it.
    const quiet = planned?.style === "numbers" ? planned.marks.flatMap((group) => group.marks).filter((mark) => mark.quiet) : [];
    const text = CiteEngine.written(CiteEngine.spliced(source, quiet.map((mark) => [mark.from, mark.from, put({ quiet: true })])), {
      mark: (group) => field(citation(group.marks), group.words),
      note: (words, key, at) => field(citation([{ key, locator: at }]), words, true),
      cluster: (words, group) => field(citation(group.marks), words, true),
      list: (entries) => over("BIBLIOGRAPHY", entries),
    });
    const [, front] = FRONT.exec(source) || [];
    const lines = text.replace(FRONT, "").split("\n");
    const masked = CiteEngine.mask(lines.join("\n")).split("\n");
    const found = survey(lines, masked);
    const tools = { put, field, over, planned, found, source };
    const out = lines.map((line, index) => (masked[index].trim() || !line.trim() ? dressed(line, masked[index], index, tools) : line));
    return { text: out.join("\n"), events, contents: found.contents, planned, front };
  }

  //: What the lines point at: each caption with its number, each `^id` with the words a reference to it shows, each
  //: heading of the contents, each index entry.
  function survey(lines, masked) {
    const found = { captions: [], targets: new Map(), contents: [], heads: new Map(), index: new Set(), numbered: new Set() };
    const counts = { Figure: 0, Table: 0 };
    const wantsContents = masked.some((line) => /^\[TOC\]\s*$/i.test(line));
    masked.forEach((line, at) => {
      for (const mark of line.matchAll(INDEX_MARK)) found.index.add(mark[1]);
      const caption = CAPTION.exec(line);
      if (caption) {
        const [, kind, words, id] = caption;
        counts[kind] += 1;
        const one = { at, kind, id, number: counts[kind], words: lines[at].slice(kind.length + 2, kind.length + 2 + words.length) };
        found.captions.push(one);
        if (id) found.targets.set(id, `${kind} ${one.number}`);
        return;
      }
      const named = NAMED.exec(line);
      const words = bare((named ? named[1] : line).slice(leadOf(line).length));
      //: Pointing at a numbered line says its number, which Word reads off the paragraph (`\r`).
      const numbered = named && /^[ \t]*(\d+)[.)][ \t]/.exec(line)?.[1];
      if (named) found.targets.set(named[2], numbered || words.slice(0, 80));
      if (numbered) found.numbered.add(named[2]);
      const head = /^(#{1,3})[ \t]+\S/.exec(line);
      if (!head || !wantsContents) return;
      found.heads.set(at, `_Toc_${at + 1}`);
      found.contents.push({ title: words, level: head[1].length, href: `_Toc_${at + 1}` });
    });
    return found;
  }

  //: A line's words with no marks in them.
  const bare = (line) =>
    line.replace(/%%[^%\n]*%%/g, "").replace(/\uE008\d+\uE009/g, "").replace(/!?\[([^[\]\n]{0,300})\]\([^)\n]{0,999}\)/g, "$1").replace(/[*_`=~]{1,3}/g, "").trim();

  function dressed(line, mask, at, tools) {
    const { put, field, over, planned, found, source } = tools;
    const caption = found.captions.find((one) => one.at === at);
    if (caption) {
      const label = `${caption.kind} ${field(` SEQ ${caption.kind} \\* ARABIC `, String(caption.number))}`;
      const named = caption.id ? put({ mark: bookmarkOf(caption.id) }) + label + put({ unmark: true }) : label;
      return `\n${put({ style: "Caption" })}${named}: ${inline(caption.words, tools)}\n`;
    }
    const listed = LISTS.exec(mask);
    if (listed) {
      const kind = listed[1].toLowerCase() === "tables" ? "Table" : "Figure";
      const entries = found.captions.filter((one) => one.kind === kind).map((one) => {
        const words = `${kind} ${one.number}: ${bare(one.words)}`;
        return put({ style: "TableofFigures" }) + (one.id ? field(` HYPERLINK \\l "${bookmarkOf(one.id)}" `, words) : words);
      });
      return over(` TOC \\h \\z \\c "${kind}" `, entries.length ? entries : [`No ${kind.toLowerCase()}s yet.`]).join("\n\n");
    }
    if (/^\[Index\]\s*$/i.test(mask)) {
      const entries = [...found.index].sort((a, b) => a.localeCompare(b));
      return over(' INDEX \\h "A" \\c "1" ', entries.length ? entries : ["Nothing is marked for the index yet."]).join("\n\n");
    }
    const some = /^\[Bibliography:[ \t]*([^\]]+)\]\s*$/i.exec(mask);
    if (some && planned) {
      const keys = some[1].split(",").map((key) => key.trim()).filter((key) => planned.defs.has(key));
      const said = docRefs.bibliography(source, keys);
      if (said.length) return over(`BIBLIOGRAPHY ${keys.map((key) => `\\m ${key}`).join(" ")}`, said).join("\n\n");
    }
    return named(line, mask, at, tools);
  }

  //: A line others point at: its words between a bookmark's two ends, and its ` ^id` gone.
  function named(line, mask, at, tools) {
    const id = NAMED.exec(mask)?.[2];
    const head = tools.found.heads.get(at);
    if (!id && !head) return inline(line, tools);
    const lead = leadOf(line);
    const words = inline(id ? line.slice(lead.length, line.lastIndexOf(`^${id}`)).trimEnd() : line.slice(lead.length), tools);
    const names = [id && bookmarkOf(id), head].filter(Boolean);
    return lead + names.map((name) => tools.put({ mark: name })).join("") + words + names.map(() => tools.put({ unmark: true })).join("");
  }

  //: References and index marks inside a line, code left alone.
  function inline(line, { put, field, found }) {
    return line.split(/(`[^`\n]*`)/).map((piece, i) => (i % 2 ? piece : piece
      .replace(/(!?)\[\[#\^([A-Za-z0-9][A-Za-z0-9-]{0,31})(?:\|([^\]\n]+))?\]\]/g, (all, embed, id, words) => {
        if (embed || !found.targets.has(id)) return all;
        return words ? field(` HYPERLINK \\l "${bookmarkOf(id)}" `, words) : field(` REF ${bookmarkOf(id)} ${found.numbered.has(id) ? "\\r " : ""}\\h `, found.targets.get(id));
      })
      .replace(INDEX_MARK, (_all, words) => put({ whole: ` XE ${quoted(words.split(/\s*,\s*/).join(":"))} ` })))).join("");
  }

  //: One part of Word's own XML, for what the library has no class for.
  function part(D, tag, attrs = {}, kids = []) {
    const made = new D.XmlComponent(tag);
    if (Object.keys(attrs).length) {
      const attr = new D.XmlAttributeComponent(attrs);
      attr.xmlKeys = Object.fromEntries(Object.keys(attrs).map((name) => [name, name.includes(":") ? name : `w:${name}`]));
      made.root.push(attr);
    }
    made.root.push(...kids);
    return made;
  }

  const run = (D, kid) => part(D, "w:r", {}, [kid]);
  const edge = (D, kind, locked) => run(D, part(D, "w:fldChar", { fldCharType: kind, ...(locked ? { fldLock: "true" } : {}) }));
  const instruction = (D, words) => run(D, part(D, "w:instrText", { "xml:space": "preserve" }, [words]));

  //: An event as runs. A paragraph's style is said to whoever makes the paragraph (`ctx.style`).
  function runs(D, event, ctx) {
    if (event.style) ctx.style = event.style;
    if (event.quiet) ctx.quiet = true;
    if (event.begin) {
      const alone = ctx.quiet ? " \\n" : "";
      ctx.quiet = false;
      //: A note's address stays words: LibreOffice drops what a citation says before a link in it.
      ctx.flat = event.locked;
      return [edge(D, "begin", event.locked), instruction(D, ` ${event.begin.trim()}${alone} `), edge(D, "separate")];
    }
    if (event.end) {
      ctx.flat = false;
      return [edge(D, "end")];
    }
    if (event.whole) return [edge(D, "begin"), instruction(D, event.whole), edge(D, "end")];
    ctx.bookmarks = ctx.bookmarks || { next: 9000, open: [] };
    if (event.mark) {
      ctx.bookmarks.open.push(ctx.bookmarks.next);
      return [part(D, "w:bookmarkStart", { id: String(ctx.bookmarks.next++), name: event.mark })];
    }
    if (event.unmark) return [part(D, "w:bookmarkEnd", { id: String(ctx.bookmarks.open.pop()) })];
    return [];
  }

  //: --- the sources part ------------------------------------------------------

  const BIB = "http://schemas.openxmlformats.org/officeDocument/2006/bibliography";
  //: Word names a style by the sheet it is drawn with. `find` is how a file from Word says the same thing.
  const WORD_STYLES = [
    { id: "apa", sheet: "\\APASixthEditionOfficeOnline.xsl", name: "APA", version: "7", find: /^apa/i },
    { id: "apa6", sheet: "\\APASixthEditionOfficeOnline.xsl", name: "APA", version: "6", find: /^apa/i },
    { id: "harvard", sheet: "\\HarvardAnglia2008OfficeOnline.xsl", name: "Harvard - Anglia", version: "2008", find: /harvard/i },
    { id: "mla", sheet: "\\MLASeventhEditionOfficeOnline.xsl", name: "MLA", version: "7", find: /^mla/i },
    { id: "chicago", sheet: "\\CHICAGO.XSL", name: "Chicago", version: "16", find: /chicago|turabian/i },
    { id: "numbers", sheet: "\\IEEE2006OfficeOnline.xsl", name: "IEEE", version: "2006", find: /./ },
  ];
  const escaped = (words) => String(words).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const tagged = (name, words) => (words ? `<b:${name}>${escaped(words)}</b:${name}>` : "");
  const factsOf = (line) => CiteEngine.parse(line) || CiteEngine.loose(line);
  const month = (n) => (n ? new Date(Date.UTC(2000, Number(n) - 1, 1)).toLocaleString("en-GB", { month: "long", timeZone: "UTC" }) : "");

  function dated(iso, suffix = "") {
    const [year, m, day] = String(iso || "").split("-");
    return tagged(`Year${suffix}`, year) + tagged(`Month${suffix}`, month(m)) + tagged(`Day${suffix}`, day && String(Number(day)));
  }

  function authored(names) {
    if (!names.length) return "";
    const people = names.map(CiteEngine.person);
    const one = people.length === 1 && !people[0].given;
    const list = one
      ? tagged("Corporate", people[0].family)
      : `<b:NameList>${people.map((who) => `<b:Person>${tagged("Last", who.family)}${tagged("First", who.given)}</b:Person>`).join("")}</b:NameList>`;
    return `<b:Author><b:Author>${list}</b:Author></b:Author>`;
  }

  //: Where a source stood, by the kind of source it is. A detail that is not a volume and its pages goes in Edition.
  function placed(facts) {
    const n = facts.part && CiteEngine.numbered(facts.detail || "");
    const detail = n ? tagged("Volume", n.volume) + tagged("Issue", n.issue) + tagged("Pages", n.pages) : tagged("Edition", facts.detail);
    if (n?.volume) return ["JournalArticle", tagged("JournalName", facts.where) + detail];
    if (facts.part) return ["BookSection", tagged("BookTitle", facts.where) + detail];
    if (facts.url && !/doi\.org\//i.test(facts.url)) return ["InternetSite", tagged("InternetSiteTitle", facts.where) + detail];
    return ["Book", tagged("Publisher", facts.where) + detail];
  }

  function sourceXml(key, line, order) {
    const facts = CiteEngine.parse(line);
    const head = (type) => `<b:Source>${tagged("Tag", key)}<b:SourceType>${type}</b:SourceType>`;
    const tail = `<b:RefOrder>${order}</b:RefOrder></b:Source>`;
    //: A source typed some other way is one title to Word, and comes back as it was typed.
    if (!facts) return `${head("Misc")}${tagged("Title", line)}${tail}`;
    const [type, where] = placed(facts);
    const kept = tagged("Comments", facts.kept && `Kept as ${facts.kept}`);
    const read = `${tagged("URL", facts.url)}${dated(facts.read, "Accessed")}${kept}`;
    return `${head(type)}${authored(facts.authors)}${tagged("Title", facts.title)}${dated(facts.date)}${where}${read}${tail}`;
  }

  //: The files a .docx keeps its sources in, and the document told where they are.
  function parts(doc, planned) {
    if (!planned) return [];
    const style = WORD_STYLES.find((one) => one.id === planned.style) || WORD_STYLES[WORD_STYLES.length - 1];
    const sources = [...planned.defs].map(([key, def], i) => sourceXml(key, def.text, i + 1)).join("");
    const rels = "http://schemas.openxmlformats.org/package/2006/relationships";
    const office = "http://schemas.openxmlformats.org/officeDocument/2006";
    doc.Document.Relationships.addRelationship("rIdSources", `${office}/relationships/customXml`, "../customXml/item1.xml");
    doc.ContentTypes.addOverride("application/vnd.openxmlformats-officedocument.customXmlProperties+xml", "/customXml/itemProps1.xml");
    const xml = '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n';
    return [
      { path: "customXml/item1.xml", data: `${xml}<b:Sources xmlns:b="${BIB}" xmlns="${BIB}" SelectedStyle="${style.sheet}" StyleName="${style.name}" Version="${style.version}">${sources}</b:Sources>` },
      { path: "customXml/itemProps1.xml", data: `${xml}<ds:datastoreItem xmlns:ds="${office}/customXml" ds:itemID="{7B6F6B52-6D3A-4C77-9C38-0B1D7E5A2F41}"><ds:schemaRefs><ds:schemaRef ds:uri="${BIB}"/></ds:schemaRefs></ds:datastoreItem>` },
      { path: "customXml/_rels/item1.xml.rels", data: `${xml}<Relationships xmlns="${rels}"><Relationship Id="rId1" Type="${office}/relationships/customXmlProps" Target="itemProps1.xml"/></Relationships>` },
    ];
  }
  // WORD-FIELDS-END

  window.docWordFields = { EVENT, plain, WORD_STYLES, BIB, PROPERTIES, notesAtEnd, parts, prepare, runs };
})();
