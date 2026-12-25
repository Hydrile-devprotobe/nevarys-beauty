// E02 partie 02 — profils de navigation partagés par les outils visuels (comptes FICTIFS, base locale jetable).
// Les états de session sont mis en cache dans var/ (ignoré par git) : un code TOTP affilié n'est accepté qu'une fois.
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const PORT = process.env.PORT_AUDIT || '8000';
const BEAUTY = `http://beauty.localhost:${PORT}`;
const WORKSHOP = `http://workshop.localhost:${PORT}`;
const FIXTURES = JSON.parse(fs.readFileSync('var/responsive/fixtures.json', 'utf8'));
const MDP = process.env.MDP_AUDIT || 'Prune-et-Or-2026!'; // mot de passe de test public du dépôt (accounts/tests/outils.py)
const CACHE = 'var/responsive/sessions';

function totp(hex, t = Date.now()) {
  const c = Buffer.alloc(8); c.writeBigUInt64BE(BigInt(Math.floor(t / 30000)));
  const h = crypto.createHmac('sha1', Buffer.from(hex, 'hex')).update(c).digest();
  const o = h[19] & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1e6).padStart(6, '0');
}

const OUVERTURES = {
  ws: async (p) => {
    await p.goto(WORKSHOP + '/comptes/connexion/');
    await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP);
    await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit], form button[type=submit]')]);
    await p.goto(WORKSHOP + '/');
    return new URL(p.url()).pathname === '/';
  },
  client: async (p) => {
    await p.goto(BEAUTY + '/compte/connexion/');
    await p.fill('#id_email', FIXTURES.client_email); await p.fill('#id_mot_de_passe', MDP);
    await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]);
    await p.goto(BEAUTY + '/compte/');
    return new URL(p.url()).pathname === '/compte/';
  },
  affilie: async (p) => {
    await p.goto(BEAUTY + '/affilies/connexion/');
    await p.fill('input[name=email]', FIXTURES.affilie_email); await p.fill('input[name=mot_de_passe]', FIXTURES.affilie_mdp);
    await Promise.all([p.waitForNavigation(), p.click('main form button[type=submit]')]);
    if (p.url().includes('/connexion/code/')) {
      await p.fill('input[name=code]', totp(FIXTURES.affilie_totp_hex));
      await Promise.all([p.waitForNavigation(), p.click('main form button[type=submit]')]);
    }
    await p.goto(BEAUTY + '/affilies/espace/');
    return new URL(p.url()).pathname === '/affilies/espace/';
  },
  panier: async (p) => {
    for (const slug of ['lattafa-hayaati', 'kaly']) {
      await p.goto(`${BEAUTY}/produit/${slug}/`);
      await p.click('.nb-achat .nb-fiche__ajouter'); await p.locator('#nb-sac[open] .nb-ligne').first().waitFor();
    }
    return true;
  },
};

// Retourne le storageState du profil ; rouvre la session si le cache n'est plus valable.
async function etat(browser, profil) {
  if (!profil || profil === 'anonyme') return undefined;
  fs.mkdirSync(CACHE, { recursive: true });
  const f = path.join(CACHE, `${profil}-${PORT}.json`);
  const preuve = { ws: WORKSHOP + '/', client: BEAUTY + '/compte/', affilie: BEAUTY + '/affilies/espace/', panier: BEAUTY + '/panier/' }[profil];
  if (fs.existsSync(f)) {
    const c = await browser.newContext({ storageState: f }); const p = await c.newPage();
    const r = await p.goto(preuve);
    const ok = r.ok() && new URL(p.url()).pathname === new URL(preuve).pathname && (profil !== 'panier' || (await p.locator('main .nb-ligne').count()) > 1);
    await c.close(); if (ok) return f;
  }
  const c = await browser.newContext(); const p = await c.newPage();
  if (!(await OUVERTURES[profil](p))) throw new Error(`session ${profil} non ouverte : ${p.url()}`);
  await c.storageState({ path: f }); await c.close();
  return f;
}

// Ouvre la surcouche d'un écran (ecrans.json : action, cible, saisie) et attend son chargement.
const CIBLE = { recherche: '[data-nb=recherche]', filtres: '[data-nb=filtres]', apercu: '[data-nb=apercu]', sac: 'a[data-nb=sac]' };
async function agir(p, e) {
  if (e.action) {
    const c = p.locator(e.cible || CIBLE[e.action]).first();
    if (e.action === 'apercu') await c.focus();
    await c.click({ force: true });
    await p.waitForSelector('dialog[open]', { timeout: 5000 });
    await p.waitForLoadState('networkidle');
  }
  if (e.saisie) { await p.fill(e.saisie[0], e.saisie[1]); await p.waitForTimeout(400); await p.waitForLoadState('networkidle'); }
}

module.exports = { BEAUTY, WORKSHOP, FIXTURES, etat, totp, agir };
