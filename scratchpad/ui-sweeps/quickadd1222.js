// quickadd1222.js sweep (audit b2, c2 of 22 December): the everyday phrases that were saved on the wrong day or time.
// Each is typed in the reminders box (#reminder-magic) with the page's clock at 03:20 on Tuesday 22 December 2026 and
// Enter pressed: either the question is on screen and nothing is posted, or the posted body is what the words said.
// A question about one phrase must be gone when the next is typed.
//
//   BASE=http://127.0.0.1:8781 WIDTH=390 node scratchpad/ui-sweeps/quickadd1222.js
const { boot } = require('./lib');
const WIDTH = Number(process.env.WIDTH || 1440);
const ASKED = [
  ['pay card on the 5th and 20th', 'two days'],
  ['meeting on friday or saturday at 3pm', 'two days'],
  ['stretch every 2 hours', 'every 2 hours'],
  ['pay rent on the 15th of every month', 'What time'],
  ['three days before Christmas', 'What time'],
  ['lunch with Sam on 31 February at noon', 'There is no 31 February'],
];
const SAVED = [
  ['call mum at 7 tonight', 'Call mum', '2026-12-22T19:00', 'none'],
  ['wake up call tomorrow at 05:30', 'Wake up call', '2026-12-23T05:30', 'none'],
  ['gym every monday and thursday at 6pm', 'Gym', '2026-12-24T18:00', 'FREQ=WEEKLY;BYDAY=MO,TH'],
  ['take pills every weekday at 8am', 'Take pills', '2026-12-22T08:00', 'FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR'],
  ['water the plants on the 15th of every month at 9am', 'Water the plants', '2027-01-15T09:00', 'monthly'],
  ['pay rent on the 1st of each month at 9am', 'Pay rent', '2027-01-01T09:00', 'monthly'],
];

(async () => {
  const { browser, page, OUT } = await boot({ viewport: { width: WIDTH, height: WIDTH < 600 ? 844 : 900 }, clock: '2026-12-22T03:20:00', scale: 2, timezoneId: 'UTC' });
  let failed = 0;
  const check = (name, ok, detail) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok || detail === undefined ? '' : ' ' + JSON.stringify(detail)}`); };
  let posted = null;
  await page.route('**/reminders', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    posted = JSON.parse(route.request().postData());
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 1, text: posted.text, due_at: posted.due_at, priority: posted.priority, recurring: posted.recurring, done: false }) });
  });
  await page.evaluate(async () => { await switchTab('reminders'); openReminderCompose(); await ensureModule('quickAdd'); });
  const box = page.locator('#reminder-magic');
  await box.waitFor({ state: 'visible' });
  const said = () => page.evaluate(() => [...document.querySelectorAll('.qa-ask:not(.hidden)')].map((el) => el.textContent).join(' '));
  const type = async (text) => { posted = null; await box.fill(text); await page.waitForTimeout(700); };
  const enter = async () => { await box.press('Enter'); await page.waitForTimeout(900); };
  for (const [text, words] of ASKED) {
    await type(text);
    check(`no question left from before: ${text}`, (await said()) === '', await said());
    await enter();
    check(`asked, nothing saved: ${text}`, !posted && (await said()).includes(words), { posted, said: await said() });
    if (text.includes('5th and')) await page.screenshot({ path: `${OUT}/qa1222-ask-${WIDTH}.png` });
    await enter();
    check(`still held on a second Enter: ${text}`, !posted, posted);
  }
  await type('gym mon wed fri 6am');
  await enter();
  check('a bare list of days is confirmed', !posted && (await said()).includes('every week'), { posted, said: await said() });
  await page.screenshot({ path: `${OUT}/qa1222-confirm-${WIDTH}.png` });
  await enter();
  check('and kept whole on the next Enter', posted?.recurring === 'FREQ=WEEKLY;BYDAY=MO,WE,FR' && posted.due_at.startsWith('2026-12-23T06:00') && posted.text === 'Gym', posted);
  await type('pay rent on the 15th of every month');
  await enter();
  await type('5pm');
  await enter();
  check('a time alone answers the repeat', posted?.recurring === 'monthly' && posted.due_at.startsWith('2027-01-15T17:00') && posted.text === 'Pay rent', posted);
  for (const [text, title, due, recurring] of SAVED) {
    await type(text);
    if (text.includes('tonight')) await page.screenshot({ path: `${OUT}/qa1222-tonight-${WIDTH}.png` });
    await enter();
    check(`saved as said: ${text}`, posted?.text === title && posted.due_at.startsWith(due) && posted.recurring === recurring, { posted, said: await said() });
  }
  const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  check('no sideways scroll', over <= 0, over);
  //: The form's own words box asks the same question.
  posted = null;
  await page.evaluate(() => revealReminderMore?.());
  const form = page.locator('#reminder-text');
  if (check('the form is open', await form.isVisible()) !== false) {
    await form.fill('meeting on friday or saturday at 3pm');
    await page.waitForTimeout(700);
    await page.evaluate(() => reminderComposeAdd());
    await page.waitForTimeout(900);
    check('the form asks too', !posted && (await said()).includes('two days'), { posted, said: await said() });
    await form.fill('dentist tomorrow');
    await page.waitForTimeout(700);
    await page.evaluate(() => reminderComposeAdd());
    await page.waitForTimeout(900);
    check('the form asks a day its time', !posted && (await said()).includes('What time'), { posted, said: await said() });
    await page.locator('#reminder-due-nudge-up').click();
    const shown = await page.evaluate(() => document.getElementById('reminder-due').value);
    await page.evaluate(() => reminderComposeAdd());
    await page.waitForTimeout(900);
    check('a time set by hand answers it, on the day the words name', posted?.text === 'Dentist' && posted.due_at.startsWith(`2026-12-23T${shown.slice(11, 16)}`), { posted, shown });
  }
  await browser.close();
  console.log(failed ? `${failed} failed` : 'all pass');
  process.exit(failed ? 1 : 0);
})();
