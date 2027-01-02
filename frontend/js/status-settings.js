// status-settings.js: the Settings pane's model-status draw (`renderSettings`, its Background tasks and Search and
// index halves). Moved out of status.js (LEDGER L-world-class-631) to come off the boot file: lazy, the
// `statusSettings` bundle with a stand-in in lazy-entries.js. Nobody reads a return value, and it draws only
// while Settings is open or being opened (status.js's poll, settings.js after its refresh).

(() => {
  function renderSettings() {
    const status = modelStatus;
    const ollamaLine = $("ollama-status");

    //: **Only "can't reach" when it cannot** (INBOX 435): this said the
    //: app's server was unreachable while the app was plainly running, on a
    //: first open before the status had answered and whenever a slow model
    //: server ran the poll past its budget.
    if (!status) {
      ollamaLine.textContent =
        {
          slow: "The model server is slow to answer. Checking again…",
          error: "Couldn't read the models' status. Checking again…",
          down: "Can't reach the Tessellate server.",
        }[modelStatusProblem] || "Checking the models…";
      ollamaLine.className = `status ${modelStatusProblem === "down" ? "off" : "is-checking"}`;
      renderSettings.retry(ollamaLine);
      //: The pane's shape under the line while it waits, never the line alone
      //: (DESIGN.md's list recipe). Not when the answer is a fault: a skeleton
      //: says "on its way", and "can't reach" is not that.
      if (modelStatusProblem === "down") clearSkeletons($("models-skeleton"));
      else showSkeletons($("models-skeleton"), 2);
      if (!modelStatusProblem) refreshModelStatus().then(() => settingsOpen() && renderSettings());
      return;
    }
    clearSkeletons($("models-skeleton"));

    // Name the backend that actually answered. Saying "Ollama not detected"
    // when the app was pointed at LM Studio sends people to install the wrong
    // thing (§6).
    const backend = { openai: "The model server", builtin: "The built-in model" }[status?.provider] || "Ollama";
    //: The dot is the line's class, as on the search engine line under it,
    //: not a typed "●"/"○" beside a CSS dot: two alphabets for one signal.
    //: Section 21 row 12: an address the person typed that nothing answers is
    //: a different problem from a server that is not started, and says so.
    ollamaLine.textContent = status.ollama_running
      ? `${backend} is running`
      : status.unreachable_hint || `${backend} isn't running`;
    ollamaLine.className = `status ${status.ollama_running ? "ok" : status.ollama_busy ? "is-checking" : "off"}`;
    //: With no model server running, the two optional ways to run a model here
    //: (extra-notice.js). Drawn when the answer changes, not on every poll.
    const noServer = !status.ollama_running && !status.ollama_busy;
    if (ollamaLine.dataset.noServer !== String(noServer)) {
      ollamaLine.dataset.noServer = String(noServer);
      //: One notice at a time (L-ui-modernisation-6973): the second takes the first's place once it is
      //: closed or has nothing to say; Settings, Packages lists both.
      $("xn-localllm")?.replaceChildren();
      if (!noServer) $("xn-needle")?.replaceChildren();
      else {
        extraNoticeMount($("xn-needle"), "needle").then(() => {
          if (ollamaLine.dataset.noServer === "true" && !$("xn-needle").querySelector(".extra-notice:not(.hidden)")) extraNoticeMount($("xn-localllm"), "localllm");
        });
      }
    }
    //: A slow poll keeps the last answer on screen (see refreshModelStatus), so
    //: the line says so instead of presenting a stale answer as fresh.
    if (modelStatusProblem === "slow") {
      ollamaLine.textContent = "The model server is slow to answer. Showing the last answer.";
      ollamaLine.className = "status is-checking";
    }
    //: K13: with no model, the line says what answers instead (ai/composer.py).
    //: The title is a short name (L-ui-modernisation-600); what answers instead is the line's description.
    if (aiIsOff()) {
      ollamaLine.title = "Built-in composer, no AI";
      ollamaLine.setAttribute("aria-description", "Until a model is connected, Atlas answers from your notes, without AI.");
    } else {
      ollamaLine.title = "";
      ollamaLine.removeAttribute("aria-description");
    }
    renderBackendPicker(status);
    //: The one-time question before search by meaning is downloaded
    //: (semantic-notice.js, lazy): opened while the server says it is owed,
    //: closed once it is answered.
    if (status.semantic_offer || lazyModuleLoads.has("semanticNotice")) semanticOffer(Boolean(status.semantic_offer), status.semantic_engine_moved);
    //: Search and index's half is drawn with that pane, now when it is built and at its build if not (L675).
    onSurface("settings-searchindex", renderSettings.index);
    // The "install Ollama" advice only helps someone who chose Ollama.
    $("ollama-help").classList.toggle(
      "hidden",
      status.ollama_running || status.provider !== "ollama"
    );
    $("models-config").classList.toggle("hidden", !status.ollama_running);
    // Downloads are an Ollama capability. Every other backend is handed a model
    // that is already on disk, so the panel hides rather than offering a button
    // that cannot work. With Ollama simply not running (audit 1028 E38) the
    // cards stay: choosing a model for this computer needs no backend, and
    // each Download waits with the reason on it.
    $("suggested-box").classList.toggle("hidden", status.supports_pull === false);

    //: Always, not only while a backend answers: the rows come from saved
    //: settings, and a person with the server down still needs to see and clear
    //: an override (WORLD_CLASS_PLAN 20, built).
    renderFeatureModels(status);
    settingsReadouts.smallModel?.();
    if (status.ollama_running) {
      renderChatModelPicker(status);
      renderUtilityModelPicker(status);
      renderVisionModelPicker(status);
    renderOcrModelPicker(status);
      //: Background tasks' picker, with that pane (L675).
      onSurface("settings-tasks", renderSettings.tasks);
      //: Both live in the lazy `settingsUi` file: one check that it has loaded
      //: covers the two (it has whenever Settings is open, the only time this runs).
      if (typeof renderSuggested === "function") {
        renderInstalledModels(status);
        renderSuggested(status);
      }
      renderModelSpec(status.chat_model);
    } else {
      $("installed-box").classList.add("hidden");
      $("model-spec").classList.add("hidden");
      $("model-spec-health").classList.add("hidden");
      //: The cards draw with no backend too (audit 1028 E38): what fits this
      //: computer needs none. `window.` because the file is lazy, as above.
      if (status.supports_pull !== false) window.renderSuggested?.(status);
    }
  }

  //: A status that could not be read offers to be read again (L-ui-modernisation-3121).
  renderSettings.retry = (line) => {
    if (modelStatusProblem) line.append(" ", smallButton("ph:arrow-clockwise Try again", "Check the models again", () => refreshModelStatus().then(() => settingsOpen() && renderSettings())));
  };

  renderSettings.tasks = () => modelStatus?.ollama_running && renderAutonomousModelPicker(modelStatus);

  //: The search engine's picker, the reindex box, the engine's error line and its one-click fix, in Search and index.
  renderSettings.index = () => {
    const status = modelStatus;
    if (!status) return;
    // The search engine is always adjustable: its recommended option is the
    // built-in one, which needs no Ollama. Only the Ollama half of it depends
    // on Ollama being up.
    if (typeof renderEmbeddingPicker === "function") renderEmbeddingPicker(status);
    renderReindex(status);
    const embeddingError = $("embedding-error");
    //: Said once (2026-12-22): a missing package is the notice above this one (`#xn-semantic`, with its Install),
    //: and an install under way is the health line's; this line is for an engine that is here and failing.
    const packageSays = status.embedding_backend !== "ollama" && status.builtin_embedding_installed === false;
    embeddingError.classList.toggle("hidden", !status.embedding_error || packageSays);
    //: A missing optional package arrives as a sentence the backend wrote for
    //: people ("Search by meaning is being installed..."), not an exception, so
    //: it is shown as it is with the one alternative that needs no install: an
    //: Ollama embedding model. Said even when Ollama is not running, because
    //: the owner's report was exactly that case ("no nomic-embed-text
    //: suggested") and the button below only exists while it is.
    //: The notice recipe's icon first (section 21 rows 1 and 2), then the line.
    embeddingError.title = "";
    const say = (text) => setLabel(embeddingError, `ph:warning ${text}`);
    if (status.embedding_error && /^Search by meaning/.test(status.embedding_error)) {
      //: The sentence is also read outside Settings, so it names this pane: here the switch is below.
      say(`${withoutEndStop(status.embedding_error).replace("in Settings, Search and index", "below")}.`);
      embeddingError.title = `Or ${status.ollama_running ? "" : "start Ollama and "}pick ${EMBEDDING_FALLBACK_MODEL}`;
    } else if (status.embedding_error) {
      say(
        `Search engine problem: ${status.embedding_error}: search by meaning is ` +
        "using keywords for now. Quick fix: switch the search engine below to " +
        "an Ollama search model (download nomic-embed-text from the list), " +
        "which runs fully offline. Full details in Settings, Logs."
      );
    }
    // The one-click version of the "quick fix" sentence above: only offered
    // when it can actually be carried out (Ollama has to be running to either
    // pull or use an Ollama embedding model), and not while the fix is
    // already running or already switched over.
    const fixRow = $("embedding-error-fix-row");
    const alreadyOnOllama = status.embedding_backend === "ollama"
      && status.embedding_model === EMBEDDING_FALLBACK_MODEL;
    fixRow.classList.toggle(
      "hidden",
      !status.embedding_error
        || !status.ollama_running
        || !status.supports_pull
        || embeddingFallbackRunning
        || alreadyOnOllama
    );
    stagePrimary("embedding-apply", "embedding-error-fix", !fixRow.classList.contains("hidden"));
    renderSearchEngineHealth(status);
  };

  //: The chat model picker; its one caller is `renderSettings` above, so it left the boot's ai-tools.js
  //: (2026-12-06, the gzip ratchet).
  function renderChatModelPicker(status) {
    const names = answeringNames(status);
    fillModelSelect($("chat-model-select"), names, null, status.chat_model);
    //: The name beside the model, which is INBOX 225's decision for this
    //: screen: the app speaks as Atlas everywhere else, and "Active: qwen2.5:7b"
    //: was the one place it went back to naming the machinery. Both halves are
    //: here on purpose, "which model" is the question this line exists to
    //: answer and the name alone would not answer it.
    //: Never chosen (a fresh install's default) is not "was running" (the
    //: owner, 2026-10-07); a start-up choice says why, once more, here.
    $("chat-model-note").textContent =
      status.chat_model_installed === false
        ? status.chat_model_chosen === false
          ? "No chat model is chosen yet. Pick one you have, or download one below."
          : `${aiNameNow()} was running “${status.chat_model}”, which is not installed any more. Pick another or download it below.`
        : `${aiNameNow()} answers with ${status.chat_model}${status.chat_model_chosen_why ? ` (chosen at start: ${status.chat_model_chosen_why})` : ""}.`;
    const note = $("chat-model-note").textContent.slice(0, -1);
    //: B65: "Use this model" needs a model to pick; "Stop the model" needs
    //: something to stop. Both were enabled with no model at all.
    $("chat-model-apply").disabled = !names.length;
    //: With one model and it already the one in use, the button has nothing to do.
    $("chat-model-apply").classList.toggle("hidden", names.length === 1 && names[0] === status.chat_model);
    const stop = $("chat-model-stop");
    const noModel = status.chat_model_installed === false;
    stop.disabled = noModel; // the rest waits for /activity, so a poll does not flicker it
    stop.title = noModel ? "No model is running" : "Stop and unload the model";
    //: Whether it is in memory now, beside its Stop (rule 5). Stop is live only
    //: while the model is in memory or an answer can still be stopped.
    apiJson("/activity", { silent: true })
      .then((body) => {
        const loaded = body && body.model ? body.model.loaded : null;
        const answering = ((body && body.jobs) || []).some((job) => job.stoppable);
        stop.disabled = noModel || !(loaded === true || answering);
        if (stop.disabled && !noModel) { stop.title = "Nothing to stop"; stop.setAttribute("aria-description", "The model is not loaded, and no answer is running"); }
        if (loaded === null || noModel) return;
        $("chat-model-note").textContent = `${note}${loaded ? ", which is ready now." : ", which loads when you ask."}`;
      })
      .catch(() => {
        stop.disabled = noModel;
      });
  }

  //: The Settings pane's model pickers and reindex line, out of ai-tools.js (boot gzip total, 2026-12-06): only renderSettings here draws them.
  function renderUtilityModelPicker(status) {
    const names = answeringNames(status);
    fillModelSelect(
      $("utility-model-select"),
      names,
      { value: "", label: "Same as chat model" },
      status.utility_model || ""
    );
    //: INBOX 277. The select shows what is stored; this line says what runs.
    //: The two differ exactly when smart model routing is off, and the server
    //: decides which (`ModelManager.utility_resolution`), so this only words
    //: the reason it was given rather than repeating the rule.
    const note = $("utility-model-note");
    if (!note) return;
    const resolved = status.utility_model_resolved || status.chat_model || "";
    const reasons = {
      routing_off: `Background jobs run on ${resolved}, the chat model, because “Use the {name:backgroundModel|low} for background jobs” is off.`,
      unset: `Background jobs run on ${resolved}, the chat model, until you choose another.`,
      chosen: `Background jobs run on ${resolved}.`,
    };
    appName.put(note, resolved ? reasons[status.utility_model_reason] || `Background jobs run on ${resolved}.` : "");
  }

  function renderVisionModelPicker(status) {
    const names = answeringNames(status);
    fillModelSelect(
      $("vision-model-select"),
      names,
      // The one model preference in this app that does NOT default to "same
      // as chat model" (model_manager.py's vision_model() explains why: a
      // chat model silently can't see images more often than it can).
      { value: "", label: "Auto-detect" },
      status.vision_model || ""
    );
    // Auto-detect is a choice with no fixed answer, say what it resolved to
    // right now, the same reason chat-model-note exists, rather than leaving
    // "Auto-detect" to mean nothing concrete in the UI.
    const note = $("vision-model-note");
    if (status.vision_model) {
      note.textContent = `Active: ${status.vision_model}`;
    } else if (status.vision_model_resolved) {
      note.textContent = `Auto-detect, currently ${status.vision_model_resolved}`;
    } else {
      note.textContent =
        "Auto-detect: no installed model reports it can see images yet.";
    }
  }

  // Separate from the vision picker above because the jobs are separate, see
  // ModelManager.ocr_model. "Automatic" here means something more specific than
  // the vision picker's "Auto-detect": it prefers an installed document reader
  // over a general vision model, because both report the same `vision`
  // capability and only one of them is built to transcribe a page.
  function renderOcrModelPicker(status) {
    const names = answeringNames(status);
    fillModelSelect(
      $("ocr-model-select"),
      names,
      { value: "", label: "Automatic" },
      status.ocr_model || ""
    );
    const note = $("ocr-model-note");
    if (status.ocr_model) {
      note.textContent = `Active: ${status.ocr_model}`;
    } else if (status.ocr_model_resolved) {
      note.textContent = `Automatic, currently ${status.ocr_model_resolved}`;
    } else {
      note.textContent =
        "Automatic: nothing installed can read text off a page yet.";
    }
  }

  function renderAutonomousModelPicker(status) {
    const names = answeringNames(status);
    //: The default names the model it falls back to, in the per-feature
    //: pickers' own words (INBOX 430, line 550; 444 decision 10, op4-1005): this
    //: is the pass's own override, not a second copy of Models' utility model,
    //: and naming the one in use shows the difference.
    const fallback = status.utility_model || status.chat_model;
    fillModelSelect(
      $("pref-autonomous-model"),
      names,
      { value: "", label: `Same as {name:backgroundModel|low}${fallback ? ` (currently ${fallback})` : ""}` },
      (window.prefsCache && window.prefsCache.autonomous_tasks_model) || ""
    );
  }

  //: Out of ai-tools.js (a boot file): this draw is its one caller.
  // The button lives in index.html (see `#reindex-box`) rather than being built
  // in script: `test_frontend_ids.py` refuses an id this file looks up that the
  // markup never declares, and it is right to, a control that exists only in
  // JS is one nobody can find by reading the page.
  //: The one call that rebuilds the index (the button below and the doctor's Re-index both come here).
  async function startReindex() {
    await apiJson("/models/reindex", { method: "POST" });
    toast("Rebuilding the search index…");
    refreshModelStatus?.();
  }

  function wireReindexButton() {
    const button = $("reindex-start");
    if (!button || button.dataset.wired === "1") return;
    button.dataset.wired = "1";
    setLabel(button, "ph:arrows-clockwise Rebuild search index");
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await startReindex();
      } catch (error) {
        // A 409 is not a failure to report as one: it means the thing the user
        // asked for is already happening.
        toast(error.message, error.status !== 409);
      } finally {
        button.disabled = false;
      }
    });
  }

  function renderReindex(status) {
    const box = $("reindex-box");
    const job = status.reindex;
    const running = job && job.status === "running";
    wireReindexButton();
    // The box is no longer only a progress readout, so it stays visible, the
    // heading and the progress bar are what come and go with the job.
    box.classList.remove("hidden");
    const heading = box.querySelector("h3");
    if (heading) heading.textContent = running ? "Getting your notes ready for search…" : "Search index";
    $("reindex-progress").classList.toggle("hidden", !running);
    $("reindex-label").classList.toggle("hidden", !running);
    $("reindex-start").classList.toggle("hidden", running);
    if (running) {
      $("reindex-progress").value = job.done;
      $("reindex-progress").max = Math.max(job.total, 1);
      $("reindex-label").textContent = `${job.done} of ${nounCount(job.total, "note")} ready`;
    }
    //: **Say when it is actually worth doing.** Asked for: "suggest rebuilding
    //: the search index upon large changes". The backend counts notes that
    //: arrived or vanished in bulk (`mark_index_stale`); this is the only place
    //: that counter is ever shown, and it says nothing at all until the count
    //: crosses the threshold the same module sets, a permanent nudge is
    //: furniture, and a nudge after every third note is noise.
    const stale = Number(status.index_stale_notes || 0);
    const threshold = Number(status.index_stale_suggest_at || 20);
    const staleLine = $("reindex-stale");
    if (staleLine) {
      const worth = !running && stale >= threshold;
      staleLine.classList.toggle("hidden", !worth);
      if (worth) {
        //: Through `setLabel`, because `.notice` carries its icon as a child
        //: element (the recipe, 07-whiteboard-misc.css) and `textContent` would wipe
        //: it and print the token.
        setLabel(
          staleLine,
          `ph:warning ${stale} notes have been added or removed in bulk since the ` +
            "last rebuild, search by meaning may miss them."
        );
      }
    }
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { renderSettings, startReindex });
})();
