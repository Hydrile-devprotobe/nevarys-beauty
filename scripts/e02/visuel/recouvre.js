// Textes et commandes cachés sous un autre élément peint, hors de l'écran, ou deux textes l'un sur l'autre : node scripts/e02/visuel/recouvre.js 320,390 [A02 W07 …]
// Sortie 1 si un recouvrement existe. Un lien étiré transparent, une zone qui défile et la barre fixe du bas ne comptent pas.
// Chaque soupçon est confirmé au pixel : on masque le texte ; si l'écran change à cet endroit, le texte était visible (image transparente, par exemple).
// Sous une commande (lien, bouton, champ), le soupçon est toujours retenu.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');
const E = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json'), 'utf8'));
const CIBLE = { recherche: '[data-nb=recherche]', filtres: '[data-nb=filtres]', apercu: '[data-nb=apercu]', sac: 'a[data-nb=sac]' };

const examiner = () => {
  const racine = document.querySelector('dialog[open]') || document.body;
  const fixe = (x) => { for (; x && x !== racine; x = x.parentElement) if (['fixed', 'sticky'].includes(getComputedStyle(x).position)) return true; return false; };
  const peint = (x) => { const c = getComputedStyle(x); const a = c.backgroundColor.match(/[\d.]+/g) || []; return +c.opacity > 0.5 && (c.backgroundImage !== 'none' || (a.length < 4 ? a.length === 3 : +a[3] > 0.5) || ['IMG', 'VIDEO', 'CANVAS'].includes(x.tagName)); };
  const coupe = (el, x, y) => { for (let a = el; a && a !== document.documentElement; a = a.parentElement) { const c = getComputedStyle(a); if (c.overflowX !== 'visible' || c.overflowY !== 'visible' || c.clipPath !== 'none') { const r = a.getBoundingClientRect(); if (x < r.left || x > r.right || y < r.top || y > r.bottom) return true; } } return false; };
  const defaut = (el, r) => {
    for (const f of [0.04, 0.5, 0.96]) {
      const x = r.left + r.width * f, y = r.top + r.height / 2;
      if (coupe(el, x, y)) continue;
      if (x < 0 || x > innerWidth) return { d: 'hors écran' };
      if (y < 0 || y > innerHeight) continue;
      const h = document.elementFromPoint(x, y);
      if (!h || h === el || el.contains(h) || h.contains(el) || fixe(h)) continue;
      for (let a = h; a && !a.contains(el); a = a.parentElement) if (peint(a)) return { d: 'sous ' + a.tagName.toLowerCase() + '.' + String(a.className.baseVal ?? a.className).split(' ')[0], commande: [a.closest('a,button,summary,input,select')].some((q) => q && !q.contains(el)), clip: { x: Math.max(0, x - 5), y: r.top, width: 10, height: r.height } };
    }
    return null;
  };
  const o = []; window.__suspects = []; const garder = (el, nom, d) => { window.__suspects.push(el); o.push({ nom: nom + ' ' + d.d, clip: d.commande ? null : d.clip }); };
  const reserve = (el) => { for (let a = el; a && a !== racine; a = a.parentElement) { const c = getComputedStyle(a); if (a.offsetWidth === 1 || c.clip === 'rect(0px, 0px, 0px, 0px)' || c.clipPath.startsWith('inset(50%')) return true; } return false; }; // texte pour lecteur d'écran
  const vu = (el) => el.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && !el.closest('script,style,noscript,template,[hidden]');
  const lignes = []; // boîtes de texte visibles, réduites au corps des lettres, pour la comparaison deux à deux
  const t = document.createTreeWalker(racine, NodeFilter.SHOW_TEXT);
  while (t.nextNode()) {
    const el = t.currentNode.parentElement;
    if (!t.currentNode.data.trim() || !el || !vu(el) || reserve(el)) continue;
    const g = document.createRange(); g.selectNodeContents(t.currentNode);
    for (const r of g.getClientRects()) if (r.width > 5 && r.height > 5 && !fixe(el)) lignes.push({ el, nom: t.currentNode.data.trim().slice(0, 30), g: r.left + 1, d: r.right - 1, h: r.top + r.height * 0.28, b: r.bottom - r.height * 0.28 });
    for (const r of g.getClientRects()) { if (r.width < 3 || r.height < 3) continue; const d = defaut(el, r); if (d) { garder(el, '« ' + t.currentNode.data.trim().slice(0, 36) + ' »', d); break; } }
  }
  for (let i = 0; i < lignes.length; i += 1) for (let j = i + 1; j < lignes.length; j += 1) {
    const a = lignes[i], b = lignes[j]; const g = Math.max(a.g, b.g), d = Math.min(a.d, b.d), h = Math.max(a.h, b.h), s = Math.min(a.b, b.b);
    if (a.el === b.el || d - g < 2 || s - h < 2 || coupe(a.el, (g + d) / 2, (h + s) / 2) || coupe(b.el, (g + d) / 2, (h + s) / 2)) continue;
    garder(a.el, '« ' + a.nom + ' »', { d: 'sur « ' + b.nom + ' »' });
  }
  for (const el of racine.querySelectorAll('input:not([type=hidden]),select,textarea,button')) {
    const r = el.getBoundingClientRect(); if (r.width < 3 || !vu(el)) continue;
    const d = defaut(el, r); if (d) garder(el, '<' + el.tagName.toLowerCase() + ' ' + (el.name || el.className) + '>', d);
  }
  return o;
};

(async () => {
  const b = await chromium.launch(); const S = {}; let n = 0, pages = 0;
  const ids = process.argv.slice(3).length ? process.argv.slice(3) : Object.keys(E);
  for (const id of ids) {
    const e = E[id]; if (!(e.profil in S)) S[e.profil] = await etat(b, e.profil);
    for (const w of process.argv[2].split(',').map(Number)) {
      const c = await b.newContext({ viewport: { width: w, height: 900 }, storageState: S[e.profil], reducedMotion: 'reduce' }); const p = await c.newPage();
      await p.goto((e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
      if (e.action) { await p.locator(e.cible || CIBLE[e.action]).first().click({ force: true }); await p.waitForSelector('dialog[open]'); await p.waitForLoadState('networkidle'); if (e.saisie) await p.fill(e.saisie[0], e.saisie[1]); } else await p.setViewportSize({ width: w, height: await p.evaluate(() => document.documentElement.scrollHeight) });
      await p.waitForTimeout(500); pages++;
      const r = [];
      for (const [k, s] of (await p.evaluate(examiner)).entries()) {
        if (s.clip) {
          const avant = await p.screenshot({ clip: s.clip });
          await p.evaluate((i) => window.__suspects[i].style.setProperty('visibility', 'hidden', 'important'), k);
          const apres = await p.screenshot({ clip: s.clip });
          await p.evaluate((i) => window.__suspects[i].style.removeProperty('visibility'), k);
          if (!avant.equals(apres)) continue;
        }
        if (!r.includes(s.nom)) r.push(s.nom);
      }
      if (r.length) { n += r.length; console.log(id, w, r.length, r.slice(0, 6).join(' ; ')); }
      await c.close();
    }
  }
  console.log('pages :', pages, '; recouvrements :', n); await b.close(); process.exit(n || !pages ? 1 : 0);
})();
