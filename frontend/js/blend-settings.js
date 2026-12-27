// blend-settings.js: Settings, for the blended design (blend.js calls it the first time Settings opens).
//
// **Settings is a page like the others.** A grey list beside the rail, the page's name large over one column of rows, and one
// "…" beside that name for whatever is pressed once a month. With no room for the list beside the page, the list is the page
// you go back to. Every control is the app's own, pressed from here.
(() => {
  const modal = $("settings-modal");
  const card = modal.querySelector(".modal-card");
  const nav = $("settings-nav");
  const field = $("settings-search");
  const beside = blend.two;
  const page = () => $(`settings-${currentSettingsSection}`);
  const shown = (b) => (b && !b.hidden && !b.classList.contains("hidden") ? b : null);
  const leave = () => $("settings-close").click();

  // --- the one menu ---------------------------------------------------------------------------------------------------------
  const rows = (put, rule) => {
    const listed = modal.hasAttribute("data-list");
    const dock = listed ? null : page()?.querySelector(":scope > .dock");
    const of = (selector) => shown(dock?.querySelector(selector));
    const reset = of(".settings-reset-section");
    const folds = of("[data-fold-all]");
    const see = of("#settings-peek");
    if (reset) put("ph ph-arrow-counter-clockwise", reset.textContent.trim(), reset);
    if (folds) put(folds.dataset.foldAll === "expand" ? "ph ph-arrows-out-line-vertical" : "ph ph-arrows-in-line-vertical", folds.dataset.foldAll === "expand" ? "Open every part" : "Close every part", folds);
    if (see) put("ph ph-eye", "See the page behind", see);
    if (of("[data-pop-out]")) put("ph ph-arrow-square-out", "Pop out", of("[data-pop-out]"));
    rule();
    put("ph ph-user-circle", "Your profile", $("settings-profile-btn"));
    put("ph ph-lifebuoy", "Ask how something works", $("settings-guide-btn"));
    rule();
    put("ph ph-arrow-left", "Back", shown($("settings-nav-back")));
    put("ph ph-arrow-right", "Forward", shown($("settings-nav-forward")));
    if (blend.wide.matches && window.panelId?.kit.panelAdopt.placeRows) put("ph ph-layout", "Position", { click: () => setTimeout(places) });
    if (blend.wide.matches) put("ph ph-minus", "Minimise", shown(card.querySelector(".panel-min")));
    put("ph ph-x", "Close settings", { click: leave });
  };
  //: Where the panel stands is a choice of five, so it has a menu of its own.
  const places = () => blend.menu(more, (put, rule) => {
    for (const row of window.panelId.kit.panelAdopt.placeRows(card)) {
      const [, icon, word] = /^ph:(\S+) (.*)$/.exec(row.label);
      //: The middle is where the ordinary design's box stood; here it is the whole page again.
      if (word.startsWith("Move the app")) rule();
      put(`ph ph-${icon}`, word.startsWith("Put back") ? "As a page" : word, { click: row.run, on: row.current });
    }
  }, "", "Position");
  const more = blend.button("dots-three", "", () => blend.menu(more, rows, "", "Settings"), "icon-only ghost blend-set-more");
  more.ariaLabel = more.title = "More for this page";
  more.setAttribute("aria-haspopup", "menu");
  more.lastChild.remove();

  // --- the page behind, seen whole ---------------------------------------------------------------------------------------------
  const peek = $("settings-peek");
  const back = () => modal.classList.contains("peeking") && (setSettingsPeek(false), more.focus({ preventScroll: true }), true);
  blend.watch(peek, { attributes: true, attributeFilter: ["aria-pressed"] }, () => {
    const on = peek.getAttribute("aria-pressed") === "true";
    (peek.querySelector(".ph-text") || peek.lastChild).textContent = on ? "Back to Settings" : "Peek";
    if (on) afterFrames(() => peek.focus({ preventScroll: true }), 2);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && back()) e.stopImmediatePropagation(), e.preventDefault();
  }, true);

  // --- the list, where it has no room beside the page -------------------------------------------------------------------------
  const word = blend.el("h2", "blend-set-word", "Settings");
  const up = blend.button("caret-left", "Settings", () => list(true), "ghost blend-set-back");
  const head = blend.el("div", "blend-set-head", up, word);
  card.prepend(head);
  const list = (on) => {
    modal.toggleAttribute("data-list", on && !beside.matches);
    seat();
    if (on && !beside.matches) afterFrames(() => nav.querySelector("button.active")?.focus({ preventScroll: true }), 1);
  };

  // --- each page ------------------------------------------------------------------------------------------------------------
  //: A page says its own name, so the app has no need to hide it; and a first part under the page's own name says nothing new.
  const last = (words) => words.trim().toLowerCase().split(" ").at(-1);
  const seat = () => {
    const at = page();
    const dock = at?.querySelector(":scope > .dock");
    if (!dock) return;
    (beside.matches ? dock : head).append(more);
    const title = dock.querySelector("h3");
    title?.classList.remove("jump-echo");
    const first = at.querySelector(".settings-group summary h3");
    first?.closest("details").classList.toggle("is-page", last(first.textContent) === last(title?.textContent || ""));
  };
  echoSettingsPaneTitle = seat;
  watchPaneHead = () => {};
  document.addEventListener("settings-section-shown", () => {
    if (modal.classList.contains("hidden")) return;
    //: Typing in the field turns the page behind the list; the list stays until something in it is pressed.
    if (!modal.hasAttribute("data-find")) modal.removeAttribute("data-list");
    afterFrames(seat, 1);
  });
  nav.addEventListener("click", (e) => e.target.closest("[data-section]") && list(false));

  //: Past the column there is room for the field where every other page has its box, or there is not.
  const roomy = window.matchMedia("(min-width: 1300px)");
  const aside = () => modal.toggleAttribute("data-aside", roomy.matches && !card.classList.contains("panel-sized-w"));
  roomy.addEventListener("change", aside);
  blend.watch(card, { attributes: true, attributeFilter: ["class"] }, aside);
  aside();

  // --- finding one ------------------------------------------------------------------------------------------------------------
  field.placeholder = "Find a setting";
  field.addEventListener("input", () => modal.toggleAttribute("data-find", Boolean(field.value.trim())));
  const done = () => {
    if (!field.value) return;
    field.value = "";
    field.dispatchEvent(new Event("input"));
    modal.removeAttribute("data-find");
  };
  //: A result taken is the end of the search.
  nav.addEventListener("click", (e) => {
    if (!e.target.closest(".settings-result")) return;
    list(false);
    setTimeout(done, 60);
  });
  document.addEventListener("pointerdown", (e) => modal.hasAttribute("data-aside") && modal.hasAttribute("data-find") && !nav.contains(e.target) && done());

  // --- opening and leaving ----------------------------------------------------------------------------------------------------
  //: The gear opens the list where that is a page of its own; a link to one setting opens the setting.
  let gear = false;
  $("settings-btn").addEventListener("click", () => (gear = true), true);
  let open = false;
  const opened = () => {
    const now = !modal.classList.contains("hidden");
    if (now === open) return;
    open = now;
    if (!open) return (gear = false), done();
    list(gear);
    afterFrames(() => (beside.matches ? nav.querySelector("button.active") : modal.hasAttribute("data-list") ? null : up)?.focus({ preventScroll: true }), 2);
  };
  $("phone-tab-dock")?.addEventListener("click", (e) => open && e.target.closest('[role="tab"]') && leave());
  beside.addEventListener("change", () => list(false));
  //: The first open was under way before this file was here.
  blend.settings = (first) => {
    if (first) gear = !beside.matches && currentSettingsSection === "general";
    opened();
  };
  blend.watch(modal, { attributes: true, attributeFilter: ["class"] }, () => blend.settings());
})();
