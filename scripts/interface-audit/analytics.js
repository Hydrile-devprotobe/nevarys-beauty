// D12 — analyses, graphique accessible et interactif, rapports CSV/PDF, planification (base d'audit jetable).
const { chromium } = require('playwright');
const W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const texte = async p => (await p.textContent('main')).replace(/\s+/g, ' ');
async function workshop(b, mail, largeur = 1440) {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 }, acceptDownloads: true }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
const CLES = ['ventes', 'commandes', 'produits', 'clients', 'geographie', 'stocks', 'paiements', 'fidelite', 'conversions'];
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  const [cd, d] = await workshop(b, 'direction@nevarys.test'); d.on('pageerror', e => erreurs.push(String(e)));
  await d.goto(W + '/analytics/');
  ok('vue d’ensemble : indicateurs, définitions et réconciliation', /CA net/.test(await texte(d)) && /Définitions des indicateurs/.test(await texte(d)) && (/Réconcilié/.test(await texte(d)) || /Écart à examiner/.test(await texte(d))));
  await d.screenshot({ path: `${CAPT}/d12-analytics-1440.png`, fullPage: true });
  const barres = d.locator('.barre');
  ok('graphique : groupe nommé, un seul arrêt de tabulation et tableau équivalent', (await d.locator('svg[role=group][tabindex="0"]').count()) >= 1 && (await d.locator('details summary').count()) >= 1 && (await barres.count()) >= 7 && (await d.locator('.barre[tabindex]').count()) === 0);
  await d.locator('svg[data-barres]').focus(); await d.keyboard.press('ArrowRight'); await d.keyboard.press('ArrowRight');
  ok('graphique interactif au clavier : lecture de la valeur', /:\s*[\d\s  ]+/.test(await d.textContent('[data-lecture]')) && !/Flèches/.test(await d.textContent('[data-lecture]')) && (await d.locator('.barre--active').count()) === 1);
  await d.locator('details summary').first().click(); await d.screenshot({ path: `${CAPT}/d12-graphique-tableau-1440.png` });
  for (const cle of CLES) { await d.goto(W + `/analytics/${cle}/`); ok(`analyse ${cle} accessible`, (await d.locator('h1').count()) === 1 && (await d.locator('.tuile').count()) >= 1); await d.screenshot({ path: `${CAPT}/d12-analyse-${cle}-1440.png`, fullPage: true }); }
  // période
  await d.goto(W + '/analytics/ventes/?du=2020-01-01&au=2020-01-31');
  ok('période personnalisée appliquée', /Jan 2020|janv/i.test(await texte(d)));
  // rapport CSV et PDF
  await d.goto(W + '/rapports/generer/?vue=ventes');
  await d.selectOption('#id_format', 'csv');
  const [dlCsv] = await Promise.all([d.waitForEvent('download'), d.getByRole('button', { name: 'Générer' }).click()]);
  ok('rapport CSV téléchargé', /\.csv$/.test(dlCsv.suggestedFilename()), dlCsv.suggestedFilename());
  await d.goto(W + '/rapports/generer/?vue=paiements'); await d.selectOption('#id_format', 'pdf');
  const [dlPdf] = await Promise.all([d.waitForEvent('download'), d.getByRole('button', { name: 'Générer' }).click()]);
  ok('rapport PDF téléchargé', /\.pdf$/.test(dlPdf.suggestedFilename()), dlPdf.suggestedFilename());
  await d.goto(W + '/rapports/historique/'); ok('historique des exports', /CSV/.test(await texte(d)) && /PDF/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d12-historique-1440.png`, fullPage: true });
  await d.goto(W + '/rapports/planifies/'); await d.selectOption('#id_vue', 'ventes'); await d.selectOption('#id_frequence', 'hebdo'); await nav(d, d.getByRole('button', { name: 'Planifier' }).click());
  ok('rapport planifié', /Prochaine génération/.test(await texte(d)) && /Hebdo|Chaque semaine/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d12-planifies-1440.png`, fullPage: true });
  await d.goto(W + '/rapports/'); await d.screenshot({ path: `${CAPT}/d12-centre-1440.png`, fullPage: true });
  // droits
  const [cc, c] = await workshop(b, 'catalogue@nevarys.test');
  ok('Catalogue : analytics refusées, performance des campagnes autorisée', (await c.goto(W + '/analytics/')).status() === 403 && (await c.goto(W + '/analytics/campagnes/')).status() === 200);
  await c.screenshot({ path: `${CAPT}/d12-campagnes-1440.png`, fullPage: true });
  for (const w of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const [cw, s] = await workshop(b, 'direction@nevarys.test', w);
    for (const chemin of ['/analytics/', ...CLES.map(k => `/analytics/${k}/`), '/analytics/campagnes/', '/rapports/', '/rapports/generer/', '/rapports/planifies/', '/rapports/historique/']) { await s.goto(W + chemin); await s.waitForLoadState('networkidle'); const x = await debordement(s); if (x > 1) ok(`WORKSHOP ${chemin} ${w}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
