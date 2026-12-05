// sheets-selects.js: the select menu recipe, the ⋯ menus, the chat list and the persona names (the resizable
// sidebars and the web panel's edge are in sidebar-resize.js). Moved out of app.js on 2026-09-26 as one contiguous range (INBOX
// 426 cc, docs/roadmap/agent-remaining/appjs-split.md). A classic script
// sharing app.js's globals, loaded in app.js's old order; nothing in an earlier
// file calls into it while the page loads (scratchpad/appjs-map.js --check).


// A ⋯ button that opens a small menu. Built from the same pieces as the note
// overflow menu so the two behave identically, one open at a time, click away
// or Escape to close, arrow keys to move.
function makeMenuItem(label, title, run) {
  return { label, title, run };
}

// The same menu as `kebabMenu`, with a worded opener instead of a "⋯".
//
// Reported: "a lot of the dropdown menus aren't the same ui style??", and
// they were not, because some of them were not this component at all. A
// native `<select>` used as an action list is drawn by the operating system:
// it cannot take the app's padding, radius, hover or icons, which is exactly
// the "tight and right up against the edge of the text" the report describes.
// A `<select>` is the right control for *choosing a value in a form*; an
// action that happens the moment you pick it is a menu, and now uses the
// app's own one.
//
// `openerClass` because the opener has to belong to the row it stands in: on
// a `.small` toolbar it is a `.small` button, and on the capture panel's
// 40px attach row it is a plain `.ghost` one beside "Attach" and "From
// library". Defaulted to what every existing caller already got, so adding
// the parameter changed nothing that was already on screen.
function labelledMenu(label, items, ariaLabel, openerClass = "ghost small") {
  const wrap = document.createElement("span");
  wrap.className = "menu-wrap";

  const menu = document.createElement("div");
  menu.className = "action-menu hidden";
  menu.setAttribute("role", "menu");

  const opener = document.createElement("button");
  opener.type = "button";
  opener.className = openerClass;
  setLabel(opener, label);
  opener.title = ariaLabel;
  opener.setAttribute("aria-label", ariaLabel);
  opener.setAttribute("aria-haspopup", "menu");
  opener.setAttribute("aria-expanded", "false");
  opener.addEventListener("click", (event) => {
    event.stopPropagation();
    const willOpen = menu.classList.contains("hidden");
    if (willOpen) openActionMenu(menu, opener);
    else closeActionMenus();
  });

  //: `group` is honoured here as `kebabMenu` honours it (a hairline where the
  //: name changes): a worded menu past five rows was drawn ungrouped
  //: (menus.js sweep, "Add this note to a document": 7 rows, no groups).
  let lastGroup = null;
  for (const item of items) {
    if (lastGroup !== null && item.group && item.group !== lastGroup) {
      const rule = document.createElement("div");
      rule.className = "menu-sep";
      rule.setAttribute("role", "separator");
      menu.appendChild(rule);
    }
    if (item.group) lastGroup = item.group;
    const button = document.createElement("button");
    button.className = "menu-item";
    button.setAttribute("role", "menuitem");
    setLabel(button, item.label);
    if (item.title) button.title = item.title;
    menuRowFits(button, item.title || "");
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      closeActionMenus();
      await item.run();
    });
    menu.appendChild(button);
  }
  wireMenuKeyboard(menu, opener);
  wrap.append(opener, menu);
  return wrap;
}

// --- every <select> in the app wears the app's own menu ---------------------
//
// **The last surface the stylesheet could not reach.** Reported repeatedly,
// and finally with a screenshot of the model picker: a native `<select>`
// popup is drawn by the operating system, not the page. It ignores the
// app's palette, radius, padding, hover and icons entirely, which is why
// dropdowns looked like a different program, why their text sat "right up
// against the edge", and why no amount of CSS on `select` ever fixed it.
// `select` itself is styled (the closed control matches); only the *popup*
// was out of reach, and there is no CSS that reaches it.
//
// So the popup is replaced rather than restyled. The real `<select>` stays
// in the DOM and stays the source of truth: every `.value` read, `.options`
// write and `change` listener in the rest of the app keeps working
// untouched, which is what makes this safe to apply everywhere at once
// instead of rewriting dozens of call sites. The visible control is a
// button plus a `role="listbox"`, using the same `openActionMenu` /
// `closeActionMenus` plumbing as every other menu here, so it inherits
// their positioning, flip-when-clipped and click-away behaviour for free.
//
// Selects are repopulated all over this app (models, categories, personas),
// often long after first render, so a MutationObserver re-reads the options
// rather than trusting a one-time build.
const SELECT_ENHANCED = "data-enhanced-select";

//: **A row may draw a shorter face on a phone** (`data-face-narrow`, blind test
//: 1031: the boards picker read "Min..." at 390 because every row opens with
//: its kind and ends with its count). The menu still lists the whole row; only
//: the closed button changes, and it follows the window across the breakpoint.
const NARROW_FACE = window.matchMedia("(max-width: 599.98px)");
const narrowFaceWatched = new WeakSet();
function selectFaceText(option, resync) {
  const short = option.dataset.faceNarrow;
  if (short && !narrowFaceWatched.has(resync)) {
    narrowFaceWatched.add(resync);
    NARROW_FACE.addEventListener("change", resync);
  }
  return short && NARROW_FACE.matches ? short : option.textContent.trim();
}

//: Its opener's arrow keys do nothing as a row of an open menu (Notes, Sort and view): the menu's arrows walk
//: past it (navigation.js), and opening here too left its list up, orphaned, once Escape closed the menu (L-world-class-875).
function enhanceSelect(select) {
  if (!select || select.hasAttribute(SELECT_ENHANCED)) return;
  // A multi-select is a different control with different semantics, and
  // nothing in this app uses one; leave it to the browser rather than
  // guessing at a listbox that supports multiple selection.
  if (select.multiple || select.size > 1) return;
  if (select.closest("[data-no-select-enhance]")) return;
  //: A select in a Settings pane not yet shown waits for the pane (`showSettingsSection`): 48 of them were three
  //: listeners and an opener each on the first open (perf audit 1108 P4). The native select keeps the value meanwhile.
  if (select.closest("#settings-modal .settings-section.hidden")) return;
  select.setAttribute(SELECT_ENHANCED, "1");
  const rich = select.classList.contains("feature-model-select");

  const shell = document.createElement("span");
  shell.className = "select-shell";

  const opener = document.createElement("button");
  opener.type = "button";
  opener.className = "select-opener";
  opener.setAttribute("aria-haspopup", "listbox");
  opener.setAttribute("aria-expanded", "false");

  const valueText = document.createElement("span");
  valueText.className = "select-value";
  const caret = document.createElement("i");
  caret.className = "ph ph-caret-down select-caret";
  caret.setAttribute("aria-hidden", "true");
  opener.append(valueText, caret);
  //: **A select whose closed face is an icon and a caret** (`data-select-icon`
  //: on the select, a Phosphor class). For a picker that is an action rather
  //: than a setting, whose resting text is only ever its own name ("Text
  //: colour…"): in a toolbar that name is a word-sized box saying what the
  //: icon beside it already says. The word stays in the opener, visually
  //: hidden (`.select-opener-icon`), and the opener's name is the select's
  //: aria-label below, so nothing is lost to a screen reader.
  if (select.dataset.selectIcon) {
    const icon = document.createElement("i");
    icon.className = `ph ${select.dataset.selectIcon} select-icon`;
    icon.setAttribute("aria-hidden", "true");
    opener.prepend(icon);
    opener.classList.add("select-opener-icon");
  }

  const menu = document.createElement("div");
  menu.className = "action-menu select-menu hidden";
  menu.setAttribute("role", "listbox");

  select.parentNode.insertBefore(shell, select);
  shell.append(select, opener, menu);
  // Reported repeatedly, on different selects, as the same shape: the
  // model picker (Settings) and the note editor's category picker both
  // spilled off the edge of whatever scrolling/backdrop-filter ancestor
  // they opened inside: ".modal-content" for the first, the note card's
  // own stacking context for the second. `wireEscapedActionMenu` (this
  // file, above) already exists for exactly this, it was built for the
  // Library's Documents kebab and reparents an open menu to <body>,
  // positioning it from the opener's own rect so no ancestor's overflow or
  // stacking context can clip it, but it was only ever wired to that one
  // menu. Every one of this app's 51+ selects shares the same
  // `.select-menu`/`openActionMenu` shape, so wiring it here once covers
  // all of them instead of chasing each report to a different select.
  wireEscapedActionMenu(shell);

  // The native control keeps doing its job (form value, validation, the
  // label association) but stops being what you see or tab to, the opener
  // carries the keyboard now.
  select.classList.add("select-native-hidden");
  select.tabIndex = -1;
  select.setAttribute("aria-hidden", "true");
  //: `select.focus()` anywhere in the app focused nothing, because the native
  //: control is out of the tab order; it goes to the opener, which is what a
  //: person would tab to.
  select.focus = (options) => opener.focus(options);

  //: The name the select already has, wherever it was given: its own
  //: `aria-label`, the element `aria-labelledby` points at, or the `<label
  //: for>` beside it. Only the first was read, so a select named the ordinary
  //: HTML way reached a screen reader as "Choose an option": measured on
  //: Settings, Account's idle-lock select and the Graph's colour select.
  const labelledBy = (select.getAttribute("aria-labelledby") || "")
    .split(/\s+/)
    .map((id) => id && $(id)?.textContent.trim())
    .filter(Boolean)
    .join(" ");
  //: A `<label>` that wraps the select would otherwise lend its options too.
  //: Only a select nothing has named reads its label: `labels` walks the tree and the clone copies a whole row, the hot line of 117 selects at boot.
  const named = select.getAttribute("aria-label") || labelledBy;
  const wrapper = named ? null : select.labels?.[0]?.cloneNode(true);
  wrapper?.querySelectorAll("select, .select-shell").forEach((part) => part.remove());
  const label = named || wrapper?.textContent.trim().replace(/\s+/g, " ") || select.title || "Choose an option";
  opener.setAttribute("aria-label", label);
  menu.setAttribute("aria-label", label); // the listbox is named like its button
  opener.title = select.title || label;

  //: An option's `data-icon` picture (U27), decorative.
  const optionGlyph = (option) => {
    const name = option?.dataset.icon;
    if (!name) return null;
    const glyph = document.createElement("i");
    glyph.className = `ph ph-${name} ph-lead`;
    glyph.setAttribute("aria-hidden", "true");
    return glyph;
  };
  let faceGlyph = null; // the chosen option's picture, if it names one
  const syncValue = () => {
    const chosen = select.options[select.selectedIndex];
    valueText.textContent = chosen ? selectFaceText(chosen, syncValue) : "";
    faceGlyph?.remove();
    faceGlyph = optionGlyph(chosen);
    if (faceGlyph) opener.insertBefore(faceGlyph, valueText);
    //: A face cut down for a phone keeps the whole row in the tooltip.
    opener.title = chosen?.dataset.faceNarrow && NARROW_FACE.matches
      ? chosen.textContent.trim()
      : select.title || label;
    //: **The name contains what is written on the button** (WCAG 2.5.3, Label
    //: in Name; axe `label-content-name-mismatch`, 22 findings in 2026-10-10's
    //: sweep, every sort and model picker). "Sort notes" was the whole name
    //: while the face read "Newest first", so a person saying the words they
    //: can see ("click newest first") reached nothing. Now "Sort notes: Newest
    //: first". An icon-only opener shows no text, so keeps the plain label.
    if (!opener.classList.contains("select-opener-icon")) {
      const shown = valueText.textContent;
      opener.setAttribute(
        "aria-label",
        shown && !label.toLowerCase().includes(shown.toLowerCase()) ? `${label}: ${shown}` : label
      );
    }
    opener.disabled = select.disabled;
    for (const row of menu.querySelectorAll("[role='option']")) {
      const on = row.dataset.value === select.value;
      row.setAttribute("aria-selected", on);
      row.classList.toggle("is-chosen", on);
    }
  };

  //: **An option the app has hidden is not offered here either.** Measured
  //: on the OCR workspace's reader picker: `#ocr-reader` carries
  //: `<option value="ocr" hidden>AI vision model</option>`, which
  //: `ocrLoadReaders` unhides only on a machine that really has two
  //: different readers, and this stand-in listed all three regardless, so
  //: the control offered a reader that does not exist here. The native
  //: `<select>` has honoured `hidden` on an option for years; the shell in
  //: front of it had never been told to. `syncHidden` below covers the same
  //: mistake one level up, for a select that is hidden as a whole.
  const buildOptionRow = (option) => {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "menu-item select-option";
    row.setAttribute("role", "option");
    row.dataset.value = option.value;
    row.textContent = option.textContent.trim();
    //: **A picture before the name** (`data-icon`, a Phosphor name; audit 1028
    //: U27: the Layout list was ten lines of text for ten shapes). Decorative:
    //: the name beside it is the label.
    const glyph = optionGlyph(option);
    if (glyph) row.prepend(glyph);
    //: **An option that wants its row drawn its own way** names a class in
    //: `data-menu-class` (Settings' Font list sets each row in its own face,
    //: INBOX 670). The menu is lifted to <body>, so no selector can reach a
    //: row through its select; the class travels with the row instead.
    if (option.dataset.menuClass) row.classList.add(...option.dataset.menuClass.split(/\s+/).filter(Boolean));
    if (option.disabled) row.setAttribute("aria-disabled", "true");
    row.addEventListener("click", (event) => {
      event.stopPropagation();
      closeActionMenus();
      if (option.disabled || select.value === option.value) return;
      select.value = option.value;
      syncValue();
      // The app listens on the real control, so the real control is what
      // announces the change.
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    return row;
  };

  const rebuild = () => {
    menu.replaceChildren();
    //: **A group's own name, drawn once, not folded into each option's
    //: words.** INBOX 273: this opener built its menu by walking
    //: `select.options`, `HTMLOptionsCollection`'s flat view that drops
    //: which `<optgroup>` (if any) an option came from, so grouping the app
    //: sets on a select never reached the control the reader actually opens
    //: -- the Library's document-property filter worked around it by putting
    //: the group's name in each option's own text ("status: draft") rather
    //: than teach this shared opener about groups. Walking `select.children`
    //: instead of `select.options` keeps document order (an optgroup's
    //: options stay under it, a bare option stays where it was written) and
    //: lets a group draw its own label row, `.dock-menu-section`'s shape: a
    //: hairline above it and small text, not a `role="option"` row, so
    //: `syncValue`'s `[role='option']` walk and the click handler both skip
    //: past it without change. No observer needed for either shape: `rebuild()`
    //: runs on every open, so a picker that gains a reader, or a group, while
    //: the app is running shows it the next time it is opened.
    for (const node of select.children) {
      if (node.tagName === "OPTGROUP") {
        const visible = [...node.children].filter((option) => !option.hidden);
        if (!visible.length) continue;
        const label = document.createElement("div");
        label.className = "select-group-label";
        label.textContent = node.label || "";
        menu.appendChild(label);
        for (const option of visible) menu.appendChild(buildOptionRow(option));
      } else if (node.tagName === "OPTION") {
        if (node.hidden) continue;
        menu.appendChild(buildOptionRow(node));
      }
    }
    //: A model picker is drawn in the picker's own shape (model-menu.js, lazy, INBOX 1477).
    if (rich) enhanceSelect.richMenu?.(menu, select, opener);
    syncValue();
  };

  opener.addEventListener("click", (event) => {
    event.stopPropagation();
    if (select.disabled) return;
    if (menu.classList.contains("hidden")) {
      if (rich && !enhanceSelect.richMenu) ensureModule("modelMenu").then(() => menu.classList.contains("hidden") || rebuild());
      rebuild();
      openActionMenu(menu, opener);
      focusMenuItem(menu.querySelector(".is-chosen"), menu);
    } else {
      closeActionMenus();
    }
  });

  //: APG select-only combobox: ↓ and ↑ on the closed button open the list on the chosen row (Enter and Space already do, as a click).
  opener.addEventListener("keydown", (event) => {
    if ((event.key !== "ArrowDown" && event.key !== "ArrowUp") || event.altKey || event.ctrlKey || event.metaKey) return;
    if (!menu.classList.contains("hidden") || opener.closest(".doc-dock-menu-list, [role='menu']")) return;
    event.preventDefault();
    opener.click();
  });

  select.addEventListener("change", syncValue);
  //: A closed menu is not rebuilt for an option that changed (OPEN 813): the
  //: opener's click rebuilds on every open, and the board picker's "N topics"
  //: text, rewritten on every render, rebuilt a row per board each time.
  new MutationObserver(() => (menu.classList.contains("hidden") ? syncValue() : rebuild())).observe(select, { childList: true, subtree: true });

  // **A `<select>` that has been hidden must take its stand-in with it.**
  // Measured, not reasoned: on Library → Images the native
  // `#library-media-read` was 0x0 (`setLibraryMediaKind` adds `hidden`, since a
  // read filter is a Files idea) while the shell this function wraps it in
  // still rendered a 124x36 dropdown reading "Read or not", on a tab where
  // "read" means nothing. `#update-version-select` in Settings, About is
  // toggled the same way and had the same hole.
  //
  // This is the shape CLAUDE.md names: the value was set correctly on the
  // native control and did its damage on a *different element*, so the code
  // that hides it reads as right at every line. The fix belongs here rather
  // than at either call site, because every one of the app's 50-odd selects
  // inherits the same stand-in and any of them could be hidden tomorrow.
  // `hidden` is watched alongside the class for the same reason the
  // stylesheet protects both: this app hides things with either.
  const syncHidden = () => {
    shell.classList.toggle("hidden", select.classList.contains("hidden") || select.hidden);
  };
  syncHidden();
  new MutationObserver(syncHidden).observe(select, {
    attributes: true,
    attributeFilter: ["class", "hidden"],
  });

  // **Programmatic `select.value = …` fires no event at all**, and this app
  // sets one directly in dozens of places, every "load the saved settings
  // into the form" path does. A `change` listener alone therefore leaves the
  // opener showing whatever was selected when the page was built.
  //
  // Measured, not reasoned: the Timeline's own View control read "Grid" while
  // the timeline underneath it was rendering the *line* view, because the tab
  // assigned the saved value to that select directly, after this control had
  // been enhanced. (Both views and the select are gone now, the Timeline is one
  // feed: the hole this fixes was in every one of the app's 51 selects.)
  //
  // The fix is to make assignment observable: shadow `value`, `selectedIndex`
  // and `disabled` on this instance with accessors that call through to the
  // prototype's real ones and then re-sync the label. `Reflect.get/set` with
  // the element as receiver is what keeps the native accessor working on the
  // right object: reading the descriptor and calling `.get.call(select)`
  // directly would be the same thing written less safely.
  const proto = Object.getPrototypeOf(select);
  for (const prop of ["value", "selectedIndex", "disabled"]) {
    const native = Object.getOwnPropertyDescriptor(proto, prop);
    if (!native || !native.set) continue;
    Object.defineProperty(select, prop, {
      configurable: true,
      enumerable: false,
      get() {
        return native.get.call(this);
      },
      set(next) {
        native.set.call(this, next);
        syncValue();
      },
    });
  }

  wireMenuKeyboard(menu, opener);
  syncValue();
}

// **Double-click any slider to put it back to its default.** Asked for
// directly: "allow the user to double click any slider to reset it to
// default."
//
// One delegated listener rather than fourteen handlers, and no table of
// default values anywhere: every `<input type="range">` in this app already
// carries its default in its `value` attribute, and `defaultValue` reflects
// exactly that attribute rather than whatever the control currently shows.
// So the default is read from the same place the markup states it, and a
// slider added later is covered the moment it exists.
//
// Both events are dispatched, and both are needed: this app has live
// handlers on `input` (the graph's gravity/spread redraw as you drag) and
// commit handlers on `change` (the appearance settings persist there).
// Firing only one would either leave the screen stale or leave the setting
// unsaved.
document.addEventListener("dblclick", (event) => {
  const slider = event.target;
  if (!(slider instanceof HTMLInputElement) || slider.type !== "range") return;
  if (slider.disabled) return;
  //: A slider whose "default" is not its markup value (the model's sampling
  //: knobs: back to the model's own, by dropping your override) answers a
  //: cancelable `rangereset` itself (INBOX 437: the value went back, the
  //: "you set this" badge stayed, because the reset saved a new override).
  const own = new CustomEvent("rangereset", { cancelable: true });
  if (!slider.dispatchEvent(own)) return;
  if (slider.value === slider.defaultValue) return;
  slider.value = slider.defaultValue;
  slider.dispatchEvent(new Event("input", { bubbles: true }));
  slider.dispatchEvent(new Event("change", { bubbles: true }));
  toast("Reset to default");
});

// A control that does something on double-click has to say so somewhere, and
// the tooltip is where this app already explains its controls. Appended to
// whatever the slider's own title says rather than replacing it, so the
// existing explanations survive.
function annotateSliders(root) {
  for (const slider of (root || document).querySelectorAll("input[type='range']")) {
    if (slider.dataset.dblHinted) continue;
    slider.dataset.dblHinted = "1";
    const existing = (slider.title || "").trim();
    slider.title = existing
      ? `${existing}: double-click to reset`
      : "Double-click to reset to default";
  }
}

function enhanceAllSelects(root) {
  for (const select of (root || document).querySelectorAll("select")) {
    enhanceSelect(select);
  }
  enhanceAllSelects.stampSwitches?.(root || document); // a Settings pane's switches, as it is shown
}

//: **A date or a time, picked** (UI_MODERNISATION_PLAN Phase 12 decision 5;
//: the owner: "the reminder dropdowns for setting datetimes and stuff, they
//: need a custom style"). The native field keeps the value, so every caller
//: that reads or writes `.value` is unchanged (a write repaints the face, a
//: `.focus()` lands on the face); what is seen and tabbed to is the select
//: recipe's opener, and what opens is the help popover shell holding the
//: Timeline month pop's grid (DESIGN.md, "A date picked from a month") or the
//: times of the day in the person's clock. A phrase typed in its field ("next
//: friday", "3pm") is read by `ai/when` on the reminders route. The fields in
//: the page at boot are enhanced; one built later stays native. The panel is a
//: lazy piece (date-field.js, the boot scripts are at their gzip cap): the
//: first press loads it, wires it and presses again.
function dateFieldFace(value, isTime) {
  if (isTime) {
    const [h, m] = value.split(":").map(Number);
    return new Date(2000, 0, 1, h, m).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() });
  }
  const day = new Date(`${value}T00:00:00`);
  const year = day.getFullYear() === new Date().getFullYear() ? undefined : "numeric";
  return day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year });
}

function enhanceDateField(input) {
  if (!input || input.dataset.dateField || !/^(date|time)$/.test(input.type)) return;
  input.dataset.dateField = "1";
  const isTime = input.type === "time";
  const label = input.getAttribute("aria-label") || (isTime ? "Time" : "Date");
  const shell = document.createElement("span");
  shell.className = "select-shell date-field";
  const opener = document.createElement("button");
  opener.type = "button";
  opener.className = "select-opener";
  opener.setAttribute("aria-haspopup", "dialog");
  opener.setAttribute("aria-expanded", "false");
  const icon = document.createElement("i");
  icon.className = `ph ${isTime ? "ph-clock" : "ph-calendar-blank"} select-icon`;
  icon.setAttribute("aria-hidden", "true");
  const face = document.createElement("span");
  face.className = "select-value";
  opener.append(icon, face);
  const panel = document.createElement("div");
  panel.className = "timeline-monthpop hidden";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", label);
  input.parentNode.insertBefore(shell, input);
  shell.append(input, opener, panel);
  input.classList.add("select-native-hidden");
  input.tabIndex = -1;
  input.setAttribute("aria-hidden", "true");
  const paint = () => {
    const value = input.value;
    face.textContent = value ? dateFieldFace(value, isTime) : label;
    opener.setAttribute("aria-label", `${label}: ${value ? face.textContent : "not set"}`);
  };
  const native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
  Object.defineProperty(input, "value", {
    configurable: true,
    get() { return native.get.call(this); },
    set(value) { native.set.call(this, value); paint(); },
  });
  input.focus = (options) => opener.focus(options);
  paint();
  const first = async (event) => {
    event.preventDefault();
    event.stopImmediatePropagation();
    opener.removeEventListener("click", first, true);
    if (await ensureModule("dateField")) {
      dateFieldWire(input, opener, panel, label, isTime);
      opener.click();
    }
  };
  opener.addEventListener("click", first, true);
}

// **Focus a `<select>`. Never call `.focus()` on one directly.**
// `enhanceSelect` hides the native control (`tabIndex = -1`, `aria-hidden`)
// behind a `.select-opener`, so `select.focus()` focuses nothing and keys go
// to `body`, silently (a Playwright sweep caught two in the link picker, and
// three more call sites did the same). No lint can see it: what decides is
// what a variable holds at runtime, so the guard is this helper and
// `scratchpad/ui-sweeps/selectfocus.js`. One retry on the next frame covers a
// select enhanced by the MutationObserver after it was created.
// `closest(".select-shell")`, not `parentElement`: three page-size selects
// have markup between them and the shell (measured). A select inside a shut
// `<details>` menu has nothing focusable, so the focus stays where it was.
function focusSelect(select) {
  if (!select) return;
  const land = () => {
    const opener = select.closest(".select-shell")?.querySelector(".select-opener");
    (opener || select).focus();
  };
  if (select.hasAttribute(SELECT_ENHANCED)) land();
  else requestAnimationFrame(land);
}

// New selects appear whenever a panel renders, so watch for them rather
// than asking every render path to remember to call this.
function watchForSelects() {
  //: **Settings panes wrap their selects as each is shown** (`showSettingsSection`
  //: calls `enhanceAllSelects` on the pane), not here: the boot pass wrapped 99
  //: selects, about 50 ms, most in panes nobody opened (WORLD_CLASS_PLAN 19,
  //: L-world-class-14).
  for (const select of document.querySelectorAll("select")) if (!select.closest("#settings-modal")) enhanceSelect(select);
  enhanceAllSelects.stampSwitches?.(document);
  for (const field of document.querySelectorAll('input:is([type="date"], [type="time"])')) enhanceDateField(field);
  annotateSliders(document);
  new MutationObserver((records) => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (node.nodeType !== 1) continue;
        //: The shell `enhanceSelect` itself puts in, and the option rows it fills: nothing in them to enhance, yet each was four
        //: more queries here (69 of the 231 ms of Appearance's first visit at 4x CPU, L-world-class-621).
        if (node.classList.contains("select-shell") || node.closest(".select-shell")) continue;
        if (node.tagName === "SELECT") enhanceSelect(node);
        else enhanceAllSelects(node);
        //: A date or time field drawn after boot (the document properties
        //: panel's typed rows, INBOX 904 B16) is the picker too, not the
        //: browser's grey calendar.
        if (node.tagName === "INPUT") enhanceDateField(node);
        else for (const field of node.querySelectorAll('input:is([type="date"], [type="time"])')) enhanceDateField(field);
        if (node.tagName === "INPUT") annotateSliders(node.parentNode || document);
        else annotateSliders(node);
      }
    }
  }).observe(document.body, { childList: true, subtree: true });
}

// **On a phone a ⋯ menu is an action sheet** (INBOX 392, UI_MODERNISATION_PLAN
// Phase 11 item 12: "a bottom sheet instead of a popover"). A popover hung
// from a 44px opener in a 390px window lands wherever the opener is, often
// under the thumb's far reach at the top of the screen, and is clamped and
// flipped to fit; the phone's own answer is the sheet from the bottom edge,
// every row full width at the thumb. Below 600 every `kebabMenu` opens the
// sheet recipe with the menu itself moved in, its rows, their handlers, their
// groups and its keyboard the same, and put back on close. A row press closes
// the sheet first (captured, before the row's own handler runs), so whatever
// the row opens next, a dialog or another sheet, takes the focus after it.
// Only `kebabMenu`, the recipe: a context menu at a point (`openMenuAtPoint`)
// stays where the finger held.
const PHONE_ACTION_SHEET = "(max-width: 599.98px)";

//: `openKebabSheet` (a ⋯ menu as a phone's action sheet) is in the lazy gesture-kit.js: only a tap reaches it.

//: **Which overflow glyph (INBOX 706).** `⋯` (`ph:dots-three`, horizontal) for
//: an item's overflow in a row, a card or a bar of controls; `⋮`
//: (`ph:dots-three-vertical`) for the overflow at the end of a row in a
//: vertical list and in a narrow column, the platform conventions. A caller
//: passes the `vertical` option; the default stays the horizontal one, and
//: nothing else draws an overflow glyph (DESIGN.md's recipe index, pinned by
//: `tests/test_icon_conventions.py`).
//: **Row actions** (DESIGN.md, INBOX 810): an action repeated on every row of
//: a list is a quiet text button (no edge, no face at rest; the ghost tint,
//: the ring and a 24px floor under the pointer or the keyboard), a
//: destructive one waits in the muted ink until it is aimed at, and three or
//: more fold into the row's ⋯ behind the first. `actions` are kebabMenu items
//: (`label`, `title`, `run`, `danger`), so a row moves between the two shapes
//: without its caller changing.
function rowActions(actions, ariaLabel) {
  actions = actions.filter(Boolean); // an action left out on this device is null
  const wrap = document.createElement("span");
  wrap.className = "entry-actions row-actions";
  const button = (action) => {
    const b = smallButton(action.label, action.title, () => action.run());
    b.classList.add("quiet");
    if (action.danger) b.classList.add("danger");
    return b;
  };
  if (actions.length < 3) wrap.append(...actions.map(button));
  else wrap.append(button(actions[0]), kebabMenu(actions.slice(1), ariaLabel));
  return wrap;
}

//: **Type to filter a long list** (row 1643, WORLD_CLASS_PLAN 22.2: "every
//: list with more than 20 rows can be filtered by typing"; DESIGN.md's
//: recipe row). One `.search-field.list-filter` before `list`, shown only
//: while the list holds more than `threshold` rows, hiding the rows whose
//: words do not hold what is typed and saying so in one muted row when none
//: do. Escape in the field clears it before it closes anything. The list's
//: owner calls `refresh()` after each redraw, so a filter typed survives a
//: re-render; rows are `rows` (a selector run on the list), by default its
//: direct `li` children. `inside` puts the field at the head of the list
//: itself, for a popup that is its own list (the space menu).
function listFilter(list, { label, threshold = 12, rows = ":scope > li", inside = false } = {}) {
  if (!list) return null;
  if (list._listFilter) return list._listFilter;
  const field = document.createElement("div");
  field.className = "search-field list-filter hidden";
  const glyph = document.createElement("i");
  glyph.className = "ph ph-magnifying-glass search-field-icon";
  glyph.setAttribute("aria-hidden", "true");
  const input = document.createElement("input");
  input.type = "search";
  input.className = "search-field-input";
  input.placeholder = label;
  input.setAttribute("aria-label", label);
  input.autocomplete = "off";
  if (list.id) input.setAttribute("aria-controls", list.id);
  field.append(glyph, input);
  if (!inside) list.before(field);
  const empty = document.createElement(list.tagName === "UL" || list.tagName === "OL" ? "li" : "div");
  empty.className = "muted list-filter-empty hidden";
  const refresh = () => {
    if (inside && field.parentElement !== list) list.prepend(field);
    const all = [...list.querySelectorAll(rows)].filter((row) => row !== empty);
    field.classList.toggle("hidden", all.length <= threshold && !input.value);
    const needle = input.value.trim().toLowerCase();
    let shown = 0;
    for (const row of all) {
      const match = !needle || row.textContent.toLowerCase().includes(needle);
      // The `hidden` attribute, because a list's own row rule (`display:
      // flex`) outranks a class; `[hidden]` is the one rule that wins. A row
      // some other code had hidden keeps that state when the filter clears.
      if (!match && !row.classList.contains("list-filter-miss")) {
        row.classList.add("list-filter-miss");
        if (row.hidden) row.dataset.listFilterWasHidden = "1";
        row.hidden = true;
      } else if (match && row.classList.contains("list-filter-miss")) {
        row.classList.remove("list-filter-miss");
        row.hidden = row.dataset.listFilterWasHidden === "1";
        delete row.dataset.listFilterWasHidden;
      }
      if (match) shown += 1;
    }
    empty.textContent = `Nothing here matches "${input.value.trim()}".`;
    empty.classList.toggle("hidden", !needle || shown > 0);
    if (empty.parentElement !== list) list.append(empty);
    else if (empty.nextElementSibling) list.append(empty);
  };
  input.addEventListener("input", refresh);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && input.value) {
      event.preventDefault();
      event.stopPropagation();
      input.value = "";
      refresh();
    }
  });
  list._listFilter = { field, input, refresh };
  refresh();
  return list._listFilter;
}

//: **A menu row's words end inside its padding** (the owner 2026-10-11, in
//: the mono font: "there's some overflowing text in some places on
//: different fonts like mono"; the dashboard ⋯'s "Continue: Here are some
//: refined, non-corny..." ran into the menu's right padding). The words are
//: always a `.ph-text` span, which 08-consistency.css lets shrink and end in
//: an ellipsis, and a row whose words are cut carries them whole in its
//: title, with the row's own hint after them.
function menuRowFits(row, hint) {
  if (!row.querySelector(".ph-text") && row.childElementCount === 0 && row.textContent) {
    const words = document.createElement("span");
    words.className = "ph-text";
    words.textContent = row.textContent;
    row.replaceChildren(words);
  }
  const check = () => {
    const words = row.querySelector(".ph-text");
    if (!words) return;
    const cut = words.scrollWidth > words.clientWidth + 1;
    const said = words.textContent;
    //: A label the caller already shortened ends in "…": no full stop after it.
    const join = /[.?!…:]$/.test(said) ? " " : ". ";
    row.title = cut ? (hint ? `${said}${join}${hint}` : said) : hint;
    if (!row.title) row.removeAttribute("title");
  };
  row.addEventListener("pointerenter", check);
  row.addEventListener("focus", check);
}

  //: **Groups, drawn from the items rather than from separator objects**
  //: (DOCUMENTS_PLAN section 16). The table cell's menu was the case that
  //: asked for this: ten items covering rows, columns, alignment and the
  //: whole table, read as one list of ten, and a reader scanning it had to
  //: know the order to find anything. A menu of five or fewer needs no help;
  //: past that, the thing that makes a list scannable is a break every few
  //: rows, which is what every other application's menus do.
  //:
  //: An item carries `group`, a name, and the rule is "a hairline wherever
  //: the name changes". Callers declare meaning, never pixels, and a caller
  //: that declares nothing gets exactly what it got before, so every existing
  //: menu in the app is untouched. The name is not drawn: a heading per three
  //: rows would make a ten-row menu seventeen rows tall, and the rule here is
  //: the divider, not the label. `role="separator"` so the grouping is in the
  //: accessibility tree too, and `wireMenuKeyboard` walks `.menu-item`, so a
  //: divider is never a stop on the way down.
//: Its own function so a menu can build its rows on first open instead of at once: the Library's cards (audit 1029 X15), where the rows were 43 of a card's 55 nodes.
kebabMenu.rows = (menu, items) => {
  let lastGroup = null;
  for (const item of items) {
    if (lastGroup !== null && item.group && item.group !== lastGroup) {
      const rule = document.createElement("div");
      rule.className = "menu-sep";
      rule.setAttribute("role", "separator");
      menu.appendChild(rule);
    }
    if (item.group) lastGroup = item.group;
    //: **An item with `items` is a submenu** (the owner, of the companion's
    //: menu: "extend this menu a bit maybe with sub-sections"): the note
    //: card's flyout recipe, `buildMenuGroupButton` (menus.js), which
    //: already flies out beside the row, clamps to the window, escapes a
    //: clipping ancestor, and opens in place in the phone's sheet.
    if (Array.isArray(item.items) && typeof buildMenuGroupButton === "function") {
      menu.appendChild(buildMenuGroupButton(item.label, item.items));
      continue;
    }
    const button = document.createElement("button");
    button.className = item.disabled ? "menu-item menu-item-unavailable" : "menu-item";
    //: A destructive row says so in the app's own danger colour. Added when
    //: the Images gallery's bespoke menu was folded into this one, it had a
    //: red Delete and this did not, and losing that on the way in would have
    //: made the shared control worse than the one it replaced.
    //: `menu-danger`, the class this menu's own stylesheet already defines, 
    //: not the generic `danger`, which is written for buttons with a ground.
    if (item.danger) button.classList.add("menu-danger");
    button.setAttribute("role", "menuitem");
    setLabel(button, item.label);
    //: `lead`, a function returning a node, puts that node first in its own row: a drawn glyph the label's `ph:` marker cannot name. It rides on the item, so a regrouped or reordered list keeps each glyph on its row (the diagram shelf's more menu matched rows by index before).
    if (typeof item.lead === "function") button.prepend(item.lead());
    if (item.keys) {
      const hint = document.createElement("kbd");
      hint.className = "menu-keys";
      hint.textContent = item.keys;
      button.append(hint);
      button.setAttribute("aria-keyshortcuts", item.keys.replace(/ or /g, " "));
    }
    //: `current`: the chosen row of a choice menu.
    if (item.current) button.setAttribute("aria-current", "true");
    if (item.title) button.title = item.title;
    menuRowFits(button, item.title || "");
    // Muted, not `disabled`, a native disabled button also blocks its own
    // title tooltip on some platforms, which is the one piece of information
    // this state actually needs to deliver (why the button can't do its
    // normal job). `run` still fires; a disabled item's `run` says why.
    if (item.disabled) button.setAttribute("aria-disabled", "true");
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      closeActionMenus();
      await item.run();
    });
    menu.appendChild(button);
  }
};

function kebabMenu(items, ariaLabel, { vertical = false, anchor = null } = {}) {
  const wrap = document.createElement("span");
  wrap.className = "menu-wrap";

  const menu = document.createElement("div");
  menu.className = "action-menu hidden";
  menu.setAttribute("role", "menu");
  //: A menu is named (APG menu button); the opener already is, by the same words.
  if (ariaLabel) menu.setAttribute("aria-label", ariaLabel);

  const opener = smallButton(vertical ? "ph:dots-three-vertical" : "ph:dots-three", ariaLabel, () => {
    window.objKebabRows?.(menu);
    if (window.matchMedia(PHONE_ACTION_SHEET).matches) {
      openKebabSheet(menu, opener, ariaLabel);
      return;
    }
    const willOpen = menu.classList.contains("hidden");
    if (willOpen) {
      openActionMenu(menu, opener);
      //: `kebabMenu.beside` is in diagram-library.js, the only file whose menus pass an `anchor`.
      if (anchor) kebabMenu.beside(menu, anchor.getBoundingClientRect(), opener);
    } else closeActionMenus();
  });
  //: **A kebab is one glyph, so it is square.** Reported: "all the chat header
  //: buttons [should] be square, there should be no rectangle single icon
  //: buttons as that is not consistent with the rest of the application."
  //: Measured in that header: Fork and Compress 28×28, this opener 43×28, it
  //: took `.small`'s text padding because the class that squares an icon
  //: button has to be remembered per button (see the rule's own comment in
  //: 00-tokens-shell.css) and nobody remembered it here. Set at the source, so
  //: every ⋯ in the app is square rather than one more thing to remember.
  //: **One class for every ⋯** (INBOX 722, the owner: "meatball buttons have a
  //: visible outline, is that consistent with the rest of the app??"). The
  //: Library's cards and lines drew a resting `--shadow-sm` on a button whose
  //: fill and edge another rule had already cleared, so the ⋯ read as an
  //: outlined square there and as a plain glyph everywhere else. The class is
  //: the one place a surface cannot override: the ghost recipe is written once,
  //: in 08-consistency.css, DESIGN.md's "A ⋯ or ⋮ that opens a menu" row.
  opener.classList.add("icon-only", "kebab-opener");
  opener.setAttribute("aria-haspopup", "menu");
  opener.setAttribute("aria-expanded", "false");

  kebabMenu.rows(menu, items);
  wireMenuKeyboard(menu, opener);
  wrap.append(opener, menu);
  //: What a right-click on the row this menu belongs to opens at the pointer
  //: (`openRowMenu`), and what F2 looks through for Rename: the same items,
  //: so the two ways in cannot disagree about what the row can do.
  wrap.rowMenu = { items, ariaLabel };
  //: **Every ⋯ menu escapes its container, not just the ones somebody
  //: remembered.** Reported three times across three surfaces, the documents
  //: list, the gallery, and then the lightbox, always the same shape: the
  //: menu is `position: absolute` inside an ancestor that scrolls or paints a
  //: `backdrop-filter`, and either clips it.
  //:
  //: `wireEscapedActionMenu` was written to be opted into "for any menu known
  //: to live inside a scrolling ancestor", and that is the part that keeps
  //: failing: which ancestors scroll is not knowable from where the menu is
  //: built, and a caller added next year will not know either. Opting in
  //: *here* covers every `kebabMenu` at once, which is every ⋯ in the app.
  //:
  //: It is still not folded into `openActionMenu`, deliberately: the chat
  //: dock's popovers, the selection popup and the whiteboard's context menu
  //: build `.action-menu` by other routes, none of them are clipped, and
  //: rewriting what they all share to fix this class is the bigger change
  //: that function's own comment argues against.
  wireEscapedActionMenu(wrap);
  return wrap;
}

//: **A formatting-toolbar menu has to stay inside its panel**, and until this
//: ran it did not.
//:
//: Reported twice: *"formatting can go off the edge of the pannel in the
//: capture tab and im assuming the documents tab as well"* and *"dropdown
//: menus from the formatting bar get cut off and dont stay in the panel"*.
//: Measured in the capture composer at 1440px: the **Insert** menu spanned
//: x=164–356 against a panel starting at x=287, **123px of it outside the
//: panel's left edge**. The three menus at the right end of the same strip
//: were all comfortably inside, which is why this reads as intermittent.
//:
//: The cause is one line of CSS doing the right thing in the wrong place.
//: `.doc-dock-menu-list` is `position: absolute; right: 0`, anchored to its
//: opener's *right* edge, growing leftwards. That is correct for the menu it
//: was written for (the document ⋯, which sits at the right end of the header
//: row) and wrong for an opener near the left of a toolbar, where a 192px
//: menu is pushed straight out of the panel.
//:
//: Not fixable in CSS: which edge to anchor to depends on where the opener
//: happens to sit relative to a panel whose width changes with the window,
//: the sidebar and the chat dock. So it is measured on open, the same way
//: `wireEscapedActionMenu` handles the clipping case it owns.
//:
//: `toggle` does not bubble, so this listens in the capture phase, one
//: delegated listener covers the note composer's strip and the document
//: editor's, including any `<details>` menu added to either later.
function clampToolbarMenu(details, { retry = true } = {}) {
  const list = details.querySelector(".doc-dock-menu-list");
  if (!list) return;
  const opener = details.querySelector("summary") || details;
  // **Cleared, not zeroed: and this distinction is the whole bug below.**
  //
  // The inline values have to go before measuring, or the menu's own size is
  // measured from wherever the previous open left it. This used to clear them
  // by writing `left: 0; top: 0`, and then the guard two lines down could
  // `return`, leaving those zeros in place. A `position: fixed` element at
  // 0,0 sits in the top-left corner of whatever its containing block is,
  // which for these menus is the surrounding `.card`: reported as "the
  // toolbar dropdowns are now appearing in the top left corner of the panel",
  // with a screenshot of the Block menu pinned to the corner of the capture
  // card while its button sat 1,600px away.
  //
  // Writing "" removes the declaration instead, so a failed measurement falls
  // back to the stylesheet, which now says `top: auto; left: auto`, i.e. the
  // static position, i.e. roughly under the button. A wrong-but-near answer
  // beats a corner every time.
  list.style.left = "";
  list.style.top = "";
  list.style.right = "";
  const anchor = opener.getBoundingClientRect();
  const box = list.getBoundingClientRect();
  if (!box.width || !anchor.width) {
    // Nothing to measure *yet* is a real state: a `<details>` panel is not
    // laid out until the open takes effect, and this runs from the `toggle`
    // event. One retry on the next frame, once, a loop here would spin
    // forever on a menu that is genuinely empty.
    if (retry) requestAnimationFrame(() => clampToolbarMenu(details, { retry: false }));
    // Out of retries: show it where the stylesheet put it rather than never.
    // `.doc-dock-menu-list` is invisible until this class arrives.
    else list.classList.add("is-placed");
    return;
  }
  const margin = 8;
  // **Left-aligned to the opener, growing rightwards.**
  //
  // This was `anchor.right - box.width`, right-aligned, transcribed from the
  // stylesheet's `right: 0`, which is correct for `#doc-dock-menu` (a kebab at
  // the far right of the panel, where a menu growing rightwards would leave
  // the screen) and wrong for every menu in a toolbar. Measured: a 192px menu
  // right-aligned to a 41px icon button lands **151px to the left of the
  // button that opened it**, over the sidebar, on the capture toolbar, at
  // every viewport. Reported as "dropdowns are completely broken and dont show
  // in the capture notes and documents toolbars", which is what a menu that
  // opens nowhere near its control looks like from the outside.
  //
  // `clampToolbarMenu` only ever runs for `.doc-toolbar-menu` (see the toggle
  // listener below), so the kebab keeps the stylesheet's right-alignment and
  // this is a toolbar-only rule.
  let left = anchor.left;
  if (left + box.width > window.innerWidth - margin) {
    // No room to the right: right-align to the opener, which is the shape that
    // keeps a menu attached to its button near the end of a row.
    left = Math.min(anchor.right - box.width, window.innerWidth - margin - box.width);
  }
  // `margin` wins a tie deliberately: a viewport narrower than the menu cannot
  // satisfy both edges, and losing the *start* of the list is worse than
  // losing its end.
  if (left < margin) left = margin;
  let top = anchor.bottom + 4;
  if (top + box.height > window.innerHeight - margin) {
    // Flip above the opener, and only fall back to "pinned to the bottom" when
    // there is no room either way, a menu that covers its own button is still
    // better than one whose last item is unreachable.
    const above = anchor.top - 4 - box.height;
    top = above >= margin ? above : Math.max(margin, window.innerHeight - margin - box.height);
  }
  list.style.left = `${Math.round(left)}px`;
  list.style.top = `${Math.round(top)}px`;

  // **A second pass, because `position: fixed` is not always fixed to the
  // viewport**: an ancestor with `transform`, `filter`, `backdrop-filter`,
  // `contain` or `will-change` becomes the containing block, and `.card`
  // carries `backdrop-filter` with Glass on (measured live with the
  // background art on: a fixed child at left 0 inside `.card.doc-main` lands
  // at x=293). The reported "dropdowns flicker somewhere random" was that
  // offset (a menu given left 886 rendered at 1177). Rather than walk the
  // ancestors for a growing list of properties, measure where the panel
  // landed and correct by the difference: one layout read, zero when there
  // is no containing block; dx 0 (±1) on all six menus after.
  const landed = list.getBoundingClientRect();
  const driftX = left - landed.x;
  const driftY = top - landed.y;
  if (Math.abs(driftX) > 0.5 || Math.abs(driftY) > 0.5) {
    list.style.left = `${Math.round(left + driftX)}px`;
    list.style.top = `${Math.round(top + driftY)}px`;
  }
  // Only now is it allowed to paint -- see `.doc-dock-menu-list` in
  // 04-chat-dock-appearance.css for the flicker this prevents.
  list.classList.add("is-placed");
}

//: A fixed-position menu does not travel with the strip it belongs to, so any
//: scroll or resize while it is open would leave it stranded beside a button
//: that has moved. Re-placing on both is cheaper than the alternative (an
//: anchor-positioning polyfill) and covers the two ways it can happen: the
//: page scrolls under a sticky toolbar, or the toolbar itself is scrolled
//: sideways in row mode.
//: **The open ones, kept by their own `toggle`**, not looked for: this is a
//: capturing scroll listener on every tab with nothing open nearly always.
//: A selector cost 18ms of a 30-step scroll; the live collection that
//: replaced it is rebuilt after any change to the page, and the Notes list
//: changes every frame as cards come into view: 47ms of a 40-step scroll.
const OPEN_TOOLBAR_MENUS = new Set();

function replaceOpenToolbarMenus() {
  for (const details of OPEN_TOOLBAR_MENUS) {
    if (details.open && details.isConnected) clampToolbarMenu(details);
    else OPEN_TOOLBAR_MENUS.delete(details);
  }
}
window.addEventListener("resize", replaceOpenToolbarMenus);
window.addEventListener("scroll", replaceOpenToolbarMenus, true);

document.addEventListener(
  "toggle",
  (event) => {
    const details = event.target;
    //: Every `.doc-toolbar-menu` is a `<details>` (index.html, documents.js,
    //: graph.js); a popover's toggle carries no such class.
    if (!details.classList?.contains("doc-toolbar-menu")) return;
    if (!details.open) {
      OPEN_TOOLBAR_MENUS.delete(details);
      // Back to invisible for the next open, so it never paints unplaced.
      details.querySelector(".doc-dock-menu-list")?.classList.remove("is-placed");
      return;
    }
    //: One toolbar menu open at a time: a `<details>` never closes its
    //: neighbours, so two lists stood over each other (owner, 2026-10-12).
    for (const other of OPEN_TOOLBAR_MENUS) if (other !== details) other.open = false;
    OPEN_TOOLBAR_MENUS.add(details);
    clampToolbarMenu(details);
  },
  true
);

// "12.4k" beats "12417" when the number is a rough sense of scale, which is
// all a token count ever is.
//: **A model's name as a badge should say, at a glance, which model.**
//: Reported: "can you truncate hugging face model names in visual badges
//: except for in the model settings page to remove the hf.co/ part??"
//:
//: A HuggingFace id arrives as `hf.co/LiquidAI/LFM2.5-VL-1.6B` (Ollama's own
//: form): three segments of which only the last identifies the model, and
//: the first two eat the width a badge has. The org is kept off too: two
//: models from the same org differ in their last segment, never their first.
//: Settings, Models is deliberately *not* a caller: choosing a model to pull
//: needs the id you would actually type.
//:
//: Only prefixes that are registry addresses are stripped. `llama3.2:3b` and
//: `gemma3:latest` are already short and are returned untouched, tag and all.
function shortModelName(name) {
  const raw = String(name || "").trim();
  if (!raw) return "";
  const withoutHost = raw.replace(/^(https?:\/\/)?(hf\.co|huggingface\.co)\//i, "");
  //: Only when a registry host was actually stripped is the remaining
  //: `org/model` split safe: a bare `library/llama3` from a private registry
  //: keeps its shape, because there the org may be the only thing telling two
  //: models apart.
  if (withoutHost === raw) return raw;
  const parts = withoutHost.split("/").filter(Boolean);
  return parts.at(-1) || withoutHost;
}
window.shortModelName = shortModelName;

//: **A picture can carry two readings, and the lightbox showed one of them.**
//: Reported, and reproduced before it was touched: a `MediaUpload` or an
//: `Attachment` holds `ocr_text` (Tesseract's own pass, written automatically
//: the moment the file is saved into a note) and `vision_ocr_text` (a vision
//: model's transcription, always asked for by hand). With both stored, the
//: lightbox drew `vision_ocr_text || ocr_text` and the Tesseract reading was
//: nowhere on the surface built for reading: measured at 1440 with both seeded
//: through `POST /media/{id}/ocr` and `/vision-ocr`, `.lightbox-text` held the
//: vision reading and the whole `.lightbox-info` panel never contained a
//: character of the other one.
//:
//: What it shows now is not a new decision. The Library card's own reading
//: fold settled this exact question already (`renderLibraryImagesGallery`,
//: library.js): "Tesseract's reading goes inside the same disclosure, under
//: the vision one: it is the same question ('what does this say'), answered by
//: the other reader", labelled "Also read with Tesseract OCR" and left out
//: entirely when it is empty, which on a machine with no Tesseract is always.
//: This applies that decision to the one surface that missed it, in the
//: elements already there (`.lightbox-text`, `.lightbox-byline`), so there is
//: no second recipe and no new rule to lint.
//:
//: Stacked rather than behind a two-state control, on purpose: the lightbox is
//: the picture "at a size the text can be checked against", and two
//: transcriptions of one image are worth having open precisely so they can be
//: read against each other and against the page. A toggle answers "which one
//: is current", which is a question the badge on the card already answers,
//: and it makes the comparison impossible.
//:
//: One reader of the row, so the four surfaces that build a lightbox item
//: cannot drift apart again (`hydrate` here, the two menu rows that re-read a
//: picture, and `libraryLightboxItems` in library.js).
function lightboxReadingsFor(row) {
  const vision = (row?.vision_ocr_text || "").trim();
  const tesseract = (row?.ocr_text || "").trim();
  if (vision) {
    return {
      text: vision,
      byline: `Text read by ${shortModelName(row?.vision_ocr_model) || "a model"}`,
      //: Only a *second* reading is an alternate. With no vision reading the
      //: Tesseract one is the reading, and it is returned as `text` below
      //: rather than as a footnote to an empty panel.
      altText: tesseract,
      altByline: tesseract ? "Also read with Tesseract OCR" : "",
      //: Which stored field each one is, so the lightbox can delete the
      //: reading it shows (INBOX 421 e) rather than guess at the reader.
      textSource: "vision",
      altSource: tesseract ? "tesseract" : "",
    };
  }
  return {
    text: tesseract,
    byline: tesseract ? "Text read with Tesseract OCR" : "",
    altText: "",
    altByline: "",
    textSource: tesseract ? "tesseract" : "",
    altSource: "",
  };
}
window.lightboxReadingsFor = lightboxReadingsFor;

function formatTokens(n) {
  const count = Number(n) || 0;
  if (count < 1000) return String(count);
  return `${(count / 1000).toFixed(count < 10000 ? 1 : 0)}k`;
}

// Server timestamps are UTC. Most now carry an explicit offset or Z; older
// stored values may carry neither, and a naive string is parsed as LOCAL by
// JavaScript. One parser, so the assumption lives in exactly one place.
function parseServerTime(iso) {
  if (!iso) return null;
  const text = String(iso);
  const hasZone = /[Zz]$|[+-]\d{2}:?\d{2}$/.test(text);
  const date = new Date(hasZone ? text : `${text}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

// How long ago, in words. A wall of identical timestamps tells you nothing;
// "yesterday" and "3 weeks ago" are what you actually navigate by.
function relativeTime(iso) {
  // Timestamps now come back explicitly UTC ("...+00:00"), so the old
  // unconditional `iso + "Z"` produced "…+00:00Z", an unparseable string that
  // rendered literally as "Invalid Date" in the documents sidebar. Only assume
  // UTC when the value doesn't already say what it is.
  const then = parseServerTime(iso);
  if (!then) return "";
  const seconds = Math.max(0, (Date.now() - then.getTime()) / 1000);
  if (seconds < 90) return "just now";
  const minutes = seconds / 60;
  if (minutes < 60) return `${Math.round(minutes)} min ago`;
  const hours = minutes / 60;
  if (hours < 24) return `${Math.round(hours)}h ago`;
  const days = Math.round(hours / 24);
  if (days === 1) return "yesterday";
  if (days < 7) return `${nounCount(days, "day")} ago`;
  // Screenshotted as "1 weeks ago". Rounding 8 days gives 1, and the plural
  // was hard-coded: the only branch here that forgot to agree with its own
  // number.
  const weeks = Math.round(days / 7);
  if (days < 30) return `${nounCount(weeks, "week")} ago`;
  return then.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

//: How many chats the switcher shows. Searching and sorting all of them is
//: the Library's job now (§36F); this list exists so the chat you were in ten
//: minutes ago is one click away without leaving the tab you are typing in,
//: and eight is comfortably more than "the one before this one" while still
//: fitting beside a conversation.
const RECENT_CHATS_SHOWN = 8;

//: The empty-state recipe (icon, title, one sentence, one action), drawn here and not
//: shipped in the page (the boot element cap); the grey line it replaces had none of them.
function chatListEmptyState(empty, term) {
  const icon = document.createElement("span");
  icon.className = "empty-icon";
  icon.setAttribute("aria-hidden", "true");
  setLabel(icon, "ph:chats");
  const title = document.createElement("p");
  title.className = "empty-title";
  title.textContent = term ? "No chats match" : "No saved chats yet";
  const hint = document.createElement("p");
  hint.textContent = term ? "The search reads titles and what was said." : "Ask something to start one.";
  empty.replaceChildren(icon, title, hint);
  if (!term) {
    const start = document.createElement("button");
    start.type = "button";
    start.className = "ghost small";
    start.dataset.emptyAction = "new-chat";
    setLabel(start, "ph:plus New chat");
    empty.appendChild(start);
  }
}

//: The ⋯ menu's rows for one saved chat, pin to delete (`loadConversationList`).
function conversationMenuItems(conversation) {
  const items = [];
  items.push(
    makeMenuItem(
      conversation.pinned ? "ph:push-pin-slash Unpin" : "ph:push-pin Pin",
      conversation.pinned ? "Let this chat sort by date again" : "Keep this chat at the top",
      async () => {
        await apiJson(`/conversations/${conversation.id}/pin`, {
          method: "PUT",
          body: JSON.stringify({ pinned: !conversation.pinned }),
        });
        chatWriteRecord("chatPinUndo", conversation.id, !conversation.pinned);
        loadConversationList();
      }
    )
  );
  items.push(
    makeMenuItem("ph:pencil-simple Rename", "Rename this chat", async () => {
      const next = await promptTitle("Rename this chat", conversation.title);
      if (!next) return;
      await apiJson(`/conversations/${conversation.id}`, {
        method: "PUT",
        body: JSON.stringify({ title: next }),
      });
      chatWriteRecord("chatTitleUndo", conversation.id, conversation.title, next);
      if (chatConv.id === conversation.id) $("chat-title").textContent = next;
      loadConversationList();
    })
  );
  items.push(
    makeMenuItem("ph:folder Move to folder", "File this chat in a folder", async () => {
      if (await lazyScript("/js/chat-order.js")) ChatOrder.move(conversation);
    })
  );
  items.push(
    makeMenuItem("ph:sparkle Name with Atlas", "Let Atlas name this chat", async () => {
      //: Asked for, so answered directly: the activity notice below obeys
      //: "AI activity: panel only", and with that set the click showed
      //: nothing at all, start or finish (the owner at release).
      toast("Atlas is naming this chat…");
      const named = await apiJson(`/conversations/${conversation.id}/retitle`, {
        method: "POST",
      }).catch((e) => {
        toast(e.message, true);
        return null;
      });
      if (!named) return;
      if (chatConv.id === conversation.id) $("chat-title").textContent = named.title;
      if (named.title === conversation.title) toast(voiceLine("done", "Kept the first question as the title"));
      else chatWriteRecord("chatTitleUndo", conversation.id, conversation.title, named.title, named.ai_named ? `Named “${named.title}”.` : "Used the first question as the title.");
      loadConversationList();
    })
  );
  items.push(appLinkMenuItem("chat", conversation.id));
  items.push(
    // Not destructive, so not grouped with Delete below, same "keep it,
    // but out of the way" action Notes already has for entries (BACKLOG
    // §30b's named remaining scope: chats and documents). Reachable
    // again from the Library's Shelved filter.
    makeMenuItem("ph:archive Archive", "Keep it, but out of the way, not deleted", async () => {
      await apiJson(`/conversations/${conversation.id}/archive`, { method: "PUT" });
      if (chatConv.id === conversation.id) newChatConversation();
      //: Awaited, so the row is gone by the time the toast says where it went (AI21).
      await loadConversationList();
      chatWriteRecord("chatArchiveUndo", conversation.id, conversation.title);
    })
  );
  items.push(
    makeMenuItem("ph:trash Delete", "Delete this chat", async () => {
      if (!(await confirmDialog("Delete this saved chat?"))) return;
      const gone = await apiJson(`/conversations/${conversation.id}`, { method: "DELETE" });
      if (chatConv.id === conversation.id) newChatConversation();
      loadConversationList();
      chatDeleteUndo(gone);
    })
  );
  return items;
}

async function loadConversationList() {
  //: Placeholders while the list is on its way, and no "no saved chats"
  //: until the answer says so (INBOX 435 (6), skeletons.js).
  const list = $("conversation-list");
  showSkeletons(list, 4, "li");
  if (!list.children.length || list.querySelector(".skeleton")) $("conv-empty")?.classList.add("hidden");
  //: A failed read says so with Try again; "No saved chats yet" is for a list that came back empty.
  //: The search box asks the server, which reads titles and message text (E47).
  const term = $("chat-sidebar-search").value.trim();
  const asked = (loadConversationList.n = -~loadConversationList.n); // the newest read owns the list
  //: The sort and grouping are `chat-order.js`'s (lazy): the server holds the view, so a typed "sort my chats by name" changes it too.
  const ordering = lazyScript("/js/chat-order.js").then((ok) => ok && ChatOrder.load());
  const loaded = await loadSurface($("conv-empty"), "your chats", () => apiJson(`/conversations?q=${encodeURIComponent(term)}`));
  clearSkeletons(list);
  const view = await ordering;
  if (asked !== loadConversationList.n) return;
  if (!loaded) return list.replaceChildren();
  if (view && !$("chat-sidebar-view").firstChild) ChatOrder.mount();
  const conversations = view ? ChatOrder.rows(loaded, view, ChatOrder.limit(term)) : loaded.slice(0, RECENT_CHATS_SHOWN);
  //: Rows keyed by id (L462): an unchanged chat is the node already drawn; one that arrives or goes after the first paint fades.
  list.dataset.group = "chats";
  loadConversationList.rows.begin(term, list);
  list.replaceChildren();
  const empty = $("conv-empty");
  empty.classList.toggle("hidden", conversations.length > 0);
  if (!conversations.length) chatListEmptyState(empty, term);

  let sawUnpinned = !!view && view.group !== "none"; // a heading marks each group, so no divider
  for (const conversation of conversations) {
    if (conversation.heading) {
      list.appendChild(ChatOrder.groupRow(conversation.heading));
      continue;
    }
    // One divider between the pinned block and the rest, so "pinned" reads as
    // a section rather than as an unexplained reordering.
    if (!conversation.pinned && !sawUnpinned && list.children.length) {
      const rule = document.createElement("li");
      rule.className = "conv-divider";
      rule.setAttribute("aria-hidden", "true");
      list.appendChild(rule);
    }
    if (!conversation.pinned) sawUnpinned = true;

    const sig = `${conversation.id === chatConv.id}|${relativeTime(conversation.last_at)}|${JSON.stringify(conversation)}`;
    list.appendChild(loadConversationList.rows.row(conversation.id, sig, () => loadConversationList.row(conversation)));
  }
  loadConversationList.rows.end(list);
  //: The Group by control and the section headings (lazy, chat-groups.js).
  lazyScript("/js/chat-groups.js").then((ok) => ok && chatGroups(list));
}

loadConversationList.rows = windowRows.keyed();

//: One saved chat's row (`loadConversationList`).
loadConversationList.row = function (conversation) {
  const li = document.createElement("li");
  if (conversation.id === chatConv.id) li.classList.add("active-conv");
  if (conversation.pinned) li.classList.add("pinned-conv");
  Object.assign(li.dataset, { at: conversation.last_at, turns: conversation.turns });

  //: **The whole row opens the chat, not just the words in it.** Reported:
  //: "I clicked on other chat conversations in the chat sidebar but the
  //: conversations didnt visibly select in the sidebar." Measured: the
  //: `<li>` is 268x48 and `.conv-title`, which carried the only click
  //: handler: is 211x35. The 6.4px/9.6px padding ring and the gutter kept
  //: clear for the ⋯ are dead: `elementFromPoint` returns the `<li>` at the
  //: row's top edge, bottom edge, left edge and right-hand side alike. So
  //: roughly a third of every row did nothing when clicked, which reads
  //: exactly like a selection that failed rather than a click that missed.
  //:
  //: On the `<li>`, with the actions cluster excluded: a click on the ⋯ (or
  //: on anything inside the menu it opens) is not a request to switch
  //: conversations. `aria-current` says which row is the open one to a
  //: screen reader, which the accent fill says to everyone else.
  li.addEventListener("click", (event) => {
    if (event.target instanceof Element && event.target.closest(".entry-actions")) return;
    openConversation(conversation.id);
  });
  li.setAttribute("aria-current", conversation.id === chatConv.id ? "true" : "false");

  const title = document.createElement("span");
  title.className = "conv-title";
  title.title = "Open this chat";
  //: The row opened on a click only (audit 1028 E36): the title is the
  //: keyboard's way in, Enter or Space, beside the row's own ⋯ button.
  title.tabIndex = 0;
  title.setAttribute("role", "button");
  title.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    openConversation(conversation.id);
  });

  const name = document.createElement("span");
  name.className = "conv-name";
  setLabel(name, `${conversation.pinned ? "ph:push-pin " : ""}${conversation.title}`);
  const meta = document.createElement("span");
  meta.className = "conv-meta muted";
  const bits = [relativeTime(conversation.last_at)];
  if (conversation.turns) {
    bits.push(`${conversation.turns} ${conversation.turns === 1 ? "turn" : "turns"}`);
  }
  // "tok" rather than "tokens": the row is one line by design, and the
  // number is the useful part, spelling out the unit is what pushed it
  // into an ellipsis at the default sidebar width.
  if (conversation.tokens) bits.push(`${formatTokens(conversation.tokens)} tok`);
  meta.textContent = bits.join(" · ");
  //: The hover holds the exact time (OPEN #593); the row reads relative.
  meta.title = [parseServerTime(conversation.last_at)?.toLocaleString(undefined, { dateStyle: "full", timeStyle: "short", ...clockOptions() }), ...bits.slice(1)].filter(Boolean).join(" · ");
  title.append(name, meta);
  // The title often isn't the subject: show what was actually asked.
  if (conversation.preview && conversation.preview !== conversation.title) {
    title.title = conversation.preview;
  }
  // One ⋯ instead of three buttons. In a sidebar this narrow they were
  // taking most of the row, leaving a few characters of the chat's name.
  const actions = document.createElement("span");
  actions.className = "entry-actions";
  const items = conversationMenuItems(conversation);
  //: Six rows is past the ceiling (DESIGN.md): what you do to it, its address, and the two that put it away.
  const group = (item) => (/Copy app link/.test(item.label) ? "copy" : /Archive|Delete/.test(item.label) ? "end" : "act");
  actions.appendChild(kebabMenu(items.map((item) => ({ ...item, group: group(item) })), `Actions for ${conversation.title}`, { vertical: true }));
  li.append(title, actions);
  return li;
};

// An edited answer is labelled, always. A transcript that silently presents
// your words as the model's is worse than no transcript.
function editedMarker() {
  const tag = document.createElement("span");
  tag.className = "edited-marker muted";
  tag.textContent = "edited by you";
  tag.title = "You changed this answer after the model wrote it";
  return tag;
}

//: One saved assistant turn drawn back into the pane: its run, badge, sources, chips and actions (`openConversation`).
function replaySavedAssistantMessage(message, lastQuestionText) {
  const handles = addAssistantBubble(message.persona || null);
  // Replay the run in the order it happened when the turn recorded one.
  // Older turns (saved before steps existed) only have the flattened
  // thinking/tools/answer, so they're rebuilt in that fixed order, 
  // everything is still shown, just without the interleaving.
  if (message.steps?.length) {
    handles.timeline.replay(message.steps);
  } else {
    if (message.thinking) handles.timeline.thinking(message.thinking);
    // Re-draw the tool-activity chips (Wave G) so they don't vanish on
    // reload the way they used to (user-reported).
    for (const t of message.tools || []) {
      handles.timeline.tool(toolChip(t.label, t.ok !== false, t));
    }
    if (message.content) handles.timeline.answer(message.content);
  }
  handles.timeline.finalise();
  //: …and the step group, so a replayed turn does not reopen with
  //: "Working: 3 steps" over a conversation that finished yesterday.
  handles.timeline.finish?.();
  // Rebuild the metadata line. Reported in IDEAS.md as "chat message
  // metadata disappears on reload": it was only ever built from the live
  // stream, so reopening a chat showed answers with nothing to say which
  // model wrote them or what they cost. Turns saved before this stored no
  // stats and correctly get no line, rather than a row of "?"s.
  //: Badge and note card as the live answer drew them (INBOX 1693): `by` is saved with the reply.
  const by = message.by;
  if (by) finishReply(null, { ...by, bubble: handles.bubble, why: message.why, records: handles.recordsHolder });
  //: A reopened conversation gets its meter back from the last turn that recorded one.
  if (message.stats) renderChatContextMeter(message.stats);
  if (message.wrote) handles.bubble.dataset.wrote = "1";
  if (message.stats || by) {
    handles.bubble.appendChild(
      messageMetaLine({
        ...message, // stats and stopped, as saved
        model: (message.stats || by).model,
        elapsedMs: message.elapsed_ms,
        toolCount: (message.tools || []).length,
        rounds: (message.stats || by).round || 0,
        usedTools: message.used_tools,
      })
    );
  }
  //: The Sources panel is rebuilt, not the old "N matching notes" disclosure; `touched` comes off the saved tool events.
  const savedInput = {
    meta: {
      raw_results: message.raw_results || [],
      search_mode: message.search_mode,
    },
    toolEvents: message.tools || [],
    touched: (message.tools || []).flatMap((t) => t.touched || []),
    sentences: message.sentence_grounding,
    composed: Boolean(message.by?.composed),
  };
  //: The panel's order, built once and handed to the citation pass below
  //: as the live path does (chat-attach.js, `turnSources`). Reopening
  //: passed `null` there, so the marks fell back to "order first cited"
  //: and a note that was 8 in the panel read 1 in the prose while its
  //: peek showed source 8 (the owner, INBOX 430).
  const savedOrder = chatSourcesFrom(savedInput);
  const savedSources = chatSourcesPanel({ ...savedInput, sources: savedOrder });
  if (savedSources) {
    handles.recordsHolder.appendChild(savedSources);
  } else if (message.raw_results) {
    renderRecordsDetails(handles.recordsHolder, { ...message, match_info: message.match_info || {}, connected_ids: message.connected_ids || [] });
  }
  // Same reload-reconstruction fix as raw_results just above, for the
  // "Grounded in" chips: reported directly as disappearing once the chat
  // tab was left or the session ended, since nothing rebuilt this on
  // reopen either.
  if (message.sentence_grounding) {
    renderAnswerGrounding(
      handles.groundingHolder,
      message.sentence_grounding,
      message.raw_results || [],
      handles.bubble?.querySelectorAll(".bubble-answer") || null,
      "",
      savedOrder,
      //: Saved on the turn by the server from the same counter the live
      //: stream used, so the notice survives reopening the chat.
      message.support || null,
      message.picture_alts || null
    );
  }
  placeAnswerFigures(handles.bubble?.querySelectorAll(".bubble-answer"), message, lastQuestionText);
  // And the same shape again for the "what to ask next" chips, reported
  // separately: "suggested repsponse continuation prompts in chat doesnt
  // persist and disappears once I switch chat sessions or quit the app".
  // Rendered through the same function the live path uses, so a restored
  // chip is not a slightly different chip.
  if (message.followups) {
    renderFollowups(handles.bubble, message.followups);
  }
  renderToolConfirm.saved(handles, message);
  //: And the Resume and Edit-step buttons, which disappeared on reopen for
  //: the same reason and are rebuilt through the same function the live
  //: path uses, from the state saved with the turn.
  if (message.resume) {
    appendRunResumeControls(handles.bubble, {
      ...message.resume,
      timeline: handles.timeline,
    });
  }
  const turnIndex = chatConv.turns.length; // index this pair will occupy
  if (message.edited) handles.bubble.appendChild(editedMarker());
  //: The same list the live stream builds, see `assistantMessageActions`.
  //: These two paths had already drifted (this one had Edit and no fork or
  //: rewrite; the live one the reverse), which is how a fix lands on half
  //: the app's messages.
  assistantMessageActions({
    bubble: handles.bubble,
    text: message.content,
    question: lastQuestionText,
    message,
    onEdit: () => editChatAnswer(handles, turnIndex, message.content),
  });
  if (lastQuestionText !== null) {
    chatConv.turns.push({ question: lastQuestionText, answer: message.content, objects: message.objects, frame: message.frame });
  }
}

async function openConversation(id, turn = null) {
  //: A leave held for a reply is resumed on the same turn the call named.
  if (turn !== null && chatLeaveHeld(() => openConversation(id, turn))) return;
  if (chatLeaveHeld(() => openConversation(id))) return;
  const full = await apiJson(`/conversations/${id}`).catch(() => null);
  if (!full) return;
  //: The replayed run is drawn by `agentTimeline`, in the chat turn's lazy file.
  if (!(await ensureModule("chatTurn"))) return lazyLoadFailed();
  // Before the pane is rebuilt, not after: this reads the composer state that
  // belongs to the conversation being left.
  releaseChatComposer();
  // ROADMAP.md item 13: switching between saved chats was invisible to
  // back/forward. Recorded here rather than at each of this function's
  // call sites (the sidebar, the Library) so neither has to remember to.
  recordTabVisit("chat", `conv:${full.id}`, full.title || "");
  chatConv = { id: full.id, turns: [] };
  syncChatPrivate();
  chatAwaitingAgentAnswer = false; // a saved thread's own pending ask, if any, isn't answerable live
  // Not carried across conversations, and not persisted: re-deriving it is one
  // click, and a summary restored against the wrong thread would be worse than
  // no summary at all.
  chatSummary = null;
  renderCompressionState();
  $("chat-title").textContent = full.title;
  renderChatUsage(full.tokens);
  //: **Give the starter chips back before clearing the pane, not after.**
  //:
  //: Reported with a screenshot: *"I cant view older chat sessions, the
  //: panel/page just appears blank."* The title, model and token count in the
  //: header were all correct, only the transcript was empty, which is what
  //: made it look like a rendering problem with the messages rather than a
  //: crash.
  //:
  //: `#chat-suggest` is **on loan**. `chatEmptyState` *moves* that element out
  //: of the dock and into `.chat-empty` inside `#chat-messages` (see its own
  //: comment on why the starters belong with the welcome). So on any chat that
  //: was showing the empty state, every fresh load of the tab, the element
  //: is a child of the very thing being wiped here: `replaceChildren()`
  //: destroyed it, and the next line dereferenced `null` and threw.
  //:
  //: The throw landed exactly between "clear the transcript" and "render the
  //: messages", so the pane was emptied and then nothing was drawn. Every
  //: saved conversation opened blank, and the console error was the only
  //: sign.
  //:
  //: `clearChatEmptyState` already knows how to return the chips to the dock, 
  //: it exists for this, so the fix is to let it run first rather than to
  //: null-guard the symptom.
  clearChatEmptyState();
  $("chat-messages").replaceChildren();
  //: Optional-chained regardless: this element is moved between two parents at
  //: runtime, and a second caller that clears the pane should degrade to a
  //: stale chip strip rather than to a blank conversation.
  $("chat-suggest")?.classList.add("hidden");
  let lastQuestionText = null;
  for (const message of full.messages) {
    if (message.role === "user") {
      lastQuestionText = message.content;
      const asked = addBubble("user", message.content, message.attachments);
      if (message.followup_of) markFollowup(asked, message.followup_of);
    } else {
      replaySavedAssistantMessage(message, lastQuestionText);
    }
  }
  // A conversation that is still being answered has not saved that turn yet, 
  // the save happens when the stream ends, so what came back from the server
  // above is the thread *without* the message in flight. Left alone, coming
  // back to it shows either an empty pane or a thread missing its newest
  // question: exactly the "my message disappeared" this whole change is about.
  // Saying so is the honest render, and the note is replaced by the real turn
  // the moment the stream finishes and the list refreshes.
  if (isStreamingConversation(full.id)) {
    // Coming back to the thread that is still being answered. The saved
    // messages above are the thread *without* this turn, it has not been
    // written yet, or exists only as a half-finished checkpoint row, which is
    // the reported "empty message bubble". Drop that partial and put the live
    // nodes back instead.
    const lastAssistant = [...$("chat-messages").querySelectorAll(".msg.assistant")].pop();
    if (lastAssistant && !lastAssistant.textContent.trim()) {
      const asked = lastAssistant.previousElementSibling;
      if (asked?.matches(".msg")) asked.remove();
      lastAssistant.remove();
    }
    reattachStreamingTurn();
  } else if (!full.messages.length) {
    renderChatEmptyState();
  }
  if (lastQuestionText) lastChatQuestion = lastQuestionText;
  renderChatTurnCount();
  lazyScript("/js/chat-time.js").then(() => stampChatTimes(full.messages));
  loadConversationList();
  //: Where it was left, not always its end (Placed 2026-09-09 item 99 (b)).
  if (isStreamingConversation(full.id)) chatScrollToEnd();
  else if (Number.isInteger(turn) && $("chat-messages").querySelectorAll(".msg")[turn]) {
    //: A Library hit inside the chat opens at the message that has the words (L78).
    flashRevealed($("chat-messages").querySelectorAll(".msg")[turn]);
  } else restoreChatPosition(full.id);
}

async function loadChatSuggestions() {
  // Only the welcome placeholder may be present, real messages hide the chips.
  if ($("chat-messages").querySelector(".msg")) return;
  loadChatSuggestions.pending = true;
  const picks = await apiJson("/chat/suggestions").catch(() => []);
  loadChatSuggestions.pending = false;

  // Re-check after the await in case a message was sent while we waited
  if ($("chat-messages").querySelector(".msg")) return;

  // batch-a.md's last item: `#chat-suggest` is on loan to `.chat-empty`
  // (see the long comment on `openConversation` below) and `newChatConversation`
  // used to wipe `#chat-messages` with a bare `replaceChildren()` without
  // sending it home first, so a "+ New" click while this call was still
  // awaiting the network took the element it was about to write to with it.
  // `newChatConversation` returns it home first now (below), so this should
  // not fire in practice any more; kept as the same defensive `?.`
  // `openConversation` already uses at its own call site, since a null box
  // here would otherwise throw past the point where anything could tell.
  const box = $("chat-suggest");
  if (!box) return;
  clearSkeletons(box);
  box.replaceChildren();
  box.classList.toggle("hidden", picks.length === 0);
  //: The empty card shows skeletons for these (`renderChatEmptyState`); the
  //: chips go in below in this same task, so no frame shows neither.
  $("chat-messages").querySelector(".chat-empty")?.classList.remove("chat-empty-waiting");
  if (!picks.length) return;
  const label = document.createElement("span");
  label.className = "muted";
  //: UX-07: with no model a chip goes to Notes, Ask, and says so.
  label.textContent = aiIsOff() ? "Try in Ask:" : "Try asking:";
  box.appendChild(label);
  for (const question of picks) {
    //: No model: the chips go to Notes, Ask, like the dashboard's Ask tile
    //: (INBOX 472: they answered "no saved notes" over two notes).
    const chipEl = chip(question, "", async () => {
      if (aiIsOff()) {
        await switchTab("notes");
        showNotesSection("ask");
        $("question").value = question;
        askQuestion(question);
        return;
      }
      sendChatMessage(question);
    });
    box.appendChild(chipEl);
  }
  //: They arrive after the welcome was drawn, so the welcome takes them now.
  const empty = $("chat-messages").querySelector(".chat-empty");
  if (empty && !empty.contains(box)) empty.appendChild(box);
  // These chips arrive after the tab is drawn and are a row or two of height
  // the composer's fit was measured without.
  refitComposer();
}

// Personas section in Settings (Wave C, editing + reset in Wave D).
// Mirrors the backend's built-ins: editing one saves an override with the
// same name (the saved list wins), and Reset deletes the override.
//: The name, and the function that reads it. The function is kept even now
//: that the constant is declared above it, because `GUIDE_NAME` is still
//: settings.js's and the two are read the same way; the `typeof` guard is
//: what stopped the first version of this throwing at boot, when the
//: constant lived in the last script on the page and `renderPlanToggle()`
//: read it at load.
//: One name for the notebook's AI, spelt once (INBOX 225). It lives here
//: rather than in settings.js because index.html loads app.js first and
//: settings.js last: a module-level string anywhere else in the app can read
//: this one at load time, and could not read a constant declared in the last
//: script on the page. The backend's `AI_NAME` in ai/__init__.py is the same
//: word.
const AI_NAME = "Atlas";

function aiNameNow() {
  return AI_NAME;
}

//: The built-in librarian is Atlas; a preference saved as "Librarian" from
//: before the rename reads as Atlas everywhere (INBOX 237).
function personaDisplayName(name) {
  return !name || name === "Librarian" ? aiNameNow() : name;
}

// --- thinking words (rotating words beside the thinking dots) --------------
//
// Asked for directly: rotating "thinking words" next to the three-dot
// indicator, like Claude Code's ("Pondering…", "Spelunking…"), customisable
// per persona. The app's own default, and Atlas's (the built-in persona
// most worth a voice of its own); Coach's and Analyst's are the other two
// built-ins. `PersonaItem.thinking_words` (routes_settings.py) is where a
// custom override for any of these, or for a person's own persona, lives:
// this file only supplies what a persona gets when it has never set one.
const DEFAULT_THINKING_WORDS = [
  "Thinking", "Pondering", "Leafing through your notes", "Connecting the dots",
  "Following a thread", "Mulling it over", "Cross-referencing", "Gathering thoughts",
  "Tracing the links", "Sifting", "Weighing it up", "Piecing it together",
  "Reading between the lines", "Consulting the margins", "Untangling", "Distilling",
];
const ATLAS_THINKING_WORDS = [
  "Stargazing", "Charting constellations", "Consulting the stars", "Drifting through the nebula",
  "Orbiting the question", "Tracing starlight", "Aligning the planets", "Catching a comet",
  "Listening between the stars", "Counting moons", "Weaving stardust", "Following a meteor",
  "Spinning up a galaxy", "Reading the night sky", "Gathering starlight", "Mapping your cosmos",
];
const COACH_THINKING_WORDS = [
  "Cheering you on", "Spotting your wins", "Tracking your progress", "Finding your next step",
  "Celebrating the small stuff", "Looking for momentum", "Noticing what is working", "Building on your streak",
  "Coaching it through", "Setting the pace", "Looking for a breakthrough", "Weighing your options",
  "Finding the encouraging angle", "Charting your growth", "Rooting for you", "Keeping score of progress",
];
const ANALYST_THINKING_WORDS = [
  "Crunching the numbers", "Extracting the facts", "Spotting the pattern", "Cross-checking the data",
  "Organising the findings", "Running the figures", "Verifying the details", "Mapping the variables",
  "Isolating the signal", "Tabulating the results", "Auditing the notes", "Correlating the evidence",
  "Drawing the trend line", "Parsing the record", "Weighing the evidence", "Compiling the summary",
];

//: Which built-in list belongs to which built-in name. A function, like
//: `builtinPersonas()` beside it, since the app's own persona's key is
//: `aiNameNow()`, not a literal "Atlas": Atlas's own words apply only while
//: the AI is still actually named that, the same test `chatHeadIsAtlas`
//: (chat-agent.js) already makes for the avatar.
function builtinThinkingWords() {
  const name = aiNameNow();
  return {
    [name]: name === "Atlas" ? ATLAS_THINKING_WORDS : DEFAULT_THINKING_WORDS,
    Coach: COACH_THINKING_WORDS,
    Analyst: ANALYST_THINKING_WORDS,
  };
}

//: **What rotates beside the thinking dots for a given persona.** A custom
//: override (`PersonaItem.thinking_words`, saved through the persona editor
//: or "Suggest with AI") wins; a built-in persona's own list is next; the
//: app's default list is what everyone else, including a person's own
//: from-scratch persona, gets. `personaName` is whatever `typingDots`/
//: `progressLine` were handed, the same value `personaDisplayName` already
//: normalises everywhere else (`null`, `"Librarian"`, a real name).
function thinkingWordsFor(personaName) {
  const writer = personaDisplayName(personaName);
  const overrides = prefsCache?.personas || [];
  const custom = overrides.find((p) => p.name === writer || p.name === personaName);
  if (custom && Array.isArray(custom.thinking_words) && custom.thinking_words.length) {
    return custom.thinking_words;
  }
  const builtin = builtinThinkingWords();
  return builtin[writer] || DEFAULT_THINKING_WORDS;
}

//: **The feature's own switch, stored the way its nearest sibling control
//: is.** `progress-motion` (chat.js's `progressMotionWanted`, settings.js's
//: Appearance section) governs the same indicator and is a per-browser
//: `localStorage` setting, never sent to the server: this matches it rather
//: than round-tripping `/preferences` for a display toggle, and reads
//: `localStorage` directly rather than through `appearancePref` (settings.js,
//: a lazily-fetched-feeling name but actually boot-loaded; direct is simpler
//: and asks nothing of load order either way). Missing (never set) or "on"
//: means shown, matching this app's other on-by-default switches
//: ("avatar-follow", "grammar_check").
function wantsThinkingWords() {
  try {
    return prefs.get("show-thinking-words", null) !== "off";
  } catch {
    return true; // no localStorage (private mode, a blocked origin): default on
  }
}

//: A function, not a table: the librarian is named after the app's AI
//: (`AI_NAME`, settings.js), so its key and its prompt are built from that
//: name when asked for, the same way `librarian.DEFAULT_PERSONA` is built
//: from the backend's `AI_NAME` (the owner, 2026-09-14: "since you were
//: using {ai name} as the ai name variable, should that be used instead??").
function builtinPersonas() {
  const name = aiNameNow();
  return {
    [name]: `You are ${name}, the librarian of this notebook: warm, curious and a little witty. You know these notes well, love spotting how they connect, speak plainly, and say so when the notes don't know.`,
    Coach:
      "You are an encouraging personal coach reviewing the user's notes. " +
      "Spot patterns, celebrate progress, and suggest one concrete next step.",
    Analyst:
      "You are a precise analyst. Extract the facts, numbers, and patterns " +
      "from the notes and organise your answer clearly.",
  };
}

let personaEditing = null; // name currently in inline-edit mode

//: "Same as Chat" follows Chat's picker, so its face does too.
document.addEventListener("change", (event) => {
  if (event.target?.id === "persona-select") paintDashboardPersonaMark();
});

// --- where focus goes when a dialog closes (SH5, SH2, BD13, DC11, GR6) -------------
//: One pair for every dialog and panel that is not a sheet: `focusBackTo`
//: on close and `focusFirstIn` (notifications.js, its only caller) on open. An opener that is gone, hidden or
//: just `<body>` (a dialog opened by a key, the palette or the API) falls
//: to `fallback`, a selector or element, so a close never leaves the page
//: with nothing focused. Returns whether anything took focus.
function focusBackTo(opener, fallback = null) {
  const candidates = [opener, typeof fallback === "string" ? document.querySelector(fallback) : fallback];
  for (const el of candidates) {
    if (!(el instanceof HTMLElement) || el === document.body || !el.isConnected) continue;
    if (!el.getClientRects().length || el.closest("[inert]")) continue;
    el.focus();
    if (document.activeElement === el) return true;
  }
  return false;
}

// --- a switch says "switch" (APG switch, Radix Switch) ----------------------------
//: Settings' toggles are native checkboxes drawn as switches (06-timeline-dialogs.css, "one switch, everywhere a checkbox means on or off"), so a screen reader said "checkbox". `role="switch"` on the input keeps the browser's checked state and keys and changes only the word. The list is that rule's selector list (`tests/test_switch_role.py` holds the two together); a pane's boxes are stamped as `enhanceAllSelects` shows it, the page's once it is idle, and any other when it takes focus.
(() => {
  const SWITCH_BOXES = [
    ".settings-section label>input[type=checkbox]", ".setting-check input[type=checkbox]", ".tools-toggle input[type=checkbox]",
    "#tool-list input[type=checkbox]", ".library-toolbar label>input[type=checkbox]", ".check-row input[type=checkbox]",
    ".semantic-toggle input[type=checkbox]", ".library-sort-check input[type=checkbox]",
    ".checkbox-label>input[type=checkbox]:not(.sr-only)", ".wb-snap-label input[type=checkbox]",
  ].join(", ");
  const stamp = (box) => {
    if (box instanceof HTMLInputElement && box.type === "checkbox" && !box.hasAttribute("role") && box.matches(SWITCH_BOXES)) box.setAttribute("role", "switch");
  };
  document.addEventListener("focusin", (event) => stamp(event.target), true);
  enhanceAllSelects.stampSwitches = (root) => root.querySelectorAll(SWITCH_BOXES).forEach(stamp);
  (window.requestIdleCallback || setTimeout)(() => enhanceAllSelects.stampSwitches(document));
})();
