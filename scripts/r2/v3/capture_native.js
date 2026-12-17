// LOT R2 V03 — captures à la largeur NATIVE de chaque maquette (même dimensions que le PNG de référence), données fictives locales.
// Usage : ONLY=B01,W02 node scripts/r2/v3/capture_native.js <dossier sortie>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const F = JSON.parse(fs.readFileSync('var/responsive/fixtures.json', 'utf8'));
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000', MDP = 'Prune-et-Or-2026!';
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
// id : [url, profil, largeur, hauteur de référence, action]
const CIBLES = {
  B01: [B + '/', 'anonyme', 1055, 1491], B02: [B + '/boutique/', 'anonyme', 1224, 1285], B03: [B + '/produit/lattafa-hayaati/', 'anonyme', 1224, 1285],
  B04: [B + '/commande/', 'panier', 1224, 1285], B05: [B + '/compte/', 'client', 1224, 1285], B06: [B + '/assistant/', 'anonyme', 1224, 1285],
  B07: [B + '/boutique/', 'anonyme', 1122, 1402, 'recherche'], B08: [B + '/boutique/', 'anonyme', 1224, 1285, 'filtres'],
  B09: [B + '/boutique/', 'anonyme', 1224, 1285, 'apercu'], B10: [B + '/boutique/', 'panier', 1224, 1285, 'sac'],
  A01: [B + '/affilies/', 'anonyme', 1448, 1086], A02: [B + '/affilies/espace/', 'affilie', 1672, 941], A03: [B + '/affilies/liens/', 'affilie', 1672, 941],
  A04: [B + '/affilies/commissions/', 'affilie', 1672, 941], A05: [B + '/affilies/securite/', 'affilie', 1672, 941], A06: [W + '/affilies/', 'ws', 1671, 941],
  W01: [W + '/comptes/connexion/', 'anonyme', 1586, 992], W02: [W + '/', 'ws', 1672, 941], W03: [W + '/catalogue/', 'ws', 1672, 941],
  W04: [W + '/stock/', 'ws', 1672, 941], W05: [W + '/commandes/', 'ws', 1672, 941], W06: [W + '/campagnes/', 'ws', 1672, 941],
  W07: [W + '/finance/', 'ws', 1672, 941], W08: [W + '/securite/', 'ws', 1672, 941],
};
const ETAT = async (br, fn) => { const c = await br.newContext(); const p = await c.newPage(); await fn(p); const s = await c.storageState(); await c.close(); return s; };
(async () => {
  const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
  const br = await chromium.launch();
  const st = { anonyme: undefined };
  st.ws = await ETAT(br, async (p) => { await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP); await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]); });
  st.client = await ETAT(br, async (p) => { await p.goto(B + '/compte/connexion/'); await p.fill('#id_email', 'audit-client@example.com'); await p.fill('#id_mot_de_passe', MDP); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.affilie = await ETAT(br, async (p) => { await p.goto(B + '/affilies/connexion/'); await p.fill('input[name=email]', F.affilie_email); await p.fill('input[name=mot_de_passe]', F.affilie_mdp); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.panier = await ETAT(br, async (p) => { for (const s of ['lattafa-hayaati', 'kaly']) { await p.goto(B + '/produit/' + s + '/'); await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]); } });
  const res = [];
  for (const [id, [url, profil, w, h, action]] of Object.entries(CIBLES)) {
    if (ONLY.length && !ONLY.includes(id)) continue;
    const ctx = await br.newContext({ viewport: { width: w, height: h }, storageState: st[profil], deviceScaleFactor: 1, reducedMotion: 'reduce', locale: 'fr-FR', bypassCSP: true });
    const p = await ctx.newPage(); const erreurs = [];
    p.on('console', (m) => { if (m.type() === 'error') erreurs.push(m.text().slice(0, 140)); });
    await p.goto(url, { waitUntil: 'load' });
    // Bandeaux d'environnement et d'annonce (fonctionnels, absents des maquettes) : masqués UNIQUEMENT pour la comparaison, masque listé dans le rapport.
    if (process.env.MASQUE_BANDEAUX) await p.addStyleTag({ content: '.nv3-env,.nv3-banniere,.bandeau-env,.w-env{display:none!important}' });
    await p.waitForTimeout(500);
    if (action) {
      const cible = { recherche: '.b-entete form.b-recherche input, [data-nv3=recherche]', filtres: '[data-nv3=filtres], [data-r2-ouvrir=filtres]', apercu: '[data-nv3=apercu], .nv-apercu-bouton', sac: '[data-nv3=sac], .b-entete a.btn-icone[href$="/panier/"]' }[action];
      const c = p.locator(cible).first(); if (action === 'apercu') await c.focus(); await c.click({ force: true }).catch(() => {}); await p.waitForTimeout(700);
    }
    const full = id === 'B01';
    const f = path.join(out, `${id}_native.png`);
    await p.screenshot({ path: f, fullPage: full, animations: 'disabled' });
    const m = await p.evaluate(() => ({ deb: document.documentElement.scrollWidth - document.documentElement.clientWidth, hauteur: document.documentElement.scrollHeight }));
    res.push({ id, url, w, h, ...m, erreurs }); await ctx.close();
  }
  fs.writeFileSync(path.join(out, 'resultats.json'), JSON.stringify(res, null, 1));
  console.log(res.map((r) => `${r.id} ${r.w}x${r.h} deb=${r.deb} page=${r.hauteur} err=${r.erreurs.length}`).join('\n'));
  await br.close();
})();
