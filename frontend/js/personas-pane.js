// personas-pane.js: Settings, Personas (the built-in and custom persona list with inline edit), moved out of sheets-selects.js on 2026-10-12 for the boot gzip budget. Drawn when the pane opens and awaited or ignored by every caller: `LAZY_ENTRY_POINTS.personasPane` (app.js) stands in. `builtinPersonas` stays in sheets-selects.js; the inline edit is row-edit.js's.

//: The names the pickers offer, from what is already in memory.
(() => {
  function personaNamesNow() {
    const custom = ((prefsCache && prefsCache.personas) || []).map((p) => p.name);
    return [...new Set([...Object.keys(builtinPersonas()), ...custom])];
  }

  async function savePersonaList(personas) {
    await apiJson("/preferences", {
      method: "PUT",
      body: JSON.stringify({ personas }),
    });
    await renderPersonas();
    personaOptions();
  }

  //: **Thinking words: one per line, the plain-text shape the backend itself stores
  //: them in** (`PersonaItem.thinking_words`), rather than comma-separated, since a
  //: phrase can itself contain a comma ("Reading, then re-reading" is a fine
  //: thinking word). Left empty means "use the default list, or this built-in's own".
  function wordsOf(text) {
    return text.split("\n").map((w) => w.trim()).filter(Boolean);
  }

  //: The backend's own rule (`PersonaItem._bounded_thinking_words`), checked here
  //: too so a mistake reads as one clear sentence beside the box.
  function wordsWrong(text) {
    const words = wordsOf(text);
    const { words_min: min, words_max: max, word_chars: long } = prefs.limits;
    if (words.length && (words.length < min || words.length > max)) {
      return `${nounCount(words.length, "word")}: use ${min} to ${max}, or leave it empty for the default list.`;
    }
    const tooLong = words.find((w) => w.length > long);
    if (tooLong) return `“${tooLong}” is longer than ${long} characters.`;
    //: Built from its code point, not typed literally: this file is
    //: itself swept for the character by `tests/test_no_em_dashes.py`.
    const emDash = String.fromCharCode(8212);
    const badWord = words.find((w) => w.includes("!") || w.includes(emDash));
    return badWord ? `“${badWord}”: no exclamation marks or em dashes.` : "";
  }

  //: "Suggest with Atlas" under the thinking words: about sixteen, put in the box to be edited, never saved.
  function suggestWords(persona, wordsBox, now) {
    const wrap = Object.assign(document.createElement("div"), { className: "row" });
    const said = Object.assign(document.createElement("span"), { className: "status" });
    said.setAttribute("role", "status");
    const suggest = smallButton("Suggest with Atlas", "Write about sixteen, in this persona's voice", async () => {
      suggest.disabled = true;
      setLabel(said, "ph:spin Asking the model…");
      try {
        const prompt = now().prompt || persona.prompt;
        const reply = await apiJson("/personas/suggest-thinking-words", { method: "POST", body: JSON.stringify({ name: persona.name, prompt }) });
        if (reply.thinking_words?.length) {
          wordsBox.value = reply.thinking_words.join("\n");
          wordsBox.dispatchEvent(new Event("input", { bubbles: true }));
          said.textContent = `${reply.thinking_words.length} suggested. Edit any of them, then Save.`;
        } else {
          said.textContent = "The model didn't suggest any this time. Try again, or write your own.";
        }
      } catch (error) {
        said.textContent = error.message || "Couldn't reach the model.";
      } finally {
        suggest.disabled = false;
      }
    });
    suggest.dataset.needsModel = "Suggesting words needs a model";
    wrap.append(suggest, said);
    queueMicrotask(syncModelGatedControls); // once it is in the page
    return wrap;
  }

  function editPersona(persona) {
    rowEdit.open({
      list: $("persona-list"),
      key: persona.name,
      label: `the “${persona.name}” persona`,
      title: `Edit ${persona.name}`,
      fields: [
        { name: "prompt", label: "How this persona speaks and works", value: persona.prompt, rows: 5, max: 2000, required: "A persona needs its prompt." },
        {
          name: "words",
          label: `Thinking words (one per line, ${prefs.limits.words_min} to ${prefs.limits.words_max})`,
          value: (persona.thinkingWords || []).join("\n"),
          rows: 6,
          hint: "Shown beside the thinking dots while this persona answers. Leave empty to use the default list.",
          after: ({ control }, now) => suggestWords(persona, control, now),
        },
      ],
      check: ({ words }) => {
        const wrong = wordsWrong(words);
        return wrong && [wrong, "words"];
      },
      save: ({ prompt, words }) => {
        const next = { name: persona.name, prompt, thinking_words: wordsOf(words) };
        const before = (prefsCache && prefsCache.personas) || [];
        const at = before.findIndex((p) => p.name === persona.name);
        return savePersonaList(at < 0 ? [...before, next] : before.with(at, next));
      },
    });
  }

  //: `read`: the Settings section's GET of the preferences already on its way (renderPrefs), so the pane does not
  //: ask for the same document twice (INBOX 1696 f); without one (a save, an edit) it asks.
  //: A built-in persona back to what it came as. The words the person wrote go, so it is asked first.
  async function resetPersona(persona, custom) {
    const items = [{ key: "edit", label: `Your changes to ${persona.name}`, detail: persona.prompt.slice(0, 90) }];
    const picked = await askReset("Reset persona", items, { note: "Turn off to keep your version." });
    if (!picked) return;
    await savePersonaList(custom.filter((p) => p.name !== persona.name));
  }

  async function renderPersonas(read) {
    //: The greeting picker is filled before the wait, not after it (the owner:
    //: "the dashboard greeting persona selection box is broken and there is no
    //: avatar next to it ... it sometimes works and sometimes doesnt"). It was
    //: filled at the end of this function, after `GET /preferences` and after
    //: the whole persona list was built, so on a busy server, or if anything in
    //: the list threw, the section showed an empty select and an empty face.
    renderDashboardPersonaSelect(personaNamesNow());
    const list = $("persona-list");
    showSkeletons(list, 3, "li");
    prefsCache = await (read?.then(() => prefsCache) || apiJson("/preferences")).catch(() => prefsCache);
    clearSkeletons(list);
    const custom = (prefsCache && prefsCache.personas) || [];
    const overrides = new Map(custom.map((p) => [p.name, p]));

    const rows = [
      ...Object.keys(builtinPersonas()).map((name) => ({
        name,
        builtin: true,
        overridden: overrides.has(name),
        prompt: overrides.has(name) ? overrides.get(name).prompt : builtinPersonas()[name],
        //: Pre-filled from the built-in's own list, the same way `prompt`
        //: above is: editing and saving turns that pre-fill into a real
        //: override, exactly as editing the pre-filled prompt already does.
        thinkingWords: overrides.has(name)
          ? overrides.get(name).thinking_words || []
          : builtinThinkingWords()[name] || DEFAULT_THINKING_WORDS,
      })),
      ...custom
        .filter((p) => !(p.name in builtinPersonas()))
        .map((p) => ({ ...p, builtin: false, overridden: false, thinkingWords: p.thinking_words || [] })),
    ];

    renderDashboardPersonaSelect(rows.map((p) => p.name));

    const faces = [];
    const drawn = [];
    for (const persona of rows) {
      const li = rowEdit.row(document.createElement("li"), persona.name);
      const row = document.createElement("div");
      row.className = "entry-meta persona-row";
      //: Each persona its own mark, so a list of them is told apart at a
      //: glance; the app's own emblem for its own voice.
      const mark = document.createElement("span");
      mark.className = "persona-mark";
      //: 36px in the Settings list (the owner: "enlarge the avatar icons on
      //: personas in settings a bit"): a row there has the room, and a face
      //: at 20px was a coloured dot with a smile.
      faces.push([mark, persona.name]);
      row.append(mark, chip(persona.name, "item-title"));
      if (!persona.builtin || persona.overridden) row.appendChild(chip(persona.builtin ? "Edited" : "Yours", "item-label"));
      const note = document.createElement("span");
      note.className = "muted persona-preview";
      note.textContent = persona.prompt;
      row.appendChild(note);

      const actions = document.createElement("span");
      actions.className = "entry-actions";
      actions.appendChild(
        rowEdit.button(persona.name, () => editPersona(persona))
      );
      if (persona.builtin && persona.overridden) {
        actions.appendChild(
          smallButton("Reset", "Restore the default prompt", () => resetPersona(persona, custom))
        );
      }
      if (!persona.builtin) {
        actions.appendChild(
          smallButton("Delete", "Remove this persona", async () => {
            if (!(await confirmDialog(`Delete the “${persona.name}” persona?`))) return;
            await savePersonaList(custom.filter((p) => p.name !== persona.name));
          })
        );
      }
      li.append(row, actions);
      drawn.push(li);
    }
    rowEdit.fill(list, drawn);
    //: **The faces after the rows' frame** (INBOX 1696 f): a new face is measured where it is drawn, and measured
    //: straight after the rows were written it paid the page's style and layout (89 to 113 ms forced at 4x CPU).
    //: One a frame: a new face is 15 to 30 ms at 4x on its own, so five in one task were a long one again. The face fills its holder: 36 on desktop, 44 on a phone (L-chat-523).
    const next = () => faces.length && (([holder, name]) => (fillPersonaMark(holder, name, holder.offsetWidth || 36), afterFrames(() => setTimeout(next), 1)))(faces.shift());
    afterFrames(() => setTimeout(next), 1);
  }

  // A second, independent picker (asked for directly): the dashboard greeting
  // otherwise always spoke in whichever persona Chat had active, with no way
  // to give the notebook's own front page a different voice. "" means "no
  // override" and falls back to active_persona server-side, same clear-with-
  // empty-string convention display_name/dashboard_persona already share.
  function renderDashboardPersonaSelect(names) {
    const select = $("dashboard-persona-select");
    const current = (prefsCache && prefsCache.dashboard_persona) || "";
    select.replaceChildren();
    const sameAsChat = document.createElement("option");
    sameAsChat.value = "";
    sameAsChat.textContent = "Same as Chat";
    select.appendChild(sameAsChat);
    for (const name of names) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      select.appendChild(option);
    }
    //: A saved name that is no longer in the list (the built-in was
    //: "Librarian" before it became Atlas; a custom persona can be deleted)
    //: left the select with no selected option, which the enhanced opener
    //: drew as an empty box with a chevron (the owner, 2026-09-14: "this
    //: dashboard welcome message persona dropdown box is broken visually").
    //: The old built-in reads as the new one; anything else unknown reads as
    //: "Same as Chat", which is what the server falls back to as well.
    const wanted = personaDisplayName(current) === current || current === "Librarian" ? personaDisplayName(current) : current;
    select.value = names.includes(wanted) ? wanted : "";
    paintDashboardPersonaMark({ later: true });
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { renderPersonas, savePersonaList });
})();
