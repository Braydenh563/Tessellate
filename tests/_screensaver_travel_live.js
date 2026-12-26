// The measure behind tests/test_screensaver_travel_1223.py: where every thing a scene draws is on the screen at two places
// of its camera, a little apart and at the same moment, so how much of the camera's way it goes (its share) is known; what
// is new in the view as the camera goes on; whether a place is the same place when it is come back to. Prints one JSON
// object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), SCENES (names, comma between), FLAT (the 2D stage).
const { boot } = require(process.env.SWEEPS + '/lib.js');

//: Runs in the page: what one scene draws, asked of the two stages it draws with.
async function measure([id, flat]) {
  await screensaverDo('fetch', id);
  const usual = await screensaverDo('read');
  const nap = () => new Promise((go) => setTimeout(go));
  const open = async (seed, hour = 'day') => {
    Object.assign(screensaverScene, { seed, hold: ['fair'], flat: Boolean(flat) });
    const layer = Object.assign(document.createElement('div'), { className: 'screensaver' });
    document.body.append(layer);
    const scene = screensaverScene(layer, { ...usual, scene: id, hour, who: 'none', time: false, logo: false, moves: 'usual' });
    await scene.ready;
    const { kit } = scene;
    kit.halt();
    kit.go = () => {};
    const names = new Map(Object.entries(kit.pictures).map(([name, pic]) => [pic, name]));
    const cells = new Map(Object.entries(kit.cells).map(([name, cell]) => [cell, name]));
    let calls = [];
    for (const [where, stage] of [['back', kit.back], ['front', kit.front]]) {
      const [layerOf, copyOf, spriteOf, drawOf] = [stage.layer, stage.copy, stage.sprite, stage.draw];
      const note = (kind, name, x, y, w, h, alpha, more = {}) => calls.push({ where, kind, name, x: Math.min(x, x + w), y, w: Math.abs(w), h, alpha, ...more });
      stage.layer = function (pic, box, look) { note('layer', names.get(pic) || '?', ...box, look?.alpha ?? 1, { sway: look?.sway?.[0] ? look.sway[3] || 1.5 : 0 }); return layerOf.call(this, pic, box, look); };
      stage.copy = function (pic, box, look) { if (names.has(pic)) note('layer', names.get(pic), ...box, look?.tone?.[3] ?? 1); return copyOf.call(this, pic, box, look); };
      stage.sprite = function (sheet, cell, x, y, w, h, turn, tint, alpha = 1, add) { note('sprite', cells.get(cell) || names.get(sheet.picture) || '?', x - w / 2, y - h / 2, w, h, alpha, { turn: turn || 0, whole: names.has(sheet.picture) }); return spriteOf.call(this, sheet, cell, x, y, w, h, turn, tint, alpha, add); };
      stage.draw = function (name, fs, values, box, ...rest) { if (name === 'flame') note('draw', name, ...box, 1); return drawOf.call(this, name, fs, values, box, ...rest); };
    }
    //: One picture with the camera at `x`, no time gone by.
    const at = (x) => {
      kit.place.camera = () => { kit.cam.x = x; kit.cam.y = 0; };
      calls = [];
      kit.once(0);
      return calls;
    };
    return { kit, at, close: () => { scene.stop(); layer.remove(); } };
  };
  const seen = (one, w) => one.x < w && one.x + one.w > 0;
  const shown = (list, w) => list.filter((one) => one.kind === 'layer' && seen(one, w));
  const print = (list, w) => shown(list, w).map((one) => `${one.name} ${Math.round(one.x)} ${Math.round(one.y)} ${Math.round(one.w)}`).join('|');

  const one = await open(7);
  const { kit, at } = one;
  const w = kit.size[0];
  const own = kit.place.camera;
  const before = kit.cam.x;
  for (let i = 0; i < 300; i += 1) { kit.t += 0.2; own(kit, 0.2); }
  const out = { endless: Boolean(kit.place.endless), room: Math.max(0, kit.wide - w), goes: kit.cam.x - before, shares: [] };
  out.travels = out.endless || out.room > 1;
  const reach = out.endless ? 12000 : out.room;
  //: A while in, so what comes and goes by itself has come.
  kit.place.camera = () => {};
  for (let i = 0; i < 40; i += 1) { kit.t += 2; kit.once(0.05); }
  const STEP = 6;
  const twice = (x) => {
    //: Both lists are of the same things unless one came into the row between the two; then a little further on.
    for (let from = x; from < x + 400; from += 23) {
      const [a, b] = [at(from), at(from + STEP)];
      if (a.length === b.length && a.every((call, i) => call.name === b[i].name && call.where === b[i].where)) return a.map((call, i) => ({ ...call, share: (call.x - b[i].x) / STEP }));
    }
    return null;
  };
  if (out.travels) for (const part of [0.05, 0.4, 0.85]) {
    const list = twice(Math.min(reach * part, Math.max(0, reach - 430)));
    out.shares.push(list && list.filter((call) => call.alpha > 0.02 && seen(call, w)).map((call) => ({ where: call.where, kind: call.kind, name: call.name, share: +call.share.toFixed(3), x: Math.round(call.x), y: Math.round(call.y), h: Math.round(call.h) })));
    await nap();
  }
  if (out.travels) {
    //: On and on in small steps: what was not there a step ago has to have come in at an edge, or be only a breath of itself
    //: yet, coming out of the haze (the palace of Atlantis, a hundredth stronger at each step).
    const GO = 24;
    let last = null;
    out.pops = [];
    for (let x = 0; x < Math.min(reach, 6000); x += GO) {
      const now = shown(at(x), w);
      if (last) for (const call of now) {
        const was = last.some((old) => old.name === call.name && Math.abs(old.w - call.w) < 1 && Math.abs(old.y - call.y) < 1 && old.x - call.x > -1 && old.x - call.x < GO * 2.6);
        if (!was && call.alpha > 0.1 && call.x < w - GO * 2.6 && call.x + call.w > GO * 2.6) out.pops.push(`${call.name} at ${Math.round(call.x)} (${Math.round(x)})`);
      }
      last = now;
      if (x % 480 === 0) await nap();
    }
    out.pops = out.pops.slice(0, 12);
    //: There and back again.
    const first = print(at(reach * 0.2), w);
    at(reach * 0.8);
    out.same = first === print(at(reach * 0.2), w);
  }
  const looks = [];
  if (out.endless) for (let i = 0; i < 12; i += 1) { looks.push(print(at(i * 4000), w)); await nap(); }
  out.places = [looks.length, new Set(looks).size];
  //: What hangs, over three seconds with the camera still: the middle of each one's top, and how far it turned.
  out.hangs = {};
  const hung = (x) => {
    for (const call of at(x)) if (call.kind === 'sprite' && call.whole && call.name !== 'moon' && Math.abs(call.turn) < 1) {
      const [cx, cy] = [call.x + call.w / 2, call.y + call.h / 2];
      const top = [cx + Math.sin(call.turn) * call.h / 2, cy - Math.cos(call.turn) * call.h / 2];
      const one = (out.hangs[`${call.name} ${x} ${Math.round(top[0] / 8)} ${Math.round(call.h / 40)}`] ||= { name: call.name, x: [], y: [], turn: [], tall: [], foot: [] });
      one.x.push(top[0]); one.foot.push(cx - Math.sin(call.turn) * call.h / 2); one.y.push(top[1]); one.turn.push(call.turn); one.tall.push(call.h);
    }
  };
  const swing = kit.t;
  for (const part of out.travels ? [0, 0.2, 0.4, 0.6, 0.8, 1] : [0]) { for (let i = 0; i < 12; i += 1) { kit.t += 0.25; hung(Math.round(Math.min(reach, 8000) * part)); } await nap(); }
  kit.t = swing;
  out.hangs = Object.values(out.hangs).map((one) => ({ name: one.name, seen: one.x.length, foot: +(Math.max(...one.foot) - Math.min(...one.foot)).toFixed(2), off: +Math.max(Math.max(...one.x) - Math.min(...one.x), Math.max(...one.y) - Math.min(...one.y)).toFixed(2), turn: +Math.max(...one.turn.map(Math.abs)).toFixed(3), bends: Math.max(...one.tall) - Math.min(...one.tall), above: Math.max(...one.y) < 0 }));
  //: Each flame, by what is drawn after it and where the floor (or the ground) under it begins.
  out.fires = [];
  if (out.travels) for (let x = 0; x <= Math.min(reach, 9000) && out.fires.length < 4; x += 300) {
    const list = at(x);
    list.forEach((call, i) => { if (call.name === 'flame' && seen(call, w)) out.fires.push({ foot: Math.round(call.y + call.h), head: Math.round(call.y), after: [...new Set(list.slice(i).filter((one) => one.kind === 'layer' && one.where === call.where && seen(one, w)).map((one) => `${one.name}@${Math.round(one.y)}`))].slice(0, 6) }); });
  }
  const here = at(out.endless ? 3000 : out.room * 0.5);
  const kinds = (list) => shown(list, w).map((call) => `${call.name}${out.endless ? ' ' + Math.round(call.x) : ''}`).join('|');
  const pixels = (k) => { const c = document.createElement('canvas'); [c.width, c.height] = [48, 27]; const g = c.getContext('2d'); g.drawImage(k.back.canvas, 0, 0, 48, 27); return [...g.getImageData(0, 0, 48, 27).data]; };
  const mine = [kinds(here), pixels(kit)];
  one.close();
  //: Another start.
  const two = await open(4242);
  const there = two.at(out.endless ? 3000 : out.room * 0.5);
  const other = [kinds(there), pixels(two.kit)];
  two.close();
  out.differs = { things: mine[0] !== other[0], picture: +(mine[1].reduce((sum, v, i) => sum + Math.abs(v - other[1][i]), 0) / mine[1].length).toFixed(2) };
  return out;
}

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1600, height: 900 }, serviceWorkers: 'block' });
  const out = {};
  await page.evaluate(() => ensureModule('screensaver'));
  for (const id of process.env.SCENES.split(',')) out[id] = await page.evaluate(measure, [id, process.env.FLAT]);
  await browser.close();
  process.stdout.write(`\n${JSON.stringify(out)}\n`);
})().catch((error) => { console.error(error); process.exit(1); });
