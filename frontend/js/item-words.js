// item-words.js: what is said about a thing that goes to the bin or comes in from a file. Its own file, so the Library
// list carries these two and not the whole of status-late.js.

//: What becomes of the reminders on notes that go: binned, or deleted for good (`gone`), which unlinks them. The one
//: sentence every such path says; "" when there are none, or the count fails. Ask before a purge: after it, none are linked.
async function remindersStay(ids, gone = false) {
  let open = 0;
  for (let at = 0; at < ids.length; at += REFERENCE_COUNTS_BATCH) {
    const asked = apiJson(`/reminders/counts?ids=${ids.slice(at, at + REFERENCE_COUNTS_BATCH)}`, { silent: true });
    open += await asked.then((r) => Object.values(r.counts).reduce((sum, n) => sum + n, 0)).catch(() => 0);
  }
  if (!open) return "";
  const unlinked = gone ? `, no longer linked to ${ids.length === 1 ? "the" : "a"} note` : "";
  return ` ${ids.length === 1 ? "Its" : "Their"} ${open === 1 ? "reminder stays" : `${open} reminders stay`} set${unlinked}.`;
}

//: Every import: says what was cut, or that the words are already held (L-general-8512).
toast.importFile = async (path, init) => {
  const made = await apiJson(path, init);
  const cut = made.truncated ? `${toastName(made.title)} cut to ${made.kept_chars?.toLocaleString("en")} characters.` : made.encoding_note;
  cut && toast(cut, "info");
  const was = made.already_here;
  was && toastAction(`Already in Documents: ${toastName(was.title)}`, "Open", () => openDocumentFromNote(made.id));
  return made;
};
