// row-edit.js: editing one item of a Settings list in its own row (the owner, 2026-12-22: "there is no way to cancel edits on writing
// guides in settings and it just pastes it below in the form"). Guides, skills, templates, personas, memory, what it learned and Adapt all use this,
// so they share one look: labelled fields, Save, Cancel. Lazy, first in the `settingsControls` and `settingsPanes` bundles. DESIGN.md's recipe index has the row.
//
// One editor is open at a time. A list drawn again while it is open keeps the words: draw it with `fill`, each row named by `row`.

(() => {
  let held = null;

  const groupOf = (list) => list.dataset.rowList || list.id;
  const rowOf = (list, key) => [...list.children].find((li) => li.dataset.rowKey === String(key));

  //: A row's name in its list; what `fill` and the editor find it by.
  function row(li, key) {
    li.dataset.rowKey = String(key);
    return li;
  }

  //: The row's Edit. `rowEdit` marks it so focus comes back here after Save or Cancel.
  //: `name` is the item's, so a list of them does not read "Edit, Edit, Edit" to a screen reader.
  function button(name, run) {
    const edit = smallButton("Edit", `Edit ${name}`, run);
    edit.setAttribute("aria-label", `Edit ${name}`);
    edit.dataset.rowEdit = "";
    return edit;
  }

  function seat(li) {
    held.li = li;
    li.classList.add("has-row-editor");
    li.appendChild(held.form);
  }

  //: Puts `rows` in the list. The open editor moves to its item's new row with its words and the caret; when its item is
  //: gone (renamed, or deleted in another window) the old row stays at the end until the person answers it.
  function fill(list, rows) {
    if (!held || held.group !== groupOf(list)) return list.replaceChildren(...rows);
    const at = held.form.contains(document.activeElement) ? document.activeElement : null;
    const caret = at && at.selectionStart != null ? [at.selectionStart, at.selectionEnd] : null;
    const li = rows.find((one) => one.dataset.rowKey === held.key);
    list.replaceChildren(...rows, ...(li ? [] : [held.li]));
    held.list = list;
    if (li) seat(li);
    at?.focus({ preventScroll: true });
    if (caret) at.setSelectionRange(...caret);
  }

  // ---- the fields ----
  // `{ name, label, value }` and one of: `rows` (a textarea), `check` (a tick box), `build(id)` for a control of its own,
  // which returns `{ el, read, control }`. `max`, `hint` and `required` (the sentence said when it is empty) are optional,
  // as is `after(made, values)`: something under the field, given a way to read the whole form.

  function control(spec, id) {
    if (spec.build) return spec.build(id);
    const input = document.createElement(spec.rows ? "textarea" : "input");
    if (spec.rows) input.rows = spec.rows;
    else input.type = spec.check ? "checkbox" : "text";
    if (spec.max) input.maxLength = spec.max;
    if (spec.check) input.checked = Boolean(spec.value);
    else input.value = spec.value || "";
    return { el: input, control: input, read: () => (spec.check ? input.checked : input.value.trim()) };
  }

  function field(spec) {
    const id = `row-edit-${spec.name}`;
    const made = control(spec, id);
    if (made.control) made.control.id = id;
    const box = document.createElement("div");
    box.className = "row-editor-field";
    if (spec.check) {
      const label = document.createElement("label");
      label.className = "check-row";
      label.append(made.el, Object.assign(document.createElement("span"), { textContent: spec.label }));
      box.append(label);
    } else {
      if (spec.label) box.append(Object.assign(document.createElement("label"), { htmlFor: id, textContent: spec.label }));
      box.append(made.el);
    }
    if (spec.hint) {
      const hint = Object.assign(document.createElement("p"), { className: "muted row-editor-hint", id: `${id}-hint`, textContent: spec.hint });
      box.append(hint);
      made.control?.setAttribute("aria-describedby", hint.id);
    }
    if (spec.after) box.append(spec.after(made, values));
    return { ...spec, ...made, box };
  }

  const values = () => Object.fromEntries(held.fields.map((one) => [one.name, one.read()]));
  const dirty = () => JSON.stringify(values()) !== held.before;
  //: The page's own guard (`hasUnsavedWork`, navigation.js) reads this class before a reload or a close.
  const mark = () => held?.form.classList.toggle("is-dirty", dirty());

  function say(message, name) {
    const { status, fields } = held;
    status.textContent = message;
    status.classList.toggle("error", Boolean(message) && name !== null);
    for (const one of fields) one.control?.setAttribute("aria-invalid", String(one.name === name));
    fields.find((one) => one.name === name)?.control?.focus();
  }

  function shut(key) {
    const { form, li, list } = held;
    held = null;
    form.remove();
    li.classList.remove("has-row-editor");
    const now = rowOf(list, key);
    if (li !== now && li.dataset.rowKey !== String(key)) li.remove();
    if (!now) return list.querySelector("button")?.focus({ preventScroll: true });
    (now.querySelector("[data-row-edit]") || now.querySelector("button"))?.focus({ preventScroll: true });
    now.scrollIntoView({ block: "nearest" });
  }

  //: True when nothing is open any more. Words not saved are asked about once: a second Escape while the question is up adds no second one.
  async function leave() {
    if (!held) return true;
    if (held.busy) return false;
    if (dirty()) {
      const at = document.activeElement;
      held.busy = true;
      const gone = await confirmDialog(`Discard your changes to ${held.label}?`, { confirmLabel: "Discard", cancelLabel: "Keep editing" });
      held.busy = false;
      if (!gone) {
        (held.form.contains(at) ? at : held.fields[0].control)?.focus();
        return false;
      }
    }
    shut(held.key);
    return true;
  }

  async function save() {
    if (held.busy) return;
    const now = values();
    const empty = held.fields.find((one) => one.required && !now[one.name]);
    const wrong = empty ? [empty.required, empty.name] : held.check?.(now);
    if (wrong) return say(...wrong);
    if (!dirty()) return shut(held.key);
    held.busy = true;
    say("Saving…", null);
    try {
      const done = (await held.save(now)) || {};
      shut(done.key ?? held.key);
    } catch (error) {
      held.busy = false;
      say(error.message || "Couldn't save.");
    }
  }

  //: Opens the editor in the row named `key`. `label` is what the item is called in a sentence ("the LaTeX guide"), `title` the editor's heading,
  //: `check(values)` returns `[sentence, field name]` for what is wrong or nothing. `save(values)` writes and draws the list again before it
  //: resolves, throwing a sentence when it cannot; it returns `{ key }` when the item's name may have changed. A write that is not a preference goes
  //: through `undoable` (a preference has its Undo from Settings' own history, settings-data.js).
  async function open({ list, key, label, title, fields, check, save: write }) {
    if (held && held.group === groupOf(list) && held.key === String(key)) return held.fields[0].control?.focus();
    if (!(await leave())) return;
    const li = rowOf(list, key);
    if (!li) return;
    const form = document.createElement("form");
    form.className = "row-editor";
    form.noValidate = true;
    form.tabIndex = -1; // a press beside a field keeps the focus here, so Escape still only cancels
    const heading = Object.assign(document.createElement("strong"), { className: "row-editor-title", id: "row-edit-title", textContent: title });
    form.setAttribute("aria-labelledby", heading.id);
    const status = Object.assign(document.createElement("span"), { className: "status" });
    status.setAttribute("role", "status");
    const foot = Object.assign(document.createElement("div"), { className: "row" });
    const keep = smallButton("Save", "", () => {}, false);
    keep.type = "submit";
    const cancel = smallButton("Cancel", "", leave);
    cancel.type = "button";
    foot.append(keep, cancel, status);
    held = { list, group: groupOf(list), key: String(key), label, form, status, check, save: write, fields: fields.map(field) };
    held.before = JSON.stringify(values());
    form.append(heading, ...held.fields.map((one) => one.box), foot);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      save();
    });
    //: A button made for another place submits here unless it says otherwise.
    for (const one of form.querySelectorAll("button:not([type])")) one.type = "button";
    for (const type of ["input", "change"]) form.addEventListener(type, mark);
    form.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      //: Settings closes on Escape too; here it only ends the edit.
      event.stopPropagation();
      event.preventDefault();
      leave();
    });
    seat(li);
    held.fields[0].control?.focus({ preventScroll: true });
    //: A tall form starts at its heading, below whatever sticks at the top of the pane (its dock, and its jump row where that sticks).
    const stuck = [...(li.closest(".settings-section")?.querySelectorAll(":scope > :is(.dock, .pane-tabs)") || [])]
      .filter((head) => getComputedStyle(head).position === "sticky");
    li.style.scrollMarginTop = `${stuck.reduce((sum, head) => sum + head.offsetHeight, 8)}px`;
    li.scrollIntoView({ block: li.offsetHeight > innerHeight / 3 ? "start" : "nearest" });
  }

  //: Saves `now` with `write`, which takes the words and draws the list again, and offers the way back to `was`.
  async function undoable(label, write, was, now) {
    await write(now);
    offerUndo(`Edited ${label}`, `Saved ${label}.`, () => write(was), () => write(now));
  }

  //: The sentence an Add form says for a name its list already has. Add never writes over an item: Edit in its row does that.
  function taken(noun, name, names) {
    return [...names].some((one) => one.toLowerCase() === name.toLowerCase()) ? `There is already a ${noun} called ${name}. Edit it in the list, or give this one another name.` : "";
  }

  window.rowEdit = { row, button, fill, open, undoable, taken };
})();
