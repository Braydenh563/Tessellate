// skill-editor.js: the Settings skill form: fill it from a skill, reset it, the tool and verify pickers. Lazy: loaded by the
// skillEditor stand-in in skills.js the first time Settings, Skills is opened or a skill is edited. `editingSkillName` stays in
// skills.js (settings-controls-data.js reads it). Wrapped so its helpers add no globals.

(() => {
// Steps and inputs are edited as one-per-line text, which is the shape people
// already write a list in. An input is "name" or "name: the question to ask".
function inputsToText(inputs) {
  return (inputs || [])
    .map((item) => (item.label && item.label !== `${item.name}?` ? `${item.name}: ${item.label}` : item.name))
    .join("\n");
}

function startEditingSkill(skill) {
  editingSkillName = skill.name;
  // The form is folded until wanted (index.html, `#skill-add-fold`).
  const fold = $("skill-add-fold");
  if (fold) fold.open = true;
  $("skill-name").value = skill.name;
  $("skill-prompt").value = skill.prompt;
  $("skill-description").value = skill.description || "";
  $("skill-steps").value = (skill.steps || []).join("\n");
  $("skill-inputs").value = inputsToText(skill.inputs);
  renderSkillToolPicker(skill.tools || []);
  renderSkillVerifyPicker(skill.verify || null);
  $("skill-add").textContent = "Save changes";
  $("skill-cancel").classList.remove("hidden");
  $("skill-status").textContent = `Editing “${skill.name}”…`;
  $("skill-prompt").focus();
}

function stopEditingSkill() {
  editingSkillName = null;
  for (const id of ["skill-name", "skill-prompt", "skill-description", "skill-steps", "skill-inputs"]) {
    $(id).value = "";
  }
  renderSkillToolPicker([]);
  setSkillVerify(null);
  $("skill-add").textContent = "Add skill";
  $("skill-cancel").classList.add("hidden");
  $("skill-status").textContent = "";
}

// The tools a skill may use, as checkboxes over the real registry, so a
// skill cannot name a tool that doesn't exist, and picking them is a matter
// of reading rather than remembering.
async function renderSkillToolPicker(selected = []) {
  const box = $("skill-tool-list");
  if (!box) return;
  const chosen = new Set(selected);
  const catalog = await apiJson("/chat/tools").catch(() => null);
  box.replaceChildren();
  if (!catalog) {
    box.textContent = "Couldn't load the tools a skill can use. Close this and open it again.";
    return;
  }
  for (const tool of catalog) {
    const label = document.createElement("label");
    label.className = "setting-check";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = tool.name;
    input.checked = chosen.has(tool.name);
    const text = document.createElement("span");
    text.textContent = tool.name;
    text.title = tool.description;
    label.append(input, text);
    box.appendChild(label);
  }
}

//: **The skill's postcondition, in the editor** (CHAT_PLAN decision 10b).
//: `skills.normalise` has read and written a `verify` block since the harness
//: landed and nothing offered one, so only the shipped skills could say what
//: "it worked" means for them. The tool list comes from the server's own
//: catalog (`counts: true`) rather than a list written here, for the same
//: reason the tool picker does: a name typed into the frontend is a name that
//: drifts.
async function renderSkillVerifyPicker(block) {
  const select = $("skill-verify-tool");
  if (!select) return;
  const catalog = await apiJson("/chat/tools").catch(() => []);
  const counting = catalog.filter((tool) => tool.counts);
  select.replaceChildren();
  const none = document.createElement("option");
  none.value = "";
  none.textContent = "nothing (no check)";
  select.appendChild(none);
  for (const tool of counting) {
    const option = document.createElement("option");
    option.value = tool.name;
    option.textContent = tool.name;
    option.title = tool.description;
    select.appendChild(option);
  }
  setSkillVerify(block);
}

function setSkillVerify(block) {
  const spec = block || {};
  const expect = spec.expect || {};
  const [predicate, value] = Object.entries(expect)[0] || ["unchanged", true];
  $("skill-verify-tool").value = spec.tool || "";
  $("skill-verify-expect").value = predicate;
  $("skill-verify-value").value = predicate === "unchanged" ? 0 : Number(value) || 0;
  $("skill-verify-untagged").checked = Boolean((spec.args || {}).untagged);
  syncSkillVerifyRow();
}

//: The number is meaningless beside "unchanged", and a disabled control that
//: still shows a value reads as a setting that is being ignored, so it is
//: hidden rather than greyed. The same reasoning as the run dialog's own
//: optional rows.
function syncSkillVerifyRow() {
  const predicate = $("skill-verify-expect").value;
  $("skill-verify-value").classList.toggle("hidden", predicate === "unchanged");
}

Object.assign(skillEditor, { start: startEditingSkill, stop: stopEditingSkill, tools: renderSkillToolPicker, verify: renderSkillVerifyPicker, sync: syncSkillVerifyRow });
})();
