// picker-dialog.js: the "choose from your notebook" dialog (`pickerDialog`), its list, a note's second line, and the
// kind of thing a link points at. Out of selection.js for the boot gzip budget: only lazy files call them, so this is
// listed ahead of its callers in each bundle that carries one (app.js, lazy-entries.js).

//: **The picker dialog** (INBOX 548, the owner: "redesign old ui popups like
//: this as well to be consistent, modern and professional"). One shell for
//: every "choose from your notebook" dialog, on DESIGN.md's recipes rather than
//: the confirm alert's: the `.dialog-head` (the title, the icon X last), a
//: `.seg` of sources when there are several, one line of description, the
//: `.search-field` well, the list, and the dialog foot only when a choice
//: needs confirming. Escape, the X and the backdrop close it, and the focus
//: goes back to what opened it. `role="dialog"` on the overlay is what
//: `activeOverlay()` traps Tab inside, with no registration step. The
//: `entry-pick-*` classes stay as the sweeps' hooks.
function pickerDialog({ title, about = "", placeholder, searchLabel = placeholder, list = null }) {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay confirm-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", title);
  const card = document.createElement("div");
  card.className = "card modal-card space-dialog entry-pick-card";
  const line = document.createElement("p");
  line.className = "muted entry-pick-about";
  line.textContent = about;
  const field = document.createElement("div");
  field.className = "search-field";
  const glyph = document.createElement("i");
  glyph.className = "ph ph-magnifying-glass search-field-icon";
  glyph.setAttribute("aria-hidden", "true");
  const search = document.createElement("input");
  search.type = "search";
  search.className = "search-field-input";
  search.autocomplete = "off";
  search.placeholder = placeholder;
  search.setAttribute("aria-label", searchLabel);
  field.append(glyph, search);
  if (!list) {
    list = document.createElement("ul");
    list.className = "rich-picker-list entry-pick-list";
  }
  let answer = () => {};
  const { close, open } = dialogLife(overlay, (value) => answer(value), { leave: null });
  const head = dialogHead(title, () => close(null));
  return {
    card, search, list, close,
    //: The parts in the recipe's order, then open.
    open(resolve, { seg = null, foot = null } = {}) {
      answer = resolve;
      card.append(head, ...(seg ? [seg] : []), ...(about ? [line] : []), field, list, ...(foot ? [foot] : []));
      overlay.appendChild(card);
      open();
      search.focus();
    },
  };
}

//: A list's own state in its place (loading, nothing there, nothing
//: matching): the empty state recipe (`.empty-state`), an icon and a title
//: over one sentence when it is a state worth explaining, the sentence alone
//: while loading. It fills the list's fixed height, so nothing moves.
function pickerListState(list, text, { icon = "", title = "" } = {}) {
  list.replaceChildren();
  notePickerEmpty(list, text, null);
  const li = list.lastElementChild;
  li.setAttribute("role", "presentation");
  if (title) {
    const heading = document.createElement("p");
    heading.className = "empty-title";
    heading.textContent = title;
    li.prepend(heading);
  }
  if (icon) {
    const glyph = document.createElement("i");
    glyph.className = `${richPickerIconClass(icon)} empty-icon`;
    glyph.setAttribute("aria-hidden", "true");
    li.prepend(glyph);
  }
}

//: The empty state for a source: nothing matching the words, or nothing yet.
function pickerEmpty(nouns, term, icon, hint) {
  return term
    ? { icon: "ph:magnifying-glass", title: `No ${nouns} match “${term}”`, text: "Try fewer or different words." }
    : { icon, title: `No ${nouns} yet`, text: hint };
}

//: **One choice, picked by typing** (the "/" menu's keys, the rich picker's
//: rows): the field is a combobox driving a listbox; Down and Up light a row,
//: Enter takes it, the pointer lights the row under it and a click takes it.
//: A lit row is brought into view by the list's own `scrollTop`.
let pickerListCount = 0;
function pickerListbox(shell, label) {
  const { search, list } = shell;
  list.id = `entry-pick-list-${(pickerListCount += 1)}`;
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-label", label);
  search.setAttribute("role", "combobox");
  search.setAttribute("aria-controls", list.id);
  search.setAttribute("aria-expanded", "true");
  search.setAttribute("aria-autocomplete", "list");
  let rows = [];
  let values = [];
  let at = -1;
  const light = (index) => {
    at = index;
    const row = richPickerSetActive(list, rows, index);
    if (!row) return search.removeAttribute("aria-activedescendant");
    search.setAttribute("aria-activedescendant", row.id);
    const box = list.getBoundingClientRect();
    const r = row.getBoundingClientRect();
    if (r.top < box.top) list.scrollTop -= box.top - r.top;
    else if (r.bottom > box.bottom) list.scrollTop += r.bottom - box.bottom;
  };
  search.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (rows.length) light(Math.max(0, Math.min(rows.length - 1, at + (event.key === "ArrowDown" ? 1 : -1))));
    } else if (event.key === "Enter" && rows[at]) {
      event.preventDefault();
      shell.close(values[at]);
    }
  });
  return {
    //: `items` are `{icon, label, about, value}`; `query` marks the letters;
    //: `empty` is `pickerEmpty`'s state for when there are none.
    fill(items, query, empty) {
      if (!items.length) {
        rows = [];
        values = [];
        light(-1);
        return pickerListState(list, empty.text, empty);
      }
      list.replaceChildren();
      rows = items.map((item, i) => {
        const row = richPickerRow({ ...item, query, id: `${list.id}-${i}`, className: "entry-pick-row" });
        row.title = item.label;
        row.addEventListener("mousemove", () => at !== i && light(i));
        row.addEventListener("mousedown", (event) => event.preventDefault());
        row.addEventListener("click", () => shell.close(item.value));
        list.appendChild(row);
        return row;
      });
      values = items.map((item) => item.value);
      list.scrollTop = 0;
      light(0);
    },
    loading(text) {
      rows = [];
      light(-1);
      pickerListState(list, text);
    },
  };
}

//: A note's second line: its category, then when it was last touched.
function pickerNoteAbout(entry) {
  return notePickerFacts(entry.category || "Unfiled", relativeTime(entry.updated_at || entry.created_at));
}

//: The note picker's empty line, the same in every list of notes to choose from (the library picker's sources are library-pick.js's).
const NOTE_PICK_HINT = "Notes you write show up here.";

//: What kind of thing a link points at, from its address alone: this app
//: fetches nothing from the internet, so there is no favicon, but a tile that
//: says "video", "code", "PDF" or "email" tells a list of links apart at a
//: glance, which is what a favicon column is for. Hosts are matched at their
//: tail so "m.youtube.com" and "www.youtube.com" are one kind. Here rather
//: than in library.js (lazy) because the picker draws it before the Library
//: has ever been opened (INBOX 572).
const BOOKMARK_KINDS = [
  { key: "email", icon: "ph:envelope-simple", label: "Email address", test: (u) => u.protocol === "mailto:" },
  { key: "phone", icon: "ph:phone", label: "Phone number", test: (u) => u.protocol === "tel:" },
  { key: "pdf", icon: "ph:file-pdf", label: "PDF", test: (u) => /\.pdf$/i.test(u.pathname) },
  {
    key: "video", icon: "ph:play-circle", label: "Video",
    test: (u) => /(^|\.)(youtube\.com|youtu\.be|vimeo\.com|twitch\.tv|dailymotion\.com)$/.test(u.hostname),
  },
  {
    key: "code", icon: "ph:code", label: "Code",
    test: (u) => /(^|\.)(github\.com|gitlab\.com|bitbucket\.org|codeberg\.org|stackoverflow\.com|developer\.mozilla\.org|docs\.python\.org)$/.test(u.hostname),
  },
  {
    key: "reference", icon: "ph:book-open", label: "Reference",
    test: (u) => /(^|\.)(wikipedia\.org|arxiv\.org|wikimedia\.org|britannica\.com)$/.test(u.hostname),
  },
];
const BOOKMARK_KIND_DEFAULT = { key: "link", icon: "ph:globe", label: "Web page" };

function bookmarkKind(url) {
  const raw = String(url || "").trim();
  try {
    const parsed = new URL(/^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : `https://${raw}`);
    return BOOKMARK_KINDS.find((kind) => kind.test(parsed)) || BOOKMARK_KIND_DEFAULT;
  } catch {
    return BOOKMARK_KIND_DEFAULT;
  }
}
