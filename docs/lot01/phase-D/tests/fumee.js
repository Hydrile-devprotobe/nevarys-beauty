// Test de fumée du prototype BEAUTY (Playwright) : node fumee.js
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../prototype') + '/';
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 390, height: 844 } });
  const p = await ctx.newPage(); const errs = [];
  p.on('pageerror', e => errs.push(String(e))); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  for (const form of ['a', 'b', 'c']) {
    await p.goto(BASE + 'beauty.html?form=' + form + '#/produit/kaly'); await p.evaluate(() => NX.reinit());
    await p.goto(BASE + 'beauty.html?form=' + form + '#/produit/kaly'); await p.reload();
    if (form === 'b') { await p.click('[data-action="ouvrir-feuille"]'); }
    if (form === 'c') { await p.click('#btn-reserver'); }
    await p.fill('[name=prenom]', 'Test'); await p.fill('[name=nom]', 'Fictif'); await p.fill('[name=tel]', '6 00 00 00 00'); await p.fill('[name=quartier]', 'Akwa');
    await p.click('form[data-submit="reserver"] button[type=submit]');
    await p.waitForSelector('#ref-resa'); console.log(form, 'ok', await p.textContent('#ref-resa'), await p.evaluate(() => JSON.stringify(NXM.derniere)));
  }
  console.log('erreurs JS:', errs);
  await b.close();
})();
