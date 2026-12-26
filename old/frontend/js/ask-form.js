// ask-form.js: a form card in a chat answer (L-chat-2239). The server names the
// fields (`ai/forms.py`), this draws them with `.field`, and only the values go
// back; fetched by `renderActCard` with the first form.

(() => {
  let count = 0;

  function control(field) {
    if (field.type === "choice") {
      const select = document.createElement("select");
      if (!field.default) select.add(new Option(field.required ? "Choose one" : "None", ""));
      for (const o of field.options) select.add(new Option(o.label, o.value));
      select.value = field.default || "";
      return select;
    }
    const box = document.createElement(field.type === "long_text" ? "textarea" : "input");
    if (field.type === "long_text") box.rows = 3;
    else box.type = field.type === "text" ? "text" : field.type;
    if (field.type === "number") box.step = "any";
    box.value = field.default || "";
    if (field.help) box.placeholder = field.help;
    return box;
  }

  function tick(name, value, label, on) {
    const row = document.createElement("label");
    row.className = "setting-check";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.name = name;
    box.value = value;
    box.checked = on;
    row.append(box, ` ${label}`);
    return row;
  }

  function fieldset(legend) {
    const set = document.createElement("fieldset");
    set.append(Object.assign(document.createElement("legend"), { textContent: legend }));
    return set;
  }

  function draw(form, fields) {
    let group = null;
    let set = null;
    for (const field of fields) {
      if (field.group !== group) {
        group = field.group;
        set = group ? fieldset(group) : null;
        if (set) form.append(set);
      }
      let node;
      if (field.type === "checkbox") node = tick(field.name, "on", field.label, Boolean(field.default));
      else if (field.type === "multi_choice") {
        node = fieldset(field.label);
        for (const o of field.options) node.append(tick(field.name, o.value, o.label, (field.default || []).includes(o.value)));
      } else {
        node = document.createElement("label");
        node.className = "field";
        const box = control(field);
        box.name = field.name;
        box.required = Boolean(field.required);
        node.append(Object.assign(document.createElement("span"), { textContent: field.label }), box);
      }
      (set || form).append(node);
    }
  }

  function read(form, fields) {
    const values = {};
    for (const field of fields) {
      const boxes = [...form.elements].filter((box) => box.name === field.name);
      if (field.type === "checkbox") values[field.name] = boxes[0].checked;
      else if (field.type === "multi_choice") values[field.name] = boxes.filter((box) => box.checked).map((box) => box.value);
      else values[field.name] = boxes[0].value;
    }
    return values;
  }

  function renderFormCard(holder, event, post) {
    const spec = event.form;
    const card = document.createElement("div");
    card.className = "tool-confirm chat-form";
    const form = document.createElement("form");
    form.setAttribute("aria-label", spec.title);
    draw(form, spec.fields);
    const problem = document.createElement("p");
    problem.className = "chat-form-problem";
    problem.setAttribute("role", "alert");
    const row = document.createElement("div");
    row.className = "row";
    const submitButton = smallButton(spec.submit, "Use these answers", () => {}, false);
    submitButton.type = "submit";
    const skip = smallButton("Cancel", "Don't do this", () => {
      chatHistoryToSend.settle(card, event, "cancelled");
      card.replaceWith(toolChip("ph:x Cancelled: nothing was changed."));
      document.getElementById("chat-input")?.focus();
    });
    row.append(submitButton, skip);
    form.append(problem, row);
    form.addEventListener("submit", (submit) => {
      submit.preventDefault();
      submitButton.disabled = true;
      problem.textContent = "";
      post(read(form, spec.fields))
        .then((result) => settle(card, event, result))
        .catch((error) => {
          submitButton.disabled = false;
          problem.textContent = error.message;
          if (error.status === 409) for (const box of form.elements) box.disabled = true;
        });
    });
    if (event.state === "expired") {
      for (const box of form.elements) box.disabled = true;
      problem.textContent = event.notice;
    }
    //: A due answer's Done and Snooze wait behind one press: the answer is what was asked for.
    if (spec.kind === "due") {
      const fold = document.createElement("details");
      const summary = document.createElement("summary");
      summary.className = "fold-summary";
      summary.textContent = spec.title;
      fold.append(summary, form);
      card.append(fold);
    } else {
      const title = document.createElement("p");
      title.id = `chat-form-${++count}`;
      title.textContent = spec.title;
      card.append(title, form);
    }
    holder.appendChild(card);
    chatScrollToEnd();
  }

  //: Sent: an `ask` form's answers are the next message; an act is drawn as any done card, with Undo.
  function settle(card, event, result) {
    chatHistoryToSend.settle(card, event, "done", { made: result.made });
    if (result.reply) {
      const chat = card.closest("#chat-messages");
      card.replaceWith(toolChip("ph:check Sent."));
      return void (chat ? sendChatMessage(result.reply) : askQuestion(result.reply));
    }
    refreshAfterToolChanges();
    const slot = document.createElement("div");
    card.replaceWith(slot);
    renderActCard(slot, { ...event, form: null, state: "done", fresh: true, steps: result.steps, summary: result.summary, undo: result.undo });
    slot.querySelector("button")?.focus();
  }

  renderActCard.form = renderFormCard; // on the card function, not one more shared name
})();
