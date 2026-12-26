// Three runs of each screensaver scene side by side, each from another seed: do two visits look like two places?
// BASE=http://127.0.0.1:9001 OUT=/tmp/seeds [ONLY=lake,deep] [SEEDS=11,22,33] [HOUR=day] node seedsheet.js
const fs = require('fs');
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ width: 1366, height: 768 });
  const seeds = (process.env.SEEDS || '11,2222,333333').split(',').map(Number);
  const ids = process.env.ONLY ? process.env.ONLY.split(',') : await page.evaluate(() => screensaverScenes.filter((one) => one.group !== 'saver').map((one) => one.id));
  fs.mkdirSync(process.env.OUT, { recursive: true });
  for (const id of ids) {
    const url = await page.evaluate(async ([id, seeds, hour]) => {
      await screensaverDo('fetch', id);
      const sheet = Object.assign(document.createElement('canvas'), { width: 640 * seeds.length, height: 360 });
      const ctx = sheet.getContext('2d');
      for (const [i, seed] of seeds.entries()) {
        const layer = Object.assign(document.createElement('div'), { className: 'screensaver screensaver-aside' });
        document.body.append(layer);
        Object.assign(screensaverScene, { hold: ['fair'], seed });
        const drawn = screensaverScene(layer, { hour, colours: 'look', moves: 'usual', who: 'none', time: false, scene: id }, { small: true });
        Object.assign(screensaverScene, { hold: null, seed: 0 });
        await drawn.ready;
        drawn.kit.once(0.016);
        for (const one of layer.querySelectorAll('canvas')) ctx.drawImage(one, i * 640, 0, 636, 358);
        drawn.stop(); layer.remove();
      }
      return sheet.toDataURL('image/jpeg', 0.82);
    }, [id, seeds, process.env.HOUR || 'day']).catch((error) => { console.log(id, String(error).slice(0, 200)); return ''; });
    if (url) fs.writeFileSync(`${process.env.OUT}/${id}.jpg`, Buffer.from(url.split(',')[1], 'base64'));
  }
  await browser.close();
})();
