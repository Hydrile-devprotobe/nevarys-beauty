const { chromium } = require('playwright');
const fs = require('fs');
const AXE = fs.readFileSync(process.env.AXE_JS||require.resolve('axe-core/axe.min.js'), 'utf8');
const DIR = require('path').resolve(__dirname,'../../../phase-C/maquettes')+'/';
const PAGES = ['index.html','1-accueils.html','2-reservation.html','3-suivi.html','4-workshop.html','5-equipe.html','6-affilies.html','7-systeme.html'];
(async () => {
  const b = await chromium.launch(); const tot = {}; let nodesOK = 0;
  for (const w of [390, 1280]) for (const p of PAGES) {
    const c = await b.newContext({ viewport: { width: w, height: 900 } }); const pg = await c.newPage();
    await pg.goto('file://' + DIR + p); await pg.evaluate(() => document.fonts.ready); await pg.evaluate(AXE);
    const res = await pg.evaluate(async () => { const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } }); return { v: r.violations.map(v => ({ id: v.id, impact: v.impact, n: v.nodes.length, ex: v.nodes.slice(0, 2).map(n => n.target.join(' ').slice(0, 80) + ' :: ' + (n.failureSummary || '').split('\n')[1]?.slice(0, 110)) })), passes: r.passes.length, incomplete: r.incomplete.map(i => i.id + ':' + i.nodes.length) }; });
    for (const v of res.v) { const k = v.id + ' (' + v.impact + ')'; tot[k] = tot[k] || { n: 0, pages: new Set(), ex: v.ex }; tot[k].n += v.n; tot[k].pages.add(p + '@' + w); }
    console.log(`${p}@${w}: règles passées=${res.passes} violations=${res.v.map(v => v.id + '×' + v.n).join(', ') || 'aucune'} | à vérifier (incomplete): ${res.incomplete.join(', ') || '—'}`);
    await c.close();
  }
  console.log('--- synthèse des violations ---');
  for (const [k, v] of Object.entries(tot)) console.log(k, '| nœuds:', v.n, '| pages:', [...v.pages].slice(0, 4).join(','), '|', v.ex.join(' // '));
  await b.close();
})();
