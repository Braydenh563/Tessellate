// cite-engine.js: what a document's citations say in the style it asks for (APA, Harvard, MLA, Chicago or numbers).
//
// The document's own text is the one place a source is kept: `[@smith-2020]` where it is cited and, at the foot, a line
// anyone can read or correct:
//
//   [@smith-2020]: Smith, Jane; Lee, Kim (2020). "On tiling". In Nature, 12(3), 4-9. <https://doi.org/x>.
//
// Every style is written from that line, so one correction reaches each place the source is cited, a style is changed
// in one press, and the file still says who wrote what in any other editor. A line that is not in this shape is drawn
// as it was typed. Pure text in, text out: `core/citations.py` is its twin for downloads, and both answer to
// tests/fixtures/citations.json (tests/test_cite_styles.py).
(() => {
  // CITE-ENGINE-BEGIN
  const STYLES = [
    { id: "numbers", name: "Numbered notes", heading: "" },
    { id: "apa", name: "APA 7", heading: "References" },
    { id: "apa6", name: "APA 6", heading: "References" },
    { id: "harvard", name: "Harvard (Cite Them Right 12)", heading: "Reference list" },
    { id: "mla", name: "MLA 9", heading: "Works cited" },
    { id: "chicago", name: "Chicago 18 (author-date)", heading: "References" },
  ];
  //: Headings a change of style may rewrite: the built-ins', and "Bibliography", an added footnote style's.
  const HEADINGS = [...STYLES.map((one) => one.heading).filter(Boolean), "Bibliography"];
  const APA = (id) => id === "apa" || id === "apa6";
  const HEADING = /^#{1,6}\s+(?:references?|reference list|works cited|bibliography)\s*#*\s*$/i;
  const DEFINITION = /^\[@([^\]\s]{1,40})\]:[ \t]*(.*)$/;
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const MLA_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."];

  //: A built-in, else an added style by its slug: what it is called and heads its list with is `custom`'s to say.
  const style = (id) => {
    const said = String(id || "").trim().toLowerCase();
    const own = STYLES.find((one) => one.id === said);
    if (own || !said) return own || STYLES[0];
    const added = window.CiteEngine?.customName?.(said);
    return { id: said, name: added?.name || said, heading: added?.heading || "", added: true };
  };

  //: The style a document asks for: `citations: apa` in its properties, read here so a render needs no panel.
  function styleOf(text) {
    const source = String(text || "");
    if (!/^---[ \t]*\n/.test(source)) return STYLES[0];
    for (const line of source.split("\n").slice(1, 200)) {
      if (/^---[ \t]*$/.test(line)) break;
      const said = /^citations[ \t]*:[ \t]*["']?([a-z0-9-]+)/i.exec(line);
      if (said) return style(said[1]);
    }
    return STYLES[0];
  }

  //: `Smith, Jane` is a person; a name with no comma (World Health Organization) is written whole.
  function person(name) {
    const at = name.indexOf(",");
    if (at < 0) return { family: name.trim(), given: "" };
    return { family: name.slice(0, at).trim(), given: name.slice(at + 1).trim() };
  }

  //: The source line as facts, or null when it is not in the shape above.
  function parse(line) {
    const text = String(line || "").trim();
    const head = /\((\d{4}(?:-\d{2}(?:-\d{2})?)?|n\.d\.)\)\. ["“]([^"”]{1,400})["”]\./.exec(text);
    if (!head) return null;
    let rest = text.slice(head.index + head[0].length);
    const take = (pattern) => {
      const found = pattern.exec(rest);
      if (found) rest = rest.slice(0, found.index);
      return found ? found[1].trim() : "";
    };
    const kept = take(/ Kept as ([^\n]{1,400})\.$/);
    const read = take(/ Accessed (\d{4}-\d{2}-\d{2})\.$/);
    const url = take(/ <([^<>\s]{1,2000})>\.?$/) || take(/ (https?:\/\/[^<>\s]{1,2000}?)\.?$/);
    const where = rest.trim().replace(/\.$/, "");
    const inside = where.startsWith("In ");
    const place = inside ? where.slice(3) : where;
    const cut = /, (?=(?:vol|no|pp?|ch|issue)\b|\d)/i.exec(place);
    const detail = cut ? place.slice(cut.index + 2) : "";
    const n = numbered(detail);
    //: `Sleep, 12(3), 44-59`: a volume and its pages are a journal's, with or without the "In".
    const part = inside || Boolean(n?.volume && n.pages);
    return {
      authors: text.slice(0, head.index).split(";").map((name) => name.trim()).filter(Boolean),
      date: head[1] === "n.d." ? "" : head[1],
      title: head[2].trim(),
      part,
      where: cut ? place.slice(0, cut.index) : place,
      detail,
      url, read, kept,
    };
  }

  const oneLine = (value) => String(value || "").replace(/\s+/g, " ").trim();
  const bare = (value) => oneLine(value).replace(/[.;,\s]+$/, "");

  //: Facts as the line `parse` reads back. What would break the shape (a double quote in a title) is changed, never lost.
  function write(facts) {
    const authors = (facts.authors || []).map((name) => oneLine(name).replace(/;/g, ",")).filter(Boolean).join("; ");
    const where = [bare(facts.where), bare(facts.detail)].filter(Boolean).join(", ");
    const url = oneLine(facts.url).replace(/[<>\s]/g, "");
    return [
      authors,
      `(${facts.date || "n.d."}). "${oneLine(facts.title).replace(/["“”]/g, "'") || "Untitled"}".`,
      where && `${facts.part ? "In " : ""}${where}.`,
      url && `<${url}>.`,
      facts.read && `Accessed ${facts.read}.`,
      facts.kept && `Kept as ${oneLine(facts.kept)}.`,
    ].filter(Boolean).join(" ");
  }

  //: `Martin Luther, Jr.` after the family name: what follows its last comma is no given name (`King, M. L., Jr.`).
  const suffixed = (given) => /^(.*?),\s*((?:jr|sr)\.?|i{2,3}|iv)$/i.exec(given)?.slice(1) || [given, ""];
  const initials = (given, gap) =>
    given.split(/[\s.]+/).filter(Boolean)
      .map((word) => word.split("-").filter(Boolean).map((bit) => `${[...bit][0].toUpperCase()}.`).join("-")).join(gap);
  //: `short` writes initials, "J. A."; `gap` is what stands between them (Cite Them Right writes "J.A.").
  const inverted = (one, short, gap = " ") => {
    const [given, after] = suffixed(one.given);
    return [one.family, short ? initials(given, gap) : given, after].filter(Boolean).join(", ");
  };
  const natural = (one) => {
    const [given, after] = suffixed(one.given);
    return [given, one.family, after].filter(Boolean).join(" ");
  };
  const stop = (text) => (/[.?!]["”']?\*?$/.test(text) ? text : `${text}.`);
  const italic = (text) => (text ? `*${text.replace(/\*/g, "")}*` : "");
  const link = (url) => (url ? `[${url.replace(/^https?:\/\/(?:www\.)?/i, "").replace(/\/$/, "").replace(/[[\]]/g, "")}](${url})` : "");
  const shown = (url) => (url ? `<${url}>` : "");
  const ranged = (pages) => pages.replace(/(\d)\s*-\s*(\d)/g, "$1–$2");
  const year = (facts) => (facts.date || "").slice(0, 4);

  function day(date, months, dayFirst) {
    const [, month, at] = (date || "").split("-");
    if (!month) return "";
    const name = months[Number(month) - 1] || "";
    if (!at) return name;
    return dayFirst ? `${Number(at)} ${name}` : `${name} ${Number(at)}`;
  }

  //: `12(3), 4-9` as volume, issue and pages; null when it is written some other way and is shown as typed.
  function numbered(detail) {
    const found = /^(\d+)(?:\(([^()]{1,12})\))?(?:, ?(?:pp?\. ?)?([a-z]?\d[\w.]*(?: ?[-–] ?[a-z]?\d+)?))?$/i.exec(detail);
    if (found) return { volume: found[1], issue: found[2] || "", pages: ranged(found[3] || "") };
    const pages = /^pp?\. ?(\d+(?: ?[-–] ?\d+)?)$/i.exec(detail);
    return pages ? { volume: "", issue: "", pages: ranged(pages[1]) } : null;
  }
  const pp = (pages) => (pages ? `${/[–,]/.test(pages) ? "pp." : "p."} ${pages}` : "");

  //: APA lists up to `most` names; past that the first `most - 1` (APA 7) or six (APA 6), ". . ." and the last.
  const apaNames = (people, most, kept) => {
    const names = people.map((one) => inverted(one, true));
    if (names.length > most) return `${names.slice(0, kept).join(", ")}, . . . ${names[names.length - 1]}`;
    if (names.length < 2) return names.join("");
    return `${names.slice(0, -1).join(", ")}, & ${names[names.length - 1]}`;
  };

  const NAMES = {
    apa: (people) => apaNames(people, 20, 19),
    apa6: (people) => apaNames(people, 7, 6),
    harvard(people) {
      const names = people.map((one) => inverted(one, true, ""));
      if (names.length > 3) return `${names[0]} *et al.*`;
      return names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
    },
    mla(people) {
      if (people.length > 2) return `${inverted(people[0])}, et al.`;
      return people.length < 2 ? people.map((one) => inverted(one)).join("") : `${inverted(people[0])}, and ${natural(people[1])}`;
    },
    chicago(people) {
      if (people.length > 6) return `${[inverted(people[0]), ...people.slice(1, 3).map(natural)].join(", ")}, et al.`;
      const names = people.map((one, i) => (i ? natural(one) : inverted(one)));
      return names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")}, and ${names[names.length - 1]}`;
    },
  };

  //: A web page is a source with an address and no journal round it; a DOI marks a book or a paper kept online.
  const isPage = (facts) => Boolean(facts.url) && !facts.part && !/\/\/(?:dx\.)?doi\.org\//i.test(facts.url);

  const isDoi = (url) => /\/\/(?:dx\.)?doi\.org\//i.test(url);

  //: The address as APA ends an entry. An undated page with a day of reading says when it was retrieved (both
  //: editions); APA 6 says "Retrieved from" before any other address, and writes a DOI bare.
  function apaAddress(facts, six) {
    //: Both editions give a DOI as https://doi.org/, whichever way it was copied.
    if (!facts.url || isDoi(facts.url)) return shown((facts.url || "").replace(/^http:/i, "https:").replace(/\/\/dx\./i, "//"));
    if (!facts.date && facts.read) return `Retrieved ${day(facts.read, MONTHS)}, ${facts.read.slice(0, 4)}, from ${shown(facts.url)}`;
    return six ? `Retrieved from ${shown(facts.url)}` : shown(facts.url);
  }

  //: "(2020a, March 4)." A numbered volume says which issue it was, so a journal's day is left out.
  function apaWhen(facts, letter) {
    const said = facts.part && facts.detail && numbered(facts.detail)?.volume ? "" : day(facts.date, MONTHS);
    return `(${(year(facts) || "n.d.") + (letter && (year(facts) ? letter : `-${letter}`))}${said && `, ${said}`}).`;
  }

  //: Where it stands: a journal with its volume and pages, a chapter's book, or a publisher or site.
  function apaWhere(facts, names, six) {
    const n = facts.detail && numbered(facts.detail);
    const volume = n?.volume ? `${italic(n.volume)}${n.issue && `(${n.issue})`}` : "";
    const at = n?.volume && !six && /^e\d+$/i.test(n.pages) ? `Article ${n.pages}` : n?.pages;
    const tail = n ? [volume, n.volume ? at : pp(n.pages)].filter(Boolean).join(", ") : facts.detail;
    const site = facts.where === names ? "" : facts.where;
    //: Pages with no volume are a chapter's: "In *The book* (pp. 4-9)".
    if (facts.part && n && !n.volume) return `In ${italic(site)} (${tail})`;
    return [facts.part ? italic(site) : site, tail].filter(Boolean).join(", ");
  }

  //: APA 6 and 7 differ in who is named, in the address, and in "Article e0209899" (7).
  function apa(facts, people, letter, six) {
    const names = NAMES[six ? "apa6" : "apa"](people);
    const when = apaWhen(facts, letter);
    const title = stop(facts.part ? facts.title : italic(facts.title));
    const where = apaWhere(facts, names, six);
    return [...(names ? [stop(names), when, title] : [title, when]), where && stop(where), apaAddress(facts, six)];
  }

  const ENTRY = {
    apa: (facts, people, letter) => apa(facts, people, letter, false),
    apa6: (facts, people, letter) => apa(facts, people, letter, true),
    harvard(facts, people, letter) {
      const names = NAMES.harvard(people);
      const when = `(${(year(facts) || "no date") + letter})`;
      const title = facts.part ? `'${facts.title}'` : italic(facts.title);
      const n = facts.detail && numbered(facts.detail);
      const tail = n ? [n.volume && `${n.volume}${n.issue && `(${n.issue})`}`, pp(n.pages)].filter(Boolean).join(", ") : facts.detail;
      const where = [facts.part ? (n && !n.volume ? "in " : "") + italic(facts.where) : facts.where, tail].filter(Boolean).join(", ");
      const [at, month] = [day(facts.read, MONTHS, true), (facts.read || "").slice(0, 4)];
      const read = at && ` (Accessed: ${at} ${month})`;
      const opening = names ? `${names} ${when} ${title}` : `${title} ${when}`;
      return [
        facts.part && where ? stop(`${opening}, ${where}`) : stop(opening), !facts.part && where && stop(where),
        facts.url && `Available at: ${shown(facts.url)}${read}.`,
      ];
    },
    mla(facts, people) {
      const names = NAMES.mla(people);
      const quoted = facts.part || isPage(facts);
      const n = facts.detail && numbered(facts.detail);
      const said = day(facts.date, MLA_MONTHS, true);
      const site = facts.where === names ? "" : facts.where;
      const rest = [
        quoted ? italic(site) : site,
        ...(n ? [n.volume && `vol. ${n.volume}`, n.issue && `no. ${n.issue}`] : [facts.detail]),
        [said, year(facts)].filter(Boolean).join(" "),
        n && pp(n.pages),
        //: MLA 9 keeps a DOI's https://; other addresses are written without it.
        isDoi(facts.url || "") ? `[${facts.url}](${facts.url})` : link(facts.url),
      ].filter(Boolean).join(", ");
      const read = facts.read && !facts.date ? `Accessed ${day(facts.read, MLA_MONTHS, true)} ${facts.read.slice(0, 4)}.` : "";
      return [names && stop(names), quoted ? `"${stop(facts.title)}"` : stop(italic(facts.title)), rest && stop(rest), read];
    },
    chicago(facts, people, letter) {
      const names = NAMES.chicago(people);
      const quoted = facts.part || isPage(facts);
      const when = `${(year(facts) || "n.d.").replace(/\.$/, "")}${letter && (year(facts) ? letter : `-${letter}`)}.`;
      const n = facts.detail && numbered(facts.detail);
      const tail = n ? [n.volume && ` ${n.volume}`, n.issue && ` (${n.issue})`, n.pages && `${n.volume ? ": " : ", "}${n.pages}`].filter(Boolean).join("") : facts.detail && `, ${facts.detail}`;
      const where = (facts.part ? (n && !n.volume ? "In " : "") + italic(facts.where) : facts.where) + (tail || "");
      const title = quoted ? `"${stop(facts.title)}"` : stop(italic(facts.title));
      const said = !facts.part && day(facts.date, MONTHS);
      const read = facts.read && !facts.date ? `Accessed ${day(facts.read, MONTHS)}, ${facts.read.slice(0, 4)}.` : "";
      return [...(names ? [stop(names), when, title] : [title, when]), where && stop(where), said && stop(said), read, facts.url && `${shown(facts.url)}.`];
    },
  };

  const shorten = (title) => {
    const words = title.split(/[:?!.]\s/)[0].split(" ");
    return words.length > 5 ? words.slice(0, 4).join(" ") : words.join(" ");
  };

  //: What stands for the author in the sentence: the family names, or a short title when nobody is named. APA 6 names
  //: three to five authors in full the `first` time a source is cited.
  function called(facts, people, id, first = false) {
    if (!people.length) {
      const title = shorten(facts.title);
      return facts.part || (!APA(id) && id !== "harvard" && isPage(facts)) ? `"${title}"` : italic(title);
    }
    const most = id === "harvard" ? 3 : id === "apa6" && first ? 5 : 2;
    if (people.length > most) return `${people[0].family} ${id === "harvard" ? "*et al.*" : "et al."}`;
    const names = people.map((one) => one.family);
    const last = `${APA(id) ? "&" : "and"} ${names[names.length - 1]}`;
    return names.length < 2 ? names[0] : `${names.slice(0, -1).join(", ")}${APA(id) && names.length > 2 ? "," : ""} ${last}`;
  }

  //: The place in the source: a bare number is a page. MLA and Chicago write the number alone.
  function place(locator, id) {
    const said = oneLine(locator);
    const page = /^(?:pp?\.? ?)?(\d+(?: ?[-–] ?\d+)?(?:, ?\d+(?: ?[-–] ?\d+)?)*)$/i.exec(said);
    if (!page) return said;
    const pages = ranged(page[1]);
    return id === "mla" || id === "chicago" ? pages : pp(pages);
  }

  //: A source typed some other way ("Smith, J. (2020). Notes on tiling", an address, [[a note]]): listed as typed, and
  //: named in the sentence by what can be read from it.
  function loose(line) {
    const text = oneLine(line);
    const dated = /^([^()]{2,80}?)[,.]? \((\d{4})\)/.exec(text);
    if (dated) return { authors: dated[1].split(/;| (?:&|and) /).map((name) => name.replace(/,$/, "").trim()), date: dated[2], title: text, typed: text };
    const site = /^<?https?:\/\/(?:www\.)?([^/\s>]+)/i.exec(text);
    const title = site ? site[1] : text.replace(/^!?\[\[([^\]|]+)(?:\|([^\]]+))?\]\].*$/, (_, name, words) => words || name).replace(/^\[([^\]]+)\]\(.*$/, "$1");
    return { authors: [], date: "", title: title || "Untitled", typed: text };
  }

  //: Letters without their accents, in lower case: the order of the list, the same in both twins.
  const plain = (text) => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const before = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  //: The text with code blanked, every position kept.
  function mask(text) {
    let fence = false;
    return text.split("\n").map((line) => {
      const edge = /^\s*(?:```|~~~)/.test(line);
      if (edge) fence = !fence;
      return edge || fence ? " ".repeat(line.length) : line.replace(/`[^`\n]*`/g, (code) => " ".repeat(code.length));
    }).join("\n");
  }

  //: Every mark and every definition of a text: `[@key]`, `[@key, p. 12]`, and `[-@key]` for "Smith (2020) says".
  function scan(text) {
    const masked = mask(text);
    const defs = new Map();
    const starts = new Set();
    const lines = [];
    let from = 0;
    masked.split("\n").forEach((line, index) => {
      const key = DEFINITION.exec(line)?.[1];
      const to = from + line.length;
      if (key) {
        const def = { key, line: index, from, to, text: text.slice(from, to).replace(DEFINITION, "$2") };
        starts.add(from);
        lines.push(def);
        if (!defs.has(key)) defs.set(key, def);
      }
      from = to + 1;
    });
    const marks = [];
    for (const cites of bracketed(masked)) if (!starts.has(cites[0].from) && cites.every((cite) => defs.has(cite.key))) marks.push(...cites);
    return { defs, marks, lines };
  }

  //: **Each bracket's citations** (L-documents-10903): `[@key]`, or Pandoc's `[@a, p. 3; -@b]`. The spans of one
  //: bracket's items meet and cover it, so they group and are replaced as the neighbours `[@a][@b]` are.
  function bracketed(text) {
    const out = [];
    for (const found of text.matchAll(/\[(-?@[^\]\n]{1,300})\](?!\()/g)) {
      const parts = found[1].split(/(;[ \t]*)(?=-?@)/);
      const cites = [];
      let at = found.index + 1;
      for (let i = 0; i < parts.length; i += 2) {
        const item = /^(-?)@([^\]\s]{1,40}?)(?:, +([^\]\n]{1,60}))?$/.exec(parts[i]);
        if (item) cites.push({ from: i ? at : found.index, key: item[2], quiet: item[1] === "-", locator: item[3] || "" });
        at += parts[i].length + (parts[i + 1] || "").length;
      }
      if (cites.length * 2 - 1 !== parts.length) continue;
      cites.forEach((cite, i) => (cite.to = cites[i + 1]?.from ?? found.index + found[0].length));
      out.push(cites);
    }
    return out;
  }

  //: The number each note is given, footnotes and sources together, by where each is first used (`mdFootnotePrepare`).
  function numbers(text, planned) {
    const defined = new Set([...text.matchAll(/^\[\^([^\]\s]{1,40})\]:/gm)].map((found) => found[1]));
    const notes = [...mask(text).matchAll(/\[\^([^\]\s]{1,40})\](:?)/g)]
      .filter((found) => defined.has(found[1]) && !(found[2] && (!found.index || text[found.index - 1] === "\n")))
      .map((found) => ({ from: found.index, key: found[1] }));
    const used = [...notes, ...planned.marks.flatMap((group) => group.marks)].sort((a, b) => a.from - b.from);
    return new Map([...new Set(used.map((one) => one.key))].map((key, index) => [key, String(index + 1)]));
  }

  const join = (parts) => parts.filter(Boolean).join(" ");

  //: One source as its entry in the list, in Markdown.
  function entry(facts, id, letter = "") {
    if (facts.typed || (id !== "numbers" && !ENTRY[id])) return facts.typed || entry(facts, "numbers");
    return join(ENTRY[id === "numbers" ? "apa" : id](facts, facts.authors.map(person), letter));
  }

  //: What a cited source says in the sentence, without its brackets.
  function mention(source, mark, id, first) {
    const { facts, people, letter } = source;
    const at = mark.locator ? place(mark.locator, id) : "";
    const name = mark.quiet ? "" : called(facts, people, id, first);
    if (id === "mla") return join([name, at]);
    const none = id === "harvard" ? "no date" : "n.d.";
    const when = year(facts) ? year(facts) + letter : letter ? `${none}-${letter}` : none;
    return [id === "chicago" ? join([name, when]) : [name, when].filter(Boolean).join(", "), at].filter(Boolean).join(", ");
  }

  //: Two sources that would read the same in the sentence get a letter each, in the order of the list.
  function lettered(sources, id) {
    if (id === "mla" || id === "numbers") return;
    const same = new Map();
    for (const one of sources) {
      const said = `${called(one.facts, one.people, id)}|${year(one.facts)}`;
      same.set(said, [...(same.get(said) || []), one]);
    }
    for (const group of same.values()) if (group.length > 1) group.forEach((one, i) => (one.letter = String.fromCharCode(97 + (i % 26))));
  }

  //: The citations side by side as one place each. A space typed between two is still one place in the sentence, so one
  //: pair of brackets.
  function together(body, marks) {
    const groups = [];
    for (const mark of marks) {
      const last = groups[groups.length - 1];
      if (last && /^[ \t]*$/.test(body.slice(last.to, mark.from))) Object.assign(last, { to: mark.to, marks: [...last.marks, mark] });
      else groups.push({ from: mark.from, to: mark.to, marks: [mark] });
    }
    return groups;
  }

  //: What shares a pair of brackets: APA in the order of the reference list (`list`), Harvard (Cite Them Right) the
  //: earliest first, one with no date last. Chicago and MLA leave the order to the writer, so it stays as typed.
  function inBrackets(said, id, list) {
    if (!APA(id) && id !== "harvard") return said;
    const at = (one) => list.findIndex((source) => source.key === one.key);
    const dated = (one) => (id === "harvard" && Number(year(list[at(one)].facts))) || Infinity;
    const earlier = (a, b) => (dated(a) === dated(b) ? 0 : dated(a) - dated(b));
    return said.sort((a, b) => earlier(a, b) || at(a) - at(b));
  }

  //: **The whole answer for a text**: `marks` with the words each one becomes (neighbours share one pair of brackets),
  //: `entries` in the order the style lists them, and where the list belongs. Null when nothing is defined.
  function plan(text, wanted) {
    const body = String(text || "");
    if (!body.includes("[@")) return null;
    const { defs, marks, lines } = scan(body);
    if (!defs.size) return null;
    let id = (wanted ? style(wanted) : styleOf(body)).id;
    //: An added style is written by `custom` (documents-cite-styles.js): an object that writes it, undefined while it
    //: is on its way (the marks then stand as typed), null when the notebook holds no style of that name.
    let own = null;
    let missing = "";
    if (!STYLES.some((one) => one.id === id)) {
      own = window.CiteEngine?.custom?.(id);
      if (own === null) [missing, id] = [id, "numbers"];
    }
    const cited = [...new Set(marks.map((mark) => mark.key))];
    const listed = cited.length ? cited : [...defs.keys()];
    const sources = new Map();
    for (const [key, def] of defs) {
      const facts = parse(def.text) || loose(def.text);
      const people = facts.authors.map(person);
      const named = people.map((one) => `${one.family} ${one.given}`).join(" ") || facts.title.replace(/^(?:the|an?) /i, "");
      sources.set(key, { key, facts, people, letter: "", sort: [plain(named), year(facts), plain(facts.title)] });
    }
    const inList = listed.map((key) => sources.get(key));
    if (id !== "numbers" && STYLES.some((one) => one.id === id))
      inList.sort((a, b) => before(a.sort[0], b.sort[0]) || before(a.sort[1], b.sort[1]) ||
      before(a.sort[2], b.sort[2]) || before(a.key, b.key));
    const groups = together(body, marks);
    const uncited = [...defs.keys()].filter((key) => cited.length && !cited.includes(key));
    //: Words in brackets stand a space from the word before, however close the mark was typed.
    const padOf = (group) => (group.said.length && /[^\s([{"'“‘\u2014–-]/.test(body[group.from - 1] || " ") ? " " : "");
    const base = { style: id, missing, marks: groups, defs, lines, uncited };
    if (own === undefined) {
      for (const group of groups) Object.assign(group, { said: [], pad: "", words: body.slice(group.from, group.to) });
      return { ...base, pending: true, heading: "", entries: [] };
    }
    if (own) {
      const written = own.write({ groups, sources, listed });
      for (const group of groups) group.pad = written.notes || /^<sup>/.test(group.words) ? "" : padOf(group);
      return { ...base, ...written };
    }
    lettered(inList, id);
    const cited_ = new Set();
    for (const group of groups) {
      const said = group.marks.map((mark) => {
        const first = !cited_.has(mark.key);
        cited_.add(mark.key);
        return { key: mark.key, text: mention(sources.get(mark.key), mark, id, first) };
      }).filter((one) => one.text);
      group.said = inBrackets(said, id, inList);
      group.pad = padOf(group);
      group.words = said.length ? `(${said.map((one) => one.text).join("; ")})` : "";
    }
    return {
      ...base, heading: style(id).heading,
      entries: inList.map((one) => ({ key: one.key, text: entry(one.facts, id, one.letter), kept: one.facts.kept || "" })),
    };
  }

  //: A text with each `[from, to, words]` put in place of what stands there.
  function spliced(text, edits) {
    let out = "";
    let at = 0;
    for (const [from, to, words] of edits.sort((a, b) => a[0] - b[0])) {
      out += text.slice(at, from) + words;
      at = to;
    }
    return out + text.slice(at);
  }

  //: Numbered notes on the page: each mark a footnote that holds its page (`mdFootnotePlace`), each source line written
  //: out. `also` adds to a source.
  function asNotes(text, planned, also = () => "") {
    return spliced(text, [
      ...planned.marks.flatMap((group) => group.marks.map((mark) => [
        mark.from, mark.to, `[^${mark.key}]${mark.locator ? `\uE006${place(mark.locator, "apa")}\uE007` : ""}`])),
      ...planned.lines.map((line) => {
        const facts = parse(line.text);
        return [line.from, line.to, `[^${line.key}]: ${facts ? entry(facts, "numbers") + also(facts) : line.text}`];
      }),
    ]);
  }

  //: Numbered notes in a file, where nothing can stand inside a note's number: each page cited is a note of its own that
  //: ends with the page. A source cited only by its pages needs no note without one. `dress` puts a note's words on.
  function asFileNotes(text, planned, dress = (words) => words) {
    const marks = planned.marks.flatMap((group) => group.marks);
    const taken = new Set(planned.defs.keys());
    const paged = new Map();
    for (const { key, locator } of marks) {
      const at = locator && place(locator, "apa");
      if (!at) continue;
      if (!paged.has(key)) paged.set(key, new Map());
      if (paged.get(key).has(at)) continue;
      const stem = `${key.slice(0, 24)}-${at.replace(/[^\p{L}\p{N}]+/gu, "").slice(0, 12)}`;
      let id = stem;
      for (let n = 2; taken.has(id); n += 1) id = `${stem}-${n}`;
      taken.add(id);
      paged.get(key).set(at, id);
    }
    const said = marks.map((mark) => (mark.locator && paged.get(mark.key).get(place(mark.locator, "apa"))) || mark.key);
    const notes = planned.lines.flatMap((line) => {
      const facts = parse(line.text);
      const words = facts ? entry(facts, "numbers") : line.text;
      const places = planned.defs.get(line.key) === line ? [...(paged.get(line.key) || [])] : [];
      const own = said.includes(line.key) || !places.length ? [[line.key, dress(words, line.key, "")]] : [];
      return [...own, ...places.map(([at, id]) => [id, dress(`${words.replace(/\.$/, "")}, ${/\.$/.test(at) ? at : `${at}.`}`, line.key, at)])];
    });
    //: The notes stand in the order they are cited, over the lines the sources were typed on.
    const first = ([id]) => (said.includes(id) ? said.indexOf(id) : said.length);
    const listed = notes.sort((a, b) => first(a) - first(b)).map(([id, words]) => `[^${id}]: ${words}`);
    const last = planned.lines.length - 1;
    return spliced(text, [
      ...marks.map((mark, index) => [mark.from, mark.to, `[^${said[index]}]`]),
      ...planned.lines.map((line, index) => [line.from, line.to, listed.slice(index, index < last ? index + 1 : undefined).join("\n")]),
    ]);
  }

  //: An added footnote style's notes, as the footnotes its marks now point at. `dress` puts a note's words on.
  const noteLines = (planned, dress = (words) => words) =>
    (planned.notes || []).map((text, index) => `\n[^csl-${index + 1}]: ${dress(text, planned.marks[index])}\n`).join("");

  //: The last heading a reference list goes under, and the first line after the list that stands there now.
  function listAt(lines) {
    const masked = mask(lines.join("\n")).split("\n");
    const head = masked.findLastIndex((line) => HEADING.test(line));
    if (head < 0) return null;
    let end = head + 1;
    while (end < lines.length && (!lines[end].trim() || /^\d+\.\s/.test(lines[end]))) end += 1;
    return { head, end };
  }

  //: The properties without the style's name, which has done its work once the citations are written; none left, no block.
  function unnamed(text) {
    const block = /^---[ \t]*\n([\s\S]*?)^---[ \t]*(?:\n|$)/m.exec(text);
    if (!block || block.index) return text;
    const kept = block[1].replace(/^citations[ \t]*:.*\n/im, "");
    if (kept === block[1]) return text;
    const rest = text.slice(block[0].length);
    return kept.trim() ? `---\n${kept}---\n${rest}` : rest.replace(/^\n+/, "");
  }

  //: The heading a style's list goes under, as edits: another style's changed to its own, or a new one over the source
  //: lines that end the text (at its end when none do). Numbered notes need no heading: one with
  //: nothing under it but the sources goes.
  function headingEdits(text, wanted) {
    const { heading } = style(wanted);
    if (!plan(text)) return [];
    const lines = text.split("\n");
    const found = listAt(lines);
    const start = (row) => lines.slice(0, row).join("\n").length + (row ? 1 : 0);
    if (!heading) {
      const own = found && STYLES.some((one) => one.heading && one.heading === lines[found.head].replace(/^#+\s+/, ""));
      const row = own ? lines.findIndex((line, at) => at > found.head && line.trim()) : -1;
      return row > 0 && lines.slice(row).every((line) => !line.trim() || DEFINITION.test(line))
        ? [{ from: start(found.head), to: start(row), insert: "" }] : [];
    }
    if (found) {
      const [, marks, words] = /^(#+\s+)(.*)$/.exec(lines[found.head]);
      if (words === heading || !HEADINGS.includes(words)) return [];
      const from = start(found.head) + marks.length;
      return [{ from, to: from + words.length, insert: heading }];
    }
    let row = lines.length;
    while (row > 0 && (!lines[row - 1].trim() || /^\[@[^\]\s]+\]:/.test(lines[row - 1]))) row -= 1;
    while (row < lines.length && !lines[row].trim()) row += 1;
    if (row < lines.length) return [{ from: start(row), to: start(row), insert: `## ${heading}\n\n` }];
    const end = text.trimEnd().length;
    return [{ from: end, to: text.length, insert: `\n\n## ${heading}\n` }];
  }

  //: The source lines in the order the style lists them (by first citing, or by name; one nobody cites goes last), as edits.
  function orderEdits(text, wanted) {
    const planned = plan(text, wanted);
    if (!planned) return [];
    const order = planned.style === "numbers" ? [...numbers(text, planned).keys()] : planned.entries.map((one) => one.key);
    const rank = (line) => (order.includes(line.key) ? order.indexOf(line.key) : order.length);
    const sorted = [...planned.lines].sort((a, b) => rank(a) - rank(b));
    return planned.lines.flatMap((line, index) =>
      (sorted[index] === line ? [] : [{ from: line.from, to: line.to, insert: text.slice(sorted[index].from, sorted[index].to) }]));
  }

  //: Where a mark stands: a raised number follows the word and its full stop, words in brackets stand a space off and
  //: inside it. Changing between the two moves each mark, so the sentence reads right in both.
  function placeEdits(text, wanted) {
    const planned = plan(text, wanted);
    const raised = style(wanted).id === "numbers";
    if (!planned || raised === (styleOf(text).id === "numbers")) return [];
    return planned.marks.flatMap(({ from, to }) => {
      const before = text[from - 1] || "\n";
      const next = text[to] || "\n";
      if (raised) {
        if (before !== " " || !/\S/.test(text[from - 2] || " ")) return [];
        const stop = /[.,;:?!]/.test(next) && !/\S/.test(text[to + 1] || " ") ? next : "";
        return [{ from: from - 1, to: from, insert: stop }, ...(stop ? [{ from: to, to: to + 1, insert: "" }] : [])];
      }
      if (/[\s([{"'“‘\u2014–-]/.test(before)) return [];
      const ends = /[.,;:?!]/.test(before) && /\S/.test(text[from - 2] || " ") && /^(?:\s*$|\s+[^\p{Ll}\s])/u.test(text.slice(to, to + 3))
        || (/[,;:]/.test(before) && /\s/.test(next));
      return ends ? [{ from: from - 1, to: from, insert: " " }, { from: to, to, insert: before }] : [{ from, to: from, insert: " " }];
    });
  }

  //: Everything a document needs to read in a style: its list's heading, its marks where that style puts them, and its
  //: sources in that style's order.
  const styleEdits = (text, wanted) => [...headingEdits(text, wanted), ...placeEdits(text, wanted), ...orderEdits(text, wanted)]
    .sort((a, b) => a.from - b.from || a.to - b.to);

  //: The document with its citations written out, for a file no other program needs a key for (`for_export` in the twin). A Word
  //: file keeps them as fields too: `dress` is what it puts round a mark's words (`mark`), a note's and the list's.
  function written(text, dress = {}) {
    const body = unnamed(String(text || ""));
    const planned = plan(body, styleOf(text).id);
    if (!planned || planned.pending) return String(text || "");
    if (planned.style === "numbers") return asFileNotes(body, planned, dress.note);
    //: A footnote style's marks are notes, so a Word field stands in the note and not round its number.
    const said = (mark) => (dress.mark && !planned.notes ? dress.mark(mark) : mark.words);
    const edits = [...planned.marks.map((mark) => [mark.from, mark.to, mark.pad + said(mark)]), ...planned.lines.map((line) => [line.from, line.to, "\0"])];
    const lines = spliced(body, edits).split("\n").filter((line) => !line.includes("\0"));
    const entries = planned.entries.map((one) => one.text);
    const listed = (dress.list && entries.length ? dress.list(entries) : entries).join("\n\n");
    const notes = noteLines(planned, dress.cluster);
    //: A footnote style with no bibliography has notes and no list.
    if (!listed) return `${lines.join("\n").trimEnd()}\n${notes}`;
    const found = listAt(lines);
    if (!found) return `${lines.join("\n").trimEnd()}\n\n## ${planned.heading}\n\n${listed}\n${notes}`;
    const rest = lines.slice(found.end).join("\n").trimEnd();
    return `${lines.slice(0, found.head + 1).join("\n")}\n\n${listed}\n${rest ? `\n${rest}\n` : ""}${notes}`;
  }
  // CITE-ENGINE-END

  window.CiteEngine = {
    STYLES, HEADING, bracketed, entry, headingEdits, listAt, loose, mask, asNotes, noteLines, numbered, numbers, parse, person, place, plan, spliced, style, 
    styleEdits, styleOf, suffixed, write, written,
  };
})();
