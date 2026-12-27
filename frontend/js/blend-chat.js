// blend-chat.js: Chat, for the blended design (blend.js calls it, after blend-ask.js, on the page's first visit).
//
// **A chat is a page with a name**, as a note is. Its first question is that name; what you ask after it stands at the right
// in your letters, what the app answers at the left in its own, marked and backed by your notes as Ask's answers are. The
// box at the foot says in words what the next message may do. Every control is the app's own, moved or pressed from here.
(() => {
  const say = (b, word) => b && (b.querySelector(".blend-does") || b.appendChild(blend.el("span", "blend-does"))).replaceChildren(word);

  //: A note's tile is its subject's colour wherever it is listed.
  const tint = (box, row) => {
    for (const mark of box.querySelectorAll(`${row} [data-category-dot]`)) mark.closest(row).style.setProperty("--subject", categoryDotColour(mark.dataset.categoryDot));
  };

  // --- an answer ----------------------------------------------------------------------------------------------------------
  //: Two words for what is done most, the app's own ⋯ for the rest: the pictures between them become its first rows.
  const acts = (msg) => {
    const row = msg.querySelector(":scope > .msg-role > .msg-actions");
    const menu = row?.querySelector(".menu-wrap");
    if (!menu || row.dataset.blend === "") return;
    row.dataset.blend = "";
    const of = (icon) => row.querySelector(`:scope > .msg-action:has(> .ph-${icon})`);
    say(of("copy"), "Copy");
    say(of("note"), "Keep as a note");
    blend.tuck(menu, of("speaker-high"), "speaker-high", "Read aloud", true);
    blend.tuck(menu, of("git-branch"), "git-branch", "Fork the conversation from here", true);
    blend.tuck(menu, of("arrow-clockwise"), "arrow-clockwise", "Regenerate from here", true);
  };
  const answer = (msg) => {
    const said = [...msg.querySelectorAll(".bubble-answer")].at(-1);
    if (!said || msg.querySelector(".is-streaming")) return;
    acts(msg);
    if (msg.querySelector(".answer-source")) blend.dress(said, msg);
    tint(msg, ".record-card");
    //: What matched waits behind its own word while the answer names its notes.
    const fold = msg.querySelector(":scope > div > details:has(> .records-cards)");
    if (!fold || fold.dataset.blend === "") return;
    fold.dataset.blend = "";
    const count = fold.querySelector("summary");
    const [short, how] = count.textContent.split(/ (?=\()/);
    if (how) count.title = `Found by ${how.slice(1).split(")")[0]}`, count.replaceChildren(short);
    fold.open = !msg.querySelector(".answer-source");
  };

  // --- what you asked -----------------------------------------------------------------------------------------------------
  //: A finger has no hover: a tap on your own words opens what can be done with them.
  const asked = (e) => {
    const body = e.target.closest(".msg.user > .msg-body");
    if (!body || blend.wide.matches || String(getSelection())) return;
    const row = body.parentElement.querySelector(".msg-actions");
    blend.menu(body, (put) => {
      for (const b of row.querySelectorAll(".msg-action")) put(b.querySelector("i").className, b.title || b.ariaLabel, b);
    }, "", "Your message");
  };

  // --- its name -----------------------------------------------------------------------------------------------------------
  const plain = (text) => text.replace(/(…|\.\.\.)$/, "").replace(/\s+/g, " ").trim();
  const heading = blend.el("h3", "blend-chat-name");
  const name = (list) => {
    const first = list.querySelector(":scope > .msg.user");
    const called = plain($("chat-title").textContent);
    const same = Boolean(first) && plain(first.querySelector(".msg-body")?.textContent || "").startsWith(called) && first.textContent.length < 140;
    for (const old of list.querySelectorAll(":scope > .is-name")) if (old !== first || !same) old.classList.remove("is-name");
    //: A phone's page is named by its bar, so the question stays the bubble you sent; the bar only waits for it to go by.
    first?.classList.toggle("is-name", same && blend.wide.matches);
    //: A chat you have named yourself wears that name over its first question.
    if (!first || same || !blend.wide.matches || ["Chat", "New chat", ""].includes(called)) return heading.remove(), same ? first : null;
    if (heading.textContent !== called) heading.textContent = called;
    if (heading.parentElement !== list || heading.nextElementSibling !== first) first.before(heading);
    return heading;
  };

  // --- the box ------------------------------------------------------------------------------------------------------------
  const box = () => {
    const bar = document.querySelector(".chat-dock-bar");
    const web = $("web-search-toggle");
    const pressed = (b) => b.getAttribute("aria-pressed") === "true";
    const add = blend.button("plus", "Add to the message", () => blend.menu(add, (row, rule) => {
      row("ph ph-paperclip", "A note, a file or a picture", $("attach-note"));
      row("ph ph-smiley", "Emoji or symbol", $("chat-emoji"));
      rule();
      row("ph ph-lightning", "Run a skill", $("chat-skills-btn"));
      row("ph ph-compass", pressed($("chat-plan")) ? "Answer without a plan" : "Plan it first", $("chat-plan"));
      row("ph ph-globe", pressed(web) ? "Stop searching the web" : "Search the web too", web);
    }), "blend-ask-add");
    const modes = [...document.querySelectorAll("#chat-mode-seg > button")];
    const agent = (b) => b.dataset.chatMode === "agent";
    const length = $("response-mode-select");
    const who = blend.button("caret-down", "", () => blend.menu(who, (row, rule) => {
      for (const mode of modes) row(mode.classList.contains("active") ? "ph ph-check" : "", agent(mode) ? "Reads and changes, asks first" : "Answers from your notes", mode);
      rule();
      for (const o of length.options) row(o.selected ? "ph ph-check" : "", `${o.textContent.trim()} answers`, { click: () => ((length.value = o.value), length.dispatchEvent(new Event("change", { bubbles: true }))) });
      rule();
      row("ph ph-user-circle", `Answered by ${$("persona-select").selectedOptions[0]?.textContent.trim() || "Atlas"}`, $("chat-voice-pill"));
      row(pressed($("chat-private-toggle")) ? "ph ph-check" : "ph ph-ghost", "Private, nothing kept", $("chat-private-toggle"));
      row("ph ph-sliders-horizontal", "How close a match must be", $("chat-tune-search"));
      row("ph ph-gear", "Model and more", $("chat-dock-more-btn"));
    }), "blend-ask-who");
    add.title = "Add to the message";
    who.title = "What it may do, and how it answers";
    for (const b of [add, who]) b.setAttribute("aria-haspopup", "menu");
    const roomy = matchMedia("(min-width: 1100px)");
    const said = () => {
      const changes = agent(modes.find((m) => m.classList.contains("active")) || modes[0]);
      const words = changes ? ["Reads and changes, asks first", "Asks before changing"] : ["Answers from your notes", "From your notes"];
      who.querySelector("span").textContent = words[roomy.matches ? 0 : 1];
      if ($("chat-input").placeholder !== "Say what you need") $("chat-input").placeholder = "Say what you need";
    };
    blend.watch($("chat-mode-seg"), { attributes: true, subtree: true, attributeFilter: ["class"] }, said);
    blend.watch($("chat-input"), { attributes: true, attributeFilter: ["placeholder"] }, said);
    roomy.addEventListener("change", said);
    said();
    bar.prepend(add, who);
    $("chat-send").before($("mic-chat"));
    bar.append($("chat-emoji"));
    //: What stands over the foot of the page is one thing: the line about the model goes under the box it is about.
    bar.parentElement.append($("chat-offline"));
  };

  // --- a new one ----------------------------------------------------------------------------------------------------------
  //: **A new chat opens with a question for each subject**, asked of the note you last wrote there: it shows what can be
  //: asked and what the notebook holds, with nothing to read first. With no notes yet, the app's own starters stand.
  const starts = async (empty) => {
    if (!empty || empty.querySelector(".blend-starts")) return;
    const { notes, due } = await blend.read();
    if (!notes.length || !empty.isConnected || empty.querySelector(".blend-starts")) return;
    const groups = new Map();
    for (const n of notes) groups.set(n.subject, [...(groups.get(n.subject) || []), n]);
    const rows = blend.el("div", "blend-starts");
    rows.setAttribute("role", "group");
    rows.setAttribute("aria-label", "Try asking");
    //: A row is the question it sends, word for word.
    const row = (question, colour) => {
      const b = blend.el("button", "", question);
      b.type = "button";
      if (colour) b.style.setProperty("--subject", colour);
      b.addEventListener("click", () => sendChatMessage(question));
      rows.append(b);
    };
    if (due.length) row("What is due this week?");
    for (const [subject, own] of [...groups].filter(([key]) => key).sort((a, b) => b[1].length - a[1].length).slice(0, 4)) {
      //: The newest with something still to tick is worth asking after; else the subject itself.
      const open = own.slice(-6).reverse().find((n) => /\[ \]/.test(n.text || ""));
      row(open ? `What is left on ${open.name}?` : `What do I know about ${subject}?`, categoryDotColour(subject));
    }
    empty.querySelector(".empty-title").textContent = "What do you need?";
    empty.querySelector(".empty-title").after(rows);
    empty.classList.add("has-starts");
  };

  // --- your chats ---------------------------------------------------------------------------------------------------------
  const chats = () => {
    const side = $("chat-sidebar");
    const look = blend.button("magnifying-glass", "", () => $("chat-sidebar-search").focus(), "ghost small icon-only blend-look");
    look.title = look.ariaLabel = "Search your chats";
    side.querySelector(".sidebar-head-actions").prepend(look);
    const list = $("conversation-list");
    const day = () => {
      for (const li of list.querySelectorAll("li[data-at]")) {
        const meta = li.querySelector(".conv-meta");
        const at = parseServerTime(li.dataset.at);
        const word = at && blend.short(at);
        if (meta && word && meta.textContent !== word) meta.textContent = word;
      }
    };
    blend.watch(list, { childList: true, subtree: true }, day);
    day();
  };

  blend.chat = () => {
    const list = $("chat-messages");
    if (!list || blend.chat.on) return;
    blend.chat.on = true;
    //: As wide as the page must be before notes stand beside an answer (the 53.75rem container in blend.css).
    if (window.AnswerKit) AnswerKit.threadRoom = 860;
    //: "Go to the latest" is offered for a real way down only: a quarter of a window is one turn of the wheel.
    list.slack = innerHeight / 4;
    box();
    chats();
    list.addEventListener("click", asked);
    //: What the next message carries makes the box taller, and a passing word standing over it moves up.
    observeSize(document.querySelector("#tab-chat .chat-dock"), { write: () => toastLift() });
    blend.watch($("note-picker-panel"), { attributes: true, attributeFilter: ["class"] }, () => setTimeout(toastLift, 400)); // once a phone's sheet is away
    blend.watch($("note-picker-list"), { childList: true }, () => tint($("note-picker-list"), ".note-picker-row"));
    //: The bar says the chat's name once the page's own has gone under it.
    let watched = null;
    const said = (on) => ($("chat-title").classList.toggle("is-said", on), blend.shell.named());
    const seen = new IntersectionObserver(([on]) => said(on.isIntersecting), { root: list });
    let soon = 0;
    const all = () => {
      soon = 0;
      const empty = list.querySelector(".chat-empty");
      starts(empty?.matches(".chat-empty-private") ? null : empty);
      const top = name(list);
      if (top !== watched) seen.disconnect(), said(Boolean(top)), top && seen.observe(top);
      watched = top;
      $("chat-main").classList.toggle("is-new", Boolean(empty));
      for (const msg of list.querySelectorAll(":scope > .msg.assistant")) answer(msg);
    };
    const later = () => (soon ||= setTimeout(all, 120));
    blend.watch(list, { childList: true, subtree: true }, later);
    blend.watch($("chat-private-mark"), { attributes: true, attributeFilter: ["hidden"] }, () => blend.shell.named());
    blend.watch($("chat-title"), { childList: true, characterData: true, subtree: true }, later);
    all();
  };
})();
