// Birthdays each year (L-general-4686): read for the calendar, the Dashboard and the Reminders page,
// from each contact's date (`GET /contacts/birthdays`; private contacts are left out).
(() => {
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

  //: A failed read shows none: a birthday line is never a reason to show a page broken.
  async function between(start, end) {
    try {
      return (await apiJson(`/contacts/birthdays?start=${start}&end=${end}`, { silent: true })).birthdays || [];
    } catch {
      return [];
    }
  }

  function soon(days = 14) {
    const now = new Date();
    return between(iso(now), iso(new Date(now.getFullYear(), now.getMonth(), now.getDate() + days)));
  }

  const who = (b) => `${b.name}’s birthday${b.age ? `, ${b.age}` : ""}`;

  function when(day, now = new Date()) {
    const [y, m, d] = day.split("-").map(Number);
    const date = new Date(y, m - 1, d);
    const away = Math.round((date - new Date(now.getFullYear(), now.getMonth(), now.getDate())) / 86400000);
    if (away === 0) return "Today";
    if (away === 1) return "Tomorrow";
    return date.toLocaleDateString(undefined, away < 7 ? { weekday: "long" } : { day: "numeric", month: "long" });
  }

  /** "28 December", with the year when one is kept; `--MM-DD` has none. */
  function words(value) {
    const [y, m, d] = value.startsWith("--") ? [0, +value.slice(2, 4), +value.slice(5)] : value.split("-").map(Number);
    return new Date(y || 2000, m - 1, d).toLocaleDateString(undefined, { day: "numeric", month: "long", ...(y ? { year: "numeric" } : {}) });
  }

  //: Each month's name in English and in this browser's own language, since `words` writes it in that one.
  const MONTHS = Array.from({ length: 12 }, (_, m) => ["en", undefined].map((tongue) => new Date(2000, m, 1).toLocaleDateString(tongue, { month: "long" }).toLowerCase()));
  const HINT = "4 March 1990, or 4 March";
  const UNREAD = "Say the birthday as a day and a month, like 4 March, with the year if you know it.";

  /** A birthday as somebody says it, "4 March 1990" or "Mar 4", as it is kept: `YYYY-MM-DD`, or `--MM-DD` with no year.
      "" for nothing typed and null for what is not one; figures alone (4/5/1990) are two days, so they are not. */
  function read(typed) {
    const text = typed.trim().toLowerCase();
    if (!text) return "";
    const iso = /^(\d{4}|-)-(\d{1,2})-(\d{1,2})$/.exec(text);
    const named = /^(?:(\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s+)?)?(\p{L}{3,})\.?\s*(\d{1,2}(?:st|nd|rd|th)?(?!\d))?,?\s*(?:de\s+)?(\d{4})?$/u.exec(text);
    const month = iso ? +iso[2] : named ? MONTHS.findIndex((names) => names.some((name) => name.startsWith(named[2]))) + 1 : 0;
    const day = iso ? +iso[3] : Number.parseInt(named?.[1] || named?.[3], 10);
    const year = iso ? Number(iso[1]) || 0 : Number(named?.[4]) || 0;
    const real = new Date(year || 2000, month - 1, day);
    if (!month || !day || real.getMonth() !== month - 1) return null;
    const two = (n) => String(n).padStart(2, "0");
    return `${year || "-"}-${two(month)}-${two(day)}`;
  }

  //: The contact editor's row: the day is typed, since a calendar opens on this month and most birthdays are years off.
  function field(value = "") {
    const row = document.createElement("div");
    row.className = "prop-row";
    const input = Object.assign(document.createElement("input"), { type: "text", className: "prop-value", id: "contact-edit-birthday", placeholder: HINT, value: value ? words(value) : "" });
    const label = Object.assign(document.createElement("label"), { className: "prop-key muted", textContent: "Birthday", htmlFor: input.id });
    row.append(label, input);
    const was = input.value;
    return { row, read: () => (input.value === was ? value : read(input.value)) };
  }

  //: A button that opens the person, for the calendar's cell and the Reminders line.
  function opener(b, words) {
    const button = smallButton(`ph:cake ${words}`, `Open ${b.name}`, (event) => {
      event?.stopPropagation();
      openContact(b.contact_id);
    });
    button.classList.add("birthday-open");
    return button;
  }

  //: The Reminders page: the next fortnight's, above the groups; nothing drawn when there are none.
  async function onReminders(show) {
    const found = show ? await soon() : [];
    let box = $("reminder-birthdays");
    if (!found.length) return box?.remove();
    if (!box) {
      box = document.createElement("div");
      box.id = "reminder-birthdays";
      box.className = "row";
      box.setAttribute("role", "group");
      box.setAttribute("aria-label", "Birthdays in the next two weeks");
      $("reminder-groups").before(box);
    }
    box.replaceChildren(...found.map((b) => opener(b, `${who(b)} · ${when(b.day)}`)));
  }

  window.birthdays = { between, soon, who, when, words, read, HINT, UNREAD, field, opener, onReminders };
})();
