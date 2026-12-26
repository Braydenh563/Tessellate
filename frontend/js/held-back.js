// Controls that are not for this page: another device's, or Docker's own computer (L-general-7807, L-general-9202).
// Fetched by `markOtherDevice` (skills-boot.js) only there, so callers ask `window.whyHeldBack?.()`: absent is "not held back".

//: DESIGN.md, "A control that acts on the computer Tessellate runs on": on
//: another device, each `[data-this-computer]` block gets one note line and
//: dimmed controls, `="hide"` is hidden, and a press toasts the note instead
//: of asking the server for a 403. Help toggles inside still work. In Docker the
//: computer's own browser is held back from the `="runs"` ones alone.

//: The words the server refuses with (`api/this_computer.py` REFUSAL and CONTAINER_REFUSAL), shown
//: before the press rather than after it. tests/test_ui_recipes.py holds them equal.
const THIS_COMPUTER_ONLY = "Not available on this device. Do it on the computer Tessellate runs on.";

//: Why a control (`runs`: one that runs a program or opens a window) is not for this page, or "".
function whyHeldBack(runs) {
  const from = document.documentElement.dataset.otherDevice;
  if (from === "1") return THIS_COMPUTER_ONLY;
  return from && runs ? "Not available in Docker. It runs a program or opens a window, and the app is inside a container." : "";
}

//: The note over each held back block in `root`: the page once the answer is in, then each surface as it is built.
function markHeldBack(root) {
  if (!whyHeldBack(true)) return;
  for (const block of root.querySelectorAll("[data-this-computer]:not([data-this-computer='hide'])")) {
    const why = whyHeldBack(block.dataset.thisComputer === "runs");
    if (!why || block.closest("[data-held-back]")) continue;
    block.dataset.heldBack = "1";
    const note = document.createElement("p");
    note.className = "muted small this-computer-note";
    note.textContent = why;
    if (block.tagName === "SECTION") block.prepend(note);
    else block.before(note);
  }
}

function refuseOnOtherDevice(event) {
  const target = event.target instanceof Element ? event.target : null;
  const control = target?.closest("button, input, select, textarea, label, a");
  const block = control?.closest("[data-this-computer]");
  const why = block && whyHeldBack(block.dataset.thisComputer === "runs");
  if (!why || control.closest("[data-help-for], .help-body, summary")) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  toast(why, "info");
}

document.addEventListener("click", refuseOnOtherDevice, true);
document.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") refuseOnOtherDevice(event);
}, true);
