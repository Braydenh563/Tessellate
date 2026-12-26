// other-names.js: "Also called" on a contact's sheet and a person's page
// (w-nicknames-1222; the owner: "do contacts and people recognise nicknames?
// can they be set?").
//
// Lazy, beside entity-page.js and contacts.js (lazy-entries.js, `LAZY_MODULES`).
// `alsoCalled(page, base)` is what both sections hold: a chip for each other
// name with its remove, the names their notes give them, one press each, and
// one field to add. `base` is `/contacts/{id}` or `/entities/{id}`; the server
// keeps one list for the two (`repo/other_names.py`) and matches the notes
// already written behind the answer. Only this section is redrawn, so the
// field keeps the focus for the next name.

(() => {
  function otherNameChip(page, name, remove) {
    const item = chip(`${name} ph:x`, "tag", remove);
    item.title = `Remove ${name}`;
    item.setAttribute("aria-label", `Remove the name ${name}`);
    return item;
  }

  function otherNameOffer(page, offer, take) {
    const row = document.createElement("div");
    row.className = "row other-name-offer";
    const said = document.createElement("span");
    said.className = "muted other-name-said";
    said.textContent = `From your note: “${offer.said}”`;
    row.append(smallButton(`ph:plus Also called ${offer.name}`, `Keep ${offer.name} as another name of ${page.name}`, take), said);
    return row;
  }

  /** What an "Also called" section holds, drawn again in place after each change. */
  function alsoCalled(page, base) {
    const box = document.createElement("div");
    box.className = "other-names";
    let names = page.also_called || [];
    let offers = page.offered_names || [];

    const send = (path, body) => apiJson(path, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) });
    const show = (done) => {
      names = page.also_called = done.also_called;
      const have = new Set(names.map((name) => name.toLowerCase()));
      offers = offers.filter((offer) => !have.has(offer.name.toLowerCase()));
      if (box.isConnected) draw();
      if (document.getElementById("contacts-list")?.offsetParent) renderContacts();
    };

    //: A name in the open has the server's own Undo, mentions with it; a private contact's keeps no record, so it is put back by the opposite call.
    const withUndo = (said, name, added, done) => {
      const flip = async (give) => show(await (done.undo_id
        ? send(`/entities/names/${done.undo_id}/undo`)
        : send(`${base}/names${give ? "" : "/remove"}`, give ? { name, anyway: true } : { name })));
      const action = pushUndo(said, () => flip(!added), () => flip(added));
      toastAction(`${said}.`, "Undo", async () => {
        settleUndoFromToast(action);
        await flip(!added).catch((error) => toast(error.message, true));
      });
    };

    const add = async (name, anyway = false) => {
      try {
        const done = await send(`${base}/names`, { name, anyway });
        const changed = done.also_called.length !== names.length;
        show(done);
        if (changed) withUndo(`${page.name} is also called ${done.also_called.at(-1)}`, done.also_called.at(-1), true, done);
        return true;
      } catch (error) {
        const asked = error.detail;
        if (!asked?.taken_by) return void toast(error.message, true);
        //: Somebody has the name already: say who, and ask.
        const yes = await confirmDialog(asked.message, { confirmLabel: asked.same ? "Same person" : "Use it too", danger: false });
        return yes ? add(name, true) : false;
      }
    };

    const remove = async (name) => {
      const at = names.indexOf(name);
      const done = await send(`${base}/names/remove`, { name }).catch((error) => void toast(error.message, true));
      if (!done) return;
      show(done);
      (box.querySelectorAll(".chip")[Math.min(at, names.length - 1)] || box.querySelector("button"))?.focus();
      withUndo(`${page.name} is no longer called ${name}`, name, false, done);
    };

    //: A quiet button opens the one field in place (a sheet that opened on a field would bring a phone's keyboard up); Escape or leaving it empty puts the button back.
    function addForm(open) {
      const form = document.createElement("form");
      form.className = "row kept-add other-name-add hidden";
      const input = document.createElement("input");
      input.type = "text";
      input.maxLength = 80;
      input.autocomplete = "off";
      input.placeholder = "A nickname or another name";
      input.setAttribute("aria-label", `Another name for ${page.name}`);
      const ok = smallButton("Add", `Notes that say it count for ${page.name}`, () => {});
      ok.type = "submit";
      form.append(input, ok);
      //: On the window: the sheet's own Escape is on the document and would close the whole sheet.
      const onKey = (event) => {
        if (event.key !== "Escape" || !form.contains(document.activeElement)) return;
        event.preventDefault();
        event.stopPropagation();
        input.value = "";
        shut();
        open.focus();
      };
      const shut = () => {
        window.removeEventListener("keydown", onKey, true);
        form.classList.add("hidden");
        open.classList.remove("hidden");
      };
      form.show = () => {
        window.addEventListener("keydown", onKey, true);
        form.classList.remove("hidden");
        open.classList.add("hidden");
        input.focus();
      };
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const name = input.value.trim();
        if (!name) return input.focus();
        ok.disabled = true;
        const kept = await add(name);
        ok.disabled = false;
        if (kept) box.querySelector("form").show();
        else input.focus();
      });
      form.addEventListener("focusout", (event) => {
        if (!input.value.trim() && !form.contains(event.relatedTarget)) shut();
      });
      return form;
    }

    function draw() {
      const chips = document.createElement("div");
      chips.className = "row other-name-chips";
      const open = smallButton("ph:plus Add a name", "A nickname, or any other name", () => form.show());
      const form = addForm(open);
      chips.append(...names.map((name) => otherNameChip(page, name, () => remove(name))), open);
      box.replaceChildren(chips, form, ...offers.map((offer) => otherNameOffer(page, offer, async () => (await add(offer.name, true)) && [...box.querySelectorAll(".chip")].pop()?.focus())));
    }

    draw();
    return box;
  }

  //: The file's whole surface: what other files call.
  Object.assign(window, { alsoCalled });
})();
