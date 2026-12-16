// LOT R2 — contrôles automatisés (données FICTIVES, serveurs d'audit locaux) :
//   1. axe-core (WCAG 2.0/2.1/2.2 A-AA) sur les 24 interfaces + les 4 superpositions, à 1440 et 390 px ;
//   2. comportement des superpositions : focus initial, Échap, restitution du focus, arrière-plan inerte, repli sans JS ;
//   3. sécurité de rendu : aucune ressource externe, aucune violation CSP, aucun script inline.
// Usage : node scripts/r2/controles.js <sortie.json>   (code de sortie ≠ 0 si un contrôle échoue)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const AXE = fs.readFileSync(path.resolve(__dirname, '../lot02/node_modules/axe-core/axe.min.js'), 'utf8');
const F = JSON.parse(fs.readFileSync('var/responsive/fixtures.json', 'utf8'));
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000', MDP = 'Prune-et-Or-2026!';
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const PAGES = [
  ['B01', B + '/', 'anonyme'], ['B02', B + '/boutique/', 'anonyme'], ['B03', B + '/produit/lattafa-hayaati/', 'anonyme'],
  ['B04', B + '/commande/', 'panier'], ['B05', B + '/compte/', 'client'], ['B06', B + '/assistant/', 'anonyme'],
  ['B07', B + '/boutique/?q=lattafa', 'anonyme'], ['B10', B + '/panier/', 'panier'],
  ['A01', B + '/affilies/', 'anonyme'], ['A02', B + '/affilies/espace/', 'affilie'], ['A03', B + '/affilies/liens/', 'affilie'],
  ['A04', B + '/affilies/commissions/', 'affilie'], ['A05', B + '/affilies/securite/', 'affilie'], ['A06', W + '/affilies/', 'ws'],
  ['W01', W + '/comptes/connexion/', 'anonyme'], ['W02', W + '/', 'ws'], ['W03', W + '/catalogue/', 'ws'], ['W04', W + '/stock/', 'ws'],
  ['W05', W + '/commandes/', 'ws'], ['W06', W + '/campagnes/', 'ws'], ['W07', W + '/finance/', 'ws'], ['W08', W + '/securite/', 'ws'],
];
const ETAT = async (browser, fn) => { const c = await browser.newContext(); const p = await c.newPage(); await fn(p); const s = await c.storageState(); await c.close(); return s; };

(async () => {
  const browser = await chromium.launch();
  const st = { anonyme: undefined };
  st.ws = await ETAT(browser, async (p) => { await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP); await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]); });
  st.client = await ETAT(browser, async (p) => { await p.goto(B + '/compte/connexion/'); await p.fill('#id_email', 'audit-client@example.com'); await p.fill('#id_mot_de_passe', MDP); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.affilie = await ETAT(browser, async (p) => { await p.goto(B + '/affilies/connexion/'); await p.fill('input[name=email]', F.affilie_email); await p.fill('input[name=mot_de_passe]', F.affilie_mdp); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.panier = await ETAT(browser, async (p) => { for (const s of ['lattafa-hayaati', 'kaly']) { await p.goto(B + '/produit/' + s + '/'); await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]); } });

  const res = { axe: [], superpositions: [], securite: [], echecs: [] };
  const axe = async (p, id, w, etat) => {
    await p.evaluate(AXE);
    const r = await p.evaluate((tags) => axe.run(document, { runOnly: { type: 'tag', values: tags }, resultTypes: ['violations'] }), TAGS);
    const v = r.violations.map((x) => ({ regle: x.id, impact: x.impact, noeuds: x.nodes.length, cible: x.nodes.slice(0, 2).map((n) => n.target.join(' ')), aide: x.help }));
    res.axe.push({ id, w, etat, violations: v });
    if (v.some((x) => x.impact === 'critical' || x.impact === 'serious')) res.echecs.push(`axe ${id}@${w} ${etat}: ${v.filter((x) => x.impact === 'critical' || x.impact === 'serious').map((x) => x.regle).join(',')}`);
  };
  for (const w of [1440, 390]) {
    for (const [id, url, profil] of PAGES) {
      const ctx = await browser.newContext({ viewport: { width: w, height: w > 600 ? 900 : 844 }, storageState: st[profil] });
      const p = await ctx.newPage();
      const externes = [], csp = [];
      p.on('request', (r) => { const u = new URL(r.url()); if (!/^(beauty|workshop)\.localhost$/.test(u.hostname) && u.protocol.startsWith('http')) externes.push(r.url()); });
      p.on('console', (m) => { if (/Content Security Policy|Refused to/.test(m.text())) csp.push(m.text().slice(0, 140)); });
      await p.goto(url, { waitUntil: 'load' });
      await axe(p, id, w, 'page');
      const inline = await p.evaluate(() => [...document.querySelectorAll('script:not([src])')].length);
      res.securite.push({ id, w, externes, csp, scriptsInline: inline });
      if (externes.length || csp.length || inline) res.echecs.push(`securite ${id}@${w}: ext=${externes.length} csp=${csp.length} inline=${inline}`);
      await ctx.close();
    }
  }
  // Superpositions : focus, Échap, restitution, inertie, axe à l'état ouvert, repli sans JS.
  const sup = [
    ['B07', B + '/boutique/', 'anonyme', '.b-entete form.b-recherche input', 1440],
    ['B08', B + '/boutique/', 'anonyme', '[data-r2-ouvrir=filtres]', 1440],
    ['B09', B + '/boutique/', 'anonyme', '.nv-apercu-bouton', 1440],
    ['B10', B + '/boutique/', 'panier', '.b-entete a.btn-icone[href$="/panier/"]', 1440],
  ];
  for (const [id, url, profil, sel, w] of sup) {
    const ctx = await browser.newContext({ viewport: { width: w, height: 900 }, storageState: st[profil] });
    const p = await ctx.newPage();
    await p.goto(url, { waitUntil: 'load' });
    const decl = p.locator(sel).first();
    await decl.focus();
    if (id === 'B07') await decl.click(); else await decl.press('Enter');
    await p.waitForSelector('dialog.nv-sup[open]', { timeout: 4000 });
    await p.waitForTimeout(500);
    const a = await p.evaluate(() => {
      const d = document.querySelector('dialog.nv-sup[open]');
      const actif = document.activeElement;
      return { modal: d.matches(':modal'), focusDedans: d.contains(actif), nom: d.getAttribute('aria-labelledby') ? !!document.getElementById(d.getAttribute('aria-labelledby')) : false };
    });
    const inerte = await p.evaluate(() => { const l = document.querySelector('.b-entete a[href$="/boutique/"], .b-logo'); const r = l.getBoundingClientRect(); const top = document.elementFromPoint(r.x + 2, r.y + 2); return !l.contains(top); });
    await axe(p, id, w, 'ouvert');
    await p.keyboard.press('Escape');
    await p.waitForTimeout(250);
    const ferme = await p.evaluate(() => !document.querySelector('dialog.nv-sup[open]'));
    const rendu = await p.evaluate((s) => { const d = document.querySelector(s); return document.activeElement === d; }, sel);
    const o = { id, ...a, arriereInerte: inerte, echapFerme: ferme, focusRestitue: rendu };
    res.superpositions.push(o);
    if (!(o.modal && o.focusDedans && o.nom && o.arriereInerte && o.echapFerme && o.focusRestitue)) res.echecs.push('superposition ' + id + ' ' + JSON.stringify(o));
    await ctx.close();
  }
  // Effets décoratifs : inclinaison au pointeur sans violation CSP, apparition des sections sous le premier écran, mouvement réduit respecté.
  {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const p = await ctx.newPage(); const csp = [];
    p.on('console', (m) => { if (/Content Security Policy|Refused to/.test(m.text())) csp.push(m.text().slice(0, 120)); });
    await p.goto(B + '/', { waitUntil: 'load' });
    const cible = p.locator('.ouverture-visuel').first();
    let incline = null;
    if (await cible.count()) { const bb = await cible.boundingBox(); await p.mouse.move(bb.x + bb.width * 0.8, bb.y + bb.height * 0.2); await p.waitForTimeout(300); incline = await cible.evaluate((e) => getComputedStyle(e).transform !== 'none'); }
    await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await p.waitForTimeout(900);
    const caches = await p.evaluate(() => [...document.querySelectorAll('.nv-reveal')].filter((e) => { const r = e.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 && getComputedStyle(e).opacity < 0.99; }).length);
    const ctx2 = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
    const p2 = await ctx2.newPage(); await p2.goto(B + '/', { waitUntil: 'load' });
    const sansEffets = await p2.evaluate(() => document.querySelectorAll('.nv-reveal, .nv-incline').length);
    res.effets = { incline, csp, sectionsVisiblesMasquees: caches, elementsEffetsEnMouvementReduit: sansEffets };
    if (csp.length || caches || sansEffets) res.echecs.push('effets ' + JSON.stringify(res.effets));
    await ctx.close(); await ctx2.close();
  }
  // Repli sans JavaScript : fiche, panier et filtres (tiroir CSS par :target) atteignables.
  {
    const ctx = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 1440, height: 900 } });
    const p = await ctx.newPage();
    await p.goto(B + '/boutique/');
    const lienFiche = await p.locator('a.carte-lien').first().isVisible();
    const lienPanier = await p.locator('.b-entete a[href$="/panier/"]').isVisible();
    const filtresFermes = !(await p.locator('#filtres-catalogue').isVisible());
    await p.locator('a.nv-ouvre-filtres').click();
    const filtresOuverts = await p.locator('#filtres-catalogue').isVisible();
    res.sansJs = { lienFiche, lienPanier, filtresFermes, filtresOuverts };
    if (!(lienFiche && lienPanier && filtresFermes && filtresOuverts)) res.echecs.push('repli sans JS ' + JSON.stringify(res.sansJs));
    await ctx.close();
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  const tot = res.axe.reduce((n, x) => n + x.violations.length, 0);
  console.log(`axe : ${res.axe.length} analyses, ${tot} violations (tous impacts)`);
  console.log(res.echecs.length ? 'ÉCHECS :\n' + res.echecs.join('\n') : 'AUCUN ÉCHEC critique/sérieux ; superpositions et sécurité de rendu conformes');
  await browser.close();
  process.exit(res.echecs.length ? 1 : 0);
})();
