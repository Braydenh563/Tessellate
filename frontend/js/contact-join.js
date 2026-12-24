// contact-join.js: one person, one contact (L-general-4747).
//
// Lazy, in the `contacts` bundle before contacts.js, its only caller.
// `joinContact.sameName(...)` is the form's line that says a name is here already,
// with a way to open it; `joinContact(page)` brings another contact into the
// one that is open. The server joins and parts them (`repo/contact_join.py`):
// what a join gives back (`joined`) is all its Undo needs.

(() => {
  //: The contacts that go by `name`, but for `but`. A POST, so the name stays out of the address.
  function namedLike(name, but) {
    return apiJson("/contacts/named", { method: "POST", body: JSON.stringify({ name, but }), silent: true }).catch(() => null);
  }

  /** The line under the form's name. `opened(id)` leaves the form for that contact, `changed(found)` hears who was
      found; `mayKeep()` is false the first time a save meets a name nobody has been told about. */
  function contactSameName(name, seed, opened, changed) {
    const line = document.createElement("div");
    line.className = "notice contact-same hidden";
    line.setAttribute("role", "status");
    const own = seed.id ? seed.name.trim().toLowerCase() : "";
    let found = [];
    let turn = 0;
    let wait = 0;
    const show = (rows) => {
      found = rows;
      line.classList.toggle("hidden", !rows.length);
      line.replaceChildren();
      if (rows.length) {
        const typed = name.value.trim();
        const also = rows[0].name.toLowerCase() !== typed.toLowerCase();
        const words = document.createElement("span");
        words.textContent = rows.length > 1 ? `${nounCount(rows.length, "contact")} called ${typed} are already here.` : `${rows[0].name}${also ? `, also called ${typed},` : ""} is already here.`;
        line.append(words, smallButton("Open", `Open ${rows[0].name}`, () => opened(rows[0].id)));
      }
      changed(rows);
    };
    const check = async () => {
      const mine = (turn += 1);
      const typed = name.value.trim();
      const asked = typed && typed.toLowerCase() !== own;
      const body = asked ? await namedLike(typed, seed.id || null) : null;
      if (mine === turn) show(body?.contacts || []);
    };
    name.addEventListener("input", () => {
      clearTimeout(wait);
      wait = setTimeout(check, 250);
    });
    if (!seed.id && seed.name) check();
    return {
      line,
      async mayKeep() {
        clearTimeout(wait);
        const told = found.map((c) => c.id).join();
        await check();
        return !found.length || told === found.map((c) => c.id).join();
      },
    };
  }

  function joinRow(c) {
    const facts = [c.also_called?.length ? `Also called ${c.also_called.join(", ")}` : "", c.first_detail?.value, c.description, c.interactions ? nounCount(c.interactions, "interaction") : ""];
    return { icon: "ph:user", label: c.name, about: facts.filter(Boolean).slice(0, 2).join(" · "), value: c };
  }

  /** One of your contacts, from a list with a search box (arrows move, Enter takes), or null. `like` puts the
      contacts that go by that name first; `but` is left out; `none` is said when there are none to pick. */
  function pickContact({ title, about, like = "", but = null, none }) {
    return new Promise((resolve) => {
      const shell = pickerDialog({
        title,
        about,
        placeholder: "Search your contacts…",
        searchLabel: "Search your contacts",
      });
      const box = pickerListbox(shell, "Your contacts");
      let turn = 0;
      const paint = async () => {
        const term = shell.search.value.trim();
        const mine = (turn += 1);
        const [same, body] = await Promise.all([
          term || !like ? null : namedLike(like, but),
          apiJson(`/contacts?limit=40${term ? `&q=${encodeURIComponent(term)}` : ""}`, { silent: true }).catch(() => null),
        ]);
        if (mine !== turn) return;
        const first = same?.contacts || [];
        const held = new Set([but, ...first.map((c) => c.id)]);
        const rows = [...first, ...(body?.contacts || []).filter((c) => !held.has(c.id))].filter((c) => !c.is_private);
        box.fill(rows.map(joinRow), term, pickerEmpty(but ? "other contacts" : "contacts", term, "ph:address-book", none));
      };
      shell.search.addEventListener("input", paint);
      box.loading("Loading your contacts…");
      paint();
      shell.open(resolve);
    });
  }

  async function joinContact(page) {
    const other = await pickContact({
      title: "Join with another contact",
      about: `Its details and log come to “${page.name}”, and its name becomes an other name.`,
      like: page.name,
      but: page.id,
      none: "A second contact shows up here. A private one can’t be joined.",
    });
    if (!other) return;
    let joined = null;
    const say = () => {
      window.mentionStale?.();
      renderContacts();
    };
    const join = async () => {
      joined = (await apiJson(`/contacts/${page.id}/join`, { method: "POST", body: JSON.stringify({ other_id: other.id }) })).joined;
      say();
    };
    const part = async () => {
      await apiJson(`/contacts/${page.id}/part`, { method: "POST", body: JSON.stringify(joined) });
      say();
    };
    try {
      await join();
    } catch (error) {
      return toast(error.message, true);
    }
    openContact(page.id);
    const words = other.name === page.name ? `Two contacts called “${page.name}” are one now.` : `“${other.name}” joined “${page.name}”.`;
    offerUndo(`Joined “${other.name}” with “${page.name}”`, words, async () => {
      await part();
      if (document.querySelector(".contact-card")) openContact(page.id);
    }, join);
  }

  joinContact.sameName = contactSameName;
  joinContact.pick = pickContact;
  joinContact.namedLike = namedLike;
  Object.assign(window, { joinContact });
})();
