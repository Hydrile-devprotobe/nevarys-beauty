// E02-I — empreinte de tous les styles calculés (et ::before/::after) des 8 écrans WORKSHOP, par largeur et densité : prouve
// qu'un déplacement de règles ne change rien à l'affichage. Usage : L=320,768 node scripts/e02/visuel/styles.js <sortie.json>,
// une fois avant, une fois après, puis comparaison des deux fichiers.
const { chromium } = require('playwright'); const fs = require('fs'); 
const { WORKSHOP, etat } = require('./session.js'); const E = require('./ecrans.json'); const IDS = ['W02', 'W03', 'W04', 'W05', 'W06', 'W07', 'W08', 'A06'];
(async () => { const b = await chromium.launch(); const out = {}; const s = {}; for (const id of IDS) s[E[id].profil] ??= await etat(b, E[id].profil);
  const T = IDS.flatMap(id => (process.env.L || '320,768,1280,1672').split(',').map(Number).map(w => [id, w]));
  await Promise.all([0, 1, 2, 3].map(async () => { while (T.length) { const [id, w] = T.shift(); const c = await b.newContext({ storageState: s[E[id].profil], viewport: { width: w, height: 941 }, reducedMotion: 'reduce' }); const p = await c.newPage();
    await p.goto(WORKSHOP + E[id].url, { waitUntil: 'load' }); await p.waitForTimeout(250);
    for (const d of ['quotidien', '', 'expert']) out[`${id} ${w} ${d || 'pro'}`] = await p.evaluate((d) => { document.body.setAttribute('data-nv-densite', d); const o = []; for (const e of document.querySelectorAll('body,body *')) { const n = e.tagName + '.' + String(e.className.baseVal ?? e.className).slice(0, 50); for (const q of [null, '::before', '::after']) { const c = getComputedStyle(e, q); if (q && c.content === 'none') continue; let h = 0; const t = [...c].filter(k => !k.startsWith("--")).sort().map(k => k + c.getPropertyValue(k)).join(';').replace(/\/static\/[^")]*/g, ''); for (let i = 0; i < t.length; i++) h = (h * 31 + t.charCodeAt(i)) | 0; o.push(n + (q || '') + h); } } return o; }, d);
    await c.close(); } }));
  fs.writeFileSync(process.argv[2], JSON.stringify(out)); console.log(Object.keys(out).length, 'relevés', Object.values(out).reduce((t, x) => t + x.length, 0), 'éléments'); await b.close(); })();
