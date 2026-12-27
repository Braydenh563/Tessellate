// blend-parity.js [width]: every control the ordinary look shows, page by page, is in the new design too, or design/blend/moved.json
// says where it went and a press or three from its page finds it there (L-ui-modernisation-8511). BASE and SCRATCH as lib.js wants;
// ONLY=part of a key walks those alone.
const { boot } = require("./lib.js");
const moved = require("../../design/blend/moved.json");
const W = Number(process.argv[2]) || 1366;
const phone = W < 600;
const PAGES = ["dashboard", "notes", "library", "reminders", "timeline", "graph", "chat"];
const ROWS = ".entry-list > li, .library-grid, .timeline-row, .timeline-day, #conversation-list, .chat-empty, #reminder-list > li, .dash-widget li, .dash-widget-body, .recent, svg, .toast, #graph-legend li";

//: In the page: what can be pressed or filled in, and its name.
const install = () => {
  window.parity = {
    //: A search that is only its glass until it is wanted is there: the glass is its own field's.
    seen: (e) => [e, e.closest(".search-field") || e].some((x) => window.parity.shown(x)),
    shown: (e) => e.getBoundingClientRect().width > 3 && e.getBoundingClientRect().height > 3 && e.checkVisibility({ visibilityProperty: true }) && !e.closest('[aria-hidden="true"], [inert]'),
    name: (e) => (e.getAttribute("aria-label") || e.innerText || e.title || e.placeholder || "").trim().replace(/\s+/g, " "),
    all: () => [...document.querySelectorAll('button, a[href], input:not([type="hidden"]), select, textarea, summary, [role="button"], [role^="menuitem"], [role="switch"]')],
    key: (e) => e.id || `${e.parentElement.closest("[id]")?.id || ""}>${window.parity.name(e).replace(/\d+/g, "#").slice(0, 50)}`,
    list: (rows) => window.parity.all().filter((e) => !e.closest(rows)).map((e) => [window.parity.key(e), window.parity.seen(e), window.parity.name(e).slice(0, 40)]),
    //: By its name, or by a name it carries in its words: the one nearest the top layer, for a menu lies over its page.
    find: (word) => {
      const covered = (e) => {
        const box = e.getBoundingClientRect();
        const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
        return Boolean(top) && !e.contains(top) && !top.contains(e);
      };
      const says = (e) => [e.getAttribute("aria-label"), e.innerText, e.title, e.placeholder, e.labels?.[0]?.innerText].map((s) => (s || "").trim().replace(/\s+/g, " "));
      const near = window.parity.all().filter((e) => window.parity.seen(e) && says(e).some((s) => s.startsWith(word)));
      const same = near.filter((e) => says(e).includes(word));
      const hits = same.length ? same : near;
      return hits.find((e) => e.closest(":popover-open, dialog, .action-menu, .menu")) || hits.find((e) => !covered(e)) || hits[0];
    },
  };
};

async function open(blend) {
  const { page, browser } = await boot({ viewport: { width: W, height: phone ? 844 : 768 }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  await page.addInitScript(install);
  await page.evaluate((on) => localStorage.setItem("design", on ? "blend" : "now"), blend);
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForTimeout(3500);
  return { page, browser };
}
const go = async (page, name) => {
  await page.keyboard.press("Escape");
  await page.evaluate((tab) => (tab === "settings" ? document.getElementById("settings-btn").click() : switchTab(tab)), name);
  await page.waitForTimeout(1300);
  if (name !== "notes") return;
  //: The walk before may have left another of its sections open.
  await page.evaluate(() => document.querySelector('#notes-subtabs [aria-controls="browse"]:not(.active)')?.click());
  await page.waitForTimeout(500);
  if (phone) return;
  await page.evaluate(() => document.querySelector("#entry-list .entry-title")?.click());
  await page.waitForTimeout(900);
};
async function listed(blend) {
  const { page, browser } = await open(blend);
  const got = {};
  for (const name of PAGES) {
    await go(page, name);
    got[name] = await page.evaluate((rows) => window.parity.list(rows), ROWS);
  }
  await browser.close();
  return got;
}
//: Presses its way down one path; the word it stopped at, or nothing when the last one was there.
async function walk(page, [tab, ...words]) {
  await go(page, tab);
  for (const [i, word] of words.entries()) {
    //: What stands open from the walk before is not pressed shut.
    const there = await page.evaluate(([w, last, next]) => {
      const hit = window.parity.find(w);
      const open = hit?.getAttribute("aria-expanded") === "true" || hit?.closest("summary")?.parentElement.open;
      if (hit && !last && !(open && window.parity.find(next))) (hit.focus(), hit.click());
      return Boolean(hit);
    }, [word, i === words.length - 1, words[i + 1]]);
    if (!there) return word;
    await page.waitForTimeout(700);
  }
  return "";
}

(async () => {
  const [now, blend] = await Promise.all([listed(false), listed(true)]);
  const lost = new Map();
  for (const name of PAGES) {
    const there = new Set(blend[name].filter(([, seen]) => seen).map(([key]) => key));
    for (const [key, seen, label] of now[name]) if (seen && !there.has(key) && !lost.has(key)) lost.set(key, `${label} (${name})`);
  }
  let bad = 0;
  for (const [key, label] of lost) {
    if ([moved, phone ? moved.phone : {}].some((m) => m[key] || m[key.split(">")[0]])) continue;
    bad += 1;
    console.log(`NO HOME   ${key}   ${label}`);
  }
  const { page, browser } = await open(true);
  //: Between the two a page has some of each, so either way there will do, for what the ordinary look shows at that width.
  const tablet = !phone && W < 1100;
  const ways = { ...moved, ...(phone ? moved.phone : {}) };
  const owed = (key) => [...lost.keys()].some((k) => k === key || k.startsWith(`${key}>`));
  const paths = Object.entries(ways).filter(([key, to]) => Array.isArray(to) && key.includes(process.env.ONLY || "") && (!tablet || owed(key)));
  for (const [key, to] of paths) {
    const other = tablet && moved.phone[key];
    if (other && !Array.isArray(other)) continue;
    let stop = "";
    for (const way of [to, other].filter(Boolean)) {
      stop = await walk(page, way).catch((e) => (console.log(`at ${key}`), Promise.reject(e)));
      if (!stop) break;
      await page.reload({ waitUntil: "domcontentloaded" });
      await page.waitForTimeout(2500);
    }
    if (!stop) continue;
    bad += 1;
    console.log(`NOT THERE ${key}   ${to.join(" > ")}   (stopped at "${stop}")`);
  }
  await browser.close();
  console.log(`${W}: ${lost.size} controls moved or hidden, ${paths.length} paths walked, ${bad} wrong`);
  process.exitCode = bad ? 1 : 0;
})();
