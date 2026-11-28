// Menu WORKSHOP regroupé (8 groupes) dans Chromium : Direction et Catalogue, 1440 px et 390 px.
const { chromium } = require('playwright');
const W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
let echecs = 0;
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) echecs++; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function connecter(b, email, largeur, hauteur) {
  const c = await b.newContext({ viewport: { width: largeur, height: hauteur } });
  const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/');
  await p.fill('input[name=username]', email); await p.fill('input[name=password]', 'Prune-et-Or-2026!');
  await nav(p, p.click('button[type=submit]'));
  return [c, p];
}
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  let [c, p] = await connecter(b, 'direction@nevarys.test', 1440, 900);
  const groupes = await p.locator('#w-menu details.w-groupe > summary').allTextContents();
  ok('Direction : 8 groupes', groupes.length === 8, groupes.join(' · '));
  const liens = await p.locator('#w-menu a').count();
  ok('Direction : menu court', liens <= 25, `${liens} liens`);
  ok('Direction : bloc « À traiter »', await p.locator('[data-a-traiter]').isVisible());
  ok('1440 : aucun débordement', (await debordement(p)) <= 0);
  await p.waitForTimeout(700); await p.screenshot({ path: `${CAPT}/menu-v7-direction-1440.png`, fullPage: false });
  await nav(p, p.locator('#w-menu a', { hasText: 'Finance' }).click());
  const onglets = await p.locator('nav.w-sections a').allTextContents();
  ok('Finance : onglets de section', onglets.length === 6, onglets.join(' · '));
  ok('Finance : groupe Pilotage ouvert, Marketing replié', await p.locator('details[data-groupe="pilotage"]').evaluate(d => d.open) && !(await p.locator('details[data-groupe="marketing"]').evaluate(d => d.open)));
  await nav(p, p.locator('nav.w-sections a', { hasText: 'Rapprochement' }).click());
  ok('Onglet Rapprochement : courant et entrée Finance active', (await p.locator('nav.w-sections a[aria-current="page"]').textContent()).trim() === 'Rapprochement' && (await p.locator('#w-menu a[aria-current="page"]').textContent()).includes('Finance'));
  await p.locator('details[data-groupe="marketing"] > summary').click();
  ok('Groupe replié s’ouvre au clic', await p.locator('details[data-groupe="marketing"]').evaluate(d => d.open));
  await p.waitForTimeout(700); await p.screenshot({ path: `${CAPT}/menu-v7-finance-1440.png`, fullPage: false });
  await c.close();

  [c, p] = await connecter(b, 'direction@nevarys.test', 390, 844);
  ok('390 : menu replié derrière le bouton', !(await p.locator('#w-menu').isVisible()));
  await p.locator('.w-bouton-menu').click();
  ok('390 : menu ouvert, groupes visibles', await p.locator('details[data-groupe="ventes"]').isVisible());
  await nav(p, p.locator('#w-menu a', { hasText: 'PRIVILÈGE' }).click());
  ok('390 : onglets PRIVILÈGE défilables sans débordement de page', (await p.locator('nav.w-sections a').count()) >= 6 && (await debordement(p)) <= 0);
  await p.waitForTimeout(700); await p.screenshot({ path: `${CAPT}/menu-v7-privilege-390.png`, fullPage: false });
  await c.close();

  [c, p] = await connecter(b, 'catalogue@nevarys.test', 1440, 900);
  const g2 = await p.locator('#w-menu details.w-groupe > summary').allTextContents();
  ok('Catalogue : groupes limités à ses droits', !g2.includes('Pilotage') && !g2.includes('Administration') && g2.includes('Catalogue'), g2.join(' · '));
  ok('Catalogue : tous ses groupes ouverts (peu d’entrées)', (await p.locator('#w-menu details.w-groupe:not([open])').count()) === 0);
  await c.close();
  await b.close();
  console.log(`${echecs ? 'ÉCHECS : ' + echecs : 'TOUT VERT'}`);
  process.exitCode = echecs ? 1 : 0;
})();
