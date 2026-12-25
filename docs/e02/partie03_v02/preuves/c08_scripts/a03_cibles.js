// A03 : libellé cliquable (il appartient au bouton), cible ronde >= 44 px, ordre du focus.
const { chromium } = require('playwright');
const V = '/home/user/nevarys-beauty/scripts/e02/visuel';
const { BEAUTY, etat } = require(`${V}/session.js`); const E = require(`${V}/ecrans.json`);
(async () => {
  const b = await chromium.launch(); const s = await etat(b, E.A03.profil);
  for (const [w, h, f] of [[390, 844, 2], [1280, 800, 2], [640, 400, 1], [320, 700, 1], [1672, 941, 1]]) {
    const c = await b.newContext({ viewport: { width: w, height: h }, storageState: s, bypassCSP: true }); const p = await c.newPage();
    await p.goto(BEAUTY + E.A03.url, { waitUntil: 'load' });
    if (f > 1) await p.addStyleTag({ content: `html{font-size:${f * 100}%!important}` });
    await p.waitForTimeout(300);
    const cibles = await p.evaluate(() => [...document.querySelectorAll('.na-lien ul .nv-rond')].map((x) => {
      const l = x.querySelector('span:not(.sr-only)'); l.scrollIntoView({ block: 'center' }); const q = l.getBoundingClientRect();
      const sous = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2); const r = x.getBoundingClientRect();
      return `${l.textContent.trim()} ${Math.round(r.width)}x${Math.round(r.height)} libellé->${x.contains(sous) ? 'bouton' : 'AUTRE'}`;
    }));
    await p.locator('.na-lien ul .nv-rond').first().focus(); const ordre = [];
    for (let i = 0; i < 3; i += 1) { ordre.push(await p.evaluate(() => document.activeElement.textContent.trim().split('\n')[0].trim().slice(0, 14))); await p.keyboard.press('Tab'); }
    console.log(`${w}px texte ${f * 100} % : ${cibles.join(' ; ')} | focus : ${ordre.join(' > ')}`);
    await c.close();
  }
  await b.close();
})();
