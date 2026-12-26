// help-tab.js: loaded at the first "?" opened (menus-help.js), out of the boot scripts.

//: The panel sits at the end of <body>, so Tab past its end left the page with the card still open: it closes
//: instead, and Tab carries on from its '?' (Shift+Tab stops on the '?').
wireHelpPopover.tab = function leaveByTab(event, entry) {
  if (event.key !== "Tab" || event.defaultPrevented) return;
  const { panel } = entry;
  const stops = [...panel.querySelectorAll("a,button:enabled,input,select,textarea,summary,[tabindex]")].filter(
    (node) => node.tabIndex >= 0 && node.checkVisibility(),
  );
  const at = document.activeElement;
  if (event.shiftKey ? at !== panel && at !== stops[0] : at !== (stops.at(-1) || panel)) return;
  if (event.shiftKey) event.preventDefault();
  entry.close();
};
