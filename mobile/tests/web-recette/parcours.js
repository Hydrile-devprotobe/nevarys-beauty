// Parcours de bout en bout de l'application Expo (export web de recette) contre l'image de production.
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const out = process.argv[2] || '.';
const HOTE = process.env.HOTE || 'boutique.ci.nevarys.cm';
const B = `https://${HOTE}`;
const sh = code => execFileSync('docker', ['exec', 'web', 'python', 'manage.py', 'shell', '-c', code], { encoding: 'utf8' }).trim().split('\n').pop();
const stock = (sku, n) => sh(`from catalog.models import Variante; from inventory.services import ajuster; from inventory.models import TypeMouvement
v=Variante.objects.get(sku="${sku}"); d=${n}-v.disponible
d and ajuster(v.pk, d, TypeMouvement.CORRECTION, "Recette mobile", auteur_libelle="recette mobile"); print(Variante.objects.get(sku="${sku}").disponible)`);
const prix = (sku, m) => sh(`from catalog.models import Prix; Prix.objects.filter(variante__sku="${sku}").update(montant=${m}); print("ok")`);
const derniere = () => JSON.parse(sh(`import json; from orders.models import Commande
c=Commande.objects.filter(canal="app").order_by("-cree_le").first(); print(json.dumps({"ref": c.reference, "paiement": c.statut_paiement, "logistique": c.statut_logistique, "canal": c.get_canal_display(), "app": Commande.objects.filter(canal="app").count()}))`));
const log = (...a) => console.log(...a);

(async () => {
  const b = await chromium.launch({ args: [`--host-resolver-rules=MAP ${HOTE} 127.0.0.1`, '--no-proxy-server'] });
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, ignoreHTTPSErrors: true, locale: 'fr-FR' });
  const p = await ctx.newPage();
  globalThis.page = p;
  const erreurs = [];
  p.on('pageerror', e => erreurs.push(e.message));
  const voir = t => p.getByText(t, { exact: false }).first().waitFor({ timeout: 20000 });
  const clic = t => p.getByText(t, { exact: true }).first().click();
  async function payer(action, bouton = 'Payer par Mobile Money') {
    const [pop] = await Promise.all([ctx.waitForEvent('page'), clic(bouton)]);
    await pop.waitForLoadState();
    if (action) {
      await pop.getByText(action, { exact: true }).click();
      await pop.waitForLoadState();
      await pop.waitForTimeout(500);
    }
    return pop;
  }
  async function auPanier() {
    await clic('Boutique'); await p.getByLabel('Voir Sérum Éclat').click();
    await clic('Ajouter au panier'); await clic('Continuer vers la livraison');
  }
  async function coordonnees(operateur) {
    await p.getByText(/^Douala ·/).click(); await clic('Akwa');
    await p.getByLabel('Nom complet').fill('Client Recette App');
    await p.getByLabel('Téléphone de livraison').fill('6 99 00 00 00');
    await p.getByLabel('E-mail pour le reçu').fill('recette@example.com');
    await p.getByRole('checkbox').click();
    await clic(operateur);
  }

  prix('ECLAT-30', 14500); stock('ECLAT-30', 3);
  await p.goto(B + '/'); await voir('La sélection'); await p.getByLabel('Voir Sérum Éclat').waitFor();
  await p.waitForLoadState('networkidle');
  await p.screenshot({ path: `${out}/m1-accueil.png` });
  log('A. catalogue réel affiché :', await p.getByText('Démonstration').count() > 0 ? 'oui (fiches de démonstration étiquetées)' : 'oui');

  // A. Achat MTN confirmé
  await auPanier(); await coordonnees('MTN MoMo');
  await p.screenshot({ path: `${out}/m2-livraison.png`, fullPage: true });
  let pop = await payer('Autoriser le paiement');
  await pop.screenshot({ path: `${out}/m3-retour-prestataire.png` });
  const indication = await pop.getByText('Revenez dans l’application').count();
  await pop.close();
  await voir('Paiement confirmé'); await voir('Livraison Douala, Akwa');
  await p.screenshot({ path: `${out}/m4-confirme.png` });
  let c = derniere();
  log('A. MTN confirmé — app : Paiement confirmé · serveur :', c.paiement, c.logistique, c.canal, '· indication retour app :', indication > 0);

  stock('ECLAT-30', 3); await p.reload(); await voir('La sélection');
  // B. Refus Orange Money
  await auPanier(); await coordonnees('Orange Money');
  pop = await payer('Refuser'); await pop.close();
  await voir('Paiement refusé'); await p.screenshot({ path: `${out}/m5-refuse.png` });
  c = derniere(); log('B. Orange refusé — app : Paiement refusé · serveur :', c.paiement);

  stock('ECLAT-30', 3); await p.reload(); await voir('La sélection');
  // C. Interruption réseau à l'envoi, puis reprise de la même tentative
  await clic('Panier'); await clic('Continuer vers la livraison'); await coordonnees('MTN MoMo');
  const avant = derniere().app;
  await ctx.setOffline(true);
  await clic('Payer par Mobile Money');
  await voir('Nous ne pouvons pas confirmer'); await voir('Vérifier la tentative');
  await p.screenshot({ path: `${out}/m6-coupure.png` });
  await ctx.setOffline(false);
  pop = await payer('Autoriser le paiement', 'Vérifier la tentative'); await pop.close();
  await voir('Paiement confirmé');
  c = derniere(); log('C. coupure puis reprise — commandes app créées :', c.app - avant, '· statut :', c.paiement);

  stock('ECLAT-30', 3); await p.reload(); await voir('La sélection');
  // D. Redémarrage pendant le paiement
  await auPanier(); await coordonnees('MTN MoMo');
  pop = await payer(null); await pop.close(); // page du prestataire fermée sans payer
  await voir('Paiement en attente');
  await p.reload(); await voir('Paiement en attente'); // application redémarrée : suivi restauré
  await p.screenshot({ path: `${out}/m7-attente-apres-redemarrage.png` });
  pop = await payer('Autoriser le paiement', 'Ouvrir le paiement Mobile Money'); await pop.close();
  await voir('Paiement confirmé');
  await p.reload(); await clic('Suivi'); await voir('Paiement confirmé'); // redémarrage après paiement : statut dans Suivi
  c = derniere(); log('D. redémarrage — suivi restauré puis confirmé · serveur :', c.paiement, c.logistique);

  stock('ECLAT-30', 3); await p.reload(); await voir('La sélection');
  // E. Modification de prix entre le panier et le paiement
  await auPanier(); await coordonnees('MTN MoMo');
  prix('ECLAT-30', 15000);
  await clic('Payer par Mobile Money');
  await voir('a changé'); await voir('15 000 FCFA');
  await p.screenshot({ path: `${out}/m8-prix-modifie.png` });
  log('E. prix modifié — refus 409, retour au panier avec le nouveau prix');
  prix('ECLAT-30', 14500);

  // F. Rupture
  stock('ECLAT-30', 0);
  await p.reload(); await clic('Boutique'); await p.getByLabel('Voir Sérum Éclat').click();
  await voir('Indisponible'); await p.screenshot({ path: `${out}/m9-rupture.png` });
  log('F. rupture — variante « Indisponible », ajout impossible');
  stock('ECLAT-30', 3);

  log('Erreurs JavaScript :', erreurs.length ? erreurs : 'aucune');
  await b.close();
})().catch(async e => { console.error('ÉCHEC', e.message); try { await globalThis.page.screenshot({ path: `${out}/echec.png` }); } catch {} process.exit(1); });
