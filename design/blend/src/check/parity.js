// parity.js <width>: every control of today's app, per tab, and whether the blend still offers it. One browser per design.
const { boot } = require('/home/user/tessellate/scratchpad/ui-sweeps/lib.js');
const W=+process.argv[2]||1366, ph=W<600;
const TABS=['dashboard','notes','library','reminders','timeline','graph','chat'];
const collect=()=>{const out=[];const seen=e=>{const r=e.getBoundingClientRect();return r.width>3&&r.height>3&&e.checkVisibility({visibilityProperty:true})&&!e.closest('[aria-hidden="true"]')};
 for(const e of document.querySelectorAll('button,a[href],input:not([type=hidden]),select,textarea,summary,[role=button],[role=tab],[role=radio],[role=menuitem]')){ if(e.closest('.entry-list>li,.library-grid,#timeline-feed .timeline-row,#conversation-list,.chat-empty,.dash-widget li,.recent,svg,.timeline-day,#blend-floor'))continue;
  const vis=seen(e);const key=e.id||((e.closest('[id]')?.id||'')+'>'+(e.getAttribute('aria-label')||e.title||e.textContent.trim()||e.placeholder||e.className).replace(/\d+/g,'#').slice(0,50)); out.push([key,vis,(e.getAttribute('aria-label')||e.textContent.trim()||e.title||'').slice(0,40)])}
 return out};
async function run(d){process.env.THEME='dark';const {page,browser}=await boot({viewport:{width:W,height:ph?844:768},...(ph?{hasTouch:true,isMobile:true}:{})});
 await page.evaluate(x=>localStorage.setItem('design',x),d==='blend'?'blend':'');if(d==='blend'){await page.reload({waitUntil:'domcontentloaded'})}await page.waitForTimeout(3000);
 const res={};for(const t of TABS){await page.evaluate(x=>switchTab(x),t);await page.waitForTimeout(1300);
  if(t==='notes')await page.evaluate(()=>[...document.querySelectorAll('#entry-list .entry-title')].find(e=>/Harbor launch plan/.test(e.textContent))?.click()),await page.waitForTimeout(1000);
  res[t]=await page.evaluate(collect);
  await page.keyboard.press('Escape').catch(()=>{});
 }
 if(d==='blend'&&!ph){await page.evaluate(()=>{switchTab('dashboard')});await page.waitForTimeout(800);
  for(const sel of ['.blend-foot > button:last-child','.blend-new']){await page.evaluate(s=>document.querySelector(s).click(),sel);await page.waitForTimeout(400);res['menu'+sel]=await page.evaluate(()=>[...document.querySelectorAll('#blend-more-menu [role=menuitem],#blend-more-menu button')].map(b=>[b.dataset.presses||b.textContent.trim(),true,b.textContent.trim()]));await page.keyboard.press('Escape')}}
 await browser.close();return res}
(async()=>{const [n,b]=await Promise.all([run('now'),run('blend')]);
 for(const [k,v] of Object.entries(b))if(k.startsWith('menu'))console.log('##',k,v.map(x=>x[2]).join(' | '));
 const lost={};for(const t of TABS){const B=new Map();for(const [k,v] of b[t])B.set(k,(B.get(k)||false)||v);
  for(const [k,v,l] of n[t])if(v&&!B.get(k))(lost[k]??={l,gone:!B.has(k),t:[]}).t.push(t)}
 for(const [k,v] of Object.entries(lost))console.log(v.gone?'GONE  ':'hidden',k.padEnd(46),v.l.padEnd(36),v.t.join(','))})()
