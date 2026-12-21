// L-general-594: a contact sheet of the companion's acts for a fresh-eyes reader. Plays each act of NAME_MARK_BUDDY_ACTS
// on the bottom bar (or floating where it needs it) and saves a crop of the figure to $SCRATCH/sheet/NN-act.png,
// numbered, never named in the picture, so the reader names what each is doing from the figure alone; then tiles 36 to a
// sheet-N.png (number only) and writes key.txt (number, act) kept apart. Env: KIND (atlas), SCRATCH.
const fs = require('fs');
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
  const dir = `${process.env.SCRATCH}/sheet`;
  fs.writeFileSync(`${dir}/key.txt`, acts.map(([a], k) => `${String(k + 1).padStart(2, '0')} ${a}`).join('\n') + '\n');
  const files = fs.readdirSync(dir).filter((f) => /^\d\d-.*\.png$/.test(f)).sort();
  for (let s = 0; s < files.length; s += 36) {
    const urls = files.slice(s, s + 36).map((f) => [f.slice(0, 2), 'data:image/png;base64,' + fs.readFileSync(`${dir}/${f}`).toString('base64')]);
    const out = await page.evaluate(async (list) => {
      const c = document.createElement('canvas'); c.width = 6 * 190; c.height = Math.ceil(list.length / 6) * 220;
      const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#000'; g.font = '14px sans-serif';
      for (const [i, [n, url]] of list.entries()) {
        const im = new Image(); im.src = url; await im.decode();
        const x = (i % 6) * 190; const y = Math.floor(i / 6) * 220; const k = Math.min(182 / im.width, 192 / im.height, 1);
        g.drawImage(im, x + 4, y + 24, im.width * k, im.height * k); g.fillText(n, x + 6, y + 16); g.strokeStyle = '#ccc'; g.strokeRect(x, y, 190, 220);
      }
      return c.toDataURL('image/png').split(',')[1];
    }, urls);
    fs.writeFileSync(`${dir}/sheet-${s / 36 + 1}.png`, Buffer.from(out, 'base64'));
  }
  console.log(acts.length, 'acts');
  await browser.close();
})();
