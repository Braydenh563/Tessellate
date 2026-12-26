// things.js: **the one table of the kinds of thing the app keeps** (L-general-3324, 3325, 3334): the icon and the words each
// one wears. Every list, menu, picker, chip and search result reads it (`thingIcon`), and what opening one does is
// `openThing` (things-open.js), so a note has one icon everywhere and a new kind is one row in each.
// `tests/test_thing_kinds_1222.py` keeps other files from typing their own. Boot, before every file that reads it as it loads.
(() => {
  const THING_KINDS = {
    note: { icon: "ph:note", one: "note", many: "notes" },
    document: { icon: "ph:file-text", one: "document", many: "documents" },
    board: { icon: "ph:squares-four", one: "board", many: "boards" },
    map: { icon: "ph:tree-structure", one: "mind map", many: "mind maps" },
    diagram: { icon: "ph:flow-arrow", one: "diagram", many: "diagrams" },
    code: { icon: "ph:code", one: "code file", many: "code files" },
    study: { icon: "ph:cards", one: "study set", many: "study sets" },
    file: { icon: "ph:paperclip", one: "file", many: "files" },
    image: { icon: "ph:image", one: "image", many: "images" },
    sketch: { icon: "ph:scribble-loop", one: "sketch", many: "sketches" },
    recording: { icon: "ph:microphone", one: "recording", many: "recordings" },
    bookmark: { icon: "ph:bookmark-simple", one: "bookmark", many: "bookmarks" },
    reminder: { icon: "ph:alarm", one: "reminder", many: "reminders" },
    goal: { icon: "ph:target", one: "goal", many: "goals" },
    contact: { icon: "ph:address-book", one: "contact", many: "contacts" },
    person: { icon: "ph:user", one: "person", many: "people" },
    meeting: { icon: "ph:users-three", one: "meeting", many: "meetings" },
    chat: { icon: "ph:chat-circle", one: "chat", many: "chats" },
    space: { icon: "ph:circles-four", one: "space", many: "spaces" },
    view: { icon: "ph:funnel", one: "saved search", many: "saved searches" },
    template: { icon: "ph:file-dashed", one: "template", many: "templates" },
  };
  //: The other words the server and the older tables use for a kind.
  const THING_ALIASES = { entry: "note", draft: "note", shelved: "note", doc: "document", link: "bookmark", conversation: "chat", photo: "image", picture: "image", upload: "file" };

  const thingKind = (kind) => THING_KINDS[thingKind.key(kind)] || null;
  thingKind.key = (kind) => (Object.hasOwn(THING_ALIASES, kind) ? THING_ALIASES[kind] : Object.hasOwn(THING_KINDS, kind) ? kind : "");
  //: One kind's icon as `setLabel` takes it ("ph:note"), with a plain file's for a kind there is no row for.
  const thingIcon = (kind) => thingKind(kind)?.icon || "ph:file";
  //: And as a class ("ph-note"), for a glyph built by hand.
  thingIcon.glyph = (kind) => thingIcon(kind).replace(":", "-");
  //: `{key, icon, one, many}` for each kind named, as the search, Sources and Matching records tables are.
  thingKind.rows = (...keys) => keys.map((key) => ({ key, icon: thingIcon(key), one: thingKind(key).one, many: thingKind(key).many }));

  //: **A thing's name on another thing opens it** (L-general-3325): a task group's note, a file's note, a meeting's people.
  //: The words keep the look of the line they are in (`.link-button.is-name`), with an underline under the pointer.
  thingKind.link = function thingLink(kind, id, name, item) {
    const link = document.createElement("button");
    link.type = "button";
    link.className = "link-button is-name";
    link.textContent = name;
    link.title = `Open the ${thingKind(kind).one}`;
    link.addEventListener("click", (event) => {
      event.stopPropagation();
      openThing(kind, id, item).catch((error) => toast(error.message, true));
    });
    return link;
  };
  //: The people named, each one a press, with commas between.
  thingKind.people = (names) => names.flatMap((name, i) => (i ? [", ", thingKind.link("person", name, name)] : [thingKind.link("person", name, name)]));

  Object.assign(window, { thingIcon, thingKind });
})();
