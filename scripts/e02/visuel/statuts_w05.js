// E02 partie 02 — fiche W05 : une commande par statut, aux tailles agrandies ; aucun libellé hors de son bouton.
// Les libellés (« Préparer », « Marquer expédiée »…) dépendent du statut : mesurer la seule commande affichée par
// défaut ne suffit pas. Usage : node statuts_w05.js REF [REF...] ; sans référence : les commandes de la liste.
const { chromium } = require('playwright');
const { WORKSHOP, etat } = require('./session.js');

const TAILLES = [[390, 844, 2], [1280, 800, 2], [640, 400, 1], [1672, 941, 1]]; // largeur, hauteur, taille du texte

(async () => {
  const b = await chromium.launch(); const s = await etat(b, 'ws'); let ko = 0, n = 0;
  let refs = process.argv.slice(2);
  if (!refs.length) {
    const c = await b.newContext({ storageState: s }); const p = await c.newPage(); await p.goto(WORKSHOP + '/commandes/');
    refs = await p.$$eval('a[href*="commande="]', (l) => [...new Set(l.map((a) => new URL(a.href).searchParams.get('commande')))]);
    await c.close();
  }
  if (!refs.length) throw new Error('aucune commande à mesurer');
  for (const ref of refs) for (const [w, h, f] of TAILLES) {
    const c = await b.newContext({ viewport: { width: w, height: h }, storageState: s, reducedMotion: 'reduce', bypassCSP: true });
    const p = await c.newPage(); await p.goto(WORKSHOP + '/commandes/?commande=' + ref);
    if (f > 1) await p.addStyleTag({ content: 'html{font-size:200%!important}' });
    const r = await p.evaluate((ref) => {
      const hors = [];
      for (const x of document.querySelectorAll('.nw-commande :is(.nv-btn,.nv-statut)')) {
        const q = x.getBoundingClientRect(); if (!q.width) continue;
        const t = document.createRange(); t.selectNodeContents(x); const g = t.getBoundingClientRect();
        const d = Math.max(g.right - q.right, q.left - g.left, g.bottom - q.bottom);
        if (d > 2) hors.push(`${x.innerText.trim()} +${Math.round(d)}`);
      }
      return { hors, fiche: document.querySelector('.nw-commande')?.innerText.includes(ref) || false,
        libelles: [...document.querySelectorAll('.nw-commande .nw-boutons .nv-btn')].map((x) => x.innerText.trim()) };
    }, ref);
    n++;
    if (r.hors.length || !r.fiche) { ko++; console.log('KO', ref, w, f, JSON.stringify(r)); } else if (w === 1672) console.log('ok', ref, r.libelles.join(' / '));
    await c.close();
  }
  console.log(`${n} relevés, ${ko} à revoir`); await b.close(); process.exitCode = ko ? 1 : 0;
})();
