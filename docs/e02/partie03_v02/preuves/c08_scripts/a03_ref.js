// A03 : panneau à la taille de référence (1672 × 941) et au texte 200 % sur 1280. node a03_ref.js <préfixe>
const { chromium } = require('playwright');
const V = '/home/user/nevarys-beauty/scripts/e02/visuel';
const { BEAUTY, etat } = require(`${V}/session.js`); const E = require(`${V}/ecrans.json`);
(async () => {
  const b = await chromium.launch(); const s = await etat(b, E.A03.profil);
  for (const [w, h, f, nom] of [[1672, 941, 1, 'reference'], [1280, 800, 2, 'texte200-1280'], [1224, 1285, 1, '1224']]) {
    const c = await b.newContext({ viewport: { width: w, height: h }, storageState: s, reducedMotion: 'reduce', bypassCSP: true }); const p = await c.newPage();
    await p.goto(BEAUTY + E.A03.url, { waitUntil: 'load' });
    if (f > 1) await p.addStyleTag({ content: `html{font-size:${f * 100}%!important}` });
    await p.waitForTimeout(400); const l = p.locator('.na-lien').first(); await l.scrollIntoViewIfNeeded(); await l.screenshot({ path: `${process.argv[2]}-${nom}.png`, mask: [p.locator('.na-lien .nv-saisie')] });
    await c.close();
  }
  await b.close();
})();
