// phone-settings-jump.js: the phone's Settings section jump list, out of phone-shell.js whole (L624 size cap).
// Classic script like its host; it builds the list at load (the Settings markup is above the scripts), so it sits just before phone-shell.js, which it never calls.

// --- the settings section jump list -------------------------------------------
// UI_MODERNISATION_PLAN.md Phase 9, band 4.
//
// **This one already existed, and that was not the same as it being good
// enough.** Below 640 the Settings dialog already collapses to a single
// column with the seventeen sections laid out as a strip that scrolls
// sideways, and the comment on that rule explains why a vertical list was
// worse: stacked, the nav's natural height is about 700px and the content
// pane was left twenty pixels tall.
//
// The strip fixed that and left its own problem, which is only visible if you
// measure it: at 390 the strip needs **2337px of scroll inside 308px**. Seven
// and a half screen widths of chips, with the group headings hidden because
// they do not work horizontally, to reach "About". Every section is reachable
// and none of them is findable.
//
// A native `<select>` with an `<optgroup>` per heading is the whole answer on
// a phone: it opens the platform's own picker, shows all seventeen at once
// under the three headings the desktop nav uses, is keyboard and screen
// reader accessible for free, and adds no custom popup to a dialog that is
// already a popup. It is built from the nav rather than declared beside it,
// so a section added to the markup appears here with nothing to remember.
//: The jump list already says the pane's name, so the pane's own first heading
//: saying it again one row below is dropped on a phone (`.jump-echo`, 07-whiteboard-misc.css;
//: UX audit 2026-10-18). Only the h3: a dock holding actions keeps them.
//: An h3 in a fold's summary is that fold's only name, so it stays (audit 1030 Y3).
function echoSettingsPaneTitle(select) {
  //: Written only when it changes: a remove and add on every call was two class mutations a key that marked the pane
  //: stale for the search index (L-world-class-359). Never in the pane still on screen: it went down.
  const head = document.querySelector(`#settings-${CSS.escape(select.value)} h3`);
  //: A title with its '?' beside it stays: the '?' sits right after the words it explains (DESIGN.md "A help '?'").
  const want = head && !head.closest("summary") && !head.parentElement.querySelector(":scope > [data-help-for]") && head.textContent.trim().toLowerCase() === select.selectedOptions[0]?.textContent.trim().toLowerCase() && head;
  for (const h of document.querySelectorAll("#settings-modal h3.jump-echo")) if (!pageArrives.holds(h)) h.classList.toggle("jump-echo", h === want);
  want && want.classList.toggle("jump-echo", true);
}

function buildSettingsJumpList() {
  const nav = $("settings-nav");
  if (!nav || document.getElementById("settings-jump")) return;

  const select = document.createElement("select");
  select.id = "settings-jump";
  select.className = "settings-jump";
  select.setAttribute("aria-label", "Jump to a settings section");
  // A native select, not the enhanced stand-in. The stand-in mirrors a
  // select that CSS hides above 640px, so it drew a "Models" combobox on a
  // desktop Settings page and, opened, covered the pane (reported with a
  // screenshot: "the settings page went blank"). On a phone the native
  // picker is the better control anyway. Same opt-out #timeline-view uses.
  select.setAttribute("data-no-select-enhance", "");

  for (const group of nav.querySelectorAll(":scope > div[role='group']")) {
    const heading = $(group.getAttribute("aria-labelledby"));
    const optgroup = document.createElement("optgroup");
    optgroup.label = heading?.textContent.trim() || "Sections";
    for (const button of group.querySelectorAll("button[data-section]")) {
      optgroup.append(new Option(button.textContent.trim(), button.dataset.section, false, button.classList.contains("active")));
    }
    if (optgroup.children.length) select.appendChild(optgroup);
  }
  if (!select.children.length) return;

  // The select drives the real buttons rather than duplicating what they do.
  // Every handler, every side effect and the section history stay in one
  // place, and a hidden button still answers `.click()`.
  select.addEventListener("change", () => {
    nav.querySelector(`button[data-section="${CSS.escape(select.value)}"]`)?.click();
    echoSettingsPaneTitle(select);
  });

  // And follows them: the section can also change from a search result, from
  // a deep link, or from the dialog's own back and forward pair.
  new MutationObserver(() => {
    const active = nav.querySelector("button[data-section].active");
    if (active && select.value !== active.dataset.section) {
      select.value = active.dataset.section;
    }
    echoSettingsPaneTitle(select);
  }).observe(nav, { subtree: true, attributes: true, attributeFilter: ["class"] });

  // After the search field, which stays: searching the sections' contents and
  // jumping to one by name are different questions (the search field's own
  // comment makes that case).
  const search = $("settings-search");
  const count = $("settings-search-count");
  (count || search || nav.firstElementChild)?.after(select);
}

buildSettingsJumpList();
