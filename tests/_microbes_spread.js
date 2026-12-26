// The microbes' own file with nothing drawn: where the bodies are over some minutes, and the longest join in a wake.
const fs = require("fs");
const vm = require("vm");
const nothing = () => {};
const box = { document: { addEventListener: nothing, createElement: () => ({ getContext: () => null }) }, onViewportResize: nothing, navigator: {}, performance: { now: () => 0 }, console };
box.window = box; box.addEventListener = nothing;
vm.createContext(box);
//: `at` hands the bodies out, and the pictures of them are not needed.
const source = fs.readFileSync(process.argv[2], "utf8")
  .replace(/background: "clear",(\s+)seeded: true,(\s+)init\(\) \{(\s+)W = p\.width; H = p\.height;(\s+)const seed = bgArtSeedOf/, 'at: () => ({ X, Y, HX, HY, HN, HH, HL, n, step }), background: "clear",$1seeded: true,$2init() {$3W = p.width; H = p.height;$4const seed = bgArtSeedOf')
  .replace(/sp\.atlas = atlasOf\(sp\);/, "sp.atlas = null;").replace(/sp\.glowSprite = bgGlowSprite\([^;]*;/, "");
vm.runInContext(`${source}\nthis.MADE = BG_ART_BUILDERS.microbes;`, box);
const out = [];
for (const [wide, name] of [[1440, "Ada"], [1440, "Grace"], [2300, "Linus"], [1440, "Marcus"]]) {
  let at = name.length * 7919;
  const roll = () => { at = (at * 1664525 + 1013904223) % 4294967296; return at / 4294967296; };
  const p = { width: wide, height: 900, random: (a, b) => (a === undefined ? roll() : b === undefined ? roll() * a : a + roll() * (b - a)) };
  const style = box.MADE(p, { seedText: name, density: 1, dark: true, baseHue: 200 });
  style.init();
  let [seen, near, longest] = [0, 0, 0];
  for (let i = 0; i < 12000; i += 1) {
    const { X, Y, HX, HY, HN, HH, HL, n, step } = style.at();
    step();
    if (i < 1500 || i % 30) continue;
    for (let k = 0; k < n; k += 1) {
      seen += 1;
      if (X[k] > wide / 3 && X[k] < wide * 2 / 3 && Y[k] > 225 && Y[k] < 675) near += 1;
      const first = (HH[k] - HN[k] + HL) % HL;
      for (let j = 1; j < HN[k]; j += 1) {
        const [a, b] = [k * HL + ((first + j - 1) % HL), k * HL + ((first + j) % HL)];
        longest = Math.max(longest, Math.hypot(HX[a] - HX[b], HY[a] - HY[b]));
      }
    }
  }
  out.push({ name, middle: near / seen, longest });
}
console.log(JSON.stringify(out));
