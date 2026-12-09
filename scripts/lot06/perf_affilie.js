// LOT 06 — LCP / CLS / octets de l'ESPACE AFFILIÉ authentifié (retraits, commissions), mêmes conditions que le LOT 05 :
// connexion rapide (réseau non limité) puis limitation réseau, page à froid (cache des statiques vide). Avant : LCP / CLS / octets en réseau dégradé ÉMULÉ, conditions IDENTIQUES au LOT 04 :
// 390 × 844, ≈ 400 kbit/s descendant (50 Ko/s), 25 Ko/s montant, latence 400 ms, CPU ×4, cache froid.
// Mesure de LABORATOIRE (machine de développement) : ne vaut pas mesure de terrain.
// Variables : BASE (hôte BEAUTY), PROFIL (libellé), REPETITIONS (défaut 5).
const { chromium } = require('playwright');
const B = process.env.BASE; const PROFIL = process.env.PROFIL || 'inconnu'; const N = +(process.env.REPETITIONS || 5);
const PAGES = ['/affilies/retraits/', '/affilies/commissions/'];
const EMAIL = process.env.EMAIL; const MDP = process.env.MDP;

async function mesure(nav, url, chaud) {
  // Connexion dans un contexte SÉPARÉ : le contexte mesuré ne porte que le cookie de session (cache des statiques VIDE).
  const connexion = await nav.newContext({ viewport: { width: 390, height: 844 }, locale: 'fr-FR' });
  const pc = await connexion.newPage();
  await pc.goto(`${B}/affilies/connexion/`);
  await pc.fill('input[name=email]', EMAIL); await pc.fill('input[name=mot_de_passe]', MDP);
  await Promise.all([pc.waitForNavigation(), pc.click('main button[type=submit]')]);
  const session = await connexion.storageState(); await connexion.close();
  const ctx = await nav.newContext({ viewport: { width: 390, height: 844 }, locale: 'fr-FR', storageState: session });
  const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p);
  await cdp.send('Network.enable');
  if (chaud) { await p.goto(url, { waitUntil: 'load' }); }
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 25 * 1024 });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await p.addInitScript(() => {
    window.__lcp = 0; window.__cls = 0;
    new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
  });
  await p.goto(url, { waitUntil: 'load' });
  await p.waitForTimeout(800);
  const m = await p.evaluate(() => ({ lcp: Math.round(window.__lcp), cls: +window.__cls.toFixed(4),
    octets: performance.getEntriesByType('resource').reduce((s, e) => s + (e.transferSize || 0), 0)
      + (performance.getEntriesByType('navigation')[0].transferSize || 0) }));
  await ctx.close();
  return m;
}

const quantile = (a, q) => { const t = [...a].sort((x, y) => x - y); return t[Math.min(t.length - 1, Math.ceil(t.length * q) - 1)]; };

(async () => {
  const nav = await chromium.launch();
  const resultats = {};
  for (const page of PAGES) {
    const froids = []; for (let i = 0; i < N; i++) froids.push(await mesure(nav, `${B}${page}`, false));
    const chaud = await mesure(nav, `${B}${page}`, true);
    resultats[page] = {
      lcp_mediane_ms: quantile(froids.map(x => x.lcp), 0.5), lcp_p75_ms: quantile(froids.map(x => x.lcp), 0.75),
      cls_max: Math.max(...froids.map(x => x.cls)), octets_froid: froids[0].octets,
      lcp_visite_suivante_ms: chaud.lcp, octets_visite_suivante: chaud.octets,
    };
  }
  await nav.close();
  console.log(JSON.stringify({ profil: PROFIL, conditions: '390x844, 50 Ko/s, 400 ms, CPU x4, cache froid', resultats }, null, 1));
})();
