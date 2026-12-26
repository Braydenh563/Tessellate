// feature-model-sheet.js: the per-feature model chooser sheet, moved out of ai-tools.js on 2026-10-12 for the boot gzip budget. Opened by a click or a menu row, return unread: `lazy-entries.js` stands in.

//: **The inline picker, one sheet for every surface.** Decision 4: "easily
//: altered" means not walking to Settings, and the way in is the surface's own
//: ⋯ rather than a new control in its chrome. `openSheet` is DESIGN.md's
//: recipe for a panel of choices and it is the one shape that works in all
//: three places, two of which hold a `kebabMenu` and one a `details.dock-menu`
//: that cannot nest a second menu inside itself.
(() => {
  //: With no server answering, the sheet's names are the ones it last had (`featureModels.take`): said here, with both ways on.
  function noServerWays(key, close) {
    const why = document.createElement("p");
    why.className = "muted";
    why.textContent = modelStatus?.ollama_running !== false
      ? "No models are installed."
      : featureModelNames.length
        ? "The model server isn't answering. These are the models it last had, and the composer answers until it is back."
        : "The model server isn't answering, so the composer answers.";
    const ways = document.createElement("div");
    ways.className = "sheet-list";
    ways.append(
      sheetRow("ph ph-plugs", "Connect a model", () => {
        close();
        openSettingsModal("models");
      }),
      sheetRow("ph ph-arrow-clockwise", "Try again", async () => {
        close();
        await refreshModelStatus();
        openFeatureModelSheet(key);
      })
    );
    return [why, ways];
  }

  function openFeatureModelSheet(key) {
    const row = featureModelRow(key);
    if (!row) {
      //: The words named the place; the button goes there (a toast action, not a link in prose).
      toastAction("Models aren't available yet.", "Open Settings, Models", () => openSettingsModal("models"));
      return;
    }
    openSheet({
      label: `Model for ${row.label}`,
      sub: featureModelState(row),
      name: `feature-model-${key}`,
      build: (card, close) => {

        const list = document.createElement("div");
        list.className = "sheet-list";
        list.appendChild(
          sheetRow(
            row.overridden ? "ph ph-arrow-counter-clockwise" : "ph ph-check",
            // The choice, not the state: the line under the title already says
            // which model is in use, so this row names what pressing it does.
            `Default (${row.inherits})`,
            () => {
              close();
              if (row.overridden) applyFeatureModel(key, "");
            }
          )
        );
        if (row.composer) {
          const chosen = row.override_kind === "composer";
          list.appendChild(
            sheetRow(chosen ? "ph ph-check" : "ph ph-notebook", featureModels.composerLabel, () => {
              close();
              if (!chosen) applyFeatureModel(key, featureModels.follow.composer);
            })
          );
        }
        //: The two "Same as ..." rows (INBOX 430): a feature that wants to
        //: follow a role other than its own, on purpose, rather than being
        //: pinned to one model that goes stale the moment that role changes.
        //: The Chat tab's own sheet leaves "Same as chat model" out: for the
        //: chat feature it is the Default row said twice (wc2-1110).
        if (key !== "chat") {
          list.appendChild(
            sheetRow(
              row.override_kind === "chat" ? "ph ph-check" : "ph ph-arrows-clockwise",
              "Same as chat model",
              () => {
                close();
                if (row.override_kind !== "chat") applyFeatureModel(key, featureModels.follow.chat);
              }
            )
          );
        }
        list.appendChild(
          sheetRow(
            row.override_kind === "utility" ? "ph ph-check" : "ph ph-arrows-clockwise",
            "Same as {name:backgroundModel|low}",
            () => {
              close();
              if (row.override_kind !== "utility") applyFeatureModel(key, featureModels.follow.utility);
            }
          )
        );
        for (const name of featureModelNames) {
          const chosen = row.override_kind === "model" && row.override_value === name;
          list.appendChild(
            sheetRow(chosen ? "ph ph-check" : "ph ph-cube", name, () => {
              close();
              if (!chosen) applyFeatureModel(key, name);
            })
          );
        }
        card.appendChild(list);
        if (modelStatus?.ollama_running === false || !featureModelNames.length) card.append(...noServerWays(key, close));
      },
    });
  }

  //: The dock pills (the owner, 2026-11-12: "Yes, a dock pill"): the feature's resolved model (its own pick,
  //: else its role's) as the `#chat-active-model` recipe, hidden while no model server answers, as that pill is.
  //: Moved here from ai-tools.js (L624): ai-tools.js fetches this file when the notes or documents surface is
  //: built, and calls `syncFeatureModelSelects.pills?.()` on every poll. A property, not a global.
  function syncFeatureModelPills() {
    for (const pill of document.querySelectorAll("[data-feature-pill]")) {
      const row = featureModelRow(pill.dataset.featurePill);
      const off = !row || modelStatus?.ollama_running === false;
      pill.hidden = off;
      if (off) continue;
      pill.textContent = shortModelName(row.model);
      pill.title = `${row.label} runs on ${row.model}${row.overridden ? "" : ", inherited"}: press to change it`;
    }
  }
  syncFeatureModelSelects.pills = syncFeatureModelPills;
  syncFeatureModelPills();
  document.addEventListener("click", (event) => {
    const pill = event.target.closest?.("[data-feature-pill]");
    if (pill) openFeatureModelSheet(pill.dataset.featurePill);
  });

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { openFeatureModelSheet });
})();
