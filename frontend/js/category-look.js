// How a category looks: its colour and its icon, chosen in one sheet (owner,
// 2026-12-22: "can categories have not just colours but icons I can set as
// well"). Lazy, in the `categories` bundle (LAZY_MODULES in lazy-entries.js). The same
// sheet with a name on top makes a new category, so what it will look like is
// seen while its name is typed. What a category wears is drawn by the one
// painter, `paintCategoryDot` (notes-list-view.js).

(() => {
  //: A draft's `icon`: null is automatic, `DOT` the colour dot, anything else the person's own.
  const DOT = "dot";
  const ICON_SAYS = { auto: "Automatic, from its name and notes.", dot: "The colour dot.", none: "Nothing fits yet, so it wears its colour dot." };

  const pickedIcon = (meta) => (meta.icon_by === "you" ? meta.icon || DOT : null);
  const lookOf = (meta) => ({ colour: meta.colour || null, icon: pickedIcon(meta) });

  //: Writes each category's look, where it differs, then repaints every mark on screen.
  async function wearLooks(looks) {
    for (const [name, look] of looks) {
      const meta = categoryMeta.get(name);
      if (!meta) continue;
      for (const part of ["colour", "icon"]) {
        if (look[part] === undefined || look[part] === lookOf(meta)[part]) continue;
        await apiJson(`/categories/${meta.id}/${part}`, { method: "PUT", body: JSON.stringify({ [part]: look[part] }) });
      }
    }
    await openManageCategories.refreshAfterCategoryChange({ notes: false });
  }

  async function saveLooks(metas, look) {
    const before = new Map(metas.map((meta) => [meta.name, lookOf(categoryMeta.get(meta.name) || meta)]));
    const after = new Map(metas.map((meta) => [meta.name, look]));
    if ([...before.values()].every((was) => Object.keys(look).every((part) => look[part] === was[part]))) return;
    await wearLooks(after);
    const message = metas.length === 1 ? `${metas[0].name} has a new look.` : `${metas.length} categories have a new colour.`;
    offerUndo(message, message, () => wearLooks(before), () => wearLooks(after));
  }

  //: Makes the category, dressed; its Undo takes it away again while it is empty.
  async function createDressed(name, look) {
    const make = async () => {
      const row = await apiJson("/categories", { method: "POST", body: JSON.stringify({ name }) });
      foldSide.made.add(row.name); // shown while empty, so there is a row to drag a note on to
      await loadCategories();
      return row;
    };
    const made = await make();
    const dressed = new Map([[made.name, look]]);
    if (made.created) {
      await wearLooks(dressed);
      pushUndo(`Made the category “${made.name}”`, async () => {
        await dropEmptyCategory(made.name);
        await openManageCategories.refreshAfterCategoryChange();
      }, async () => {
        await make();
        await wearLooks(dressed);
      });
    }
    toast(made.created ? `Made “${made.name}”.` : `“${made.name}” already exists.`);
    await openManageCategories.refreshAfterCategoryChange();
    return made.name;
  }

  //: The icon half: what it wears now in words, and the four ways to change it.
  function iconPart({ draft, options, show }) {
    const says = document.createElement("p");
    says.className = "muted look-says";
    says.setAttribute("role", "status");
    const set = (icon) => {
      draft.icon = icon;
      show();
    };
    const another = smallButton("ph:arrows-clockwise Pick another", "The next icon that fits", () => {
      const now = draft.icon || options.automatic;
      const at = options.fits.indexOf(now) + 1;
      const next = [...options.fits.slice(at), ...options.fits.slice(0, at)].find((icon) => icon !== now);
      if (next) set(next);
      else says.textContent = "No other icon fits. Choose one instead.";
    });
    const choose = smallButton("ph:smiley Choose…", "Any icon or emoji", () =>
      pickIconOrEmoji({ title: "Category icon", modes: ["icon", "emoji"], onPick: ({ kind, value }) => set(kind === "icon" ? `ph-${value}` : value) }));
    const dot = smallButton("Use the colour dot", "No icon, only the colour", () => set(DOT));
    const auto = smallButton("Automatic icon", "Let the app choose from its name and notes", () => set(null));
    const row = document.createElement("div");
    row.className = "row look-icons";
    row.append(another, choose, dot, auto);
    const paint = () => {
      dot.setAttribute("aria-pressed", String(draft.icon === DOT));
      auto.setAttribute("aria-pressed", String(draft.icon === null));
      says.textContent = draft.icon === DOT ? ICON_SAYS.dot : draft.icon ? "Your own choice." : options.automatic ? ICON_SAYS.auto : ICON_SAYS.none;
    };
    return { nodes: [lookHead("Icon"), says, row], paint };
  }

  function lookHead(words) {
    return Object.assign(document.createElement("h3"), { className: "look-head", textContent: words });
  }

  //: The name of a category being made; each pause in typing asks what icon it would get.
  function nameField(onName) {
    const input = Object.assign(document.createElement("input"), { type: "text", placeholder: "Category name" });
    input.setAttribute("aria-label", "Category name");
    let waiting = 0;
    input.addEventListener("input", () => {
      clearTimeout(waiting);
      waiting = setTimeout(() => onName(input.value.trim()), 250);
    });
    return input;
  }

  //: **Colour and icon in one place.** `metas` is one category, several (their colour only), or nobody: then the
  //: sheet makes a new one. Every choice shows on the preview line first and is kept by Save, with one Undo;
  //: Escape and Cancel leave it as it was. Resolves to the name of a category made here, else "".
  //: `named`: what the person had typed to look for it.
  function openCategoryLook(metas = [], named = "") {
    const making = !metas.length;
    const one = metas.length === 1 ? categoryMeta.get(metas[0].name) || metas[0] : null;
    const draft = making ? { colour: null, icon: null } : one ? lookOf(one) : { colour: undefined };
    const options = { automatic: one?.icon_by === "auto" ? one.icon : null, fits: [] };
    let answer = "";
    return new Promise((resolve) => {
      openSheet({
        label: making ? "New category" : one ? `Colour and icon for ${one.name}` : `Colour for ${nounCount(metas.length, "category", "categories")}`,
        name: "category-look",
        onClose: () => resolve(answer),
        build: (card, close) => {
          card.classList.add("swatch-card");
          let name = one?.name || "";
          const preview = document.createElement("p");
          preview.className = "swatch-preview";
          const show = () => {
            preview.textContent = making ? name || "New category" : metas.map((meta) => meta.name).join(", ");
            const icon = one || making ? (draft.icon === null ? options.automatic : draft.icon === DOT ? "" : draft.icon) : "";
            paintCategoryDot(preview, name, { icon, colour: draft.colour || categoryAutoDot(name) });
            icons?.paint();
          };
          const ask = async (typed) => {
            name = typed;
            const asked = new URLSearchParams({ name: typed, ...(one ? { category_id: one.id } : {}) });
            const got = await apiJson(`/categories/icon-options?${asked}`, { silent: true }).catch(() => null);
            if (name !== typed) return;
            Object.assign(options, got || { automatic: null, fits: [] });
            show();
          };
          const input = making ? nameField(ask) : null;
          const icons = one || making ? iconPart({ draft, options, show }) : null;
          const colours = swatchPicker({
            label: "Colour",
            value: draft.colour,
            custom: true,
            judge: { kind: "mark", mode: "both" },
            onChange: (key) => {
              draft.colour = key;
              if (preview.isConnected) show();
            },
            onChoose: () => {},
          });
          const save = async () => {
            const typed = input?.value.trim();
            const problem = making && (typed ? categoryNameProblem(typed) : "Name the new category first.");
            if (problem) {
              toast(problem, "info");
              input.focus();
              return;
            }
            try {
              if (making) answer = await createDressed(typed, draft);
              else await saveLooks(metas, draft);
              close();
            } catch (error) {
              toast(error.message, true);
            }
          };
          const actions = document.createElement("div");
          actions.className = "row confirm-actions";
          actions.append(smallButton("Cancel", "Leave it as it was", close), smallButton(making ? "Create" : "Save", making ? "Make this category" : "Keep this look", save, false));
          input?.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), save()));
          card.append(...(input ? [input] : []), preview, lookHead("Colour"), colours, ...(icons?.nodes || []), actions);
          show();
          if (input) input.value = named;
          if (one || named) ask(one?.name || named);
          afterFrames(() => (input || colours.querySelector('[tabindex="0"]'))?.focus());
        },
      });
    });
  }

  Object.assign(window, { openCategoryLook });
})();
