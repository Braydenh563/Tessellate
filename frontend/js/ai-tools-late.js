// ai-tools-late.js: functions of ai-tools.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: A search model switch is a step (L-ui-modernisation-320). Search keeps the
//: old model until the new set is built, so Undo first stops a switch still
//: running (nothing has changed yet) and otherwise switches back, which reads
//: every note again like any switch. Redo makes the same switch again.
function offerEmbedSwitchUndo(line, status, redo) {
  const ollama = status?.embedding_backend === "ollama";
  const before = { backend: ollama ? "ollama" : "fastembed", model: (ollama ? status.embedding_model : status?.active_embedding_model) || null };
  const back = async () => {
    const stop = await apiJson("/tasks/cancel", { method: "POST", body: JSON.stringify({ kind: "embed-switch" }) }).catch(() => ({}));
    if (!stop.stopped) await api("/models/embedding-backend", { method: "POST", body: JSON.stringify(before) });
    refreshModelStatus();
  };
  offerUndo("Switched the search model", line, back, () => Promise.resolve().then(redo).then(refreshModelStatus));
}

//: What a row says about itself under its name. This is the fact the control
//: beside it cannot carry: a select showing "llama3.2" looks the same whether
//: that name was chosen for this feature, arrived from the chat model, or is
//: this feature explicitly following the *other* role on purpose.
function featureModelState(row) {
  if (row.override_kind === "chat") return `Same as chat model (currently ${row.model})`;
  if (row.override_kind === "utility") return `Same as utility model (currently ${row.model})`;
  return row.overridden
    ? `Its own model: ${row.model}`
    : `Inherited: ${row.inherits}`;
}

//: The Settings pane's draw of the per-feature model rows (statusSettings and settingsControls bundles carry this file).
function renderFeatureModels(status) {
  featureModelRows = status.feature_models || [];
  featureModelNames = (status.installed_models || []).map((m) => m.name);
  featureModelFollow = status.feature_model_follow || featureModelFollow;
  syncFeatureModelSelects();
  //: The rows themselves are Settings' own (settings-controls-panes.js registers
  //: them); this file also rides two bundles without it, so the call is the
  //: registry's, which is empty until Settings is in.
  settingsReadouts.featureRows?.(status);
}
