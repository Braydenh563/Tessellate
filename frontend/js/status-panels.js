// status-panels.js: the search engine health rows, the backend picker, the undo history menu and Email support report, moved out of status.js on 2026-10-12 (the model offer popover on 2026-10-30) for the boot gzip budget. Each is called for its effect: `lazy-entries.js` stands in until this loads.

//: **A report by email, with the bundle saved first** (INBOX 256, the owner:
//: "suggest that they download the support bundle and send it to my email
//: ... even open the email dialogue for them"). The bundle is a download,
//: never an attachment a page can add itself, so the order is: save it,
//: then open the person's mail app on a message that names the file to
//: attach. The address is also put on the clipboard, because a webview
//: without a mail handler opens nothing and says nothing.
async function emailSupportReport(about) {
  await downloadSupportBundle();
  //: The version is read off the page's own stamped script URL, the one
  //: thing every build carries without another request.
  const stamp = (document.querySelector('script[src*="app.js?v="]')?.getAttribute("src") || "").split("?v=")[1] || "";
  const subject = encodeURIComponent(`Tessellate report${stamp ? ` (${stamp.split("-")[0]})` : ""}`);
  const body = encodeURIComponent(
    (about ? `What happened: ${about}\n\n` : "What happened: \n\n") +
      "Attach tessellate-support-bundle.zip, which was just saved to your downloads.\n"
  );
  try {
    await navigator.clipboard?.writeText?.(SUPPORT_EMAIL);
  } catch {
    // no clipboard in this context: the address is in the toast below
  }
  const link = document.createElement("a");
  link.href = `mailto:${SUPPORT_EMAIL}?subject=${subject}&body=${body}`;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  toast(`Your mail app should open. The address, ${SUPPORT_EMAIL}, is on your clipboard too.`);
}

//: **The stack you can see.** Reported: the global undo is "significantly
//: outdated and dont register a lot of actions", and the second half of that
//: is that there was no way to *look*. A single button that says "Undo: moved
//: a note to the bin" tells you the last thing and nothing about the four
//: before it, so undoing three steps is three presses into the dark.
//:
//: Right-click, the same gesture the back/forward pair already uses for their
//: own history, and named in the tooltip so it is discoverable rather than
//: folklore. Picking a row undoes everything down to and including it, which
//: is what a history list means everywhere else.
function openUndoHistoryMenu(anchorEl) {
  const menu = $("undo-history-menu");
  if (!menu || !undoStack.length) return;
  const close = () => {
    const held = menu.contains(document.activeElement);
    menu.classList.add("hidden");
    if (held) anchorEl.focus({ preventScroll: true });
  };
  //: Newest first, because the newest is the one you are almost always
  //: reaching for and a list you have to read upwards is a list you misread.
  const rows = [...undoStack].reverse().map((action, offset) => {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "nav-history-item";
    row.setAttribute("role", "menuitem");
    setLabel(row, `ph:arrow-u-up-left ${action.label}`);
    row.title = offset === 0 ? "Undo this" : `Undo this and the ${offset} after it`;
    row.addEventListener("click", async () => {
      close();
      //: One at a time through `performUndo`, so a step that fails stops the
      //: run with the stack intact rather than leaving the notebook half
      //: rolled back: the same contract a single press already has.
      for (let step = 0; step <= offset; step += 1) {
        const before = undoStack.length;
        await performUndo();
        if (undoStack.length === before) break;
      }
    });
    return row;
  });
  menu.replaceChildren(...rows);
  menu.onkeydown = (event) => historyMenuKey(event, menu, rows, close);
  menu.classList.remove("hidden");
  placeHistoryMenu(menu, anchorEl.getBoundingClientRect());
  rows[0].focus({ preventScroll: true });
}

//: The focus is in the list from the moment it opens, so its keys are its own.
function historyMenuKey(event, menu, rows, close) {
  if (event.key === "Escape" || event.key === "Tab") {
    if (event.key === "Escape") event.preventDefault();
    event.stopPropagation();
    close();
    return;
  }
  const at = rows.indexOf(document.activeElement);
  const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: -1 }[event.key];
  if (to === undefined) return;
  event.preventDefault();
  event.stopPropagation();
  focusMenuItem(rows.at(to % rows.length), menu);
}

//: Four pixels from its button like every menu: above it in the status bar,
//: below it in the phone's header.
function placeHistoryMenu(menu, anchor) {
  const margin = 8;
  const below = anchor.top < window.innerHeight / 2;
  menu.style.top = below ? `${Math.round(anchor.bottom + 4)}px` : "auto";
  menu.style.bottom = below ? "auto" : `${Math.round(window.innerHeight - anchor.top + 4)}px`;
  menu.style.left = "0px";
  const left = Math.min(anchor.left, window.innerWidth - margin - menu.getBoundingClientRect().width);
  menu.style.left = `${Math.round(Math.max(margin, left))}px`;
}

// One plain-English line: which search engine is active and whether it works.
// The built-in engine runs without Ollama, so this shows in every state.
function renderSearchEngineHealth(status) {
  const el = $("search-engine-health");
  // The name comes from the server, never from a string in here: this line
  // said "Built-in (all-MiniLM)" for two model changes after the built-in
  // model stopped being all-MiniLM, and the only way to find out what was
  // really running was to watch it download in the log.
  const engine =
    status.embedding_backend === "ollama"
      ? `Ollama · ${status.embedding_model}`
      : `Built-in · ${status.active_embedding_model || "…"}`;
  let state = "not ready";
  let cls = "busy";
  if (status.embedding_ready) {
    //: No tick in front of the word. The line already carries `status ok`,
    //: which is the green, and a typed check beside it was the app saying the
    //: same thing twice in two different alphabets: one of the plainer signs
    //: of a UI assembled from whatever was to hand (INBOX 263).
    state = "ready";
    cls = "ok";
  } else if (status.embedding_warming) {
    state = "… warming up";
  } else if (status.embedding_backend !== "ollama" && status.builtin_embedding_installing) {
    state = "installing, search uses keywords until it is done";
  } else if (status.semantic_turned_off) {
    state = "turned off, search uses keywords (turn it on under Packages)";
  } else if (status.semantic_off) {
    state = "off, search uses keywords until you switch the download on";
    //: Nothing is coming, so no ring: the amber spinner read as a wait (2026-12-22).
    cls = "";
  } else if (status.embedding_backend !== "ollama" && status.builtin_embedding_installed === false) {
    //: "not ready" read as "wait", when nothing was coming (INBOX 431 (3)).
    state = "not installed, search uses keywords (install it under Packages)";
    cls = "error";
  } else if (status.embedding_error) {
    state = "not working, search uses keywords";
    cls = "error";
  }
  //: **In words: is it working, and how well** (INBOX 431 (3), the owner:
  //: "half the time I can't tell if it is working or how well"). How many
  //: notes it can find by meaning, a re-index's progress, and how the last
  //: search actually found its notes.
  const reindex = status.reindex;
  const cover = status.embedding_coverage;
  const parts = [state];
  if (reindex?.status === "running" && reindex.total) {
    parts.push(`reading ${reindex.done} of ${nounCount(reindex.total, "note")}`);
  } else if (status.embedding_ready && cover?.total) {
    parts.push(
      cover.indexed >= cover.total
        ? `all ${nounCount(cover.total, "note")} searchable by meaning`
        : `${cover.indexed} of ${nounCount(cover.total, "note")} searchable by meaning`
    );
  }
  const last = status.last_search?.mode;
  if (last) {
    parts.push(
      last === "keyword" ? "last search used keywords only"
        : last === "semantic" ? "last search matched by meaning"
          : "last search matched by meaning and keywords"
    );
  }
  const line = `Search engine: ${engine}: ${parts.join(", ")}`;
  //: A waiting state carries the ring beside its words, never the amber alone (L-ui-modernisation-1373).
  if (cls === "busy") setLabel(el, `ph:spin ${line}`);
  else el.textContent = line;
  el.className = cls ? `status ${cls}` : "status";
}

//: The address field's hint for `provider`; Built-in has no address (L-chat-873), so the field is off and says why.
function renderBackendPicker(status, picked = false) {
  const select = $("llm-provider-select");
  const url = $("llm-base-url");
  if (!select || !url) return;
  if (!picked && (backendFieldsDirty || document.activeElement === url)) return;
  select.value = status.provider || "ollama";
  // Show the address actually in use, but as a placeholder when it is just the
  // default: so the field stays empty and "blank means the usual one" keeps
  // being true after a round trip.
  const defaults = status.provider_default_base_urls || {};
  const fallback = defaults[select.value] || "";
  if (status.base_url && status.base_url !== fallback) {
    url.value = status.base_url;
  } else {
    url.value = "";
  }
  const builtin = select.value === "builtin";
  url.disabled = builtin;
  $("llm-provider-note").hidden = builtin; // "Blank for the usual port" is about an address
  url.placeholder = builtin ? "Runs inside the app" : fallback || "Default address";

  // Drawn from the status poll, not only from the Connect response. A warning
  // that shows once and disappears on the next reload is a warning about a
  // condition that has not gone away, and this one says the notes are leaving
  // the machine, which is the promise the whole app is built on.
  const privacy = $("llm-privacy-warning");
  if (privacy) {
    privacy.textContent = status.privacy_note || "";
    privacy.classList.toggle("hidden", !status.privacy_note);
  }
  const lock = $("local-only-ai");
  if (lock && document.activeElement !== lock) {
    lock.checked = status.local_only_ai !== false;
  }
}

//: The popover a model-gated control opens with no model (DOCUMENTS_PLAN 24
//: row 3); moved here for the boot gzip budget, a stand-in until it loads.
function openModelOffer(control) {
  closeHelpPopovers();
  const panel = document.createElement("div");
  panel.className = "help-body model-offer";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Needs a model");
  const why = document.createElement("p");
  why.textContent = `${control.dataset.needsModel}, and no model is connected. ${control.dataset.modelOffer}`.trim();
  const setUp = smallButton("ph:plugs Connect a model", "Open Settings at Models, where a local or remote model is connected", () => {
    entry.close();
    openSettingsModal("models");
  });
  setUp.classList.add("primary");
  panel.append(why, setUp);
  const entry = {
    panel,
    trigger: control,
    close() {
      openHelpPopovers.delete(entry);
      panel.remove();
      control.setAttribute("aria-expanded", "false");
    },
  };
  panel.style.visibility = "hidden";
  panel.classList.add("help-popover");
  (control.closest("dialog[open]") || document.body).appendChild(panel);
  panel.addEventListener("click", (event) => event.stopPropagation());
  openHelpPopovers.add(entry);
  control.setAttribute("aria-expanded", "true");
  placeHelpPopover(panel, control);
  setUp.focus();
}

//: A status-bar popover's head (INBOX 1603): name, actions, a close x. A sheet
//: has its own X, so it passes no panel. Here, not in menus.js, for the boot
//: budget: the Tray and Other devices load this before they draw.
function popoverHead(title, extras = [], panel = null) {
  const head = document.createElement("div");
  head.className = "popover-head";
  const name = document.createElement("strong");
  name.className = "popover-title";
  name.textContent = title;
  head.append(name, ...extras);
  if (panel) {
    const close = smallButton("ph:x", `Close ${title.toLowerCase()}`, () => {
      const entry = [...openHelpPopovers].find((open) => open.panel === panel);
      entry?.close();
      if (entry?.trigger.isConnected) entry.trigger.focus({ preventScroll: true });
    });
    close.classList.add("popover-close");
    head.append(close);
  }
  return head;
}
