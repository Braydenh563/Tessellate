// filed.js: what anything but a note is filed under, drawn and changed one way for every kind (L-general-4609, 4613,
// 4617): the words on its card, the rows of its menu, the filter of a list's bar, and the line of chips under a
// document's title and in the viewer's Details. A `row` is what `library_meta.shown` (repo) sends: `tags`, `category`
// and `properties`; `kind` is one of `library_meta.MODELS`. The sheets themselves are library-bulk.js's, which a
// selection uses too, and the move to a space is batch-space.js's. In the `library` bundle, which draws the lists;
// the viewer reaches it through the `filedLine` stand-in.

(() => {
  const tagWords = (row) => (row.tags || []).map((tag) => `#${tag}`);

  /** "Travel · #holiday #beach", or "" for a row filed under nothing. */
  const filedWords = (row) => [row.category, tagWords(row).join(" ")].filter(Boolean).join(" · ");

  /** Whether a list's search box, holding `needle` in lower case, finds this row by what it is filed under. */
  const filedHas = (row, needle) =>
    [row.category || "", ...tagWords(row), ...Object.entries(row.properties || {}).map(([name, value]) => `${name}: ${value}`)].some((words) => words.toLowerCase().includes(needle));

  /** The menu rows of one thing: its tags, category and property, and the space it is in. A saved link has tags of its own, so it has the last alone. */
  function filedMenu(kind, id, after) {
    const move = { label: "ph:stack Move to space…", title: "Move this to another space", run: () => moveThingsToSpace(kind, [id], after) };
    if (kind === "bookmark") return [move];
    const run = (action) => () => libraryMeta(action, kind, [id], after);
    return [{
      label: "ph:tag Tags, category and space",
      items: [
        { label: "ph:tag Tags…", run: run("tags") },
        { label: "ph:folder-simple Move to category…", run: run("category") },
        { label: "ph:list-dashes Set a property…", run: run("property") },
        //: A note's own file is in its note's space, wherever that is.
        ...(kind === "attachment" ? [] : [move]),
      ],
    }];
  }

  //: `cat:` and `tag:` keep a tag and a category of one name apart.
  const filedKeys = (row) => [row.category && `cat:${row.category.toLowerCase()}`, ...(row.tags || []).map((tag) => `tag:${tag.toLowerCase()}`)].filter(Boolean);

  /**
   * A list's "filed under" select, filled from the rows the list holds, keeping what is chosen while it is still there.
   * Answers the test the list filters with.
   */
  function filedFilter(select, rows) {
    if (!select) return () => true;
    const names = { cat: new Map(), tag: new Map() };
    const count = (map, name) => {
      const held = map.get(name.toLowerCase()) || { name, n: 0 };
      held.n += 1;
      map.set(name.toLowerCase(), held);
    };
    for (const row of rows) {
      if (row.category) count(names.cat, row.category);
      for (const tag of new Set(row.tags || [])) count(names.tag, tag);
    }
    const chosen = select.value;
    const key = JSON.stringify([...names.cat.values(), ...names.tag.values()]);
    if (select.dataset.drawn !== key) {
      const option = (value, words) => Object.assign(document.createElement("option"), { value, textContent: words });
      const group = (label, prefix, map, mark) => {
        if (!map.size) return [];
        const box = Object.assign(document.createElement("optgroup"), { label });
        const sorted = [...map].sort(([, a], [, b]) => a.name.localeCompare(b.name));
        box.append(...sorted.map(([low, held]) => option(`${prefix}:${low}`, `${mark}${held.name} (${held.n})`)));
        return [box];
      };
      select.replaceChildren(option("all", "Any tag or category"), ...group("Categories", "cat", names.cat, ""), ...group("Tags", "tag", names.tag, "#"), option("none", "Not filed yet"));
      select.dataset.drawn = key;
      select.value = [...select.options].some((o) => o.value === chosen) ? chosen : "all";
    }
    const wanted = select.value;
    if (wanted === "all") return () => true;
    return wanted === "none" ? (row) => !filedKeys(row).length : (row) => filedKeys(row).includes(wanted);
  }

  /** Everything filed under a tag, whatever kind it is: the finder, which reads all of them. */
  const showFiled = (field, value) => openFinder(`${field}:${/\s/.test(value) ? `"${value}"` : value}`);

  /**
   * One thing's own line of chips in `host`: its category, its tags and its properties, each a way to everything that
   * shares it, and the button that changes them. `quiet` leaves the line out until there is something on it (its menu
   * then holds the way in). Drawn again in place after each change; `after` tells the caller.
   */
  async function filedLine(host, kind, id, { quiet = false, after = null } = {}) {
    if (!host) return;
    const key = (host.dataset.filed = `${kind}:${id}`);
    const read = await apiJson(`/library/meta?kind=${kind}&ids=${id}`, { silent: true }).catch(() => null);
    if (host.dataset.filed !== key) return;
    const row = read?.items?.[0];
    const props = Object.entries(row?.properties || {});
    host.classList.add("row", "filed-line");
    host.classList.toggle("hidden", !row || (quiet && !filedWords(row) && !props.length));
    if (!row) return host.replaceChildren();
    const again = async () => {
      if (host.isConnected) await filedLine(host, kind, id, { quiet, after });
      await after?.();
    };
    const go = (words, extra, title, field, value) => {
      const el = chip(words, extra, () => showFiled(field, value));
      el.title = title;
      return el;
    };
    const menu = kebabMenu(filedMenu(kind, id, again)[0].items, "Tags, category and space");
    //: With nothing on the line a lone ⋯ said nothing of what it adds, so the button says it.
    if (!filedWords(row) && !props.length) {
      const opener = menu.firstElementChild;
      opener.classList.remove("icon-only", "kebab-opener");
      opener.classList.add("ghost");
      setLabel(opener, "ph:tag Add a tag or category");
      opener.removeAttribute("aria-label");
    }
    host.replaceChildren(
      ...(row.category ? [go(`ph:folder-simple ${row.category}`, "", `Show everything in ${row.category}`, "cat", row.category)] : []),
      ...row.tags.map((tag) => go(`#${tag}`, "tag", `Show everything tagged ${tag}`, "tag", tag)),
      ...props.map(([name, value]) => go(`${name}: ${value}`, "", `Show everything with this ${name}`, name, value)),
      menu
    );
  }

  filedFilter.has = filedHas;
  filedLine.words = filedWords;
  filedLine.menu = filedMenu;
  filedLine.filter = filedFilter;
  window.filedLine = filedLine;
})();
