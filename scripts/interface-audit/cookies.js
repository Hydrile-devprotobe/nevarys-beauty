// Audit des cookies, du stockage navigateur et des requêtes tierces (B117). Base d'audit jetable uniquement.
// Parcours : visiteur anonyme (accueil, boutique, fiche, aide), ajout au panier, commande, suivi ; WORKSHOP (connexion).
const { chromium } = require('playwright');
const F = require('../../var/responsive/fixtures.json');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const lignes = [];
const noter = (surface, etape, cookies) => lignes.push({ surface, etape, cookies: cookies.map(c => ({ nom: c.name, httpOnly: c.httpOnly, secure: c.secure, sameSite: c.sameSite, duree_s: c.expires > 0 ? Math.round(c.expires - Date.now() / 1000) : 'session' })) });
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  async function parcours(nom, base, etapes) {
    const ctx = await b.newContext();
    const p = await ctx.newPage();
    const tiers = new Set();
    p.on('request', r => { const u = new URL(r.url()); if (!/\.localhost$/.test(u.hostname) && u.protocol.startsWith('http')) tiers.add(u.hostname); });
    for (const [etape, action] of etapes) { await action(p); noter(nom, etape, await ctx.cookies()); }
    const stockage = await p.evaluate(() => ({ local: Object.keys(localStorage), session: Object.keys(sessionStorage), cookieJs: document.cookie }));
    await ctx.close();
    return { nom, tiers: [...tiers], stockage };
  }
  const res = [];
  res.push(await parcours('BEAUTY visiteur', B, [
    ['accueil', p => p.goto(B + '/')], ['boutique', p => p.goto(B + '/boutique/')], ['fiche produit', p => p.goto(B + '/produit/lattafa-hayaati/')], ['aide', p => p.goto(B + '/aide/')],
    ['ajout au panier', async p => { await p.goto(B + '/produit/lattafa-hayaati/'); await p.click('.barre-achat button[type=submit]'); }],
    ['commande', p => p.goto(B + '/commande/')], ['suivi (lien privé)', p => p.goto(`${B}/suivi/${F.attente.jeton}/`)],
  ]));
  res.push(await parcours('WORKSHOP équipe', W, [
    ['page de connexion', p => p.goto(W + '/comptes/connexion/')],
    ['connecté', async p => { await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', 'Prune-et-Or-2026!'); await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]); }],
  ]));
  console.log(JSON.stringify({ lignes, res }, null, 1));
  await b.close();
})();
