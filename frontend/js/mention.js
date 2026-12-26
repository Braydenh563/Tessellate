// mention.js: an "@" mention on screen: who it means, the "@" menu's rows, making a contact in place, and the
// chips that open one. Its own bundle, fetched with the first "@" typed or shown (lazy-entries.js).
// The stored form is `[[@Ada Lovelace]]` (src/tessellate/entry/people.py says why and holds the same reader;
// tests/people_cases.json runs through both).
(() => {
  // MENTION-READER-BEGIN
  const NAME_MAX = 90;
  const TARGET = /^\s*@\s*(.*?)\s*(?:#(\d{1,12}))?\s*$/;
  //: Code and addresses, a link, a bracket holding an @ (a citation, a link's words), then a bare @.
  const SCAN = new RegExp(
    "^[ \\t]{0,3}(?<fence>`{3,}|~{3,})[\\s\\S]*?(?:^[ \\t]{0,3}\\k<fence>[`~]*[ \\t]*$|(?![\\s\\S]))" +
    "|(?<!`)(?<tick>`+)(?!`)(?:(?!\\n[ \\t]*\\n)[\\s\\S])+?(?<!`)\\k<tick>(?!`)" +
    "|\\\\\\[\\[|<!--(?:(?!<!--)[\\s\\S])*?-->|(?<![a-z0-9+.\\-])[a-z][a-z0-9+.\\-]{0,30}:\\/\\/[^\\s<>()]*" +
    "|\\[\\[(?<inner>[^\\[\\]\\n]{1,120})\\]\\]|\\[[^\\[\\]\\n]*@[^\\[\\]\\n]*\\]" +
    "|(?<![\\p{L}\\p{N}_.@\\/+%\\\\\\-])(?<at>@)(?=[\\p{L}\\p{N}_])",
    "gimu",
  );

  const mentionKey = (name) => String(name || "").replace(/[[\]|#\s]+/g, " ").trim().slice(0, NAME_MAX).trim();
  const fold = (name) => mentionKey(name).toLowerCase();
  //: "@Ada's" ends the name, "@Adalbert" and "@Ada-Marie" do not.
  const endsWord = (text, at) => !/^-?[\p{L}\p{N}_]/u.test(text.slice(at, at + 3));

  /** The people a text can mean, read by name: a contact's name first, then a person's in the notes, any other
      name, and last a contact's first word ("@Sam" for the one Sam in the book). */
  function mentionDirectory(people) {
    const tiers = [new Map(), new Map(), new Map(), new Map()];
    const add = (tier, name, person) => {
      const held = tiers[tier].get(fold(name)) || [];
      if (!held.includes(person)) tiers[tier].set(fold(name), [...held, person]);
    };
    for (const person of people) {
      add(person.contact ? 0 : 1, person.name, person);
      for (const other of person.names.slice(1)) add(2, other, person);
      if (person.contact && mentionKey(person.name).includes(" ")) add(3, mentionKey(person.name).split(" ", 1)[0], person);
    }
    const longest = Math.max(0, ...tiers.flatMap((tier) => [...tier.keys()].map((name) => name.length)));

    const called = (name) => {
      const folded = fold(name);
      const tier = folded ? tiers.findIndex((names) => names.has(folded)) : -1;
      return tier < 0 ? { who: [], tier } : { who: tiers[tier].get(folded), tier };
    };

    /** Who a link's target (`@Sam Lee#12`) means: the number where it bears the name, else the oldest. */
    const resolve = (target) => {
      const found = TARGET.exec(String(target || "").split("|", 1)[0]);
      if (!found) return null;
      const byId = found[2] && people.find((p) => p.contact === Number(found[2]) && p.names.some((n) => fold(n) === fold(found[1])));
      if (byId) return byId;
      const { who, tier } = called(found[1]);
      if (!who.length || (tier === 3 && who.length > 1)) return null;
      const age = (p) => p.contact || 1e15 + (p.entity || 0);
      return who.reduce((oldest, p) => (age(p) < age(oldest) ? p : oldest));
    };

    /** The link that means exactly this person. */
    const written = (person) => {
      const name = mentionKey(person.name);
      return person.contact && called(name).who.length > 1 ? `[[@${name}#${person.contact}|@${name}]]` : `[[@${name}]]`;
    };

    //: The longest known name written after the `@` at `start`; none when two people have it.
    const plain = (text, start) => {
      const line = text.slice(start + 1, start + 2 + longest).split("\n", 1)[0];
      for (let size = Math.min(line.length, longest); size > 0; size -= 1) {
        if (/\s/.test(line[size - 1]) || !endsWord(text, start + 1 + size)) continue;
        const { who, tier } = called(line.slice(0, size));
        //: "@Sam Smith" is not the contact Sam Lee.
        if (tier === 3 && /^ (?!\p{Ll})\p{L}/u.test(line.slice(size, size + 3))) continue;
        if (who.length) return who.length === 1 ? { end: start + 1 + size, person: who[0] } : null;
      }
      return null;
    };

    /** `{start, end, person}` of each mention, in order; never inside code, an address or a citation. */
    const spans = (text) => {
      const found = [];
      if (!people.length || !String(text || "").includes("@")) return found;
      for (const match of text.matchAll(SCAN)) {
        const { at, inner } = match.groups;
        const end = match.index + match[0].length;
        if (at) {
          const hit = plain(text, match.index);
          if (hit) found.push({ start: match.index, ...hit });
        } else if (inner) {
          const person = resolve(inner);
          if (person) found.push({ start: match.index, end, person });
        }
      }
      return found;
    };

    return { people, called, resolve, written, spans };
  }
  // MENTION-READER-END

  // MENTION-NAMED-BEGIN
  //: One-word names that are also everyday words, and those of them that are months.
  const EVERYDAY = new Set(("all am an and angel any april art as ash at august autumn baker bay be bear bell best bill bird bishop black blue bob bond book box brand bright "
    + "brook brown buck buddy bud bush can case cash chance charity chase chip christian clay cliff coach cook count crane cross crystal dale dawn day dean deed destiny "
    + "dew do dot dove drew duke dusty earl easter faith fawn fern field fisher flint flower ford fox frank free gale gay gene ginger glen glory good grace grant gray "
    + "green grey guy happy hare harmony hart hay hazel he heath hill his holiday holly honey hope hunter if in iris is it ivy jack jade jay jewel jimmy joker joy "
    + "judge june just king kit lake lance land lane lark law less little long lord love major man march mark marsh mason may me mercy miles mint more moss my "
    + "nan nick no noble north not of olive on one or page park pat patience pearl penny pet pierce pike pink poppy porter precious price prince rain ray reed "
    + "rich ride river rob robin rock rod rose royal ruby rush rusty sage sandy say see she sky skip small smart so sonny star sterling stone storm sue summer "
    + "sun sunny swift tanner teddy that the they this to trip trinity true trust two up us van violet wade walker ward we well west white will win winter wolf "
    + "wood worth wren yes young you").split(" "));
  const MONTHS = new Set("april may june august march".split(" "));

  /** Whether one word, written after `before`, can be taken for a person: never one letter, and an everyday word
      only capitalised, inside a sentence, and not where it reads as the word ("the Will", "in May", "3 May"). */
  function meantAsName(word, before) {
    if (word.length < 2) return false;
    const low = word.toLowerCase();
    if (!EVERYDAY.has(low)) return true;
    const line = before.slice(before.lastIndexOf("\n") + 1).replace(/^\s*(?:(?:[-*+>]|\d{1,9}[.)]|#{1,6}|\[[ xX]?\])(?:\s+|$))*/, "");
    if (!/^\p{Lu}/u.test(word) || /(?:^|[.!?…|:])["'”’“‘(*_\s]*$/u.test(line)) return false;
    const last = (/([\p{L}\p{N}]+)[\s"'“‘(*_]*$/u.exec(line)?.[1] || "").toLowerCase();
    if (/^(?:a|an|the|this|that|every|each|no)$/.test(last)) return false;
    return !MONTHS.has(low) || !/^(?:in|by|on|of|since|until|till|from|during|early|late|mid|next|last|\d+(?:st|nd|rd|th)?)$/.test(last);
  }

  const CODE_SPAN = /(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n)[\s\S])*?(?<!`)\1(?!`)/g;

  /** Whether the end of `text` is code or markup, not words: front matter, a fence, an indented block, a comment,
      a code span, a bracket, a link's address or a tag left open. */
  function inMarkup(text) {
    if (/^---[ \t]*\n[\w-]+:/.test(text) && !/\n(?:---|\.\.\.)[ \t]*\n/.test(text)) return true;
    let fence = "";
    let list = false;
    let blank = true;
    let indented = false;
    const prose = [];
    for (const raw of text.split("\n")) {
      const line = raw.replace(/^(?:[ \t]{0,3}>[ \t]?)+/, "");
      const deep = /^(?: {4}| {0,3}\t)/.test(line);
      const item = /^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]/.test(line);
      const mark = /^[ \t]*(`{3,}(?=[^`]*$)|~{3,})(.*)$/.exec(line);
      indented = false;
      if (fence) {
        if (mark && mark[1].startsWith(fence) && !mark[2].trim()) fence = "";
      } else if (!line.trim()) {
        blank = true;
        prose.push("");
        continue;
      } else if (deep && !list && blank) {
        //: Stays "after a blank line", so the block's next line is code too.
        indented = true;
        continue;
      } else if (mark && (list || !deep)) fence = mark[1];
      else {
        if (item) list = true;
        else if (blank && !/^[ \t]/.test(line)) list = false;
        prose.push(line);
      }
      blank = false;
    }
    if (fence || indented) return true;
    const words = prose.join("\n").replace(CODE_SPAN, " ");
    if (words.lastIndexOf("<!--") > words.lastIndexOf("-->")) return true;
    if (words.slice(words.lastIndexOf("\n\n") + 1).includes("`")) return true;
    const end = words.slice(words.lastIndexOf("\n") + 1);
    return end.lastIndexOf("[") > end.lastIndexOf("]") || /(?:\]\([^()]*|<[a-z!\/][^<>]*|:\/\/\S*)$/i.test(end);
  }

  //: A contact's name written without "@" (L-general-6354): the longest one that ends `text`, allowing the space or
  //: stop just typed. Only the last few words are looked at for a name; the text before is read once for markup.
  function namedIn(text, dir) {
    const bit = /[ .,;:!?'’)\]]?$/.exec(text)[0];
    const head = text.slice(0, text.length - bit.length);
    //: The end of the line is enough for what a name can stand in, however long the line.
    const line = head.slice(head.lastIndexOf("\n") + 1).slice(-NAME_MAX * 4);
    const words = [...line.slice(-NAME_MAX).matchAll(/(?<![\p{L}\p{N}_@.\/\\-])[\p{L}\p{N}]/gu)];
    for (const word of words.slice(-8)) {
      const typed = line.slice(-NAME_MAX).slice(word.index);
      const { who, tier } = dir.called(typed);
      //: A contact's own name or other name, never a first word alone; one word must be written as the name is.
      if (who.length !== 1 || !who[0].contact || (tier !== 0 && tier !== 2) || mentionKey(typed) !== typed) continue;
      if (!/\s/.test(typed) && !(who[0].names.includes(typed) && meantAsName(typed, head.slice(0, -typed.length)))) continue;
      //: The "x" stands for the name, so a line holding only it is still read.
      if (inMarkup(`${head.slice(0, -typed.length)}x`)) return null;
      if (dir.spans(head).some((span) => span.person === who[0])) return null;
      const written = dir.written(who[0]).slice(2, -2).split("|", 1)[0];
      const link = typed === mentionKey(who[0].name) ? dir.written(who[0]) : `[[${written}|${typed}]]`;
      return { start: head.length - typed.length, end: head.length, words: typed, name: who[0].name, link };
    }
    return null;
  }
  // MENTION-NAMED-END

  // MENTION-MENU-BEGIN
  //: As many as a person would scroll through: the list scrolls, and what is typed after the "@" is its search.
  const CONTACT_ROWS = 60;
  const PEOPLE_ROWS = 40;
  const PARTICLES = "al|bin|da|de|del|den|der|di|du|el|la|le|ten|ter|van|von|y";
  const bare = (name) => fold(name).normalize("NFD").replace(/\p{M}/gu, "");
  const capitalised = (name) => new RegExp(`^(?!\\p{Ll})\\S+(?: (?:(?!\\p{Ll})\\S+|${PARTICLES}))*$`, "u").test(name);

  /** The name being typed, without the full stop or the quote that only ended the word. */
  const typedName = (fragment) => String(fragment || "").trim().replace(/\s+/g, " ").replace(/[.'’-]+$/, "").slice(0, NAME_MAX);

  /** Whether the words typed after an "@" can still be a name: "Ada Lo" while somebody known starts so, "Grace
      Hopper" and "Ludwig van B" for somebody new, but not "Ada went home". */
  function mentionToken(fragment, dir) {
    if (/^\s|\s\s|[,;:!?()[\]{}<>|"=`/\\]/.test(fragment)) return false;
    if (!/\s/.test(fragment)) return true;
    const low = fragment.toLowerCase();
    if (dir.people.some((p) => p.names.some((n) => mentionKey(n).toLowerCase().startsWith(low)))) return true;
    const words = fragment.trim().split(" ");
    if (/\s$/.test(fragment) || words.length > 8) return false;
    return capitalised(fragment) || (words.length === 2 && !dir.spans(`@${fragment}`).length);
  }

  //: The name itself, how it starts, a word of it, another name, then anywhere in it.
  function mentionRank(person, needle) {
    const [name, ...others] = person.names.map(bare);
    if (name === needle) return 0;
    if (name.startsWith(needle)) return 1;
    if (` ${name}`.includes(` ${needle}`)) return 2;
    if (others.some((other) => ` ${other}`.includes(` ${needle}`))) return 3;
    return needle.length > 1 && name.includes(needle) ? 4 : -1;
  }

  /** What the menu shows for `fragment`: people best match first, contacts before the people only the notes name,
      whether somebody new can be made (`make`), a private contact who has the name, and the row Enter takes. */
  function mentionFound(fragment, dir, sealed = [], question = false) {
    const needle = bare(fragment);
    const name = typedName(fragment);
    const ranked = dir.people
      .map((person, order) => ({ person, order, rank: needle ? mentionRank(person, needle) : 0 }))
      .filter((row) => row.rank >= 0)
      .sort((a, b) => a.rank - b.rank || a.order - b.order)
      .map((row) => row.person);
    const contacts = ranked.filter((p) => p.contact).slice(0, CONTACT_ROWS);
    const people = ranked.filter((p) => !p.contact).slice(0, PEOPLE_ROWS);
    const hidden = name && sealed.find((s) => fold(s.name) === fold(name));
    const taken = hidden || dir.people.some((p) => p.contact && fold(p.name) === fold(name));
    const joins = name && dir.people.find((p) => !p.contact && p.names.some((n) => fold(n) === fold(name)));
    const make = name && !taken ? { name, joins: joins || null } : null;
    //: Making somebody is taken by Enter only for a full name written as one ("see you @Monday" ends a line far more
    //: often than it names a person), never while asking a question or after a name that means somebody ("@Ada Went").
    const ready = contacts.length || people.length || (make && !question && /\s/.test(name) && capitalised(name) && !dir.spans(`@${name}`).length);
    return { contacts, people, make, hidden: hidden || null, start: ready ? 0 : -1 };
  }

  /** `mentionFound`, and for a name nobody has, who it is a slip of ("Preya" for Priya, `reading`): shown, never Enter's to take. */
  function mentionRead(fragment, dir, sealed, question, reading) {
    const found = mentionFound(fragment, dir, sealed, question);
    const read = !found.contacts.length && !found.people.length && !found.hidden && fragment.trim().length > 3 && reading(fragment.trim());
    const meant = read && mentionFound(read, dir, [], question);
    return meant && (meant.contacts.length || meant.people.length) ? { ...meant, make: found.make, start: -1 } : found;
  }
  // MENTION-MENU-END

  const NOBODY = mentionDirectory([]);
  //: `state`: "" (never read), "ready", "stale" (shown, read again at the next use) or "failed".
  const book = { dir: NOBODY, sealed: [], unchecked: false, state: "", space: null, turn: 0, pending: null };

  /** Read who there is again. The rows on screen stay until the answer lands; the newest asking wins. */
  function mentionRefresh() {
    const turn = (book.turn += 1);
    const space = activeSpaceId();
    if (book.space !== space) Object.assign(book, { dir: NOBODY, sealed: [], unchecked: false, state: "", space });
    book.pending = apiJson("/contacts/people", { silent: true }).then((body) => {
      if (turn !== book.turn) return book.pending;
      return Object.assign(book, { dir: mentionDirectory(body.people), sealed: body.sealed, unchecked: body.unchecked, state: "ready" });
    }, () => {
      if (turn === book.turn && !known()) book.state = "failed";
    });
    return book.pending;
  }
  const known = () => book.state === "ready" || book.state === "stale";
  //: A contact changed: what is drawn next reads the list again.
  const mentionStale = () => void (known() && (book.state = "stale"));
  //: The names of private contacts leave with the key.
  const sealedNow = () => (vaultOpen === false ? (book.sealed = []) : book.sealed);

  // ---- the menu ------------------------------------------------------------------------------------------

  //: The boxes whose text is drawn with its links; every other box keeps the name as plain words.
  const LINKS = new Set(["note", "document", "board", "topic", "comment"]);
  const linked = (surface) => LINKS.has(editorSurfaceKind(surface));

  function personText(surface, person) {
    const written = book.dir.written(person);
    const plain = `@${mentionKey(person.name)}`;
    if (linked(surface)) return written;
    const [hit] = book.dir.spans(plain);
    return hit?.person === person && hit.end === plain.length ? plain : written;
  }

  //: Written at the caret, with a space to go on from unless one, or a stop, is already there.
  function putMention(surface, text) {
    const at = surface.selectionStart;
    const pad = /^(?:[^\S\n]|[.,;:!?)\]])/.test(surface.value.slice(at, at + 1)) ? "" : " ";
    editorSplice(surface, at, at, text + pad, null);
    return at;
  }

  /** Put `instead` where the mention written at `at` is now; false when its box is gone or was sent. */
  function swapMention(surface, at, text, instead) {
    if (!surface.el?.isConnected) return false;
    const value = String(surface.value || "");
    const before = value.lastIndexOf(text, at);
    const found = before === -1 ? value.indexOf(text) : before;
    if (found === -1) return false;
    const end = found + text.length;
    editorSplice(surface, found, !instead && value[end] === " " ? end + 1 : end, instead, null);
    return true;
  }

  const redrawContacts = () => void (ensureModule.ready.has("contacts") && renderContacts());

  /** Undo in the text that takes the mention away takes the contact with it, while the contact is still only a name. */
  function unmakeOnUndo(surface, text, unmake) {
    const box = surface.el;
    const has = () => String(surface.value || "").includes(text);
    const pressed = (event) => {
      if (event.key.toLowerCase() !== "z" || event.shiftKey || !(event.ctrlKey || event.metaKey) || !has()) return;
      setTimeout(() => box.isConnected && !has() && (stop(), unmake()));
    };
    const stop = () => box.removeEventListener("keydown", pressed, true);
    box.addEventListener("keydown", pressed, true);
    setTimeout(stop, 60000);
    return stop;
  }

  /** Make the contact while the person goes on writing: the mention is there at once, the name goes to the book,
      and the toast has the rest (details, or taking it all back). */
  async function makeMentioned(surface, { name, joins }) {
    const text = linked(surface) ? `[[@${mentionKey(name)}]]` : `@${mentionKey(name)}`;
    const at = putMention(surface, text);
    const post = () => apiJson("/contacts", { method: "POST", body: JSON.stringify({ name, ...(joins ? { entity_id: joins.entity } : {}) }) });
    let made;
    try {
      made = await post();
    } catch (error) {
      swapMention(surface, at, text, `@${name}`);
      return toast(error.message, true);
    }
    const changed = () => (mentionRefresh(), redrawContacts());
    changed();
    const undo = async (gone) => {
      await api(`/contacts/${made.id}?unmade=true`, { method: "DELETE" });
      changed();
      const cleared = gone === true || swapMention(surface, at, text, "");
      toast(cleared ? "Contact removed." : `Contact removed. The words “@${name}” stay where you wrote them.`);
    };
    const action = pushUndo(`Made the contact “${name}”`, undo, async () => {
      made = await post();
      changed();
    });
    const takeBack = async (gone) => {
      stop();
      settleUndoFromToast(action);
      try {
        await undo(gone);
      } catch (error) {
        toast(error.message, true);
      }
    };
    const stop = unmakeOnUndo(surface, text, async () => {
      const now = await apiJson(`/contacts/${made.id}`, { silent: true }).catch(() => null);
      if (now && now.updated_at === made.updated_at && !action.undoneAt) (said && dismissToast(said), takeBack(true));
    });
    const said = toastAction(`“${name}” is a contact now.`, "Add details", async () => openContactEditor(await apiJson(`/contacts/${made.id}`)), {
      record: false,
      also: { label: "Undo", run: () => takeBack() },
    });
  }

  const personRow = (person) => ({
    id: `mention-${person.contact ? "c" : "e"}${person.contact || person.entity}`,
    group: person.contact ? "Contacts" : "People in your notes",
    icon: person.contact ? "ph:address-book" : "ph:user",
    label: person.name,
    about: [person.contact ? person.detail || "No details yet" : `Named in ${person.detail}, not a contact yet`, person.names.length > 1 ? `also ${person.names.slice(1).join(", ")}` : ""].filter(Boolean).join(" · "),
    run: (surface) => putMention(surface, personText(surface, person)),
  });

  function makeRow(make) {
    const about = make.joins ? `Joined to ${make.joins.name} in ${make.joins.detail}`
      : book.unchecked ? "Private contacts are locked, so they were not looked through"
        : "Kept with the name; add details when you like";
    return { id: "mention-new", group: "New", icon: "ph:user-plus", label: `New contact: ${make.name}`, about, run: (surface) => makeMentioned(surface, make) };
  }

  /** The row under everybody when nothing is typed yet: ask for the name, then make them as a typed name would be. */
  async function askSomebodyNew(surface) {
    const name = mentionKey((await promptDialog("Who is it?", "", { confirmLabel: "Make a contact", required: true })) || "");
    if (!surface.el?.isConnected) return;
    surface.focus();
    if (name) makeMentioned(surface, { name });
  }

  //: The row under the people that is not a choice: what is happening, or what to type.
  function mentionNote(fragment, found) {
    if (book.state === "failed") return { icon: "ph:warning-circle", label: "Your contacts could not be read", about: "Write the name: it is found again later" };
    if (!known()) return { icon: "ph:hourglass", label: "Reading your contacts" };
    if (found.hidden) return { icon: "ph:lock-simple", label: `${found.hidden.name} is a private contact`, about: "A private contact is not named in other text" };
    if (fragment) return null;
    return book.dir.people.length ? null : { icon: "ph:address-book", label: "No contacts yet", about: "Type a name to make the first one" };
  }

  /** The "@" menu's rows (`reading` is asked for a name nobody has), with `note` (a row that is not a choice) and `start` (the row Enter takes, -1 for none). */
  function mentionRows(fragment, surface, reading = () => "") {
    const question = surface?.id === "question" || ["chat", "agent"].includes(editorSurfaceKind(surface));
    const found = known() ? mentionRead(fragment, book.dir, sealedNow(), question, reading) : mentionFound(fragment, book.dir, sealedNow(), question);
    const rows = [...found.contacts, ...found.people].map(personRow);
    if (found.make && known()) rows.push(makeRow(found.make));
    else if (rows.length && !fragment && known()) rows.push({ id: "mention-ask", group: "New", icon: "ph:user-plus", label: "Somebody new", about: "Type their name, or press here", run: askSomebodyNew });
    const note = mentionNote(fragment, found);
    const people = [found.contacts.length && nounCount(found.contacts.length, "contact"), found.people.length && `${nounCount(found.people.length, "person", "people")} from your notes`].filter(Boolean).join(", ");
    announce([people || (known() && fragment ? "Nobody by that name" : ""), found.make && known() ? `new contact: ${found.make.name}` : "", note?.label].filter(Boolean).join(". "), { settle: 400, once: true });
    return Object.assign(rows, { note, start: found.start });
  }

  // ---- a mention on the page -----------------------------------------------------------------------------

  const whoIs = (target) => {
    const person = book.dir.resolve(target);
    if (person) return person;
    const sealed = mentionDirectory(sealedNow().map((s) => ({ ...s, entity: null, names: [s.name] }))).resolve(target);
    return sealed && { ...sealed, sealed: true };
  };

  /** Open who a mention means: their contact, else their page; nobody yet offers to make them. */
  async function openMention(target) {
    await mentionRefresh();
    if (!known()) return toast("Your contacts could not be read. Try again.", true, { action: ["Try again", () => openMention(target)] });
    const person = whoIs(target);
    if (person?.contact) return openContact(person.contact);
    if (person) return openEntityPage(person.entity);
    const name = mentionKey(String(target).split("|", 1)[0].replace(/^\s*@\s*/, "").replace(/#\d+\s*$/, ""));
    //: While they are locked every such name says the same, so the screen never says whether a private contact has it.
    if (book.unchecked) {
      const choice = await editorChoiceDialog(`No open contact is called “${name}”.\n\nPrivate contacts are locked, so they were not looked through.`, [
        { value: "unlock", label: "Unlock", title: "Enter your password and look again" },
        { value: "make", label: "Make a contact", title: `Keep “${name}” as a contact` },
      ]);
      if (choice === "unlock") return (await ensureVaultOpen()) && openMention(target);
      if (choice !== "make") return;
    } else if (!(await confirmDialog(`Nobody in your contacts is called “${name}”. Make a contact?`, { confirmLabel: "Make a contact" }))) return;
    openContactEditor({ name });
  }

  /** What the peek of a hovered or focused mention says (wiki-peek.js opens it), or null for nobody. */
  async function mentionSays(target) {
    if (!known()) await mentionRefresh();
    const person = whoIs(target);
    if (!person) return null;
    if (!person.contact) return { title: person.name, what: "person", glyph: "ph-user", entry: { content: `Named in ${person.detail}. Not a contact yet.` } };
    const page = await apiJson(`/contacts/${person.contact}`, { silent: true }).catch(() => null);
    if (!page || page.locked) return null;
    const says = [page.description, ...page.details.map((d) => d.value), ...page.fields.map((f) => `${f.label}: ${f.value}`)].filter(Boolean);
    return { title: page.name, what: "contact", glyph: "ph-address-book", entry: { content: says.join("\n") || "No details yet." } };
  }

  const NOT_WORDS = "a, button, code, pre, kbd, textarea, input, select, svg, math, .katex, [contenteditable]:not([contenteditable='false'])";

  function mentionChip(words, person) {
    const link = document.createElement("button");
    link.type = "button";
    link.className = "wiki-link mention";
    link.dataset.wiki = book.dir.written(person).slice(2, -2);
    link.textContent = words.startsWith("[[") ? wikiLinkLabel(words.slice(2, -2)) : words;
    link.title = `Open ${person.name}`;
    link.addEventListener("click", (event) => (event.stopPropagation(), openMention(link.dataset.wiki)));
    return link;
  }

  function paintMentions(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const texts = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.data.includes("@") && !node.parentElement.closest(NOT_WORDS)) texts.push(node);
    }
    for (const node of texts) {
      for (const { start, end, person } of book.dir.spans(node.data).reverse()) {
        const rest = node.splitText(start);
        rest.splitText(end - start);
        rest.replaceWith(mentionChip(rest.data, person));
      }
    }
  }

  /** Make every "@Name" in drawn text the chip that opens them. Callers ask only for text with an "@" in it. */
  function mentionLayer(root) {
    if (!root) return;
    if (book.state === "ready" && book.space === activeSpaceId()) return paintMentions(root);
    const asked = book.state !== "stale" && book.space === activeSpaceId() && book.pending;
    return (asked || mentionRefresh()).then(() => paintMentions(root));
  }

  /** `namedIn` of the book as last read; asks for it when it has not been, or is out of date. */
  async function mentionNamed(text) {
    if (book.state !== "ready" || book.space !== activeSpaceId()) await mentionRefresh();
    return known() ? namedIn(text, book.dir) : null;
  }

  //: The file's surface: the menu (editor.js), the page's chips, the peek and the contacts sheet call it.
  Object.assign(window, {
    mentionToken: (fragment) => mentionToken(fragment, book.dir),
    mentionRows, mentionRefresh, mentionStale, mentionLayer, mentionSays, openMention, mentionNamed,
  });
})();
