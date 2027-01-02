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
      const held = shelves.contains(document.activeElement) ? document.activeElement.dataset.costume : "";
      shelves.replaceChildren();
      for (const [name, first, last] of SHELVES) {
        const shelf = el("div", "look-costumes");
        shelf.setAttribute("role", "group");
        shelf.setAttribute("aria-label", name);
        for (const value of all.slice(all.indexOf(first), all.indexOf(last) + 1)) {
          const tile = el("button", "look-costume-tile");
          tile.type = "button";
          tile.dataset.costume = value;
          tile.append(figure(seed(), 56, AvatarKit.nameMarkPutOn(under, { costume: value })), el("span", "", AvatarKit.nmTitle(value)));
          tile.addEventListener("click", () => {
            const style = read();
            write(AvatarKit.nameMarkPutOn(style, { costume: style.costume === value ? "none" : value }));
          });
          shelf.append(tile);
        }
        shelves.append(el("h4", "profile-look-group", name), shelf);
      }
      //: The one just pressed changed what is under the costumes, so it is a new tile: the keyboard stays on it.
      if (held) shelves.querySelector(`[data-costume="${held}"]`)?.focus({ preventScroll: true });
    }
    for (const tile of shelves.querySelectorAll(".look-costume-tile")) tile.setAttribute("aria-pressed", String(tile.dataset.costume === costume));
  }

  //: What the words became, or that they became nothing: said under the box, and to a screen reader.
  function describe(input, note, { read, write, seed, size }) {
    const fresh = AvatarKit.nameMarkIsNew(input.value, AvatarKit.nameMarkFromWords(input.value).style);
    const under = fresh ? {} : read();
    const { style, said, whole, missed = [], single = [], size: stands = "" } = AvatarKit.nameMarkFromWords(input.value, under);
    const unmet = (missed.length ? ` Not a part yet: ${missed.join(", ")}.` : "") + (single.length ? ` One size only: ${single.join(", ")}.` : "") + (stands && !size ? " Your own figure has one size." : "");
    //: A colour with no thing named ("make him blue"): a creature's own, or a person's clothes.
    if (whole) style[AvatarKit.nameMarkTryOn({ ...under, ...style }, () => nameMood(seed() || "You")).animal ? "coat" : "outfittone"] = whole;
    //: Your own figure has no size to set, so a size said of it changes nothing, and the note says so.
    const sized = size ? stands : "";
    const has = { ...AvatarKit.NM_COSTUMES[under.costume], ...under };
    if (!sized && (unmet || !Object.keys(style).length) && Object.keys(style).every((part) => style[part] === has[part])) {
      note.textContent = unmet ? `Nothing changed.${unmet}` : input.value.trim() ? "None of those words is a part yet. Try a costume, an animal, or clothes and colours." : "Type what it should look like first.";
      input.focus();
      return;
    }
    const gone = fresh && Object.keys(read()).some((part) => !(part in style));
    const drawn = AvatarKit.nameMarkPutOn(under, style);
    write(drawn, sized);
    const told = said.filter((one) => size || one !== stands);
    //: "Something pink" was handed a thing to hold, or coloured the one held: which, by name.
    const held = drawn.handtone && style.handtone === drawn.handtone && !style.hand && drawn.hand;
    if (held && held !== "none") told.push(`${AvatarKit.nmWord(drawn.handtone)} ${AvatarKit.nmWord(held)}`);
    //: "A girl" picks only a look, which is not said among others: alone, it is.
    if (!told.length) told.push(...[[style.look, style.kind].filter((one) => one && one !== "none").map((one) => AvatarKit.nmWord(one)).join(" ")].filter(Boolean));
    note.textContent = told.length ? `Drawn: ${told.join(", ")}.` : "Drawn.";
    note.textContent += unmet;
    if (gone) note.textContent += " Undo brings back the one before.";
  }

  //: **Undo**, a step at a time, for everything the studio and its Shuffle change (each is saved at once). A step holds only the parts it
  //: changed, as they were, so a part picked by hand since is left alone.
  function withUndo({ read, write, size, ...one }, button, note) {
    const steps = [];
    const show = () => button.classList.toggle("hidden", !steps.length);
    const keep = (style, stands) => {
      const before = read();
      const changed = [...new Set([...Object.keys(before), ...Object.keys(style)])].filter((part) => (before[part] || "") !== (style[part] || ""));
      const stood = stands ? size.read() : null;
      if (changed.length || stands) steps.push({ parts: Object.fromEntries(changed.map((part) => [part, before[part]])), stood });
      show();
      note.textContent = "";
      write(style);
      if (stands) size.write(stands);
    };
    const undo = () => {
      const { parts, stood } = steps.pop();
      const style = { ...read(), ...parts };
      for (const part of Object.keys(style)) if (!style[part]) delete style[part];
      show();
      write(style);
      if (stood) size.write(stood);
    };
    show();
    return { ...one, size, read, write: keep, undo };
  }

  //: The parts that change nothing on this figure: a fox has a coat, not skin and hair, and a person has no coat. Their pickers
  //: step out; a pick kept there is drawn again with a figure that wears it (L-general-8500).
  function idleParts(seed, style) {
    const { animal, mutant } = AvatarKit.nameMarkTryOn(style, () => nameMood(seed || "You"));
    const creature = animal && AvatarKit.NAME_MARK_CREATURES[animal];
    if (creature && !creature.human) return ["skin", "hair", "hairtone", "ears"];
    if (mutant) return [];
    return creature?.hairFixed ? ["coat", "hair", "hairtone"] : ["coat"];
  }

  //: **The figure stays in sight while its parts are picked**: a small one stands at the top of an open fold, with Undo beside it.
  function followOn(before, { seed, read }, undo) {
    const bar = el("div", "look-follow");
    const stand = el("div", "look-follow-figure");
    const again = Object.assign(el("button", "ghost small", "Undo"), { type: "button" });
    again.addEventListener("click", () => undo.click());
    bar.append(stand, again);
    before.before(bar);
    const fold = bar.closest("details");
    const paint = () => {
      again.classList.toggle("hidden", undo.classList.contains("hidden"));
      const key = JSON.stringify([seed(), read()]);
      if (!fold.open || stand.dataset.drawn === key) return;
      stand.dataset.drawn = key;
      stand.replaceChildren(figure(seed(), 56, read()));
    };
    fold.addEventListener("toggle", paint);
    return paint;
  }

  const synced = [];
  //: Returns the style's own `write`, with Undo, for the Shuffle and Start over beside it.
  function nameMarkStudio(host, plain) {
    if (!host || host.childElementCount) return plain;
    const back = Object.assign(el("button", "ghost", "Undo"), { type: "button" });
    const note = el("p", "muted look-note");
    note.setAttribute("role", "status");
    const one = withUndo(plain, back, note);
    const stage = el("div", "look-stage");
    const form = el("form", "look-describe");
    const id = `${host.id}-words`;
    const label = Object.assign(el("label", "stacked-label", one.who === "you" ? "Describe yourself" : "Describe it"), { htmlFor: id });
    const row = el("div", "row field-row");
    const input = Object.assign(el("input", ""), { id, type: "text", maxLength: 400, placeholder: "A fox samurai with a lantern", autocomplete: "off" });
    const go = Object.assign(el("button", "ghost", "Draw"), { type: "submit" });
    row.append(input, go, back);
    form.append(label, row, note);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      describe(input, note, one);
    });
    back.addEventListener("click", () => {
      one.undo();
      note.textContent = "Undone.";
      if (back.classList.contains("hidden")) input.focus();
    });
    const fold = el("details", "settings-fold look-costume-fold");
    const shelves = el("div", "look-shelves");
    fold.append(el("summary", "", "Costumes"), shelves);
    fold.addEventListener("toggle", () => fold.open && paintShelves(shelves, one));
    const top = el("div", "look-top");
    top.append(stage, form);
    host.append(top, fold);
    const follow = [shelves, one.parts].map((below) => followOn(below, one, back));
    synced.push(() => {
      if (!host.isConnected) return;
      follow.forEach((paint) => paint());
      const key = JSON.stringify([one.seed(), one.read()]);
      if (stage.dataset.drawn === key) return;
      stage.dataset.drawn = key;
      stage.replaceChildren(figure(one.seed(), 112, one.read()));
      const idle = idleParts(one.seed(), one.read());
      for (const part of one.parts.querySelectorAll("[data-look-part]")) part.classList.toggle("hidden", idle.includes(part.dataset.lookPart));
      if (fold.open) paintShelves(shelves, one);
    });
    return one;
  }
  nameMarkStudio.sync = () => synced.forEach((run) => run());
  Object.assign(AvatarKit, { nameMarkIdleParts: idleParts, nameMarkStudio });
})();
