// Driver for tests/test_first_steps_layout_l589.py: the first-run Dashboard's two columns, measured at 1440 and 1000.
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const out = {};
  for (const w of [1440, 1000]) {
    const { page, browser } = await boot({ viewport: { width: w, height: 900 } });
    await page.waitForTimeout(2500);
    const read = () => page.evaluate(() => {
      const box = (s) => { const r = document.querySelector(s).getBoundingClientRect(); return { top: r.top, height: r.height }; };
      const i = document.querySelector('#first-steps-name');
      const c = document.createElement('canvas').getContext('2d');
      const cs = getComputedStyle(i);
      c.font = cs.fontSize + ' ' + cs.fontFamily;
      return { steps: box('.dash-first-steps'), cap: box('#dash-grid > .dash-widget'), field: i ? i.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) : 0, text: i ? c.measureText(i.placeholder).width : 0 };
    });
    const open = await read();
    await page.click('.first-steps-fold');
    await page.waitForTimeout(700);
    const fold = await page.evaluate(() => { const r = document.querySelector('.dash-first-steps').getBoundingClientRect(); const g = document.querySelector('#dash-grid > .dash-widget').getBoundingClientRect(); return { stepsTop: r.top, capTop: g.top }; });
    out[w] = { open, fold };
    await browser.close();
  }
  console.log(JSON.stringify(out));
})();
