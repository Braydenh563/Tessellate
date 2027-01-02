// update-dialogs.js: the update check, applying an update, and the two
// update bar and the "was updated" dialog. Moved out of settings-panes.js on 2026-10-05 (the
// boot-script gzip budget, ratchet in tests/test_static_compression.py): the
// check runs from Settings' "Check for updates" button and, only for someone who
// turned it on, once at startup; the dialogs open from those and from the
// source-checkout notice. Loaded on first use by `LAZY_MODULES.updates`
// (app.js), whose stand-ins for `checkForUpdate`, `applyUpdateNow` and
// `showSourceUpdatedDialog` fetch this file and then call the real one. All
// three are `async` or read by nobody (callers `await` the result), so the
// stand-in's promise is the shape they already return.
// `checkForSourceUpdateNotice` stays in settings-panes.js: it runs on every
// start, and the common answer (nothing was updated) needs none of this.

// Shared by the "Check for updates" button and the silent startup check. `silent`
// suppresses the status-line text and the toast for the common "you're on
// the latest version" outcome: the startup check should only ever speak up
// when there's actually something to say.
async function checkForUpdate(silent = false) {
  //: The silent startup check reads Settings' elements only when Settings is already built: `$` builds the whole Settings surface for an id it cannot find (195 ms at 4x on boot, L-ui-modernisation-319). About's open applies `checkForUpdate.last`.
  const get = silent ? (id) => document.getElementById(id) : $;
  const status = get("update-check-status");
  const applyBtn = get("update-apply-now");
  if (!silent && status) setLabel(status, "ph:spin Checking…");
  let result;
  try {
    // A click on Check for updates is the person asking for this one
    // request, so the server does not refuse it with the switch off.
    result = await apiJson(silent ? "/update/check" : "/update/check?manual=1", { silent: true });
  } catch (error) {
    if (!silent && status) status.textContent = "Couldn't check for updates.";
    return;
  }
  if (!result || !result.checked) {
    if (!silent && status) {
      //: The server's own sentence when it wrote one. It knows which of
      //: "offline", "no release published yet" and "rate-limited" happened,
      //: and all three used to be printed here as the first: reported with a
      //: screenshot of "Couldn't reach GitHub" on a machine that was online,
      //: which it was, and had nothing to update to.
      status.textContent =
        result && result.reason === "disabled"
          ? "Turn on “Check GitHub for a newer version” above, then try again."
          : (result && result.message) || "Couldn't reach GitHub to check for updates.";
    }
    applyBtn?.classList.add("hidden");
    return;
  }
  // Settings -> About's own fallback for "or they can manually do it in the
  // settings", same button, same apiJson('/update/apply') call the
  // post-login dialog's "Update automatically" makes.
  checkForUpdate.last = result;
  applyBtn?.classList.toggle("hidden", !(result.update_available && result.can_auto_apply));
  if (result.update_available) {
    //: Section 21 row 13: how big the download is, before it is asked for.
    const size = result.asset && result.asset.size ? `, a ${formatFileSize(result.asset.size)} download` : "";
    const msg = `Version ${result.latest} is available (you have ${result.current})${size}.`;
    if (status) status.textContent = msg;
    // INBOX 1440: the startup check shows a closable bar, once per version
    // (the seen key), unless the person turned the bar off in Settings. It
    // never installs anything: the bar's Update button is the press.
    if (silent) {
      if (prefsCache?.show_update_bar !== false && prefs.get(UPDATE_SEEN_KEY, null) !== result.latest) showUpdateBar(result);
    } else {
      toast(msg);
    }
  } else if (!silent && status) {
    status.textContent = `You're on the latest version (${result.current}).`;
  }
}

//: **Ask once** (the owner, 2026-10-05, WORLD_CLASS_PLAN 12 "Decisions
//: made"): the first start asks whether to check for updates by itself, and
//: until the answer is in nothing about updating touches the network.
//: Closing the question is "no", the answer that touches nothing; Settings,
//: About holds the switch and the Check for updates button either way.
//: start.sh may already have asked in the terminal, and then this never runs.
//: A notice under the top bar, not a dialog: the dialog sat over a draft a reload
//: had brought back, and stopped the second start until it was answered (a
//: tester, 2026-12-27). True or false as pressed; undefined when hidden or
//: already answered, which stores nothing.
const UPDATE_ASK_HIDDEN_KEY = "update-ask-hidden";

async function updateChoiceNotice() {
  try {
    if (sessionStorage.getItem(UPDATE_ASK_HIDDEN_KEY)) return undefined;
  } catch {}
  await lazyScript("/css/update-bar-lazy.css");
  //: Locked and unlocked with it unanswered: the one already up is the question.
  if (updateChoiceNotice.up?.isConnected) return undefined;
  return new Promise((resolve) => {
    const bar = document.createElement("div");
    bar.id = "update-ask";
    updateChoiceNotice.up = bar;
    bar.className = "notice update-bar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "Check for updates automatically?");
    const icon = document.createElement("span");
    setLabel(icon, "ph:arrow-circle-up");
    const text = document.createElement("span");
    text.className = "update-bar-text";
    text.textContent = "Check for updates automatically? Nothing about your notes is sent. You can change this in Settings, About.";
    const done = (answer) => {
      bar.remove();
      //: Answered in Settings while it was up: that answer stands.
      resolve(prefsCache?.update_choice_made !== false ? undefined : answer);
    };
    const yes = smallButton("Check automatically", "Look for a newer version each time Tessellate starts", () => done(true), false);
    const no = smallButton("Don't check", "Do not look by itself", () => done(false));
    const hide = document.createElement("button");
    hide.type = "button";
    hide.className = "ghost small icon-only";
    hide.setAttribute("data-dismiss", "notice");
    hide.title = "Ask next time";
    hide.setAttribute("aria-label", "Ask next time");
    setLabel(hide, "ph:x");
    hide.addEventListener("click", () => {
      try {
        sessionStorage.setItem(UPDATE_ASK_HIDDEN_KEY, "1");
      } catch {}
      done(undefined);
    });
    bar.append(icon, text, yes, no, hide);
    document.querySelector("#top-bar").after(bar);
  });
}

async function askUpdateChoiceOnce() {
  //: Never beside the welcome or the tour it hands on to: it waits for its turn,
  //: last in `FIRST_RUN_ORDER` (onboarding.js), and gives the turn straight
  //: back, so a question nobody answers holds nothing else up.
  //: Answered while it waited (another tab, or Settings, About): never asked
  //: twice; `undefined` stores nothing below.
  const ask = () => prefsCache?.update_choice_made !== false ? Promise.resolve(undefined) : updateChoiceNotice();
  await ensureModule("onboarding").catch(() => {});
  if (typeof firstRun !== "undefined" && firstRun.fresh) return;
  if (typeof firstRunTurn === "function") await firstRunTurn(async () => {}, "updates");
  const yes = await ask();
  //: Hidden answers undefined (not a "no"): nothing stored, asked again next
  //: start (X12).
  if (yes === undefined) return;
  try {
    const saved = await apiJson("/update/choice", { method: "POST", body: JSON.stringify({ check: Boolean(yes) }) });
    if (prefsCache) Object.assign(prefsCache, saved);
    if ($("pref-update-check")) $("pref-update-check").checked = Boolean(saved.update_check_enabled);
    if ($("pref-auto-update")) $("pref-auto-update").checked = Boolean(saved.auto_update_enabled);
  } catch (error) {
    toast(error.message || voiceLine("failed", "save that answer"), true);
    return;
  }
  if (yes) await checkForUpdate(true);
}

//: The last version this profile was already told about, so the update bar
//: shows once per newly-available release rather than every login
//: for as long as the user hasn't updated.
const UPDATE_SEEN_KEY = "update-seen-version";

// Shared by the update bar's Update button and Settings ->
// About's manual one: asked for directly: "either by the message popping
// up the next time they load up the app and are connected to the internet,
// and/or they can manually do it in the settings." `onProgress(state)` is
// called on every poll (`{step, done_bytes, total_bytes}` from
// GET /update/apply/status) so each caller can render it its own way; the
// promise resolves `true` on outcome "launched" and `false` on "failed", 
// never rejects, since a failed apply is exactly the case both callers have
// to handle gracefully (offline, GitHub unreachable, no asset), not an
// exception to propagate.
//: `older` is only ever sent by Settings' list, for a release the person picked by its number.
async function applyUpdateNow(onProgress, tag = null, older = false) {
  const url = tag ? `/update/apply?tag=${encodeURIComponent(tag)}${older ? "&older=true" : ""}` : "/update/apply";
  const start = await apiJson(url, { method: "POST" }).catch((error) => {
    onProgress?.({ step: error.message, failed: true });
    return null;
  });
  if (!start) return false;
  //: A transient miss mid-poll is not a failure, but ten in a row (7 s with
  //: no answer) is: the loop ends rather than spinning forever (X12).
  for (let misses = 0; misses < 10; ) {
    await new Promise((resolve) => setTimeout(resolve, 700));
    const state = await apiJson("/update/apply/status", { silent: true }).catch(() => null);
    if (!state) {
      misses += 1;
      continue;
    }
    misses = 0;
    onProgress?.(state);
    if (state.outcome === "launched") return true;
    if (state.outcome === "failed") return false;
    if (!state.running) return false; // shouldn't happen, but never loop forever
  }
  onProgress?.({ step: "The update stopped answering. Try again from Settings, About.", failed: true });
  return false;
}

async function showUpdateBar(result) {
  //: Its own sheet, loaded here and awaited, so the bar never paints unstyled.
  await lazyScript("/css/update-bar-lazy.css");
  document.querySelector(".update-bar")?.remove();
  const bar = document.createElement("div");
  bar.id = "update-bar";
  bar.className = "notice update-bar";
  bar.setAttribute("role", "region");
  bar.setAttribute("aria-label", "Update available");
  const icon = document.createElement("span");
  setLabel(icon, "ph:arrow-circle-up");
  // role="status": progress and failures are spoken as they change.
  const text = document.createElement("span");
  text.className = "update-bar-text";
  text.setAttribute("role", "status");
  text.textContent = `Tessellate ${result.latest} is available.`;

  const close = () => {
    bar.remove();
    prefs.set(UPDATE_SEEN_KEY, result.latest);
  };
  // The intentional press. Where this build cannot install itself, the same
  // button opens the release page instead.
  const update = smallButton("Update", result.can_auto_apply ? "Download and install the update" : "Open the release page", async () => {
    if (!result.can_auto_apply) {
      window.open(result.url, "_blank", "noopener");
      return;
    }
    update.disabled = true;
    const ok = await applyUpdateNow((state) => {
      text.textContent = state.total_bytes
        ? `${state.step} (${Math.round((state.done_bytes / state.total_bytes) * 100)}%)`
        : state.step;
    }, result.apply_tag);
    // A failed apply keeps the bar and re-enables the button to retry. On
    // success the app exits itself shortly after (routes_update.py).
    if (!ok) {
      update.disabled = false;
      toast(text.textContent || voiceLine("failed", "apply the update"), true, { action: ["Try again", () => update.click()] });
    }
  }, false);
  // Closable notice recipe (DESIGN.md): the icon-only ghost button is the last child.
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "ghost small icon-only";
  dismiss.setAttribute("data-dismiss", "notice");
  dismiss.title = "Hide this until the next version";
  dismiss.setAttribute("aria-label", "Hide this until the next version");
  setLabel(dismiss, "ph:x");
  dismiss.addEventListener("click", close);
  bar.append(icon, text, update, dismiss);
  document.querySelector("#top-bar").after(bar);
}

function showSourceUpdatedDialog(result) {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay confirm-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", "Tessellate was updated");

  const card = document.createElement("div");
  card.className = "card modal-card confirm-card";
  const heading = document.createElement("h3");
  heading.textContent = "Tessellate was updated";
  const text = document.createElement("p");
  text.className = "confirm-text";
  text.textContent = result.from
    ? `This is version ${result.to}. You had ${result.from}.`
    : `This is version ${result.to}.`;
  const row = document.createElement("div");
  row.className = "row confirm-actions";

  const { close, open } = dialogLife(overlay);
  const dismiss = () => close();
  const ok = smallButton("Got it", "Got it", dismiss, false);
  const news = smallButton("What's new", "What changed in each version", () => {
    dismiss();
    revealFeature("whats-new");
  });
  row.append(news, ok);

  card.append(heading, text, row);
  overlay.appendChild(card);
  open();
  ok.focus();
}
