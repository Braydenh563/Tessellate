// person-menu.js: what a name the app found, or words you marked, can become (the owner, 2026-12-24: "select" two names and "make
// contacts for them"): open the contact, make one, or add the words to one you have. In the contacts
// bundle, after contact-join.js, whose searchable list it picks from.
//
// `personMenu(words, opener, {entity, first})` opens the menu under `opener` (an element or its box); `first` is the
// opener's own rows. `personMenu.add(words, kind)` goes straight to the list, for a menu that has its own Make a contact.

(() => {
  const LINK = /^(?:https?:\/\/|www\.)\S+$/i;
  const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  const PHONE = /^\+?[\d\s().-]{6,24}$/;
  const WORD = { email: "email", phone: "phone number", link: "link" };

  /** What marked words are: an email, a phone number, a link, a name, or "" for more than a name can be. */
  function kindOf(words) {
    if (EMAIL.test(words)) return "email";
    if (LINK.test(words)) return "link";
    if (PHONE.test(words) && words.replace(/\D/g, "").length >= 6) return "phone";
    return words && words.length <= 90 && !/\n/.test(words) && words.split(/\s+/).length <= 5 && /\p{L}/u.test(words) ? "name" : "";
  }

  //: "Gene's" and "Rowan," are marked with their endings.
  const tidy = (words) => String(words || "").trim().replace(/^[“”"'‘@[]+|[“”"’')\],.;:!?]+$/g, "").replace(/['’]s$/i, "").replace(/\s+/g, " ");

  const changed = () => {
    window.mentionStale?.();
    if ($("contacts-list")) renderContacts();
  };

  /** Put `words` on a contact picked from the list: another name for them, or one more way to reach them. */
  async function addToContact(words, kind) {
    const named = kind === "name";
    const contact = await joinContact.pick({
      title: named ? `Who is “${words}”?` : "Whose is it?",
      about: named ? "It becomes one of their other names, so notes that say it count as theirs." : `${words} goes with their details.`,
      but: null,
      like: named ? words : "",
      none: "Make one first, then add to it.",
    });
    if (!contact) return;
    const at = `/contacts/${contact.id}`;
    const send = (method, path, body) => apiJson(at + path, { method, body: JSON.stringify(body) });
    let put;
    let back;
    if (named) {
      put = () => send("POST", "/names", { name: words, anyway: true });
      back = () => send("POST", "/names/remove", { name: words });
    } else {
      const { details } = await apiJson(at, { silent: true });
      if (details.some((d) => d.value === words)) return toast(`${contact.name} has that ${WORD[kind]} already.`);
      put = () => send("PATCH", "", { details: [...details, { kind, label: "", value: words }] });
      back = () => send("PATCH", "", { details });
    }
    try {
      await put();
    } catch (error) {
      return toast(error.message, true);
    }
    changed();
    const said = named ? `“${words}” is another name for ${contact.name}.` : `Added to ${contact.name}.`;
    offerUndo(`Added “${words}” to ${contact.name}`, said, async () => (await back(), changed()), async () => (await put(), changed()));
  }

  /** The rows for `words`; none when they are nothing a contact holds. */
  async function personItems(words, { entity = null } = {}) {
    const text = tidy(words);
    const kind = kindOf(text);
    if (!kind) return [];
    const seed = kind === "name" ? { name: text, ...(entity ? { entity_id: entity } : {}) } : { name: "", details: [{ kind, label: "", value: text }] };
    const known = kind === "name" ? (await joinContact.namedLike(text, null))?.contacts || [] : [];
    const make = { label: "ph:user-plus Make a contact…", title: kind === "name" ? `A contact called ${text}` : `A contact with this ${WORD[kind]}`, run: () => openContactEditor(seed) };
    const add = { label: "ph:address-book Add to a contact…", title: kind === "name" ? `${text} is another name for somebody you have` : `One more ${WORD[kind]} for somebody you have`, run: () => addToContact(text, kind) };
    if (!known.length) return [make, add];
    return known.slice(0, 5).map((c) => ({ label: `ph:address-book Open ${c.name}`, title: c.first_detail?.value || "Their details and log", run: () => openContact(c.id) }));
  }

  async function personMenu(words, opener, { entity = null, first = [] } = {}) {
    const box = opener.getBoundingClientRect ? opener.getBoundingClientRect() : opener;
    const items = [...first, ...(await personItems(words, { entity }))];
    if (!items.length) return toast("That is too long for a contact’s name.");
    openMenuAtPoint(items, `What to do with ${tidy(words)}`, box.left, box.bottom, opener.focus ? opener : null, "start");
  }

  personMenu.add = addToContact;
  Object.assign(window, { personMenu });
})();
