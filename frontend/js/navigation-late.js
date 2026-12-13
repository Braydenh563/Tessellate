// navigation-late.js: functions of navigation.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: A palette command's name in the ledger: its words, without an icon marker.
function usageFeatureName(label) {
  const words = String(label || "").replace(/(^|\s)ph:[\w-]+/g, " ").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  return words ? `cmd:${words.slice(0, 55)}` : "";
}
