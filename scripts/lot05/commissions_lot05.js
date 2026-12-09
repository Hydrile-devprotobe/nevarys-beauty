// LOT 05 — écrans WORKSHOP des commissions SIMULÉES (Finance : liste, détail, règles, rapprochement, après-vente ;
// Affiliés : corrections) et pages de l'espace affilié du LOT 05 (commissions simulées, sécurité, aide, mot de passe
// oublié) dans Chromium aux 10 largeurs (320 → 1920) : statut HTTP, débordement horizontal, axe-core (WCAG 2.2 A/AA,
// contrôle automatique seulement, aucune conformité revendiquée), cibles tactiles ≥ 44 px, erreurs console, absence
// de script en ligne, bandeau SIMULATION, 7 rubriques, page d'erreur de saisie (400) contrôlée elle aussi.
// Variables : BASE, WBASE, MDP (mot de passe aléatoire de l'exécution), SORTIE (captures, facultatif).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const B = process.env.BASE; const W = process.env.WBASE; const MDP = process.env.MDP; const SORTIE = process.env.SORTIE || '';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const LARGEURS = [320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920];
const PUBLIQUES = [['mot-de-passe-oublie', '/affilies/mot-de-passe-oublie/']];
const ESPACE = [['commissions', '/affilies/commissions/'], ['securite', '/affilies/securite/'], ['aide', '/affilies/aide/']];
const WORKSHOP = [['commissions', '/finance/commissions/'], ['regles', '/finance/commissions/regles/'],
  ['rapprochement', '/finance/commissions/rapprochement/'], ['apres-vente', '/finance/apres-vente/'],
  ['corrections', '/affilies/corrections/']];
const TRANSITION_INTERROMPUE = /^InvalidStateError: Transition was aborted because of invalid state/;
const echecs = []; const mesures = [];
const verifier = (cond, m) => { if (!cond) echecs.push(m); };

async function contexte(nav, largeur, extra = {}) {
  const ctx = await nav.newContext({ viewport: { width: largeur, height: 900 }, locale: 'fr-FR', ...extra });
  const p = await ctx.newPage();
  p.erreurs = [];
  p.on('console', m => { if (m.type() === 'error' && !TRANSITION_INTERROMPUE.test(m.text())) p.erreurs.push(m.text()); });
  p.on('pageerror', e => { if (!TRANSITION_INTERROMPUE.test(String(e))) p.erreurs.push(String(e)); });
  return p;
}

async function controler(p, nom, largeur, prefixe) {
  await p.evaluate(() => Promise.all(document.getAnimations().map(a => a.finished.catch(() => null))));
  const debord = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  verifier(debord <= 0, `${prefixe}/${nom}@${largeur} : débordement horizontal ${debord}px`);
  await p.evaluate(AXE);
  const v = await p.evaluate(async () => (await axe.run(document, { runOnly: { type: 'tag',
    values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })).violations
    .map(x => `${x.id}(${x.impact})×${x.nodes.length}: ${x.nodes[0].target.join(' ')}`));
  verifier(v.length === 0, `${prefixe}/${nom}@${largeur} : axe ${v.join(' | ')}`);
  const petites = await p.evaluate(() => [...document.querySelectorAll('main .btn, main button')]
    .filter(e => e.offsetParent !== null).map(e => [e.textContent.trim().slice(0, 30), e.getBoundingClientRect().height])
    .filter(([, h]) => h < 44));
  verifier(petites.length === 0, `${prefixe}/${nom}@${largeur} : cibles < 44 px ${JSON.stringify(petites.slice(0, 3))}`);
  const enLigne = await p.evaluate(() => document.querySelectorAll('script:not([src])').length
    + document.querySelectorAll('[onclick],[onsubmit],[onload]').length);
  verifier(enLigne === 0, `${prefixe}/${nom}@${largeur} : ${enLigne} script(s) ou gestionnaire(s) en ligne (CSP)`);
  verifier(p.erreurs.length === 0, `${prefixe}/${nom}@${largeur} : erreurs console ${p.erreurs.join(' | ')}`);
  mesures.push({ zone: prefixe, nom, largeur, debord, axe: v.length, petites: petites.length });
  if (SORTIE) await p.screenshot({ path: path.join(SORTIE, `l05-${prefixe}-${nom}-${largeur}.png`), fullPage: true });
}

async function connecterAffilie(p, email) {
  await p.goto(`${B}/affilies/connexion/`);
  await p.fill('input[name=email]', email); await p.fill('input[name=mot_de_passe]', MDP);
  await Promise.all([p.waitForNavigation(), p.click('main button[type=submit]')]);
}

async function connecterWorkshop(p, email) {
  await p.goto(`${W}/comptes/connexion/`);
  await p.fill('input[name=username]', email); await p.fill('input[name=password]', MDP);
  await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]);
}

(async () => {
  for (const v of ['BASE', 'WBASE', 'MDP']) if (!process.env[v]) throw new Error(`${v} requis`);
  if (SORTIE) fs.mkdirSync(SORTIE, { recursive: true });
  const nav = await chromium.launch();
  for (const largeur of LARGEURS) {
    // 1. page publique puis espace de l'affilié (commissions SIMULÉES)
    let p = await contexte(nav, largeur);
    for (const [nom, url] of PUBLIQUES) {
      const r = await p.goto(`${B}${url}`);
      verifier(r.status() === 200, `public/${nom}@${largeur} : statut ${r.status()}`);
      await controler(p, nom, largeur, 'public');
    }
    await connecterAffilie(p, 'recette-affilie@example.com');
    for (const [nom, url] of ESPACE) {
      const r = await p.goto(`${B}${url}`);
      verifier(r.status() === 200, `espace/${nom}@${largeur} : statut ${r.status()}`);
      if (nom === 'commissions') {
        verifier(await p.locator('main').getByText('SIMULATION', { exact: true }).count() >= 1, `espace/commissions@${largeur} : bandeau SIMULATION absent`);
        verifier(await p.locator('main button:has-text("Retirer")').isDisabled(), `espace/commissions@${largeur} : retrait actif`);
      }
      await controler(p, nom, largeur, 'espace');
    }
    await p.context().close();
    // 2. WORKSHOP — Finance (propose, traite) : écrans, détail, page d'erreur de saisie
    p = await contexte(nav, largeur);
    await connecterWorkshop(p, 'recette-finance@example.com');
    for (const [nom, url] of WORKSHOP) {
      const rr = await p.goto(`${W}${url}`);
      verifier(rr.status() === 200, `workshop/${nom}@${largeur} : statut ${rr.status()}`);
      await controler(p, nom, largeur, 'workshop');
    }
    await p.goto(`${W}/finance/commissions/`);
    const detail = await p.locator('main a[href*="/finance/commissions/"]').filter({ hasNotText: /règles|contrôle|rapprochement/i }).first().getAttribute('href');
    verifier(!!detail, `workshop/detail@${largeur} : aucun lien de détail`);
    if (detail) { const rd = await p.goto(`${W}${detail}`); verifier(rd.status() === 200, `workshop/detail@${largeur} : statut ${rd.status()}`); await controler(p, 'detail', largeur, 'workshop'); }
    await p.goto(`${W}/finance/commissions/regles/`);
    await p.fill('#v', 'H-ERREUR'); await p.fill('#t', 'abc'); await p.fill('#d', '7');
    await p.fill('#e', '2099-01-01T10:00'); await p.fill('#m', 'Saisie volontairement illisible (recette)');
    await Promise.all([p.waitForNavigation(), p.click('main form:has(#t) button[type=submit]')]);
    verifier(await p.locator('#t[aria-invalid=true]').count() === 1, `workshop/regles-erreur@${largeur} : champ taux non signalé`);
    verifier(await p.inputValue('#v') === 'H-ERREUR', `workshop/regles-erreur@${largeur} : saisie perdue`);
    // la page de refus répond 400 (attendu) : le navigateur le consigne en console, ce n'est pas une erreur de page
    p.erreurs = p.erreurs.filter(e => !/status of 400/.test(e));
    await controler(p, 'regles-erreur', largeur, 'workshop');
    await p.context().close();
    // 3. WORKSHOP — Direction (approuve) : règles avec formulaires de décision et confirmation
    p = await contexte(nav, largeur);
    await connecterWorkshop(p, 'recette-direction@example.com');
    const rr = await p.goto(`${W}/finance/commissions/regles/`);
    verifier(rr.status() === 200, `direction/regles@${largeur} : statut ${rr.status()}`);
    verifier(await p.locator('main input[name=confirme][required]').count() >= 1, `direction/regles@${largeur} : confirmation absente`);
    await controler(p, 'regles-direction', largeur, 'direction');
    if (largeur === 1440) {
      await p.goto(`${W}/`);
      const n = await p.locator('#w-menu details.w-groupe').count();
      verifier(n === 7, `menu Direction : ${n} rubriques au lieu de 7`);
    }
    await p.context().close();
  }
  await nav.close();
  console.log(JSON.stringify({ pages_controlees: mesures.length, largeurs: LARGEURS.length }, null, 1));
  if (echecs.length) { console.error(`${echecs.length} ÉCHEC(S) :\n- ` + echecs.join('\n- ')); process.exit(1); }
  console.log('Parcours LOT 05 : tous les contrôles sont passés.');
})();
