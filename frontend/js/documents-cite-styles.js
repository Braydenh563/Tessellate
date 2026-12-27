// documents-cite-styles.js: the citation styles a person added (a .csl file each), run by citeproc-js. The notebook keeps
// the files (`/citation-styles`); this asks for them, turns each source line into the facts the processor reads, and
// gives cite-engine.js the same answer a built-in style does, so Read, Edit, print, Word and a file need no second path.
//
// Fetched when an added style is wanted or one is being picked; the processor itself only when a style is run.
(() => {
  const Engine = window.CiteEngine;

  // CITE-STYLES-BEGIN
  const LOCATORS = [
    ["page", /^(?:pp?\.?|pages?)\s*(?=\d)/i],
    ["chapter", /^(?:ch(?:ap(?:ter)?)?\.?)\s*/i],
    ["section", /^(?:§|sec(?:tion)?\.?)\s*/i],
    ["paragraph", /^(?:¶|para(?:graph)?\.?)\s*/i],
    ["figure", /^(?:fig(?:ure)?\.?)\s*/i],
  ];

  //: "p. 12" as the processor's label and number; a bare number is a page, and anything else is kept after the source.
  function located(locator) {
    const said = String(locator || "").trim();
    if (!said) return {};
    for (const [label, pattern] of LOCATORS) if (pattern.test(said)) return { label, locator: said.replace(pattern, "") };
    return /^\d/.test(said) ? { label: "page", locator: said } : { suffix: `, ${said}` };
  }

  const dated = (date) => (date ? { "date-parts": [date.split("-").map(Number)] } : undefined);
  const named = (name) => {
    const one = Engine.person(name);
    const [given, suffix] = Engine.suffixed(one.given);
    return given ? { family: one.family, given, ...(suffix && { suffix }) } : { literal: one.family };
  };
  const clean = (text) => String(text || "").replace(/\*/g, "");

  const doiIn = (url) => /\/\/(?:dx\.)?doi\.org\/(.+)$/i.exec(url || "")?.[1];

  //: What kind of thing a source is, from the line's own shape.
  function kind(facts, numbers) {
    if (!facts.part) return facts.url && !doiIn(facts.url) ? "webpage" : "book";
    if (numbers?.volume) return "article-journal";
    return !numbers && /-/.test(facts.date) ? "article-newspaper" : "chapter";
  }

  //: A line typed some other way: its words are the title, with whatever author, year and address can be read.
  function loosely(key, facts) {
    const url = /https?:\/\/[^\s<>)\]]+/.exec(facts.typed)?.[0];
    return { id: key, author: facts.authors.map(named), issued: dated(facts.date), type: url ? "webpage" : "document", title: clean(facts.title), URL: url };
  }

  //: The `12(3), 4-9` part of a line, or its edition; anything else is kept as the item's number.
  function detailed(facts, numbers) {
    if (numbers) return { volume: numbers.volume || undefined, issue: numbers.issue || undefined, page: numbers.pages?.replace(/–/g, "-") || undefined };
    const edition = /^(\d+)(?:st|nd|rd|th) ed\.?$/i.exec(facts.detail || "");
    return edition ? { edition: edition[1] } : { number: clean(facts.detail) || undefined };
  }

  //: One source line's facts as the processor's item.
  function item(key, facts) {
    if (facts.typed) return loosely(key, facts);
    const numbers = facts.detail ? Engine.numbered(facts.detail) : null;
    const type = kind(facts, numbers);
    const doi = doiIn(facts.url);
    return {
      id: key, type, title: clean(facts.title), author: facts.authors.map(named), issued: dated(facts.date), accessed: dated(facts.read),
      DOI: doi, URL: doi ? undefined : facts.url || undefined,
      [type === "book" ? "publisher" : "container-title"]: clean(facts.where) || undefined,
      ...detailed(facts, numbers),
    };
  }

  const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
  const decoded = (text) => text.replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (all, code) => {
    if (code[0] !== "#") return ENTITIES[code.toLowerCase()] ?? all;
    const at = /^#x/i.test(code) ? parseInt(code.slice(2), 16) : Number(code.slice(1));
    return at <= 0x10ffff ? String.fromCodePoint(at) : all;
  });

  //: The processor's HTML as this app's Markdown: italics, bold, raised and lowered text kept, every other tag dropped.
  //: A style turns italics off inside an italic title, so what is in force is followed rather than each tag.
  function markdown(html) {
    const stack = [{ tag: "", italic: false, bold: false, raise: "" }];
    const runs = [];
    for (const piece of String(html).replace(/<\/div>\s*<div class="csl-right-inline">/g, " ").replace(/\s*\n\s*/g, " ").split(/(<[^<>]*>)/)) {
      const tag = /^<(\/?)([a-z0-9]+)([^<>]*)>$/i.exec(piece);
      if (tag) {
        const [, end, name, rest] = tag;
        if (end) {
          const at = stack.map((one) => one.tag).lastIndexOf(name.toLowerCase());
          if (at > 0) stack.length = at;
          continue;
        }
        if (rest.endsWith("/")) continue;
        const now = { ...stack[stack.length - 1], tag: name.toLowerCase() };
        if (now.tag === "i" || /font-style:\s*(?:italic|oblique)/.test(rest)) now.italic = true;
        if (/font-style:\s*normal/.test(rest)) now.italic = false;
        if (now.tag === "b" || /font-weight:\s*bold/.test(rest)) now.bold = true;
        if (/font-weight:\s*normal/.test(rest)) now.bold = false;
        if (now.tag === "sup" || now.tag === "sub") now.raise = now.tag;
        stack.push(now);
        continue;
      }
      if (!piece) continue;
      const { italic, bold, raise } = stack[stack.length - 1];
      const last = runs[runs.length - 1];
      const text = decoded(piece).replace(/\*/g, "");
      if (last && last.italic === italic && last.bold === bold && last.raise === raise) last.text += text;
      else runs.push({ italic, bold, raise, text });
    }
    return runs.map(({ italic, bold, raise, text }) => {
      const [, before, words, after] = /^(\s*)([\s\S]*?)(\s*)$/.exec(text);
      let said = words;
      if (!said) return text;
      if (raise) said = `<${raise}>${said}</${raise}>`;
      if (italic) said = `*${said}*`;
      if (bold) said = `**${said}**`;
      return before + said + after;
    }).join("").trim();
  }

  //: Addresses as this app's lines write them, so a file opens them in any editor.
  const addressed = (text) => text.replace(/(?<![<(])https?:\/\/[^\s<>]+[^\s<>.,;:)\]]/g, "<$&>");

  //: One added style, ready to write. Throws when the processor cannot run it.
  function writerOf(library, csl, locales, heading) {
    let items = new Map();
    const engine = new library.Engine({ retrieveLocale: (lang) => locales[lang] || locales["en-US"], retrieveItem: (id) => items.get(id) }, csl);
    engine.setOutputFormat("html");
    const note = engine.opt.xclass === "note";
    //: The last few answers by what was asked: a document, and each list of chosen sources in it, are asked in turn.
    const answers = new Map();
    //: The citations the processor holds, in the text's order: its id, how it was asked, its words. One key pressed
    //: changes one of them, and a whole rebuild of 240 took over a second in a footnote style (L-documents-10102).
    let held = null;
    let made = 0;
    //: The list last written, and the sources it was written for in the order they are first cited: nothing else is in it.
    let bibliography = { asked: "", entries: [] };

    //: Every citation's words. Where one run of a few changed, only those are asked again, and what they change with them.
    function clustered(clusters) {
      //: Let go until the work is done, so a style that fails half way starts whole the next time.
      const kept = held;
      held = null;
      const asked = clusters.map((one) => JSON.stringify(one.citationItems));
      const facts = (key) => JSON.stringify(items.get(key));
      const same = kept && [...kept.facts].every(([key, said]) => !items.has(key) || facts(key) === said);
      let first = 0;
      let last = 0;
      const was = (back) => kept.list[kept.list.length - 1 - back].asked;
      if (same) {
        while (first < asked.length && first < kept.list.length && kept.list[first].asked === asked[first]) first += 1;
        while (last < asked.length - first && last < kept.list.length - first && was(last) === asked[asked.length - 1 - last]) last += 1;
      }
      const list = clusters.map((one, index) => {
        const before = kept && (index < first ? kept.list[index] : index >= asked.length - last ? kept.list[kept.list.length - asked.length + index] : null);
        return { id: before ? before.id : `c${(made += 1)}`, asked: asked[index], words: before ? before.words : "" };
      });
      const changed = asked.length - first - last;
      clusters.forEach((one, index) => (one.citationID = list[index].id));
      const at = (index) => [list[index].id, clusters[index].properties.noteIndex];
      if (!same || !changed || changed > 8) {
        //: An item is remembered by the processor until it is let go. (With nothing changed, a citation went away.)
        engine.updateItems([]);
        engine.rebuildProcessorState(clusters, "html").forEach(([, , words], index) => (list[index].words = markdown(words)));
      } else {
        const by = new Map(list.map((one) => [one.id, one]));
        //: Only the citations it already holds may stand after the one being written.
        const after = clusters.slice(asked.length - last).map((_one, index) => at(asked.length - last + index));
        for (let index = first; index < first + changed; index += 1) {
          const before = clusters.slice(0, index).map((_one, i) => at(i));
          for (const [, words, id] of engine.processCitationCluster(clusters[index], before, after)[1]) if (by.has(id)) by.get(id).words = markdown(words);
        }
      }
      held = { list, facts: new Map([...items.keys()].map((key) => [key, facts(key)])) };
      return list.map((one) => one.words);
    }

    function run(groups, sources, listed) {
      items = new Map(listed.map((key) => [key, item(key, sources.get(key).facts)]));
      for (const group of groups) for (const mark of group.marks) if (!items.has(mark.key)) items.set(mark.key, item(mark.key, sources.get(mark.key).facts));
      const clusters = groups.map((group, index) => ({
        citationItems: group.marks.map((mark) => ({ id: mark.key, ...located(mark.locator), "suppress-author": mark.quiet || undefined })),
        properties: { noteIndex: note ? index + 1 : 0 },
      }));
      const signature = JSON.stringify([[...items.values()], clusters]);
      if (answers.has(signature)) return answers.get(signature);
      if (!clusters.length) held = null;
      const said = clusters.length ? clustered(clusters) : [];
      const listing = JSON.stringify([[...items.values()], [...new Set(groups.flatMap((group) => group.marks.map((mark) => mark.key)))]]);
      if (listing !== bibliography.asked) {
        if (!clusters.length) {
          engine.updateItems([]);
          engine.updateItems(listed);
        }
        const list = engine.makeBibliography();
        bibliography = {
          asked: listing,
          entries: (list ? list[1] : []).map((html, index) => ({ key: list[0].entry_ids[index][0], text: addressed(markdown(html)) })),
        };
      }
      const { entries } = bibliography;
      if (answers.size >= 8) answers.delete(answers.keys().next().value);
      answers.set(signature, { said, entries });
      return answers.get(signature);
    }

    //: A style with no bibliography (some footnote styles) has no list, so it is given no heading either.
    return {
      heading: engine.bibliography.tokens.length ? heading : "",
      note,
      write({ groups, sources, listed }) {
        const { said, entries: list } = run(groups, sources, listed);
        const entries = list.map((one) => ({ ...one, kept: sources.get(one.key)?.facts.kept || "" }));
        groups.forEach((group, index) => {
          const words = said[index] || "";
          group.said = words ? [{ key: group.marks[0].key, text: note ? `<sup>${index + 1}</sup>` : words }] : [];
          group.words = note ? `[^csl-${index + 1}]` : words;
          group.whole = true;
        });
        return { heading: entries.length ? heading : "", entries, notes: note ? said : null };
      },
    };
  }
  // CITE-STYLES-END

  const PROCESSOR = "/vendor/citeproc/citeproc.min.js";
  const writers = new Map(); // slug -> writer, or null when it cannot be run
  const wanted = new Map(); // slug -> the fetch in hand
  let list = null;
  let listing = null;
  let locales = null;

  const read = async (path, options) => (await api(path, { silent: true, ...options })).json();

  //: Every added style's name, without its file.
  function load(again = false) {
    if (again) [list, listing] = [null, null];
    listing ||= read("/citation-styles").then((found) => (list = found), () => (listing = null));
    return listing;
  }

  async function processor() {
    if (!(await lazyScript(PROCESSOR))) throw new Error("The citation processor could not be loaded.");
    locales ||= Promise.all(["en-US", "en-GB"].map(async (lang) => {
      const response = await api(`/vendor/citeproc/locales-${lang}.xml`, { silent: true });
      return [lang, await response.text()];
    })).then(Object.fromEntries, (error) => {
      locales = null;
      throw error;
    });
    return locales;
  }

  const headingOf = (one) => (one.note ? "Bibliography" : "References");

  //: The style run and ready: its writer, or null when it cannot be had. A failed fetch is tried again next time.
  function want(slug) {
    if (writers.has(slug)) return Promise.resolve(writers.get(slug));
    if (!wanted.has(slug)) {
      wanted.set(slug, (async () => {
        await load();
        const one = list?.find((each) => each.slug === slug);
        if (!one) return null;
        const [{ csl }, words] = await Promise.all([read(`/citation-styles/${encodeURIComponent(slug)}`), processor()]);
        try {
          writers.set(slug, writerOf(window.CSL, csl, words, headingOf(one)));
        } catch (error) {
          console.warn("A citation style could not be run.", error);
          writers.set(slug, null);
        }
        return writers.get(slug);
      })().catch(() => null).finally(() => wanted.delete(slug)));
    }
    return wanted.get(slug);
  }

  //: What cite-engine.js asks: the writer, undefined while it is fetched (the page is drawn again when it lands), or
  //: null when the notebook holds no style of that name that runs.
  Engine.custom = (slug) => {
    if (writers.has(slug)) {
      const writer = writers.get(slug);
      return writer && safely(writer);
    }
    if (list && !list.some((one) => one.slug === slug)) return null;
    const gone = () => list && !list.some((one) => one.slug === slug);
    if (!wanted.has(slug)) void want(slug).then((writer) => (writer || gone() || writers.has(slug)) && docCite.redraw());
    return undefined;
  };

  //: A style that fails on some source is left out from then on, not thrown out of the middle of a render.
  const safely = (writer) => ({
    ...writer,
    write(given) {
      try {
        return writer.write(given);
      } catch (error) {
        console.warn("A citation style could not be run.", error);
        for (const group of given.groups) Object.assign(group, { said: [], words: "" });
        const numbered = (key) => ({ key, text: Engine.entry(given.sources.get(key).facts, "numbers"), kept: "" });
        return { heading: "", entries: given.listed.map(numbered), notes: null };
      }
    },
  });

  Engine.customName = (slug) => {
    const one = list?.find((each) => each.slug === slug);
    return one ? { name: one.title, heading: writers.get(slug)?.heading ?? headingOf(one) } : null;
  };

  function forget(slug) {
    writers.delete(slug);
    return load(true).then(() => docCite.redraw());
  }

  //: A file chosen in the picker: kept, run once to see that it can be, and taken back out when it cannot.
  //: `pages` puts the document it was picked for back to its own style, and on to this one again.
  async function add(file, pages) {
    const most = prefs.limits.style_file_mb;
    if (file.size > most * 1024 * 1024) return void toast(`That file is larger than ${most} MB. A citation style is far smaller.`, "info");
    const csl = await file.text();
    let made;
    try {
      made = await read("/citation-styles", { method: "POST", body: JSON.stringify({ csl }) });
    } catch (error) {
      return void toast(error.message || "That file could not be added.", "info");
    }
    await load(true);
    writers.delete(made.slug);
    const writer = await want(made.slug);
    let runs = Boolean(writer);
    try {
      writer?.write(trial());
    } catch {
      runs = false;
    }
    if (!runs) {
      if (!made.already) await api(`/citation-styles/${encodeURIComponent(made.slug)}`, { method: "DELETE" });
      await forget(made.slug);
      return void toast("That style could not be run, so it was not added.", "info");
    }
    if (made.already) toast(`${made.title} is already in your styles.`);
    else {
      offerUndo("Add a citation style", `Added ${made.title}.`,
        () => (pages?.back(made.slug), dropStyle(made.slug)),
        () => putStyle(csl, made.slug).then(() => pages?.again(made.slug)));
    }
    return made.slug;
  }

  //: A made-up source of each kind, cited, for trying a style that has just arrived.
  function trial() {
    const article = 'Lee, Kim; Ito, Ren (2020). "Short naps". In Sleep, 12(3), 44-59. <http://localhost/short-naps>.';
    const lines = [article, 'Okri, Ben (2015-06-02). "One life". Penguin.'];
    const sources = new Map(lines.map((line, index) => [`k${index}`, { key: `k${index}`, facts: Engine.parse(line) }]));
    const groups = [{ marks: [{ key: "k0", locator: "p. 4" }] }, { marks: [{ key: "k1" }, { key: "k0", quiet: true }] }];
    return { sources, listed: [...sources.keys()], groups };
  }

  const documentsSaid = (count) => (count === 1 ? "1 document uses it" : `${count} documents use it`);

  async function dropStyle(slug) {
    await api(`/citation-styles/${encodeURIComponent(slug)}`, { method: "DELETE" });
    await forget(slug);
  }
  async function putStyle(csl, slug) {
    await api("/citation-styles", { method: "POST", body: JSON.stringify({ csl }) });
    await forget(slug);
  }

  //: Removed after a confirm that says who uses it; the Undo adds the same file back under the same name.
  async function remove(slug) {
    const path = `/citation-styles/${encodeURIComponent(slug)}`;
    const kept = await read(path);
    const uses = kept.used_by ? `${documentsSaid(kept.used_by)}. Their citations will show as numbered notes.` : "No document uses it.";
    if (!(await confirmDialog(`Remove ${kept.title}? ${uses}`, { confirmLabel: "Remove" }))) return false;
    await dropStyle(slug);
    offerUndo("Remove a citation style", `Removed ${kept.title}.`, () => putStyle(kept.csl, slug), () => dropStyle(slug));
    return true;
  }

  window.docCiteStyles = { add, list: () => list || [], load, remove, want };
})();
