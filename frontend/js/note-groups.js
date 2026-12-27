// Lazily loaded (LAZY_MODULES.noteGroups in lazy-entries.js): the sheets for groups of
// notes gathered by hand (L-world-class-172) and for a note's further
// categories (L-world-class-173), so they stay off the boot scripts' gzip
// budget (tests/test_static_compression.py).
//
//: A group is a set a person makes: no model files into it and no sort moves
//: a note out of it. It is filtered like a tag, as `group:"Name"` in the Notes
//: box (notes-list.js `matchesSearch`). A note's "also in" categories sit
//: beside the one the filer decides (`entries.category_id`); only a person
//: sets them (`PUT /entries/{id}/also-in`). Both are DESIGN.md's sheet recipe:
//: `openSheet` with `sheetRow`s, a check mark for what is on.

(() => {
  const groupQuery = (name) => `group:"${name.replace(/"/g, "")}"`;

  async function afterChange() {
    await loadEntries();
    renderSidebar();
  }

  //: The path of the group with this name now. Undo makes a deleted group again under another id, so a step from before
  //: the delete (its rename) finds it by name, which is its own: by id it answered "That group no longer exists."
  async function groupPath(name) {
    const group = (await apiJson("/groups")).find((g) => g.name === name);
    if (!group) throw new Error(`There is no group called ${name} now.`);
    return `/groups/${group.id}`;
  }

  //: The Notes box showing this group follows it: a rename left `group:"Old"` there, and the list empty under it.
  //: A deleted group's words go, since there is nothing they can name.
  function followGroup(from, to) {
    const said = groupQuery(from), typed = $("note-search").value;
    if (!typed.includes(said)) return;
    const next = typed.replace(said, () => (to ? groupQuery(to) : "")).trim();
    $("note-search").value = noteSearch = next;
    $("save-search")?.classList.toggle("hidden", !next);
  }

  //: Ask for a name, then make the group; the new group's id, or null.
  async function newGroup() {
    const name = await promptDialog("Name the new group", "", { confirmLabel: "Create" });
    if (!name || !name.trim()) return null;
    try {
      const made = await apiJson("/groups", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
      offerGroupUndo(`Made the group “${made.name}”`, { name: made.name, ids: [] }, true);
      return made;
    } catch (error) {
      toast(error.message, true);
      return null;
    }
  }

  //: **A group made or deleted is a step** (L-ui-modernisation-320: "everything
  //: should be undo or redoable"). `kept` is its name and members, which a
  //: delete answers with, so the way back is the same group with the same notes.
  function offerGroupUndo(message, kept, made) {
    const make = async () => {
      const again = await apiJson("/groups", { method: "POST", body: JSON.stringify({ name: kept.name }) });
      //: The route takes 2,000 ids at a time; a bigger group came back empty.
      for (let at = 0; at < kept.ids.length; at += 2000)
        await apiJson(`/groups/${again.id}/notes`, { method: "POST", body: JSON.stringify({ ids: kept.ids.slice(at, at + 2000) }) });
      await afterChange();
    };
    const drop = async () => {
      const gone = await apiJson(await groupPath(kept.name), { method: "DELETE" });
      kept.ids = gone.ids || [];
      followGroup(kept.name, "");
      await afterChange();
    };
    offerUndo(message, message, made ? drop : make, made ? make : drop);
  }

  //: Every group; a press opens that group's own sheet.
  async function listGroupsSheet() {
    const groups = await apiJson("/groups").catch(() => null);
    if (!groups) return;
    openSheet({
      label: "Groups",
      sub: groups.length ? "Notes you gathered by hand. No sorting moves a note out of one." : "Gather notes by hand: no sorting moves them. Add a note from its category menu.",
      name: "note-groups",
      build: (card, close) => {
        const list = document.createElement("div");
        list.className = "sheet-list";
        for (const group of groups) {
          list.appendChild(sheetRow("ph ph-folders", `${group.name} (${group.count})`, () => {
            close();
            openGroupSheet(group);
          }));
        }
        list.appendChild(sheetRow("ph ph-plus", "New group…", async () => {
          close();
          if (await newGroup()) listGroupsSheet();
        }));
        card.appendChild(list);
      },
    });
  }

  function openGroupSheet(group) {
    openSheet({
      label: group.name,
      name: "note-group",
      build: (card, close) => {
        const list = document.createElement("div");
        list.className = "sheet-list";
        list.append(
          sheetRow("ph ph-eye", `Show its ${nounCount(group.count, "note")}`, () => {
            close();
            filterNotesBy(groupQuery(group.name));
          }),
          sheetRow("ph ph-pencil-simple", "Rename…", async () => {
            close();
            const name = await promptDialog("Rename the group", group.name, { confirmLabel: "Rename", required: true });
            if (!name || !name.trim() || name.trim() === group.name) return;
            try {
              const before = group.name;
              const rename = (from, to) => async () => {
                const now = await apiJson(await groupPath(from), { method: "PATCH", body: JSON.stringify({ name: to }) });
                followGroup(from, now.name);
                await lazyScript("/js/saved-words.js");
                await savedWords.read();
                await afterChange();
              };
              const after = name.trim();
              await rename(before, after)();
              offerUndo("Renamed a group", `Renamed the group to “${after}”`, rename(after, before), rename(before, after));
            } catch (error) {
              toast(error.message, true);
            }
          }),
          sheetRow("ph ph-trash", "Delete the group", async () => {
            close();
            if (!(await confirmDialog(`Delete the group “${group.name}”? Its notes are kept.`, { confirmLabel: "Delete" }))) return;
            const gone = await apiJson(`/groups/${group.id}`, { method: "DELETE" }).catch((error) => toast(error.message, true));
            if (gone) followGroup(group.name, "");
            await afterChange();
            if (gone) offerGroupUndo(`Deleted the group “${group.name}”`, { name: group.name, ids: gone.ids || [] }, false);
          })
        );
        card.appendChild(list);
      },
    });
  }

  //: The groups a note is in: a press toggles it, and the sheet stays open.
  async function chooseNoteGroups(entry) {
    const groups = await apiJson("/groups").catch(() => null);
    if (!groups) return;
    const here = new Set(entry.groups || []);
    openSheet({
      label: "Add to a group",
      sub: groups.length ? "" : "No groups yet. Make one to gather notes by hand.",
      name: "note-groups-pick",
      onClose: () => afterChange(),
      build: (card, close) => {
        const list = document.createElement("div");
        list.className = "sheet-list";
        const toggle = async (group, row) => {
          const on = row !== null && here.has(group.name);
          const path = on ? `/groups/${group.id}/notes/remove` : `/groups/${group.id}/notes`;
          try {
            await apiJson(path, { method: "POST", body: JSON.stringify({ ids: [entry.id] }) });
          } catch (error) {
            toast(error.message, true);
            return;
          }
          if (on) here.delete(group.name);
          else here.add(group.name);
          if (!row) return;
          row.firstChild.className = here.has(group.name) ? "ph ph-check-square" : "ph ph-square";
          row.setAttribute("aria-pressed", String(here.has(group.name)));
        };
        const add = (group) => {
          const row = sheetRow(here.has(group.name) ? "ph ph-check-square" : "ph ph-square", group.name, () => toggle(group, row));
          row.setAttribute("aria-pressed", String(here.has(group.name)));
          list.insertBefore(row, list.lastChild);
        };
        list.appendChild(sheetRow("ph ph-plus", "New group…", async () => {
          const made = await newGroup();
          if (!made) return;
          await toggle(made, null);
          add(made);
        }));
        for (const group of groups) add(group);
        card.appendChild(list);
      },
    });
  }

  //: The categories a note is also in, besides the one it is filed under.
  function chooseAlsoCategories(entry) {
    const chosen = new Set(entry.also_in || []);
    openSheet({
      label: "Also file under",
      sub: `Filed under ${entry.category}. These are extra places it shows up; the sorting leaves them alone.`,
      name: "note-also-in",
      onClose: () => afterChange(),
      build: (card) => {
        const list = document.createElement("div");
        list.className = "sheet-list";
        const rows = new Map();
        const paint = (name) => {
          const row = rows.get(name);
          row.firstChild.className = chosen.has(name) ? "ph ph-check-square" : "ph ph-square";
          row.setAttribute("aria-pressed", String(chosen.has(name)));
        };
        const add = (name) => {
          const row = sheetRow("ph ph-square", name, () => save(name, !chosen.has(name)));
          row.lastChild.before(categoryMark(name));
          rows.set(name, row);
          paint(name);
          list.insertBefore(row, list.lastChild);
        };
        //: One at a time, and the ticks are what the notebook answered: a refused one (a ninth category) stayed ticked
        //: and every later press was refused with it, and "cooking" was drawn as a second Cooking.
        let last = Promise.resolve();
        const save = (name, on) => {
          if (on) chosen.add(name);
          else chosen.delete(name);
          if (rows.has(name)) paint(name);
          return (last = last.then(async () => {
            try {
              const got = await apiJson(`/entries/${entry.id}/also-in`, { method: "PUT", body: JSON.stringify({ categories: [...chosen] }) });
              for (const other of chosen) if (!got.also_in.includes(other)) chosen.delete(other);
              for (const kept of got.also_in) chosen.add(kept);
            } catch (error) {
              if (on) chosen.delete(name);
              else chosen.add(name);
              toast(error.message, true);
            }
            for (const kept of chosen) if (!rows.has(kept)) add(kept);
            rows.forEach((_, each) => paint(each));
          }));
        };
        list.appendChild(sheetRow("ph ph-plus", "New category…", async () => {
          const name = await promptDialog("Name the category", "", { confirmLabel: "Add", check: categoryNameProblem });
          if (name && name.trim() && !chosen.has(name.trim())) await save(name.trim(), true);
        }));
        const names = [...categoryMeta.keys()].filter((n) => n !== entry.category && n !== "Uncategorised");
        for (const name of [...new Set([...names, ...chosen])].sort((a, b) => a.localeCompare(b))) add(name);
        card.appendChild(list);
      },
    });
  }

  //: The one export (the shared scope's names are counted): the groups list
  //: with no arguments, or one note's sheet, `"groups"` or `"also"`.
  function openNoteGroupsSheet(entry, kind) {
    if (!entry) return listGroupsSheet();
    return kind === "also" ? chooseAlsoCategories(entry) : chooseNoteGroups(entry);
  }

  Object.assign(window, { openNoteGroupsSheet });
})();
