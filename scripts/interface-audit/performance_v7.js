// Mesure de laboratoire V7 : FCP, LCP, CLS, poids et requêtes (Chromium, cache désactivé, « 3G rapide »),
// médiane de 3 chargements par page et par format. Usage : node scripts/interface-audit/performance_v7.js
const { chromium } = require('playwright');
const B = 'http://beauty.localhost:8000';
const PAGES = ['/', '/boutique/', '/coffrets/', '/box/', '/compte/connexion/', '/panier/'];
const FORMATS = [[390, 844], [1440, 900]];
const med = a => a.slice().sort((x, y) => x - y)[Math.floor(a.length / 2)];
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP beauty.localhost 127.0.0.1'] });
  const produit = await (async () => { const p = await b.newPage(); await p.goto(B + '/boutique/'); const h = await p.locator('a[href^="/produit/"]').first().getAttribute('href').catch(() => null); await p.close(); return h; })();
  if (produit) PAGES.splice(2, 0, produit);
  console.log('| Page | Format | FCP (ms) | LCP (ms) | CLS | Poids (Ko) | Requêtes |');
  console.log('|---|---|---:|---:|---:|---:|---:|');
  for (const url of PAGES) for (const [w, h] of FORMATS) {
    const r = { fcp: [], lcp: [], cls: [], ko: [], n: [] };
    for (let i = 0; i < 3; i++) {
      const ctx = await b.newContext({ viewport: { width: w, height: h } });
      const p = await ctx.newPage();
      const cdp = await ctx.newCDPSession(p);
      await cdp.send('Network.enable');
      await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1.6 * 1024 * 1024 / 8, uploadThroughput: 750 * 1024 / 8 });
      let octets = 0, req = 0;
      cdp.on('Network.loadingFinished', e => { octets += e.encodedDataLength; req++; });
      await p.addInitScript(() => {
        window.__m = { lcp: 0, cls: 0 };
        new PerformanceObserver(l => { for (const e of l.getEntries()) window.__m.lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
        new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__m.cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
      });
      await p.goto(B + url, { waitUntil: 'load' });
      await p.waitForTimeout(1500);
      const m = await p.evaluate(() => ({ fcp: performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? 0, ...window.__m }));
      r.fcp.push(m.fcp); r.lcp.push(m.lcp); r.cls.push(m.cls); r.ko.push(octets / 1024); r.n.push(req);
      await ctx.close();
    }
    console.log(`| ${url} | ${w} | ${Math.round(med(r.fcp))} | ${Math.round(med(r.lcp))} | ${med(r.cls).toFixed(3)} | ${Math.round(med(r.ko))} | ${med(r.n)} |`);
  }
  await b.close();
})();
