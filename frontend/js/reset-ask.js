// reset-ask.js: the one question every reset asks (L-ui-modernisation-6553; the owner, 2026-12-24: "untick sections I
// dont want to reset"). Lazy: the first press fetches it through `askReset`'s stand-in (lazy-entries.js).

//: `items` are only what the reset would change, each `{key, label, detail}`, every one ticked. Answers the ticked
//: keys, or null when nothing is to be done. With no item there is no dialog: `same` says why. `allowNone` is for a
//: press that also does something of its own (Call back), which may go ahead with everything kept.
function askReset(title, items, { go = "Reset", same = "", allowNone = false, note = "Turn off anything you want to keep." } = {}) {
  if (!items.length) {
    if (same) toast(same);
    return Promise.resolve(allowNone ? [] : null);
  }
  const make = (tag, className = "", text = "") => {
    const el = document.createElement(tag);
    el.className = className;
    el.textContent = text;
    return el;
  };
  const tick = (text, detail) => {
    const label = make("label", "checkbox-label");
    const box = make("input");
    box.type = "checkbox";
    box.checked = true;
    const words = make("span", "reset-words", text);
    if (detail) words.append(make("small", "muted", detail));
    label.append(box, words);
    return [label, box];
  };
  return new Promise((resolve) => {
    const overlay = make("div", "modal-overlay confirm-overlay");
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "reset-ask-name");
    const head = make("h3", "confirm-title", title);
    head.id = "reset-ask-name";
    const { close, open } = dialogLife(overlay, (answer) => resolve(answer || null));
    const list = make("div", "reset-sections");
    const boxes = items.map(({ key, label, detail }) => {
      const [row, box] = tick(label, detail);
      box.value = key;
      list.append(row);
      return box;
    });
    //: A long list (every shortcut, every setting) is kept or dropped whole from one tick at its head.
    let every = null;
    if (items.length > 5) {
      const [row, box] = tick("Everything");
      row.classList.add("reset-every");
      list.prepend(row);
      every = box;
    }
    const ticked = () => boxes.filter((box) => box.checked).map((box) => box.value);
    const press = smallButton(go, go, () => close(ticked()), false);
    press.classList.toggle("danger", !allowNone);
    list.addEventListener("change", (event) => {
      if (event.target === every) for (const box of boxes) box.checked = every.checked;
      const on = ticked().length;
      press.disabled = !on && !allowNone;
      if (every) Object.assign(every, { checked: on === boxes.length, indeterminate: on > 0 && on < boxes.length });
    });
    const cancel = smallButton("Cancel", "Cancel", () => close(null));
    const row = make("div", "row confirm-actions");
    row.append(cancel, press);
    const card = make("div", "card modal-card confirm-card reset-card");
    card.append(head, make("p", "muted", note), list, row);
    overlay.append(card);
    open(confirmDialog.host());
    (every || boxes[0]).focus();
  });
}
