// saved-words.js: the saved searches and filters after a tag, category, space or group is renamed or merged
// (L-general-3329). The server writes the new name into them (entry/saved_words.py) and answers which as `queries`; the
// page keeps its own copy of both lists and would save the old words back over them. Lazy: fetched by the rename.

window.savedWords = (() => {
  //: Both lists read again and drawn.
  async function read() {
    const now = await apiJson("/preferences", { silent: true }).catch(() => null);
    if (!now || !prefsCache) return;
    prefsCache = { ...prefsCache, saved_finds: now.saved_finds, saved_searches: now.saved_searches };
    renderSavedSearches();
    if (typeof renderSavedFinds === "function") renderSavedFinds();
  }

  //: " 2 saved searches follow.", for the end of the rename's own message; "" for none.
  function line(queries) {
    const saved = queries?.saved?.length || 0, documents = queries?.documents?.length || 0;
    const what = [saved && nounCount(saved, "saved search", "saved searches"), documents && `the searches in ${nounCount(documents, "document")}`].filter(Boolean);
    return what.length ? ` ${what.join(" and ").replace(/^t/, "T")} ${saved + documents === 1 && saved ? "follows" : "follow"}.` : "";
  }

  return { read, line };
})();
