// Vérifie le bandeau de connexion perdue de BEAUTY (B122) dans Chromium. Base d'audit jetable uniquement.
const { chromium } = require('playwright');
const B = 'http://beauty.localhost:8000';
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  for (const [l, h] of [[1280, 800], [390, 844]]) {
    const ctx = await b.newContext({ viewport: { width: l, height: h }, reducedMotion: 'reduce' });
    const p = await ctx.newPage();
    await p.goto(B + '/boutique/');
    const bandeau = p.locator('[data-reseau]');
    ok(`${l}px : masqué quand le réseau est présent`, !(await bandeau.isVisible()));
    await ctx.setOffline(true);
    await p.waitForTimeout(200);
    ok(`${l}px : visible hors connexion, annoncé (role=status)`, (await bandeau.isVisible()) && (await bandeau.getAttribute('role')) === 'status');
    if (l === 390) await p.screenshot({ path: '/home/user/nevarys-beauty/docs/v7/captures/B122-hors-connexion-390.png' });
    ok(`${l}px : bouton « Réessayer » ≥ 36 px et lisible`, (await p.locator('[data-reseau-recharger]').boundingBox()).height >= 36);
    await ctx.setOffline(false);
    await p.waitForTimeout(200);
    ok(`${l}px : masqué au retour du réseau`, !(await bandeau.isVisible()));
    const debord = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    ok(`${l}px : aucun débordement horizontal`, debord <= 1);
    await ctx.close();
  }
  await b.close();
})();
