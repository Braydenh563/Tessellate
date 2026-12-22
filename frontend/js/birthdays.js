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

  window.birthdays = { between, soon, who, when, opener, onReminders };
})();
