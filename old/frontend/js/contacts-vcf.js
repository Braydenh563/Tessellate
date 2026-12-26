// Contacts from a .vcf file (L-general-4687): the preview says who is new and who is already here,
// nothing is written until Import, and one Undo takes the whole import back.
(() => {
  const DETAIL_WORDS = { phone: "phone", email: "email", address: "address", link: "link", details: "contact details", birthday: "birthday", description: "description", fields: "fields" };

  function rowSays(row) {
    const links = row.links ? [row.links === 1 ? "1 link" : `${row.links} links`] : [];
    if (row.status === "new") return [...row.card.details.map((d) => d.value), ...links, "New"].join(" · ");
    if (row.status === "more") return `Adds ${[...row.adds.map((k) => DETAIL_WORDS[k] || k), ...links].join(", ")} to ${row.name}`;
    return row.status === "same" ? `Already here as ${row.name}` : "Twice in this file";
  }

  function formFor(file, skip) {
    const form = new FormData();
    form.append("file", file);
    if (skip !== undefined) form.append("skip", skip);
    return form;
  }

  function redraw() {
    window.mentionStale?.();
    window.renderContacts?.();
  }

  async function keep(file, skip) {
    const send = async () => (await api.upload("/contacts/vcf/import", formFor(file, skip))).json();
    let result = await send();
    redraw();
    const count = result.added.length + result.changed.length + result.linked.length;
    if (!count) return void toast("Nothing to import.", "info");
    const message = `Imported ${result.added.length} new, added to ${result.changed.length}.`;
    offerUndo("Imported contacts", message, async () => {
      //: Links first: taking a made contact away takes its links with it.
      for (const l of result.linked) await apiJson(`/contacts/${l.contact}/relations/${l.relation}`, { method: "DELETE" });
      for (const id of result.added) await apiJson(`/contacts/${id}?unmade=true`, { method: "DELETE" });
      for (const c of result.changed) await apiJson(`/contacts/${c.id}`, { method: "PATCH", body: JSON.stringify(c.before) });
      redraw();
    }, async () => {
      result = await send();
      redraw();
    });
  }

  async function importContactsFile(file) {
    let preview;
    try {
      preview = await (await api.upload("/contacts/vcf/preview", formFor(file))).json();
    } catch (error) {
      toast(error.message, true);
      return;
    }
    const rows = preview.rows;
    const fresh = rows.filter((r) => r.status === "new").length;
    const more = rows.filter((r) => r.status === "more").length;
    const said = [`${fresh} new`, `${more} with more to add`, `${rows.length - fresh - more} already here`];
    if (preview.skipped) said.push(`${preview.skipped} not read`);
    openSheet({
      label: "Import contacts",
      sub: said.join(" · "),
      name: "contacts-vcf",
      build: (card, close) => {
        card.classList.add("inbox-card", "contact-card");
        const body = document.createElement("div");
        body.className = "inbox-body contact-form";
        const boxes = [];
        const go = document.createElement("button");
        go.type = "button";
        go.className = "accent small";
        const ticked = () => boxes.filter((b) => b.checked && !b.disabled).length;
        const count = () => {
          go.textContent = `Import ${ticked()}`;
          go.disabled = !ticked();
        };
        for (const row of rows) {
          const label = document.createElement("label");
          label.className = "setting-check contact-vcf-row";
          const box = document.createElement("input");
          box.type = "checkbox";
          box.disabled = row.status === "same" || row.status === "repeat";
          box.checked = !box.disabled;
          box.addEventListener("change", count);
          boxes.push(box);
          const words = document.createElement("span");
          const name = document.createElement("strong");
          name.textContent = row.card.name;
          const sub = document.createElement("span");
          sub.className = "muted entity-row-sub";
          sub.textContent = rowSays(row);
          words.append(name, " ", sub);
          label.append(box, words);
          body.append(label);
        }
        if (!rows.length) {
          const p = document.createElement("p");
          p.className = "muted empty-line inbox-empty";
          p.textContent = "No one in that file has a name.";
          body.append(p);
        }
        count();
        go.addEventListener("click", async () => {
          go.disabled = true;
          try {
            await keep(file, boxes.map((b, i) => (b.checked ? null : i)).filter((i) => i !== null).join(","));
            close();
          } catch (error) {
            go.disabled = false;
            toast(error.message, true);
          }
        });
        const actions = document.createElement("div");
        actions.className = "row right space-dialog-actions";
        const cancel = document.createElement("button");
        cancel.type = "button";
        cancel.className = "ghost small";
        cancel.textContent = "Cancel";
        cancel.addEventListener("click", close);
        actions.append(cancel, go);
        card.append(body, actions);
      },
    });
  }

  Object.assign(window, { importContactsFile });
})();
