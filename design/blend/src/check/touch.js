// touch.js <width>x<height> <out> step...: one page under a finger (coarse pointer), where the live browser has a mouse.
// Steps: tab:<name>, js:<expression>, tap:<selector>, at:<x>,<y>, m (measure and take the picture <out><n>).
const { open } = require('./h.js');
const fs = require('fs');
const measure = fs.readFileSync(__dirname + '/measure.js', 'utf8');
(async () => {
  const [size, out, ...steps] = process.argv.slice(2);
  const [width, height] = size.split('x').map(Number);
  const { b, p } = await open({ phone: true, vp: { width, height } });
  let n = 0;
  for (const s of steps) {
    const [, kind, arg] = /^(\w+):?(.*)$/s.exec(s);
    try {
      if (kind === 'tab') await p.evaluate((t) => switchTab(t), arg);
      if (kind === 'js') { const r = await p.evaluate(arg); if (typeof r === 'string') console.log(r); }
      if (kind === 'tap') await p.locator(arg).first().tap({ timeout: 3000 });
      if (kind === 'at') await p.touchscreen.tap(...arg.split(',').map(Number));
      await p.waitForTimeout(700);
      if (kind === 'm') { console.log(out + ++n, await p.evaluate(measure)); await p.screenshot({ path: `${process.env.SCRATCH}/shots/${out}${n}-${width}.png` }); }
    } catch (e) { console.log('FAIL', s, e.message.split('\n')[0]); }
  }
  if (p.errs.length) console.log('ERRORS', p.errs.join('\n'));
  await b.close();
})();
