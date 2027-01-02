// capture-env.js: what the Quick note's own save (quick-note.js) and the sealing of a private draft (held-files.js,
// kept-words.js) ask the app for, answered for the quick capture window (capture.html), which loads none of the app.
// After desk-env.js, which answers the rest; before those three. On `window`, not declared, for desk-env.js's reason.
(() => {
  //: The window's one kind of request: signed in, in the space open in the app.
  const call = (path, method = "GET", body = null, headers = {}) =>
    fetch(path, {
      method,
      headers: { "Content-Type": "application/json", "X-Auth-Token": prefs.get("token", ""), "X-Workspace-ID": activeSpaceId(), ...namesHeader(), ...headers },
      ...(body ? { body } : {}),
    });

  //: As app.js's: a refusal throws with its `status`, and a server that is gone throws `fetch`'s own TypeError, which
  //: is what tells quick-note.js to hold the note.
  const apiJson = async (path, { method, body, headers } = {}) => {
    const response = await call(path, method, body, headers);
    const answer = await response.json().catch(() => ({}));
    if (response.ok) return answer;
    throw Object.assign(new Error((typeof answer.detail === "string" && answer.detail) || "Couldn't save that note."), { status: response.status, code: answer.code });
  };

  Object.assign(window, {
    $: (id) => document.getElementById(id),
    apiJson,
    captureCall: call,
    //: No token, so this window never sends what waits: the app's window does (quick-note.js), and one sender is enough.
    authToken: () => "",
    ensureModule: async (name) => name === "heldFiles", // loaded with the page
    rewriteStagedUrls: (text) => text, // no pictures here
    toast: (text, bad) => captureStatus(text, bad === true),
    captureStatus(text, bad = false) {
      $("capture-status").textContent = text;
      $("capture-status").classList.toggle("error", bad);
    },
  });
})();
