// LOT 04 — espace affilié (BEAUTY, /affilies/) et rubrique WORKSHOP « Affiliés » dans Chromium, aux 10 largeurs
// (320 → 1920) : débordement horizontal, axe-core (WCAG 2.2 A/AA, contrôle automatique seulement, aucune conformité
// revendiquée), cibles tactiles ≥ 44 px, erreurs console, absence de script en ligne, mesures de chargement
// (LCP, CLS, temps de réponse) en réseau local puis en réseau lent émulé (laboratoire ≠ terrain).
// Variables : BASE, WBASE, MDP (mot de passe aléatoire de l'exécution), SORTIE (captures, facultatif).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const B = process.env.BASE; const W = process.env.WBASE; const MDP = process.env.MDP; const SORTIE = process.env.SORTIE || '';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const LARGEURS = [320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920];
const PUBLIQUES = [['presentation', '/affilies/'], ['candidature', '/affilies/candidater/'], ['connexion', '/affilies/connexion/']];
const ESPACE = [['espace', '/affilies/espace/'], ['liens', '/affilies/liens/'], ['statistiques', '/affilies/statistiques/'],
  ['securite', '/affilies/securite/'], ['aide', '/affilies/aide/']];
const WORKSHOP = [['candidatures', '/affilies/'], ['liste', '/affilies/liste/'], ['liens', '/affilies/liens/'],
  ['attributions', '/affilies/attributions/'], ['anomalies', '/affilies/anomalies/'], ['journal', '/affilies/journal/'],
  ['reglages', '/affilies/reglages/']];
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
  if (SORTIE) await p.screenshot({ path: path.join(SORTIE, `l04-${prefixe}-${nom}-${largeur}.png`), fullPage: true });
}

async function connecterAffilie(p, email) {
  await p.goto(`${B}/affilies/connexion/`);
  await p.fill('input[name=email]', email); await p.fill('input[name=mot_de_passe]', MDP);
  await Promise.all([p.waitForNavigation(), p.click('main button[type=submit]')]);
}

async function perf(nav, url, reseau) {
  const ctx = await nav.newContext({ viewport: { width: 390, height: 844 }, locale: 'fr-FR' });
  const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p);
  if (reseau === 'lent') {
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024,
      uploadThroughput: 25 * 1024 }); // ≈ 400 kbit/s, 400 ms : réseau 2G/3G dégradé
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  }
  await p.addInitScript(() => {
    window.__lcp = 0; window.__cls = 0;
    new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
  });
  const t0 = Date.now();
  await p.goto(url, { waitUntil: 'load' });
  await p.waitForTimeout(500);
  const m = await p.evaluate(() => ({ lcp: Math.round(window.__lcp), cls: +window.__cls.toFixed(4),
    octets: performance.getEntriesByType('resource').reduce((s, e) => s + (e.transferSize || 0), 0)
      + (performance.getEntriesByType('navigation')[0].transferSize || 0) }));
  await ctx.close();
  return { ...m, chargement_ms: Date.now() - t0 };
}

(async () => {
  for (const v of ['BASE', 'WBASE', 'MDP']) if (!process.env[v]) throw new Error(`${v} requis`);
  if (SORTIE) fs.mkdirSync(SORTIE, { recursive: true });
  const nav = await chromium.launch();
  for (const largeur of LARGEURS) {
    // 1. pages publiques puis espace de l'affilié actif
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
      await controler(p, nom, largeur, 'espace');
    }
    await p.context().close();
    // 2. candidat non actif : statut visible, liens inaccessibles
    p = await contexte(nav, largeur);
    await connecterAffilie(p, 'recette-candidat@example.com');
    const r = await p.goto(`${B}/affilies/liens/`);
    verifier(new URL(p.url()).pathname !== '/affilies/liens/' || r.status() >= 300, `candidat@${largeur} : liens accessibles`);
    await controler(p, 'candidat-espace', largeur, 'espace');
    await p.context().close();
    // 3. WORKSHOP « Affiliés » (Direction)
    p = await contexte(nav, largeur);
    await p.goto(`${W}/comptes/connexion/`);
    await p.fill('input[name=username]', 'recette-direction@example.com'); await p.fill('input[name=password]', MDP);
    await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]);
    for (const [nom, url] of WORKSHOP) {
      const rr = await p.goto(`${W}${url}`);
      verifier(rr.status() === 200, `workshop/${nom}@${largeur} : statut ${rr.status()}`);
      await controler(p, nom, largeur, 'workshop');
    }
    if (largeur === 1440) {
      await p.goto(`${W}/`);
      const n = await p.locator('#w-menu details.w-groupe').count();
      verifier(n === 7, `menu : ${n} rubriques au lieu de 7`);
    }
    await p.context().close();
  }
  // Performance (laboratoire) : espace affilié en réseau local puis lent ; p95 sur 12 chargements locaux.
  const locaux = [];
  for (let i = 0; i < 12; i++) locaux.push(await perf(nav, `${B}/affilies/`, 'local'));
  const tri = (a, k) => a.map(x => x[k]).sort((x, y) => x - y);
  const p95 = (a, k) => tri(a, k)[Math.min(a.length - 1, Math.ceil(a.length * 0.95) - 1)];
  const lent = await perf(nav, `${B}/affilies/`, 'lent');
  const resume = { local: { chargement_p95_ms: p95(locaux, 'chargement_ms'), lcp_p95_ms: p95(locaux, 'lcp'), cls_max: Math.max(...locaux.map(x => x.cls)), octets: locaux[0].octets }, reseau_lent_emule: lent };
  verifier(resume.local.cls_max <= 0.1, `CLS local ${resume.local.cls_max} > 0,1`);
  verifier(resume.local.lcp_p95_ms <= 2500, `LCP p95 local ${resume.local.lcp_p95_ms} ms > 2500`);
  await nav.close();
  console.log(JSON.stringify({ pages_controlees: mesures.length, resume_performance: resume }, null, 1));
  if (echecs.length) { console.error(`${echecs.length} ÉCHEC(S) :\n- ` + echecs.join('\n- ')); process.exit(1); }
  console.log('Parcours LOT 04 : tous les contrôles sont passés.');
})();
