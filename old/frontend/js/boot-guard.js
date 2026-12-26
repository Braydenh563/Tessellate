// Runs before anything else, and is deliberately the only file that must
// never fail. See the comment on its <script> tag in index.html for why it
// is a file rather than an inline block.
//
// **What it is for.** Reported: "idk if it is just slow but the app is stuck
// on th eloading screen", with a screenshot of the progress bar stalled
// short of the end, and later "the loading issue is only on the pydesktop
// view".
//
// `initAuth()` in app.js already bounds its own `/auth/status` probe at 8s
// and hides the splash on every branch, so it cannot hang *if it runs*. The
// failures this covers are the ones where it never runs at all: a runtime
// error earlier in app.js, a script the CSP refused, or an asset that 404s.
// In every one of those the splash sits at ~90% with its dots animating from
// CSS, which looks exactly like "still loading" and is not.

//: What the splash says when a start goes wrong, and the button beside it.
function bootSplashWords() {
  // **The first failure is written once and stays.** It is the cause; what
  // throws after it is the damage. Writing every one also froze the page
  // (measured 2026-12-22 with app.js blocked): the write is a change under
  // `body`, status-bar.js's observer threw on it, that was an error to write,
  // and the page never answered again, "Try again" included.
  var failed = false;
  function fail(text) {
    var splash = splashShowing();
    if (failed || !splash) return;
    failed = true; // before the write: the write is what brings the next error
    splash.dataset.failed = ""; // no bar still crawling, and no tip, over a stopped start
    write(splash, text);
    offerReload(splash);
  }

  function say(text) {
    var splash = splashShowing();
    if (!failed && splash) write(splash, text);
  }

  function splashShowing() {
    var splash = document.getElementById("boot-splash");
    return splash && !splash.classList.contains("boot-splash-leaving") ? splash : null;
  }

  function write(splash, text) {
    delete document.documentElement.dataset.boot; // the hand-off hides the splash's lines
    splash.removeAttribute("aria-hidden"); // decoration until now; it holds a message and a button from here
    var line = document.getElementById("boot-splash-error");
    if (!line) {
      line = document.createElement("p");
      line.id = "boot-splash-error";
      line.className = "boot-splash-error";
      line.setAttribute("role", "alert");
      splash.appendChild(line);
    }
    line.textContent = text;
  }

  // **A way out, not just a message.** The 12-second notice below has been
  // here a while and it names the one remedy that works in every shell, but
  // it is still an instruction on a dead screen, and the report that prompted
  // this ("it went back to the loading screen and got stuck there") is a case
  // where a plain reload is all that is needed. A button is one click; closing
  // and reopening the app is not.
  function offerReload(splash) {
    if (document.getElementById("boot-splash-reload")) return;
    var button = document.createElement("button");
    button.id = "boot-splash-reload";
    button.type = "button";
    button.className = "boot-splash-reload";
    button.textContent = "Try again";
    button.addEventListener("click", function () {
      // `true` is ignored by modern browsers and harmless; the plain reload is
      // what re-runs boot. Deliberately not `location.href = "/"`, that would
      // discard a deep link the reader may have arrived on.
      location.reload();
    });
    splash.appendChild(button);
  }

  return { fail: fail, say: say, offerReload: offerReload };
}

(function () {
  var words = bootSplashWords();
  var fail = words.fail, say = words.say, offerReload = words.offerReload;

  // **Every failure also goes to the server log.** Asked for directly: "can
  // you make any other erros like what aoppeared on the loading screen appear
  // in the logs as well?? the terminal and logs need to capture everything."
  //
  // The gap was real and had just cost a session: a JavaScript error aborts
  // the rest of the file it is in, so the app can hang with nothing in the
  // terminal, nothing in Settings, Logs, and the only record in a browser
  // console nobody opens: least of all in the desktop shell, which has no
  // obvious way to open one.
  //
  // `keepalive` so a report still leaves even if the page is being torn down
  // as it fires. No token: `/logs/client` sits outside the unlock
  // gate precisely because these failures happen before unlock. Failures
  // here are swallowed: a logger that throws while reporting a crash would
  // replace the message on screen with its own.
  var reported = 0;
  function report(kind, message, source) {
    // A loop that throws on every frame would otherwise post thousands of
    // identical lines and push everything useful out of a 500-record buffer.
    if (reported >= 5) return;
    reported += 1;
    try {
      fetch("/logs/client", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        keepalive: true,
        body: JSON.stringify({
          kind: kind,
          message: String(message || "").slice(0, 2000),
          source: String(source || "").slice(0, 500),
        }),
      }).catch(function () {});
    } catch (ignored) {
      /* reporting must never be the thing that fails */
    }
  }

  // A script error is the likeliest cause and the one worth naming exactly:
  // it is the difference between "my machine is slow" and "this build is
  // broken", and nobody can tell those apart from a progress bar.
  // **No "press Ctrl+Shift+R" here.** Reported immediately after the first
  // version said exactly that: "ctrl shift r hard reload doesnt work as it is
  // a hothey": the desktop shell binds that chord to something else, so the
  // one instruction on a dead screen could not be followed. Restarting the app
  // works in every shell this runs in and fixes the stale-server case below.
  // The ResizeObserver notice is the browser deferring a callback a frame,
  // not a failure (app.js filters it the same way, BENIGN_BROWSER_NOTICE).
  // This listener outlives boot, so without the same test here it posted
  // five "[browser/error]" lines from the notes view (the owner at release).
  // **Not this app's** (the owner's support bundle, 2026-10-11, from Safari
  // on an iPhone: "[browser/csp] blocked style-src-elem: inline
  // (user-script)" twice and "[browser/error] Script error."). Safari names
  // what its extensions and its own page helpers inject "user-script", and
  // a script from another origin fails as a bare "Script error." with no
  // file; this app's scripts are same-origin, so its own errors always say
  // where. Neither is logged, and neither tells anyone the app is broken.
  var FOREIGN_SOURCE = /^(user-script|webkit-masked-url:|(chrome|moz|safari|safari-web|ms-browser)-extension:)/;
  function foreignError(event) {
    return /^Script error\.?$/.test(event.message || "") && !event.filename;
  }
  window.addEventListener("error", function (event) {
    if (/^ResizeObserver loop /.test(event.message || "")) return;
    if (foreignError(event) || FOREIGN_SOURCE.test(event.filename || "")) return;
    report(
      "error",
      event.message,
      event.filename ? event.filename + ":" + event.lineno + ":" + event.colno : ""
    );
    fail(
      "Something failed while starting: " +
        (event.message || "a script error") +
        ". Try again. If it keeps happening, close Tessellate completely, " +
        "start it again, and report this message."
    );
  });

  // A script that does not arrive fires `error` on its own tag and does not
  // bubble, so only a capturing listener hears it. Without this the message
  // named what broke next ("$ is not defined"), not the file that was missing.
  window.addEventListener("error", function (event) {
    var source = event.target && event.target.tagName === "SCRIPT" && event.target.src;
    var splash = document.getElementById("boot-splash");
    if (!source || FOREIGN_SOURCE.test(source) || !splash) return;
    report("error", "a script did not load", source);
    fail(
      "Part of Tessellate did not load (" + source.split("/").pop().split("?")[0] + "). " +
        "Try again. If it keeps happening, close Tessellate completely and start it again."
    );
  }, true);

  // A CSP refusal does not fire `error` with a useful message, and it is the
  // failure mode most likely to leave a completely blank app, so it is
  // reported specifically, with the one thing that actually fixes it.
  document.addEventListener("securitypolicyviolation", function (event) {
    if (FOREIGN_SOURCE.test(event.sourceFile || "") || FOREIGN_SOURCE.test(event.blockedURI || "")) return;
    report(
      "csp",
      "blocked " + (event.violatedDirective || "script-src") + ": " + (event.blockedURI || "inline"),
      event.sourceFile || ""
    );
    fail(
      "The app blocked one of its own scripts (" +
        (event.violatedDirective || "script-src") +
        "). This usually means the Tessellate server is still running from " +
        "before an update. Close Tessellate completely and start it again."
    );
  });

  // An unhandled promise rejection never fires `error`, and every network
  // call in this app is a promise, so the most likely runtime failure after
  // load was the one class going unreported. Not surfaced on the splash: by
  // the time these happen the app is usually up, and a rejected fetch is
  // often already handled by a toast. The log is the right place for it.
  window.addEventListener("unhandledrejection", function (event) {
    var reason = event.reason;
    if (reason && reason.isStale) return;
    report(
      "unhandledrejection",
      (reason && (reason.stack || reason.message)) || String(reason),
      ""
    );
  });

  // Eight seconds, then twelve. `initAuth()` bounds its own /auth/status
  // probe at 8s, so a boot still on screen at that point has already used
  // up the one wait the app plans for: the reader has been looking at a
  // crawling bar with nothing to do about it. This says so and gives them
  // the button, without yet claiming anything is broken, which at eight
  // seconds it may not be. The 12-second notice below still follows and
  // still names the remedy that works in every shell; the two are
  // deliberately different sentences.
  setTimeout(function () {
    var splash = document.getElementById("boot-splash");
    if (!splash || splash.classList.contains("boot-splash-leaving")) return;
    say("Still loading. Give it a moment, or try again.");
    offerReload(splash);
  }, 8000);

  setTimeout(function () {
    say(
      "This is taking longer than it should. Try again, and if it still " +
        "doesn't finish, close Tessellate completely and start it again."
    );
    var splash = document.getElementById("boot-splash");
    if (splash && !splash.classList.contains("boot-splash-leaving")) offerReload(splash);
  }, 12000);
})();
