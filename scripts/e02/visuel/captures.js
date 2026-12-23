// E02 partie 02 — captures des 24 écrans au format NATIF de leur maquette (ou à des largeurs choisies).
// Usage : node scripts/e02/visuel/captures.js <dossier> ; variables : ONLY=B01,W03 ; WIDTHS=320,390 ; MOTION=reduce ; ZONES=1
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');

const OUT = process.argv[2];
const ECRANS = JSON.parse(fs.readFileSync(process.env.ECRANS || path.join(__dirname, 'ecrans.json'), 'utf8'));
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const LARGEURS = (process.env.WIDTHS || '').split(',').filter(Boolean).map(Number);
const HAUT = { 1440: 900, 1280: 800, 1024: 768, 768: 1024, 390: 844, 320: 568 };
const CIBLE = { recherche: '[data-nb=recherche]', filtres: '[data-nb=filtres]', apercu: '[data-nb=apercu]', sac: 'a[data-nb=sac]' };

async function preparer(p, e) {
  for (const u of e.avant || []) await p.goto((e.hote === 'workshop' ? WORKSHOP : BEAUTY) + u); // état de session (recherches récentes)
  const r = await p.goto((e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url, { waitUntil: 'load' });
  // Bandeau « LOCAL » : propre à l'environnement de recette, absent en production et des maquettes (documenté).
  if (process.env.BANDEAU !== '1') await p.evaluate(() => { const f = new CSSStyleSheet(); f.replaceSync('.nb-env,.bandeau-env,.w-env,.nv-etude{display:none!important}'); document.adoptedStyleSheets = [f]; });
  await p.evaluate(() => document.fonts.ready);
  if (e.action) {
    const c = p.locator(e.cible || CIBLE[e.action]).first();
    if (e.action === 'apercu') await c.focus();
    await c.click({ force: true });
    await p.waitForSelector('dialog[open]', { timeout: 5000 });
    await p.waitForLoadState('networkidle');
  }
  if (e.saisie) { await p.fill(e.saisie[0], e.saisie[1]); await p.waitForTimeout(400); await p.waitForLoadState('networkidle'); }
  await p.waitForTimeout(700);
  return r ? r.status() : 0;
}

async function un(browser, id, e, largeur, sessions) {
  const [w, h] = largeur ? [largeur, HAUT[largeur] || 900] : e.taille;
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, storageState: sessions[e.profil], reducedMotion: process.env.MOTION || 'no-preference' });
  const p = await ctx.newPage(); const erreurs = [];
  p.on('console', (m) => { if (m.type() === 'error') erreurs.push(m.text().slice(0, 200)); });
  p.on('pageerror', (x) => erreurs.push('pageerror ' + String(x).slice(0, 200)));
  const res = { id, w, h, url: e.url, profil: e.profil };
  try {
    res.statut = await preparer(p, e);
    Object.assign(res, await p.evaluate(() => ({ debordement: document.documentElement.scrollWidth - document.documentElement.clientWidth, hauteur: document.documentElement.scrollHeight, titre: document.title })));
    if (e.zones && !largeur) {
      res.zones = await p.evaluate((zones) => zones.map((z) => {
        const n = [...document.querySelectorAll(z.sel)].filter((x) => { const b = x.getBoundingClientRect(); return b.width && b.height; });
        if (!n.length) return { nom: z.nom, absent: true };
        const bs = (z.tous ? n : [n[z.rang || 0] || n[0]]).map((x) => x.getBoundingClientRect());
        const x = Math.min(...bs.map((b) => b.left)), y = Math.min(...bs.map((b) => b.top));
        const s = getComputedStyle(n[0]);
        return { nom: z.nom, x, y, l: Math.max(...bs.map((b) => b.right)) - x, h: Math.max(...bs.map((b) => b.bottom)) - y, police: s.fontFamily.split(',')[0].replace(/"/g, ''), corps: parseFloat(s.fontSize), style: s.fontStyle };
      }), e.zones);
    }
    await p.screenshot({ path: path.join(OUT, largeur ? `${id}_${w}.png` : `${id}.png`), fullPage: false });
  } catch (x) { res.erreur = String(x).slice(0, 300); }
  res.erreurs = erreurs; await ctx.close(); return res;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch(); const sessions = {};
  const liste = Object.entries(ECRANS).filter(([id]) => !ONLY.length || ONLY.includes(id));
  for (const profil of new Set(liste.map(([, e]) => e.profil))) sessions[profil] = await etat(browser, profil);
  const taches = liste.flatMap(([id, e]) => (LARGEURS.length ? LARGEURS : [0]).map((w) => [id, e, w])); const res = [];
  await Promise.all([1, 2, 3].map(async () => { for (let t; (t = taches.shift());) res.push(await un(browser, ...t, sessions)); }));
  res.sort((a, b) => a.id.localeCompare(b.id) || a.w - b.w);
  fs.writeFileSync(path.join(OUT, 'captures.json'), JSON.stringify(res, null, 1));
  for (const r of res) console.log(`${r.id}@${r.w} ${r.statut} déb=${r.debordement} h=${r.hauteur} err=${r.erreurs.length}${r.erreurs[0] ? ' ' + r.erreurs[0].slice(0, 90) : ''}${r.erreur ? ' ' + r.erreur.slice(0, 120) : ''}`);
  await browser.close();
  if (res.some((r) => r.erreur || r.statut !== 200)) process.exitCode = 1;
})();
