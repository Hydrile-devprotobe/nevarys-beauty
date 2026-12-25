// E02 P02 V02 C07 — tableaux empilés du WORKSHOP : aucune cellule rognée ou débordant sur la suivante à 320 et 390 px.
// Parcourt les pages du menu (et leurs liens de même rubrique). Usage : node scripts/e02/visuel/tables.js ; sortie 1 si KO.
const { chromium } = require('playwright');
const { WORKSHOP, etat } = require('./session.js');

(async () => {
  const nav = await chromium.launch(); const storageState = await etat(nav, 'ws');
  const c = await nav.newContext({ viewport: { width: 320, height: 900 }, storageState }); const p = await c.newPage();
  const liens = async () => p.$$eval('a[href^="/"]', (as) => as.map((a) => a.getAttribute('href').split(/[?#]/)[0]));
  await p.goto(`${WORKSHOP}/`); const vus = new Set(['/']); const file = [...new Set(await liens())];
  let pages = 0; let tableaux = 0; const fautes = [];
  while (file.length && pages < 160) {
    const chemin = file.shift();
    if (vus.has(chemin) || /deconnexion|export|\.csv|\.pdf|\/media\//.test(chemin)) continue;
    vus.add(chemin);
    const reponse = await p.goto(WORKSHOP + chemin).catch(() => null);
    if (!reponse || !reponse.ok() || !(reponse.headers()['content-type'] || '').includes('text/html')) continue;
    pages += 1; await p.evaluate(() => document.fonts.ready);
    for (const l of await liens()) if (!vus.has(l) && l.split('/').length <= chemin.split('/').length + 1 && !/\d/.test(l)) file.push(l);
    for (const largeur of [320, 390]) {
      await p.setViewportSize({ width: largeur, height: 900 });
      const r = await p.evaluate(() => {
        const cellules = [...document.querySelectorAll('.tableau.empilable td')].filter((t) => t.getClientRects().length);
        return { n: document.querySelectorAll('.tableau.empilable').length, rognees: cellules.filter((t) => t.scrollHeight > t.clientHeight + 1).length,
          zones: [...document.querySelectorAll('.tableau-cadre')].filter((z) => z.scrollHeight > z.clientHeight + 1 && getComputedStyle(z).overflowY !== 'visible').length };
      });
      if (largeur === 320) tableaux += r.n;
      if (r.rognees || r.zones) fautes.push(`${largeur} ${chemin} : ${r.rognees} cellule(s) débordante(s), ${r.zones} zone(s) rognée(s)`);
    }
    await p.setViewportSize({ width: 320, height: 900 });
  }
  console.log(fautes.join('\n')); console.log(`${pages} pages, ${tableaux} tableaux empilés, ${fautes.length} constat(s)`);
  await nav.close(); process.exit(fautes.length ? 1 : 0);
})();
