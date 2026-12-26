// settings-templates.js: Settings, Templates: the list, the editor in a template's own row (row-edit.js) and "Add your own". Out of the boot script
// spaces-find.js and out of settings-controls.js. Wrapped, sharing `window.SettingsControlsKit` (`SC`), in the `settingsControls` bundle.
//
// Every template is editable, the built-ins included (INBOX 409, "templates
// cant be edited"): the persona pane's shape, where editing a built-in saves
// a copy under the same name into the same preference the person's own live
// in (`templateCatalogue`, near the Capture form, is where that copy wins),
// the row then says "Edited" and grows Reset, and Reset removes the copy.
// The server's only refusal is two saved templates with one name
// (routes_settings._validated_templates).

(() => {
  const { wire } = window.SettingsControlsKit;

  // The saved list as stored: the person's own templates and the edited
  // built-ins together, which is what every PUT writes back.
  function customTemplates() {
    return prefsCache?.custom_templates || [];
  }

  async function saveTemplateList(templates) {
    prefsCache = await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ custom_templates: templates }),
    });
    await renderTemplateSettings();
  }

  function editTemplate(template, others) {
    rowEdit.open({
      list: $("template-list"),
      key: template.name,
      label: `the “${template.name}” template`,
      title: `Edit ${template.name}`,
      fields: [
        //: A built-in's edit keeps the built-in's name: the name is what makes the
        //: saved copy an edit of it rather than another template beside it.
        ...(template.builtin ? [] : [{ name: "name", label: "Name", value: template.name, max: 40, required: "A template needs a name." }]),
        { name: "description", label: "What it's for (optional)", value: template.description, max: 200 },
        { name: "content", label: "Template text", value: template.content, rows: 6, max: 2000, required: "A template needs its text." },
      ],
      check: ({ name }) => {
        const taken = name && rowEdit.taken("template", name, others);
        return taken && [taken, "name"];
      },
      save: async (now) => {
        const next = { name: template.name, ...now };
        const before = customTemplates();
        const at = before.findIndex((one) => one.name === template.name);
        await saveTemplateList(at < 0 ? [...before, next] : before.with(at, next));
        return { key: next.name };
      },
    });
  }

  // One row in the Settings list, deliberately the same shape as `skillRow`
  // (same classes, same chip-then-blurb-then-actions layout) so the two panes
  // that manage a "named, user-editable list of markdown" read as one pattern
  // rather than two. `textContent` throughout: template bodies are untrusted
  // user text and are never rendered as HTML.
  function templateRow(template, others) {
    const li = rowEdit.row(document.createElement("li"), template.name);
    const row = document.createElement("div");
    row.className = "entry-meta skill-row";
    row.appendChild(chip(template.name, "item-title"));
    //: The persona row's two words: a shipped template that has been edited
    //: says so, and the word is what tells the reader the Reset beside it
    //: has something to restore.
    if (!template.builtin || template.overridden) row.appendChild(chip(template.builtin ? "Edited" : "Yours", "item-label"));
    const note = document.createElement("span");
    note.className = "muted skill-blurb";
    note.textContent = template.description || template.content;
    row.appendChild(note);
    const actions = document.createElement("span");
    actions.className = "entry-actions";
    actions.appendChild(rowEdit.button(template.name, () => editTemplate(template, others)));
    const drop = () => saveTemplateList(customTemplates().filter((t) => t.name !== template.name));
    if (template.builtin && template.overridden) {
      actions.appendChild(smallButton("Reset", "Restore the original template", () => resetTemplate(template, drop)));
    }
    if (!template.builtin) {
      actions.appendChild(
        smallButton("Delete", "Remove this template", async () => {
          if (await confirmDialog(`Delete the “${template.name}” template?`)) await drop();
        })
      );
    }
    li.append(row, actions);
    return li;
  }

  //: A built-in template back to what it came as; the person's own words go, so it is asked first.
  async function resetTemplate(template, drop) {
    const items = [{ key: "edit", label: `Your changes to ${template.name}`, detail: (template.description || template.content).slice(0, 90) }];
    const picked = await askReset("Reset template", items, { note: "Turn off to keep your version." });
    if (picked) await drop();
  }

  async function templatesNow() {
    const { builtin, custom } = await templateCatalogue();
    return [...custom, ...builtin];
  }

  async function renderTemplateSettings() {
    await loadTemplates();
    const all = await templatesNow();
    rowEdit.fill($("template-list"), all.map((template) => templateRow(template, all.filter((one) => one !== template).map((one) => one.name))));
  }

  async function addTemplate() {
    const name = $("template-name").value.trim();
    const content = $("template-body").value.trim();
    const status = $("template-status");
    const wrong = !name || !content ? "Both a name and a template body are needed." : rowEdit.taken("template", name, (await templatesNow()).map((one) => one.name));
    status.classList.toggle("error", Boolean(wrong));
    status.textContent = wrong;
    if (wrong) return;
    try {
      await saveTemplateList([...customTemplates(), { name, description: $("template-description").value.trim(), content }]);
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
      return;
    }
    for (const id of ["template-name", "template-description", "template-body"]) $(id).value = "";
    status.textContent = `Added “${name}”.`;
  }

  wire("template-add").addEventListener("click", addTemplate);

  //: A template found by search is shown in its own row (L-general-3328), with the keyboard on its Edit button.
  openSettingsModal.template = async (name) => {
    await renderTemplateSettings();
    const row = [...$("template-list").children].find((li) => li.dataset.rowKey === name);
    if (!row) return toast("That template is not here any more.", "info");
    flashRevealed(row);
    row.querySelector("button").focus({ preventScroll: true });
  };

  Object.assign(window, { renderTemplateSettings });
})();
