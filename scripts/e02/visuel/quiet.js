// E02-E — recette navigateur de l'étude Quiet Luxury : bascule sans rechargement ni perte de saisie, réversible ; replis
// opaques (transparence réduite, contraste forcé, flou non pris en charge). Usage : node scripts/e02/visuel/quiet.js
const { chromium } = require('playwright');
const { BEAUTY } = require('./session.js');

(async () => {
  const nav = await chromium.launch(); const r = {}; const ctx = await nav.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage(); let chargements = 0; p.on('framenavigated', () => { chargements += 1; });
  await p.goto(`${BEAUTY}/compte/connexion/`); const avant = chargements; const champ = p.locator('main input:not([type=hidden])').first();
  await champ.fill('saisie en cours'); const fond = () => p.evaluate(() => [document.body.dataset.nvTheme || 'imperial', getComputedStyle(document.body).backgroundColor, getComputedStyle(document.body).getPropertyValue('--nv-surface-page').trim()].join(' '));
  r.depart = await fond(); const b = p.locator('[data-nv-etude]'); await b.focus(); await p.keyboard.press('Enter');
  r.quiet = await fond(); r.annonce = await b.getAttribute('aria-pressed'); await p.keyboard.press('Enter'); r.retour = await fond();
  r.saisie = await champ.inputValue(); r.rechargements = chargements - avant;
  const enregistres = (n) => { let vus = 0; return p.waitForResponse((x) => x.url().endsWith('/affichage/theme/') && (vus += 1) === n); };
  await p.reload(); await p.route('**/affichage/theme/', async (x) => { if (/quiet/.test(x.request().postData())) await p.waitForTimeout(600); await x.continue(); });
  await Promise.all([enregistres(2), b.click().then(() => b.click())]); await p.reload(); r.dernier_choix = await fond(); await p.unroute('**/affichage/theme/');
  await Promise.all([enregistres(1), b.click()]); await p.reload(); r.apres_rechargement = await fond(); r.identique = r.depart === r.retour;
  await p.goto(`${BEAUTY}/composants/`); const cdp = await ctx.newCDPSession(p);
  const verre = () => p.evaluate(() => { const s = getComputedStyle(document.querySelector('.nv-matiere--verre')); return `${s.backgroundColor} flou=${s.backdropFilter}`; });
  r.verre = await verre();
  await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-transparency', value: 'reduce' }] }); r.transparence_reduite = await verre();
  await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'forced-colors', value: 'active' }] });
  r.contraste_force = await p.evaluate(() => [...document.querySelectorAll('.nv-matiere')].map((x) => { const s = getComputedStyle(x); return s.backgroundImage === 'none' && s.backdropFilter === 'none'; }).every(Boolean));
  await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  r.animations = await p.evaluate(() => document.getAnimations().length);
  // Navigateur sans flou : on retire la règle @supports de la feuille chargée, le fond opaque doit subsister.
  r.sans_flou = await p.evaluate(() => { for (const f of document.styleSheets) for (let i = f.cssRules.length - 1; i >= 0; i--) if (f.cssRules[i].conditionText?.includes('backdrop-filter')) f.deleteRule(i); const s = getComputedStyle(document.querySelector('.nv-matiere--verre')); return `${s.backgroundColor} flou=${s.backdropFilter}`; });
  await nav.close(); console.log(JSON.stringify(r, null, 1));
  const opaque = (x) => !/rgba/.test(x) && /flou=none/.test(x);
  const ok = r.identique && r.saisie === 'saisie en cours' && r.rechargements === 0 && r.annonce === 'true' && r.quiet.startsWith('quiet') && r.quiet !== r.depart && r.apres_rechargement === r.quiet && r.dernier_choix === r.depart && opaque(r.transparence_reduite) && opaque(r.sans_flou) && r.contraste_force && r.animations === 0;
  console.log(ok ? 'conforme' : 'NON CONFORME'); process.exit(ok ? 0 : 1);
})();
