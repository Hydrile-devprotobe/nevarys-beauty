// Contraste sur rendu réel : couleur calculée du texte contre le fond composité des ancêtres (WCAG 1.4.3). node contraste.js
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const BASE = 'file://' + path.resolve(__dirname, '../') + '/';
const PAGES = process.argv.slice(2).length ? process.argv.slice(2) : ['prototype/beauty.html?acc=c1#/', 'prototype/beauty.html?acc=c4#/', 'prototype/beauty.html?form=a#/produit/kaly', 'prototype/beauty.html#/confirmation/@R0', 'prototype/beauty.html#/suivi/@J0', 'prototype/equipe.html#/resa/@R0', 'prototype/workshop.html#/finance', 'prototype/workshop.html#/equipe', 'prototype/workshop.html#/parametres', 'prototype/affilies.html#/accueil', 'prototype/affilies.html#/ventes', 'prototype/affilies.html#/retrait', '../phase-C/maquettes/1-accueils.html', '../phase-C/maquettes/2-reservation.html', '../phase-C/maquettes/3-suivi.html', '../phase-C/maquettes/4-workshop.html', '../phase-C/maquettes/5-equipe.html', '../phase-C/maquettes/6-affilies.html', '../phase-C/maquettes/7-systeme.html'];
const SEED = () => { NX.reinit(); NX.reserver({ produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'Awa', nom: 'Fictive', tel: '6 70 00 00 09', ville: 'Douala', quartier: 'Akwa', ref: 'AMINATA', origine: 'WhatsApp' }); const r = NX.db.reservations[0]; NX.confirmer(r.id, 'u-kevin', 1000); NX.demanderRetrait; NX.sauver(); };
(async () => {
  const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  await p.goto(BASE + 'prototype/beauty.html'); await p.evaluate(SEED); const R0 = await p.evaluate(() => NX.db.reservations[0].id), J0 = await p.evaluate(() => NX.db.reservations[0].lien.jeton);
  let pire = [], total = 0, sous7 = {}, indet = 0;
  for (const u of PAGES) for (const w of [390, 1280]) {
    await p.setViewportSize({ width: w, height: 900 }); await p.goto(BASE + u.replace('@R0', R0).replace('@J0', J0)); await p.reload(); await p.evaluate(() => document.fonts.ready);
    const r = await p.evaluate(() => {
      const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
      const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const a = m[1].split(',').map(x => parseFloat(x)); return [a[0], a[1], a[2], a.length > 3 ? a[3] : 1]; };
      const over = (f, b) => [f[0] * f[3] + b[0] * (1 - f[3]), f[1] * f[3] + b[1] * (1 - f[3]), f[2] * f[3] + b[2] * (1 - f[3]), 1];
      const fond = e => { const pile = []; let x = e; let grad = false; while (x) { const cs = getComputedStyle(x); if (cs.backgroundImage !== 'none' && !cs.backgroundImage.startsWith('url')) grad = true; const c = parse(cs.backgroundColor); if (c && c[3] > 0) { pile.push(c); if (c[3] === 1) break; } x = x.parentElement; } let base = [11, 6, 15, 1]; for (let i = pile.length - 1; i >= 0; i--) base = over(pile[i], base); return { base, grad }; };
      const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const t = w.currentNode; if (!t.textContent.trim()) continue; const e = t.parentElement; if (!e || e.closest('.sr-only,[hidden]') || e.closest('script,style')) continue; const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none') continue; const rg = document.createRange(); rg.selectNodeContents(t); const rc = rg.getBoundingClientRect(); if (!rc.width || !rc.height || rc.left < -100) continue;
        const fg = parse(cs.color), { base, grad } = fond(e); const f = over(fg, base); const L1 = lum(f), L2 = lum(base); const ratio = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05); const px = parseFloat(cs.fontSize), gras = parseInt(cs.fontWeight, 10) >= 700; const grand = px >= 24 || (px >= 18.66 && gras);
        out.push({ ratio, grand, grad, t: t.textContent.trim().slice(0, 28), c: cs.color, fond: 'rgb(' + base.slice(0, 3).map(Math.round) + ')' }); }
      return out; });
    r.forEach(x => { total++; const seuil = x.grand ? 3 : 4.5; if (x.ratio < seuil) pire.push({ u, w, ...x }); if (x.ratio < 7 && !x.grand) { const k = x.c + ' / ' + x.fond; sous7[k] = Math.min(sous7[k] || 99, x.ratio); } if (x.grad) indet++; });
  }
  console.log('textes mesurés:', total, '| sous le seuil AA:', pire.length, '| sur dégradé (fond approximé):', indet);
  pire.slice(0, 8).forEach(x => console.log('  ✗', x.u, x.w, x.ratio.toFixed(2), x.c, x.fond, x.t));
  console.log('combinaisons normales sous 7:1 (min):', JSON.stringify(Object.entries(sous7).map(([k, v]) => k + ' = ' + v.toFixed(2)).slice(0, 12)));
  fs.writeFileSync(process.env.SORTIE || '/tmp/contraste.json', JSON.stringify({ total, sousAA: pire.length, indet, sous7 }, null, 1)); await b.close(); process.exit(pire.length ? 1 : 0);
})();
