// heads.js: every heading's signature, tab by tab. `heads.js rest [page ...]`: how each page looks with nobody touching it, as numbers (docs/DESIGN.md, "Page anatomy" and
// "At rest"). One line a page: the title's size and centre, the gap to its `?`, the dock, the card's four
// edges, what is in the accent though it is neither chosen nor filled, the select and field looks, and the
// words a person reads three times or more.  W=1440|1920|1024|390 node heads.js rest [page ...]
const {boot}=require('./lib.js');
const W = Number(process.env.W || 1440);
const H = { 1920: 1080, 1440: 900, 1024: 768, 390: 844 }[W] || 900;
const only = process.argv.slice(3);

const look = (scope) => {
  const root = [...document.querySelectorAll(scope)].filter((e) => e.checkVisibility()).pop();
  if (!root) return "not shown";
  const box = (e) => e.getBoundingClientRect();
  const seen = (e) => {
    const r = box(e);
    return e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && r.width > 3 && r.height > 3 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
  };
  const pen = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const rgba = (colour) => {
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = colour;
    pen.fillRect(0, 0, 1, 1);
    return [...pen.getImageData(0, 0, 1, 1).data];
  };
  const probe = document.body.appendChild(document.createElement("i"));
  probe.style.color = "var(--accent-text)";
  const accent = rgba(getComputedStyle(probe).color);
  probe.remove();
  const isAccent = (colour) => {
    const c = rgba(colour);
    return c[3] > 60 && Math.abs(c[0] - accent[0]) + Math.abs(c[1] - accent[1]) + Math.abs(c[2] - accent[2]) < 60;
  };
  const side = "#sidebar, #chat-sidebar, #doc-sidebar, #notes-rail, #skills-sidebar, #reminder-compose, #reminder-month, aside, .empty-state";
  const all = [...root.querySelectorAll("*")].filter(seen);
  const text = (e) => (e.textContent || "").trim().replace(/\s+/g, " ").slice(0, 24);
  const chosen = ".active, [aria-selected=true], [aria-pressed=true], [aria-current]:not([aria-current=false])";
  const title = all.find((e) => e.matches("h1, h2, h3") && !e.closest(side));
  const help = title && all.find((e) => e.matches("[data-help-for], [aria-label^='Help'], [aria-label^='About']") && !e.closest(side));
  const dock = all.find((e) => e.matches(".dock") && !e.closest(side));
  const card = title && title.closest(".card");
  const buttons = all.filter((e) => e.matches("button, [role=button], summary"));
  const accented = buttons.filter((e) => {
    if (e.closest(chosen)) return false;
    const c = getComputedStyle(e);
    const filled = isAccent(c.backgroundColor) && rgba(c.backgroundColor)[3] > 200;
    return !filled && (isAccent(c.color) || [...e.querySelectorAll("i")].some((i) => isAccent(getComputedStyle(i).color)));
  });
  const tally = (list, name) => {
    const count = {};
    for (const e of list) count[name(e)] = (count[name(e)] || 0) + 1;
    return Object.entries(count).sort((a, b) => b[1] - a[1]);
  };
  const field = (e) => {
    const c = getComputedStyle(e);
    return `${c.borderTopWidth === "0px" || rgba(c.borderTopColor)[3] < 6 ? "plain" : "outlined"} ${Math.round(box(e).height)}`;
  };
  const said = tally(all.filter((e) => !e.children.length && text(e).length > 2), text).filter(([, n]) => n > 2);
  const round = Math.round;
  return {
    title: title && `${text(title)} ${parseFloat(getComputedStyle(title).fontSize).toFixed(1)}/${getComputedStyle(title).fontWeight} x${round(box(title).left)} cy${round(box(title).top + box(title).height / 2)}`,
    helpGap: help && round(box(help).left - box(title).right),
    dock: dock ? `y${round(box(dock).top)} h${round(box(dock).height)}` : "none",
    card: card && `x${round(box(card).left)}-${round(box(card).right)} y${round(box(card).top)}-${round(box(card).bottom)} of ${innerHeight}`,
    accentAtRest: accented.length ? `${accented.length}: ${accented.slice(0, 8).map(text).join(", ")}` : 0,
    selects: tally(all.filter((e) => e.matches(".select-opener")), field).map(([k, n]) => `${n} ${k}`).join(", "),
    said: said.slice(0, 6).map(([k, n]) => `${n}x ${k}`).join(", "),
  };
};

const rest = async () => {
  const phone = W < 600;
  const { browser, page } = await boot({ viewport: { width: W, height: H }, hasTouch: phone, isMobile: phone });
  if (!phone) await page.mouse.move(2, H / 2);
  const say = async (name, scope) => {
    if (only.length && !only.includes(name)) return;
    await page.evaluate(() => document.activeElement && document.activeElement.blur());
    await page.waitForTimeout(150);
    console.log(W, name, JSON.stringify(await page.evaluate(look, scope)));
  };
  const go = async (tab) => {
    await page.evaluate((t) => switchTab(t), tab);
    await page.waitForTimeout(1200);
  };
  for (const tab of ["reminders", "timeline", "chat"]) {
    await go(tab);
    await say(tab, `#tab-${tab}`);
  }
  for (const tab of ["notes", "library"]) {
    await go(tab);
    const strip = `#${tab}-subtabs [role=tab], #${tab}-subtabs button`;
    const count = await page.locator(strip).count();
    for (let n = 0; n < count; n += 1) {
      const word = await page.evaluate(([s, i]) => {
        const b = document.querySelectorAll(s)[i];
        b.click();
        return b.textContent.trim().split(/\s+/)[0].toLowerCase();
      }, [strip, n]);
      await page.waitForTimeout(700);
      await say(`${tab}-${word}`, `#tab-${tab}`);
    }
  }
  await browser.close();
};
const headings=async()=>{
  const {browser,page}=await boot();
  const collect=async(label)=>{
    const r=await page.evaluate(()=>{
      const sel='h1,h2,h3,h4,h5,.setting-subhead,.dash-section-label,.eyebrow,.section-label,legend';
      const out=[];
      const els=[...document.querySelectorAll(sel)].filter(e=>e.checkVisibility&&e.checkVisibility());
      for(const e of els){
        const c=getComputedStyle(e);
        const caps=c.textTransform==='uppercase';
        // next visible element sibling that is a heading-like
        let n=e.nextElementSibling; while(n&&!(n.checkVisibility&&n.checkVisibility()))n=n.nextElementSibling;
        const nIs=n&&n.matches(sel);
        const nc=nIs?getComputedStyle(n):null;
        const sig=`${e.tagName.toLowerCase()}${e.className?'.'+[...e.classList].slice(0,2).join('.'):''} ${caps?'CAPS':'sent'} ${parseFloat(c.fontSize).toFixed(1)}px w${c.fontWeight}`;
        out.push({sig, text:e.textContent.trim().slice(0,28), adj:nIs?`${n.tagName.toLowerCase()}${n.className?'.'+[...n.classList].slice(0,2).join('.'):''} ${nc.textTransform==='uppercase'?'CAPS':'sent'} ${parseFloat(nc.fontSize).toFixed(1)}px w${nc.fontWeight}`:null, adjText:nIs?n.textContent.trim().slice(0,24):null});
      }
      return out;
    });
    const sigs={}; r.forEach(x=>{sigs[x.sig]=(sigs[x.sig]||0)+1;});
    console.log('\n== '+label+'\n'+Object.entries(sigs).sort((a,b)=>b[1]-a[1]).map(([k,n])=>n+'\t'+k).join('\n'));
    const adj=r.filter(x=>x.adj);
    if(adj.length) console.log('-- adjacent headings:\n'+adj.map(x=>`  [${x.sig}] "${x.text}"  ->  [${x.adj}] "${x.adjText}"`).join('\n'));
  };
  for(const t of [null,'notes','library','chat','graph','timeline','reminders']){ if(t){await page.click(`[data-tab="${t}"]`).catch(()=>{});await page.waitForTimeout(700);} await collect(t||'dashboard'); }
  await page.click('#settings-btn'); await page.waitForTimeout(700);
  for(const s of ['models','personas','tools','memory','websearch','appearance','preferences','data','account','extras','about']){ await page.click(`#settings-modal [data-section="${s}"]`).catch(()=>{}); await page.waitForTimeout(350); await collect('settings:'+s); }
  await browser.close();
};
(process.argv[2] === "rest" ? rest : headings)();
