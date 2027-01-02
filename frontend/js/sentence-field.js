// sentence-field.js: the keys of a field for a sentence, fetched as soon as the app starts (page-ahead.js).

//: **A field for a sentence** (the owner, 2026-12-27: "what if they need to be multiline or larger amounts of text are
//: entered?"). `textarea.sentence` is one line beside its neighbours and grows with its words (01-forms-settings.css);
//: to the keyboard it is the one-line field it was: Enter does what the field does. With `data-lines` Shift+Enter is a
//: new line; without it (a name, a rule, a description) the words stay one line, a pasted line break a space.
window.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || !event.shiftKey || !event.target.matches?.("textarea.sentence")) return;
  event.stopImmediatePropagation();
  if (!("lines" in event.target.dataset)) event.preventDefault();
}, true);
window.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing || event.defaultPrevented || !event.target.matches?.("textarea.sentence")) return;
  event.preventDefault();
  const form = event.target.form;
  if (form && !event.repeat && !form.querySelector("[type=submit]:disabled")) form.requestSubmit();
});
document.addEventListener("beforeinput", (event) => {
  const said = event.data ?? event.dataTransfer?.getData("text/plain");
  if (!said?.includes("\n") || !event.target.matches?.("textarea.sentence:not([data-lines])")) return;
  event.preventDefault();
  document.execCommand("insertText", false, said.trim().replace(/\s*\n\s*/g, " "));
});
