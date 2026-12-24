// E02 partie 02 — budgets de transfert et mesures de laboratoire, sur le profil nevarys.settings.perf (fichiers
// allégés, empreintes et gzip réels). Usage : PORT_AUDIT=8003 node scripts/e02/visuel/budgets.js <sortie.json>
// MODE=poids  (défaut) : cache froid, format natif : CSS bloquant, JS, polices, HTML, images chargées sans délai.
// MODE=tbt    : processeur ×4, REPETITIONS passages (3), TBT et CLS (médiane, étendue).
// Sortie 1 dès qu'un seuil est dépassé, sauf ceux nommés dans TOLERE (ex. TOLERE=polices, arbitrage P2-02).
// THEME=quiet : mêmes mesures avec le thème cible (sa feuille devient bloquante, donc comptée).
// MODE=severe : 390 × 844, 50 Ko/s, latence 400 ms, processeur ×4 (profil du LOT 05), LCP et CLS. MODE=chaud : idem, 2e visite.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');

const ECRANS = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json'), 'utf8'));
const MODE = process.env.MODE || 'poids'; const N = +(process.env.REPETITIONS || (MODE === 'poids' ? 1 : 3));
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const SEUILS = { css: 35, js: 40, polices: 60, total: 300, ...{ tbt: { tbt: 200, cls: 0.1 }, severe: { lcp: 4000, cls: 0.1 }, chaud: { cls: 0.1 } }[MODE] };
const TOLERE = (process.env.TOLERE || '').split(',');
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];

async function passage(nav, e, sess) {
  const lab = MODE === 'severe' || MODE === 'chaud';
  const ctx = await nav.newContext({ viewport: lab ? { width: 390, height: 844 } : { width: e.taille[0], height: e.taille[1] }, storageState: sess });
  const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p); const url = (e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url;
  if (process.env.THEME) await ctx.addCookies([{ name: 'nv_theme', value: process.env.THEME, url }]);
  await cdp.send('Network.enable');
  if (MODE === 'chaud') await p.goto(url, { waitUntil: 'load' });
  const req = new Map(); let charge = false;
  // Une police est comptée même si elle arrive après l'évènement « load » : elle fait partie du premier rendu utile.
  cdp.on('Network.responseReceived', (x) => { if (!charge || x.type === 'Font') req.set(x.requestId, { type: x.type, url: x.response.url, o: 0 }); });
  cdp.on('Network.loadingFinished', (x) => { const r = req.get(x.requestId); if (r) r.o = x.encodedDataLength; });
  if (lab) await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 25 * 1024 });
  if (MODE !== 'poids') await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await p.addInitScript(() => {
    window.__m = { lcp: 0, cls: 0, longues: [] };
    new PerformanceObserver((l) => { for (const x of l.getEntries()) { window.__m.lcp = x.startTime; window.__m.el = (x.element && (x.element.className || x.element.tagName)) || x.url; } }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver((l) => { for (const x of l.getEntries()) if (!x.hadRecentInput) window.__m.cls += x.value; }).observe({ type: 'layout-shift', buffered: true });
    new PerformanceObserver((l) => { for (const x of l.getEntries()) window.__m.longues.push([x.startTime, x.duration]); }).observe({ type: 'longtask', buffered: true });
  });
  await p.goto(url, { waitUntil: 'load', timeout: 60000 }); charge = true; await p.waitForTimeout(MODE === 'poids' ? 300 : 800);
  const m = await p.evaluate(() => {
    const fcp = performance.getEntriesByName('first-contentful-paint')[0]?.startTime || 0;
    const bloquantes = [...document.querySelectorAll('link[rel=stylesheet]')].filter((l) => !l.media || matchMedia(l.media).matches).map((l) => l.href);
    const diff = [...document.images].filter((i) => i.loading === 'lazy').map((i) => i.currentSrc);
    return { ...window.__m, fcp, tbt: window.__m.longues.filter(([d]) => d >= fcp).reduce((s, [, d]) => s + Math.max(0, d - 50), 0), bloquantes, diff };
  });
  const somme = (f) => +([...req.values()].filter(f).reduce((s, r) => s + r.o, 0) / 1024).toFixed(1);
  const w = { html: somme((r) => r.type === 'Document'), css: somme((r) => m.bloquantes.includes(r.url)), js: somme((r) => r.type === 'Script'), polices: somme((r) => r.type === 'Font'), images: somme((r) => r.type === 'Image' && !m.diff.includes(r.url)) };
  w.total = +(w.html + w.css + w.js + w.polices + w.images).toFixed(1);
  await ctx.close();
  return { ...w, lcp: Math.round(m.lcp), fcp: Math.round(m.fcp), cls: +m.cls.toFixed(4), tbt: Math.round(m.tbt), element: String(m.el || '').slice(0, 60) };
}

(async () => {
  const nav = await chromium.launch(); const sess = {}; const res = [];
  const vus = new Set(); // une même adresse (B01/B07, B02/B08…) n'est mesurée qu'une fois, puis recopiée
  const liste = Object.entries(ECRANS).filter(([id]) => !ONLY.length || ONLY.includes(id));
  for (const [, e] of liste) if (!(e.profil in sess)) sess[e.profil] = await etat(nav, e.profil);
  const uniques = liste.filter(([, e]) => { const c = `${e.hote}${e.url}${e.profil}${MODE === 'severe' ? '' : e.taille}`; if (vus.has(c)) return false; vus.add(c); return true; });
  const file = uniques.flatMap(([id, e]) => Array.from({ length: N }, () => [id, e])); const brut = {};
  // Poids et réseau lent : attente surtout réseau, deux de front. TBT : un seul à la fois, pour une mesure fiable.
  await Promise.all(Array.from({ length: MODE === 'tbt' ? 1 : +(process.env.FRONT || 3) }, async () => { while (file.length) { const [id, e] = file.shift(); (brut[id] ||= []).push(await passage(nav, e, sess[e.profil])); } }));
  await nav.close();
  for (const [id, e] of liste) {
    const src = Object.keys(brut).find((k) => ECRANS[k].url === e.url && ECRANS[k].profil === e.profil && ECRANS[k].hote === e.hote);
    const t = brut[id] || brut[src]; const r = { id, ...t[0] };
    for (const k of ['lcp', 'fcp', 'cls', 'tbt']) { r[k] = med(t.map((x) => x[k])); r[`${k}_etendue`] = [Math.min(...t.map((x) => x[k])), Math.max(...t.map((x) => x[k]))]; }
    r.passages = t.length; r.depasse = Object.entries(SEUILS).filter(([k, v]) => r[k] > v).map(([k]) => k); res.push(r);
    console.log(MODE === 'poids' ? `${id} html=${r.html} css=${r.css} js=${r.js} polices=${r.polices} images=${r.images} total=${r.total} ${r.depasse.length ? 'DÉPASSE ' + r.depasse : 'ok'}`
      : `${id} lcp=${r.lcp} [${r.lcp_etendue}] cls=${r.cls} tbt=${r.tbt} [${r.tbt_etendue}] fcp=${r.fcp} total=${r.total} ${r.element}`);
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  console.log(`bilan ${MODE} : ${res.filter((r) => !r.depasse.length).length}/${res.length} écrans dans tous les budgets`);
  const hors = res.filter((r) => r.depasse.some((k) => !TOLERE.includes(k)));
  if (hors.length || !res.length) { console.log(`HORS BUDGET : ${hors.map((r) => `${r.id} ${r.depasse}`).join(' ; ') || 'aucun écran mesuré'}`); process.exitCode = 1; }
})();
