// LOT 03 — WORKSHOP dans Chromium : accueil opérationnel, 7 rubriques, centre d'appels, livraisons, encaissements,
// équipe, aux 10 largeurs (320 → 1920) ; débordement horizontal, axe-core (WCAG 2.2 A/AA, contrôle automatique
// seulement, aucune conformité revendiquée), cibles tactiles ≥ 44 px des actions principales, focus clavier visible,
// reflow à 400 % (équivalent 320 px CSS) et accès direct par URL refusé selon le rôle.
// Variables : WBASE, MDP (mot de passe aléatoire de l'exécution), SORTIE (captures, facultatif).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const W = process.env.WBASE; const MDP = process.env.MDP; const SORTIE = process.env.SORTIE || '';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const LARGEURS = [320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920];
const PAGES = [['accueil', '/'], ['centre-appels', '/centre-appels/'], ['livraisons', '/livraisons/'],
  ['encaissements', '/finance/encaissements/'], ['equipe', '/securite/']];
const TRANSITION_INTERROMPUE = /^InvalidStateError: Transition was aborted because of invalid state/;
const echecs = []; const mesures = [];
const verifier = (cond, m) => { if (!cond) echecs.push(m); };

async function connecter(nav, email, largeur) {
  const ctx = await nav.newContext({ viewport: { width: largeur, height: 900 }, locale: 'fr-FR' });
  const p = await ctx.newPage();
  p.erreurs = [];
  p.on('console', m => { if (m.type() === 'error' && !TRANSITION_INTERROMPUE.test(m.text())) p.erreurs.push(m.text()); });
  p.on('pageerror', e => { if (!TRANSITION_INTERROMPUE.test(String(e))) p.erreurs.push(String(e)); });
  await p.goto(`${W}/comptes/connexion/`);
  await p.fill('input[name=username]', email); await p.fill('input[name=password]', MDP);
  await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]);
  return p;
}

async function controler(p, nom, largeur) {
  await p.evaluate(() => Promise.all(document.getAnimations().map(a => a.finished.catch(() => null))));
  const debord = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  verifier(debord <= 0, `${nom}@${largeur} : débordement horizontal ${debord}px`);
  await p.evaluate(AXE);
  const v = await p.evaluate(async () => (await axe.run(document, { runOnly: { type: 'tag',
    values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })).violations
    .map(x => `${x.id}(${x.impact})×${x.nodes.length}: ${x.nodes[0].target.join(' ')}`));
  verifier(v.length === 0, `${nom}@${largeur} : axe ${v.join(' | ')}`);
  // Cibles des actions principales (boutons et liens-boutons du contenu) : hauteur ≥ 44 px.
  const petites = await p.evaluate(() => [...document.querySelectorAll('main .btn, main button')]
    .filter(e => e.offsetParent !== null).map(e => [e.textContent.trim().slice(0, 30), e.getBoundingClientRect().height])
    .filter(([, h]) => h < 44));
  verifier(petites.length === 0, `${nom}@${largeur} : cibles < 44 px ${JSON.stringify(petites.slice(0, 3))}`);
  verifier(p.erreurs.length === 0, `${nom}@${largeur} : erreurs console ${p.erreurs.join(' | ')}`);
  mesures.push({ nom, largeur, debord, axe: v.length, petites: petites.length });
  if (SORTIE) await p.screenshot({ path: path.join(SORTIE, `l03-${nom}-${largeur}.png`), fullPage: true });
}

(async () => {
  for (const v of ['WBASE', 'MDP']) if (!process.env[v]) throw new Error(`${v} requis`);
  if (SORTIE) fs.mkdirSync(SORTIE, { recursive: true });
  const nav = await chromium.launch();
  for (const largeur of LARGEURS) {
    const p = await connecter(nav, 'recette-direction@example.com', largeur);
    for (const [nom, url] of PAGES) {
      const r = await p.goto(`${W}${url}`);
      verifier(r.status() === 200, `${nom}@${largeur} : statut ${r.status()}`);
      await controler(p, nom, largeur);
    }
    if (largeur === 1440) {
      // 7 rubriques visibles pour la Direction.
      const n = await p.locator('#w-menu details.w-groupe').count();
      verifier(n === 7, `menu : ${n} rubriques au lieu de 7`);
      // Clavier : le premier Tab atteint le lien d'évitement ou un élément focalisable avec un contour visible.
      await p.goto(`${W}/`);
      await p.keyboard.press('Tab');
      const focus = await p.evaluate(() => { const e = document.activeElement; const s = getComputedStyle(e);
        return { tag: e.tagName, contour: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0 || s.boxShadow !== 'none' }; });
      verifier(focus.tag !== 'BODY' && focus.contour, `clavier : focus initial invisible ${JSON.stringify(focus)}`);
      // Centre d'appels : prendre la suivante au clavier.
      await p.goto(`${W}/centre-appels/`);
      const bouton = p.getByRole('button', { name: /suivante/i }).first();
      if (await bouton.count()) { await bouton.focus(); await Promise.all([p.waitForNavigation(), p.keyboard.press('Enter')]); }
      await controler(p, 'centre-appels-pris', largeur);
    }
    await p.context().close();
  }
  // Reflow : zoom 400 % sur 1280 px ≈ 320 px CSS (contrôlé ci-dessus) ; zoom 200 % sur 1280 × 900 ≈ 640 × 450 CSS.
  {
    const p = await connecter(nav, 'recette-direction@example.com', 640);
    await p.setViewportSize({ width: 640, height: 450 });
    for (const [nom, url] of PAGES) { await p.goto(`${W}${url}`); await controler(p, `${nom}-zoom200`, 640); }
    await p.context().close();
  }
  // Accès direct par URL selon le rôle (et non seulement masquage dans le menu).
  const refus = { 'recette-ventes@example.com': ['/finance/encaissements/', '/securite/', '/livraisons/', '/reglages/'],
    'recette-finance@example.com': ['/centre-appels/', '/livraisons/', '/securite/'],
    'recette-logistique@example.com': ['/finance/encaissements/', '/securite/', '/finance/'] };
  for (const [email, urls] of Object.entries(refus)) {
    const p = await connecter(nav, email, 390);
    for (const u of urls) { const r = await p.goto(`${W}${u}`); verifier(r.status() === 403, `${email} ${u} : ${r.status()} au lieu de 403`); }
    p.erreurs.length = 0; // les 403 attendus ci-dessus apparaissent en console : ils ne sont pas des erreurs de page
    await p.goto(`${W}/`);
    await controler(p, `accueil-${email.split('-')[1].split('@')[0]}`, 390);
    await p.context().close();
  }
  // Performance (serveur local de développement, un seul client, requêtes séquentielles : latence, pas charge).
  {
    const p = await connecter(nav, 'recette-direction@example.com', 390);
    await p.goto(`${W}/`);
    for (const [nom, url] of PAGES) {
      const durees = [];
      for (let i = 0; i < 40; i++) {
        // fetch dans la page : même session, résolution *.localhost assurée par Chromium.
        const [statut, ms] = await p.evaluate(async u => {
          const t0 = performance.now(); const r = await fetch(u, { credentials: 'same-origin' }); await r.text();
          return [r.status, performance.now() - t0];
        }, `${W}${url}`);
        durees.push(Math.round(ms));
        verifier(statut === 200, `perf ${nom} : statut ${statut}`);
      }
      durees.sort((a, b) => a - b);
      const p95 = durees[Math.ceil(0.95 * durees.length) - 1];
      console.log(`Latence ${nom} : p50 ${durees[19]} ms, p95 ${p95} ms, max ${durees[39]} ms`);
      verifier(p95 < 500, `perf ${nom} : p95 ${p95} ms ≥ 500 ms`);
      await p.goto(`${W}${url}`);
      const lcp = await p.evaluate(() => new Promise(res => {
        new PerformanceObserver(l => { const e = l.getEntries(); res(e.length ? e[e.length - 1].startTime : 0); })
          .observe({ type: 'largest-contentful-paint', buffered: true });
        setTimeout(() => res(-1), 3000);
      }));
      console.log(`LCP ${nom}@390 (sans limitation réseau ni processeur) : ${Math.round(lcp)} ms`);
      verifier(lcp >= 0 && lcp < 2500, `LCP ${nom} : ${Math.round(lcp)} ms`);
    }
    await p.context().close();
  }
  await nav.close();
  console.log(`Mesures : ${mesures.length} écrans contrôlés ; ${mesures.filter(m => m.axe).length} avec violation axe ; `
    + `${mesures.filter(m => m.debord > 0).length} avec débordement ; ${mesures.filter(m => m.petites).length} avec cibles < 44 px`);
  if (echecs.length) { console.error(echecs.join('\n')); process.exit(1); }
  console.log('Parcours WORKSHOP LOT 03 : OK');
})().catch(e => { console.error(e); process.exit(1); });
