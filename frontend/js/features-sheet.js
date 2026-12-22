// features-sheet.js: draws "Tools and features" (the parts down the side, the rows
// of the one chosen). Lazy: `openFeatures` (dashboard.js) loads it with the rows
// themselves (app-features.js). Only `renderFeatures` is called from outside.
(() => {
  //: **The first rows, then the rest as the list is scrolled to its end** (audit
  //: 1031 Z11): drawing every row (212, 647 nodes) cost 76 ms of layout at 4x CPU
  //: on each open and each keystroke; forty rows cost a fifth of that. The count
  //: in the heading and the search still read the whole catalogue.
  const FEATURES_FIRST_ROWS = 40;

  function featureRow(item) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "feature-row";
    const name = document.createElement("span");
    name.className = "feature-name";
    setLabel(name, item.name);
    const desc = document.createElement("span");
    desc.className = "feature-desc muted";
    setLabel(desc, item.desc);
    row.append(name, desc);
    row.addEventListener("click", () => {
      closeFeatures();
      item.run();
    });
    return row;
  }

  function featuresPaint(list, steps) {
    list.moreObserver?.disconnect();
    let at = 0;
    const sentinel = document.createElement("div");
    sentinel.setAttribute("aria-hidden", "true");
    list.appendChild(sentinel);
    const observer = new IntersectionObserver((seen) => seen.some((e) => e.isIntersecting) && draw(FEATURES_FIRST_ROWS), { root: list, rootMargin: "400px 0px" });
    list.moreObserver = observer;
    const draw = (count) => {
      const part = document.createDocumentFragment();
      for (let rows = 0; at < steps.length && rows < count; at++) {
        const { heading, item } = steps[at];
        if (item) rows += 1;
        if (item) part.appendChild(featureRow(item));
        else {
          const h3 = document.createElement("h3");
          h3.className = "features-group";
          h3.textContent = heading;
          part.appendChild(h3);
        }
      }
      list.insertBefore(part, sentinel);
      if (at >= steps.length) {
        observer.disconnect();
        sentinel.remove();
      } else {
        //: Observed again, so a list still short of the sentinel asks for more.
        observer.unobserve(sentinel);
        observer.observe(sentinel);
      }
    };
    draw(FEATURES_FIRST_ROWS);
  }

  //: The two columns, made as the sheet first draws: the boot page carries only their box.
  function featuresColumns() {
    if ($("features-list")) return;
    const nav = document.createElement("nav");
    nav.id = "features-nav";
    nav.className = "modal-nav features-nav edge-fade scroll-row";
    nav.setAttribute("aria-label", "Parts of the app");
    const list = document.createElement("div");
    list.id = "features-list";
    list.className = "features-list";
    $("features-body").replaceChildren(nav, list);
  }

  //: The parts down the side, each with how many of its rows the search holds;
  //: pressing one shows that part alone. A part with nothing in it is left out.
  function featuresNav(parts, only) {
    const nav = $("features-nav");
    const held = nav.contains(document.activeElement);
    const total = parts.reduce((sum, part) => sum + part.items.length, 0);
    const buttons = [{ group: "", items: { length: total } }, ...parts].map(({ group, items }) => {
      const button = document.createElement("button");
      button.type = "button";
      button.classList.toggle("active", group === only);
      button.setAttribute("aria-pressed", String(group === only));
      const count = document.createElement("span");
      count.className = "features-nav-count";
      count.textContent = items.length;
      button.append(group || "Everything", count);
      button.addEventListener("click", () => renderFeatures($("features-search").value, group));
      return button;
    });
    nav.replaceChildren(...buttons);
    window.edgeFadeWire?.(nav);
    const active = nav.querySelector(".active");
    if (held) active?.focus({ preventScroll: true });
    if (only) active?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }

  //: `only`: the part shown, by name; typing searches every part again.
  function renderFeatures(query, only = "") {
    featuresColumns();
    const list = $("features-list");
    list.replaceChildren();
    const q = (query || "").trim().toLowerCase();
    const groups = featureCatalog();
    groups.push(featureCommandRows(groups));
    // The AI's own tools, straight from the backend registry.
    if (featureAiTools && featureAiTools.length) {
      groups.push({
        group: "What Atlas can do for you",
        items: featureAiTools.map((tool) => ({
          name: tool.name.replace(/_/g, " "),
          desc: tool.description + (tool.destructive ? " (asks you to confirm first)" : ""),
          //: The tool's own row in Settings, ringed, not the top of the pane.
          reveal: "ai-tool",
          arg: tool.name,
        })).map(catalogueRun),
      });
    }

    let shown = 0;
    const steps = [];
    const parts = [];
    for (const group of groups) {
      const matches = group.items.filter(
        (item) =>
          !q ||
          item.name.toLowerCase().includes(q) ||
          item.desc.toLowerCase().includes(q) ||
          (item.also || "").toLowerCase().includes(q) ||
          group.group.toLowerCase().includes(q)
      );
      if (!matches.length) continue;
      parts.push({ group: group.group, items: matches });
      if (only && only !== group.group) continue;
      shown += matches.length;
      steps.push({ heading: group.group });
      for (const item of matches) steps.push({ item });
    }
    featuresNav(parts, only);
    featuresPaint(list, steps);
    list.scrollTop = 0;

    $("features-count").textContent = q
      ? `${shown} match${shown === 1 ? "" : "es"}`
      : `${shown} things Tessellate can do`;
    if (!shown) {
      const none = document.createElement("p");
      none.className = "muted empty-line";
      none.textContent = "Nothing matches that: try another word.";
      list.appendChild(none);
    }
  }

  window.renderFeatures = renderFeatures;
})();
