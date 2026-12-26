// pageaside.js: the side panel of a wide window on Chat, the Timeline and Notes (L-general-5701): there with something to
// show and only then, nothing twice, closed for good, brought back, resized by keys, gone on a narrow window.
// Makes its own notes and chat rows (no model). BASE, SCRATCH, THEME as every sweep; W for another width.
const lib = require("./lib.js");
const bad = [];
const ok = (name, got, want = true) => { const pass = JSON.stringify(got) === JSON.stringify(want); if (!pass) bad.push(name); console.log(pass ? "ok  " : "FAIL", name, pass ? "" : JSON.stringify(got)); };
(async () => {
  const W = Number(process.env.W || 2000);
  const { browser, page } = await lib.boot({ viewport: { width: W, height: 1100 } });
  page.on("pageerror", (e) => bad.push("pageerror " + e.message));
  page.setDefaultTimeout(5000);
  const wait = (ms) => page.waitForTimeout(ms);
  const seen = (s) => page.evaluate((s) => Boolean(document.querySelector(s)?.checkVisibility()), s);
  await page.evaluate(async () => {
    for (const key of ["chat-aside", "timeline-aside", "chat-aside-width", "timeline-aside-width"]) prefs.remove(key);
    const make = (content) => apiJson("/entries", { method: "POST", body: JSON.stringify({ content }) });
    const long = Array.from({ length: 40 }, (_, i) => `Line ${i} of the long note, said at some length.`).join("\n\n");
    const a = await make("# Panel bread\nStrong flour and water."), b = await make("# Panel rye\nThe flour for it.");
    await make(`# Panel long\n${long}`);
    await apiJson(`/entries/${a.id}/links`, { method: "POST", body: JSON.stringify({ target_id: b.id, reason: "The flour it needs" }) });
    window.__a = a; window.__b = b;
  });
  // --- chat
  await page.evaluate(() => switchTab("chat"));
  await wait(1200);
  await page.evaluate(() => newChatConversation());
  await wait(500);
  ok("an empty chat has no panel", await seen("#chat-aside"), false);
  await page.evaluate(async () => {
    await Promise.all(["chatTurn", "answerKit", "replyKit"].map(ensureModule)); // what a sent question loads
    const say = async (question, note) => {
      const pane = document.getElementById("chat-messages");
      const user = Object.assign(document.createElement("div"), { className: "msg user", innerHTML: `<div class="bubble"></div>` });
      user.firstChild.textContent = question;
      const answer = Object.assign(document.createElement("div"), { className: "msg assistant", innerHTML: `<div class="bubble"><p>An answer of some length.</p></div>` });
      answer.style.minHeight = "900px";
      answer.append(chatSourcesPanel({ meta: { raw_results: [{ ...note, score: 0.8 }] } }));
      pane.append(user, answer);
    };
    clearChatEmptyState();
    await say("What is in the bread?", window.__a);
    await say("And the rye?", window.__b);
    document.getElementById("chat-messages").scrollTop = 0;
  });
  await wait(1200);
  const wide = W >= 1600;
  ok("sources beside the chat", await seen("#chat-aside"), wide);
  if (!wide) {
    ok("a narrow window has no menu row", await page.evaluate(() => { const row = document.getElementById("chat-aside-toggle"); return !row || row.classList.contains("hidden"); }));
    await page.evaluate(() => switchTab("timeline"));
    await wait(1500);
    ok("no day panel", await seen("#timeline-aside"), false);
    ok("no way back offered", await page.evaluate(() => document.getElementById("timeline-aside-toggle").classList.contains("hidden")));
    console.log(bad.length ? "BAD " + bad.join("; ") : "OK");
    await browser.close();
    process.exit(bad.length ? 1 : 0);
  }
  const chat = () => page.evaluate(() => ({ subject: document.querySelector("#chat-aside .notes-rail-subject").textContent, cards: document.querySelectorAll("#chat-aside .chat-source-card").length, related: [...document.querySelectorAll("#chat-aside .answer-related button, #chat-aside .answer-related a")].map((el) => el.textContent.trim()).join("|"), twice: [...document.querySelectorAll("#chat-messages .chat-sources")].filter((el) => el.checkVisibility()).length }));
  let now = await chat();
  ok("the answer in view, once", [now.subject, now.cards, now.twice], ["What is in the bread?", 1, 0]);
  ok("the linked note is named", /Panel rye/.test(now.related));
  await page.evaluate(() => (document.getElementById("chat-messages").scrollTop = 1e5));
  await wait(700);
  ok("the panel follows the scroll", (await chat()).subject, "And the rye?");
  await page.evaluate(() => { document.getElementById("chat-messages").scrollTop = 0; });
  await wait(700);
  const chip = page.locator('#chat-messages .answer-foot-chip[data-foot="sources"]').first();
  ok("the chip says it is shown", [await chip.getAttribute("aria-expanded"), await chip.getAttribute("aria-controls")], ["true", "chat-aside"]);
  await chip.focus();
  await page.keyboard.press("Enter");
  ok("a press goes to the cards", await page.evaluate(() => Boolean(document.activeElement.closest("#chat-aside"))));
  await page.keyboard.press("Escape");
  ok("Escape goes back to the chip", await page.evaluate(() => document.activeElement.dataset.foot || document.activeElement.id), "sources");
  const width = () => page.evaluate(() => Math.round(document.getElementById("chat-aside").getBoundingClientRect().width));
  const before = await width();
  await page.locator("#tab-chat .notes-rail-resize").focus();
  await page.keyboard.press("ArrowLeft");
  ok("an arrow widens it by 16", (await width()) - before, 16);
  await page.keyboard.press("Home");
  ok("Home puts it back", await width(), before);
  await page.locator("#chat-aside .page-aside-close").click();
  await wait(300);
  ok("closed", [await seen("#chat-aside"), await seen("#tab-chat .notes-rail-resize")], [false, false]);
  await chip.click();
  await wait(200);
  ok("closed, the chip unfolds the cards in the bubble", (await chat()).twice, 1);
  await page.evaluate(() => switchTab("dashboard"));
  await wait(600);
  await page.evaluate(() => switchTab("chat"));
  await wait(700);
  ok("it stays closed", await seen("#chat-aside"), false);
  await page.evaluate(() => document.getElementById("chat-aside-toggle").click());
  await wait(300);
  ok("the menu brings it back, nothing twice", [await seen("#chat-aside"), (await chat()).twice], [true, 0]);
  // --- timeline
  await page.evaluate(() => switchTab("timeline"));
  await wait(2000);
  const day = () => page.evaluate(() => ({ title: document.querySelector("#timeline-aside .notes-rail-title")?.textContent, items: document.querySelectorAll("#timeline-aside details").length, open: document.querySelectorAll("#timeline-aside details[open]").length, inFeed: [...document.querySelectorAll("#timeline-scroll .timeline-row-detail")].filter((el) => el.checkVisibility()).length }));
  ok("the day beside the feed", await seen("#timeline-aside"));
  const first = await day();
  ok("it names the day and holds its items", Boolean(first.title) && first.items > 0 && first.open === Math.min(4, first.items));
  await page.locator("#timeline-scroll .timeline-row", { hasText: "Panel bread" }).first().click();
  await wait(700);
  ok("a pressed row opens there and not in the feed", [await page.evaluate(() => [...document.querySelectorAll("#timeline-aside details[open] .ph-text")].some((el) => el.textContent.includes("Panel bread"))), (await day()).inFeed], [true, 0]);
  ok("it holds the note's words", await page.evaluate(() => document.getElementById("timeline-aside").textContent.includes("Strong flour")));
  await page.locator("#timeline-aside .page-aside-close").click();
  await wait(300);
  await page.locator("#timeline-scroll .timeline-row", { hasText: "Panel bread" }).first().click();
  await wait(700);
  ok("closed, a row opens in the feed", [await seen("#timeline-aside"), (await day()).inFeed], [false, 1]);
  await page.evaluate(() => document.getElementById("timeline-aside-toggle").click());
  await wait(500);
  ok("Options brings it back, the feed's row closed", [await seen("#timeline-aside"), (await day()).inFeed], [true, 0]);
  // --- notes
  await page.evaluate(() => { switchTab("notes"); showNotesSection("browse"); });
  //: The note itself, not a fixed time: on a busy machine the list came after it.
  await page.waitForFunction(() => document.getElementById("entry-list").textContent.includes("Panel long"));
  await wait(600);
  await page.evaluate(() => { const li = [...document.querySelectorAll("#entry-list > li")].find((el) => el.textContent.includes("Panel long")); li.setAttribute("tabindex", "-1"); li.focus(); });
  await wait(1200);
  const text = () => page.evaluate(() => { const el = document.getElementById("notes-rail-text"); return Boolean(el?.checkVisibility() && el.textContent.includes("Line 39")); });
  ok("a cut note stands whole beside the list", await text());
  await page.evaluate(() => { const li = [...document.querySelectorAll("#entry-list > li")].find((el) => el.textContent.includes("Panel long")); li.querySelector(".entry-more").click(); });
  await wait(600);
  for (let i = 0; i < 20 && (await text()); i++) await wait(200);
  ok("opened in the list, it is not said twice", await text(), false);
  //: The page is drawn first and the panel's contents just after, at the place it was scrolled to.
  if (W >= 1600) {
    await page.evaluate(() => switchTab("timeline"));
    await wait(1200);
    const body = () => page.evaluate(() => getComputedStyle(document.querySelector("#timeline-aside .notes-rail-body")).contentVisibility);
    await page.evaluate(() => switchTab("dashboard"));
    await wait(400);
    ok("the panel waits for the page's first frame", await page.evaluate(() => { switchTab("timeline"); return getComputedStyle(document.querySelector("#timeline-aside .notes-rail-body")).contentVisibility; }), "hidden");
    await wait(300);
    ok("and is there after it", await body(), "visible");
  }
  ok("nothing overflows", await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
  console.log(bad.length ? "BAD " + bad.join("; ") : "OK");
  await browser.close();
  process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.log("ERR", e.message.slice(0, 400), bad.join("; ")); process.exit(1); });
