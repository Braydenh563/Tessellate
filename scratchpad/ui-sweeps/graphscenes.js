// A 2x picture of each 3D scene of the graph, on an invented notebook made here and thrown away (nothing of it is kept in git).
//   node scratchpad/ui-sweeps/graphscenes.js [out dir] [40,500] [dark,light] [galaxy,brain,islands,city,spiral,ocean]
// Starts its own server per notebook (ports 8871 up), writes <out>/<notes>-<theme>-<scene>.png, all of them on one <out>/sheet.png, and prints each frame's numbers.
const { execFileSync, spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const [, , out = '/tmp/scenes', sizes = '40,500', themes = 'dark', scenes = 'galaxy,brain,islands,city,spiral,ocean'] = process.argv;
fs.mkdirSync(out, { recursive: true });
process.env.SCRATCH = out;
const ROOT = path.resolve(__dirname, '../..');
const port = Number(process.env.PORT || 8871);
const DATES = `import sqlite3,sys,random,glob,datetime,json,math
dbp=[p for p in glob.glob(sys.argv[1]+'/**/*.db',recursive=True)][0]
n=int(sys.argv[2]); R=random.Random(n); db=sqlite3.connect(dbp); now=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
ids=[r[0] for r in db.execute('select id from entries order by id')]
print(dbp,len(ids))
span=420 if n>100 else 150
for i,e in enumerate(ids):
    c=now-datetime.timedelta(days=span*(1-(i+1)/len(ids))**1.0+R.random()*6, hours=R.randint(0,14))
    if R.random()<.12: c=now-datetime.timedelta(days=R.choice([20,95,96,97,200]) if n>100 else R.choice([20,60,61]),hours=R.random()*9)
    u=c+(now-c)*(R.random()**2 if R.random()<.5 else 0)
    f=lambda d:d.strftime('%Y-%m-%d %H:%M:%S.%f')
    db.execute('update entries set created_at=?,updated_at=?,edited_at=? where id=?',(f(c),f(u),f(u),e))
db.commit()
`;
const notebook = async(n)=>{ let sd=n; const R=()=>((sd=(sd*1103515245+12345)&0x7fffffff)/0x7fffffff);
 const C={Garden:['Tomato bed','Compost heap','Rain barrel','Seed swap','Pruning roses','Frost dates'],Reading:['Slow reading','A novel about maps','Library loans','Margin notes','Essay on attention'],Kitchen:['Sourdough timing','Lentil soup','Knife care','Pickled onions'],Work:['Quarterly plan','Onboarding steps','Meeting with design','Budget draft','Release notes','Interview questions'],Travel:['Night train','Packing list','Harbour walk','Ferry times'],Music:['Scales practice','Setlist','Chord shapes'],Health:['Sleep log','Running route','Stretching'],Ideas:['Kite with a camera','Tiny museum','Paper computer']};
 const w=[.2,.17,.1,.22,.1,.07,.06,.08], names=Object.keys(C); const words='light water early quiet river table window small paper note later before again north garden kettle page train winter letter'.split(' ');
 const cat=[]; for(let i=0;i<n;i++){let r=R(),k=0;while(r>w[k]&&k<7){r-=w[k];k++}cat.push(k)}
 const ids=[]; for(let i=0;i<n;i+=20){ const got=await Promise.all(cat.slice(i,i+20).map(async(k,j)=>{const name=C[names[k]]; const t=name[(i+j)%name.length]+(n>60?' '+(1+Math.floor((i+j)/name.length)):''); const len=Math.floor(8+R()**4*900); const r=await api('/entries',{method:'POST',body:JSON.stringify({category:names[k],content:'# '+t+'\n\n'+Array.from({length:len},()=>words[Math.floor(R()*words.length)]).join(' ')})}); return (await r.json()).id})); ids.push(...got)}
 let links=0; const L=[]; for(let q=0;q<n*1.5;q++){ const a=Math.floor(R()*n); if(a%7===3) continue; const same=cat.map((c,i)=>i).filter(i=>i%7!==3&&(R()<.85?cat[i]===cat[a]:true)); const b=same[Math.floor(R()**2.6*same.length)]; if(b!==undefined&&b!==a) L.push([ids[a],ids[b]])}
 const err=new Set(); for(let i=0;i<L.length;i+=20) await Promise.all(L.slice(i,i+20).map(async([a,b])=>{try{const r=await api(`/entries/${a}/links`,{method:'POST',body:JSON.stringify({target_id:b})}); if(r.ok)links++; else err.add(r.status+(await r.text()).slice(0,150))}catch(e){err.add(String(e).slice(0,150))}}));
 return {notes:ids.length,links,err:[...err].slice(0,2)}};

(async () => {
  for (const [k, many] of sizes.split(',').entries()) {
    const [at, dir] = [port + k, fs.mkdtempSync(path.join(out, `notes${many}-`))];
    execFileSync('bash', [path.join(__dirname, 'serve.sh'), String(at), dir], { stdio: 'ignore' });
    process.env.BASE = `http://127.0.0.1:${at}`;
    delete require.cache[require.resolve('./lib.js')];
    const { boot } = require('./lib.js');
    try {
      for (const [t, theme] of themes.split(',').entries()) {
        process.env.THEME = theme;
        const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
        if (!t) {
          console.log(many, JSON.stringify(await page.evaluate(notebook, Number(many))));
          execFileSync(path.join(ROOT, '.venv/bin/python'), ['-c', DATES, dir, many]);
        }
        await page.evaluate((kind) => { prefs.set('graph-layout', kind); switchTab('graph'); }, scenes.split(',')[0]);
        await page.waitForTimeout(2500);
        for (const kind of scenes.split(',')) {
          await page.evaluate((value) => {
            const pick = document.getElementById('graph-layout');
            pick.value = value;
            pick.dispatchEvent(new Event('change', { bubbles: true }));
          }, kind);
          await page.waitForTimeout(2200);
          const said = await page.evaluate(() => ({ kind: gcTab.tree?.solid?.kind, painter: gcTab.timing.painter, ms: Math.round(gcTab.timing.lastFrame) }));
          await page.locator('#graph-card').screenshot({ path: `${out}/${many}-${theme}-${kind}.png` });
          console.log(many, theme, JSON.stringify(said));
        }
        await browser.close();
      }
    } finally {
      const own = spawnSync('pgrep', ['-f', `[u]vicorn.*--port ${at}`]).stdout.toString().trim().split('\n').filter(Boolean);
      for (const pid of own) process.kill(Number(pid));
      fs.rmSync(dir, { recursive: true, force: true });
    }
  }
  await sheet();
  process.exit(0);
})();

//: One contact sheet: a row a scene, a column for each notebook in each theme.
async function sheet() {
  const columns = sizes.split(',').flatMap((many) => themes.split(',').map((theme) => `${many}-${theme}`));
  const shots = scenes.split(',').flatMap((kind) => columns.map((column) => `${column}-${kind}.png`));
  const file = path.join(out, 'sheet.html');
  fs.writeFileSync(file, `<body style="margin:0;display:grid;gap:8px;grid-template-columns:repeat(${columns.length},720px);background:#888">
${shots.map((shot) => `<img src="${shot}" style="width:100%">`).join('\n')}`);
  const browser = await require('playwright').chromium.launch();
  const page = await browser.newPage({ viewport: { width: columns.length * 728 - 8, height: 900 } });
  await page.goto(`file://${path.resolve(file)}`);
  await page.screenshot({ path: path.join(out, 'sheet.png'), fullPage: true });
  await browser.close();
  fs.rmSync(file);
}
