// settings-controls-adapt.js: Settings, Adapt to me: everything learned, one list per source from GET /adapt (L-world-class-2074).
// The page draws whatever the backend registry (ai/adapt.py) holds, so a new learned source needs no code here. Wrapped, sharing `window.SettingsControlsKit` (`SC`), after settings-controls-learned.js in the `settingsControls` bundle.

(() => {
  const SC = window.SettingsControlsKit;

  //: One change with its Undo and Redo (the page's undo stack): `send` makes the request and returns the server's undo token.
  //: Undo asks the server to put it back; Redo repeats the request.
  async function adaptChange(label, method, path, body, redraw) {
    const send = () => apiJson(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) });
    let token = (await send()).undo;
    await redraw();
    pushUndo(
      label,
      async () => {
        if (token) await api(`/adapt/undo/${encodeURIComponent(token)}`, { method: "POST" });
        await redraw();
      },
      async () => {
        token = (await send()).undo;
        await redraw();
      }
    );
  }

  //: Draws one item: its words, its why, and a menu with Edit and Remove where the source allows them.
  function adaptItem(source, item, redraw) {
    const li = document.createElement("li");
    li.className = "entry-item adapt-item";
    const words = document.createElement("p");
    words.className = "adapt-text";
    words.textContent = item.text;
    const why = document.createElement("p");
    why.className = "muted adapt-why";
    why.textContent = item.why;
    const menuRows = [];
    const path = `/adapt/${encodeURIComponent(source.id)}/${encodeURIComponent(item.id)}`;
    if (source.can_edit) {
      menuRows.push({ label: "ph:pencil-simple Edit", title: "Change these words", run: () => adaptEditing(li, words, item, path, redraw) });
    }
    if (source.can_remove) {
      menuRows.push({
        label: "ph:trash Remove",
        title: "Forget this one",
        run: () => adaptChange("Remove what it learned", "DELETE", path, null, redraw),
      });
    }
    li.append(words, why);
    if (menuRows.length) li.appendChild(kebabMenu(menuRows, `Actions for ${item.text.slice(0, 40)}`));
    return li;
  }

  //: The words become a field with Save and Cancel; Enter saves, Escape cancels.
  function adaptEditing(li, words, item, path, redraw) {
    const field = document.createElement("input");
    field.type = "text";
    field.className = "adapt-edit";
    field.value = item.text.replace(/ \(off\)$/, "");
    field.setAttribute("aria-label", "New words");
    const save = smallButton("Save", "Keep this change", async () => {
      const text = field.value.trim();
      if (!text) return;
      try {
        await adaptChange("Edit what it learned", "PATCH", path, { text }, redraw);
      } catch (error) {
        const note = $("adapt-status");
        note.textContent = String(error?.message || error);
        note.classList.remove("hidden");
      }
    }, false);
    const cancel = smallButton("Cancel", "Leave it as it was", () => redraw(), true);
    field.addEventListener("keydown", (event) => {
      if (event.key === "Enter") save.click();
      if (event.key === "Escape") redraw();
    });
    words.replaceWith(field);
    li.querySelector(".menu-wrap")?.remove();
    li.append(save, cancel);
    field.focus();
  }

  function adaptSection(source, redraw) {
    const group = document.createElement("section");
    group.className = "settings-group adapt-source";
    group.dataset.source = source.id;
    const head = document.createElement("div");
    head.className = "row align-center adapt-source-head";
    const title = document.createElement("h3");
    title.className = "inline-h3";
    title.textContent = source.label;
    head.appendChild(title);
    if (source.can_reset && source.items.length) {
      head.appendChild(smallButton("ph:arrow-counter-clockwise Reset", `Forget everything under ${source.label}`, async () => {
        await adaptChange(`Reset ${source.label}`, "POST", `/adapt/${encodeURIComponent(source.id)}/reset`, null, redraw);
      }, true));
    }
    group.appendChild(head);
    const list = document.createElement("ul");
    list.className = "entry-list";
    for (const item of source.items) list.appendChild(adaptItem(source, item, redraw));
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
    //: Five boxes each saying "nothing here yet" was the whole page on a new notebook (2026-12-22): a source
    //: with rows is a group, and the ones without are one line that names them.
    const some = data.sources.filter((source) => source.items.length);
    const none = data.sources.filter((source) => !source.items.length).map((source) => source.label);
    host.replaceChildren(...some.map((source) => adaptSection(source, renderAdapt)));
    if (none.length) {
      const line = document.createElement("p");
      line.className = "muted empty-line";
      line.textContent = `${some.length ? "Nothing yet from" : "Nothing learned yet. It fills in from"}: ${none.join(", ")}.`;
      host.appendChild(line);
    }
    if (!box.dataset.wired) {
      box.dataset.wired = "1";
      box.addEventListener("change", async () => {
        const put = (on) => api("/adapt/switch", { method: "PUT", body: JSON.stringify({ on }) });
        const was = !box.checked;
        await put(box.checked);
        pushUndo(
          "Adapt to me",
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

  Object.assign(window, { renderAdapt });
})();
