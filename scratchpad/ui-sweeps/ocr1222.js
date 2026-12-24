// The OCR workspace's layout and its main round, measured (the owner,
// 2026-12-22: "a bit of a visual ui/ux upgrade and redesign").
//
//   BASE=http://127.0.0.1:8801 W=1440|1024|390 THEME=dark SCRATCH=/tmp/x \
//   PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/ocr1222.js
//
// Needs no reader and no model: the reading, words and places included, is put
// on the server through the undo of a correction (`was`), so everything the
// sweep then does (point, type, save, undo, close, come back) is the real thing.
// Prints PASS/FAIL lines with their numbers; exits 1 on a FAIL.
const { boot } = require("./lib.js");

const W = Number(process.env.W || 1440);
const phone = W < 600;
let failures = 0;
function check(label, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  ${W}: ${label}  ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
}

const LINES = [["Meeting", "of", "the", "garden", "committee"], ["Present:", "Ruth", "Alder,", "Tomas", "Berg", "and", "Priya", "Nair."], ["The", "roof", "is", "to", "be", "replacod", "before", "the", "autumn."]];

async function seed(page) {
  return page.evaluate(async (lines) => {
    const canvas = Object.assign(document.createElement("canvas"), { width: 900, height: 1200 });
    const g = canvas.getContext("2d");
    g.fillStyle = "#fff"; g.fillRect(0, 0, 900, 1200); g.fillStyle = "#111"; g.font = "28px serif";
    const regions = lines.map((words, index) => {
      const y = 100 + index * 160;
      let x = 60;
      const places = words.map((text) => {
        const w = g.measureText(text).width;
        g.fillText(text, x, y);
        const word = { text, x: x / 900, y: (y - 26) / 1200, w: w / 900, h: 34 / 1200, confidence: text === "replacod" ? 31 : 95 };
        x += w + 9;
        return word;
      });
      return { index, kind: index ? "text" : "heading", text: words.join(" "), confidence: 90, box: { x: 60 / 900, y: (y - 28) / 1200, w: (x - 60) / 900, h: 40 / 1200 }, words: places };
    });
    const blob = await new Promise((done) => canvas.toBlob(done, "image/png"));
    const form = new FormData();
    form.append("file", new File([blob], `minutes-${Date.now()}.png`, { type: "image/png" }));
    form.append("direct", "true");
    const sent = await fetch("/media/upload", { method: "POST", body: form, headers: { "X-Auth-Token": authToken(), "X-Workspace-ID": activeSpaceId() } });
    const { url } = await sent.json();
    const row = await apiJson(`/media/meta/${encodeURIComponent(url.split("/").pop())}`);
    const was = { width: 900, height: 1200, source: "tesseract", original: "", message: "", regions };
    await apiJson(`/media/${row.id}/ocr-correction`, { method: "PUT", body: JSON.stringify({ page: 0, was }) });
    return apiJson(`/media/meta/${encodeURIComponent(url.split("/").pop())}`);
  }, LINES);
}

async function open(page, row) {
  await page.evaluate((image) => openOcrWorkspace({ ...image, _isImage: true }, []), row);
  await page.waitForFunction(() => typeof ocrPageRegions === "function" && ocrPageRegions().length === 3 && $("ocr-image").naturalWidth > 0, null, { timeout: 30000 });
  await page.waitForTimeout(500);
}

const layout = (page) => page.evaluate(() => {
  const box = (id) => { const r = document.querySelector(id).getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; };
  const shown = (el) => el.checkVisibility() && el.getBoundingClientRect().width > 0;
  const buttons = [...document.querySelectorAll("#ocr-workspace button, #ocr-workspace summary")].filter(shown)
    .filter((el) => !el.matches(".ocr-box, .panel-grip")); // places on the paper, and the window's own edge
  const row = [...document.querySelectorAll("#ocr-dock button, #ocr-dock summary")].filter(shown).filter((el) => getComputedStyle(el.closest(".dock-actions, .dock-arrange, #ocr-dock")).position !== "fixed" && !el.closest(".dock-menu-list, .action-menu"));
  const mids = row.map((el) => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; });
  const main = [...document.querySelectorAll("#ocr-workspace .split-button-main")].filter(shown).filter((el) => !el.classList.contains("ghost"));
  return {
    page: box("#ocr-page-pane"), text: box(".ocr-text"),
    rowSpread: Math.max(...mids) - Math.min(...mids),
    out: buttons.filter((el) => { const r = el.getBoundingClientRect(); return r.right > innerWidth + 0.5 || r.left < -0.5; }).map((el) => el.id || el.className),
    small: buttons.filter((el) => el.getBoundingClientRect().height < 40).map((el) => el.id || el.className),
    unnamed: buttons.filter((el) => !(el.getAttribute("aria-label") || el.textContent.trim())).map((el) => el.id),
    filled: main.map((el) => el.id),
    kebabs: document.querySelectorAll("#ocr-workspace .ocr-tools-more .menu-wrap").length,
    file: document.getElementById("ocr-file").checkVisibility() ? document.getElementById("ocr-file").textContent : "",
  };
});

(async () => {
  const { browser, page } = await boot({ viewport: { width: W, height: phone ? 844 : W < 1200 ? 768 : 900 }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.evaluate(() => switchTab("library"));
  await page.waitForFunction(() => typeof openOcrWorkspace === "function", null, { timeout: 30000 });
  const row = await seed(page);
  await open(page, row);

  const at = await layout(page);
  const sizes = { page: at.page, text: at.text };
  if (phone) check("the picture is over the text and both can be seen", at.text.y > at.page.y && at.page.h >= 200 && at.text.h >= 300, sizes);
  else check("the picture and its text share the room equally", Math.abs(at.page.w - at.text.w) <= 2 && at.page.y === at.text.y, sizes);
  check("the tool row is one row", at.rowSpread <= 1, `${at.rowSpread.toFixed(2)}px spread`);
  check("nothing is past the window's edge", !at.out.length, at.out.join());
  if (phone) check("every control is finger sized", !at.small.length, at.small.join());
  check("every control has a name", !at.unnamed.length, at.unnamed.join());
  check("one filled action, Save, once there is a reading", at.filled.join() === "ocr-to-note", at.filled.join());
  check("one kebab", at.kebabs === 1, String(at.kebabs));
  check("the file is named", at.file.startsWith("minutes-"), at.file);

  // A word in the text marks its place in the picture.
  await page.evaluate(() => {
    const node = document.createTreeWalker(document.querySelectorAll("#ocr-region-list .ocr-region-text")[2], NodeFilter.SHOW_TEXT).nextNode();
    node.parentElement.closest(".ocr-region-text").focus();
    getSelection().collapse(node, node.data.indexOf("replacod") + 3);
  });
  await page.waitForTimeout(400);
  const mark = await page.evaluate(() => {
    const m = document.getElementById("ocr-word-mark").getBoundingClientRect();
    const word = [...document.querySelectorAll("#ocr-live-text .ocr-live-word")].find((el) => el.textContent.startsWith("replacod")).getBoundingClientRect();
    return { apart: Math.round(Math.hypot(m.x + m.width / 2 - word.x - word.width / 2, m.y + m.height / 2 - word.y - word.height / 2)), w: Math.round(m.width) };
  });
  check("the word the caret is on is marked in the picture", mark.w > 0 && mark.apart <= 6, mark);
  check("the unsure word is counted", /1 word/.test(await page.textContent("#ocr-check")), await page.textContent("#ocr-check"));

  // A correction saves itself, is there on coming back, and is undone.
  await page.evaluate(() => {
    const node = document.createTreeWalker(document.querySelectorAll("#ocr-region-list .ocr-region-text")[2], NodeFilter.SHOW_TEXT).nextNode();
    const from = node.data.indexOf("replacod");
    getSelection().setBaseAndExtent(node, from, node, from + 8);
  });
  await page.keyboard.type("replaced", { delay: 15 });
  await page.waitForFunction(() => document.getElementById("ocr-saved").textContent === "Saved", null, { timeout: 10000 }).catch(() => {});
  const stored = () => page.evaluate(async (name) => (await apiJson(`/media/meta/${encodeURIComponent(name)}`)).ocr_text, row.url.split("/").pop());
  check("a typed correction saves itself", /replaced/.test(await stored()), await page.textContent("#ocr-saved"));
  await page.evaluate(() => closeOcrWorkspace());
  await open(page, row);
  check("it is there on coming back, with its places", await page.evaluate(() => /replaced/.test(ocrPageRegions()[2].text) && ocrPageRegions()[2].words.length === 9));
  await page.evaluate(() => performUndoNow());
  await page.waitForTimeout(1200);
  check("undo brings the reader's word back", /replacod/.test(await stored()) && await page.evaluate(() => /replacod/.test(ocrPageRegions()[2].text)));

  // What is drawn on the paper stands out on the paper, in a dark theme too.
  const ratio = await page.evaluate(() => {
    const cx = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
    const light = (color) => {
      cx.fillStyle = color;
      cx.fillRect(0, 0, 1, 1);
      const [r, g, b] = [...cx.getImageData(0, 0, 1, 1).data].map((v) => (v / 255 <= 0.03928 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
    };
    const paper = light("rgb(248, 245, 236)");
    return Math.min(paper / light(getComputedStyle(document.querySelector("#ocr-boxes .ocr-box")).borderTopColor), paper / light(getComputedStyle(document.querySelector(".ocr-live-word.is-unsure")).boxShadow.match(/^[a-z]+\([^)]*\)/)[0]));
  });
  check("the marks on the paper are at least 3:1", ratio >= 3, `${ratio.toFixed(2)}:1`);

  // A trackpad pinch: many small Ctrl wheel events. Far enough in one or two gestures, and the point under it stays.
  const zoom = await page.evaluate(async () => {
    const pane = document.getElementById("ocr-page-pane");
    const img = document.getElementById("ocr-image");
    const wait = (ms) => new Promise((done) => setTimeout(done, ms));
    ocrSetZoom(null);
    await wait(100);
    const b = pane.getBoundingClientRect();
    const [x, y] = [Math.round(b.left + b.width * 0.6), Math.round(b.top + b.height * 0.3)];
    const at = () => { const r = img.getBoundingClientRect(); return [(x - r.left) / r.width, (y - r.top) / r.height, r.width, r.height]; };
    const from = at();
    let events = 0;
    while (ocrShownZoom() < 3 && events < 300) {
      pane.dispatchEvent(new WheelEvent("wheel", { deltaY: -(2 + (events % 7)), ctrlKey: true, clientX: x, clientY: y, bubbles: true, cancelable: true }));
      events += 1;
      await wait(8);
      if (events % 4 === 0) await wait(20);
    }
    await wait(60);
    const to = at();
    ocrSetZoom(null);
    return { events, drift: Math.hypot((to[0] - from[0]) * to[2], (to[1] - from[1]) * to[3]), from: Math.round((from[2] / img.naturalWidth) * 100) };
  });
  check("a pinch goes from fit to 300% in 60 events", zoom.events <= 60, `${zoom.events} from ${zoom.from}%`);
  check("and holds the point under it", zoom.drift < 1, `${zoom.drift.toFixed(2)}px`);
  await page.keyboard.press("Control+=");
  const stepped = await page.evaluate(() => ocrZoom !== null);
  await page.keyboard.press("Control+0");
  check("Ctrl with + and 0 zoom the page", stepped && (await page.evaluate(() => ocrZoom === null)));

  // Find never takes the text away, and Escape steps back one thing at a time.
  const rows = () => page.evaluate(() => [...document.querySelectorAll("#ocr-region-list > li")].filter((li) => li.checkVisibility()).length);
  const all = await rows();
  await page.fill("#ocr-find", "zzzz");
  await page.waitForTimeout(250);
  check("a search with no match keeps the text", (await rows()) === all && /No match/.test(await page.textContent("#ocr-find-count")), `${await rows()} of ${all}`);
  await page.press("#ocr-find", "Escape");
  check("Escape clears the search first", await page.evaluate(() => document.activeElement.id === "ocr-find" && !document.activeElement.value && !document.getElementById("ocr-workspace").classList.contains("hidden")));

  // A picture box pressed from the keyboard goes to its text.
  await page.focus('#ocr-boxes .ocr-box[data-index="2"]');
  await page.keyboard.press("Enter");
  check("Enter on a box goes to its text", await page.evaluate(() => document.activeElement.closest(".ocr-region")?.dataset.index === "2"));

  // Saved as a note is said for as long as it is true.
  await page.click("#ocr-to-note");
  const kept = page.locator("#ocr-kept");
  await kept.waitFor({ state: "visible", timeout: 6000 }).catch(() => {});
  check("a saved reading says so", await kept.isVisible(), await kept.textContent());
  await page.evaluate(() => performUndoNow());
  await kept.waitFor({ state: "hidden", timeout: 6000 }).catch(() => {});
  check("and stops saying it once undone", !(await kept.isVisible()));

  if (process.env.SCRATCH) await page.screenshot({ path: `${process.env.SCRATCH}/ocr1222-${W}-${process.env.THEME || "light"}.png` });
  check("no page errors", !errors.length, errors.join(" | ").slice(0, 300));
  await browser.close();
  process.exit(failures ? 1 : 0);
})().catch((error) => { console.error(error); process.exit(1); });
