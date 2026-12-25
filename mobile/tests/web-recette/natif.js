// Recette de l'application native (export web react-native-web) dans Chromium, contre un serveur BEAUTY local jetable.
// Prérequis : base jetable de recette (données : scripts/e02/visuel/donnees_mobile.py), Django lancé avec
// NEVARYS_BEAUTY_URL=https://beauty.localhost (page du paiement simulé), export web servi en HTTPS par proxy.js.
// Les noms de produits sont lus à l'écran : la recette ne suppose aucun article précis.
// Usage : node tests/web-recette/natif.js <dossier-captures>
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');
const auditer = require('./audit');
const messagesRapproches = require('./messages');

const out = process.argv[2] || '.';
const HOTE = process.env.HOTE || 'beauty.localhost';
const B = `https://${HOTE}`;
const REPO = path.resolve(__dirname, '../../..');
const MDP = 'Prune-et-Or-2026!';
const email = `recette.${Date.now()}@example.com`;
const resultats = [];
const erreursPage = [];
const constats = []; // AUDIT=1 : contrôle d'accessibilité de chaque écran photographié
const [LARGEUR, HAUTEUR] = (process.env.FENETRE || '390x844').split('x').map(Number);

function django(code) {
  return execFileSync('uv', ['run', 'python', 'manage.py', 'shell', '-c', code], {
    cwd: REPO, encoding: 'utf8', env: { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' },
  });
}
function dernierCode() {
  const sortie = django('from operations.outbox import traiter_file; traiter_file()');
  const m = [...sortie.matchAll(/Votre code NÉVARYS : (\d{6})/g)];
  if (!m.length) throw new Error('aucun code reçu');
  return m.at(-1)[1];
}
const ok = (nom, detail = '') => { resultats.push({ nom, ok: true }); console.log(`  ✔ ${nom}${detail ? ' — ' + detail : ''}`); };
const ko = (nom, detail) => { resultats.push({ nom, ok: false, detail }); console.log(`  ✘ ${nom} — ${detail}`); };

(async () => {
  // Base jetable : on remet à zéro les limitations d'essais (connexion, codes, cartes) laissées par les exécutions précédentes.
  django('from customers.models import LimiteClient; LimiteClient.objects.all().delete()');
  const b = await chromium.launch({ args: [`--host-resolver-rules=MAP ${HOTE} 127.0.0.1`, '--no-proxy-server'] });
  const ctx = await b.newContext({ viewport: { width: LARGEUR, height: HAUTEUR }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, ignoreHTTPSErrors: true, locale: 'fr-FR' });
  const p = await ctx.newPage();
  p.setDefaultTimeout(9000);
  p.on('pageerror', e => erreursPage.push(e.message));
  if (process.env.DEBUG) p.on('response', async r => { if (r.url().includes('/api/') && (r.request().method() !== 'GET' || r.url().includes('/checkouts/'))) console.log('   →', r.request().method(), r.url().replace(B, ''), r.status(), (await r.text().catch(() => '')).slice(0, 160)); });
  const visible = loc => loc.filter({ visible: true }).first();
  const voir = (t, o = {}) => visible(p.getByText(t, { exact: o.exact ?? false })).waitFor({ timeout: o.timeout ?? 9000 });
  const touche = (t, exact = true) => visible(p.getByText(t, { exact })).click();
  const bouton = re => visible(p.getByRole('button', { name: re })).click();
  const libelle = t => p.getByLabel(t).first();
  // Flèche de l'application (sur un téléphone : geste ou bouton retour), jamais l'historique du navigateur.
  const retourAppli = () => p.getByRole('button', { name: /back|retour/i }).filter({ visible: true }).filter({ hasNotText: 'Retour' }).or(p.getByRole('link', { name: /back|retour/i }).filter({ visible: true })).first();
  async function onglet(nom) {
    const cible = p.getByRole('tab', { name: new RegExp(`^${nom}`) }).filter({ visible: true }).first();
    for (let i = 0; i < 8; i++) {
      await cible.or(retourAppli()).first().waitFor();
      if (await cible.isVisible().catch(() => false)) break;
      await retourAppli().click(); await p.waitForTimeout(400);
    }
    await cible.click(); await p.waitForTimeout(400);
  }
  const photo = async nom => { await p.waitForLoadState('networkidle', { timeout: 2500 }).catch(() => 0); await p.waitForTimeout(150); await p.screenshot({ path: `${out}/${nom}.png` }); if (process.env.AUDIT && !nom.startsWith('ECHEC')) await auditer(p, nom, constats); };
  let arret = false;
  async function etape(nom, fn) {
    if (arret) return;
    if (process.env.STOP_AFTER && resultats.length && resultats.at(-1).nom.startsWith(process.env.STOP_AFTER)) { arret = true; return; }
    try { const d = await fn(); ok(nom, d); } catch (e) { ko(nom, String(e.message).split('\n')[0] + ' | écran : ' + (await p.locator('body').innerText().catch(() => '')).slice(0, 140).replace(/\n/g, ' / ')); await photo(`ECHEC-${nom.replace(/\W+/g, '-')}`).catch(() => undefined); }
  }

  await p.goto(B + '/');
  await etape('A1 présentation : 4 pages puis « Commencer »', async () => {
    await voir('La beauté, sélectionnée pour vous'); await photo('a1-onboarding');
    for (let i = 0; i < 3; i++) await touche('Continuer');
    await voir('Suivez chaque étape'); await touche('Commencer');
    await voir('Que recherchez-vous');
  });
  await etape('A2 accueil : ouverture, produits, catégories, collections', async () => {
    await p.waitForTimeout(1200); await photo('a2-accueil');
    await voir('Nouveautés'); await voir('Catégories'); await voir('Collections'); await visible(p.getByRole('button', { name: 'Découvrir la collection' })).waitFor();
    return `${await p.getByRole('button', { name: /^Voir /i }).count()} produits visibles`;
  });
  await etape('A3 catalogue : recherche et filtre par catégorie', async () => {
    await onglet('Boutique'); await voir('produit');
    const champ = p.getByRole('textbox', { name: 'Rechercher un produit' });
    await champ.fill('zzzzz'); await voir('Aucun produit trouvé');
    await champ.fill(''); await voir('produits');
    await photo('a3-catalogue');
    await p.getByLabel(/^Filtres/).click(); await voir('Filtres et tri'); await photo('a3-filtres');
    await touche('Prix croissant'); await touche('Afficher les résultats');
  });
  await etape('A4 fiche produit : variantes, prix, ajout au sac', async () => {
    await p.getByRole('button', { name: /^Voir /i }).first().click();
    await voir('Avis clients'); await p.waitForTimeout(800); await photo('a4-produit');
    await bouton(/^Ajouter au sac/); await voir('ajouté au sac');
  });
  await etape('A5 sac : devis serveur et code promo invalide', async () => {
    await p.goBack(); await p.waitForTimeout(600);
    await onglet('Sac'); await voir('Votre sac'); await voir('Sous-total');
    await p.getByLabel('Code', { exact: true }).fill('NOPE'); await touche('Appliquer');
    await voir(/Ce code n.est pas valable/); await photo('a5-sac');
  });

  // --- Achat invité : adresse, Mobile Money simulé, suivi ---
  let referenceInvite = '';
  await etape('B1 commande invité : livraison, opérateur, conditions', async () => {
    await p.getByLabel('Code', { exact: true }).fill('');
    await touche('Passer à la livraison'); await voir('Livraison et paiement');
    await p.getByText(/^Douala ·/).click(); await touche('Akwa');
    await p.getByLabel('Nom du destinataire').fill('Client Recette App');
    await p.getByLabel('Téléphone de livraison').fill('6 99 00 00 00');
    await p.getByLabel('E-mail pour le reçu').fill(email);
    await p.getByRole('switch', { name: /J.accepte les conditions/ }).click();
    await voir('Total à payer'); await photo('b1-livraison');
  });
  await etape('B2 paiement : page du prestataire simulé puis statut confirmé', async () => {
    await touche('Payer par Mobile Money');
    await voir('Paiement en attente'); await photo('b2-paiement-attente');
    const [pop] = await Promise.all([ctx.waitForEvent('page'), touche('Payer par Mobile Money')]);
    await pop.waitForLoadState();
    console.log('   popup :', pop.url().replace(B, ''), '|', (await pop.locator('body').innerText()).slice(0, 160).replace(/\n/g, ' / '));
    await pop.getByText('Autoriser le paiement', { exact: true }).click(); await pop.waitForLoadState(); await pop.waitForTimeout(800); await pop.close();
    await touche('Vérifier le paiement'); await voir('Paiement confirmé'); await photo('b2-paiement-confirme');
    referenceInvite = (await p.locator('body').innerText()).match(/NV-[A-Z0-9]+/)?.[0] ?? '';
    return referenceInvite;
  });
  await etape('B3 le sac est vidé après la commande', async () => {
    await touche('Retour à l’accueil'); await onglet('Sac'); await voir('Votre sac est vide');
  });

  // --- Compte : inscription, code à 6 chiffres, rattachement de la commande invitée ---
  await etape('C1 inscription : champs, conditions, code envoyé', async () => {
    await onglet('Mon espace'); await voir('Votre espace NÉVARYS'); await voir('NÉVARYS PRIVILÈGE'); await photo('c1-compte-visiteur');
    await touche('Créer un compte');
    await p.getByLabel('Prénom', { exact: true }).fill('Aïcha'); await p.getByLabel('Nom', { exact: true }).fill('Ngono');
    await p.getByLabel('Adresse e-mail').fill(email); await p.getByLabel('Mot de passe', { exact: true }).fill(MDP);
    await p.getByRole('switch', { name: /J.accepte les conditions/ }).click();
    await touche('Créer mon compte'); await voir('Saisissez votre code'); await photo('c1-code');
  });
  await etape('C2 mauvais code refusé puis bon code : connecté', async () => {
    await p.getByLabel('Code de vérification').fill('000000'); await voir(/Ce code n.est pas valable/);
    await p.getByLabel('Code de vérification').fill(dernierCode());
    await voir('Bonjour', { timeout: 20000 }); await photo('c2-compte-membre');
  });
  await etape('C3 la commande passée en invité apparaît dans « Mes commandes »', async () => {
    await touche('Mes commandes'); await voir(referenceInvite || 'NV-'); await photo('c3-commandes');
  });
  await etape('C4 détail de commande : montants, suivi, justificatif PDF', async () => {
    await p.getByText(referenceInvite || 'NV-').first().click(); await voir('Montants'); await voir('Suivi de livraison'); await photo('c4-commande');
    const [dl] = await Promise.all([p.waitForEvent('download', { timeout: 15000 }), touche('Télécharger le justificatif (PDF)')]);
    return `PDF : ${dl.suggestedFilename()}`;
  });
  await etape('C5 favoris : ajout depuis la fiche puis liste', async () => {
    await p.goBack(); await p.goBack(); await p.waitForTimeout(400);
    await onglet('Accueil');
    const carte = p.getByRole('button', { name: /^Voir /i }).first(); const nom = (await carte.getAttribute('aria-label')).replace(/^Voir /, '').split(', ')[0];
    await carte.click(); await voir('Avis clients');
    await p.getByRole('button', { name: /Ajouter .* aux favoris/ }).first().click(); await voir('Ajouté à vos favoris');
    await p.goBack(); await onglet('Mon espace'); await bouton(/^Mes favoris/); await voir(nom); await photo('c5-favoris');
    return nom;
  });
  await etape('C6 adresses : ajout puis liste', async () => {
    await p.goBack(); await bouton(/^Mes adresses/); await bouton(/^Ajouter une adresse/); await voir('Nom de l’adresse');
    await p.getByLabel('Nom de l’adresse').fill('Domicile'); await p.getByLabel('Destinataire').fill('Aïcha Ngono'); await p.getByLabel('Téléphone de livraison').fill('699000000');
    await p.getByText(/^Douala$/).click(); await touche('Akwa'); await touche('Enregistrer');
    await voir('Domicile'); await photo('c6-adresses');
  });
  await etape('C7 PRIVILÈGE s’ouvre depuis Mon espace', async () => {
    await onglet('Mon espace'); await photo('c7-mon-espace'); await bouton(/^NÉVARYS PRIVILÈGE/); await p.waitForTimeout(1000); await photo('c7-club');
    return (await p.locator('body').innerText()).includes('Le programme ouvre bientôt') ? 'programme fermé (état honnête)' : 'programme ouvert';
  });
  await etape('C8 cartes cadeaux : ajout d’une carte offerte, solde, détail', async () => {
    const code = django(`from giftcards import services as c; from accounts.tests.outils import creer_compte; u=creer_compte(email="dir-${Date.now()}@example.com"); print("CODE=" + c.offrir(25000, u, "Recette")[1])`).match(/CODE=(\S+)/)[1];
    await onglet('Mon espace'); await bouton(/^Cartes cadeaux/); await voir('Aucune carte pour le moment');
    await touche('Ajouter une carte reçue'); await p.getByLabel('Code de la carte').fill('FAUX-CODE-0000-0000'); await touche('Ajouter la carte'); await voir(/pas valable/);
    await p.getByLabel('Code de la carte').fill(code); await touche('Ajouter la carte'); await voir('25');
    await photo('c8-cartes');
  });
  await etape('C9 messagerie : nouveau message puis fil de discussion', async () => {
    await onglet('Mon espace'); await touche('Messagerie'); await touche('Nouveau message');
    await p.getByLabel('Objet').fill('Question sur ma commande'); await p.getByLabel('Votre message').fill('Bonjour, pouvez-vous confirmer le délai de livraison ?');
    await touche('Envoyer'); await voir('Question sur ma commande'); await voir('Bonjour, pouvez-vous confirmer'); await photo('c9-message');
  });
  await etape('C10 réglages : confidentialité, notifications push préparées, mot de passe', async () => {
    await onglet('Mon espace'); await touche('Réglages');
    await touche('Notifications'); await voir('bientôt disponibles'); await photo('c10-push'); await p.goBack();
    await touche('Confidentialité et données'); await voir('Supprimer mon compte'); await photo('c10-confidentialite');
  });
  await etape('C12 mouvement : trois niveaux, choix gardé au redémarrage, scène au niveau immersif seulement', async () => {
    // Plus grande échelle vue sur la photo d'ouverture pendant la première seconde et demie, puis échelle finale.
    const scene = async (niveau) => {
      await onglet('Mon espace'); await touche('Réglages'); const puce = p.getByRole('radio', { name: niveau, exact: true });
      await puce.click(); if (await puce.getAttribute('aria-checked') !== 'true') throw new Error(`${niveau} non coché`);
      if (niveau === 'Immersif') await photo('c12-mouvement');
      await onglet('Accueil'); await voir('Découvrir la collection'); await p.waitForTimeout(700); await p.goto('about:blank'); await p.goto(B + '/', { waitUntil: 'commit' });
      const releve = await p.evaluate(() => new Promise((fin) => {
        const vues = []; const debut = performance.now();
        const lire = () => {
          const bouton = [...document.querySelectorAll('[role=button]')].find(e => e.textContent === 'Découvrir la collection');
          const photo = bouton && bouton.parentElement.parentElement.firstElementChild;
          if (photo) vues.push(new DOMMatrix(getComputedStyle(photo).transform).a);
          if (performance.now() - debut < 6000 && !(vues.length > 90)) requestAnimationFrame(lire); else fin({ max: Math.max(...vues), fin: vues.at(-1), n: vues.length });
        };
        lire();
      }));
      if (!releve.n || Math.abs(releve.fin - 1) > 0.001) throw new Error(`${niveau} : ${JSON.stringify(releve)}`);
      await onglet('Mon espace'); await touche('Réglages');
      if (await p.getByRole('radio', { name: niveau, exact: true }).getAttribute('aria-checked') !== 'true') throw new Error(`${niveau} oublié au redémarrage`);
      return releve.max;
    };
    const immersif = await scene('Immersif'); if (immersif < 1.01) throw new Error(`immersif sans entrée en scène (${immersif})`);
    const essentiel = await scene('Essentiel'); if (essentiel > 1.001) throw new Error(`essentiel animé (${essentiel})`);
    const auto = await scene('Automatique'); if (auto > 1.001) throw new Error(`automatique au-delà de standard (${auto})`);
  });
  await etape('C11 déconnexion puis reconnexion', async () => {
    await onglet('Mon espace'); await bouton(/^Se déconnecter/); await p.getByText('Se déconnecter', { exact: true }).last().click();
    await voir('Votre espace NÉVARYS'); await touche('Se connecter');
    await p.getByLabel('Adresse e-mail').fill(email); await p.getByLabel('Mot de passe', { exact: true }).fill(MDP);
    await touche('Se connecter'); await voir('Bonjour', { timeout: 20000 });
  });

  // --- Coffrets, Box et abonnements ---
  await etape('D1 coffret, depuis Univers : contenu et ajout au sac', async () => {
    await onglet('Univers'); await voir('Offrir'); await photo('d1-univers'); await bouton(/^Coffrets/); await bouton(/coffret/i);
    await voir('Contenu du coffret'); await photo('d1-coffret'); await bouton(/^Ajouter au sac/); await voir('ajouté au sac');
  });
  await etape('D2 Box, depuis Univers : exactement N articles, validation serveur, ajout au sac', async () => {
    await onglet('Univers'); await bouton(/^Box et abonnement/); await bouton(/^Box/);
    await voir('Abonnement (renouvellement manuel)'); await photo('d2-box'); await p.getByText(/^Composer ma Box/).click(); await voir('Composez votre Box');
    const ajout = visible(p.getByRole('button', { name: /^Ajouter au sac/ }));
    if (await ajout.getAttribute('aria-disabled') !== 'true') throw new Error('ajout possible sans sélection');
    const n = Number((await p.locator('body').innerText()).match(/sur (\d+) choisi/)[1]);
    const choix = p.getByRole('checkbox').filter({ visible: true });
    for (let i = 0; i < n; i++) await choix.nth(i).click();
    await voir(`${n} sur ${n} choisis`); await p.waitForTimeout(700); await photo('d2-configurateur'); await ajout.click(); await voir('ajoutée au sac'); await voir('Votre sac');
    return `${n} articles`;
  });

  // --- Cinq onglets, Concierge contextuel, liens profonds, reprise ---
  await etape('E1 cinq onglets exacts, dans l’ordre, un seul actif', async () => {
    await onglet('Accueil');
    const o = await p.getByRole('tab').filter({ visible: true }).evaluateAll(l => l.map(e => [e.getAttribute('aria-label').split(',')[0], e.getAttribute('aria-selected')]));
    if (o.map(x => x[0]).join() !== 'Accueil,Boutique,Univers,Sac,Mon espace' || o.filter(x => x[1] === 'true').length !== 1) throw new Error(JSON.stringify(o));
    return o.map(x => x[0]).join(' · ');
  });
  await etape('E2 Concierge : proposé sur chaque onglet, contexte transmis depuis la fiche', async () => {
    for (const n of ['Boutique', 'Univers', 'Sac', 'Mon espace', 'Accueil']) { await onglet(n); await visible(p.getByRole('button', { name: 'Concierge', exact: true })).waitFor(); }
    await bouton(/^Concierge$/); await voir('Trouver, suivre, demander.'); await voir('Recherche guidée'); await photo('e2-concierge'); await p.goBack();
    await p.getByRole('button', { name: /^Voir /i }).first().click(); await voir('Avis clients'); await bouton(/^Concierge$/); await voir('Une question sur ce produit');
  });
  for (const [chemin, texte] of [['/univers/', 'Offrir'], ['/panier/', 'Votre sac'], ['/assistant/', 'Trouver, suivre, demander.'], ['/compte/', 'Bonjour'], ['/compte/fidelite/', 'PRIVILÈGE'], ['/conseils/', 'Conseils et tutoriels'], ['/%E0%A4%A', 'Que recherchez-vous']])
    await etape(`E3 lien profond ${chemin}`, async () => { await p.goto(`${B}${chemin}?appli`); await voir(texte); });
  await etape('E4 reprise : l’application rouverte retrouve le dernier écran public', async () => {
    await p.goto(B + '/'); await onglet('Univers'); await bouton(/^Coffrets/); await bouton(/coffret/i); await voir('Contenu du coffret'); await p.waitForTimeout(400);
    await p.goto('about:blank'); await p.goto(B + '/'); await voir('Contenu du coffret'); await retourAppli().click(); await voir('Coffrets');
  });

  await etape('E5 deux messages rapprochés : le second reste lisible', async () => {
    await onglet('Accueil'); await p.getByRole('button', { name: /^Voir /i }).first().click(); await voir('Avis clients');
    const opacite = await messagesRapproches(p); if (opacite !== 1) throw new Error(`second message perdu (opacité ${opacite})`);
  });

  // --- États : visiteur, refus et pannes provoqués par le serveur, réseau coupé, reprise ---
  const panne = async (motif, status, corps, headers = {}) => p.route(motif, r => status ? r.fulfill({ status, contentType: 'application/json', headers, body: JSON.stringify(corps) }) : r.abort('internetdisconnected'));
  async function neuve() { await p.evaluate(() => { for (const c of Object.keys(localStorage)) if (/cache|place/.test(c)) localStorage.removeItem(c); }); await p.goto('about:blank'); await p.goto(B + '/univers/?appli'); }
  for (const [nom, status, corps, entetes, attendu] of [
    ['F1 429 : délai annoncé par le serveur', 429, { error: 'too_many_attempts' }, { 'Retry-After': '45' }, '45 secondes'],
    ['F2 503 : service indisponible', 503, { error: 'limit_unavailable' }, { 'Retry-After': '30' }, 'Réessayez dans'],
    ['F3 réseau coupé : message puis réessai', 0, null, {}, 'Connexion interrompue'],
  ]) await etape(nom, async () => {
    await panne('**/api/coffrets', status, corps, entetes); await neuve(); await bouton(/^Coffrets/); await voir(attendu); await photo(nom.slice(0, 2).toLowerCase() + '-etat');
    await p.unroute('**/api/coffrets'); await bouton(/^Réessayer/); await voir('Coffret');
  });
  await etape('F4 403 : accès refusé, sans bouton inutile', async () => {
    await panne('**/api/orders*', 403, { error: 'forbidden' }); await neuve(); await onglet('Mon espace'); await touche('Mes commandes'); await voir('Accès refusé'); await photo('f4-etat');
    if (await p.getByRole('button', { name: /Réessayer/ }).filter({ visible: true }).count()) throw new Error('réessai proposé sur un refus'); await p.unroute('**/api/orders*');
  });
  await etape('F5 401 : session expirée expliquée, reconnexion proposée', async () => {
    await panne('**/api/orders*', 401, { error: 'unauthorized' }); await neuve(); await onglet('Mon espace'); await touche('Mes commandes'); await voir(/session a expiré/); await photo('f5-etat'); await p.unroute('**/api/orders*');
  });
  await etape('F6 coupure en cours d’usage : bandeau, contenu gardé, retour automatique', async () => {
    await onglet('Accueil'); await voir('Nouveautés'); await ctx.setOffline(true); await voir('Connexion interrompue'); await voir('Nouveautés'); await photo('f6-hors-ligne');
    await ctx.setOffline(false); await visible(p.getByText('Connexion interrompue')).waitFor({ state: 'hidden', timeout: 9000 });
  });

  const bilan = resultats.filter(r => !r.ok).length;
  console.log(`\n${resultats.length - bilan}/${resultats.length} étapes réussies ; erreurs de page : ${erreursPage.length}`);
  if (erreursPage.length) console.log(erreursPage.slice(0, 5));
  if (constats.length) {
    require('fs').writeFileSync(`${out}/audit.json`, JSON.stringify(constats, null, 1));
    const total = k => constats.reduce((t, c) => t + (Array.isArray(c[k]) ? c[k].length : c[k]), 0);
    console.log(`audit : ${constats.length} écrans, ${total('actifs')} éléments actifs ; sans nom ${total('sansNom')}, sans rôle ${total('sansRole')}, cibles < 44 px ${total('petites')}, axe ${total('axe')}, débordement ${constats.filter(c => c.deborde > 1).length}, texte agrandi : débordement ${constats.filter(c => c.debordeAgrandi > 1).length}, coupé ${total('coupes')}`);
  }
  // Un audit en défaut fait échouer la recette : le seul affichage laissait passer un écran non conforme.
  const fautifs = constats.filter(c => ['sansNom', 'sansRole', 'petites', 'axe', 'coupes'].some(k => c[k].length) || c.deborde > 1 || c.debordeAgrandi > 1);
  if (fautifs.length) console.log(`audit en défaut ✘ ${fautifs.length} écran(s) : ${fautifs.map(c => c.ecran).join(', ')}`);
  await b.close();
  process.exit(bilan || fautifs.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
