const { chromium } = require('playwright');
const V = '/home/user/nevarys-beauty/scripts/e02/visuel';
const { BEAUTY, etat } = require(`${V}/session.js`); const E = require(`${V}/ecrans.json`);
(async () => {
  const b = await chromium.launch(); const s = await etat(b, E.A03.profil);
  for (const [w, h] of [[1224, 1285], [1280, 800], [1366, 768], [1440, 900], [1680, 1050], [1920, 1080], [2560, 1440], [1101, 800], [1100, 800], [768, 1024], [641, 800]]) {
    const c = await b.newContext({ viewport: { width: w, height: h }, storageState: s, bypassCSP: true }); const p = await c.newPage();
    await p.goto(BEAUTY + E.A03.url, { waitUntil: 'load' });
    console.log(w, await p.evaluate(() => { const x = document.querySelector('.na-lien'); const q = x.getBoundingClientRect(); return `panneau ${Math.round(q.width)}x${Math.round(q.height)} fond ${getComputedStyle(x).backgroundSize.split(',')[0]}`; }));
    await c.close();
  }
  await b.close();
})();
