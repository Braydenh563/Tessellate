// mac-chords.js: the keys no one can change, as a Mac writes them. Loaded only on a Mac (spaces-find.js).
//
//: A chord the app typed ("Ctrl+Z") is rewritten where the app says it (titles, menus, notices, key caps, hints),
//: whoever builds the element, so no call site has to remember. A person's own writing is never touched.
//: core/shortcut_keys.py does the same to the help text.
(() => {
  prefs.chordsIn = (text) =>
    text.replace(/Ctrl\/Cmd|Cmd\/Ctrl/g, "Ctrl").replace(/\b(?:(?:Ctrl|Alt|Shift)\+)+(?:Arrow\w+|Enter|[^\s+),;])|\bCtrl\b/g, chordLabel);
  if (!globalThis.document) return;
  const theirs = "[contenteditable], .cm-editor, textarea, .note-body, .chat-bubble, .wb-item";
  const words = "kbd, .toast, [role=menu], [role=status], .hint, .field-hint, .shortcut-list";
  const names = ["title", "aria-label", "placeholder"];
  const typed = /Ctrl|Alt\+|Shift\+/;
  const attribute = (el, name) => {
    const was = el.getAttribute(name);
    if (was && typed.test(was) && !el.closest(theirs)) el.setAttribute(name, prefs.chordsIn(was));
  };
  const text = (node) => {
    const el = node.parentElement;
    if (!el || !typed.test(node.data) || el.closest(theirs) || !el.closest(words)) return;
    node.data = prefs.chordsIn(node.data);
  };
  const tree = (node) => {
    if (node.nodeType === Node.TEXT_NODE) return text(node);
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    for (const el of [node, ...node.querySelectorAll("[title], [aria-label], [placeholder]")]) names.forEach((name) => attribute(el, name));
    const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) text(walk.currentNode);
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
