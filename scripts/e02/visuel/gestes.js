// E02 P02 V02 C07 — un geste en attente ne doit pas se perdre quand on quitte la page (réseau lent).
// Données fictives, serveur local jetable. Usage : node scripts/e02/visuel/gestes.js ; sortie 1 si un geste est perdu.
const fs = require('fs'); const { chromium } = require('playwright');
const { BEAUTY, etat } = require('./session.js');
const dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));
const LENT = { offline: false, latency: 800, downloadThroughput: -1, uploadThroughput: -1 };

(async () => {
  const nav = await chromium.launch(); let pertes = 0;
  const verdict = (ok, texte) => { console.log(`${ok ? 'ok' : 'KO'}  ${texte}`); if (!ok) pertes += 1; };
  // Thème d'étude : deux bascules (retour au choix de départ), puis la page est quittée aussitôt.
  const c = await nav.newContext(); const p = await c.newPage(); const cdp = await c.newCDPSession(p);
  await p.goto(`${BEAUTY}/compte/connexion/`);
  await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', LENT);
  const bascule = p.locator('[data-nv-etude]'); await bascule.click(); await bascule.click(); await p.goto('about:blank'); await dormir(3000);
  const theme = (await c.cookies()).find((x) => x.name === 'nv_theme')?.value;
  verdict(theme === 'imperial', `thème : deux bascules puis départ, enregistré « ${theme} » (attendu « imperial »)`);
  // Panier : « + » sur deux lignes puis « Commander » pendant que le premier envoi attend.
  fs.rmSync(`var/responsive/sessions/panier-${process.env.PORT_AUDIT || '8000'}.json`, { force: true });
  const c2 = await nav.newContext({ viewport: { width: 390, height: 844 }, storageState: await etat(nav, 'panier') }); const q = await c2.newPage();
  await q.goto(`${BEAUTY}/boutique/`); await q.locator('[data-nb="sac"]:visible').first().click(); await q.locator('#nb-sac[open] .nb-ligne').first().waitFor();
  const lire = (zone) => q.$$eval(`${zone} .nb-ligne output`, (xs) => xs.map((x) => +x.textContent));
  const avant = await lire('#nb-sac'); let envois = 0;
  await q.route('**/panier/modifier/', async (x) => { envois += 1; if (envois === 1) await dormir(1500); await x.continue().catch(() => {}); });
  for (const i of [0, 1]) await q.locator('#nb-sac .nb-ligne').nth(i).locator('button[value=plus]').click();
  await q.locator('#nb-sac a.nb-sac__valider').click(); await q.waitForURL('**/commande/**', { timeout: 15000 }); await dormir(2500);
  await q.unroute('**/panier/modifier/'); await q.goto(`${BEAUTY}/panier/`);
  const apres = await lire('main'); const attendu = avant.map((v, i) => (i < 2 ? v + 1 : v));
  verdict(avant.length > 1 && String(apres) === String(attendu), `panier : avant ${avant}, serveur ${apres} (attendu ${attendu}), envois partis ${envois}`);
  // Thème : envoi refusé, l'affichage revient au choix réellement enregistré.
  const c3 = await nav.newContext(); const s = await c3.newPage(); await s.goto(`${BEAUTY}/compte/connexion/`);
  await s.route('**/affichage/theme/', (x) => x.fulfill({ status: 500, body: '' }));
  await s.locator('[data-nv-etude]').click(); await dormir(500);
  const affiche = await s.evaluate(() => document.body.dataset.nvTheme || 'imperial');
  verdict(affiche === 'imperial', `thème refusé par le serveur : affichage « ${affiche} » (attendu « imperial »)`);
  // Panier : envoi coupé pendant que « Commander » attend. Le repli par envoi ordinaire agit une seule fois, le lien retenu
  // n'est pas suivi.
  const c4 = await nav.newContext({ viewport: { width: 390, height: 844 }, storageState: await etat(nav, 'panier') }); const t = await c4.newPage();
  await t.goto(`${BEAUTY}/boutique/`); await t.locator('[data-nb="sac"]:visible').first().click(); await t.locator('#nb-sac[open] .nb-ligne').first().waitFor();
  const base = await t.$$eval('#nb-sac .nb-ligne output', (xs) => xs.map((x) => +x.textContent)); let essais = 0;
  await t.route('**/panier/modifier/', async (x) => { essais += 1; if (essais === 1) { await dormir(800); await x.abort(); } else await x.continue(); });
  await t.locator('#nb-sac .nb-ligne').first().locator('button[value=plus]').click(); await t.locator('#nb-sac a.nb-sac__valider').click();
  await t.waitForURL('**/panier/', { timeout: 15000 }); await dormir(1500);
  const final = await t.$$eval('main .nb-ligne output', (xs) => xs.map((x) => +x.textContent)); const voulu = base.map((v, i) => (i ? v : v + 1));
  verdict(String(final) === String(voulu) && essais === 2 && new URL(t.url()).pathname === '/panier/', `panier, envoi coupé : serveur ${final} (attendu ${voulu}), tentatives ${essais}, page ${new URL(t.url()).pathname}`);
  // Panier : après un échec dont le repli n'a pas quitté la page (ici 204 ; de même au retour arrière depuis le cache), le
  // lien cliqué pendant un envoi ultérieur réussi doit encore être suivi.
  const c5 = await nav.newContext({ viewport: { width: 390, height: 844 }, storageState: await etat(nav, 'panier') }); const u = await c5.newPage();
  await u.goto(`${BEAUTY}/boutique/`); await u.locator('[data-nb="sac"]:visible').first().click(); await u.locator('#nb-sac[open] .nb-ligne').first().waitFor();
  let appels = 0;
  await u.route('**/panier/modifier/', async (x) => {
    appels += 1;
    if (appels === 1) return x.abort();
    if (appels === 2) return x.fulfill({ status: 204, body: '' });
    await dormir(1500); return x.continue();
  });
  await u.locator('#nb-sac .nb-ligne').first().locator('button[value=plus]').click(); await dormir(800);
  await u.locator('#nb-sac .nb-ligne').nth(1).locator('button[value=plus]').click(); await u.locator('#nb-sac a.nb-sac__valider').click();
  const suivi = await u.waitForURL('**/commande/**', { timeout: 6000 }).then(() => true, () => false);
  verdict(appels === 3 && suivi, `panier, après un échec sans rechargement : lien ${suivi ? 'suivi' : 'ignoré'} (attendu suivi), envois ${appels}`);
  await nav.close(); console.log(`${pertes} perte(s) de geste`); process.exit(pertes ? 1 : 0);
})();
