// settings-drafts.js: Settings' "Draft with Atlas", for a template and for a persona, and "Add persona". Out of settings-controls.js. Wrapped,
// sharing `window.SettingsControlsKit` (`SC`), in the `settingsControls` bundle.

(() => {
  const { wire } = window.SettingsControlsKit;

  // ---- drafting into a form ----

  const read = (ids) => ids.map((id) => $(id).value);
  const put = (ids, words) => ids.forEach((id, i) => ($(id).value = words[i]));

  //: **Draft with Atlas** (INBOX 430; personas, the owner 2026-12-22): the button asks `path` for a draft and puts it in the form's own
  //: `fields`, never saved, so Add is still the person's decision. While it runs the button is Stop, which stops the model too
  //: (core/deadline.py); Undo puts back what the form held. `missing()` names what has to be typed first, `ask()` is the body,
  //: `take(reply)` answers `{ words, said }`: what goes in the fields and the line under them, with no `words` when nothing came.
  function drafts(id, { status, fields, path, missing, ask, take, label }) {
    let running = null;
    wire(id).addEventListener("click", async () => {
      if (running) return running.abort();
      const button = $(id);
      const line = $(status);
      const need = missing();
      line.classList.toggle("error", Boolean(need));
      if (need) {
        line.textContent = need.said;
        return $(need.field).focus();
      }
      running = new AbortController();
      const face = [...button.childNodes];
      button.style.minWidth = `${button.offsetWidth}px`; // Stop stays under the pointer that pressed it
      const { title } = button;
      button.replaceChildren();
      setLabel(button, "ph:stop-circle Stop");
      button.title = "Stop drafting; the form stays as it is";
      setLabel(line, "ph:spin Drafting…");
      try {
        const reply = await apiJson(path, { method: "POST", body: JSON.stringify(ask()), signal: running.signal });
        const { words, said } = take(reply);
        line.classList.toggle("error", !words);
        line.textContent = said;
        if (!words) return;
        const before = read(fields);
        let after = words;
        put(fields, words);
        offerUndo(label, `${label} in the form.`, () => {
          after = read(fields);
          put(fields, before);
          line.textContent = "The draft is undone.";
        }, () => {
          put(fields, after);
          line.textContent = said;
        });
      } catch (error) {
        const stopped = error.name === "AbortError";
        line.classList.toggle("error", !stopped);
        line.textContent = stopped ? "Stopped. The form is as it was." : error.message;
      } finally {
        running = null;
        button.replaceChildren(...face);
        button.title = title;
        button.style.minWidth = "";
      }
    });
  }

  // The body written from the name and the line; pressed again it asks for a different take on what is in the box.
  drafts("template-draft", {
    status: "template-status",
    fields: ["template-body"],
    path: "/templates/draft",
    label: "Drafted a template",
    missing: () => !$("template-name").value.trim() && { said: "Name it first, then Atlas can draft it.", field: "template-name" },
    ask: () => ({ name: $("template-name").value.trim(), description: $("template-description").value.trim(), current: $("template-body").value }),
    take: ({ content, reason }) =>
      content ? { words: [content], said: "Drafted. Edit it, press again for another version, then save." } : { said: reason || "The model wrote nothing." },
  });

  // ---- a persona, from a few words ----

  //: The name the last draft gave: a name the person typed is kept, one a draft gave is written again.
  let named = "";

  function personaDraft({ name, prompt, source, thin, reason }) {
    named = name;
    const next = thin ? "Say how it should talk, then press Add persona." : "Edit it, then press Add persona.";
    return {
      words: [name, prompt],
      said: source === "model" ? "Drafted. Edit it, press again for another version, then press Add persona." : `Drafted from your words alone: ${reason}. ${next}`,
    };
  }

  drafts("persona-draft", {
    status: "persona-draft-status",
    fields: ["persona-name", "persona-prompt"],
    path: "/personas/draft",
    label: "Drafted a persona",
    missing: () => $("persona-words").value.trim().length < 3 && { said: "Say a few words about it first, such as a blunt editor who hates adverbs.", field: "persona-words" },
    ask: () => {
      const name = $("persona-name").value.trim();
      return { words: $("persona-words").value.trim(), name: name === named ? "" : name, current: $("persona-prompt").value.trim() };
    },
    take: personaDraft,
  });

  wire("persona-words").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.isComposing) return;
    event.preventDefault();
    $("persona-draft").click();
  });

  async function addPersona() {
    const name = $("persona-name").value.trim();
    const prompt = $("persona-prompt").value.trim();
    const status = $("persona-status");
    const saved = (prefsCache && prefsCache.personas) || [];
    const wrong = !name || !prompt ? "Both a name and a prompt are needed." : rowEdit.taken("persona", name, [...Object.keys(builtinPersonas()), ...saved.map((p) => p.name)]);
    status.classList.toggle("error", Boolean(wrong));
    status.textContent = wrong;
    if (wrong) return;
    try {
      await savePersonaList([...saved, { name, prompt }]);
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message;
      return;
    }
    for (const id of ["persona-words", "persona-name", "persona-prompt"]) $(id).value = "";
    $("persona-draft-status").textContent = "";
    status.textContent = `Added “${name}”.`;
  }

  wire("persona-add").addEventListener("click", addPersona);
})();
