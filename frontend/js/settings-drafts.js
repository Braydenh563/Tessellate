// settings-drafts.js: Settings, Personas, "Add your own". Out of settings-controls.js. Wrapped, sharing `window.SettingsControlsKit` (`SC`), in the
// `settingsControls` bundle.

(() => {
  const { wire } = window.SettingsControlsKit;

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
    $("persona-name").value = "";
    $("persona-prompt").value = "";
    status.textContent = `Added “${name}”.`;
  }

  wire("persona-add").addEventListener("click", addPersona);
})();
