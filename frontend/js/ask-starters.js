// ask-starters.js: the Ask page before an answer, what to try and what was asked before (`loadSuggestions`,
// `loadRecentQuestions`). Lazy, the `askStarters` bundle with stand-ins in lazy-entries.js.
//
// One piece, drawn by one function (L-general-12852; the owner, 2026-12-27: "I dont like this in the ask tab", of nine
// outlined boxes in two alignments). The server picks both lists and keeps them from asking the same thing (chat_recent.py).

//: How many each list shows: what can be read at a glance. The rest of the past is one press away, under History.
askStarters.shown = 3;

function askStarters(box, questions) {
  const held = box.contains(document.activeElement);
  box.querySelector("ul").replaceChildren(...questions.map((question) => {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "ghost tour-row ask-starter-row";
    row.textContent = question;
    row.addEventListener("click", () => askQuestion(question));
    const item = document.createElement("li");
    item.append(row);
    return item;
  }));
  box.classList.toggle("hidden", !questions.length);
  //: Forgetting a question redraws the list under the keyboard: it goes to what stands there now.
  if (held) (box.querySelector("li > button") || $("question")).focus();
}

async function loadSuggestions() {
  const box = document.getElementById("suggested-questions");
  // Only meaningful before the first answer of a conversation.
  if (!box || !document.getElementById("chat-results").classList.contains("hidden")) return;
  askStarters(box, await apiJson(`/chat/suggestions?limit=${askStarters.shown}`).catch(() => []));
}

async function loadRecentQuestions() {
  const box = document.getElementById("recent-questions");
  if (!box) return;
  //: Shared with the dashboard's Recent questions widget (`cacheMs`), which
  //: asks for the same list in the same second at boot. Any write clears it.
  const questions = (await apiJson("/chat/recent", { cacheMs: 30000 }).catch(() => [])).slice(0, askStarters.shown);
  askStarters(box, questions);
  ensureModule("askHistory").then(() => askAgainMenu(box, questions));
}
