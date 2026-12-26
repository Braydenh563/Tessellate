// mac-chords.js: the keys no one can change, as a Mac writes them. Loaded only on a Mac (spaces-find.js).
//
//: A chord the app typed ("Ctrl+Z") is rewritten where the app says it (titles, menus, notices, key caps, hints),
//: whoever builds the element, so no call site has to remember. A person's own writing is never touched.
//: core/shortcut_keys.py does the same to the help text.
(() => {
  prefs.chordsIn = (text, theirWords = "") =>
    text
      .replace(/Ctrl\/Cmd|Cmd\/Ctrl/g, "Ctrl")
      .replace(/\b(?:(?:Ctrl|Alt|Shift)\+)+(?:\w+|[^\s\w)])|\bCtrl\b/g, (keys) => (theirWords.includes(keys) ? keys : chordLabel(keys)));
  if (!globalThis.document) return;
  const theirs = "[contenteditable], .cm-editor, textarea, .entry-content, .msg-body, .rendered, .wb-card-content, .wb-object";
  const words = "kbd, .toast, [role=menu], [role=status], .hint, .field-hint, .help-body, .web-clip-steps, .shortcut-list";
  const names = ["title", "aria-label", "aria-description", "placeholder"];
  const typed = /Ctrl|Alt\+|Shift\+/;
  const attribute = (el, name) => {
    const was = el.getAttribute(name);
    if (!was || !typed.test(was) || el.closest(theirs)) return;
    //: Only a real change is written: an identical write wakes the observer again, for ever.
    //: A tooltip can hold a note's title ("Edit this note: Press Ctrl+Z"). The app's own text beside it is
    //: rewritten first (`tree`), so a chord still standing in the card's text is the person's, and stays.
    const now = prefs.chordsIn(was, (el.closest("article, li, tr") ?? el.parentElement ?? el).textContent);
    if (now !== was) el.setAttribute(name, now);
  };
  const text = (node) => {
    const el = node.parentElement;
    const alone = el?.localName === "kbd" && SHORTCUT_MAC_SYMBOLS[node.data];
    if (!el || !(alone || typed.test(node.data)) || el.closest(theirs) || !el.closest(words)) return;
    const now = alone || prefs.chordsIn(node.data);
    if (now !== node.data) node.data = now;
  };
  const tree = (node) => {
    if (node.nodeType === Node.TEXT_NODE) return text(node);
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) text(walk.currentNode);
    for (const el of [node, ...node.querySelectorAll("[title], [aria-label], [aria-description], [placeholder]")]) names.forEach((name) => attribute(el, name));
  };
  tree(document.body);
  new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.type === "childList") change.addedNodes.forEach(tree);
      else if (change.type === "characterData") text(change.target);
      else attribute(change.target, change.attributeName);
    }
  }).observe(document.body, { subtree: true, childList: true, characterData: true, attributeFilter: names });
})();
