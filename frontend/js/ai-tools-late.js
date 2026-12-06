// ai-tools-late.js: functions of ai-tools.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// The button lives in index.html (see `#reindex-box`) rather than being built
// here: `test_frontend_ids.py` refuses an id this file looks up that the
// markup never declares, and it is right to, a control that exists only in
// JS is one nobody can find by reading the page.
function wireReindexButton() {
  const button = $("reindex-start");
  if (!button || button.dataset.wired === "1") return;
  button.dataset.wired = "1";
  setLabel(button, "ph:arrows-clockwise Rebuild search index");
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await apiJson("/models/reindex", { method: "POST" });
      toast("Rebuilding the search index…");
      refreshModelStatus?.();
    } catch (error) {
      // A 409 is not a failure to report as one: it means the thing the user
      // asked for is already happening.
      toast(error.message, !/already running/i.test(error.message || ""));
    } finally {
      button.disabled = false;
    }
  });
}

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
