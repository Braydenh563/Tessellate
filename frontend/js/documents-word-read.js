// documents-word-read.js: a .docx whose fields are the lines they came from, for whichever reader turns it into Markdown.
//
// The way in of documents-word-fields.js (row L-documents-10001). Mammoth, and the server's reader for a file with
// tracked changes, keep what a field last showed: "(Smith, 2020)", "Figure 2", a list of sources as plain paragraphs. So
// the file is read first here: its parts out of the zip, `word/document.xml` as a small tree, each field Word wrote (or
// this app) replaced by the document's own syntax, and the file zipped again. A field not known here (a date, a link, a
// page number) is left as it was, and so is a file that cannot be read: a reader then says so in its own words.
(() => {
  // WORD-READ-BEGIN
  const names = new TextDecoder();
  const bytes = new TextEncoder();

  //: --- the zip ------------------------------------------------------------------

  //: Every file in a .docx, in its directory's order, or null when it is not a zip that can be read.
  function unzip(buffer) {
    const buf = new Uint8Array(buffer);
    const view = new DataView(buffer);
    let end = buf.length - 22;
    const last = Math.max(0, buf.length - 65557);
    while (end >= last && view.getUint32(end, true) !== 0x06054b50) end -= 1;
    if (end < last || buf.length < 22) return null;
    const files = [];
    let at = view.getUint32(end + 16, true);
    for (let n = view.getUint16(end + 10, true); n > 0; n -= 1) {
      if (view.getUint32(at, true) !== 0x02014b50) return null;
      const nameLength = view.getUint16(at + 28, true);
      const local = view.getUint32(at + 42, true);
      const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
      const packed = view.getUint32(at + 20, true);
      files.push({
        name: names.decode(buf.subarray(at + 46, at + 46 + nameLength)),
        method: view.getUint16(at + 10, true), crc: view.getUint32(at + 16, true), size: view.getUint32(at + 24, true),
        data: buf.subarray(start, start + packed),
      });
      at += 46 + nameLength + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
    }
    return files;
  }

  async function wordsOf(file) {
    if (!file) return "";
    if (file.method === 0) return names.decode(file.data);
    return new Response(new Blob([file.data]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).text();
  }

  let sums = null;
  function crc32(data) {
    sums = sums || Uint32Array.from({ length: 256 }, (_, n) => {
      for (let k = 0; k < 8; k += 1) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
      return n;
    });
    let crc = ~0;
    for (const byte of data) crc = sums[(crc ^ byte) & 255] ^ (crc >>> 8);
    return ~crc >>> 0;
  }

  const stored = (name, words) => {
    const data = bytes.encode(words);
    return { name, method: 0, crc: crc32(data), size: data.length, data };
  };

  //: The files as a zip again: a changed one is stored, the rest are copied as they were packed.
  function zip(files) {
    const chunks = [];
    const directory = [];
    let at = 0;
    for (const file of files) {
      const name = bytes.encode(file.name);
      const shared = new DataView(new ArrayBuffer(26));
      [[0, 20], [2, 0x800], [4, file.method], [22, name.length]].forEach(([where, value]) => shared.setUint16(where, value, true));
      shared.setUint16(8, 0x21, true); // a day zip can hold: 1980-01-01
      [[10, file.crc], [14, file.data.length], [18, file.size]].forEach(([where, value]) => shared.setUint32(where, value, true));
      const same = new Uint8Array(shared.buffer);
      chunks.push(Uint8Array.of(0x50, 0x4b, 3, 4), same, name, file.data);
      const tail = new DataView(new ArrayBuffer(14));
      tail.setUint32(10, at, true);
      directory.push(Uint8Array.of(0x50, 0x4b, 1, 2, 20, 0), same, new Uint8Array(tail.buffer), name);
      at += 30 + name.length + file.data.length;
    }
    const size = directory.reduce((sum, one) => sum + one.length, 0);
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, files.length, true);
    end.setUint16(10, files.length, true);
    end.setUint32(12, size, true);
    end.setUint32(16, at, true);
    return new Blob([...chunks, ...directory, new Uint8Array(end.buffer)]);
  }

  //: --- a part as a tree ---------------------------------------------------------

  const TAG = /<!--[\s\S]*?-->|<[?!][^>]*>|<(\/?)([\w:.-]+)((?:"[^"]*"|'[^']*'|[^>"'/]|\/(?!>))*)(\/?)>/g;
  const decoded = (words) => words.replace(/&(?:#x([0-9a-f]+)|#(\d+)|(\w+));/gi, (all, hex, ten, name) =>
    (name ? { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" }[name] ?? all : String.fromCodePoint(hex ? parseInt(hex, 16) : Number(ten))));
  const encoded = (words) => words.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);

  function tree(xml) {
    const root = { tag: "", attrs: "", kids: [] };
    const open = [root];
    let from = 0;
    for (const found of xml.matchAll(TAG)) {
      const top = open[open.length - 1];
      if (found.index > from) top.kids.push(xml.slice(from, found.index));
      from = found.index + found[0].length;
      const [all, closes, tag, attrs, alone] = found;
      if (!tag) top.kids.push(all);
      else if (closes) open.length > 1 && open.pop();
      else {
        const node = { tag, attrs, kids: [] };
        top.kids.push(node);
        if (!alone) open.push(node);
      }
    }
    return root;
  }

  const print = (node) => {
    if (typeof node === "string") return node;
    const inside = node.kids.map(print).join("");
    if (!node.tag) return inside;
    return inside ? `<${node.tag}${node.attrs}>${inside}</${node.tag}>` : `<${node.tag}${node.attrs}/>`;
  };
  const attr = (node, name) => decoded(new RegExp(`\\s${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`).exec(node?.attrs || "")?.slice(1).find((one) => one !== undefined) || "");
  const nodes = (node) => node.kids.filter((kid) => typeof kid !== "string");
  const child = (node, tag) => nodes(node).find((kid) => kid.tag === tag);
  function each(node, visit, above = []) {
    for (const kid of nodes(node)) if (visit(kid, node, above) !== false) each(kid, visit, [...above, kid]);
  }
  const all = (node, tag) => {
    const out = [];
    each(node, (kid) => void (kid.tag === tag && out.push(kid)));
    return out;
  };
  const words = (node) => all(node, "w:t").map((t) => decoded(t.kids.join(""))).join("");
  const styleOf = (para) => attr(child(child(para, "w:pPr") || { kids: [] }, "w:pStyle"), "w:val");
  const runOf = (said) => ({ tag: "w:r", attrs: "", kids: [{ tag: "w:t", attrs: ' xml:space="preserve"', kids: [encoded(said)] }] });
  const paraOf = (...runs) => ({ tag: "w:p", attrs: "", kids: runs });

  //: --- the fields ---------------------------------------------------------------

  //: A field's code as its name, what follows it, and each switch with what follows that: `CITATION a \p 12 \m b`.
  function code(instr) {
    const out = [{ flag: "", values: [] }];
    for (const [, quoted, flag, word] of instr.matchAll(/"([^"]*)"|\\(\S)|([^\s"]+)/g)) {
      if (flag) out.push({ flag: flag.toLowerCase(), values: [] });
      else out[out.length - 1].values.push(quoted ?? word);
    }
    return { name: (out[0].values.shift() || "").toUpperCase(), values: out[0].values, flags: out.slice(1) };
  }
  const flagged = (field, flag) => field.flags.find((one) => one.flag === flag);

  //: Each field of a part given to `say`, innermost first: what it answers stands in the field's place, null leaves it.
  function collapse(root, say) {
    const open = [];
    const finish = (field) => {
      const said = say(code(decoded(field.instr)), field);
      if (said === null) return;
      const [first] = field.runs;
      const lines = [].concat(said);
      const fresh = runOf(lines[0]);
      first.parent.kids.splice(first.parent.kids.indexOf(first.run), 0, fresh);
      const gone = new Set(field.runs.map((one) => one.run));
      for (const { parent } of field.runs) parent.kids = parent.kids.filter((kid) => !gone.has(kid));
      //: The paragraphs a long field ran through are empty now, and go; its lines take their place.
      for (const { para, holder } of field.runs) if (para !== first.para && !all(para, "w:r").length) holder.kids = holder.kids.filter((kid) => kid !== para);
      if (lines.length > 1) first.holder.kids.splice(first.holder.kids.indexOf(first.para) + 1, 0, ...lines.slice(1).map((line) => paraOf(runOf(line))));
      for (const outer of open) outer.runs = outer.runs.filter((one) => !gone.has(one.run)).concat({ ...first, run: fresh });
    };
    const inRun = (at) => {
      for (const kid of nodes(at.run)) {
        const kind = kid.tag === "w:fldChar" && attr(kid, "w:fldCharType");
        if (kind === "begin") open.push({ instr: "", runs: [], shows: false });
        for (const field of open) if (field.runs[field.runs.length - 1]?.run !== at.run) field.runs.push(at);
        const top = open[open.length - 1];
        if (!top) continue;
        if (kid.tag === "w:instrText") top.instr += kid.kids.join("");
        else if (kind === "separate") top.shows = true;
        else if (kind === "end") finish(open.pop());
      }
      if (nodes(at.run).length) return;
      for (const field of open) field.runs.push(at);
    };
    const walk = (node, para, holder) => {
      for (const kid of [...nodes(node)]) {
        if (kid.tag === "w:r") inRun({ run: kid, parent: node, para, holder });
        else if (kid.tag === "w:p") walk(kid, kid, node);
        else walk(kid, para, holder);
        if (kid.tag !== "w:fldSimple") continue;
        const said = say(code(attr(kid, "w:instr")), { runs: nodes(kid).map((run) => ({ run, parent: kid, para, holder })) });
        if (said !== null) node.kids.splice(node.kids.indexOf(kid), 1, runOf([].concat(said)[0]));
      }
    };
    walk(root, null, root);
  }

  //: --- what each field says -----------------------------------------------------

  const slug = (said) => said.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim().split(" ").slice(0, 4).join("-").slice(0, 26).replace(/-$/, "");
  const SEQUENCE = "\uE00A";

  //: The bookmarks references point at, each with its paragraph and the id a line of this app gives it.
  function bookmarks(root) {
    const marks = new Map();
    const waiting = [];
    //: Read now: a caption's number is a field, and goes as soon as the fields are read.
    const about = (para) => ({
      para, said: words(para),
      kind: all(para, "w:instrText").concat(all(para, "w:fldSimple")).map((one) => /SEQ\s+(\w+)/.exec(print(one))?.[1]).find(Boolean) || "",
    });
    each(root, (node, _parent, above) => {
      const para = above.findLast((one) => one.tag === "w:p");
      if (node.tag === "w:p") while (waiting.length) marks.set(waiting.pop(), about(node));
      if (node.tag !== "w:bookmarkStart") return;
      const name = attr(node, "w:name");
      if (/^_(?:Toc|Hlk|GoBack)/.test(name)) return;
      if (para) marks.set(name, about(para));
      else waiting.push(name);
    });
    const taken = new Set();
    const idOf = (name) => {
      const mark = marks.get(name);
      if (!mark) return "";
      if (mark.id) return mark.id;
      //: Two bookmarks round one caption (its number, its number and words) are one line, so one id.
      const same = [...marks.values()].find((one) => one.para === mark.para && one.id);
      const own = /^_Ref_([A-Za-z0-9][A-Za-z0-9_]{0,31})$/.exec(name)?.[1].replace(/_/g, "-");
      const { said, kind } = mark;
      const stem = own || [{ Figure: "fig", Table: "tab" }[kind], slug(kind ? said.replace(/^\s*\S+\s+\d+[\s.:–-]*/, "") : said)].filter(Boolean).join("-") || "ref";
      let id = same?.id || stem;
      for (let n = 2; !same && taken.has(id); n += 1) id = `${stem}-${n}`;
      taken.add(id);
      return (mark.id = id);
    };
    return { marks, idOf };
  }

  //: `CITATION a \p 12 \m b`: a mark for each source, its page or the words after it inside the brackets.
  function cited(field, keys) {
    const groups = [{ key: field.values[0], flags: [] }];
    for (const one of field.flags) {
      if (one.flag === "m") groups.push({ key: one.values[0], flags: [] });
      else groups[groups.length - 1].flags.push(one);
    }
    if (!groups.every((one) => keys.has(one.key))) return null;
    return groups.map(({ key, flags }) => {
      const flag = (name) => flags.find((one) => one.flag === name)?.values.join(" ").trim() || "";
      const page = flag("p") && `${/[-,–]/.test(flag("p")) ? "pp." : "p."} ${flag("p")}`;
      const place = [page, flag("s").replace(/^[\s,;]+/, "")].filter(Boolean).join(", ").replace(/[\][\n]/g, " ").slice(0, 60);
      return `${flag("f") ? `${flag("f")} ` : ""}[${flags.some((one) => one.flag === "n") ? "-" : ""}@${keys.get(key)}${place ? `, ${place}` : ""}]`;
    }).join("");
  }

  //: What stands for a field in the document's own lines, or null for one it has no line for.
  function reader(sources, marks) {
    const seen = { cited: false, listed: false, contents: false, wanted: new Set(), captions: new Set() };
    const pointed = (name) => {
      const id = marks.idOf(name);
      if (id) seen.wanted.add(name);
      return id;
    };
    const shown = (at) => at.runs.map((one) => words(one.run)).join("");
    const linked = (name, text) => {
      const own = text.replace(/[\][|]/g, " ").trim();
      const id = own && pointed(name);
      return id ? `[[#^${id}|${own}]]` : "";
    };
    const SAY = {
      CITATION: (field, at) => {
        const said = cited(field, sources.keys);
        if (said === null) return null;
        seen.cited = true;
        //: Word keeps the space before a citation inside it.
        return (/^\s/.test(shown(at)) ? " " : "") + said;
      },
      BIBLIOGRAPHY: (field) => {
        const some = field.flags.filter((one) => one.flag === "m").map((one) => sources.keys.get(one.values[0])).filter(Boolean);
        if (some.length) return `[Bibliography: ${some.join(", ")}]`;
        if (seen.listed || !sources.lines.length) return null;
        seen.listed = true;
        return sources.lines;
      },
      TOC: (field) => {
        const kind = (flagged(field, "c") || flagged(field, "a"))?.values[0];
        if (!kind) seen.contents = true;
        return kind ? { figure: "[List of figures]", table: "[List of tables]" }[kind.toLowerCase()] || null : "[TOC]";
      },
      INDEX: () => "[Index]",
      XE: (field) => `%%index: ${(field.values[0] || "").replace(/%/g, "").split(/\s*:\s*/).filter(Boolean).join(", ")}%%`,
      SEQ: (field, at) => {
        if (!/^(?:figure|table)$/i.test(field.values[0] || "") || !at.runs[0]?.para) return null;
        seen.captions.add(at.runs[0].para);
        return `${SEQUENCE}${/^t/i.test(field.values[0]) ? "Table" : "Figure"}`;
      },
      REF: (field) => {
        const id = pointed(field.values[0]);
        return id ? `[[#^${id}]]` : null;
      },
      HYPERLINK: (field, at) => {
        const name = flagged(field, "l")?.values[0] || "";
        const said = /^_Ref/.test(name) && linked(name, shown(at));
        return said || null;
      },
    };
    return { seen, linked, say: (field, at) => SAY[field.name]?.(field, at) ?? null };
  }

  //: "Figure 2: Tiles" with its number a sequence becomes "Figure: Tiles", in a paragraph of its own style.
  function captioned(para) {
    let started = false;
    let cut = false;
    each(para, (node, parent) => {
      if (node.tag !== "w:r" || cut) return;
      const said = words(node);
      const at = said.indexOf(SEQUENCE);
      if (at < 0 && !started) {
        if (said.trim()) parent.kids = parent.kids.filter((kid) => kid !== node);
      } else if (at >= 0) {
        started = true;
        node.kids = runOf(`${said.slice(at + 1)}: `).kids;
      } else if (said.trim()) {
        const text = all(node, "w:t")[0];
        text.kids = [text.kids.join("").replace(/^[\s.:–\u2014-]+/, "")];
        cut = Boolean(text.kids[0]);
        if (!cut) parent.kids = parent.kids.filter((kid) => kid !== node);
      } else if (all(node, "w:t").length) parent.kids = parent.kids.filter((kid) => kid !== node);
    });
    const props = child(para, "w:pPr");
    if (props) props.kids = props.kids.filter((kid) => kid.tag !== "w:pStyle");
  }

  //: --- notes ----------------------------------------------------------------------

  const NOTES = [["footnote", "word/footnotes.xml"], ["endnote", "word/endnotes.xml"]];

  //: Each note's mark as this app writes one, and its words as a line at the end. A note that is one citation is the
  //: citation, where the number stood: it is how a document in numbered notes leaves.
  function noted(root, kind, notes, lines, seen) {
    const refs = [];
    each(root, (node, parent) => {
      if (node.tag !== "w:r") return;
      const ref = child(node, `w:${kind}Reference`);
      if (ref) refs.push({ run: node, parent, note: notes.get(attr(ref, "w:id")) });
    });
    for (const { run, parent, note } of refs) {
      if (!note) continue;
      const at = parent.kids.indexOf(run);
      const said = words(note).trim();
      const lone = /^(?:\[-?@[^\]]+\])+\.?$/.test(said);
      if (!lone) {
        seen.set(note, seen.get(note) || seen.size + 1);
        if (seen.get(note) > lines.length) lines.push(lineOf(note, seen.get(note), kind));
      }
      parent.kids[at] = runOf(lone ? said.replace(/\.$/, "") : `[^${seen.get(note)}]`);
      //: The raised comma between two notes that stand together was for their numbers.
      if (at > 1 && words(parent.kids[at - 1]) === ", " && /\]$/.test(words(parent.kids[at - 2]))) parent.kids.splice(at - 1, 1);
    }
    return refs.length;
  }

  function lineOf(note, number, kind) {
    const runs = nodes(note).filter((kid) => kid.tag === "w:p").flatMap((para, i) => [
      ...(i ? [runOf(" ")] : []), ...nodes(para).filter((kid) => kid.tag !== "w:pPr" && !child(kid, `w:${kind}Ref`))]);
    const first = runs.find((one) => words(one));
    const text = first && all(first, "w:t")[0];
    if (text) text.kids = [text.kids.join("").replace(/^\s+/, "")];
    return paraOf(runOf(`[^${number}]: `), ...runs);
  }

  //: --- the sources ------------------------------------------------------------------

  const plainTag = (node) => node.tag.replace(/^\w+:/, "");
  const inside = (node, name) => node && nodes(node).find((kid) => plainTag(kid) === name);
  const said = (node, name) => decoded((inside(node, name)?.kids || []).filter((kid) => typeof kid === "string").join("")).replace(/\s+/g, " ").trim();

  function when(source, suffix = "") {
    const year = said(source, `Year${suffix}`).match(/\d{4}/)?.[0];
    if (!year) return "";
    const month = said(source, `Month${suffix}`);
    const short = (n) => new Date(Date.UTC(2000, n, 1)).toLocaleString("en-GB", { month: "short", timeZone: "UTC" }).slice(0, 3).toLowerCase();
    const number = Number(month) || Array.from({ length: 12 }, (_, n) => short(n)).indexOf(month.slice(0, 3).toLowerCase()) + 1;
    if (!(number > 0 && number < 13)) return year;
    const day = Number(said(source, `Day${suffix}`));
    return [year, String(number).padStart(2, "0"), ...(day > 0 && day < 32 ? [String(day).padStart(2, "0")] : [])].join("-");
  }

  function authors(source) {
    const box = inside(source, "Author");
    const own = inside(box, "Author") || nodes(box || { kids: [] })[0];
    if (!own) return [];
    const people = nodes(inside(own, "NameList") || { kids: [] }).map((who) =>
      [said(who, "Last"), [said(who, "First"), said(who, "Middle")].filter(Boolean).join(" ")].filter(Boolean).join(", "));
    return people.length ? people : [said(own, "Corporate")].filter(Boolean);
  }

  const INSIDE = ["JournalName", "BookTitle", "PeriodicalTitle", "ConferenceName"];
  const ALONE = ["Publisher", "InternetSiteTitle", "ProductionCompany", "Institution", "Broadcaster"];

  function lineOfSource(source) {
    const first = (list) => list.map((name) => said(source, name)).find(Boolean) || "";
    const names = authors(source);
    const title = said(source, "Title") || said(source, "InternetSiteTitle") || said(source, "ShortTitle");
    if (said(source, "SourceType") === "Misc" && !names.length && !said(source, "Year")) return title;
    const pages = said(source, "Pages").replace(/–/g, "-");
    const [volume, issue] = [said(source, "Volume"), said(source, "Issue")];
    const numbered = [volume + (issue && (volume ? `(${issue})` : `no. ${issue}`)), pages && !volume ? `${/[-,]/.test(pages) ? "pp." : "p."} ${pages}` : pages].filter(Boolean).join(", ");
    const doi = said(source, "DOI").replace(/^(?:https?:\/\/(?:dx\.)?doi\.org\/|doi:\s*)/i, "");
    const within = first(INSIDE);
    return CiteEngine.write({
      authors: names, date: when(source), title: title.replace(/[.\s]+$/, ""), part: Boolean(within), where: within || first(ALONE),
      detail: numbered || said(source, "Edition") || (said(source, "ChapterNumber") && `ch. ${said(source, "ChapterNumber")}`),
      url: said(source, "URL") || (doi && `https://doi.org/${doi}`), read: when(source, "Accessed"),
      kept: /^Kept as (.+)$/.exec(said(source, "Comments"))?.[1] || "",
    });
  }

  //: The file's sources: each one's line, its key as a mark can hold it, and the style they are written in.
  function sourcesOf(xml) {
    const box = xml && nodes(tree(xml)).find((node) => plainTag(node) === "Sources");
    const keys = new Map();
    const lines = [];
    for (const source of nodes(box || { kids: [] })) {
      const tag = said(source, "Tag");
      const key = tag.replace(/[\s\],[]+/g, "-").slice(0, 40);
      if (!key || keys.has(tag)) continue;
      keys.set(tag, key);
      lines.push(`[@${key}]: ${lineOfSource(source)}`);
    }
    const name = attr(box, "StyleName") || attr(box, "SelectedStyle").replace(/^\\/, "");
    const fits = docWordFields.WORD_STYLES.filter((one) => one.find.test(name) && CiteEngine.style(one.id).id === one.id);
    const style = (fits.find((one) => one.version === attr(box, "Version")) || fits[0])?.id || "numbers";
    return { keys, lines, style };
  }

  //: --- the file ---------------------------------------------------------------------

  //: Links and pictures in a note are numbered in the note's own part: they move into the document's with it.
  function moved(note, rels, taken) {
    each(note, (node) => {
      node.attrs = node.attrs.replace(/(\sr:(?:id|embed)=")([^"]+)"/g, (_all, lead, id) => {
        const rel = nodes(rels).flatMap(nodes).find((one) => attr(one, "Id") === id);
        if (rel) taken.push({ ...rel, attrs: rel.attrs.replace(/(\sId=")[^"]*"/, `$1note_${id}"`) });
        return `${lead}note_${id}"`;
      });
    });
    return note;
  }

  async function notesOf(kind, path, part, say) {
    const xml = await part(path);
    const notes = new Map();
    const links = [];
    if (!xml) return { notes, links };
    const root = tree(xml);
    collapse(root, say);
    const rels = tree(await part(path.replace("word/", "word/_rels/") + ".rels"));
    for (const note of all(root, `w:${kind}`)) if (!attr(note, "w:type")) notes.set(attr(note, "w:id"), moved(note, rels, links));
    return { notes, links };
  }

  //: **The file with its fields as lines**: `file` for a reader, `props` for the document's own properties, `tracked`
  //: when it carries changes to accept or reject. Null when it is not a Word file this can read.
  async function read(file) {
    const files = unzip(await file.arrayBuffer());
    const part = (name) => wordsOf(files.find((one) => one.name === name));
    const xml = files && await part("word/document.xml");
    if (!xml) return null;
    const root = tree(xml);
    const body = all(root, "w:body")[0];
    const bib = [];
    for (const one of files) if (/^customXml\/item\d+\.xml$/.test(one.name)) bib.push(await wordsOf(one));
    const sources = sourcesOf(bib.find((one) => one.includes(docWordFields.BIB)));
    const marks = bookmarks(root);
    const { seen, linked, say } = reader(sources, marks);
    //: A box Word draws round a contents list or a citation holds what is in it, and nothing more.
    unboxed(root);
    collapse(root, say);
    //: A link to a place in the file, the other way Word writes one.
    each(root, (node, parent) => {
      const said = node.tag === "w:hyperlink" && attr(node, "w:anchor") && linked(attr(node, "w:anchor"), words(node));
      if (said) parent.kids[parent.kids.indexOf(node)] = runOf(said);
    });
    if (seen.contents) each(root, (node, parent) =>
      void (/^(?:TOC|TOA|Contents) ?Heading$/i.test(node.tag === "w:p" ? styleOf(node) : "") &&
      (parent.kids = parent.kids.filter((kid) => kid !== node))));
    seen.captions.forEach(captioned);
    for (const [para, id] of new Map([...seen.wanted].map((name) => [marks.marks.get(name).para, marks.idOf(name)]))) para.kids.push(runOf(` ^${id}`));
    const lines = [];
    const links = [];
    const numbered = new Map();
    const count = {};
    for (const [kind, path] of NOTES) {
      const found = await notesOf(kind, path, part, say);
      count[kind] = noted(root, kind, found.notes, lines, numbered);
      links.push(...found.links);
    }
    if (seen.cited && !seen.listed) {
      //: Under the heading a list of sources stands under, else at the end.
      const own = sources.lines.map((line) => paraOf(runOf(line)));
      const head = body.kids.findLastIndex((kid) => kid.tag === "w:p" && CiteEngine.HEADING.test(`# ${words(kid).trim()}`));
      if (head < 0) lines.push(...own);
      else body.kids.splice(head + 1, 0, ...own);
    }
    const tracked = /<w:(?:ins|del)[\s>]/.test(xml);
    const end = body.kids.findLastIndex((kid) => kid.tag === "w:sectPr");
    body.kids.splice(end < 0 ? body.kids.length : end, 0, ...lines);
    const styles = await part("word/styles.xml");
    const looks = docStyles.fromWord(styles).map(([key, value]) => [key, value.includes("#") ? JSON.stringify(value) : value]);
    const own = propertyLines(await part("docProps/custom.xml"));
    //: Word has no name for a style added here, so its file is marked as numbers: read as such, it is still the added one.
    const cites = sources.style === "numbers" ? added(own) : sources.style;
    const props = [
      ...carried(own, looks), ...looks, ...((seen.cited || seen.listed) && cites ? [["citations", cites]] : []),
      ...(count.endnote && !count.footnote && lines.length ? [["notes", "end"]] : []),
    ];
    //: The server hands back a document made, so its properties go in as its first lines.
    if (tracked && props.length) body.kids.unshift(paraOf(runOf(front(props))));
    const rels = tree(await part("word/_rels/document.xml.rels"));
    all(rels, "Relationships")[0]?.kids.push(...links);
    if (!tracked) counted(root, await part("word/numbering.xml"));
    const changed = { "word/document.xml": print(root), "word/_rels/document.xml.rels": print(rels) };
    const made = zip(files.map((one) => (changed[one.name] ? stored(one.name, changed[one.name]) : one)));
    return { file: new File([made], file.name || "document.docx", { type: file.type || "" }), props, tracked };
  }

  //: How each numbered paragraph is counted, on its own first words until `tidied` writes the marker: the page reader
  //: says only that a list is numbered, and Word's own lists are 1. a. i. as they go deeper.
  function counted(root, numbering) {
    if (!numbering) return;
    const val = (node, tag) => (node && child(node, tag) ? attr(child(node, tag), "w:val") : "");
    const parts = tree(numbering);
    const kinds = new Map(all(parts, "w:abstractNum").map((one) => [attr(one, "w:abstractNumId"), new Map(all(one, "w:lvl").map((lvl) => {
      const how = val(lvl, "w:numFmt");
      const kind = /Letter$/.test(how) ? "a" : /Roman$/.test(how) ? "i" : how === "decimal" ? (/\)$/.test(val(lvl, "w:lvlText")) ? ")" : ".") : "";
      return [attr(lvl, "w:ilvl"), [kind, Number(val(lvl, "w:start")) || 1]];
    }))]));
    const lists = new Map(all(parts, "w:num").map((one) => [attr(one, "w:numId"), kinds.get(val(one, "w:abstractNumId"))]));
    for (const para of all(root, "w:p")) {
      const num = child(child(para, "w:pPr") || { kids: [] }, "w:numPr");
      const [kind, start] = lists.get(val(num, "w:numId"))?.get(val(num, "w:ilvl") || "0") || [];
      if (kind && (kind !== "." || start > 1)) para.kids.splice(para.kids.indexOf(child(para, "w:pPr")) + 1, 0, runOf(`\ue010${kind}${start}\ue011`));
    }
  }

  function unboxed(node) {
    node.kids = node.kids.flatMap((kid) => {
      if (typeof kid === "string") return [kid];
      unboxed(kid);
      return kid.tag === "w:sdt" ? child(kid, "w:sdtContent")?.kids || [] : [kid];
    });
  }

  const front = (props) => `---\n${props.map(([key, value]) => (key ? `${key}: ${value}` : value)).join("\n")}\n---`;

  //: The properties this app's own file carries, a line each.
  function propertyLines(xml) {
    const box = xml && nodes(tree(xml)).flatMap(nodes).find((one) => attr(one, "name") === docWordFields.PROPERTIES);
    return box ? decoded(nodes(box)[0]?.kids.join("") || "").split("\n") : [];
  }

  //: The style those lines name, when it is not one of the app's own.
  function added(lines) {
    const id = lines.map((line) => /^citations[ \t]*:[ \t]*["']?([a-z0-9-]+)/i.exec(line)?.[1]).find(Boolean);
    return id && !CiteEngine.STYLES.some((one) => one.id === id) ? id : "";
  }

  //: Those lines less the ones Word can have changed since, which the file itself says.
  function carried(lines, looks) {
    const kept = lines.filter((line) => line.trim() && !/^(?:citations|notes)[ \t]*:/i.test(line) && !looks.some(([key]) => line.startsWith(`${key}:`)));
    return kept.length ? [["", kept.join("\n")]] : [];
  }

  //: The lines a reader gave back, with what it had to set as paragraphs of their own put together again.
  const tidied = (content, props) => {
    const text = content
      .replace(/^([ \t]*)(\d+)\. \ue010([ai.)])(\d+)\ue011/gm, (_all, indent, at, kind, start) =>
        `${indent}${/[ai]/.test(kind) ? `${mdList.nth(kind, Number(at))}.` : `${Number(at) + Number(start) - 1}${kind}`} `)
      .replace(/\ue010[ai.)]\d+\ue011/g, "")
      //: A table's first row is bold in Word because it is the heads; here it is the heads already.
      .replace(/^\|.*\|$(?=\n\| ?:?---)/gm, (row) => row.replace(/\| \*\*([^*|]+)\*\* (?=\|)/g, "| $1 "))
      .replace(/^(\[@[^\]\s]+\]:.*)\n\n(?=\[@[^\]\s]+\]:)/gm, "$1\n").replace(/^(\[\^\d+\]:.*)\n\n(?=\[\^\d+\]:)/gm, "$1\n");
    return props.length ? `${front(props)}\n\n${text}` : text;
  };
  // WORD-READ-END

  window.docWordRead = Object.assign(read, { tidied });
})();
