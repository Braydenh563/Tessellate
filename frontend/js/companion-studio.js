// companion-studio.js: the top of the avatar builder: the figure as it is, a box to describe it in, and the costumes to try on (L-general-8500)
// Your look (Profile) and your own companion (Appearance) share it; the part pickers below it are companion-settings.js.
(() => {
  const SHELVES = [
    ["Stories and screens", "wizardpupil", "snowqueen"], ["Myths and legends", "zeus", "genielamp"], ["Every day", "astronaut", "rockstar"],
  ];
  const el = (tag, className, text) => Object.assign(document.createElement(tag), { className, textContent: text || "" });

  function figure(seed, size, style) {
    return AvatarKit.nameMarkTryOn(style, () => {
      const svg = AvatarKit.drawCharacter(seed || "You", size, "figure");
      svg.classList.add("nm-figure", "look-figure");
      svg.setAttribute("aria-hidden", "true");
      svg.querySelector("title")?.remove();
      return svg;
    });
  }

  //: One tile per costume, on you: drawn when the fold is first opened, and again only when what is under the costume changed.
  function paintShelves(shelves, { seed, read, write }) {
    const { costume, ...under } = read();
    const key = JSON.stringify([seed(), under]);
    if (shelves.dataset.drawn !== key) {
      shelves.dataset.drawn = key;
      const all = Object.keys(AvatarKit.NM_COSTUMES);
      shelves.replaceChildren();
      for (const [name, first, last] of SHELVES) {
        const shelf = el("div", "look-costumes");
        shelf.setAttribute("role", "group");
        shelf.setAttribute("aria-label", name);
        for (const value of all.slice(all.indexOf(first), all.indexOf(last) + 1)) {
          const tile = el("button", "look-costume-tile");
          tile.type = "button";
          tile.dataset.costume = value;
          tile.append(figure(seed(), 56, { ...under, costume: value }), el("span", "", AvatarKit.nmTitle(value)));
          tile.addEventListener("click", () => {
            const style = read();
            if (style.costume === value) delete style.costume;
            else style.costume = value;
            write(style);
          });
          shelf.append(tile);
        }
        shelves.append(el("h4", "profile-look-group", name), shelf);
      }
    }
    for (const tile of shelves.querySelectorAll(".look-costume-tile")) tile.setAttribute("aria-pressed", String(tile.dataset.costume === costume));
  }

  //: What the words became, or that they became nothing: said under the box, and to a screen reader.
  function describe(input, note, { read, write }) {
    const { style, said } = AvatarKit.nameMarkFromWords(input.value);
    if (!Object.keys(style).length) {
      note.textContent = input.value.trim() ? "None of those words is a part yet. Try a costume, an animal, or clothes and colours." : "";
      return;
    }
    const { skin, look } = read();
    write({ ...(skin && { skin }), ...(look && { look }), ...style });
    note.textContent = said.length ? `Drawn: ${said.join(", ")}.` : "Drawn.";
  }

  const synced = [];
  function nameMarkStudio(host, one) {
    if (!host || host.childElementCount) return;
    const stage = el("div", "look-stage");
    const form = el("form", "look-describe");
    const id = `${host.id}-words`;
    const label = Object.assign(el("label", "stacked-label", one.who === "you" ? "Describe yourself" : "Describe it"), { htmlFor: id });
    const row = el("div", "row field-row");
    const input = Object.assign(el("input", ""), { id, type: "text", maxLength: 160, placeholder: "A fox samurai with a lantern", autocomplete: "off" });
    const go = Object.assign(el("button", "ghost", "Draw"), { type: "submit" });
    const note = el("p", "muted look-note");
    note.setAttribute("role", "status");
    row.append(input, go);
    form.append(label, row, note);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      describe(input, note, one);
    });
    const fold = el("details", "settings-fold look-costume-fold");
    const shelves = el("div", "look-shelves");
    fold.append(el("summary", "", "Costumes"), shelves);
    fold.addEventListener("toggle", () => fold.open && paintShelves(shelves, one));
    const top = el("div", "look-top");
    top.append(stage, form);
    host.append(top, fold);
    synced.push(() => {
      if (!host.isConnected) return;
      const key = JSON.stringify([one.seed(), one.read()]);
      if (stage.dataset.drawn === key) return;
      stage.dataset.drawn = key;
      stage.replaceChildren(figure(one.seed(), 112, one.read()));
      if (fold.open) paintShelves(shelves, one);
    });
  }
  nameMarkStudio.sync = () => synced.forEach((run) => run());
  Object.assign(AvatarKit, { nameMarkStudio });
})();
