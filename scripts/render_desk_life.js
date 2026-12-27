// render_desk_life.js: what the desktop companion takes from the app's own companion files (L-general-8500).
//
// The app draws its rides and tricks from `frontend/js/companion-rides.js` and `avatars-micro.js`, and leans each kind and costume in
// `avatars-acts.js`. The desk draws with Pillow, so this reads those tables and writes `frontend/img/desk/life.json`, and one picture per
// ride and per glyph beside it. Never typed twice: `tests/test_overlay_life.py` fails when the tables have moved on. Run it then:
//
//   node scripts/render_desk_life.js            writes the table and the pictures (needs Playwright)
//   node scripts/render_desk_life.js --print    prints the table and writes nothing
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
const JS = path.join(ROOT, "frontend", "js");
const OUT = path.join(ROOT, "frontend", "img", "desk", "life");
//: The room a ride is drawn in, in the figure's own units (its box is 64 by 92, its feet at 87).
const BOX = { x: -40, y: -40, w: 144, h: 160 };

const read = (file) => fs.readFileSync(path.join(JS, file), "utf8");

function tables() {
  const box = { nmb: {}, document: {}, NMB_CURVE: {}, isAtlasSeed: () => false };
  box.window = { AvatarKit: { nmMix: (c) => c } };
  vm.createContext(box);
  for (const file of ["avatars-micro.js", "companion-rides.js"]) vm.runInContext(read(file), box);
  const acts = read("avatars-acts.js");
  const literal = (name) => {
    const start = acts.indexOf(`const ${name} = {`);
    return vm.runInContext(`(${acts.slice(acts.indexOf("{", start), acts.indexOf("\n  };", start) + 4)})`, box);
  };
  const { RIDES, OWN, ANY, ATLAS, STEPS } = box.nmb.rides;
  const { TRICKS, PLAIN, GLYPH, FROM, RAINBOW, PATH, BODY } = box.nmb.micro;
  const short = (t) => [t.glyph, t.colour, t.from, t.move, t.body, t.n, t.name];
  const each = (o, f) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, f(v)]));
  const all = [PLAIN, ...Object.values(TRICKS).flatMap((group) => Object.values(group))];
  //: Where each glyph is, for a figure 64 wide: `[at, x, y, size, how solid]`, the moments left out spread evenly as the browser does.
  const spread = (frames) => frames.map(([x, y, s, o, at], i) => [at ?? i / (frames.length - 1), x, y, s, o].map((v) => Math.round(v * 1000) / 1000));
  const paths = {};
  for (const t of all) paths[`${t.move}${t.n}`] = Array.from({ length: t.n }, (_, i) => spread(PATH[t.move](i, t.n, 64)));
  const life = {
    about: "Written by scripts/render_desk_life.js from the app's companion files. Do not edit.",
    box: BOX,
    rides: each(RIDES, (r) => ({ on: r.on, quick: !!r.quick, sit: !!r.sit })),
    own: OWN, any: ANY, atlas: ATLAS, steps: STEPS,
    tricks: each(TRICKS, (group) => each(group, short)), plain: short(PLAIN), from: FROM, rainbow: RAINBOW, paths, bodies: each(BODY, body),
    leans: { kind: literal("NAME_MARK_BUDDY_KINDS"), costume: literal("NAME_MARK_BUDDY_COSTUMES") },
  };
  return { life, RIDES, GLYPH };
}

//: The body's part of a trick as `[at, wide, tall, lean, up, solid]`: a turn about the upright is a narrowing, a lean is in the desk's shear.
function body(frames) {
  const rows = frames.flatMap((f) => {
    const [sx, sy = sx] = (f.scale || "1 1").split(" ").map(Number);
    const y = f.translate ? parseFloat(f.translate.split(" ")[1] || "0") : 0;
    const x = f.translate ? parseFloat(f.translate) : 0;
    const lean = Math.tan((parseFloat(f.rotate || "0") * Math.PI) / 180) + (f.translate?.includes("px") && x ? x * 0.02 : 0);
    return [[f.offset, sx, sy, lean, f.translate?.includes("%") ? -y / 100 : 0, f.opacity ?? 1]];
  });
  if (frames.some((f) => /rotateY/.test(f.transform || ""))) {
    const [a, b] = [frames[0].offset, frames.at(-1).offset];
    rows.length = 0;
    for (let k = 0; k <= 8; k += 1) rows.push([a + ((b - a) * k) / 8, Math.max(0.12, Math.abs(Math.cos((k * Math.PI) / 4))), 1, 0, 0, 1]);
  }
  return [[0, 1, 1, 0, 0, 1], ...rows, [1, 1, 1, 0, 0, 1]].map((r) => r.map((v) => Math.round(v * 1000) / 1000));
}

const shape = ([d, colour, width]) =>
  `<path d="${d}" stroke-linecap="round" stroke-linejoin="round" ${width ? `fill="none" stroke="${colour}" stroke-width="${width}"` : `fill="${colour}" stroke="INK" stroke-width="1.6"`}/>`;

async function main() {
  const { life, RIDES, GLYPH } = tables();
  const text = JSON.stringify(life);
  if (process.argv.includes("--print")) return console.log(text);
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(path.join(OUT, "life.json"), text + "\n");
  const ink = /const INK = "(#[0-9a-f]+)"/.exec(read("companion-rides.js"))[1];
  const { chromium } = require("playwright");
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2 });
  const shoot = async (name, box, body) => {
    await page.setViewportSize({ width: box.w, height: box.h });
    await page.setContent(`<style>*{margin:0;background:none}svg{display:block}</style><svg xmlns="http://www.w3.org/2000/svg" width="${box.w}" height="${box.h}" viewBox="${box.view}">${body}</svg>`);
    await page.screenshot({ path: path.join(OUT, `${name}.png`), omitBackground: true });
  };
  for (const [name, ride] of Object.entries(RIDES)) await shoot(`ride_${name}`, { ...BOX, view: `${BOX.x} ${BOX.y} ${BOX.w} ${BOX.h}` }, ride.shapes.map(shape).join("").replaceAll("INK", ink));
  //: A glyph is white with a grey edge, and takes its colour when it is drawn.
  for (const [name, d] of Object.entries(GLYPH)) await shoot(`glyph_${name}`, { w: 24, h: 24, view: "-6 -6 12 12" }, `<path d="${d}" fill="#ffffff" stroke="#8c8c8c" stroke-width="0.8" stroke-linejoin="round" fill-rule="evenodd"/>`);
  await browser.close();
  console.log(`${Object.keys(RIDES).length} rides, ${Object.keys(GLYPH).length} glyphs`);
}
main();
