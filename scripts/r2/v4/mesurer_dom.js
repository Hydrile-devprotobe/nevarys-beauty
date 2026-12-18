// LOT R2 V04 — boîtes DOM des objets (attribut data-obj) à la largeur native de la maquette.
// Usage : node scripts/r2/v4/mesurer_dom.js <url> <largeur> <sortie.json>
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [url, largeur, sortie, cartes] = process.argv.slice(2);
  const CARTE = cartes ? JSON.parse(fs.readFileSync(cartes, 'utf8')) : null;
  const nav = await chromium.launch();
  const ctx = await nav.newContext({ viewport: { width: +largeur, height: 1491 }, reducedMotion: 'reduce', locale: 'fr-FR', deviceScaleFactor: 1, bypassCSP: true });
  const p = await ctx.newPage();
  await p.goto(url, { waitUntil: 'load' });
  if (process.env.MASQUE_BANDEAUX) await p.addStyleTag({ content: '.nv3-env,.nv3-banniere,.bandeau-env,.w-env{display:none!important}' });
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(500);
  const res = await p.evaluate((carte) => {
    const lire = (id, e) => { const r = e.getBoundingClientRect(); return { id, x: Math.round(r.x + scrollX), y: Math.round(r.y + scrollY), w: Math.round(r.width), h: Math.round(r.height), visible: r.width > 0 && r.height > 0 }; };
    if (!carte) return [...document.querySelectorAll('[data-obj]')].map((e) => lire(e.dataset.obj, e));
    const out = [];
    for (const [id, [sel, i]] of Object.entries(carte)) { const e = document.querySelectorAll(sel)[i || 0]; if (e) out.push(lire(id, e)); }
    return out;
  }, CARTE);
  fs.writeFileSync(sortie, JSON.stringify(res));
  console.log(res.length + ' objets');
  await nav.close();
})();
