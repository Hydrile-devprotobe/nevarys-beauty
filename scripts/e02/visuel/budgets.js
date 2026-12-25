// E02 partie 02 — budgets de transfert et mesures de laboratoire, sur le profil nevarys.settings.perf (fichiers
// allégés, empreintes et gzip réels). Usage : PORT_AUDIT=8003 node scripts/e02/visuel/budgets.js <sortie.json>
// Chaque écran est mesuré REPETITIONS fois (3) et le verdict (verdict.js) exige que CHAQUE passage respecte le budget ;
// les temps gardent aussi leur médiane (protocole des grilles). Passage en erreur ou ressource non terminée : refus.
// MODE=poids  (défaut) : cache froid, format natif : CSS bloquant, JS, polices, HTML, images chargées sans délai.
// MODE=tbt    : processeur ×4, TBT et CLS (chaque passage, médiane, étendue).
// Sortie 1 dès qu'un seuil est dépassé, sauf ceux nommés dans TOLERE (ex. TOLERE=polices, arbitrage P2-02).
// THEME=quiet : mêmes mesures avec le thème cible (sa feuille devient bloquante, donc comptée).
// MODE=severe : 390 × 844, 50 Ko/s, latence 400 ms, processeur ×4 (profil du LOT 05), LCP et CLS. MODE=chaud : idem, 2e visite.
// MODE=sanscache : 2e visite, cache désactivé. En mode poids, aussi : requêtes, chargements après coup (défilement) et,
// pour les surcouches (B07 à B10), le poids cumulé après ouverture, soumis aux mêmes plafonds.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat, agir } = require('./session.js');
const { evaluer, kio } = require('./verdict.js');

const ECRANS = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json'), 'utf8'));
const MODE = process.env.MODE || 'poids'; const N = +(process.env.REPETITIONS || 3);
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const SEUILS = { css: 35, js: 40, polices: 60, total: 300, ...{ tbt: { tbt: 200, cls: 0.1 }, severe: { lcp: 4000, cls: 0.1 }, chaud: { cls: 0.1 }, sanscache: { lcp: 4000, cls: 0.1 } }[MODE] };
const TOLERE = (process.env.TOLERE || '').split(',');
const court = (v) => Math.round(v * 100) / 100;
const fin = (v) => Math.round(v * 10000) / 10000; // CLS à l'affichage
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
const SUIVIES = ['Document', 'Stylesheet', 'Script', 'Font', 'Image', 'Fetch', 'XHR'];
const OCTETS = ['html', 'css', 'js', 'polices', 'images', 'total', 'requetes'];

async function passage(nav, e, sess) {
  const lab = MODE === 'severe' || MODE === 'chaud' || MODE === 'sanscache';
  const ctx = await nav.newContext({ viewport: lab ? { width: 390, height: 844 } : { width: e.taille[0], height: e.taille[1] }, storageState: sess });
  const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p); const url = (e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url;
  if (process.env.THEME) await ctx.addCookies([{ name: 'nv_theme', value: process.env.THEME, url }]);
  await cdp.send('Network.enable');
  if (MODE === 'chaud' || MODE === 'sanscache') await p.goto(url, { waitUntil: 'load' });
  if (MODE === 'sanscache') await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
  const req = new Map(); let charge = false;
  // Demandes parties et pas encore terminées : une police encore en route ne doit pas compter pour zéro octet.
  const attente = new Map(); const perdues = new Set(); const nom = (u) => u.split('/').pop().slice(0, 80) || u.slice(0, 80);
  cdp.on('Network.requestWillBeSent', (x) => { if (SUIVIES.includes(x.type) && !x.request.url.startsWith('data:')) attente.set(x.requestId, nom(x.request.url)); });
  cdp.on('Network.loadingFailed', (x) => { if (!x.canceled && attente.has(x.requestId)) perdues.add(`échec ${attente.get(x.requestId)}`); attente.delete(x.requestId); });
  const calme = async () => { await p.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {}); for (const u of attente.values()) perdues.add(u); };
  // Une police est comptée même si elle arrive après l'évènement « load » : elle fait partie du premier rendu utile.
  cdp.on('Network.responseReceived', (x) => { req.set(x.requestId, { type: x.type, url: x.response.url, o: 0, apres: charge && x.type !== 'Font', cache: !!x.response.fromDiskCache }); });
  cdp.on('Network.loadingFinished', (x) => { const r = req.get(x.requestId); if (r) r.o = x.encodedDataLength; attente.delete(x.requestId); });
  if (lab) await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 25 * 1024 });
  if (MODE !== 'poids') await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await p.addInitScript(() => {
    window.__m = { lcp: 0, cls: 0, longues: [] };
    new PerformanceObserver((l) => { for (const x of l.getEntries()) { window.__m.lcp = x.startTime; window.__m.el = (x.element && (x.element.className || x.element.tagName)) || x.url; } }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver((l) => { for (const x of l.getEntries()) if (!x.hadRecentInput) window.__m.cls += x.value; }).observe({ type: 'layout-shift', buffered: true });
    new PerformanceObserver((l) => { for (const x of l.getEntries()) window.__m.longues.push([x.startTime, x.duration]); }).observe({ type: 'longtask', buffered: true });
  });
  const rep = await p.goto(url, { waitUntil: 'load', timeout: 60000 }); charge = true; await p.waitForTimeout(MODE === 'poids' ? 300 : 800);
  // Une page d'erreur ou une redirection (session perdue) se mesurerait très bien : ce n'est pas l'écran demandé.
  if (!rep || rep.status() >= 400 || new URL(p.url()).pathname !== new URL(url).pathname) throw new Error(`écran non atteint (${rep?.status()} ${new URL(p.url()).pathname})`);
  await calme();
  const m = await p.evaluate(() => {
    const fcp = performance.getEntriesByName('first-contentful-paint')[0]?.startTime || 0;
    const bloquantes = [...document.querySelectorAll('link[rel=stylesheet]')].filter((l) => !l.media || matchMedia(l.media).matches).map((l) => l.href);
    const diff = [...document.images].filter((i) => i.loading === 'lazy').map((i) => i.currentSrc);
    return { ...window.__m, fcp, tbt: window.__m.longues.filter(([d]) => d >= fcp).reduce((s, [, d]) => s + Math.max(0, d - 50), 0), bloquantes, diff };
  });
  const somme = (f) => kio([...req.values()].filter(f));
  const premier = (f) => somme((r) => !r.apres && f(r));
  const w = { html: premier((r) => r.type === 'Document'), css: premier((r) => m.bloquantes.includes(r.url)), js: premier((r) => r.type === 'Script'), polices: premier((r) => r.type === 'Font'), images: premier((r) => r.type === 'Image' && !m.diff.includes(r.url)) };
  w.total = w.html + w.css + w.js + w.polices + w.images;
  w.requetes = [...req.values()].filter((r) => !r.apres).length;
  if (MODE === 'poids') {
    const avant = new Set(req.keys());
    if (e.action) {
      await agir(p, e); await p.waitForTimeout(600); await calme();
      const actives = await p.evaluate(() => [...document.querySelectorAll('link[rel=stylesheet]')].filter((l) => !l.media || matchMedia(l.media).matches).map((l) => l.href));
      // Cumul depuis l'ouverture de la page, fragments HTML de la surcouche compris ; même règle que la page pour les
      // images : les différées ne comptent pas dans le plafond (définition figée), elles sont dans « transfert ».
      const differees = await p.evaluate(() => [...document.images].filter((i) => i.loading === 'lazy').map((i) => i.currentSrc));
      const o = { html: somme((r) => ['Document', 'Fetch', 'XHR'].includes(r.type)), css: somme((r) => actives.includes(r.url)), js: somme((r) => r.type === 'Script'), polices: somme((r) => r.type === 'Font'), images: somme((r) => r.type === 'Image' && !differees.includes(r.url) && !m.diff.includes(r.url)) };
      o.total = o.html + o.css + o.js + o.polices + o.images; w.surcouche = o;
    } else {
      for (let y = 0; y < 40; y += 1) { if (await p.evaluate(() => { scrollBy(0, innerHeight); return scrollY + innerHeight >= document.body.scrollHeight - 2; })) break; await p.waitForTimeout(80); }
      await calme(); await p.waitForTimeout(300);
    }
    const tard = [...req.entries()].filter(([k]) => !avant.has(k)).map(([, r]) => r);
    w.tardives = { n: tard.length, ko: kio(tard) };
    w.transfert = somme(() => true); // tout ce qui a été reçu : images différées, fragments et chargements après coup
  }
  await ctx.close();
  return { ...w, incompletes: [...perdues], lcp: m.lcp, fcp: m.fcp, cls: m.cls, tbt: m.tbt, element: String(m.el || '').slice(0, 60) };
}

(async () => {
  const nav = await chromium.launch(); const sess = {}; const res = [];
  const vus = new Set(); // une même adresse (B01/B07, B02/B08…) n'est mesurée qu'une fois, puis recopiée
  const inconnus = ONLY.filter((id) => !ECRANS[id]);
  if (inconnus.length) throw new Error(`écran(s) inconnu(s) : ${inconnus.join(', ')}`);
  const liste = Object.entries(ECRANS).filter(([id]) => !ONLY.length || ONLY.includes(id));
  for (const [, e] of liste) if (!(e.profil in sess)) sess[e.profil] = await etat(nav, e.profil);
  // En mode poids, la surcouche distingue deux écrans de même adresse ; en laboratoire, seul le chargement compte.
  const cle = (e) => `${e.hote}${e.url}${e.profil}${MODE === 'severe' ? '' : e.taille}${MODE === 'poids' ? (e.action || '') + (e.cible || '') : ''}`;
  const uniques = liste.filter(([, e]) => { if (vus.has(cle(e))) return false; vus.add(cle(e)); return true; });
  const file = uniques.flatMap(([id, e]) => Array.from({ length: N }, () => [id, e])); const brut = {};
  // Poids et réseau lent : attente surtout réseau, deux de front. TBT : un seul à la fois, pour une mesure fiable.
  await Promise.all(Array.from({ length: MODE === 'tbt' ? 1 : +(process.env.FRONT || 3) }, async () => { while (file.length) { const [id, e] = file.shift(); (brut[id] ||= []).push(await passage(nav, e, sess[e.profil]).catch((err) => ({ erreur: String(err.message || err).split('\n')[0].slice(0, 200) }))); } }));
  await nav.close();
  for (const [id, e] of liste) {
    const src = Object.keys(brut).find((k) => cle(ECRANS[k]) === cle(e));
    const t = brut[id] || brut[src]; const bons = t.filter((x) => !x.erreur); const r = { id, mode: MODE, theme: process.env.THEME || 'defaut', ...bons[0], passes: t };
    for (const k of ['lcp', 'fcp', 'cls', 'tbt']) if (bons.length) { r[k] = med(bons.map((x) => x[k])); r[`${k}_etendue`] = [Math.min(...bons.map((x) => x[k])), Math.max(...bons.map((x) => x[k]))]; }
    r.passages = bons.length;
    for (const k of OCTETS) if (bons.length) r[k] = Math.max(...bons.map((x) => x[k])); // poids : pire passage, tous modes
    Object.assign(r, evaluer(t, SEUILS, { attendus: N, surcouche: MODE === 'poids' && !!e.action })); res.push(r);
    const etat_ = r.conforme ? 'ok' : `${r.depasse.length ? 'DÉPASSE ' + r.depasse : ''}${r.bloque.length ? ' BLOQUÉ ' + r.bloque.join(' | ') : ''}`;
    console.log(!bons.length ? `${id} ${etat_}` : MODE === 'poids' ? `${id} html=${court(r.html)} css=${court(r.css)} js=${court(r.js)} polices=${court(r.polices)} images=${court(r.images)} total=${court(r.total)} requêtes=${r.requetes} après=${r.tardives.n}/${court(r.tardives.ko)} transfert=${court(r.transfert)}${r.surcouche ? ` surcouche(1er) css=${court(r.surcouche.css)} js=${court(r.surcouche.js)} polices=${court(r.surcouche.polices)} total=${court(r.surcouche.total)}` : ''} ${etat_}`
      : `${id} lcp=${court(r.lcp)} [${r.lcp_etendue.map(court)}] cls=${fin(r.cls)} [${r.cls_etendue.map(fin)}] tbt=${court(r.tbt)} [${r.tbt_etendue.map(court)}] fcp=${court(r.fcp)} total=${court(r.total)} ${etat_} ${r.element}`);
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  console.log(`bilan ${MODE} thème ${process.env.THEME || 'defaut'} : ${res.filter((r) => r.conforme).length}/${res.length} écrans conformes à chacun des ${N} passages`);
  const hors = res.filter((r) => r.bloque.length || r.depasse.some((k) => !TOLERE.includes(k)));
  if (hors.length || !res.length) { console.log(`HORS BUDGET : ${hors.map((r) => `${r.id} ${[...r.depasse, ...r.bloque].join(',')}`).join(' ; ') || 'aucun écran mesuré'}`); process.exitCode = 1; }
})();
