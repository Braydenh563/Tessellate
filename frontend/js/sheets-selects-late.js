// sheets-selects-late.js: helpers of sheets-selects.js that only lazy files call (boot gzip budget); listed before their callers in every bundle that carries one.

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
    //: `disabled` mutes a row without blocking it (`kebabMenu`'s rule: `run` still fires), `current` marks the chosen one.
    button.className = item.disabled ? "menu-item menu-item-unavailable" : "menu-item";
    button.setAttribute("role", "menuitem");
    setLabel(button, item.label);
    if (typeof item.lead === "function") button.prepend(item.lead());
    if (item.disabled) button.setAttribute("aria-disabled", "true");
    if (item.current) button.setAttribute("aria-current", "true");
    if (item.title) button.title = item.title;
    if (item.description) button.setAttribute("aria-description", item.description);
    menuRowFits(button, item.title || "");
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      await buildMenuItemButton.run(button, item.run);
    });
    menu.appendChild(button);
  }
  wireMenuKeyboard(menu, opener);
  wrap.append(opener, menu);
  return wrap;
}

// An edited answer is labelled, always. A transcript that silently presents
// your words as the model's is worse than no transcript.
function editedMarker() {
  const tag = document.createElement("span");
  tag.className = "edited-marker muted";
  tag.textContent = "edited by you";
  tag.title = "Changed after the model wrote it"; tag.setAttribute("aria-description", "You changed this answer after the model wrote it");
  return tag;
}

//: The one-field dialog that renames a chat or a folder.
async function promptTitle(message, initial) {
  const asked = promptDialog(message, initial);
  //: A blank title cannot be saved (the field is required, so Save says
  //: so in place), which makes "" mean one thing: Esc or Cancel, and that
  //: changes nothing, so nothing is said (AI19; it toasted "Title kept.").
  const field = document.querySelector(".prompt-card input");
  field.maxLength = 120;
  field.required = true;
  return (await asked)?.trim() || null;
}
