// skill-editor.js: a skill's form, twice: Settings' "Add your own" (its markup is in settings.html) and the editor in a skill's own row
// (row-edit.js), with one tools picker and one "Check it worked" picker for both. Lazy: loaded by the skillEditor stand-in in skills.js
// the first time Settings, Skills is opened or a skill is edited. Wrapped so its helpers add no globals.

(() => {
  // Steps and inputs are edited as one-per-line text, which is the shape people
  // already write a list in. An input is "name" or "name: the question to ask".
  function inputsToText(inputs) {
    return (inputs || [])
      .map((item) => (item.label && item.label !== `${item.name}?` ? `${item.name}: ${item.label}` : item.name))
      .join("\n");
  }

  const same = (one, other) => JSON.stringify(one) === JSON.stringify(other);

  // The tools a skill may use, as checkboxes over the real registry, so a
  // skill cannot name a tool that doesn't exist, and picking them is a matter
  // of reading rather than remembering. `read` answers what was set until the
  // registry has loaded, and keeps a tool that is not in it (its server is off).
  //: A tool by its words, as Settings, Tools it can use writes it: `find_contradictions` is a name for the code.
  const toolWords = (name) => name.replace(/_/g, " ");
  function toolPicker(box) {
    let chosen = [];
    let names = null;
    const read = () => {
      if (!names) return chosen;
      const ticked = [...box.querySelectorAll("input:checked")].map((input) => input.value);
      const now = [...chosen.filter((name) => ticked.includes(name) || !names.has(name)), ...ticked.filter((name) => !chosen.includes(name))];
      return same(now, chosen) ? chosen : now;
    };
    async function set(selected = []) {
      chosen = selected;
      names = null;
      const catalog = await apiJson("/chat/tools").catch(() => null);
      box.replaceChildren();
      if (!catalog) {
        box.textContent = "Couldn't load the tools a skill can use. Close this and open it again.";
        return;
      }
      const find = Object.assign(document.createElement("input"), { type: "search", className: "tool-picker-find", placeholder: "Find a tool" });
      find.setAttribute("aria-label", "Find a tool");
      find.addEventListener("input", () => {
        const typed = find.value.trim().toLowerCase().replace(/_/g, " ");
        for (const row of box.querySelectorAll(".check-row")) row.classList.toggle("hidden", !row.dataset.find.includes(typed));
      });
      box.append(find);
      //: The chosen ones first, so what a skill may use reads without going through a hundred; then by name.
      const order = (tool) => (chosen.includes(tool.name) ? 0 : 1);
      for (const tool of [...catalog].sort((a, b) => order(a) - order(b) || a.name.localeCompare(b.name))) {
        const label = document.createElement("label");
        label.className = "check-row";
        const input = document.createElement("input");
        input.type = "checkbox";
        input.value = tool.name;
        input.checked = chosen.includes(tool.name);
        const text = document.createElement("span");
        text.textContent = toolWords(tool.name);
        text.title = tool.description;
        label.dataset.find = `${toolWords(tool.name)} ${tool.description || ""}`.toLowerCase();
        label.append(input, text);
        box.appendChild(label);
      }
      names = new Set(catalog.map((tool) => tool.name));
    }
    return { set, read };
  }

  //: **The skill's postcondition, in the editor** (CHAT_PLAN decision 10b).
  //: `skills.normalise` has read and written a `verify` block since the harness
  //: landed and nothing offered one, so only the shipped skills could say what
  //: "it worked" means for them. The tool list comes from the server's own
  //: catalog (`counts: true`) rather than a list written here, for the same
  //: reason the tool picker does: a name typed into the frontend is a name that
  //: drifts. `parts` is { tool, expect, value, untagged }.
  function verifyPicker(parts) {
    let given = null;
    let ready = false;
    //: The number is meaningless beside "unchanged", and a disabled control that
    //: still shows a value reads as a setting that is being ignored, so it is
    //: hidden rather than greyed.
    const sync = () => parts.value.classList.toggle("hidden", parts.expect.value === "unchanged");
    parts.expect.addEventListener("change", sync);
    const shown = () => {
      const tool = parts.tool.value;
      if (!tool) return null;
      const predicate = parts.expect.value;
      const block = { tool, expect: { [predicate]: predicate === "unchanged" ? true : Number(parts.value.value) || 0 } };
      if (parts.untagged.checked) {
        block.args = { untagged: true };
        //: `count_notes` answers a filtered question in `count` and an unfiltered
        //: one in `total`, and the verifier tries `total` first, so a filtered
        //: block that did not name its field would read the number it is
        //: filtering away from.
        block.field = "count";
      }
      return block;
    };
    let first = null;
    async function set(block = null) {
      given = block;
      ready = false;
      const catalog = await apiJson("/chat/tools").catch(() => []);
      parts.tool.replaceChildren(new Option("nothing (no check)", ""));
      for (const tool of catalog.filter((one) => one.counts)) {
        const option = new Option(toolWords(tool.name), tool.name);
        option.title = tool.description;
        parts.tool.appendChild(option);
      }
      const spec = given || {};
      const [predicate, value] = Object.entries(spec.expect || {})[0] || ["unchanged", true];
      parts.tool.value = spec.tool || "";
      parts.expect.value = predicate;
      parts.value.value = predicate === "unchanged" ? 0 : Number(value) || 0;
      parts.untagged.checked = Boolean((spec.args || {}).untagged);
      sync();
      first = shown();
      ready = true;
    }
    //: Untouched, it is the block that came in, whatever fields it carries.
    const read = () => (!ready || same(shown(), first) ? given : shown());
    return { set, read };
  }

  // ---- Settings, Skills, "Add your own" ----

  let add = null;

  function addPickers() {
    const box = $("skill-tool-list");
    if (add?.box !== box) {
      const [tool, expect, value, untagged] = ["tool", "expect", "value", "untagged"].map((part) => $(`skill-verify-${part}`));
      add = { box, tools: toolPicker(box), verify: verifyPicker({ tool, expect, value, untagged }) };
    }
    return add;
  }

  //: Empties the Add form. `pickersOnly`: its first draw, which leaves words already typed there.
  function blank(pickersOnly) {
    const { tools, verify } = addPickers();
    if (!pickersOnly) for (const id of ["skill-name", "skill-prompt", "skill-description", "skill-steps", "skill-inputs"]) $(id).value = "";
    return Promise.all([tools.set([]), verify.set(null)]);
  }

  async function addSkill() {
    const SC = window.SettingsControlsKit;
    const { tools, verify } = addPickers();
    const name = $("skill-name").value.trim();
    const prompt = $("skill-prompt").value.trim();
    const status = $("skill-status");
    const wrong = !name || !prompt ? "Both a name and a request are needed." : rowEdit.taken("skill", name, allSkills().map((skill) => skill.name));
    status.classList.toggle("error", Boolean(wrong));
    status.textContent = wrong;
    if (wrong) return;
    const check = verify.read();
    try {
      await saveSkillList([
        ...customSkills(),
        {
          name,
          prompt,
          description: $("skill-description").value.trim(),
          steps: SC.textToSteps($("skill-steps").value),
          tools: tools.read(),
          inputs: SC.textToInputs($("skill-inputs").value),
          ...(check ? { verify: check } : {}),
        },
      ]);
    } catch (error) {
      // The server validates both ways in, so this is the same message the AI
      // would get for the same mistake, an undeclared {{placeholder}}, say.
      status.classList.add("error");
      status.textContent = error.message;
      return;
    }
    await blank();
    status.textContent = `Added “${name}”.`;
  }

  // ---- a skill, in its own row ----

  function fold(title, said, open, ...body) {
    const details = Object.assign(document.createElement("details"), { className: "settings-fold", open });
    const summary = document.createElement("summary");
    summary.append(Object.assign(document.createElement("span"), { textContent: title }));
    details.append(summary, Object.assign(document.createElement("p"), { className: "muted", textContent: said }), ...body);
    return details;
  }

  //: Shut even with tools chosen, its count in the title: the whole registry put Save 6,000px down at 390.
  function buildTools(selected) {
    const box = Object.assign(document.createElement("div"), { className: "tool-picker" });
    const picker = toolPicker(box);
    picker.set(selected);
    return { el: fold(`Tools this skill may use (${selected.length ? `${selected.length} chosen` : "optional"})`, "Leave them all unticked to let it use whatever is on in Settings, Tools it can use.", false, box), read: picker.read };
  }

  function buildVerify(block) {
    const make = (tag, props, label) => {
      const el = Object.assign(document.createElement(tag), props);
      if (label) el.setAttribute("aria-label", label);
      return el;
    };
    const tool = make("select", {}, "Which tool reads the number");
    const expect = make("select", {}, "What that number should be");
    for (const [value, words] of [["unchanged", "unchanged"], ["min", "at least"], ["max", "at most"], ["equals", "exactly"]]) expect.append(new Option(words, value));
    const value = make("input", { type: "number", min: 0, max: 100000, step: 1, value: 0 }, "The number to compare against");
    const row = make("div", { className: "row" });
    row.append(make("span", { className: "muted", textContent: "Read" }), tool, make("span", { className: "muted", textContent: "and expect" }), expect, value);
    const untagged = make("input", { type: "checkbox" });
    const only = make("label", { className: "check-row" });
    only.append(untagged, make("span", { textContent: "Count only the notes with no tags" }));
    const picker = verifyPicker({ tool, expect, value, untagged });
    picker.set(block);
    return { el: fold("Check it worked (optional)", "When the run ends, the app reads one number back out of your notebook and checks it.", Boolean(block), row, only), read: picker.read };
  }

  async function editSkill(skill) {
    const SC = window.SettingsControlsKit;
    const list = $("skill-list");
    if (![...list.children].some((li) => li.dataset.rowKey === skill.name)) await renderSkillSettings();
    const others = allSkills().filter((one) => one.name !== skill.name).map((one) => one.name);
    return rowEdit.open({
      list,
      key: skill.name,
      label: `the “${skill.name}” skill`,
      title: `Edit ${skill.name}`,
      fields: [
        { name: "name", label: "Name", value: skill.name, max: 40, required: "A skill needs a name." },
        { name: "description", label: "One line about what it does (optional)", value: skill.description, max: 200 },
        { name: "prompt", label: "What it should do", value: skill.prompt, rows: 3, max: 2000, required: "Say what the skill should do." },
        { name: "steps", label: "Steps: one per line, in order (optional)", value: (skill.steps || []).join("\n"), rows: 4 },
        { name: "inputs", label: "Ask me for: one per line, as name or name: question (optional)", value: inputsToText(skill.inputs), rows: 2 },
        { name: "tools", build: () => buildTools(skill.tools || []) },
        { name: "verify", build: () => buildVerify(skill.verify || null) },
      ],
      check: ({ name }) => {
        const taken = rowEdit.taken("skill", name, others);
        return taken && [taken, "name"];
      },
      save: async (now) => {
        const steps = SC.textToSteps(now.steps);
        const next = { ...skill, ...now, steps, inputs: SC.textToInputs(now.inputs) };
        //: The old "may use tools" mark is worked out from steps and tools (skills.normalise), so it goes when they do.
        if ((skill.steps || []).length || (skill.tools || []).length) delete next.useTools;
        await saveSkillList(customSkills().map((one) => (one.name === skill.name ? next : one)));
        return { key: next.name };
      },
    });
  }

  Object.assign(skillEditor, { blank, add: addSkill, edit: editSkill });
})();
