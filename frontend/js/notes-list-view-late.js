// notes-list-view-late.js: functions of notes-list-view.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

function categoryMenuItems(meta, { inPanel = false } = {}) {
  const items = [
    { label: "ph:pencil-simple Rename…", title: `Rename ${meta.name}`, run: () => renameCategory(meta, meta.name) },
    { label: "ph:palette Colour…", title: `Choose the colour of ${meta.name}`, run: () => pickCategoryColour(meta) },
    { label: "ph:arrows-merge Merge into…", title: `Move every note in ${meta.name} into another category`, run: () => mergeCategoryFromPanel(meta) },
    { label: "ph:arrows-split Split…", title: `Move some of ${meta.name}'s notes into a new category`, run: () => splitCategoryFromPanel(meta) },
    { label: "ph:trash Delete…", title: `Delete ${meta.name}; its notes are kept`, danger: true, group: "danger", run: () => deleteCategoryFromPanel(meta) },
    { label: "ph:sliders-horizontal Manage categories", title: "Open the panel with every category", group: "all", run: () => openManageCategories(meta.name) },
  ];
  //: Inside the panel itself, "Manage categories" opened a second copy over
  //: the first (reported at release).
  return inPanel ? items.filter((item) => item.group !== "all") : items;
}

//: **Dragging a note onto a category** in the sidebar moves it there, with
//: the same undo. What is dragged is the note's category label (its chip in
//: the card's meta line, `text/x-memorymap-note`): the card itself is not
//: draggable, because a draggable card would steal every text selection
//: made in it.
function wireCategoryDropTarget(li, category) {
  li.addEventListener("dragover", (event) => {
    if (!event.dataTransfer?.types?.includes("text/x-memorymap-note")) return;
    event.preventDefault();
    li.classList.add("is-drop-target");
  });
  li.addEventListener("dragleave", () => li.classList.remove("is-drop-target"));
  li.addEventListener("drop", async (event) => {
    li.classList.remove("is-drop-target");
    const id = Number(event.dataTransfer?.getData("text/x-memorymap-note"));
    if (!id) return;
    event.preventDefault();
    await moveNotesToCategory([id], category);
  });
}

//: A property's value as a filter (the owner, 2026-10-10: "is it possible to
//: add and customise the metadata a little more??"): `prop:key=value`, the
//: value quoted when it has a space (query.py's `_TOKEN`), a [[note]] by name.
function propQuery(key, value) {
  const v = String(value).replace(/^\[\[|\]\]$/g, "").replace(/"/g, "");
  return `prop:${key}=${/[\s=<>!]/.test(v) ? `"${v}"` : v}`;
}
