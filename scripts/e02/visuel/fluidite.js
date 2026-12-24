// E02 V02 C05/C06 — fluidité et latence d'interaction sur profil modeste (processeur ralenti 4 fois), sur les trois
// plateformes, et absence de fuite après des ouvertures répétées. La latence est la durée « évènement → image suivante »
// (Event Timing) du geste : une mesure de laboratoire, pas l'INP du terrain.
// Usage : node scripts/e02/visuel/fluidite.js [sortie.json]. Mesure de laboratoire : ni appareil réel, ni rendu graphique réel.
const fs = require('fs'); const { chromium } = require('playwright'); const { BEAUTY, WORKSHOP, etat } = require('./session.js');

const attendre = (ms) => new Promise((f) => setTimeout(f, ms));
const GESTES = [
  ['recherche', '/', (p) => p.locator('[data-nb=recherche]').first().click()],
  ['filtres', '/boutique/', (p) => p.locator('.nb-filtres-ouvre').first().click()],
  ['apercu', '/boutique/', (p) => p.locator('[data-nb=apercu]').first().click()],
  ['sac', '/boutique/', (p) => p.locator('a[data-nb=sac]:visible').first().click()],
  ['galerie', '/produit/kaly/', (p) => p.locator('[data-nb-vue="1"]:visible').first().click()],
  ['ajout au sac', '/produit/kaly/', (p) => p.locator('.nb-fiche__ajouter').first().click()],
  ['menu affilié', '/affilies/liens/', (p) => p.locator('[data-menu-bascule]').first().click(), { profil: 'affilie' }],
  ['menu atelier', '/', (p) => p.locator('[data-menu-bascule]').first().click(), { profil: 'ws', hote: WORKSHOP }],
];
const FENETRES = ['recherche', 'filtres', 'apercu', 'sac'];
const observer = () => {
  window.__t = []; window.__i = []; window.__d = 0; window.__e = 0;
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (e.interactionId) window.__e = Math.max(window.__e, e.duration); })).observe({ type: 'event', durationThreshold: 16 });
  new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__t.push(Math.round(e.duration)))).observe({ type: 'longtask' });
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) window.__d += e.value; })).observe({ type: 'layout-shift' });
  let avant = performance.now(); const image = (t) => { window.__i.push(Math.round(t - avant)); avant = t; if (window.__i.length < 90) requestAnimationFrame(image); }; requestAnimationFrame(image);
};

(async () => {
  const nav = await chromium.launch(); const R = { profil: 'processeur / 4, 390 x 844, tactile', gestes: {}, fuite: {} };
  const sessions = { affilie: await etat(nav, 'affilie'), ws: await etat(nav, 'ws') };
  const nouvelle = async (profil) => {
    const c = await nav.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, storageState: sessions[profil] }); const p = await c.newPage(); p.setDefaultTimeout(20000);
    const s = await c.newCDPSession(p); return { c, p, s };
  };
  for (const [nom, url, geste, o = {}] of GESTES) {
    const passes = [];
    for (let k = 0; k < 3; k += 1) {
      const { c, p, s } = await nouvelle(o.profil); await p.goto((o.hote || BEAUTY) + url); await p.waitForLoadState('networkidle');
      await s.send('Emulation.setCPUThrottlingRate', { rate: 4 }); await p.evaluate(observer); await geste(p); await attendre(2200);
      await p.waitForLoadState('networkidle');
      passes.push(await p.evaluate(() => (window.__e === undefined ? { navigation: true } : { interaction_ms: window.__e, tache_la_plus_longue_ms: Math.max(0, ...window.__t), taches_longues: window.__t.length, pire_image_ms: Math.max(0, ...window.__i.slice(1)), images_de_plus_de_50_ms: window.__i.slice(1).filter((x) => x > 50).length, decalage_non_sollicite: Number(window.__d.toFixed(4)) })));
      await c.close();
    }
    R.gestes[nom] = passes;
  }
  for (const [nom, url, geste] of GESTES.filter(([n]) => FENETRES.includes(n))) {
    const { c, p, s } = await nouvelle(); await p.goto(BEAUTY + url); await p.waitForLoadState('networkidle'); await s.send('Performance.enable');
    const relever = async () => { await s.send('HeapProfiler.collectGarbage'); const m = Object.fromEntries((await s.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value])); return { ecouteurs: m.JSEventListeners, noeuds: m.Nodes, memoire_ko: Math.round(m.JSHeapUsedSize / 1024) }; };
    const cycle = async () => { await geste(p); await p.locator('dialog[open]').first().waitFor(); await p.keyboard.press('Escape'); await p.waitForFunction(() => !document.querySelector('dialog[open]')); await attendre(120); };
    for (let k = 0; k < 3; k += 1) await cycle(); const debut = await relever();
    for (let k = 0; k < 20; k += 1) await cycle(); const fin = await relever();
    R.fuite[nom] = { apres_3: debut, apres_23: fin }; await c.close();
  }
  await nav.close();
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(R, null, 1));
  for (const [n, v] of Object.entries(R.gestes)) console.log('geste', n.padEnd(12), v.map((x) => (x.navigation ? 'navigation' : `${x.interaction_ms}/${x.tache_la_plus_longue_ms}/${x.pire_image_ms}/${x.images_de_plus_de_50_ms}/${x.decalage_non_sollicite}`)).join('  '), '(interaction ms / tâche max ms / pire image ms / images > 50 ms / décalage)');
  for (const [n, v] of Object.entries(R.fuite)) console.log('fuite', n.padEnd(10), 'écouteurs', v.apres_3.ecouteurs, '->', v.apres_23.ecouteurs, '· nœuds', v.apres_3.noeuds, '->', v.apres_23.noeuds, '· mémoire Ko', v.apres_3.memoire_ko, '->', v.apres_23.memoire_ko);
})().catch((e) => { console.error(e.message); process.exit(1); });
