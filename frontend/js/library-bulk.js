// library-bulk.js: Restore all in the Bin; and tags, a category and a property for the documents and files
// a Library selection holds (WORLD_CLASS_PLAN decision 65, L-world-class-392
// and 393). Lazy: the Documents and Media bars' ⋯ menus (library.js
// `libraryMetaMenu`) call the `libraryMeta` stand-in, which fetches this file.
// One request, one toast, one Undo, the shape the Notes bar has.

(() => {
  //: `kind` is "document" or "media"; `after` repaints the list once it is done.
  async function libraryMeta(action, kind, ids, after, bar) {
    if (action === "menu") return libraryMetaMenu(bar, kind, ids, after);
    ids = ids.map(Number).filter(Boolean);
    if (!ids.length) return;
    const noun = { document: "document", recording: "recording" }[kind] || "file";
    const write = async (body, label) => {
      let out;
      try {
        out = await apiJson("/library/meta/bulk", { method: "POST", body: JSON.stringify({ kind, ids, ...body }) });
      } catch (err) {
        toast(err.message || "That did not save.", true);
        return false;
      }
      const undo = async () => {
        await apiJson("/library/meta/restore", { method: "POST", body: JSON.stringify({ kind, items: out.before }) });
        await after?.();
      };
      const redo = async () => {
        await apiJson("/library/meta/bulk", { method: "POST", body: JSON.stringify({ kind, ids, ...body }) });
        await after?.();
      };
      await after?.();
      const left = out.skipped ? `, ${nounCount(out.skipped, "private item")} skipped while locked` : "";
      const text = `${label} on ${nounCount(out.changed, noun)}${left}`;
      const entry = pushUndo(text, undo, redo);
      toastAction(`${text}.`, "Undo", async () => {
        settleUndoFromToast(entry);
        await undo();
      });
      return true;
    };
    if (action === "tags") return libraryMetaTags(kind, ids, noun, write);
    if (action === "category") return libraryMetaCategory(write);
    if (action === "property") return libraryMetaProperty(write);
  }

  async function libraryMetaTags(kind, ids, noun, write) {
    //: `tagChangeSheet` (the dialog) lives with the tag manager.
    await ensureModule("tagManager");
    const have = await apiJson(`/library/meta?kind=${kind}&ids=${ids.join(",")}`).catch(() => ({ items: [] }));
    const held = new Map();
    for (const item of have.items) {
      for (const tag of item.tags) {
        const entry = held.get(tag.toLowerCase()) || { name: tag, count: 0 };
        entry.count += 1;
        held.set(tag.toLowerCase(), entry);
      }
    }
    const present = [...held.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
    tagChangeSheet({
      label: `Tags for ${nounCount(ids.length, noun)}`,
      sub: "Add tags to everything selected, take tags off it, or both. One Undo covers all of it.",
      name: "library-bulk-tags",
      empty: `None of these ${noun}s has a tag yet.`,
      total: ids.length,
      present,
      apply: (added, removed, message) => write({ add: added, remove: removed }, message),
    });
  }

  async function libraryMetaCategory(write) {
    //: A failed read says so (apiJson toasts) and opens nothing, rather than a sheet that offers no categories.
    const rows = await apiJson("/categories").catch(() => null);
    if (!rows) return;
    const names = rows.map((row) => row.name).sort((a, b) => a.localeCompare(b));
    openSheet({
      label: "Move to category",
      name: "library-bulk-category",
      build: (card, close) => {
        const list = document.createElement("div");
        list.className = "sheet-list";
        for (const name of names) {
          list.appendChild(sheetRow(categoryMark(name), name, async () => {
            close();
            await write({ category: name }, `Filed under ${name}`);
          }));
        }
        list.appendChild(sheetRow("ph ph-plus", "New category…", async () => {
          close();
          const name = await openCategoryLook();
          if (name) await write({ category: name }, `Filed under ${name}`);
        }));
        list.appendChild(sheetRow("ph ph-x", "No category", async () => {
          close();
          await write({ clear_category: true }, "Category cleared");
        }));
        card.appendChild(list);
      },
    });
  }

  async function libraryMetaProperty(write) {
    //: Asked again, with the words still there, until it saves or is left (L-general-3230).
    for (let typed = ""; ;) {
      typed = await promptDialog("name: value (no value removes it)", typed, {
        confirmLabel: "Set",
        check: (text) => (!text || /^\s*[^:\s][^:]*:/.test(text) ? "" : "Write it as name: value."),
      });
      if (!typed) return;
      const [name, value] = String(typed).split(/:(.*)/s).map((s) => (s || "").trim());
      if (await write({ property_name: name, property_value: value }, `${value ? "Set" : "Cleared"} ${name}`)) return;
    }
  }


  //: The ⋯ menu of a Documents or Media selection bar, built once, before Delete.
  function libraryMetaMenu(bar, kind, ids, after) {
    const end = bar?.querySelector(".library-contextbar-end");
    if (!end || end.querySelector(".menu-wrap")) return;
    const run = (action) => () => libraryMeta(action, kind, ids(), after);
    end.prepend(kebabMenu([
      { label: "ph:tag Tags…", run: run("tags"), group: "edit" },
      { label: "ph:folder-simple Move to category…", run: run("category"), group: "edit" },
      { label: "ph:list-dashes Set a property…", run: run("property"), group: "edit" },
      { label: "ph:stack Move to space…", run: () => moveThingsToSpace(kind, ids().map(Number).filter(Boolean), after), group: "edit" },
    ], `More for the selected ${kind === "media" ? "files" : "documents"}`));
  }

  //: **Everything out of the bin at once** (L-general-10606): one request and one Undo, however many wait there.
  async function restoreBin(redraw) {
    const send = (path, body) => apiJson(path, { method: "POST", ...(body && { body: JSON.stringify(body) }) });
    let last = await send("/bin/restore-all");
    redraw().catch(() => {});
    const { count, left, readings } = last;
    const said = [
      count ? `Restored ${nounCount(count, "item")}.` : "",
      left ? `${nounCount(left, "item")} couldn't be restored.` : "",
      //: One would take the place of the text its file has now.
      readings ? `${nounCount(readings, "reading")} ${readings === 1 ? "stays" : "stay"} in the bin: restore one from its own menu.` : "",
    ].filter(Boolean).join(" ");
    if (!count) {
      toast(said || "The bin is empty.", "info");
      return;
    }
    const turn = (path) => async () => {
      last = await send(path, last.moved);
      await redraw();
      if (last.kept) toast(`Kept ${nounCount(last.kept, "item")} you changed since.`, "info");
    };
    offerUndo(`Restored ${nounCount(count, "item")} from the bin`, said, turn("/bin/fill"), turn("/bin/restore-all"));
  }

  Object.assign(window, { libraryMeta, restoreBin });
})();
