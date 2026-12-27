// Before and after sheets of an invented mind map (L-mindmap-8500, 8501).
//   node scratchpad/ui-sweeps/maplines.js <output folder> [base ref]
// "After" is this checkout, "before" a worktree of the base ref. Each is served
// on its own port and data dir, both are taken down at the end, and every sheet
// is one PNG: the two builds side by side (the line styles and the export: after only). LOOKS and ONLY=after narrow a run.
const { execFileSync, spawnSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const ROOT = path.resolve(__dirname, "../..");
const out = path.resolve(process.argv[2] || "sheets");
const ref = process.argv[3] || "origin/main";
fs.mkdirSync(out, { recursive: true });
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "maplines-"));

const MAP = ["# Harbour garden", "- Harbour garden",
  "  - Planting", "    - Salt-hardy hedges", "      - Tamarisk", "      - Sea buckthorn", "    - Spring bulbs", "    - Herb spiral",
  "  - Paths", "    - Shell gravel", "    - Boardwalk by the slipway", "      - Oak sleepers",
  "  - Water", "    - Rain barrels", "    - Rill to the pond", "      - Stone edge", "      - Frog ladder",
  "  - People", "    - Saturday crew", "    - School visits",
  "  - Budget", "    - Grant round two", "    - Plant sale",
  "  - Shelter", "    - Windbreak", "    - Potting shed", "      - Green roof"].join("\n");
const LOOKS = (process.env.LOOKS || "calm,classic,outline,boxed,flat").split(",");

async function shots(base, tag) {
  process.env.BASE = base;
  delete require.cache[require.resolve("./lib.js")];
  const { boot, openBoardsTab, waitForBoardOpen } = require("./lib.js");
  const found = {};
  for (const theme of ["light", "dark"]) {
    process.env.THEME = theme;
    const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
    await openBoardsTab(page);
    await page.waitForFunction(() => typeof window.initWhiteboard === "function" && typeof window.wbMapSetTheme === "function");
    for (const look of LOOKS) {
      const id = await page.evaluate(async ([content, name, hierarchy]) => {
        const board = await apiJson("/whiteboard/boards/import", { method: "POST", body: JSON.stringify({ format: "markdown", content, name }) });
        await openWhiteboardBoard(board.id);
        if (hierarchy !== "calm") await wbMapSetTheme({ hierarchy, palette: "classic" });
        return board.id;
      }, [MAP, `Harbour garden ${look}`, look]);
      await waitForBoardOpen(page, id).catch(() => null);
      await page.waitForTimeout(1500);
      const file = path.join(tmp, `${tag}-${look}-${theme}.png`);
      await page.screenshot({ path: file });
      found[`${look}-${theme}`] = file;
    }
    //: Every line style on one map, one to a branch, then all thick, then the file it exports.
    if (tag === "after") {
      await page.evaluate(async () => {
        const styles = ["tapered", "even", "dotted", "dashed", "double", "hand"];
        const root = wbState.objects.find((o) => o.parent_id == null).id;
        await wbMapSetTheme({ hierarchy: null, palette: null });
        for (const [i, o] of wbState.objects.filter((o) => o.parent_id === root).entries()) await wbMapSetNodeStyle(o, { branch_line: styles[i] });
        renderWhiteboardNow();
      });
      const shoot = async (name, from) => {
        const file = path.join(tmp, `${tag}-${name}-${theme}.png`);
        await from.waitForTimeout(500);
        await from.screenshot({ path: file });
        found[`${name}-${theme}`] = file;
      };
      await shoot("styles", page);
      await page.evaluate(async () => { await wbMapSetTheme({ edge_width: "thick", edge_style: "elbow" }); renderWhiteboardNow(); });
      await shoot("styles-thick-elbow", page);
      const svg = path.join(tmp, "map.svg");
      fs.writeFileSync(svg, await page.evaluate(() => wbBuildExportSvg("board").svg));
      const picture = await browser.newPage({ viewport: { width: 1440, height: 900 } });
      await picture.goto(`file://${svg}`);
      await shoot("styles-export", picture);
    }
    await browser.close();
  }
  return found;
}

module.exports = { MAP };
if (require.main === module) (async () => {
  const servers = [];
  const serve = (root, port) => {
    const run = spawnSync("bash", [path.join(root, "scratchpad/ui-sweeps/serve.sh"), String(port), path.join(tmp, `data${port}`)],
      { env: { ...process.env, VENV: path.join(ROOT, ".venv") }, encoding: "utf8" });
    if (run.status) throw new Error(run.stderr);
    servers.push(port);
    return `http://127.0.0.1:${port}`;
  };
  const tree = path.join(tmp, "base");
  try {
    const after = await shots(serve(ROOT, 8797), "after");
    let before = {};
    if (process.env.ONLY !== "after") {
      execFileSync("git", ["worktree", "add", "-q", "--detach", tree, ref], { cwd: ROOT });
      before = await shots(serve(tree, 8798), "before");
    }
    for (const [key, file] of Object.entries(after)) {
      const pair = [before[key], file].filter(Boolean);
      const sheet = path.join(out, `${key}.png`);
      const py = "import sys\nfrom PIL import Image\nims=[Image.open(p).convert('RGB') for p in sys.argv[2:]]\n"
        + "s=Image.new('RGB',(sum(i.width for i in ims)+16*(len(ims)-1),ims[0].height),'#888')\nx=0\n"
        + "for i in ims:\n s.paste(i,(x,0)); x+=i.width+16\ns.save(sys.argv[1])";
      execFileSync(path.join(ROOT, ".venv/bin/python"), ["-c", py, sheet, ...pair]);
      console.log(sheet);
    }
  } finally {
    for (const port of servers) {
      const pid = spawnSync("pgrep", ["-f", `[u]vicorn.*--port ${port}`], { encoding: "utf8" }).stdout.trim();
      if (pid) spawnSync("kill", pid.split("\n"));
    }
    if (fs.existsSync(tree)) spawnSync("git", ["worktree", "remove", "--force", tree], { cwd: ROOT });
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
