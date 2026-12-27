// chat-nudge.js: the composer's suggestions: "switch to Agent" and "you have a skill for this". Lazy: loaded by the
// renderChatNudge stand-in in skills.js on the first draft typed (the matching is a heuristic over the draft and the skills).
// Wrapped so its helpers add no globals.

(() => {
// Verbs that only mean something if the assistant can act. Deliberately
// narrow: "write" and "find" are absent because "write me a poem" and "find
// out what X means" are ordinary Ask questions, and a nudge that fires on
// those is noise on most messages.
const AGENT_INTENT_RE = new RegExp(
  "\\b(?:" +
    "delete|remove|archive|rename|merge|de-?duplicate|dedupe|" +
    "tag|untag|re-?tag|link|unlink|organi[sz]e|tidy|clean ?up|sort|categori[sz]e|" +
    "create|make|add|save|append|update|edit|change|move|" +
    "schedule|remind me|set a reminder|" +
    //: "Draft", "outline" and "generate" ask for something written; "fix",
    //: "plan", "format" and "translate" are left out because "how do I
    //: format a date" is a question, not a request to act.
    "draft|outline|generate|" +
    "summari[sz]e (?:my|all|the|every)|go through (?:my|all|the)" +
    ")\\b",
  "i"
);

// A second, independent trigger: things that need the web tool specifically.
const AGENT_WEB_RE = /\b(?:search the web|look (?:this |it )?up online|google|browse to|open (?:this |the )?(?:page|link|url)|https?:\/\/)/i;

// A draft is "a request" only if it also names something in the notebook, or
// is plainly imperative. Without this, "I should probably tag things better"
//, a musing, not an instruction, fires the nudge.
const AGENT_OBJECT_RE = /\b(?:not(?:e|es)|entr(?:y|ies)|tag(?:s|ged)?|document|documents|space|spaces|reminder|reminders|task|tasks|link(?:s|ed)?|my notebook|everything)\b/i;

// Which nudges this draft has been told to stop offering. Reset when the box
// empties or a message is sent, see the input handler at the bottom of this
// file.
const chatNudgeDismissed = new Set();

function looksLikeAnAgentRequest(text) {
  //: A question or a request to be shown only reads, whatever verbs are in it ("which note did I link to the gym one"),
  //: unless it goes on to ask for a change ("find the duplicates and delete them").
  const AGENT_READ_RE = /^\W*(?:(?:so|and|ok|hey)\W+)?(?:what(?:'?s)?|which|when|where|who|why|how|did|does|have|has|is|are|was|were|am|do (?:i|we|you|my)|show|list|find|tell|count)\b/i;
  const AGENT_THEN_RE = /\b(?:and|then)\s+(?:please\s+)?(?:delete|remove|archive|rename|merge|tag|untag|link|unlink|add|create|make|move|sort|tidy|save|update|edit|change)\b/i;
  if (text.trim().length < 8) return false;
  if (AGENT_WEB_RE.test(text)) return true;
  if (AGENT_READ_RE.test(text) && !AGENT_THEN_RE.test(text)) return false;
  return AGENT_INTENT_RE.test(text) && AGENT_OBJECT_RE.test(text);
}

// The skill whose name (or description) the draft is most plainly asking for,
// or null. Scored rather than first-match: with a dozen skills installed, the
// one that shares three words with what you typed is a better guess than
// whichever happens to sort first.
function skillMatchingDraft(text) {
  const haystack = text.toLowerCase();
  if (haystack.trim().length < 8) return null;
  let best = null;
  let bestScore = 0;
  for (const skill of allSkills()) {
    const name = String(skill.name || "");
    if (!name) continue;
    // A name typed out in full is as explicit as it gets, nothing scored
    // word-by-word should be able to beat it.
    let score = haystack.includes(name.toLowerCase()) ? 10 : 0;
    // Words short enough to be incidental ("a", "the", "my", "and") match
    // everything and would make every skill look relevant.
    const words = `${name} ${skill.description || ""}`
      .toLowerCase()
      .split(/[^a-z0-9]+/)
      .filter((w) => w.length > 4);
    const seen = new Set();
    for (const word of words) {
      if (seen.has(word)) continue;
      seen.add(word);
      if (haystack.includes(word)) score += 1;
    }
    if (score > bestScore) {
      bestScore = score;
      best = skill;
    }
  }
  // Two independent words, or the name in full. One shared word is a
  // coincidence on any notebook with more than a few skills.
  return bestScore >= 2 ? best : null;
}

function drawChatNudge() {
  const box = $("chat-nudge");
  if (!box) return;
  const text = $("chat-input")?.value || "";
  box.replaceChildren();

  const offers = [];
  // Mode first: it changes what the message can do at all, so it outranks
  // "there is a saved job for this".
  if (
    !chatNudgeDismissed.has("agent") &&
    !$("tools-toggle")?.checked &&
    looksLikeAnAgentRequest(text)
  ) {
    offers.push({
      kind: "agent",
      icon: "ph:strategy",
      text: "That reads like something to do, not something to answer. Ask mode can't touch your notes.",
      action: "Switch to Agent",
      run: () => setChatMode("agent"),
    });
  }
  //: A skill runs on a model with tools, so the offer waits for both (the
  //: owner: "The ai model isnt running, skills are disabled, and it still
  //: suggests skills").
  if (!chatNudgeDismissed.has("skill") && $("tools-toggle")?.checked && !aiIsOff()) {
    const skill = skillMatchingDraft(text);
    if (skill) {
      offers.push({
        kind: "skill",
        icon: "ph:lightning",
        text: `You have a skill for this: “${skill.name}”.`,
        action: "Run it",
        title: skillSummary(skill),
        run: () => ((renderChatNudge.taken = text.trim()), runSkill(skill)),
      });
    }
  }

  // One at a time. Two stacked nudges above a one-line composer is the dock
  // arguing with you rather than helping.
  const offer = offers[0];
  box.classList.toggle("hidden", !offer);
  if (!offer) return;

  const mark = document.createElement("span");
  mark.className = "chat-nudge-mark";
  setLabel(mark, offer.icon);
  const line = document.createElement("span");
  line.className = "chat-nudge-text";
  line.textContent = offer.text;
  const act = smallButton(offer.action, offer.title || offer.action, () => {
    // Whatever the offer was, taking it ends it, re-offering the switch you
    // just made would be the dock talking to itself.
    chatNudgeDismissed.add(offer.kind);
    drawChatNudge();
    offer.run();
  });
  const dismiss = smallButton("ph:x", "Dismiss this suggestion", () => {
    chatNudgeDismissed.add(offer.kind);
    drawChatNudge();
  });
  dismiss.classList.add("chat-nudge-dismiss");
  box.append(mark, line, act, dismiss);
}

// Cleared when the draft is, a new message is a new question, and the
// suggestion you turned down for the last one should not follow it.
function resetNudge() {
  chatNudgeDismissed.clear();
  drawChatNudge();
}

//: The writing guides a draft fits (L-chat-842), offered under the box beside the nudge; nothing attaches itself
//: (prompt room is the cost). Typing draws both; an emptied box clears the offers and keeps the attached chips.
Object.assign(chatGuides, {
  render(offered = []) {
    const box = $("chat-guide-attachments");
    if (!box) return;
    box.replaceChildren();
    for (const name of chatGuides.attached) {
      box.appendChild(attachmentChip({
        name, icon: "ph-article", facts: "Writing guide", title: `Answers follow the ${name} writing guide`,
        removeTitle: `Stop using the ${name} guide`,
        onRemove: () => {
          chatGuides.attached = chatGuides.attached.filter((n) => n !== name);
          chatGuides.render();
          announce(`The ${name} guide is off.`);
        },
      }));
    }
    for (const name of offered.slice(0, 3 - chatGuides.attached.length)) {
      const offer = smallButton(`ph:article Use the ${name} guide`, `Answer in the form the ${name} writing guide sets`, () => {
        chatGuides.attached = [...chatGuides.attached, name];
        chatGuides.render();
        announce(`The ${name} guide is on until you remove it.`);
      });
      offer.classList.add("chat-guide-offer");
      box.appendChild(offer);
    }
    box.classList.toggle("hidden", !box.children.length);
  },
  async offer(text) {
    if (chatGuides.attached.length >= 3 || !text.trim()) return chatGuides.render();
    const query = new URLSearchParams({ text: text.slice(0, 2000) });
    for (const name of chatGuides.attached) query.append("attached", name);
    const { offer = [] } = await apiJson(`/guides/offer?${query}`, { silent: true }).catch(() => ({}));
    chatGuides.render(offer);
  },
});

renderChatNudge.draw = () => {
  drawChatNudge();
  chatGuides.offer($("chat-input").value);
};
renderChatNudge.reset = () => {
  resetNudge();
  chatGuides.render();
};
})();
