// settings-controls-adapt.js: Settings, What it knows about you: what it learned from you, one list per source from GET /adapt (L-world-class-2074), and forgetting everything (L-ui-modernisation-2868).
// The group draws whatever the backend registry (ai/adapt.py) holds, so a new learned source needs no code here. Wrapped, sharing `window.SettingsControlsKit` (`SC`), after settings-controls-learned.js in the `settingsControls` bundle.

(() => {
  const SC = window.SettingsControlsKit;

  //: One change with its Undo and Redo (the page's undo stack): `send` makes the request and returns the server's undo token.
  //: Undo asks the server to put it back; Redo repeats the request.
  async function adaptChange(label, method, path, body, redraw, then) {
    const send = () => apiJson(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) });
    //: The home page asks again for what it has learned, after an Undo or a Redo as well.
    const show = async () => {
      dashLayout.home?.forget();
      await redraw();
    };
    let token;
    try {
      token = (await send()).undo;
    } catch (error) {
      return adaptSay(error);
    }
    await show();
    then?.();
    const undo = async () => {
      if (token) await api(`/adapt/undo/${encodeURIComponent(token)}`, { method: "POST" });
      await show();
      then?.();
    };
    const redo = async () => {
      token = (await send()).undo;
      await show();
      then?.();
    };
    //: What was forgotten says so with an Undo to press: Settings covers the bar the other Undo is on.
    if (method === "DELETE" || path.endsWith("/reset")) offerUndo(label, `${label}.`, undo, redo);
    else pushUndo(label, undo, redo);
  }

  //: A redraw replaces every row and field, so focus fell to <body>. It goes back to the row's menu, else the row
  //: now in its place (`at`), else the add box (where it goes after Add: no row is named), else the source's heading.
  function adaptRefocus(sourceId, itemId, at) {
    const group = [$("adapt-sources"), $("told-style")].map((host) => host?.querySelector(`[data-source="${CSS.escape(sourceId)}"]`)).find(Boolean);
    if (!group) return;
    const rows = [...group.querySelectorAll(".adapt-item")];
    const row = rows.find((li) => li.dataset.item === itemId) || rows[Math.min(at, rows.length - 1)];
    const target = row?.querySelector(".kebab-opener") || group.querySelector(".adapt-add input, .adapt-add select");
    const head = !target && group.querySelector("h4");
    if (head) head.tabIndex = -1;
    (target || head)?.focus();
  }

  //: Draws one item: its words, its why, and a menu with Edit and Remove where the source allows them.
  function adaptItem(source, item, redraw, at) {
    const li = document.createElement("li");
    li.className = "entry-item adapt-item";
    li.dataset.item = String(item.id);
    const back = () => adaptRefocus(source.id, li.dataset.item, at);
    const words = document.createElement("p");
    words.className = "adapt-text";
    words.textContent = item.text;
    const why = document.createElement("p");
    why.className = "muted adapt-why";
    why.textContent = item.why;
    const menuRows = [];
    const path = `/adapt/${encodeURIComponent(source.id)}/${encodeURIComponent(item.id)}`;
    for (const [way, step, icon] of [["more", 1, "ph:plus"], ["less", -1, "ph:minus"]]) {
      if (!item[way]) continue;
      menuRows.push({
        label: `${icon} ${item[way]}`,
        title: item[way],
        run: () => adaptChange("Adjust what it learned", "POST", `${path}/adjust`, { step }, redraw, back),
      });
    }
    if (source.can_edit) {
      menuRows.push({ label: "ph:pencil-simple Edit", title: "Change these words", run: () => adaptEditing(li, words, item, path, redraw, back) });
    }
    if (source.can_remove) {
      menuRows.push({
        label: "ph:trash Forget",
        title: "Forget this one",
        run: () => adaptChange("Forgot what it learned", "DELETE", path, null, redraw, back),
      });
    }
    li.append(words, why);
    if (menuRows.length) li.appendChild(kebabMenu(menuRows, `Actions for ${item.text.slice(0, 40)}`));
    return li;
  }

  function adaptSay(error) {
    const note = $("adapt-status");
    note.textContent = String(error?.message || error);
    note.classList.remove("hidden");
  }

  //: A field (or the source's choices) and Add, under a source that takes new items.
  function adaptAdder(source, redraw) {
    const row = document.createElement("div");
    row.className = "row align-center adapt-add";
    const field = document.createElement(source.choices.length ? "select" : "input");
    if (source.choices.length) {
      //: Opens on no choice: the first style ("Pirate talk") read as the one in use, which the rows below say.
      field.add(new Option("Pick one", ""));
      for (const choice of source.choices) field.add(new Option(choice.label, choice.value));
    } else {
      field.type = "text";
      field.maxLength = 40;
      field.placeholder = "A word to suggest";
    }
    field.setAttribute("aria-label", `Add to ${source.label.toLowerCase()}`);
    const add = smallButton("ph:plus Add", `Add to ${source.label.toLowerCase()}`, async () => {
      const text = field.value.trim();
      if (!text) return field.focus();
      await adaptChange(`Add to ${source.label}`, "POST", `/adapt/${encodeURIComponent(source.id)}`, { text }, redraw, () => adaptRefocus(source.id));
    }, true);
    field.addEventListener("keydown", (event) => {
      if (event.key === "Enter") add.click();
    });
    row.append(field, add);
    return row;
  }

  //: **What it remembers, one row per line** (L-ui-modernisation-2868): Adapt to me listed the same lines a second time with
  //: Edit and a step up or down. Those are in the line's own menu, over where it is kept.
  function toldActions(pref, row, words, redraw) {
    const path = `/adapt/${pref.styled ? "style" : "memory"}/${pref.id}`;
    let at = 0;
    //: The line's own menu, else the line now in its place, else the box a new one goes in.
    const back = () => {
      const rows = [...$("memory-list").children];
      const here = rows.find((one) => one.dataset.told === String(pref.id)) || rows[Math.min(at, rows.length - 1)];
      (here?.querySelector(".kebab-opener") || $("memory-new")).focus();
    };
    const steps = [["more", 1, "ph:plus"], ["less", -1, "ph:minus"]].filter(([way]) => pref[way]).map(([way, step, icon]) => ({
      label: `${icon} ${pref[way]}`,
      title: pref[way],
      run: () => adaptChange("Adjust what it remembers", "POST", `${path}/adjust`, { step }, redraw, back),
    }));
    const edit = () => {
      row.replaceChildren(words);
      adaptEditing(row, words, { text: pref.content }, path, redraw, back);
    };
    const about = pref.content.slice(0, 80);
    return {
      first: [{ label: "ph:pencil-simple Edit", title: "Change these words", description: about, run: edit }, ...steps],
      //: Undo puts back the same line: where it is kept, its day and its place in the list.
      last: { label: "ph:trash Forget", title: "Forget this one", danger: true, run: () => {
        at = [...$("memory-list").children].indexOf(row);
        return adaptChange("Forgot a memory", "DELETE", path, null, redraw, back);
      } },
    };
  }

  //: The answer styles to pick from, and Forget all of these, under the lines they add to and empty.
  function drawTold(sources) {
    const [memory, style] = ["memory", "style"].map((id) => sources.find((source) => source.id === id));
    const redraw = () => Promise.all([renderMemorySettings(), renderAdapt()]);
    const pick = document.createElement("div");
    if (style) {
      pick.dataset.source = "style";
      const label = document.createElement("p");
      label.className = "stacked-label";
      label.textContent = "Or pick an answer style";
      pick.append(label, adaptAdder(style, redraw));
    }
    $("told-style").replaceChildren(pick);
    const full = [memory, style].filter((source) => source?.items.length);
    $("told-reset").replaceChildren(...(full.length ? [smallButton("ph:trash Forget all of these", "Forget every line it remembers", async () => {
      await forgetMany("Forgot what it remembers", full.map((source) => ({ path: `/adapt/${source.id}/reset` })), redraw);
      $("memory-new").focus();
    }, true)] : []));
  }

  //: Several resets as one step on the undo stack: Undo puts them back last first, since a later one may hold what an
  //: earlier one had already emptied. One that fails stops the rest, says so, and what was done can still be undone.
  async function forgetMany(label, steps, redraw) {
    let ok = true;
    const run = async () => {
      const backs = [];
      try {
        for (const { path, method = "POST", body, restore } of steps) {
          const got = await apiJson(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) });
          const token = got?.undo || got?.undo_token;
          if (token) backs.push(restore ? [restore, { token }] : [`/adapt/undo/${encodeURIComponent(token)}`]);
        }
      } catch (error) {
        ok = false;
        toast(error.message, true);
      }
      dashLayout.home?.forget();
      await redraw();
      return backs;
    };
    let backs = await run();
    if (!backs.length) return;
    offerUndo(
      label,
      ok ? `${label}. Your notes are exactly as they were.` : "Only part of it was forgotten.",
      async () => {
        for (const [path, body] of backs.reverse()) await api(path, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) });
        await redraw();
      },
      async () => {
        backs = await run();
      },
      { ms: 10000 }
    );
  }

  //: The page's last button: what it remembers, what it learned from you and what it learned from your notes.
  async function forgetEverything() {
    let sources, marks;
    try {
      sources = (await apiJson("/adapt")).sources;
      marks = (await apiJson("/learned/answer-verdicts")).count;
    } catch (error) {
      return toast(error.message, true);
    }
    const ok = await confirmDialog(
      "Forget everything Atlas knows about you?\n\nWhat it remembers, what it learned from you and what it learned from your notes all go. Your notes and their history are untouched. " +
        (marks ? "Until the app is reloaded or closed, Undo brings it back, except the answers you marked not right." : "Undo brings it all back until the app is reloaded or closed."),
      { confirmLabel: "Forget everything" }
    );
    if (!ok) return;
    const steps = sources.filter((source) => source.can_reset && source.items.length).map((source) => ({ path: `/adapt/${source.id}/reset` }));
    if (marks) steps.push({ path: "/learned/answer-verdicts", method: "DELETE" });
    steps.push({ path: "/learned", method: "DELETE", body: { confirm: true }, restore: "/learned/unforget" });
    const redraw = () => Promise.all([renderMemorySettings(), renderAdapt(), renderLearned()]);
    await forgetMany("Forgot everything it knew", steps, redraw);
  }

  //: The words become a field with Save and Cancel; Enter saves, Escape cancels.
  function adaptEditing(li, words, item, path, redraw, back) {
    const field = document.createElement("input");
    field.type = "text";
    field.className = "adapt-edit";
    field.value = item.text.replace(/ \(off\)$/, "");
    field.setAttribute("aria-label", "New words");
    const save = smallButton("Save", "Keep this change", async () => {
      const text = field.value.trim();
      if (!text) {
        toast("Write something, or use Forget to remove it.", "info");
        return field.focus();
      }
      await adaptChange(path.startsWith("/adapt/memory") ? "Edited a memory" : "Edit what it learned", "PATCH", path, { text }, redraw, back);
    }, false);
    const leave = () => redraw().then(back);
    const cancel = smallButton("Cancel", "Leave it as it was", leave, true);
    field.addEventListener("keydown", (event) => {
      if (event.key === "Enter") save.click();
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation(); // Settings stays open: Escape only leaves the field
      leave();
    });
    words.replaceWith(field);
    li.querySelector(".menu-wrap")?.remove();
    li.append(save, cancel);
    field.focus();
  }

  function adaptSection(source, redraw) {
    const group = document.createElement("section");
    group.className = "adapt-source";
    group.dataset.source = source.id;
    const head = document.createElement("div");
    head.className = "row align-center adapt-source-head";
    const title = document.createElement("h4");
    title.className = "setting-subhead";
    title.textContent = source.label;
    head.appendChild(title);
    if (source.can_reset && source.items.length) {
      head.appendChild(smallButton("ph:trash Forget all", `Forget everything under ${source.label}`, async () => {
        await adaptChange(`Forgot all under ${source.label}`, "POST", `/adapt/${encodeURIComponent(source.id)}/reset`, null, redraw, () => adaptRefocus(source.id));
      }, true));
    }
    group.appendChild(head);
    if (source.can_add) group.appendChild(adaptAdder(source, redraw));
    //: Kept beside the words it learned (L-documents-2680): the guides are the other half of how it writes.
    if (source.id === "words") group.appendChild(smallButton("ph:book-open Writing guides", "Open Settings, Skills", () => openSettingsModal("skills"), true));
    if (!source.items.length) {
      const empty = document.createElement("p");
      empty.className = "muted empty-line";
      empty.textContent = "Nothing learned here yet.";
      group.appendChild(empty);
      return group;
    }
    const list = document.createElement("ul");
    list.className = "entry-list";
    for (const [at, item] of source.items.entries()) list.appendChild(adaptItem(source, item, redraw, at));
    group.appendChild(list);
    return group;
  }

  async function renderAdapt() {
    const host = $("adapt-sources");
    const box = $("pref-adapt-on");
    if (!host || !box) return;
    const data = await apiJson("/adapt").catch(() => null);
    if (!data) return;
    box.checked = Boolean(data.on);
    $("adapt-off-note").classList.toggle("hidden", data.on);
    $("adapt-status").classList.add("hidden");
    //: The writing suggestions rank by the client's copy of the weights: keep it what the server now holds.
    if (typeof prefsCache === "object" && prefsCache) {
      const prefs = await apiJson("/preferences").catch(() => null);
      if (prefs) prefsCache.word_tune = prefs.word_tune;
    }
    //: A box per source saying "nothing here yet" was the whole page on a new notebook (2026-12-22): a source with rows (or a field to add one) is a group, and the rest are one line that names them.
    //: What it remembers has the group above to itself, one row a line.
    drawTold(data.sources);
    const others = data.sources.filter((source) => source.id !== "memory" && source.id !== "style");
    const some = others.filter((source) => source.items.length || source.can_add);
    const none = others.filter((source) => !some.includes(source)).map((source) => source.label);
    const redraw = () => Promise.all([renderAdapt(), SC.renderLearnedFromYou()]);
    host.replaceChildren(...some.map((source) => adaptSection(source, redraw)));
    if (none.length) {
      const line = document.createElement("p");
      line.className = "muted empty-line";
      line.textContent = `Nothing yet from: ${none.join(", ")}.`;
      host.appendChild(line);
    }
    if (!box.dataset.wired) {
      box.dataset.wired = "1";
      box.addEventListener("change", async () => {
        const put = (on) => api("/adapt/switch", { method: "PUT", body: JSON.stringify({ on }) });
        const was = !box.checked;
        await put(box.checked);
        pushUndo(
          "Learn from what I do",
          async () => {
            await put(was);
            await renderAdapt();
          },
          async () => {
            await put(!was);
            await renderAdapt();
          }
        );
        renderAdapt();
      });
    }
  }

  Object.assign(SC, { forgetEverything, toldActions });
  Object.assign(window, { renderAdapt });
})();
