// A03 : capture du panneau « Mon dernier lien » aux trois agrandissements de zoom.js. node a03_capture.js <préfixe>
const { chromium } = require('playwright'); const path = require('path');
const V = '/home/user/nevarys-beauty/scripts/e02/visuel';
const { BEAUTY, etat } = require(`${V}/session.js`); const E = require(`${V}/ecrans.json`);
(async () => {
  const b = await chromium.launch(); const s = await etat(b, E.A03.profil);
  for (const [w, h, f, nom] of [[390, 844, 2, 'texte200-390'], [1280, 800, 2, 'texte200-1280'], [640, 400, 1, 'zoom200'], [1224, 1285, 1, 'normal'], [320, 700, 2, 'texte200-320']]) {
    const c = await b.newContext({ viewport: { width: w, height: h }, storageState: s, reducedMotion: 'reduce', bypassCSP: true }); const p = await c.newPage();
    await p.goto(BEAUTY + E.A03.url, { waitUntil: 'load' });
    if (f > 1) await p.addStyleTag({ content: `html{font-size:${f * 100}%!important}` });
    await p.waitForTimeout(300);
    const l = p.locator('.na-lien').first(); await l.scrollIntoViewIfNeeded(); await l.screenshot({ path: `${process.argv[2]}-${nom}.png` });
    console.log(nom, await p.evaluate(() => [...document.querySelectorAll('.na-lien .nv-rond>span:not(.sr-only)')].map((x) => { const q = x.getBoundingClientRect(); const P = x.closest('.na-lien').getBoundingClientRect(); return `${x.textContent.trim()} [${Math.round(q.left - P.left)}..${Math.round(q.right - P.left)}]/${Math.round(P.width)} y=${Math.round(q.top - P.top)}`; }).join(' ; ')));
    await c.close();
  }
  await b.close();
})();
