// What test_small_face_moves_12904.py looks at in the running app.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { page } = await boot({});
  const seen = await page.evaluate(async () => {
    document.documentElement.dataset.avatarMotion = 'always';
    const box = document.createElement('div');
    box.style.cssText = 'position:fixed;left:20px;top:20px;z-index:99999';
    const sizes = [20, 32, 56];
    box.append(...sizes.map((size) => nameMark('atlas', size)));
    document.body.append(box);
    const until = async (done) => {
      const end = performance.now() + 15000;
      while (!done() && performance.now() < end) await new Promise((r) => setTimeout(r, 50));
    };
    const loops = (mark) => document.getAnimations().filter((a) => a.animationName === 'atl-breathe' && mark.contains(a.effect.target)).length;
    const marks = [...box.children];
    await until(() => loops(marks[1]) && loops(marks[2]));
    const shown = marks.map(loops);
    box.style.top = '-900px';
    await until(() => !loops(marks[1]) && !loops(marks[2]));
    return { shown, away: marks.map(loops) };
  });
  console.log(JSON.stringify(seen));
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
