// L-general-594: a contact sheet of the companion's acts for a fresh-eyes reader. Plays each act of NAME_MARK_BUDDY_ACTS
// on the bottom bar (or floating where it needs it) and saves a crop of the figure to $SCRATCH/sheet/NN-act.png,
// numbered, never named in the picture, so the reader names what each is doing from the figure alone.
// Env: KIND (atlas), SCRATCH. Then tile with scratchpad/ui-sweeps/actsheet.py.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate((k) => { const b = $('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); }, process.env.KIND || 'atlas');
  await page.waitForTimeout(4000);
  const acts = await page.evaluate(() => Object.entries(NAME_MARK_BUDDY_ACTS).map(([k, v]) => [k, v.poses]));
  let i = 0;
  for (const [act, poses] of acts) {
    const pose = poses.includes('stand') ? 'stand' : poses[0];
    const box = await page.evaluate(async ([act, pose]) => {
      const b = document.getElementById('nm-buddy');
      const top = document.getElementById('status-bar').getBoundingClientRect().top;
      DOMTokenList.prototype.remove.call(b.classList, 'nmb-sleep', 'nmb-drowsy');
      nameMarkBuddyAct('');
      nameMarkBuddyMoveTo(b, { kind: 'yours', pose, legs: '', x: 600, y: Math.round(pose === 'float' ? 400 : top - NMB_FEET + 1) }, true);
      await new Promise((r) => setTimeout(r, 1200));
      nameMarkBuddyAct(act);
      await new Promise((r) => setTimeout(r, 1600));
      const r = b.getBoundingClientRect();
      return { x: Math.max(0, r.left - 40), y: Math.max(0, r.top - 30), width: r.width + 80, height: r.height + 60 };
    }, [act, pose]);
    i += 1;
    await page.screenshot({ path: `${process.env.SCRATCH}/sheet/${String(i).padStart(2, '0')}-${act}.png`, clip: box });
  }
  console.log(acts.length, 'acts');
  await browser.close();
})();
