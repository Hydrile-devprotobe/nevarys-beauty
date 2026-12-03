// Mesures de laboratoire (prototype servi en HTTP local, réseau et CPU bridés). node perf.js
// Ce ne sont PAS des mesures terrain, et elles ne prouvent rien sur la performance de l'application Django finale.
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const path = require('path'); const fs = require('fs');
const RACINE = path.resolve(__dirname, '../../../..'); const PORT = 8123; const BASE = `http://127.0.0.1:${PORT}/docs/lot01/phase-D/prototype/`;
const PROFILS = { 'sans bridage': { net: null, cpu: 1 }, 'Fast 3G (1,6 Mb/s, 150 ms) + CPU ×4': { net: { latency: 150, down: 1.6e6 / 8, up: .75e6 / 8 }, cpu: 4 }, 'Slow 3G (400 kb/s, 400 ms) + CPU ×6': { net: { latency: 400, down: 400e3 / 8, up: 400e3 / 8 }, cpu: 6 } };
const PAGES = [['beauty.html?acc=c1&form=a#/', 'Accueil C1'], ['beauty.html?acc=c2&form=a#/', 'Accueil C2'], ['beauty.html?acc=c3&form=a#/', 'Accueil C3'], ['beauty.html?acc=c4&form=a#/', 'Accueil C4'], ['beauty.html?form=a#/produit/kaly', 'Fiche + formulaire A'], ['beauty.html?form=b#/produit/kaly', 'Fiche + barre B'], ['beauty.html?form=c#/produit/kaly', 'Fiche C'], ['affilies.html#/accueil', 'AFFILIÉS'], ['workshop.html#/accueil', 'WORKSHOP']];
const med = a => { const s = a.slice().sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
(async () => {
  const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: RACINE, stdio: 'ignore' }); await new Promise(r => setTimeout(r, 1200));
  const b = await chromium.launch(); const sortie = []; const N = 5;
  for (const [pn, pf] of Object.entries(PROFILS)) for (const [u, nom] of PAGES) {
    const res = { fcp: [], lcp: [], cls: [], tbt: [], req: [], oct: [], load: [] };
    for (let i = 0; i < N; i++) {
      const c = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 }); const p = await c.newPage(); const cdp = await c.newCDPSession(p);
      await cdp.send('Network.enable'); await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      if (pf.net) { await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: pf.net.latency, downloadThroughput: pf.net.down, uploadThroughput: pf.net.up }); } if (pf.cpu > 1) { await cdp.send('Emulation.setCPUThrottlingRate', { rate: pf.cpu }); }
      let req = 0, oct = 0; cdp.on('Network.loadingFinished', e => { req++; oct += e.encodedDataLength; });
      await p.addInitScript(() => { window.__m = { lcp: 0, cls: 0, tbt: 0 }; new PerformanceObserver(l => { for (const e of l.getEntries()) window.__m.lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true }); new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__m.cls += e.value; }).observe({ type: 'layout-shift', buffered: true }); new PerformanceObserver(l => { for (const e of l.getEntries()) window.__m.tbt += Math.max(0, e.duration - 50); }).observe({ type: 'longtask', buffered: true }); });
      await p.goto(BASE + u, { waitUntil: 'load' }); await p.waitForTimeout(800);
      const m = await p.evaluate(() => { const f = performance.getEntriesByName('first-contentful-paint')[0]; const n = performance.getEntriesByType('navigation')[0]; return { fcp: f ? f.startTime : 0, lcp: window.__m.lcp, cls: window.__m.cls, tbt: window.__m.tbt, load: n.loadEventEnd }; });
      res.fcp.push(m.fcp); res.lcp.push(m.lcp); res.cls.push(m.cls); res.tbt.push(m.tbt); res.req.push(req); res.oct.push(oct); res.load.push(m.load); await c.close();
    }
    sortie.push({ profil: pn, page: nom, fcp: Math.round(med(res.fcp)), lcp: Math.round(med(res.lcp)), cls: +med(res.cls).toFixed(3), tbt: Math.round(med(res.tbt)), req: med(res.req), ko: Math.round(med(res.oct) / 1024), load: Math.round(med(res.load)) });
  }
  // Interactions (Event Timing) : ouverture de la feuille B et envoi du formulaire A — indicatif, 1 interaction, pas un INP de terrain
  const inter = []; for (const [pn, pf] of [['sans bridage', PROFILS['sans bridage']], ['CPU ×4', { net: null, cpu: 4 }]]) {
    for (const [nom, fn] of [['Ouvrir la feuille B', async p => { await p.goto(BASE + 'beauty.html?form=b#/produit/kaly'); await p.waitForTimeout(500); await p.click('[data-action="ouvrir-feuille"]'); }], ['Envoyer le formulaire A', async p => { await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await p.waitForTimeout(500); await p.fill('[name=prenom]', 'T'); await p.fill('[name=nom]', 'F'); await p.fill('[name=tel]', '6 00 00 00 00'); await p.fill('[name=quartier]', 'A'); await p.evaluate(() => { window.__ev = []; new PerformanceObserver(l => { for (const e of l.getEntries()) window.__ev.push(e.duration); }).observe({ type: 'event', durationThreshold: 16, buffered: true }); }); await p.click('form[data-submit=reserver] button[type=submit]'); }]]) {
      const v = []; for (let i = 0; i < 5; i++) { const c = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await c.newPage(); const cdp = await c.newCDPSession(p); if (pf.cpu > 1) { await cdp.send('Emulation.setCPUThrottlingRate', { rate: pf.cpu }); } await p.addInitScript(() => { window.__ev = []; new PerformanceObserver(l => { for (const e of l.getEntries()) window.__ev.push(e.duration); }).observe({ type: 'event', durationThreshold: 16, buffered: true }); });
        await fn(p); await p.waitForTimeout(600); v.push(Math.max(0, ...(await p.evaluate(() => window.__ev)))); await c.close(); }
      inter.push({ profil: pn, interaction: nom, dureeMax_ms: Math.round(med(v)) }); } }
  const poids = {}; for (const f of ['moteur.js', 'ui.js', 'beauty.js', 'admin.js', 'affilies.js', 'proto.css']) { poids[f] = fs.statSync(path.join(RACINE, 'docs/lot01/phase-D/prototype', f)).size; } poids['composants.css'] = fs.statSync(path.join(RACINE, 'docs/lot01/phase-C/design-system/composants.css')).size; poids['tokens.css'] = fs.statSync(path.join(RACINE, 'docs/lot01/phase-C/design-system/tokens.css')).size;
  fs.writeFileSync(process.env.SORTIE || '/tmp/perf.json', JSON.stringify({ sortie, inter, poids }, null, 1)); console.table(sortie.map(x => ({ ...x }))); console.log(JSON.stringify(inter)); console.log(JSON.stringify(poids));
  await b.close(); srv.kill();
})();
