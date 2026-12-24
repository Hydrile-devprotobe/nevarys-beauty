// E02-G — recette navigateur de BEAUTY : cinq entrées et Sac, fenêtres au clavier et avec l'historique, achat invité avec
// et sans JavaScript jusqu'au paiement SIMULÉ, états vides et d'erreur. Aucun paiement réel, base locale jetable.
// La limite réelle de 10 essais de code par adresse et par 10 minutes s'applique : au plus deux passes rapprochées.
// Avant une nouvelle série : scripts/e02/visuel/reassort.py (chaque achat simulé consomme une unité). Usage : node scripts/e02/visuel/recette_beauty.js <sortie.json>   (serveur d'audit sur PORT_AUDIT, 8000 par défaut)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP } = require('./session.js');

const res = [];
const ok = (critere, nom, reussi, detail = '') => { res.push({ critere, nom, reussi: !!reussi, detail: String(detail).replace(/\x1b\[\d+m/g, '').slice(0, 900) }); };
const chemin = (p) => new URL(p.url()).pathname;
const NAV = ['Accueil', 'Boutique', 'Univers', 'Concierge', 'Mon espace'];

const contexte = async (nav, o = {}) => {
  const c = await nav.newContext({ viewport: { width: 1280, height: 900 }, ...o }); const p = await c.newPage(); const err = [];
  p.on('pageerror', (e) => err.push(String(e))); p.on('console', (m) => { if (m.type() === 'error') err.push(m.text()); });
  return { c, p, err };
};

async function entrees(nav) {
  for (const [nom, largeur] of [['bureau', 1280], ['mobile', 390]]) {
    const { c, p } = await contexte(nav, { viewport: { width: largeur, height: 844 } });
    for (const [url, attendu] of [['/', 'Accueil'], ['/boutique/', 'Boutique'], ['/univers/', 'Univers'], ['/assistant/', 'Concierge'], ['/compte/connexion/', 'Mon espace'], ['/collections/', 'Univers'], ['/produit/kaly/', 'Boutique']]) {
      await p.goto(BEAUTY + url);
      const navs = await p.evaluate(() => [...document.querySelectorAll('nav')].filter((n) => n.getClientRects().length).map((n) => [...n.querySelectorAll('a')].filter((a) => a.getClientRects().length).map((a) => [a.innerText.trim(), a.getAttribute('aria-current')])));
      const bonne = navs.find((l) => NAV.every((x) => l.some(([t]) => t === x)));
      ok('UX1', `${nom} ${url} : cinq entrées visibles`, !!bonne, JSON.stringify(navs.map((l) => l.map((x) => x[0]))));
      const active = (bonne || []).filter((x) => x[1]).map((x) => x[0]);
      ok('UX1', `${nom} ${url} : page active annoncée`, active.length === 1 && active[0] === attendu, active.join());
      ok('UX1', `${nom} ${url} : Sac visible et réel`, await p.locator('a[href="/panier/"][data-nb=sac]:visible').count() >= 1);
    }
    await c.close();
  }
}

async function fenetres(nav) {
  const cas = [['recherche', '/boutique/', '[data-nb=recherche]:visible', '#nb-recherche'], ['filtres', '/boutique/', '.nb-filtres-ouvre', '#nb-filtres'],
    ['aperçu', '/boutique/', '[data-nb=apercu]', '#nb-apercu'], ['sac', '/boutique/', 'a[data-nb=sac]:visible', '#nb-sac']];
  for (const [nom, url, commande, dialogue] of cas) {
    const { c, p, err } = await contexte(nav); await p.goto(BEAUTY + url);
    const b = p.locator(commande).first(); const d = p.locator(dialogue);
    const repere = await b.evaluate((e) => { e.dataset.repere = '1'; e.focus(); return document.activeElement === e; });
    ok('UX2', `${nom} : commande atteinte au clavier`, repere);
    await p.keyboard.press('Enter'); await d.waitFor({ state: 'visible', timeout: 5000 }).catch(() => {});
    ok('UX2', `${nom} : Entrée ouvre la fenêtre sans quitter la page`, await d.isVisible() && chemin(p) === url, p.url());
    await p.waitForTimeout(500);
    ok('UX2', `${nom} : fenêtre nommée`, await d.evaluate((e) => !!(e.getAttribute('aria-label') || document.getElementById(e.getAttribute('aria-labelledby'))?.textContent.trim())));
    let dedans = true; for (let i = 0; i < 45; i++) { await p.keyboard.press('Tab'); dedans &&= await d.evaluate((e) => e.contains(document.activeElement) || document.activeElement === document.body); }
    ok('UX2', `${nom} : le focus reste dans la fenêtre (45 tabulations)`, dedans);
    await p.keyboard.press('Escape'); await p.waitForTimeout(450);
    ok('UX2', `${nom} : Échap ferme`, !(await d.isVisible()));
    ok('UX2', `${nom} : focus rendu à la commande`, await p.evaluate(() => document.activeElement?.dataset?.repere === '1'), await p.evaluate(() => document.activeElement?.outerHTML.slice(0, 80)));
    await b.click(); await d.waitFor({ state: 'visible', timeout: 5000 }).catch(() => {}); await p.waitForTimeout(300);
    await p.goBack(); await p.waitForTimeout(450);
    ok('UX2', `${nom} : Retour du navigateur ferme sans changer de page`, !(await d.isVisible()) && chemin(p) === url, p.url());
    ok('UX2', `${nom} : aucune erreur JavaScript`, !err.length, err.join(' | '));
    await c.close();
  }
  const { c, p, err } = await contexte(nav); await p.goto(BEAUTY + '/boutique/');
  await p.keyboard.press('Control+k'); await p.waitForTimeout(300); await p.keyboard.type('oud'); await p.waitForTimeout(900);
  ok('UX2', 'recherche : Ctrl+K puis résultats du serveur', await p.locator('#nb-recherche a[href^="/produit/"]').count() > 0);
  await p.keyboard.press('Enter'); await p.waitForURL(/\/recherche\/\?q=oud/, { timeout: 5000 }).catch(() => {});
  ok('UX2', 'recherche : Entrée mène à la page complète', /\/recherche\/\?q=oud/.test(p.url()), p.url());
  await p.goto(BEAUTY + '/boutique/'); await p.locator('.nb-filtres-ouvre').focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  await p.fill('#f-prix-min', '20000'); await p.waitForTimeout(800); const annonce = await p.locator('#nb-filtres [data-nb-nombre]').innerText();
  await p.locator('#nb-filtres form [type=submit]').first().click(); await p.waitForURL(/prix_min=20000/, { timeout: 5000 }).catch(() => {});
  const total = await p.locator('#titre-resultats').innerText();
  ok('UX2', 'filtres : compte annoncé égal au résultat du serveur', annonce.match(/\d+/)?.[0] === total.match(/(\d+)\D*$/)?.[1], `${annonce} / ${total}`);
  await p.goBack(); await p.waitForTimeout(400); ok('UX2', 'filtres : Retour revient à la boutique sans filtre', !/prix_min/.test(p.url()), p.url());
  ok('UX2', 'recherche et filtres : aucune erreur JavaScript', !err.length, err.join(' | ')); await c.close();
}

async function achat(nav, js) {
  const titre = js ? 'avec JavaScript' : 'sans JavaScript'; const { c, p, err } = await contexte(nav, { viewport: { width: 390, height: 844 }, javaScriptEnabled: js });
  await p.goto(BEAUTY + '/'); await p.locator('.nb-nav a[href="/boutique/"]').click(); await p.waitForURL(/\/boutique\//);
  await p.goto(BEAUTY + '/boutique/?q=kaly'); await p.locator('.nb-carte__lien[href="/produit/kaly/"]').click(); await p.waitForURL(/\/produit\/kaly\//);
  await p.locator('.nb-achat .nb-fiche__ajouter').click();
  if (js) { await p.locator('#nb-sac').waitFor({ state: 'visible', timeout: 6000 }).catch(() => {}); ok('UX3', `${titre} : le Sac s’ouvre après l’ajout`, await p.locator('#nb-sac').isVisible()); await p.locator('#nb-sac .nb-sac__valider').click(); } else { await p.waitForURL(/\/panier\//); await p.locator('.nb-sac__valider').click(); }
  await p.waitForURL(/\/commande\//, { timeout: 8000 }).catch(() => {}); ok('UX3', `${titre} : commande sans compte`, chemin(p) === '/commande/', p.url());
  if (chemin(p) !== '/commande/') { await c.close(); return; }
  await p.locator('.nb-choix label', { hasText: 'Douala' }).click();
  if (js) {
    const lire = (s) => p.locator(s).first().evaluate((e) => Number(e.textContent.replace(/\D/g, '')));
    const [frais, total] = [await lire('dd[data-frais]'), await lire('[data-total]')];
    ok('UX3', `${titre} : frais de la ville et total recalculés sur place`, frais === 1500 && total === 15000 + frais, `${frais} / ${total}`);
  }
  ok('UX3', `${titre} : ville choisie`, await p.locator('.nb-choix label', { hasText: 'Douala' }).locator('input').isChecked());
  await p.selectOption('#id_quartier', { index: 1 }); await p.fill('#id_nom', 'Client Recette'); await p.fill('#id_telephone', '699000000'); await p.fill('#id_email', 'client@example.com');
  await p.locator('.nb-choix label', { hasText: 'MTN' }).click(); await p.check('#id_cgv');
  await p.locator('.nb-payer').click(); await p.waitForURL(/paiement-simule/, { timeout: 8000 }).catch(() => {});
  if (/\/commande\//.test(p.url()) && !js) { await p.locator('.nb-payer').click(); await p.waitForURL(/paiement-simule/, { timeout: 8000 }).catch(() => {}); }
  ok('UX3', `${titre} : prestataire simulé atteint`, /paiement-simule/.test(p.url()), p.url().replace(BEAUTY, '') + ' ' + (await p.locator('.avis--erreur, .erreur-champ').allInnerTexts()).join(' | '));
  if (/paiement-simule/.test(p.url())) {
    await p.click('button[value=autoriser]'); await p.waitForLoadState('load'); if (!js) await p.reload();
    const t = await p.locator('main').innerText(); ok('UX3', `${titre} : paiement simulé confirmé et suivi affiché`, /Paiement confirmé/.test(t), t.slice(0, 160).replace(/\n/g, ' / '));
  }
  ok('UX3', `${titre} : aucune erreur JavaScript`, !err.length, err.join(' | ')); await c.close();
}

// Chaque geste du panier, dans le tiroir puis sur la page : l'effet est relu au serveur, jamais dans la page qui l'annonce.
async function gestes(nav, js) {
  const lieu = js ? 'tiroir' : 'page sans JavaScript'; const { c, p, err } = await contexte(nav, { javaScriptEnabled: js }); const refus = [];
  p.on('response', (r) => { if (r.status() >= 400) refus.push(`${r.status()} ${decodeURIComponent(new URL(r.url()).pathname)}`); });
  const temoin = await c.newPage(); const lire = async () => { const t = await (await temoin.goto(BEAUTY + '/panier/?fenetre=1')).text(); return [...t.matchAll(/name="sku" value="([^"]+)">\s*<button name="action" value="moins">.*?<output class="num">(\d+)/gs)].map((m) => `${m[1]}=${m[2]}`).sort().join(); };
  const zone = p.locator(js ? '#nb-sac' : 'main'); const adresse = js ? '/boutique/' : '/panier/';
  const geste = async (nom, cible, attendu) => {
    await cible.click(); let recu = ''; for (let i = 0; i < 20 && recu !== attendu; i++) { await p.waitForTimeout(150); recu = await lire(); }
    ok('UX3', `${lieu} : ${nom}`, recu === attendu && chemin(p) === adresse, `${recu} attendu ${attendu}, ${chemin(p)}`);
    if (js) { const vu = await zone.locator('.nb-pas').evaluateAll((l) => l.map((f) => `${f.elements.sku.value}=${f.querySelector('output').textContent}`).sort().join()); ok('UX3', `${lieu} : ${nom}, quantité affichée égale à celle du serveur`, vu === attendu, vu); }
  };
  for (const s of ['kaly', 'lattafa-hayaati']) { await p.goto(`${BEAUTY}/produit/${s}/`); await p.locator('.nb-achat .nb-fiche__ajouter').click(); if (js) await p.locator('#nb-sac .nb-ligne').first().waitFor(); else await p.waitForURL(/\/panier\//); }
  await p.goto(BEAUTY + adresse); if (js) { await p.locator('a[data-nb=sac]:visible').first().click(); await zone.locator('.nb-ligne').first().waitFor(); }
  const ligne = (sku) => zone.locator('.nb-ligne', { has: p.locator(`input[value="${sku}"]`) });
  await geste('ajouter une unité', ligne('KALY-01').locator('button[value=plus]'), 'KALY-01=2,LAT-HAYAATI-100=1');
  await geste('retirer une unité', ligne('KALY-01').locator('button[value=moins]'), 'KALY-01=1,LAT-HAYAATI-100=1');
  if (js) { await zone.evaluate((z) => z.querySelectorAll('button[value=plus]').forEach((b) => b.click())); await p.waitForTimeout(1500); const [s, v] = [await lire(), await zone.locator('.nb-pas output').allInnerTexts()]; ok('UX3', `${lieu} : deux gestes rapprochés, aucun perdu`, s === 'KALY-01=2,LAT-HAYAATI-100=2' && v.join() === '2,2', `${s} ; affiché ${v}`); }
  await geste('retirer un article', ligne('KALY-01').locator('button[value=retirer]'), js ? 'LAT-HAYAATI-100=2' : 'LAT-HAYAATI-100=1');
  await zone.locator('input[name=code]:visible').fill('INCONNU'); await zone.locator('form[action$="/code/"] button[type=submit]').click(); await zone.locator('.nb-sac__codes .erreur-champ').first().waitFor({ timeout: 5000 }).catch(() => {});
  ok('UX3', `${lieu} : code promotionnel inconnu, refus expliqué`, await zone.locator('.nb-sac__codes .erreur-champ').count() === 1);
  ok('UX3', `${lieu} : aucune adresse refusée ni erreur JavaScript`, !refus.length && !err.length, [...refus, ...err].join(' | '));
  if (js) {
    await p.route('**/panier/modifier/', (r) => (r.request().resourceType() === 'fetch' ? r.fulfill({ status: 503, body: '' }) : r.continue()));
    await zone.locator('button[value=plus]').click(); await p.waitForURL(/\/panier\//, { timeout: 5000 }).catch(() => {});
    ok('UX3', `${lieu} : réponse 503, le geste part une fois par l’envoi ordinaire`, await lire() === 'LAT-HAYAATI-100=3' && chemin(p) === '/panier/', `${await lire()}, ${chemin(p)}`);
    await p.unroute('**/panier/modifier/'); refus.length = 0; err.length = 0;
    await p.goto(BEAUTY + '/boutique/?q=kaly'); await p.locator('[data-nb=apercu]').first().click(); await p.locator('#nb-apercu form.nb-achat button[type=submit]').first().waitFor();
    await geste('ajout depuis l’aperçu', p.locator('#nb-apercu .nb-fiche__ajouter'), 'KALY-01=1,LAT-HAYAATI-100=3');
  }
  ok('UX3', `${lieu} : aperçu et repli, aucune adresse refusée ni erreur JavaScript`, !refus.length && !err.length, [...refus, ...err].join(' | ')); await c.close();
}

// Gestes repris par JavaScript hors du panier : chacun est exécuté et son effet constaté.
async function ecran(nav) {
  const { c, p, err } = await contexte(nav); await c.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: BEAUTY });
  const attendre = async (f, voulu) => { let r; for (let i = 0; i < 20; i++) { r = await f(); if (r === voulu) return r; await p.waitForTimeout(150); } return r; };
  const egal = async (nom, f, voulu) => { const r = await attendre(f, voulu).catch((e) => String(e)); ok('UX2', `geste : ${nom}`, r === voulu, `${r} attendu ${voulu}`); };
  await p.goto(BEAUTY + '/produit/lattafa-hayaati/');
  const position = () => p.locator('.nb-galerie__scene').evaluate((s) => Math.round(s.scrollLeft / s.clientWidth));
  await p.locator('.nb-galerie__rail a').nth(2).click(); await egal('la troisième vignette montre la troisième image', position, 2);
  await p.locator('[data-nb-vue="1"]:visible').first().click(); await egal('la flèche passe à l’image suivante', position, 3);
  await egal('la vignette courante est annoncée', () => p.locator('.nb-galerie__rail a').evaluateAll((l) => l.findIndex((x) => x.getAttribute('aria-current') === 'true')), 3);
  // Pause au milieu du défilement (appareil lent), imposée : la flèche doit repartir de l'image demandée.
  await p.goto(BEAUTY + '/produit/lattafa-hayaati/');
  await p.locator('.nb-galerie__scene').evaluate((s) => { s.scrollTo = (o) => { s.scrollLeft = s.clientWidth; setTimeout(() => { s.scrollLeft = o.left; }, 500); }; });
  await p.locator('.nb-galerie__rail a').nth(2).click(); await p.waitForTimeout(250); await p.locator('[data-nb-vue="1"]:visible').first().click();
  await egal('la flèche part de l’image demandée malgré une pause du défilement', position, 3);
  await p.goto(BEAUTY + '/produit/lattafa-hayaati/');
  await p.locator('.nb-galerie__scene').evaluate((s) => { s.scrollTo = () => { s.scrollLeft = s.clientWidth; }; }); // n'arrive jamais
  await p.locator('.nb-galerie__rail a').nth(2).click(); await p.waitForTimeout(250); await p.locator('.nb-galerie__scene').hover(); await p.mouse.wheel(-4000, 0);
  await egal('un geste reprend la main sur le défilement demandé', () => p.locator('.nb-galerie__rail a').evaluateAll((l) => l.findIndex((x) => x.getAttribute('aria-current') === 'true')), 0);
  await p.goto(BEAUTY + '/produit/lattafa-hayaati/'); await p.locator('.nb-galerie__rail a').nth(3).click(); await egal('la quatrième vignette montre la quatrième image', position, 3);
  await p.locator('[data-nb-plein]').click(); await egal('l’agrandissement ouvre la visionneuse', () => p.locator('dialog[open] img').count().then((n) => n > 0), true); await p.keyboard.press('Escape');
  await egal('Échap ferme la visionneuse', () => p.locator('dialog[open]').count(), 0);
  const q = p.locator('.nb-achat input[name=quantite]').first(); const pas = p.locator('.nb-achat [data-pas="1"]').first();
  await pas.click(); await pas.click(); await p.locator('.nb-achat [data-pas="-1"]').first().click(); await egal('la quantité suit les boutons + et −', () => q.inputValue(), '2');
  await p.locator('.nb-achat .nb-fiche__ajouter').click(); await p.locator('#nb-sac .nb-ligne').first().waitFor(); await egal('la quantité choisie arrive au panier', () => p.locator('#nb-sac .nb-pas output').first().innerText(), '2');
  await p.keyboard.press('Escape'); const partage = p.locator('[data-nb-partage]:visible').first();
  if (await partage.count()) { await partage.click(); await egal('le partage copie l’adresse du produit', () => p.evaluate(() => navigator.clipboard.readText()), BEAUTY + '/produit/lattafa-hayaati/'); }
  const onglet = p.locator('[data-nb-onglets] [role=tab]').nth(1); await onglet.click(); await egal('un onglet affiche son seul volet', () => p.locator('[data-nb-onglets] [role=tabpanel]').evaluateAll((l) => l.map((x) => +!x.hidden).join('')), await p.locator('[data-nb-onglets] [role=tabpanel]').evaluateAll((l) => l.map((x, i) => +(i === 1)).join('')));
  await p.goto(BEAUTY + '/boutique/?q=matelot'); await p.locator('[data-nb=apercu]').first().click(); await p.locator('#nb-apercu [data-nb-variante] input[name=variante]').first().waitFor();
  const choix = p.locator('#nb-apercu input[name=variante]').nth(2); const sku = await choix.getAttribute('value'); await choix.check({ force: true });
  await egal('l’aperçu suit la variante choisie', () => p.locator('#nb-apercu form.nb-achat input[name=sku]').first().getAttribute('value'), sku);
  await p.goto(BEAUTY + '/boutique/'); await p.locator('.nb-filtres-ouvre').click(); const c1 = p.locator('.nb-crystal__curseurs input[type=range]').first(); await c1.focus(); await p.keyboard.press('ArrowRight');
  await egal('le curseur de prix remplit le champ envoyé', async () => (await p.inputValue('#f-prix-min')) === (await c1.inputValue()), true);
  await p.goto(BEAUTY + '/commande/'); const quartier = p.locator('#id_quartier'); const [valeur, zone] = await quartier.evaluate((s) => { const g = [...s.querySelectorAll('optgroup')].at(-1); return [g.querySelector('option').value, g.dataset.zone]; });
  await quartier.selectOption(valeur); await egal('le quartier choisit sa ville', () => p.locator('input[name=zone]:checked').getAttribute('value', { timeout: 500 }).catch(() => ''), zone);
  await p.goto(WORKSHOP + '/comptes/connexion/'); const aide = p.locator('details[data-fermeture]').first(); await aide.locator('summary').click(); await p.keyboard.press('Escape'); await egal('WORKSHOP : Échap referme l’aide', () => aide.evaluate((d) => d.open), false);
  const oeil = p.locator('.nv-secret__voir').first(); const secret = p.locator('.nv-secret input').first();
  await oeil.click(); await egal('l’œil affiche le mot de passe', () => secret.getAttribute('type'), 'text'); await oeil.click(); await egal('l’œil le masque de nouveau', () => secret.getAttribute('type'), 'password');
  ok('UX2', 'gestes : aucune erreur JavaScript', !err.length, err.join(' | ')); await c.close();
  const session = 'var/responsive/sessions/ws-8000.json'; if (!fs.existsSync(session)) return ok('OUTIL', 'session WORKSHOP', false, session);
  const w = await contexte(nav, { storageState: session }); await w.p.goto(WORKSHOP + '/'); await w.p.keyboard.press('Control+k');
  ok('UX2', 'geste : WORKSHOP, Ctrl+K place le curseur dans la recherche', await w.p.evaluate(() => document.activeElement?.id === 'q-global'), w.p.url());
  const compte = w.p.locator('details.nw-compte'); await compte.locator('summary').click(); const ouvert = await compte.evaluate((d) => d.open); await w.p.locator('main').click({ position: { x: 5, y: 5 } }); ok('UX2', 'geste : WORKSHOP, le menu du compte s’ouvre et un clic ailleurs le ferme', ouvert && !(await compte.evaluate((d) => d.open)));
  ok('UX2', 'gestes WORKSHOP : aucune erreur JavaScript', !w.err.length, w.err.join(' | ')); await w.c.close();
}

async function etats(nav) {
  const { c, p } = await contexte(nav, { viewport: { width: 390, height: 844 } });
  const sortie = async (nom, texte, exige = true) => {
    const t = await p.locator('main, body').first().innerText(); const liens = await p.locator('main a[href^="/"]:visible, main form:visible, main button:visible').count();
    ok('UX4', nom, new RegExp(texte, 'i').test(t) && (!exige || liens > 0), `${liens} issue(s) — ${t.slice(0, 120).replace(/\n/g, ' / ')}`);
  };
  await p.goto(BEAUTY + '/panier/'); await sortie('panier vide', 'panier est vide|aucun article');
  await p.goto(BEAUTY + '/boutique/?q=zzzz'); await sortie('recherche sans résultat', 'aucun article');
  await p.goto(BEAUTY + '/recherche/?q=zzzz'); await sortie('recherche dédiée sans résultat', 'aucun');
  let r = await p.goto(BEAUTY + '/introuvable/'); ok('UX4', 'page inconnue : statut 404', r.status() === 404); await sortie('page inconnue : issue proposée', 'n’existe pas');
  r = await p.goto(BEAUTY + '/suivi/'); await p.locator('main form [type=submit]').first().click().catch(() => {}); await sortie('suivi : erreur de saisie corrigeable', 'suivi|commande');
  await p.goto(BEAUTY + '/boutique/'); await p.evaluate(() => { const f = document.createElement('form'); f.method = 'post'; f.action = '/panier/ajouter/'; document.body.append(f); f.submit(); }); await p.waitForURL(/ajouter/).catch(() => {});
  await sortie('403 (jeton absent) : issue proposée', 'refusé|expiré|autoris|session');
  await p.goto(BEAUTY + '/compte/connexion/'); let t = '';
  for (let i = 0; i < 14 && !/trop de|réessayez dans/i.test(t); i++) { await p.fill('#id_email', 'limite-recette@example.com'); await p.fill('#id_mot_de_passe', 'incorrect'); await Promise.all([p.waitForNavigation(), p.locator('main form [type=submit]').first().click()]); t = await p.locator('main').innerText(); }
  await sortie('429 (essais répétés) : attente annoncée et issue', 'trop de|réessayez dans');
  for (const f of ['indisponible.html', 'maintenance.html']) { const g = path.resolve('deploy/caddy', f); if (!fs.existsSync(g)) { ok('UX4', `503 ${f}`, false, 'fichier absent'); continue; } await p.goto('file://' + g); const x = await p.locator('body').innerText(); ok('UX4', `503 ${f} : reprise annoncée et issue`, /réessayez|quelques minutes|revenez/i.test(x) && await p.locator('a[href],button').count() > 0, x.slice(0, 140).replace(/\n/g, ' / ')); }
  await c.close();
}

(async () => {
  const nav = await chromium.launch();
  const lots = [entrees, fenetres, (n) => achat(n, true), (n) => achat(n, false), etats, (n) => gestes(n, true), (n) => gestes(n, false), ecran].filter((_, i) => !process.env.LOT || process.env.LOT.includes(i));
  await Promise.all(lots.map((f) => f(nav).catch((e) => ok('OUTIL', f.name || 'achat', false, e))));
  await nav.close();
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  const ko = res.filter((x) => !x.reussi);
  ko.forEach((x) => console.log(`KO ${x.critere} ${x.nom} — ${x.detail}`));
  for (const k of [...new Set(res.map((x) => x.critere))].sort()) { const l = res.filter((x) => x.critere === k); console.log(`${k} ${l.filter((x) => x.reussi).length}/${l.length}`); }
  process.exitCode = ko.length ? 1 : 0;
})();
