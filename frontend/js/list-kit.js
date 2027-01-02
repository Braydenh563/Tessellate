// list-kit.js: the parts a checklist shares, Goals steps and Tasks alike
// (L-general-2782, the owner 2026-12-21): the drawn check, the thin bar, the
// empty state and the collapsed add line. Lazy, loaded by both views
// (lazy-entries.js `LAZY_MODULES.goalsView` and `tasksView`, with goals-lazy.css).
//
// The add line rests as one quiet "+ Add a step" button; pressing it (or
// Enter on it, or `listAddOpen`) opens the field in place: one drawn field,
// what the caller adds beside the words, and Add. Escape, or leaving the field
// empty, puts the button back. `always` draws the field at rest (the Inbox),
// its extras shown while it is in use.

(() => {
  const el = (tag, className, text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };
  const glyph = (name) => {
    const icon = el("i", `ph ph-${name}`);
    icon.setAttribute("aria-hidden", "true");
    return icon;
  };

  //: The drawn check (the picker's recipe): the real box stays, visually hidden, so Space ticks it.
  function listCheck(checked, label, onChange, id = "") {
    const wrap = el("label", "task-check");
    const box = el("input", "task-check-input");
    box.type = "checkbox";
    box.checked = checked;
    if (id) box.id = id;
    box.setAttribute("aria-label", label);
    box.addEventListener("change", () => onChange(box));
    const mark = el("span", "task-check-box");
    mark.setAttribute("aria-hidden", "true");
    mark.append(glyph("check"));
    wrap.append(box, mark);
    return wrap;
  }

  //: A card's head, a goal's and a project's alike: its mark, its name over one line of facts and
  //: the bar those facts add up to, and its menu.
  //: `title` is words, or the link that opens what the group is of (`thingKind.link`).
  //: `bar` is the thin bar's [max, value, spoken name].
  function listHead({ lead, title, facts = [], bar = null, menu = null }) {
    const head = el("div", "goal-head");
    const name = el("h3", "goal-title");
    name.append(title);
    head.append(lead, name);
    if (menu) head.append(menu);
    if (facts.length || bar) {
      const line = el("p", "goal-facts muted");
      for (const fact of facts) line.append(typeof fact === "string" ? el("span", "", fact) : fact);
      head.append(line);
    }
    if (bar) head.append(listBar(...bar));
    return head;
  }

  //: The thin bar under a card's facts, as wide as they are.
  function listBar(max, value, label) {
    const bar = el("progress", "task-bar");
    bar.max = max;
    bar.value = value;
    bar.setAttribute("aria-label", label);
    return bar;
  }

  //: The `.empty-state` recipe's block: glyph, heading, one sentence; the caller appends the action.
  function listEmpty(name, heading, sentence) {
    const li = el("li", "empty-state goals-empty");
    const icon = el("span", "empty-icon");
    icon.setAttribute("aria-hidden", "true");
    icon.append(el("i", `ph ${name} ph-lead`));
    li.append(icon, el("p", "empty-title", heading), el("p", "", sentence));
    return li;
  }

  //: Words typed and not yet kept, by the line's key: a list is rebuilt on every change (a tick on another row), and
  //: the field with it, so a half-typed line was lost. A save that fails puts its words back here (`field.keepDraft`).
  const drafts = new Map();

  //: The box stops at its limit without a word, so a long paste says what it lost.
  function sayPasteCut(event) {
    const field = event.currentTarget;
    const held = field.value.length - (field.selectionEnd - field.selectionStart);
    if (held + event.clipboardData.getData("text").length > field.maxLength) toast(`One line holds ${field.maxLength} characters: the rest was left out.`, "info");
  }

  //: The add line. `onSubmit(field)` takes the words (and clears the field); `decorate(form, field)` runs once on the first use, for what the caller adds beside the field (chips, a preview).
  function listAddLine({ label, ariaLabel, onSubmit, onLines, decorate, key = "", always = false }) {
    const root = el("div", "list-add");
    if (key) root.dataset.addKey = key;
    const open = el("button", "ghost small list-add-open");
    open.type = "button";
    open.append(glyph("plus"), el("span", "", label));
    const form = el("form", "list-add-form hidden");
    const field = el("input");
    field.type = "text";
    field.maxLength = 300;
    field.placeholder = label;
    field.setAttribute("aria-label", ariaLabel);
    field.autocomplete = "off";
    field.dataset.mention = "";
    const go = el("button", "small list-add-go", "Add");
    go.type = "submit";
    form.append(glyph("plus"), field, go);
    root.append(open, form);
    field.keepDraft = (words) => (key && words.trim() ? drafts.set(key, words) : drafts.delete(key));
    field.addEventListener("input", () => {
      field.keepDraft(field.value);
      form.classList.toggle("has-words", !!field.value.trim());
    });
    field.addEventListener("paste", sayPasteCut);
    let decorated = false;
    const use = () => {
      form.classList.add("is-active");
      if (!decorated) {
        decorated = true;
        decorate?.(form, field);
      }
    };
    form.addEventListener("focusin", use);
    //: **Pasted lines are one item each** (L-general-4676): a text input would run them together. Words already
    //: in the field stay joined to the line they were pasted into, and a list's own marks are taken off.
    field.addEventListener("paste", (event) => {
      const said = event.clipboardData?.getData("text/plain") || "";
      if (!onLines || !/\n\s*\S/.test(said.trim())) return;
      event.preventDefault();
      const whole = field.value.slice(0, field.selectionStart) + said.trim() + field.value.slice(field.selectionEnd);
      const lines = whole.split(/\r?\n/).map((line) => line.replace(/^\s*(?:[-*+•]\s+|\d{1,3}[.)]\s+)?(?:\[[ xX]?\]\s+)?/, "").trim()).filter(Boolean);
      field.value = "";
      field.dispatchEvent(new Event("input"));
      onLines(lines);
    });
    //: A press on the field's own ground (beside words that no longer fill it) is a press on the field.
    form.addEventListener("click", (event) => { if (event.target === form) field.focus(); });
    const show = () => {
      open.classList.add("hidden");
      form.classList.remove("hidden");
      use();
    };
    root.listAddOpen = () => {
      show();
      field.focus();
    };
    const close = () => {
      form.classList.remove("is-active");
      if (always) return;
      form.classList.add("hidden");
      open.classList.remove("hidden");
    };
    if (always) {
      open.classList.add("hidden");
      form.classList.remove("hidden");
    }
    open.addEventListener("click", root.listAddOpen);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      onSubmit(field);
    });
    form.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      field.value = "";
      field.dispatchEvent(new Event("input"));
      close();
      if (!always) open.focus();
    });
    //: Leaving the field empty puts it back at rest. Read a beat later: a chip swaps itself for its picker, and a list
    //: or a panel moves to the body and takes the focus with it, none of which is leaving.
    root.addEventListener("focusout", (event) => {
      if (field.value.trim() || root.contains(event.relatedTarget)) return;
      setTimeout(() => {
        const held = document.activeElement;
        if (field.value.trim() || root.contains(held) || held?.closest(".select-menu, .date-pop") || root.querySelector(".qa-chip-host, .qa-chip-add.is-set")) return;
        close();
      }, 150);
    });
    if (drafts.has(key)) {
      field.value = drafts.get(key);
      show();
      field.dispatchEvent(new Event("input"));
    }
    return root;
  }

  //: A rebuilt list finds the add line the person was in and opens it again.
  const listAddOpen = (root) => root?.listAddOpen?.();

  //: An Undo pressed on a notice takes the focused button with it, so what it brought back takes the keys (L-general-2908); focus held anywhere else stays.
  function listRefocus(target) {
    const held = document.activeElement;
    if (!held || held === document.body || held.matches(".tab-page") || held.closest(".toast")) target?.focus();
  }

  Object.assign(window, { listAddLine, listAddOpen, listCheck, listEmpty, listHead, listRefocus });
})();
