// E02-E — recette navigateur de l'étude Quiet Luxury : bascule sans rechargement ni perte de saisie, réversible ; replis
// opaques (transparence réduite, contraste forcé, flou non pris en charge). Usage : node scripts/e02/visuel/quiet.js
const { chromium } = require('playwright');
const { BEAUTY, etat } = require('./session.js');

(async () => {
  const nav = await chromium.launch(); const r = {}; const ctx = await nav.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage(); let chargements = 0; p.on('framenavigated', () => { chargements += 1; });
  await p.goto(`${BEAUTY}/compte/connexion/`); const avant = chargements; const champ = p.locator('main input:not([type=hidden])').first();
  await champ.fill('saisie en cours'); const fond = () => p.evaluate(() => [document.body.dataset.nvTheme || 'imperial', getComputedStyle(document.body).backgroundColor, getComputedStyle(document.body).getPropertyValue('--nv-surface-page').trim()].join(' '));
  r.depart = await fond(); const b = p.locator('[data-nv-etude]'); await b.focus(); await p.keyboard.press('Enter');
  r.quiet = await fond(); r.annonce = await b.getAttribute('aria-pressed'); await p.keyboard.press('Enter'); r.retour = await fond();
  r.saisie = await champ.inputValue(); r.rechargements = chargements - avant;
  // On ne recharge qu'une fois les envois du thème terminés ou annulés : sinon le rendu dépend de la vitesse du serveur.
  let ouverts = 0; const duTheme = (x) => x.url().endsWith('/affichage/theme/'); p.on('request', (x) => { if (duTheme(x)) ouverts += 1; });
  for (const fin of ['requestfinished', 'requestfailed']) p.on(fin, (x) => { if (duTheme(x)) ouverts -= 1; });
  const enregistre = async () => { do { await p.waitForTimeout(50); } while (ouverts > 0); };
  await enregistre(); await p.reload(); await p.route('**/affichage/theme/', async (x) => { if (/quiet/.test(x.request().postData())) await p.waitForTimeout(600); await x.continue().catch(() => {}); });
  await b.click(); await b.click(); await enregistre(); await p.reload(); r.dernier_choix = await fond(); await p.unroute('**/affichage/theme/');
  await b.click(); await enregistre(); await p.reload(); r.apres_rechargement = await fond(); r.identique = r.depart === r.retour;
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
  await cdp.send('Emulation.setEmulatedMedia', { features: [] });
  // Page rendue dans le thème cible (feuille en service non bloquante) : retour à Imperial puis de nouveau, sur un panier
  // rempli, sans perdre le défilement, le focus, la quantité affichée ni recharger la page.
  const c2 = await nav.newContext({ viewport: { width: 390, height: 844 }, storageState: await etat(nav, 'panier') }); const q = await c2.newPage(); let n2 = 0; q.on('framenavigated', () => { n2 += 1; });
  await c2.addCookies([{ name: 'nv_theme', value: 'quiet', url: BEAUTY }]); await q.goto(`${BEAUTY}/panier/`); await q.waitForLoadState('load');
  r.panier_lignes = await q.locator('main .nb-ligne').count();
  const etatPanier = () => q.evaluate(() => ({ fond: getComputedStyle(document.body).getPropertyValue('--nv-surface-page').trim(), defilement: scrollY,
    focus: document.activeElement?.getAttribute('data-nv-etude') || '', texte: document.querySelector('main').innerText.replace(/\s+/g, ' ') }));
  const charges = n2; const b2 = q.locator('[data-nv-etude]'); await b2.focus(); await q.evaluate(() => scrollTo(0, 120)); await q.waitForTimeout(100);
  const depart = await etatPanier(); await q.keyboard.press('Enter'); await q.waitForTimeout(200); const imperial = await etatPanier();
  await q.keyboard.press('Enter'); await q.waitForTimeout(200); const retour = await etatPanier();
  r.panier_depart = depart.fond; r.panier_imperial = imperial.fond; r.panier_retour = retour.fond;
  r.panier_conserve = [imperial, retour].every((x) => x.texte === depart.texte && x.defilement === depart.defilement && x.focus === depart.focus) && r.panier_lignes > 1 && /FCFA/.test(depart.texte);
  r.panier_rechargements = n2 - charges;
  await nav.close(); console.log(JSON.stringify(r, null, 1));
  const opaque = (x) => !/rgba/.test(x) && /flou=none/.test(x);
  const ok = r.identique && r.saisie === 'saisie en cours' && r.rechargements === 0 && r.annonce === 'true' && r.quiet.startsWith('quiet') && r.quiet !== r.depart && r.apres_rechargement === r.quiet && r.dernier_choix === r.depart && opaque(r.transparence_reduite) && opaque(r.sans_flou) && r.contraste_force && r.animations === 0
    && r.panier_depart.toLowerCase() === '#1a1317' && r.panier_imperial.toLowerCase() === '#29151b' && r.panier_retour === r.panier_depart && r.panier_conserve && r.panier_rechargements === 0;
  console.log(ok ? 'conforme' : 'NON CONFORME'); process.exit(ok ? 0 : 1);
})();
