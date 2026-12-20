// quick-note-source.js: the quick note's optional source row (L-general-704), split from
// quick-note.js to keep that file under its size cap. Loads with it (app.js `LAZY_MODULES.quickNote`).

(() => {
  //: The optional source of a pasted highlight: an http(s) address (the server's
  //: own rule) makes the words a quote with its link and a source card badge.
  function quickNoteSource() {
    const url = $("quick-note-source-url")?.value.trim() || "";
    if (!url) return { fields: {} };
    if (!/^https?:\/\//i.test(url)) return { error: "The source address starts with http or https." };
    const title = $("quick-note-source-title").value.trim();
    return { fields: { source_url: url, source_title: title }, source: { url, title } };
  }

  function toggleQuickNoteSource() {
    const row = $("quick-note-source");
    const open = row.classList.toggle("hidden") === false;
    $("quick-note-source-toggle").setAttribute("aria-expanded", String(open));
    if (open) $("quick-note-source-url").focus();
  }

  function clearQuickNoteSource() {
    for (const id of ["quick-note-source-url", "quick-note-source-title"]) $(id).value = "";
  }

  //: On the function the save already shares (`createNoteSafely.lock` is the same pattern), so no new global name.
  createNoteSafely.source = { read: quickNoteSource, clear: clearQuickNoteSource, toggle: toggleQuickNoteSource };
})();
