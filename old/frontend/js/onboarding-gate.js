// onboarding-gate.js: the decision to open the welcome or offer the tour, and the tour button guard.
// Split out of settings-wiring.js (L624): plain top-level functions in the shared global scope, called at run time only; the one load-time call is onDomReady (lazy-entries.js, above).

// --- first-run onboarding tour (learnability) -------------------------------
//: The welcome card itself (its slides, setup check and buttons) is in
//: onboarding.js, loaded on first use; this file keeps the decision to open it.

// Show the welcome once, after the app is unlocked and running.
//
//: An install that has already been through the welcome (`onboardingDone` is
//: set) is not shown it again, and is not shown the tour uninvited either: a
//: card that takes over the screen of somebody who has been using the app for
//: months is the "trapped" failure the tour is written to avoid. It is offered
//: once instead, in a toast with an action, which is the app's existing recipe
//: for "here is something, and here is the one press that takes it". Declining
//: it is silent and permanent: the offer writes `tourDone` either way, so this
//: runs at most once per notebook.
function maybeShowOnboarding() {
  if (!prefs.get("onboardingDone", null)) {
    openOnboarding();
    return;
  }
  if (prefs.get("tourDone", null)) return;
  if (typeof openTour !== "function") return;
  if (typeof TOUR_ENABLED !== "undefined" && !TOUR_ENABLED) return;
  prefs.set("tourDone", "1");
  toastAction("There is a guided tour of Tessellate now.", "Take the tour", () => {
    openTour("basics");
  });
}

//: The third door into the tour, and it was the one missing the guard (the owner,
//: 2026-09-21: "the take the tour again button in the about settings page
//: isnt disabled"). Same flag, same words as the replay strip's buttons.
//: **After the page has loaded, not now.** `TOUR_ENABLED` is a `const` in
//: tour.js, the last script on the page; at this line that binding does not
//: exist yet, `typeof` says "undefined", and the block below never ran once
//: while it sat here bare: the button stayed live with the flag off, and
//: nothing threw to say so (`tests/test_frontend_load_order.py`, the typeof
//: guard test). `DOMContentLoaded` fires after every classic script has run.
onDomReady(() => {
  if (typeof TOUR_ENABLED !== "undefined" && !TOUR_ENABLED) {
    const aboutTour = $("about-take-tour");
    if (aboutTour) {
      aboutTour.disabled = true;
      aboutTour.title = "The guided tour is turned off";
      aboutTour.setAttribute("aria-description", "The guided tour is being fixed and is turned off for now.");
      aboutTour.setAttribute("aria-label", aboutTour.title);
    }
  }
});
