const { chromium } = require('playwright');
const DIR = require('path').resolve(__dirname,'../../../phase-C/maquettes')+'/';
const PAGES = ['index.html','1-accueils.html','2-reservation.html','3-suivi.html','4-workshop.html','5-equipe.html','6-affilies.html','7-systeme.html'];
const W = [320,360,390,430,768,820,1024,1280,1440,1920];
(async () => {
  const b = await chromium.launch(); const r = { debord: [], cibles: {}, labels: [], ids: [], anchors: 0, ancKO: [], sansTitre: [], sansNom: 0, ecrans: 0, mesures: 0, polices: new Set() };
  for (const p of PAGES) for (const w of W) {
    const c = await b.newContext({ viewport: { width: w, height: 900 } }); const pg = await c.newPage();
    await pg.goto('file://' + DIR + p); await pg.evaluate(() => document.fonts.ready);
    const o = await pg.evaluate(() => {
      const out = { d: document.documentElement.scrollWidth - document.documentElement.clientWidth, petites: [], n: 0, labels: [], ids: [], anc: 0, ancKO: [], sans: [], sn: 0, ecr: document.querySelectorAll('figure.ecran').length, fonts: [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family) };
      for (const el of document.querySelectorAll('a, button, input:not([type=hidden]), select, textarea, summary, [role=button]')) {
        if (!el.closest('figure.ecran')) continue; const rc = el.getBoundingClientRect(); if (!rc.width || !rc.height) continue; out.n++;
        let m = rc; const t = el.getAttribute('type'); if (t === 'radio' || t === 'checkbox') { const l = el.closest('label'); if (l) m = l.getBoundingClientRect(); }
        if (m.height < 44 || m.width < 44) out.petites.push((el.textContent || el.getAttribute('aria-label') || el.tagName).trim().slice(0, 28) + ' ' + Math.round(m.width) + 'x' + Math.round(m.height));
        if ((el.tagName === 'A' || el.tagName === 'BUTTON') && !(el.textContent.trim() || el.getAttribute('aria-label') || el.querySelector('img[alt]'))) out.sn++;
      }
      for (const el of document.querySelectorAll('input:not([type=hidden]),select,textarea')) { const id = el.id; if (!((id && document.querySelector('label[for="' + id + '"]')) || el.closest('label') || el.getAttribute('aria-label'))) out.labels.push(el.outerHTML.slice(0, 60)); }
      const s = {}; for (const el of document.querySelectorAll('[id]')) { if (s[el.id]) out.ids.push(el.id); s[el.id] = 1; }
      for (const a of document.querySelectorAll('a[href^="#"]')) { const h = a.getAttribute('href'); if (h === '#') continue; out.anc++; if (!document.getElementById(h.slice(1))) out.ancKO.push(h); }
      document.querySelectorAll('figure.ecran').forEach(e => { if (!e.querySelector('h1,h2,h3')) out.sans.push(e.id); });
      return out;
    });
    r.mesures += o.n; r.ecrans = Math.max(r.ecrans, o.ecr); o.fonts.forEach(f => r.polices.add(f));
    if (o.d > 0) r.debord.push(`${p}@${w}:+${o.d}`);
    if (o.petites.length) r.cibles[`${p}@${w}`] = o.petites;
    if (w === 390) { o.labels.forEach(x => r.labels.push(p + ':' + x)); o.ids.forEach(x => r.ids.push(p + ':' + x)); r.anchors += o.anc; o.ancKO.forEach(x => r.ancKO.push(p + ':' + x)); o.sans.forEach(x => r.sansTitre.push(p + ':' + x)); r.sansNom += o.sn; }
    await c.close();
  }
  console.log('pages:', PAGES.length, '| largeurs:', W.join(','));
  console.log('éléments interactifs mesurés (cumul):', r.mesures);
  console.log('débordements horizontaux:', r.debord.length ? r.debord.join(' ; ') : 'AUCUN');
  const ks = Object.keys(r.cibles); console.log('page×largeur avec cible < 44 px:', ks.length); const u = {}; ks.forEach(k => r.cibles[k].forEach(x => u[k.split('@')[0] + '|' + x] = 1)); Object.keys(u).slice(0, 15).forEach(x => console.log('  ', x));
  console.log('champs sans libellé:', r.labels.length ? r.labels.join(' ; ') : 'AUCUN');
  console.log('identifiants dupliqués:', r.ids.length ? r.ids.slice(0, 10).join(' ; ') : 'AUCUN');
  console.log('ancres internes:', r.anchors, 'cassées:', r.ancKO.length ? r.ancKO.join(' ; ') : 'AUCUNE');
  console.log('écrans sans titre h1-h3:', r.sansTitre.length ? r.sansTitre.join(' ; ') : 'AUCUN', '| boutons/liens sans nom:', r.sansNom);
  console.log('polices chargées:', [...r.polices].join(', '));
  await b.close();
})();
