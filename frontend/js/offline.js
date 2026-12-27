// The offline page's one control (offline.html, shown by sw.js when the
// server cannot be reached). Retry loads the page the person was on: the
// worker shows this page at the address that failed, so a reload there asks
// the server again (and keeps a share target's query). Opened directly at
// /offline.html it has no such address, so it goes to the app.
(() => {
  const retry = document.getElementById("offline-retry");
  if (!retry) return;
  const load = () => {
    if (location.pathname === "/offline.html") location.assign("/");
    else location.reload();
  };
  retry.addEventListener("click", load);

  //: Starting Tessellate should be enough: ask on a timer, slower the longer it is down, and at once when the
  //: machine says the network is back. A hidden page does not ask. The cap is 8 s, so a start is seen soon after.
  let wait = 1500;
  let asking = false;
  let timer = null;
  //: One timer at a time: an `online` event moves the next ask up, it never starts a second chain.
  const schedule = (ms) => {
    clearTimeout(timer);
    timer = setTimeout(check, ms);
  };
  const check = async () => {
    if (asking) return;
    asking = true;
    try {
      //: A server that accepts and never answers must not end the asking.
      const ask = { cache: "no-store", signal: AbortSignal.timeout(5000) };
      if (document.visibilityState !== "hidden" && (await fetch("/health", ask)).ok) return load();
    } catch { /* still down */ } finally { asking = false; }
    wait = Math.min(wait * 1.5, 8000);
    schedule(wait);
  };
  schedule(wait);
  window.addEventListener("online", () => { wait = 1500; schedule(0); });
})();
