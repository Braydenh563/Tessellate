// sidebar-more.js: what the Notes sidebar folds. Categories named "Uni/Biology" are drawn under Uni (L-general-4622),
// and the Tags row opens to the tags most used (L-general-4620). In the `categories` bundle; `foldSide`
// (categories-panel.js) calls both after each draw of the list, before it takes the empty categories out.

(() => {
  const TAGS_SHOWN = 12;

  /** The names folded shut, kept across sessions. */
  const shut = () => new Set(prefs.json("sidebarNestShut", []));

  /** Every name `names` are nested under: a category of its own, or a first part at least two of them share ("AI/ML" on its own is just a name). */
  function parentsOf(names) {
    const own = new Set(names);
    const shared = new Map();
    for (const name of names) {
      const parts = name.split("/");
      for (let n = 1; n < parts.length; n += 1) {
        const above = parts.slice(0, n).join("/");
        if (above) shared.set(above, (shared.get(above) || 0) + 1);
      }
    }
    return new Set([...shared].filter(([name, n]) => own.has(name) || n > 1).map(([name]) => name));
  }

  /** The names in the order they are drawn, each with the parents it is under: `[{name, under: [...]}]`. */
  function nestOrder(names, parents, compare) {
    const all = [...new Set([...names, ...parents])];
    const under = (name) => [...parents].filter((above) => name.startsWith(`${above}/`)).sort((a, b) => a.length - b.length);
    const path = (row) => [...row.under, row.name];
    return all.map((name) => ({ name, under: under(name) })).sort((a, b) => {
      const [left, right] = [path(a), path(b)];
      const at = left.findIndex((part, i) => part !== right[i]);
      if (at < 0) return left.length - right.length;
      return right[at] === undefined ? 1 : compare(left[at], right[at]);
    });
  }

  function caret(li, open, words, flip) {
    li.setAttribute("aria-expanded", String(open));
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small icon-only sidebar-nest-toggle";
    button.tabIndex = -1;
    button.title = `${open ? "Hide" : "Show"} ${words}`;
    button.setAttribute("aria-label", button.title);
    setLabel(button, open ? "ph:caret-down" : "ph:caret-right");
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      flip();
    });
    li.querySelector(".category-name").after(button);
    //: The tree's own keys: Right opens a shut row, Left shuts an open one. Before the row's own Right, which goes to its menu.
    li.addEventListener("keydown", (event) => {
      if (event.target !== li || event.key !== (open ? "ArrowLeft" : "ArrowRight")) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      flip();
    }, true);
  }

  /** The list drawn again with the focus where it was: on the row `find` answers. */
  function again(find) {
    renderSidebar();
    find()?.focus();
  }

  const rowOf = (name) => [...$("category-list").children].find((li) => (li.dataset.category || li.dataset.nest) === name);

  function groupRow(name, count) {
    const li = drawSidebar.filterRow($("category-list"), name, count, activeCategory === name, `Every note in ${name}`, () => drawSidebar.pick(name));
    //: A family's own row is a category too, so it wears the category's mark, not a folder.
    li.querySelector(".category-name").prepend(categoryMark(name, "ph category-row-dot ph-lead"));
    li.dataset.nest = name;
    return li;
  }

  function nestCategories() {
    const ul = $("category-list");
    const rows = new Map([...ul.children].filter((li) => li.dataset.category).map((li) => [li.dataset.category, li]));
    const parents = parentsOf([...rows.keys()]);
    if (!parents.size) return;
    const inside = (name) => allEntries.filter((entry) => noteListed(entry) && inCategory(entry, name)).length;
    const closed = shut();
    const last = [...ul.children].find((li) => li.querySelector(".category-row-dot") && !li.dataset.category);
    for (const { name, under } of nestOrder([...rows.keys()], parents, compareCategoryNames)) {
      const li = rows.get(name) || groupRow(name, 0);
      ul.append(li);
      const above = under[under.length - 1];
      if (above) {
        li.classList.add("category-nested");
        li.style.setProperty("--nest", Math.min(under.length, 4));
        li.setAttribute("aria-level", String(under.length + 1));
        const words = li.querySelector(".category-name");
        words.lastChild.textContent = name.slice(above.length + 1);
      }
      if (parents.has(name)) {
        li.querySelector(".count").textContent = inside(name);
        caret(li, !closed.has(name), `the categories in ${name}`, () => {
          const next = shut();
          if (!next.delete(name)) next.add(name);
          prefs.set("sidebarNestShut", JSON.stringify([...next]));
          again(() => rowOf(name));
        });
      }
      li.tabIndex = -1;
      //: The one chosen is never folded out of sight.
      if (li.getAttribute("aria-current") !== "true" && under.some((parent) => closed.has(parent))) li.remove();
    }
    if (last) ul.append(last);
  }

  /** The tags on the listed notes, most used first; one with others nested under it counts them, as its filter finds them. */
  function mostUsedTags() {
    const counts = new Map();
    for (const entry of allEntries) {
      if (!noteListed(entry)) continue;
      const held = new Set();
      for (const tag of entry.tags || []) {
        const parts = tag.split("/");
        parts.forEach((_, i) => held.add(parts.slice(0, i + 1).join("/")));
      }
      for (const tag of held) if (tag) counts.set(tag, (counts.get(tag) || 0) + 1);
    }
    return [...counts].sort((a, b) => b[1] - a[1] || compareCategoryNames(a[0], b[0])).slice(0, TAGS_SHOWN);
  }

  const tagsRow = () => $("category-list").querySelector('[data-row="tags"]');

  /** The Tags row's press: its tags under it, or away again. */
  function sidebarTags() {
    prefs.set("sidebarTagsOpen", prefs.bool("sidebarTagsOpen", false) ? "0" : "1");
    again(tagsRow);
  }

  function tagRows() {
    const head = tagsRow();
    if (!head) return;
    const open = prefs.bool("sidebarTagsOpen", false);
    caret(head, open, "your most used tags", sidebarTags);
    if (!open) return;
    const ul = $("category-list");
    const rows = mostUsedTags().map(([tag, count]) => {
      const query = /\s/.test(tag) ? `tag:"${tag}"` : `tag:${tag}`;
      //: One choice among the rows: a category pressed next takes the tag out of the box, as it does Meetings.
      if (!drawSidebar.queries.includes(query)) drawSidebar.queries.push(query);
      const current = noteSearch === query && !draftsOnly && !favouritesOnly;
      if (current) for (const li of ul.querySelectorAll('[aria-current="true"]')) {
        li.classList.remove("active");
        li.removeAttribute("aria-current");
      }
      return drawSidebar.filterRow(ul, `ph:hash ${tag}`, count, current, `Every note tagged ${tag}`, () => filterNotesByTag(tag));
    });
    rows.push(drawSidebar.sheetRow(ul, "ph:sliders-horizontal Manage tags…", "Every tag: rename, merge or remove it", () => openTagsSheet()));
    for (const li of rows) {
      li.classList.add("category-nested");
      li.style.setProperty("--nest", 1);
      li.setAttribute("aria-level", "2");
      li.tabIndex = -1;
    }
    head.after(...rows);
  }

  /** The sort menu's Properties: a way to order the notes by each one some note has (L-general-4637). */
  function propertySorts() {
    const select = $("note-sort");
    if (!select) return;
    const names = new Map(allEntries.flatMap((entry) => Object.keys(entry.properties || {})).map((name) => [name.toLowerCase(), name]));
    const chosen = select.value;
    if (chosen.startsWith("prop:") && !names.has(chosen.slice(5))) names.set(chosen.slice(5), chosen.slice(5));
    const sorted = [...names].sort((a, b) => compareCategoryNames(a[1], b[1]));
    const drawn = JSON.stringify(sorted);
    if (select.dataset.properties === drawn) return;
    select.dataset.properties = drawn;
    for (const old of select.querySelectorAll('optgroup, option[value^="prop:"]')) old.remove();
    if (sorted.length) {
      const group = Object.assign(document.createElement("optgroup"), { label: "By property" });
      group.append(...sorted.map(([low, name]) => new Option(name, `prop:${low}`)));
      select.append(group);
    }
    select.value = chosen;
  }

  function sidebarNest() {
    nestCategories();
    tagRows();
    propertySorts();
  }

  sidebarTags.nest = sidebarNest;
  Object.assign(window, { sidebarTags });
})();
