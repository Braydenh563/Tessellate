// MINDMAP_PLAN.md item 177, the last of the three: **connection line styles**,
// per-branch thickness, dash and arrowhead, from the map strip rather than one
// global rule.
//
// The thing worth measuring is that a thickness scales the *drawing*, not only
// a stroke: the default curve is a tapered filled ribbon (`wbMapRibbonD`), so
// a control that only wrote `stroke-width` would visibly do nothing on most of
// a map. So the ribbon's own width is read off its path at both ends, the
// stroked shapes' widths off `getComputedStyle`, and both are read on a
// sibling as well, since "per-branch" is the whole point.
//
//   BASE=http://127.0.0.1:8942 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
//   timeout 110 node scratchpad/ui-sweeps/mapline.js
const { boot, OUT } = require("./lib.js");

const VIEWPORT = (() => {
  const raw = process.env.VIEWPORT;
  if (!raw) return { width: 1440, height: 900 };
  const [w, h] = raw.split("x").map(Number);
  return { width: w || 1440, height: h || 900 };
})();

const results = [];
function check(label, ok, detail) {
  results.push({ label, ok: Boolean(ok) });
  console.log(`${ok ? "PASS" : "FAIL"}  ${label}${detail ? "  " + detail : ""}`);
}

(async () => {
  const { page, browser } = await boot({ viewport: VIEWPORT });
  await page.click('[data-tab="library"]');
  await page.waitForTimeout(800);
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.waitForTimeout(1500);

  const out = await page.evaluate(async () => {
    const v = document.getElementById("library-view-whiteboard");
    for (const s of document.querySelectorAll('[id^="library-view-"]')) s.classList.toggle("hidden", s !== v);
    await initWhiteboard();
    const board = await apiJson("/whiteboard/boards", {
      method: "POST", body: JSON.stringify({ name: `lines ${Date.now()}`, type: "map" }),
    });
    window.currentBoardId = board.id;
    wbShowCanvasView();
    await fetchWhiteboardState(board.id);
    const mk = async (x, y, text, parent) => {
      const made = await apiJson("/whiteboard/objects", {
        method: "POST",
        body: JSON.stringify({ board_id: board.id, kind: "topic", x, y, width: 170, height: 52, data: { content: text } }),
      });
      if (parent) {
        Object.assign(made, await apiJson(`/whiteboard/boards/${board.id}/nodes/${made.id}/move`, {
          method: "PUT", body: JSON.stringify({ parent_id: parent }),
        }));
      }
      return made;
    };
    const root = await mk(160, 380, "Root");
    // Under a main branch, not on the root: a main branch's own line draws thick by its level's look
    // (whiteboard-map.js WB_MAP_HIERARCHIES, INBOX 641), so the default weight is read one level down.
    const main = await mk(330, 380, "A main branch", root.id);
    const heavy = await mk(600, 220, "The heavy branch", main.id);
    const other = await mk(600, 400, "Its neighbour", main.id);
    const line = await mk(600, 560, "A straight one", main.id);
    await fetchWhiteboardState(board.id);
    renderWhiteboardNow();
    await new Promise((r) => setTimeout(r, 700));

    // The ribbon's own thickness at each end, from its path: the forward run
    // and the reversed back run are the two sides of the shape, so the first
    // and last matching pairs are its width at the parent and at the child.
    const edge = (id) => {
      const el = document.querySelector(`.wb-map-edge[data-child="${id}"]`);
      if (!el) return null;
      const cs = getComputedStyle(el);
      const d = el.getAttribute("d") || "";
      // Each side of a ribbon is a Catmull-Rom spline (one C per span, INBOX 609), so the points are the
      // on-curve ones: the pair a command ends on (M and L one pair, C its third).
      const pts = [];
      for (const [, cmd, args] of d.matchAll(/([MLC])([^MLCZ]*)/g)) {
        const n = (args.match(/-?\d+(?:\.\d+)?/g) || []).map(Number);
        pts.push(cmd === "C" ? n.slice(4, 6) : n.slice(0, 2));
      }
      const nums = pts.flat();
      const points = pts.length;
      const width = (i, j) => +Math.hypot(nums[i] - nums[j], nums[i + 1] - nums[j + 1]).toFixed(2);
      return {
        cls: el.getAttribute("class"),
        fill: cs.fill,
        stroke: +parseFloat(cs.strokeWidth || 0).toFixed(2),
        marker: cs.markerEnd,
        points,
        atParent: nums.length >= 4 ? width(0, nums.length - 2) : null,
        // The last pair of the body, which for a headed ribbon is the barb.
        // A head adds a single tip point between the two sides, so an odd
        // number of points is what says where the far end's pair sits.
        atChild: (() => {
          if (points < 8) return null;
          const tipped = points % 2 === 1;
          const side = tipped ? (points - 1) / 2 : points / 2;
          return width(2 * (side - 1), 2 * (tipped ? side + 1 : side));
        })(),
      };
    };
    const pick = async (id) => {
      selectWbItem("object", id);
      await new Promise((r) => setTimeout(r, 450));
    };
    const setLine = async (id, row, value) => {
      await pick(id);
      document.querySelector("#wb-map-line-menu [data-line-for=line]").click();
      const select = document.getElementById(row);
      select.value = value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      await new Promise((r) => setTimeout(r, 1000));
      return edge(id);
    };
    const setWidth = (id, value) => setLine(id, "wb-map-edge-width", value);

    const before = edge(heavy.id);
    const thick = await setWidth(heavy.id, "thick");
    const neighbour = edge(other.id);
    const thin = await setWidth(other.id, "thin");

    // The arrowhead on a ribbon is part of the path, since a marker on a
    // closed outline would be placed back at the parent.
    const headed = await setLine(heavy.id, "wb-map-edge-arrow", "on");
    const arrowPressed = document.querySelector("#wb-map-line-menu [aria-label=Arrowhead][aria-pressed]").getAttribute("aria-pressed");

    // The three stroked shapes keep their stroke, and their own thickness.
    await pick(line.id);
    await wbMapSetNodeStyle(wbMapIndex().byId.get(line.id), { edge_style: "straight" });
    renderWhiteboardNow();
    await new Promise((r) => setTimeout(r, 900));
    const straight = edge(line.id);
    const straightThick = await setWidth(line.id, "thick");
    const headless = await setLine(line.id, "wb-map-edge-arrow", "off");
    const dashed = await setLine(line.id, "wb-map-edge-line", "dashed");

    const tree = await apiJson(`/whiteboard/boards/${board.id}/tree`);
    const stored = ((tree.roots[0].children || [])[0]?.children || []).map((c) => [
      c.style?.edge_width || "", c.style?.edge_arrow || "", c.style?.edge_line === "dashed" ? "dashed" : "",
    ].join("/"));

    // A trunk has no line above it: its menu is for its branch and the map, and
    // "This line" is put away rather than left writing a field nothing draws.
    await pick(root.id);
    // The *shell*, not the bare select: `enhanceSelect` draws its own opener
    // beside a 1px real select, so measuring the select would report a group
    // as put away while its visible half was still on screen.
    const lineGroup = () => [...document.querySelectorAll("#wb-map-strip [data-wb-map-line]")]
      .map((el) => Math.round((el.closest(".select-shell") || el).getBoundingClientRect().width));
    const own = () => document.querySelector("#wb-map-line-menu [data-line-for=line]").hidden;
    const onTrunk = [lineGroup()[0], own()];
    await pick(heavy.id);
    const onChild = [lineGroup()[0], own()];
    const strip = document.getElementById("wb-map-strip").getBoundingClientRect();
    const host = document.getElementById("library-view-whiteboard").getBoundingClientRect();

    return {
      before, thick, neighbour, thin, headed, arrowPressed,
      straight, straightThick, headless, dashed, stored, onTrunk, onChild,
      strip: { w: Math.round(strip.width), h: Math.round(strip.height),
        hostW: Math.round(host.width), past: Math.round(strip.right - host.right) },
    };
  });

  check("a default branch is still the tapered ribbon",
    out.before.cls.includes("wb-map-edge-ribbon") && out.before.marker === "none" && out.before.atParent > out.before.atChild * 2,
    `${out.before.atParent} to ${out.before.atChild} units, fill ${out.before.fill}`);
  check("thick scales the ribbon itself, not a stroke",
    out.thick.atParent > out.before.atParent * 1.5,
    `${out.before.atParent} -> ${out.thick.atParent} at the parent`);
  check("its neighbour is untouched (per branch, not per board)",
    out.neighbour.atParent === out.before.atParent,
    `neighbour ${out.neighbour.atParent}`);
  check("thin scales it the other way",
    out.thin.atParent < out.before.atParent * 0.7,
    `${out.before.atParent} -> ${out.thin.atParent} at the parent`);
  check("an arrowhead on a ribbon is drawn into the path",
    out.headed.points === out.thick.points + 3 && out.headed.atChild > out.thick.atChild,
    `${out.thick.points} -> ${out.headed.points} points, barb ${out.thick.atChild} -> ${out.headed.atChild}`);
  check("the button reads the effective state", out.arrowPressed === "true");
  check("a straight line keeps its stroke and its head",
    out.straight.stroke === 3 && out.straight.marker.includes("wb-map-arrow"),
    `${out.straight.stroke}px, marker ${out.straight.marker}`);
  check("thick widens that stroke by the same step",
    out.straightThick.stroke > out.straight.stroke * 1.5,
    `${out.straight.stroke} -> ${out.straightThick.stroke}px`);
  check("the head can come off a stroked line",
    out.headless.marker === "none" && out.headless.cls.includes("headless"),
    out.headless.cls);
  check("the dash is on the strip as well as the ring",
    out.dashed.cls.includes("wb-map-edge-dashed"), out.dashed.cls);
  check("the server keeps all three (the dropped-field trap)",
    out.stored.join(" ").includes("thick/on") && out.stored.join(" ").includes("thin"),
    JSON.stringify(out.stored));
  check("a trunk is offered its branch and the map, never a line of its own",
    out.onTrunk[0] > 0 && out.onTrunk[1] && out.onChild[0] > 0 && !out.onChild[1],
    `trunk ${JSON.stringify(out.onTrunk)}, child ${JSON.stringify(out.onChild)}`);
  check("the strip still sits inside the canvas",
    out.strip.past <= 0 && out.strip.w <= out.strip.hostW,
    `strip ${out.strip.w}x${out.strip.h} in ${out.strip.hostW}, ${out.strip.past}px past the right edge`);

  await page.screenshot({ path: `${OUT}/mapline-${process.env.THEME || "light"}.png` });
  const bad = results.filter((r) => !r.ok);
  console.log(`\n${results.length - bad.length}/${results.length} passed  ${OUT}/mapline-${process.env.THEME || "light"}.png`);
  await browser.close();
  process.exit(bad.length ? 1 : 0);
})();
