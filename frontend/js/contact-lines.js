// contact-lines.js: a contact's details as lines of text, each changed where it stands (L-general-8508: "a person, not a
// form"). Pressing a line, or the pencil beside one that is a link, puts a field in its place: Enter or leaving it keeps
// the words, Escape puts the line back, and what was kept has Undo. In the contacts bundle, before contact-page.js, which
// draws the lines; contacts.js wires `call` and `redraw`.

(() => {
  const on = {};
  const el = (tag, className = "", ...held) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.append(...held);
    return node;
  };

  //: The contact changed under a line still open for typing: drawn when that line is done.
  let stale = 0;

  /** Change the contact and draw it again, with Undo; false when it was refused (the server's words are said). */
  async function keep(page, changes, said, key = "") {
    const from = document.querySelector(".contact-line-form.is-keeping");
    const byKey = from?.contains(document.activeElement);
    const path = `/contacts/${page.id}`;
    const drawn = async () => {
      window.mentionStale?.();
      //: Another line opened while this one was being kept: what is typed there stays, and it draws the page when it is done.
      const other = document.activeElement?.closest(".contact-line-form");
      if (other && other !== from) return (stale = page.id);
      stale = 0;
      document.activeElement?.closest(".contact-line-form") && document.activeElement.blur();
      await on.redraw(page.id);
    };
    let saved;
    try {
      //: The page may be older than the contact (another window, Chat): only this line's change is written (edit-merge.js).
      saved = await editMerge.save(path, "PATCH", page, changes, ContactPage.fieldNames);
      if (!saved) return false;
      Object.assign(page, Object.fromEntries(Object.keys(changes).map((name) => [name, saved.made[name]])));
      await drawn();
    } catch (error) {
      toast(error.message, true);
      return false;
    }
    const { before, after } = saved;
    if (!Object.keys(after).length) return true;
    const turn = (from, to) => editMerge.turn(path, "PATCH", from, to).then(drawn);
    offerUndo(`Changed ${toastName(page.name, "a contact")}`, said, () => turn(after, before), () => turn(before, after));
    //: The line is a new one: the keyboard stays on it, a press somewhere else is left there.
    if (key && byKey) document.querySelector(`.contact-page-body [data-line="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
    return true;
  }

  /** The fields that stand in for a line. `inputs` are `[{ value, label, hint, type, rows }]`; `save(values)` answers
      true once kept, `cancel` puts the line back, `remove` is what the cross does, where there is something to take away. */
  function form({ inputs, save, cancel, remove = null }) {
    const box = el("form", "contact-line-form");
    const fields = inputs.map(({ value = "", label, hint = "", type = "text", rows = 0 }) => {
      const input = el(rows ? "textarea" : "input", "prop-value");
      if (rows) input.rows = rows;
      else input.type = type;
      input.value = value;
      input.placeholder = hint;
      input.setAttribute("aria-label", label);
      return input;
    });
    const was = JSON.stringify(inputs.map((input) => input.value || ""));
    const values = () => fields.map((input) => input.value.trim());
    let over = false;
    const leave = () => {
      over = true;
      window.removeEventListener("keydown", onKey, true);
    };
    const put = async () => {
      if (over) return;
      if (JSON.stringify(values()) === was) return leave(), cancel();
      over = true;
      box.classList.add("is-keeping");
      const kept = await save(values());
      box.classList.remove("is-keeping");
      if (kept) return leave();
      over = false;
      fields[0].focus();
    };
    //: On the window: the sheet's own Escape is on the document and would close the whole sheet.
    const onKey = (event) => {
      if (!box.isConnected) return leave();
      if (!box.contains(document.activeElement)) return;
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        leave();
        cancel(true);
      } else if (event.key === "Enter" && !event.shiftKey && !event.isComposing && event.target.matches("input, textarea")) {
        event.preventDefault();
        put();
      }
    };
    window.addEventListener("keydown", onKey, true);
    const ok = smallButton("Save", "Keep this (Enter)", () => {});
    ok.type = "submit";
    box.addEventListener("submit", (event) => (event.preventDefault(), put()));
    box.addEventListener("focusout", (event) => {
      if (event.relatedTarget && box.contains(event.relatedTarget)) return;
      //: A look at another window is not leaving the field.
      setTimeout(() => document.hasFocus() && box.isConnected && !box.contains(document.activeElement) && put(), 0);
    });
    box.append(...fields, ok);
    if (remove) {
      const x = smallButton("ph:trash", "Remove", () => (leave(), box.classList.add("is-keeping"), remove()));
      x.type = "button";
      x.classList.add("icon-only", "quiet");
      x.addEventListener("mousedown", (event) => event.preventDefault());
      box.append(x);
    }
    setTimeout(() => fields[0].focus(), 0);
    return box;
  }

  /** One line: `shown` is what it reads as, `edit()` the options of `form` for changing it, less its `cancel`. A line that
      is a link (a number, an address of a page) keeps its press for that and is changed by the pencil. */
  function line({ key, shown, name, link = false, edit }) {
    const row = el("div", "contact-line");
    const change = link
      ? smallButton("ph:pencil-simple", `Change ${name}`, null)
      : Object.assign(el("button", "contact-line-words", shown), { type: "button", title: `Change ${name}` });
    if (link) change.classList.add("icon-only", "quiet");
    change.dataset.line = key;
    const rest = () => row.replaceChildren(...(link ? [shown, change] : [change]));
    change.addEventListener("click", () => row.replaceChildren(form({ ...edit(), cancel: (byKey) => (stale ? on.redraw(stale) : (rest(), byKey && change.focus())) })));
    rest();
    return row;
  }

  const kindOf = (value, asked) => (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) ? "email" : /^[+(\d][\d\s().+-]{4,}$/.test(value) ? "phone" : asked);

  /** The two kept lists, "details" and "fields": what a row of each is typed as, and read back from. */
  const LISTS = {
    details: {
      inputs: (d, word) => [{ value: d.value, label: word, hint: word, type: { phone: "tel", email: "email" }[d.kind] || "text" }, { value: d.label, label: "Label", hint: "Label, if any" }],
      //: An address typed where a phone number was asked for is still an email: "tel:" of it calls nobody.
      made: (d, [value, label]) => ({ ...d, kind: ["phone", "email"].includes(d.kind) ? kindOf(value, d.kind) : d.kind, value, label }),
      empty: (d) => !d.value,
    },
    fields: {
      inputs: (f) => [{ value: f.label, label: "Name", hint: "Company" }, { value: f.value, label: "Value", hint: "What it is" }],
      made: (_f, [label, value]) => ({ label, value }),
      empty: (f) => !f.label && !f.value,
    },
  };

  /** How `item` of a list is changed; one the list does not hold is added at its end. */
  function editing(page, list, item, word) {
    const { inputs, made, empty } = LISTS[list];
    const held = () => page[list].indexOf(item);
    const drop = () => keep(page, { [list]: page[list].filter((one) => one !== item) }, `${word} removed.`);
    return {
      inputs: inputs(item, word),
      save(values) {
        const next = made(item, values);
        const at = held();
        if (empty(next)) return at < 0 ? (on.redraw(page.id), true) : drop();
        return keep(page, { [list]: at < 0 ? [...page[list], next] : page[list].with(at, next) }, `${word} saved.`, `${list}-${at < 0 ? page[list].length : at}`);
      },
      remove: held() < 0 ? null : drop,
    };
  }

  /** A new line of a list, open for typing. */
  const adding = (page, list, item, word) => form({ ...editing(page, list, item, word), cancel: () => on.redraw(page.id) });

  const about = (page) => ({
    inputs: [{ value: page.description, label: "About them", hint: "Who they are, in a line", rows: Math.min(6, 2 + Math.floor((page.description || "").length / 60)) }],
    save: ([description]) => keep(page, { description }, "Saved.", "about"),
  });

  /** A birthday, typed as it is said (`birthdays.read`). */
  const born = (page) => ({
    inputs: [{ value: page.birthday ? birthdays.words(page.birthday) : "", label: "Birthday", hint: birthdays.HINT }],
    save([typed]) {
      const birthday = birthdays.read(typed);
      if (birthday === null) return toast(birthdays.UNREAD, "info"), false;
      return birthday === page.birthday ? (on.redraw(page.id), true) : keep(page, { birthday }, birthday ? "Birthday saved." : "Birthday removed.", "birthday");
    },
    remove: page.birthday ? () => keep(page, { birthday: "" }, "Birthday removed.") : null,
  });

  //: What a save calls a field somebody else changed meanwhile.
  const fieldNames = { name: "The name", description: "About", details: "Contact details", fields: "Fields", birthday: "The birthday" };
  window.ContactPage = { fieldNames, lines: { on, el, line, form, keep, editing, adding, about, born } };
})();
