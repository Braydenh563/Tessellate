// chat-attach-late.js: functions of chat-attach.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: A badge whose text is a note's own words: `label` in `setLabel`'s grammar,
//: `md` rendered rather than printed (INBOX 35/40). The chip's CSS width does
//: the cutting, between whole rendered characters; only a pathological length
//: (over `length * 4`) falls back to a plain character cut.
function setNoteLabel(el, label, md, length = 40) {
  const text = String(label ?? "");
  const match = PH_LABEL.exec(text);
  const prefix = (match ? text.slice(match[0].length) : text).trim();
  const flat = flattenNoteMarkdown(md) || "(empty note)";
  const generousBudget = length * 4;
  const plain = plainText(flat) || "(empty note)";
  const holder = document.createElement("span");
  if (plain.length > generousBudget) {
    holder.textContent = `${plain.slice(0, generousBudget - 1)}…`;
  } else {
    // `compact`, so an image becomes its alt text rather than a thumbnail
    // inside a chip; `dismissible: false` for the same reason, there is no
    // room for a remove affordance on a badge.
    renderInlineMarkdown(holder, flat, null, true, { dismissible: false });
  }
  el.replaceChildren();
  if (match) {
    const icon = document.createElement("i");
    icon.className = `ph ph-${match[1]} ph-lead`;
    icon.setAttribute("aria-hidden", "true");
    holder.className = "ph-text";
    el.append(icon);
  }
  // Its own element now, not text prepended into `holder` (chat-b.md item
  // 2): the two need to survive a chip's ellipsis differently. The ordinal
  // ("1.") has to stay fully visible always, or a truncated "5. Some not…"
  // reads as "some note starting with 5", not "note five"; `flex-shrink: 0`
  // on `.note-label-prefix` is what the CSS side of that is. `holder` keeps
  // the `.ph-text` class and stays the ellipsis target every existing
  // per-chip rule (`.answer-related-chip > .ph-text` and its siblings) is
  // already keyed on, so the prefix element is additive, not a rename.
  if (prefix) {
    const prefixEl = document.createElement("span");
    prefixEl.className = "note-label-prefix";
    prefixEl.textContent = prefix;
    el.append(prefixEl);
  }
  if (match) el.append(holder);
  else el.append(...holder.childNodes);
  return el;
}

//: Chat's and Ask's trail; `open(i)` is a press on the i-th question.
function followupTrail(questions, open) {
  const nav = document.createElement("nav");
  nav.className = "chat-trail";
  nav.setAttribute("aria-label", "This question followed on from");
  const head = document.createElement("span");
  head.className = "chat-trail-head";
  setLabel(head, "ph:arrow-bend-down-right Follow-up of");
  const list = document.createElement("ol");
  list.className = "chat-trail-list";
  questions.forEach((text, i) => {
    const item = document.createElement("li");
    const link = document.createElement("button");
    link.type = "button";
    link.className = "link-button chat-trail-link";
    link.textContent = text;
    link.title = text;
    link.addEventListener("click", () => open(i, link));
    item.appendChild(link);
    list.appendChild(item);
  });
  nav.append(head, list);
  return nav;
}
