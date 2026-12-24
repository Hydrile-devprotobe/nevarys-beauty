// E02 partie 02 — budgets de transfert et mesures de laboratoire, sur le profil nevarys.settings.perf (fichiers
// allégés, empreintes et gzip réels). Usage : PORT_AUDIT=8003 node scripts/e02/visuel/budgets.js <sortie.json>
// MODE=poids  (défaut) : cache froid, format natif : CSS bloquant, JS, polices, HTML, images chargées sans délai.
// MODE=tbt    : processeur ×4, REPETITIONS passages (3), TBT et CLS (médiane, étendue).
// Sortie 1 dès qu'un seuil est dépassé, sauf ceux nommés dans TOLERE (ex. TOLERE=polices, arbitrage P2-02).
// THEME=quiet : mêmes mesures avec le thème cible (sa feuille devient bloquante, donc comptée).
// MODE=severe : 390 × 844, 50 Ko/s, latence 400 ms, processeur ×4 (profil du LOT 05), LCP et CLS. MODE=chaud : idem, 2e visite.
// MODE=sanscache : 2e visite, cache désactivé. En mode poids, aussi : requêtes, chargements après coup (défilement) et,
// pour les surcouches (B07 à B10), le poids cumulé après ouverture, soumis aux mêmes plafonds.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat, agir } = require('./session.js');

const ECRANS = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json'), 'utf8'));
const MODE = process.env.MODE || 'poids'; const N = +(process.env.REPETITIONS || (MODE === 'poids' ? 1 : 3));
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const SEUILS = { css: 35, js: 40, polices: 60, total: 300, ...{ tbt: { tbt: 200, cls: 0.1 }, severe: { lcp: 4000, cls: 0.1 }, chaud: { cls: 0.1 }, sanscache: { lcp: 4000, cls: 0.1 } }[MODE] };
const TOLERE = (process.env.TOLERE || '').split(',');
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];

async function passage(nav, e, sess) {
  const lab = MODE === 'severe' || MODE === 'chaud' || MODE === 'sanscache';
  const ctx = await nav.newContext({ viewport: lab ? { width: 390, height: 844 } : { width: e.taille[0], height: e.taille[1] }, storageState: sess });
  const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p); const url = (e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url;
  if (process.env.THEME) await ctx.addCookies([{ name: 'nv_theme', value: process.env.THEME, url }]);
  await cdp.send('Network.enable');
  if (MODE === 'chaud' || MODE === 'sanscache') await p.goto(url, { waitUntil: 'load' });
  if (MODE === 'sanscache') await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
  const req = new Map(); let charge = false;
  // Une police est comptée même si elle arrive après l'évènement « load » : elle fait partie du premier rendu utile.
  cdp.on('Network.responseReceived', (x) => { req.set(x.requestId, { type: x.type, url: x.response.url, o: 0, apres: charge && x.type !== 'Font', cache: !!x.response.fromDiskCache }); });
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
  const premier = (f) => somme((r) => !r.apres && f(r));
  const w = { html: premier((r) => r.type === 'Document'), css: premier((r) => m.bloquantes.includes(r.url)), js: premier((r) => r.type === 'Script'), polices: premier((r) => r.type === 'Font'), images: premier((r) => r.type === 'Image' && !m.diff.includes(r.url)) };
  w.total = +(w.html + w.css + w.js + w.polices + w.images).toFixed(1);
  w.requetes = [...req.values()].filter((r) => !r.apres).length;
  if (MODE === 'poids') {
    const avant = new Set(req.keys());
    if (e.action) {
      await agir(p, e); await p.waitForTimeout(600);
      const actives = await p.evaluate(() => [...document.querySelectorAll('link[rel=stylesheet]')].filter((l) => !l.media || matchMedia(l.media).matches).map((l) => l.href));
      // Cumul depuis l'ouverture de la page, fragments HTML de la surcouche compris ; même règle que la page pour les
      // images : les différées ne comptent pas dans le plafond (définition figée), elles sont dans « transfert ».
      const differees = await p.evaluate(() => [...document.images].filter((i) => i.loading === 'lazy').map((i) => i.currentSrc));
      const o = { html: somme((r) => ['Document', 'Fetch', 'XHR'].includes(r.type)), css: somme((r) => actives.includes(r.url)), js: somme((r) => r.type === 'Script'), polices: somme((r) => r.type === 'Font'), images: somme((r) => r.type === 'Image' && !differees.includes(r.url) && !m.diff.includes(r.url)) };
      o.total = +(o.html + o.css + o.js + o.polices + o.images).toFixed(1); w.surcouche = o;
    } else {
      for (let y = 0; y < 40; y += 1) { if (await p.evaluate(() => { scrollBy(0, innerHeight); return scrollY + innerHeight >= document.body.scrollHeight - 2; })) break; await p.waitForTimeout(80); }
      await p.waitForLoadState('networkidle'); await p.waitForTimeout(300);
    }
    const tard = [...req.entries()].filter(([k]) => !avant.has(k)).map(([, r]) => r);
    w.tardives = { n: tard.length, ko: +(tard.reduce((s, r) => s + r.o, 0) / 1024).toFixed(1) };
    w.transfert = somme(() => true); // tout ce qui a été reçu : images différées, fragments et chargements après coup
  }
  await ctx.close();
  return { ...w, lcp: Math.round(m.lcp), fcp: Math.round(m.fcp), cls: +m.cls.toFixed(4), tbt: Math.round(m.tbt), element: String(m.el || '').slice(0, 60) };
}

(async () => {
  const nav = await chromium.launch(); const sess = {}; const res = [];
  const vus = new Set(); // une même adresse (B01/B07, B02/B08…) n'est mesurée qu'une fois, puis recopiée
  const liste = Object.entries(ECRANS).filter(([id]) => !ONLY.length || ONLY.includes(id));
  for (const [, e] of liste) if (!(e.profil in sess)) sess[e.profil] = await etat(nav, e.profil);
  // En mode poids, la surcouche distingue deux écrans de même adresse ; en laboratoire, seul le chargement compte.
  const cle = (e) => `${e.hote}${e.url}${e.profil}${MODE === 'severe' ? '' : e.taille}${MODE === 'poids' ? (e.action || '') + (e.cible || '') : ''}`;
  const uniques = liste.filter(([, e]) => { if (vus.has(cle(e))) return false; vus.add(cle(e)); return true; });
  const file = uniques.flatMap(([id, e]) => Array.from({ length: N }, () => [id, e])); const brut = {};
  // Poids et réseau lent : attente surtout réseau, deux de front. TBT : un seul à la fois, pour une mesure fiable.
  await Promise.all(Array.from({ length: MODE === 'tbt' ? 1 : +(process.env.FRONT || 3) }, async () => { while (file.length) { const [id, e] = file.shift(); (brut[id] ||= []).push(await passage(nav, e, sess[e.profil])); } }));
  await nav.close();
  for (const [id, e] of liste) {
    const src = Object.keys(brut).find((k) => cle(ECRANS[k]) === cle(e));
    const t = brut[id] || brut[src]; const r = { id, ...t[0], passes: t };
    for (const k of ['lcp', 'fcp', 'cls', 'tbt']) { r[k] = med(t.map((x) => x[k])); r[`${k}_etendue`] = [Math.min(...t.map((x) => x[k])), Math.max(...t.map((x) => x[k]))]; }
    r.passages = t.length;
    if (MODE === 'poids') for (const k of ['html', 'css', 'js', 'polices', 'images', 'total', 'requetes']) r[k] = Math.max(...t.map((x) => x[k])); // pire passage
    r.depasse = Object.entries(SEUILS).filter(([k, v]) => r[k] > v || r.surcouche?.[k] > v).map(([k]) => k); res.push(r);
    console.log(MODE === 'poids' ? `${id} html=${r.html} css=${r.css} js=${r.js} polices=${r.polices} images=${r.images} total=${r.total} requêtes=${r.requetes} après=${r.tardives.n}/${r.tardives.ko} transfert=${r.transfert}${r.surcouche ? ` surcouche css=${r.surcouche.css} js=${r.surcouche.js} polices=${r.surcouche.polices} total=${r.surcouche.total}` : ''} ${r.depasse.length ? 'DÉPASSE ' + r.depasse : 'ok'}`
      : `${id} lcp=${r.lcp} [${r.lcp_etendue}] cls=${r.cls} tbt=${r.tbt} [${r.tbt_etendue}] fcp=${r.fcp} total=${r.total} ${r.element}`);
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  console.log(`bilan ${MODE} : ${res.filter((r) => !r.depasse.length).length}/${res.length} écrans dans tous les budgets`);
  const hors = res.filter((r) => r.depasse.some((k) => !TOLERE.includes(k)));
  if (hors.length || !res.length) { console.log(`HORS BUDGET : ${hors.map((r) => `${r.id} ${r.depasse}`).join(' ; ') || 'aucun écran mesuré'}`); process.exitCode = 1; }
})();
