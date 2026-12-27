// ask-digest.js: the answer's shape, its "show more" button and a card's ticked suggestions (`actPickList`), out of ask-compose.js whole (L624 size cap).
// Classic script like its host; answer-kit.js calls both at run time and ask-browser.js hangs `digestMore.around` on one at load, so this loads before it.

//: **The answer's shape follows its kind** (CHAT_PLAN decision 71): a count
//: leads with its number drawn large (`.digest-figure`), and a who answer
//: is a card (`.digest-card`: the person's name over what the notes say).
//: A comparison is a table and what is left a checklist already, in the
//: Markdown the answer arrives as; the table is set to fit and read in the
//: body's type (`.digest-table`), not the model table's export bar. Built from the text, so the citation
//: marks inside it keep their places.
(() => {
  function digestShape(answerEl, shape, figureText) {
    if (!answerEl) return;
    const first = answerEl.querySelector("p");
    if (shape === "count" && first && first.firstChild?.nodeType === Node.TEXT_NODE) {
      //: The figure is the server's reading (`_lead_figure`, through the one
      //: reader of units, CHAT_PLAN decision 46): found here by its text.
      const lead = first.firstChild;
      const at = figureText ? lead.textContent.indexOf(figureText) : -1;
      if (at < 0 || at > 14) return;
      const rest = lead.splitText(at);
      rest.splitText(figureText.length);
      const figure = document.createElement("span");
      figure.className = "digest-figure";
      figure.textContent = rest.textContent;
      rest.replaceWith(figure);
    } else if (shape === "who" && first) {
      const name = (first.textContent.match(/^([A-Z][\w'-]*(?: [A-Z][\w'-]*)?) /) || [])[1];
      if (!name) return;
      const card = document.createElement("div");
      card.className = "digest-card";
      const head = document.createElement("div");
      head.className = "digest-card-head";
      setLabel(head, `ph:user ${name}`);
      const offer = answerEl.querySelector("p:last-of-type");
      const body = [...answerEl.children].filter((el) => el.tagName === "P" && !(el === offer && el.textContent.trim().endsWith("?")));
      first.before(card);
      card.append(head, ...body);
    } else if (shape === "compare") {
      const block = answerEl.querySelector(".md-table-block");
      if (!block) return;
      block.classList.add("digest-table");
      block.dataset.tableView = "fit";
    }
  }

  //: **Short by default, More expands** (CHAT_PLAN B5): the lines past the
  //: short answer arrive cited and are folded here behind one plain-tier
  //: "Show five more", found by the bold label each opens with (the server's
  //: `support.more.labels`), so the marks inside them keep their numbers.
  //: Pressed, they show and the button stays (focus with it), reading "Show fewer".
  function digestMore(answerEl, more) {
    if (!answerEl || !more) return;
    const wanted = new Set((more.labels || []).map((l) => `${l}:`));
    //: A line said as prose has no bold label: found by the words it opens with.
    const starts = (more.starts || []).filter(Boolean);
    if (!wanted.size && !starts.length) return;
    //: The items of a list the overview tells its notes in fold too, one by one.
    const folded = [...answerEl.querySelectorAll(":scope > p, :scope > ul > li")].filter((p) => {
      const lead = p.firstElementChild;
      if (lead && lead.tagName === "STRONG" && p.firstChild === lead && wanted.has(lead.textContent.trim())) return true;
      const said = p.textContent.replace(/\s+/g, " ").trim();
      return starts.some((start) => said.startsWith(start));
    });
    if (!folded.length) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "linklike digest-more";
    setLabel(button, `ph:caret-down ${more.label}`);
    button.setAttribute("aria-expanded", "false");
    for (const p of folded) p.hidden = true;
    //: Under what it folds, open or shut (L-chat-8506): a "Show fewer" over its own lines read as the next ones' head.
    const last = folded[folded.length - 1];
    (last.tagName === "LI" ? last.parentElement : last).after(button);
    //: The button stays and toggles (INBOX 1767 a): it kept focus, so no folded
    //: line (the "More loosely related" label, say) takes a ring it never had.
    button.addEventListener("click", () => {
      const open = button.getAttribute("aria-expanded") !== "true";
      for (const p of folded) p.hidden = !open;
      button.setAttribute("aria-expanded", String(open));
      setLabel(button, open ? "ph:caret-up Show fewer" : `ph:caret-down ${more.label}`);
      if (!open) button.scrollIntoView({ block: "nearest" });
    });
  }
  //: A card of separate suggestions (`event.pick`, one item for each step): every row is ticked and can be left out, the
  //: Attach picker's row. Confirm posts the places ticked, never steps. `list.picks()` is null while all are.
  function actPickList(items, buttons) {
    const list = document.createElement("ul");
    list.className = "act-picks";
    const boxes = items.map((title) => {
      const row = document.createElement("li");
      const label = document.createElement("label");
      label.className = "note-picker-row";
      const box = Object.assign(document.createElement("input"), { type: "checkbox", checked: true, className: "visually-hidden note-picker-box" });
      //: A press in part says how many it will do; none ticked is nothing to confirm.
      box.addEventListener("change", () => {
        const on = boxes.filter((one) => one.checked).length;
        setLabel(buttons.firstChild, on < boxes.length ? `Confirm ${on} of ${boxes.length}` : "Confirm");
        buttons.firstChild.disabled = !on;
      });
      const text = document.createElement("span");
      text.className = "note-picker-text";
      text.textContent = title;
      const check = document.createElement("span");
      check.className = "note-picker-check";
      check.setAttribute("aria-hidden", "true");
      setLabel(check, "ph:check");
      label.append(box, text, check);
      row.appendChild(label);
      list.appendChild(row);
      return box;
    });
    list.picks = () => (boxes.every((box) => box.checked) ? null : boxes.flatMap((box, at) => (box.checked ? [at] : [])));
    return list;
  }
  window.AnswerKit.actPickList = actPickList;
  Object.assign(window, { digestShape, digestMore });
})();
