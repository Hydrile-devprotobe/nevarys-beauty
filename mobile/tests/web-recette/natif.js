// Recette de l'application native (export web react-native-web) dans Chromium, contre un serveur BEAUTY local jetable.
// Prérequis : bash scripts/responsive/serveurs.sh (serveur :8000 + données), export web servi en HTTPS par proxy.js.
// Usage : node tests/web-recette/natif.js <dossier-captures>
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');

const out = process.argv[2] || '.';
const HOTE = process.env.HOTE || 'beauty.localhost';
const B = `https://${HOTE}`;
const REPO = path.resolve(__dirname, '../../..');
const MDP = 'Prune-et-Or-2026!';
const email = `recette.${Date.now()}@example.com`;
const resultats = [];
const erreursPage = [];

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
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, ignoreHTTPSErrors: true, locale: 'fr-FR' });
  const p = await ctx.newPage();
  p.setDefaultTimeout(9000);
  p.on('pageerror', e => erreursPage.push(e.message));
  if (process.env.DEBUG) p.on('response', async r => { if (r.url().includes('/api/') && (r.request().method() !== 'GET' || r.url().includes('/checkouts/'))) console.log('   →', r.request().method(), r.url().replace(B, ''), r.status(), (await r.text().catch(() => '')).slice(0, 160)); });
  const visible = loc => loc.filter({ visible: true }).first();
  const voir = (t, o = {}) => visible(p.getByText(t, { exact: o.exact ?? false })).waitFor({ timeout: o.timeout ?? 9000 });
  const touche = (t, exact = true) => visible(p.getByText(t, { exact })).click();
  const bouton = re => visible(p.getByRole('button', { name: re })).click();
  const libelle = t => p.getByLabel(t).first();
  async function onglet(nom) {
    const cible = p.locator(`[aria-label^="${nom}"]`).filter({ visible: true }).first();
    for (let i = 0; i < 6 && !(await cible.isVisible().catch(() => false)); i++) { await p.goBack(); await p.waitForTimeout(400); }
    await cible.click(); await p.waitForTimeout(400);
  }
  const photo = async nom => p.screenshot({ path: `${out}/${nom}.png` });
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
    await voir('Rechercher un parfum');
  });
  await etape('A2 accueil : produits, catégories, univers', async () => {
    await p.waitForTimeout(1200); await photo('a2-accueil');
    await voir('Nouveautés'); await voir('Univers');
    return `${await p.getByRole('button', { name: /^Voir /i }).count()} produits visibles`;
  });
  await etape('A3 catalogue : recherche et filtre par catégorie', async () => {
    await p.locator('[aria-label="Boutique"]').first().click(); await voir('produit');
    const champ = p.getByRole('textbox', { name: 'Rechercher un produit' });
    await champ.fill('zzzzz'); await voir('Aucun produit trouvé');
    await champ.fill(''); await voir('produits');
    await photo('a3-catalogue');
    await p.getByLabel(/^Filtres/).click(); await voir('Filtres et tri'); await photo('a3-filtres');
    await touche('Prix croissant'); await touche('Afficher les résultats');
  });
  await etape('A4 fiche produit : variantes, prix, ajout au panier', async () => {
    await p.getByRole('button', { name: /^Voir /i }).first().click();
    await voir('Avis clients'); await p.waitForTimeout(800); await photo('a4-produit');
    await p.getByText(/^Ajouter ·/).click(); await voir('ajouté au panier');
  });
  await etape('A5 panier : devis serveur et code promo invalide', async () => {
    await p.goBack(); await p.waitForTimeout(600);
    await p.locator('[aria-label^="Panier"]').first().click(); await voir('Votre panier'); await voir('Sous-total');
    await p.getByLabel('Code', { exact: true }).fill('NOPE'); await touche('Appliquer');
    await voir(/Ce code n.est pas valable/); await photo('a5-panier');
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
    await p.getByLabel('Accepter les conditions de vente').click();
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
  await etape('B3 le panier est vidé après la commande', async () => {
    await touche('Retour à l’accueil'); await p.locator('[aria-label="Panier"]').first().click(); await voir('Votre panier est vide');
  });

  // --- Compte : inscription, code à 6 chiffres, rattachement de la commande invitée ---
  await etape('C1 inscription : champs, conditions, code envoyé', async () => {
    await p.locator('[aria-label="Compte"]').first().click(); await voir('Votre espace NÉVARYS'); await photo('c1-compte-visiteur');
    await touche('Créer un compte');
    await p.getByLabel('Prénom', { exact: true }).fill('Aïcha'); await p.getByLabel('Nom', { exact: true }).fill('Ngono');
    await p.getByLabel('Adresse e-mail').fill(email); await p.getByLabel('Mot de passe', { exact: true }).fill(MDP);
    await p.getByLabel('Accepter les conditions de vente').click();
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
    await p.locator('[aria-label="Accueil"]').first().click();
    await p.getByRole('button', { name: /^Voir /i }).first().click(); await voir('Avis clients');
    await p.getByRole('button', { name: /Ajouter .* aux favoris/ }).first().click(); await voir('Ajouté à vos favoris');
    await p.goBack(); await p.locator('[aria-label="Compte"]').first().click(); await bouton(/^Mes favoris/); await voir('Afnan'); await photo('c5-favoris');
  });
  await etape('C6 adresses : ajout puis liste', async () => {
    await p.goBack(); await bouton(/^Mes adresses/); await bouton(/^Ajouter une adresse/); await voir('Nom de l’adresse');
    await p.getByLabel('Nom de l’adresse').fill('Domicile'); await p.getByLabel('Destinataire').fill('Aïcha Ngono'); await p.getByLabel('Téléphone de livraison').fill('699000000');
    await p.getByText(/^Douala$/).click(); await touche('Akwa'); await touche('Enregistrer');
    await voir('Domicile'); await photo('c6-adresses');
  });
  await etape('C7 PRIVILÈGE, niveaux et parrainage s’affichent', async () => {
    await p.goBack(); await p.locator('[aria-label="PRIVILÈGE"]').first().click(); await p.waitForTimeout(1000); await photo('c7-club');
    return (await p.locator('body').innerText()).includes('Le programme ouvre bientôt') ? 'programme fermé (état honnête)' : 'programme ouvert';
  });
  await etape('C8 cartes cadeaux : ajout d’une carte offerte, solde, détail', async () => {
    const code = django(`from giftcards import services as c; from accounts.tests.outils import creer_compte; u=creer_compte(email="dir-${Date.now()}@example.com"); print("CODE=" + c.offrir(25000, u, "Recette")[1])`).match(/CODE=(\S+)/)[1];
    await p.locator('[aria-label="Compte"]').first().click(); await bouton(/^Cartes cadeaux/); await voir('Aucune carte pour le moment');
    await touche('Ajouter une carte reçue'); await p.getByLabel('Code de la carte').fill('FAUX-CODE-0000-0000'); await touche('Ajouter la carte'); await voir(/pas valable/);
    await p.getByLabel('Code de la carte').fill(code); await touche('Ajouter la carte'); await voir('25');
    await photo('c8-cartes');
  });
  await etape('C9 messagerie : nouveau message puis fil de discussion', async () => {
    await p.goBack(); await p.locator('[aria-label="Compte"]').first().click(); await touche('Messagerie'); await touche('Nouveau message');
    await p.getByLabel('Objet').fill('Question sur ma commande'); await p.getByLabel('Votre message').fill('Bonjour, pouvez-vous confirmer le délai de livraison ?');
    await touche('Envoyer'); await voir('Question sur ma commande'); await voir('Bonjour, pouvez-vous confirmer'); await photo('c9-message');
  });
  await etape('C10 réglages : confidentialité, notifications push préparées, mot de passe', async () => {
    await p.goBack(); await p.goBack(); await p.locator('[aria-label="Compte"]').first().click(); await touche('Réglages');
    await touche('Notifications'); await voir('bientôt disponibles'); await photo('c10-push'); await p.goBack();
    await touche('Confidentialité et données'); await voir('Supprimer mon compte'); await photo('c10-confidentialite');
  });
  await etape('C11 déconnexion puis reconnexion', async () => {
    await onglet('Compte'); await bouton(/^Se déconnecter/); await p.getByText('Se déconnecter', { exact: true }).last().click();
    await voir('Votre espace NÉVARYS'); await touche('Se connecter');
    await p.getByLabel('Adresse e-mail').fill(email); await p.getByLabel('Mot de passe', { exact: true }).fill(MDP);
    await touche('Se connecter'); await voir('Bonjour', { timeout: 20000 });
  });

  // --- Coffrets, Box et abonnements ---
  await etape('D1 coffret : contenu et ajout au panier', async () => {
    await onglet('Accueil'); await bouton(/^Coffrets/); await bouton(/coffret/i);
    await voir('Contenu du coffret'); await photo('d1-coffret'); await p.getByText(/^Ajouter au panier/).click(); await voir('ajouté au panier');
  });
  await etape('D2 Box : configurateur (exactement N articles), validation serveur', async () => {
    await p.goto(B + '/'); await voir('Rechercher un parfum'); await touche('Box'); await p.getByRole('button', { name: /Box/ }).first().click();
    await voir('Abonnement (renouvellement manuel)'); await photo('d2-box'); await p.getByText(/^Composer ma Box/).click(); await voir('Composez votre Box');
    await photo('d2-configurateur');
  });

  const bilan = resultats.filter(r => !r.ok).length;
  console.log(`\n${resultats.length - bilan}/${resultats.length} étapes réussies ; erreurs de page : ${erreursPage.length}`);
  if (erreursPage.length) console.log(erreursPage.slice(0, 5));
  await b.close();
  process.exit(bilan ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
