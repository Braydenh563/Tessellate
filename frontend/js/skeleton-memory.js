// skeleton-memory.js: what a list showed, measured a second after its rows are drawn, so the next visit's placeholders
// stand in the same boxes (`showSkeletons`, notes-list-view.js). Out of notes-list-load.js for the boot gzip budget.

//: The lists remembered: every list the app has, in a few ways of being drawn.
const SKELETONS_KEPT = 80;

function skeletonRemember(container) {
  if (!container.isConnected) return; //: a stand-in list (the Timeline's) is gone with its rows: nothing to watch
  //: Filled while its page is put away (the chats, at the opening): measured when it is first on screen.
  if (!container.getClientRects().length) {
    const later = {
      read: () => container.offsetHeight,
      write(height) {
        if (!height) return;
        observeSize.stop(container, later);
        setTimeout(skeletonRemember, 200, container);
      },
    };
    return void observeSize(container, later);
  }
  //: Rows run down the page, so the walk stops at the first one below the fold: every row read the whole list's layout (INBOX 1426 L6).
  const shown = [];
  for (const el of container.children) {
    if (el.matches(".skeleton, .empty-state")) continue;
    if (el.getBoundingClientRect().top >= innerHeight) break;
    skeletonRemember.boxes(el, shown);
  }
  const seen = prefs.json("skeleton-seen", {});
  const keep = (what) => {
    const at = skeletonPlace.at(container);
    delete seen[at]; //: put back last, so the first ones are the ones not drawn for longest: a window dragged through its widths left a list a width
    seen[at] = what;
    for (const old of Object.keys(seen).slice(0, -SKELETONS_KEPT)) delete seen[old];
    prefs.setJSON("skeleton-seen", seen);
  };
  if (!shown.length) {
    //: Nothing here, and it says so: the next visit in this space gets no placeholders for rows that are not coming.
    if (!container.parentElement?.querySelector(".empty-state:not(.hidden, .is-failed)")) return;
    const was = seen[skeletonPlace.at(container)] || [];
    was[3] = activeSpaceId();
    return keep(was);
  }
  //: From where the list begins unscrolled (the Timeline opens scrolled to today), and how far down its page that is:
  //: what arrives above a list with its rows (a row of chips) puts the rows lower.
  const box = container.getBoundingClientRect();
  const top = box.top + skeletonPlace.scrolled(container) + container.clientTop;
  const left = box.left + container.clientLeft;
  const inList = (r) => [r.left - left, Math.max(0, r.top - top), r.width, r.bottom - Math.max(top, r.top)].map(Math.round);
  const at = shown.slice(0, 30).map(inList).filter(([, , , height]) => height > 0);
  //: Less a notice said once over the list ("Notifications are blocked"): counted, the next visit's rows waited 55px low
  //: for one that never came (L-general-10720).
  const said = [...container.parentElement.children].find((el) => el.matches(".notice") && el.offsetHeight);
  const notice = said ? said.offsetHeight + parseFloat(getComputedStyle(said).marginTop) + parseFloat(getComputedStyle(said).marginBottom) : 0;
  keep([at.length, at, Math.round(skeletonPlace.lead(container) - notice)]);
  //: A picture still coming is not yet its tile's height: measured again when it is in.
  if ([...container.querySelectorAll("img")].some((img) => !img.complete && img.getBoundingClientRect().top < innerHeight)) {
    container.addEventListener("load", () => setTimeout(skeletonRemember, 200, container), { capture: true, once: true });
  }
}

//: What one child of a list shows: itself, or, where it paints nothing and is a wrapper (a day, a group, a grid in
//: columns), the cards in it.
skeletonRemember.boxes = (el, into) => {
  const rect = el.getBoundingClientRect();
  if (!rect.height || rect.bottom <= 0 || rect.top >= innerHeight) return;
  const painted = (node) => {
    const look = getComputedStyle(node);
    return look.backgroundColor !== "rgba(0, 0, 0, 0)" || look.boxShadow !== "none" || parseFloat(look.borderTopWidth) > 0;
  };
  const tall = rect.height > 300; //: a wrapper this tall holds cards of any width
  const cards = painted(el) ? [] : [...el.querySelectorAll(":scope > *, :scope > * > *")].filter((c) =>
    (c.offsetWidth >= rect.width * 0.9 || (tall && c.offsetWidth > 48)) && c.offsetHeight > 24 && painted(c));
  if (cards.length < (tall ? 1 : 2)) return void into.push(rect); //: one card in a short box is a part of it (a picture over its name)
  //: Its heading stands too, and a card inside a card is the one card.
  const first = cards[0].getBoundingClientRect().top;
  if (first - rect.top >= 8) into.push({ left: rect.left, top: rect.top, width: rect.width, bottom: first });
  for (const card of cards) {
    const box = card.getBoundingClientRect();
    if (!cards.includes(card.parentElement) && box.top < innerHeight) into.push(box);
  }
};
