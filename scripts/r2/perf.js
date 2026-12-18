// LOT R2 — performance de LABORATOIRE (jamais du terrain) : profil mobile 390×844, réseau ≈ 50 Ko/s (400 kbit/s) et latence 400 ms,
// processeur ralenti ×4, cache vidé à chaque essai ; n répétitions ; LCP, CLS, FCP, octets transférés ; durée d'interaction (type INP)
// pour l'ouverture des superpositions. Usage : N=5 node scripts/r2/perf.js <sortie.json>
const { chromium } = require('playwright');
const fs = require('fs');
const F = JSON.parse(fs.readFileSync('var/responsive/fixtures.json', 'utf8'));
const PORT = process.env.PORT || '8000'; // 8000 : R2 ; un serveur de référence (LOT 08) peut tourner sur un autre port
const B = `http://beauty.localhost:${PORT}`, W = `http://workshop.localhost:${PORT}`, MDP = 'Prune-et-Or-2026!';
const N = parseInt(process.env.N || '5', 10);
const PAGES = [['B01', B + '/', 'anonyme'], ['B02', B + '/boutique/', 'anonyme'], ['B03', B + '/produit/lattafa-hayaati/', 'anonyme'], ['A01', B + '/affilies/', 'anonyme'], ['W01', W + '/comptes/connexion/', 'anonyme'], ['W02', W + '/', 'ws']];
const INIT = () => {
  window.__m = { lcp: 0, cls: 0, fcp: 0, ev: 0 };
  new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__m.lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__m.cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__m.fcp = e.startTime; }).observe({ type: 'paint', buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (e.interactionId) window.__m.ev = Math.max(window.__m.ev, e.duration); }).observe({ type: 'event', durationThreshold: 16, buffered: true });
};
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
(async () => {
  const browser = await chromium.launch();
  const login = async () => { const c = await browser.newContext(); const p = await c.newPage(); await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP); await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]); const s = await c.storageState(); await c.close(); return s; };
  const ws = await login();
  const res = [];
  const SEUL = (process.env.PAGES_ID || '').split(',').filter(Boolean);
  for (const [id, url, profil] of process.env.SEULEMENT_INTERACTIONS ? [] : PAGES.filter((p) => !SEUL.length || SEUL.includes(p[0]))) {
    const essais = [];
    for (let i = 0; i < N; i++) {
      const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true, storageState: profil === 'ws' ? ws : undefined });
      const p = await ctx.newPage();
      const cdp = await ctx.newCDPSession(p);
      await cdp.send('Network.enable'); await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 50 * 1024 });
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
      await p.addInitScript(INIT);
      let octets = 0;
      cdp.on('Network.loadingFinished', (e) => { octets += e.encodedDataLength; });
      await p.goto(url, { waitUntil: 'load', timeout: 120000 });
      await p.waitForTimeout(1500);
      const m = await p.evaluate(() => window.__m);
      essais.push({ lcp: Math.round(m.lcp), cls: +m.cls.toFixed(4), fcp: Math.round(m.fcp), octets });
      await ctx.close();
    }
    res.push({ id, n: N, lcp_med: med(essais.map((e) => e.lcp)), lcp_max: Math.max(...essais.map((e) => e.lcp)), cls_max: Math.max(...essais.map((e) => e.cls)), fcp_med: med(essais.map((e) => e.fcp)), ko_med: Math.round(med(essais.map((e) => e.octets)) / 1024), essais });
    console.log(id, 'LCP méd', res.at(-1).lcp_med, 'ms ; max', res.at(-1).lcp_max, '; CLS max', res.at(-1).cls_max, '; FCP méd', res.at(-1).fcp_med, '; Ko', res.at(-1).ko_med);
  }
  // Interactions : ouverture des superpositions (durée d'événement, CPU ×4, sans bridage réseau).
  const inter = [];
  const INTER = (process.env.INTERACTIONS_ID || '').split(',').filter(Boolean);
  for (const [id, sel, profilPanier] of process.env.SANS_INTERACTIONS ? [] : [['B07', '[data-nv3=recherche]', 0], ['B09', '[data-nv3=apercu]', 0], ['B10', 'a[data-nv3=sac]', 1]].filter((x) => !INTER.length || INTER.includes(x[0]))) {
    const mesures = [];
    for (let i = 0; i < N; i++) {
      const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
      const p = await ctx.newPage();
      if (profilPanier) { for (const s of ['lattafa-hayaati', 'kaly']) { await p.goto(B + '/produit/' + s + '/'); await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]); } }
      const cdp = await ctx.newCDPSession(p); await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
      await p.addInitScript(INIT);
      await p.goto(B + '/boutique/', { waitUntil: 'load' });
      const t0 = Date.now();
      await p.locator(sel).first().click({ force: true });
      await p.waitForSelector('dialog.nv-sup[open]', { timeout: 15000 });
      const ouvert = Date.now() - t0;
      await p.waitForTimeout(600);
      const m = await p.evaluate(() => window.__m);
      mesures.push({ ouvert_ms: ouvert, evenement_ms: Math.round(m.ev) });
      await ctx.close();
    }
    inter.push({ id, evenement_max_ms: Math.max(...mesures.map((x) => x.evenement_ms)), ouvert_med_ms: med(mesures.map((x) => x.ouvert_ms)), mesures });
    console.log(id, 'événement max', inter.at(-1).evenement_max_ms, 'ms ; ouverture méd', inter.at(-1).ouvert_med_ms, 'ms (inclut l\'attente réseau du panier)');
  }
  fs.writeFileSync(process.argv[2], JSON.stringify({ pages: res, interactions: inter }, null, 1));
  await browser.close();
})();
