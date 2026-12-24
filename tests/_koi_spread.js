// The koi pond's own file with nothing drawn: where the fish are over an hour, as shares of a 6 by 4 grid.
const fs = require("fs");
const vm = require("vm");
const nothing = () => {};
const water = { again: nothing, step: nothing, draw: nothing, share: 1, style: { press: nothing } };
const life = { list: (n, make) => Array.from({ length: n }, (_, i) => make(i)), sometimes: () => ({ draw: nothing }) };
const screensaverPaint = { life, art: () => water, css: nothing, tone: nothing, mix: nothing, ease: (a, b, x) => Math.min(1, Math.max(0, (x - a) / (b - a))), TAU: Math.PI * 2 };
const context = { screensaverPaint, screensaverPlaces: {}, Math, Object, Array };
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), context);
const out = [];
for (const [wide, seed] of [[1600, 1], [1600, 2], [2300, 3], [1000, 4]]) {
  let at = seed * 7919;
  const roll = () => { at = (at * 1664525 + 1013904223) % 4294967296; return at / 4294967296; };
  Object.assign(roll, { of: (a, b) => a + roll() * (b - a), near: (r) => (roll() * 2 - 1) * r, pick: (all) => all[Math.floor(roll() * all.length)] });
  const place = context.screensaverPlaces.pond({ roll, cells: {}, sheet: {}, size: [wide, 1000], rec: {}, run: {}, tint: nothing });
  const kit = { back: { copy: nothing, sprite: nothing }, pictures: {}, sheet: {}, cells: {}, size: [wide, 1000], run: {} };
  const cells = Array(24).fill(0);
  let [seen, away, jerk, corner, near] = [0, 0, 0, 0, 0];
  for (let i = 0; i < 1500 * 20; i += 1) {
    const before = place.S.fish.map((one) => one.a);
    place.frame(kit, i / 20, 0.05);
    if (i < 1200) continue;
    place.S.fish.forEach((one, k) => { jerk = Math.max(jerk, Math.abs(one.a - before[k]) * 20); });
    if (i % 20) continue;
    for (const one of place.S.fish) {
      const [x, y] = [one.x * 1000 / wide, one.y];
      seen += 1;
      if (x < 0 || x > 1 || y < 0 || y > 1) { away += 1; continue; }
      cells[Math.floor(y * 4) * 6 + Math.floor(x * 6)] += 1;
      if (one.x * 1000 > wide - 560 && one.y < 0.3) corner += 1;
      if (x > 1 / 3 && x < 2 / 3 && y > 0.25 && y < 0.75) near += 1;
    }
  }
  out.push({ wide, middle: near / seen, away: away / seen, corner: corner / seen, jerk, grid: cells.map((n) => Math.round(n / seen * 1000) / 10) });
}
console.log(JSON.stringify(out));
