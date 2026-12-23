// E02-G — recette navigateur de BEAUTY : cinq entrées et Sac, fenêtres au clavier et avec l'historique, achat invité avec
// et sans JavaScript jusqu'au paiement SIMULÉ, états vides et d'erreur. Aucun paiement réel, base locale jetable.
// Avant une nouvelle série : scripts/e02/visuel/reassort.py (chaque achat simulé consomme une unité). Usage : node scripts/e02/visuel/recette_beauty.js <sortie.json>   (serveur d'audit sur PORT_AUDIT, 8000 par défaut)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY } = require('./session.js');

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
  const lots = [entrees, fenetres, (n) => achat(n, true), (n) => achat(n, false), etats].filter((_, i) => !process.env.LOT || process.env.LOT.includes(i));
  await Promise.all(lots.map((f) => f(nav).catch((e) => ok('OUTIL', f.name || 'achat', false, e))));
  await nav.close();
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  const ko = res.filter((x) => !x.reussi);
  ko.forEach((x) => console.log(`KO ${x.critere} ${x.nom} — ${x.detail}`));
  for (const k of [...new Set(res.map((x) => x.critere))].sort()) { const l = res.filter((x) => x.critere === k); console.log(`${k} ${l.filter((x) => x.reussi).length}/${l.length}`); }
  process.exitCode = ko.length ? 1 : 0;
})();
