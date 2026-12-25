// Temps du fil principal par catégorie au chargement (processeur ×4), médiane de 9 passages. C'est ce relevé, et non
// les budgets, qui a montré la régression de mise en page introduite par les sous-ensembles de polices.
// Usage : PORT_AUDIT=8003 NODE_PATH=$(npm root -g) node scripts/e02/visuel/mise_en_page.js W04 W08
const { chromium } = require('playwright'); const R = `${__dirname}/`;
const { BEAUTY, WORKSHOP, etat } = require(R + 'session.js'); const ECRANS = require(R + 'ecrans.json');
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
const CAT = { RunTask: 'total', ParseHTML: 'html', ParseAuthorStyleSheet: 'css', UpdateLayoutTree: 'style', Layout: 'layout', Paint: 'paint', PrePaint: 'prepaint', FunctionCall: 'js', EvaluateScript: 'js', 'v8.compile': 'js' };
(async () => {
  const nav = await chromium.launch(); const out = {};
  for (const id of process.argv.slice(2)) {
    const e = ECRANS[id]; const s = await etat(nav, e.profil); const P = [];
    for (let k = 0; k < 9; k += 1) {
      const c = await nav.newContext({ viewport: { width: e.taille[0], height: e.taille[1] }, storageState: s }); const p = await c.newPage(); const cdp = await c.newCDPSession(p);
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
      await nav.startTracing(p, { categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'toplevel', '__metadata', 'v8'] });
      await p.goto((e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url, { waitUntil: 'load' }); await p.waitForTimeout(900);
      const ev = JSON.parse((await nav.stopTracing()).toString()).traceEvents;
      const mains = new Set(ev.filter((x) => x.name === 'thread_name' && x.args.name === 'CrRendererMain').map((x) => `${x.pid}:${x.tid}`));
      const t = {}; let polices = 0;
      for (const x of ev) if (x.ph === 'X' && mains.has(`${x.pid}:${x.tid}`) && CAT[x.name]) { t[CAT[x.name]] = (t[CAT[x.name]] || 0) + (x.dur || 0) / 1000; if (x.name === 'Layout') polices += 1; }
      t.layouts = polices; P.push(t); await c.close();
    }
    out[id] = Object.fromEntries(['total', 'html', 'css', 'style', 'layout', 'prepaint', 'paint', 'js', 'layouts'].map((k) => [k, Math.round(med(P.map((x) => x[k] || 0)))]));
  }
  console.log(JSON.stringify(out)); await nav.close();
})();
