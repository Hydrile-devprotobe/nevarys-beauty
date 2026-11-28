// Composants transversaux V7 en Chromium : feuille du bas (390 px), toasts, infobulle au clavier, panneau de recherche
// WORKSHOP, transitions de page déclarées, mouvement réduit. Serveur d'audit : bash scripts/responsive/serveurs.sh
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const resultats = [];
const ok = (n, c, d = '') => { resultats.push(c); console.log(`${c ? '✔' : '✘'} ${n}${d ? ' — ' + d : ''}`); };
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP beauty.localhost 127.0.0.1, MAP workshop.localhost 127.0.0.1'] });
  // BEAUTY 390 px : filtres en feuille du bas
  const m = await (await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })).newPage();
  await m.goto(B + '/boutique/');
  const filtresCaches = !(await m.locator('#filtres-catalogue').isVisible());
  await m.getByRole('button', { name: 'Filtres et tri' }).click();
  await m.waitForTimeout(400);
  const ouverte = await m.locator('#filtres-catalogue.panneau--ouvert').isVisible();
  const box = await m.locator('#filtres-catalogue').boundingBox();
  ok('T009 feuille du bas : masquée puis ouverte en bas d’écran', filtresCaches && ouverte && box && Math.abs(box.y + box.height - 844) <= 1 && box.height <= 844 * 0.86, `y=${Math.round(box?.y ?? 0)} h=${Math.round(box?.height ?? 0)}`);
  await m.keyboard.press('Escape');
  ok('T009 Échap referme et rend le focus', !(await m.locator('#filtres-catalogue.panneau--ouvert').count()) && await m.evaluate(() => document.activeElement?.dataset?.panneau === 'filtres-catalogue'));
  await m.screenshot({ path: process.argv[2] ? `${process.argv[2]}/T009-feuille.png` : '/dev/null' }).catch(() => undefined);
  // Toast : ajout au panier
  await m.goto(B + '/boutique/'); await m.locator('.carte-produit a').first().click();
  const ajouter = m.getByRole('button', { name: /Ajouter au panier/ }).first();
  if (await ajouter.count()) { await ajouter.click(); await m.waitForLoadState(); }
  ok('T010 toast affiché puis disparition automatique', await m.locator('ul.toasts li').count() > 0 && (await m.waitForTimeout(7200), await m.locator('ul.toasts li').count()) === 0);
  // Squelette : images retardées de 1,5 s → fond animé puis retrait au chargement
  const lent = await (await b.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  await lent.route(/\.(webp|jpe?g|png|avif)(\?|$)/, async r => { await new Promise(f => setTimeout(f, 1500)); await r.continue(); });
  await lent.goto(B + '/boutique/', { waitUntil: 'domcontentloaded' }); await lent.waitForTimeout(300);
  const pendant = await lent.locator('.squelette').count();
  await lent.waitForTimeout(3000);
  // Une image chargée n'a plus de squelette ; les images différées hors écran gardent le leur jusqu'à leur chargement.
  const residus = await lent.evaluate(() => [...document.querySelectorAll('.squelette img')].filter(i => i.complete && i.naturalWidth).length);
  const charges = await lent.evaluate(() => [...document.querySelectorAll('.carte-produit img')].filter(i => i.complete && i.naturalWidth).length);
  ok('T013/T014 squelette pendant le chargement puis retiré', pendant > 0 && charges > 0 && residus === 0, `pendant=${pendant} chargées=${charges} résidus=${residus}`);
  // Transition de page déclarée
  ok('T030 transition de page déclarée (@view-transition)', await m.evaluate(() => [...document.styleSheets].some(s => { try { return [...s.cssRules].some(r => r.cssText.includes('view-transition')); } catch { return false; } })));
  // Mouvement réduit : pas d'animation de toast
  const r = await (await b.newContext({ viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' })).newPage();
  await r.goto(B + '/boutique/'); await r.getByRole('button', { name: 'Filtres et tri' }).click();
  ok('Mouvement réduit : feuille sans animation', (await r.locator('#filtres-catalogue').evaluate(e => getComputedStyle(e).animationName)) === 'none');
  // WORKSHOP : connexion (MFA facultatif en audit), panneau de recherche, infobulle au clavier
  const w = await (await b.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  await w.goto(W + '/comptes/connexion/');
  {
    await w.fill('input[name=username]', 'direction@nevarys.test'); await w.fill('input[name=password]', 'Prune-et-Or-2026!');
    await Promise.all([w.waitForNavigation(), w.click('button[type=submit]')]);
    await w.goto(W + '/'); await w.getByRole('button', { name: 'Recherche globale' }).click();
    const panneau = w.locator('#panneau-recherche.panneau--ouvert');
    const pb = await panneau.boundingBox();
    ok('T008 panneau latéral à droite (≥ 900 px)', !!pb && pb.x + pb.width >= 1279 && pb.x > 600, `x=${Math.round(pb?.x ?? 0)}`);
    await w.keyboard.press('Escape');
    await w.goto(W + '/finance/');
    await w.locator('.infobulle').first().focus();
    ok('T019 infobulle visible au focus clavier', await w.locator('.infobulle [role=tooltip]').first().evaluate(e => getComputedStyle(e).visibility === 'visible'));
  }
  await b.close();
  console.log(`\n${resultats.filter(Boolean).length}/${resultats.length}`);
  process.exit(resultats.every(Boolean) ? 0 : 1);
})();
