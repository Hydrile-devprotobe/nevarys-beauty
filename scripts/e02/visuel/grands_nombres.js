// E02 partie 02 — les indicateurs, l'axe des courbes et les compteurs du menu tiennent avec des nombres d'exploitation
// (128 589 100 FCFA, 1 284 commandes), de 320 à 1672 px. Les nombres sont remplacés dans la page, jamais en base.
// Usage : node scripts/e02/visuel/grands_nombres.js ; code 1 au premier débordement.
const { chromium } = require('playwright');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');
const ECRANS = require('./ecrans.json');
const LARGEURS = [1672, 1440, 1280, 1024, 768, 390, 320];

const mesurer = () => {
  const vu = (x) => x.getClientRects().length > 0; const ko = [];
  const boite = (x) => { const r = document.createRange(); r.selectNodeContents(x); return r.getBoundingClientRect(); };
  const textes = (x) => { const w = document.createTreeWalker(x, NodeFilter.SHOW_TEXT); const l = []; while (w.nextNode()) if (/\d/.test(w.currentNode.data)) l.push(w.currentNode); return l; };
  const nombre = (n) => n.replace(/\B(?=(\d{3})+$)/g, '\u202f');
  const valeurs = [...document.querySelectorAll('.nw-kpi__valeur')].filter(vu);
  for (const v of valeurs) {
    const [t] = textes(v); if (!t) continue; const argent = /FCFA/.test(v.textContent);
    t.data = t.data.replace(/\d[\d\s\u202f\u00a0]*/, nombre(argent ? '128589100' : '12845') + '\u00a0');
    if (argent && !v.querySelector('.nw-kpi__long')) { const s = document.createElement('span'); s.className = 'nw-kpi__long'; s.append(...v.childNodes); v.append(s); } // ce que rend le gabarit
    const exces = Math.max(boite(v).right - v.closest('li').getBoundingClientRect().right, v.scrollWidth - v.clientWidth);
    if (exces > 0.5) ko.push(`${v.textContent.trim()} +${Math.round(exces)}`);
  }
  for (const axe of [...document.querySelectorAll('.nv-courbe__y')].filter(vu)) {
    if (!/\d{3}/.test(axe.textContent)) continue; const bord = axe.closest('section').getBoundingClientRect().left;
    for (const li of axe.children) { li.textContent = nombre('12500000'); if (boite(li).left < bord) ko.push('axe de la courbe'); }
  }
  for (const c of [...document.querySelectorAll('.nw-menu .nw-pastille')].filter(vu)) {
    c.lastChild.textContent = '1284'; const colonne = c.closest('.nw-menu').getBoundingClientRect();
    if (c.closest('.nw-item').getBoundingClientRect().right > colonne.right + 0.5) ko.push('menu : ' + c.closest('.nw-item').textContent.trim());
  }
  if (document.documentElement.scrollWidth > innerWidth) ko.push('défilement horizontal');
  return { valeurs: valeurs.length, ko };
};

(async () => {
  const nav = await chromium.launch(); let total = 0; let faux = 0; const sessions = {};
  for (const [id, e] of Object.entries(ECRANS).filter(([x]) => /^W0[2-8]$|^A06$/.test(x))) {
    const c = await nav.newContext({ storageState: (sessions[e.profil] ||= await etat(nav, e.profil)) }); const p = await c.newPage(); const ligne = [];
    for (const largeur of LARGEURS) {
      await p.setViewportSize({ width: largeur, height: 900 }); await p.goto((e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url);
      const r = await p.evaluate(mesurer); total += r.valeurs; faux += r.ko.length; if (!r.valeurs) { faux += 1; r.ko.push('aucun indicateur trouvé'); }
      if (r.ko.length) ligne.push(`${largeur} : ${r.ko.join(' ; ')}`);
    }
    console.log(id, ligne.join(' | ') || 'ok'); await c.close();
  }
  await nav.close(); console.log(`${total} indicateurs mesurés, débordements : ${faux}`); process.exit(faux ? 1 : 0);
})();
