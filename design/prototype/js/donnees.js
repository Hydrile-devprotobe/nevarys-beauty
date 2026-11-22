/* Données de recette du prototype — FICTIVES.
   Produits, zones, commandes et personnes sont des exemples de conception.
   Les photos proviennent de la démo mobile (visuels générés) et sont
   systématiquement étiquetées « Visuel de démonstration ». */
'use strict';

const N = {};

N.prix = montant => `${String(montant).replace(/\B(?=(\d{3})+(?!\d))/g, ' ')} FCFA`;
N.ico = (nom, cls = '') => `<svg class="ico ${cls}" aria-hidden="true" focusable="false"><use href="#i-${nom}"/></svg>`;
N.esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* Dates stockées en UTC, affichées dans le fuseau Africa/Douala. */
const formatDate = new Intl.DateTimeFormat('fr-FR', { timeZone: 'Africa/Douala', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const formatHeure = new Intl.DateTimeFormat('fr-FR', { timeZone: 'Africa/Douala', hour: '2-digit', minute: '2-digit' });
N.date = iso => formatDate.format(new Date(iso));
N.heure = iso => formatHeure.format(new Date(iso));

N.marche = {
  pays: 'CM', nom: 'Cameroun', devise: 'XAF', affichage: 'FCFA', langue: 'fr', traduction: 'en (préparée)',
  fuseau: 'Africa/Douala', operateurs: ['mtn', 'orange'], prestataire: 'Adaptateur simulé (recette)',
};
N.operateurs = {
  mtn: { libelle: 'MTN MoMo', aide: 'Validation sur votre téléphone MTN' },
  orange: { libelle: 'Orange Money', aide: 'Validation sur votre téléphone Orange' },
};

/* Zones de recette : à remplacer par les quartiers validés par la logistique. */
N.zones = [
  { id: 'douala-pilote', libelle: 'Douala', frais: 1500, delai: '24 à 48 h', quartiers: ['Akwa', 'Bonanjo', 'Bonapriso', 'Bali', 'Deïdo', 'Makepe'] },
  { id: 'yaounde-pilote', libelle: 'Yaoundé', frais: 2000, delai: '48 à 72 h', quartiers: ['Bastos', 'Centre-ville', 'Essos', 'Mvog-Mbi', 'Ngousso'] },
];

N.photos = {
  serum: { petit: 'img/demo/serum-400.webp', grand: 'img/demo/serum-grand.webp' },
  parfum: { petit: 'img/demo/parfum-400.webp', grand: 'img/demo/parfum-grand.webp' },
  creme: { petit: 'img/demo/creme-400.webp', grand: 'img/demo/creme-grand.webp' },
  hero: { petit: 'img/demo/hero-400.webp', grand: 'img/demo/hero-grand.webp' },
};

/* stock = physique − réservé, calculé côté serveur. */
N.produits = [
  {
    id: 'eclat', nom: 'Sérum Éclat', categorie: 'Soins', statut: 'publie', photo: 'serum',
    alt: 'Flacon compte-gouttes en verre prune posé sur une pierre claire',
    accroche: 'Un sérum visage léger, présenté dans un flacon compte-gouttes en verre prune.',
    usage: 'Appliquer trois à quatre gouttes matin et soir sur peau propre, avant la crème.',
    inci: 'Liste INCI fournie par le fabricant — à reporter depuis la fiche validée.',
    precautions: 'Usage externe. Éviter le contour des yeux. Tenir hors de portée des enfants.',
    variantes: [{ sku: 'ECLAT-30', libelle: '30 ml', montant: 14500, physique: 14, reserve: 2, seuil: 4, actif: true }],
  },
  {
    id: 'ambre', nom: 'Ambre de Nuit', categorie: 'Parfums', statut: 'publie', photo: 'parfum',
    alt: 'Flacon de parfum ambré au bouchon doré sur un socle en pierre',
    accroche: 'Une eau de parfum aux notes ambrées, dans un flacon en verre fumé.',
    usage: 'Vaporiser sur les points de pulsation, à distance des vêtements clairs.',
    inci: 'Composition et allergènes déclarés selon la fiche fournisseur.',
    precautions: 'Inflammable. Ne pas vaporiser près d’une flamme. Usage externe.',
    variantes: [
      { sku: 'AMBRE-30', libelle: '30 ml', montant: 22000, physique: 5, reserve: 1, seuil: 2, actif: true },
      { sku: 'AMBRE-50', libelle: '50 ml', montant: 32000, physique: 1, reserve: 0, seuil: 2, actif: true },
    ],
  },
  {
    id: 'velours', nom: 'Crème Velours', categorie: 'Soins', statut: 'publie', photo: 'creme',
    alt: 'Pot de crème ouvert à la texture épaisse, couvercle doré',
    accroche: 'Une crème visage à la texture enveloppante, présentée en pot.',
    usage: 'Appliquer une noisette sur le visage et le cou en mouvements circulaires.',
    inci: 'Liste INCI fournie par le fabricant — à reporter depuis la fiche validée.',
    precautions: 'Usage externe. En cas d’irritation, cesser l’utilisation.',
    variantes: [{ sku: 'VELOURS-50', libelle: '50 ml', montant: 12500, physique: 9, reserve: 0, seuil: 3, actif: true }],
  },
  {
    id: 'satin', nom: 'Huile Satin', categorie: 'Soins', statut: 'publie', photo: null,
    alt: '', accroche: 'Une huile sèche corps et cheveux.',
    usage: 'Réchauffer quelques gouttes entre les paumes et appliquer.',
    inci: 'À compléter depuis la fiche fournisseur.', precautions: 'Usage externe.',
    variantes: [{ sku: 'SATIN-50', libelle: '50 ml', montant: 9500, physique: 0, reserve: 0, seuil: 3, actif: true }],
  },
  {
    id: 'iris', nom: 'Brume Iris', categorie: 'Parfums', statut: 'publie', photo: null,
    alt: '', accroche: 'Une brume parfumée poudrée pour le corps.',
    usage: 'Vaporiser sur le corps après la douche.',
    inci: 'Composition et allergènes déclarés selon la fiche fournisseur.', precautions: 'Inflammable.',
    variantes: [
      { sku: 'IRIS-15', libelle: '15 ml', montant: 11000, physique: 0, reserve: 0, seuil: 2, actif: true },
      { sku: 'IRIS-50', libelle: '50 ml', montant: 26000, physique: 6, reserve: 0, seuil: 2, actif: true },
    ],
  },
  {
    id: 'baume', nom: 'Baume Lèvres Prune', categorie: 'Soins', statut: 'publie', photo: null,
    alt: '', accroche: 'Un baume teinté pour les lèvres.',
    usage: 'Appliquer directement sur les lèvres.',
    inci: 'Liste INCI fournie par le fabricant.', precautions: 'Usage externe.',
    variantes: [{ sku: 'BAUME-4', libelle: '4 g', montant: 4500, physique: 20, reserve: 0, seuil: 5, actif: true }],
  },
  {
    id: 'foulard', nom: 'Foulard Signature', categorie: 'Vestiaire', statut: 'brouillon', photo: null,
    alt: '', accroche: 'Un carré en twill imprimé du losange NÉVARYS.',
    usage: '', inci: '', precautions: '', composition: '', guideTailles: '',
    variantes: [{ sku: 'FOULARD-90', libelle: '90 × 90 cm', montant: 18000, physique: 0, reserve: 0, seuil: 2, actif: false }],
  },
];
N.produit = id => N.produits.find(p => p.id === id);
N.dispo = v => Math.max(0, v.physique - v.reserve);
N.publies = () => N.produits.filter(p => p.statut === 'publie');
N.prixMin = p => Math.min(...p.variantes.map(v => v.montant));

N.collection = {
  id: 'rituel-eclat', nom: 'Rituel Éclat', surtitre: 'Collection',
  texte: 'Quatre soins pour une routine simple, matin et soir.',
  produits: ['eclat', 'velours', 'baume', 'satin'],
};

N.campagnes = [
  {
    id: 'rituel-eclat-nov', titre: 'La beauté, en signature.', nom: 'Rituel Éclat — ouverture accueil', statut: 'encours',
    emplacement: 'Accueil BEAUTY — ouverture', collection: 'rituel-eclat', media: 'hero',
    debut: '2026-11-20T07:00:00Z', fin: '2026-11-30T22:59:00Z', canal: 'instagram', angle: 'Routine du soir, gestes simples',
    utm: { source: 'instagram', medium: 'social', campaign: 'rituel-eclat-nov26' },
  },
  {
    id: 'fetes-dec', titre: 'Offrir une signature.', nom: 'Fêtes de fin d’année', statut: 'programmee',
    emplacement: 'Accueil BEAUTY — ouverture', collection: 'rituel-eclat', media: 'parfum',
    debut: '2026-12-01T07:00:00Z', fin: '2026-12-31T22:59:00Z', canal: 'whatsapp', angle: 'Idées cadeaux parfums',
    utm: { source: 'whatsapp', medium: 'messaging', campaign: 'fetes-dec26' },
  },
  {
    id: 'lancement', titre: 'NÉVARYS arrive à Douala.', nom: 'Pré-lancement', statut: 'terminee',
    emplacement: 'Accueil BEAUTY — ouverture', collection: 'rituel-eclat', media: 'serum',
    debut: '2026-11-01T07:00:00Z', fin: '2026-11-19T22:59:00Z', canal: 'facebook', angle: 'Annonce de la boutique',
    utm: { source: 'facebook', medium: 'social', campaign: 'prelancement-nov26' },
  },
];

N.medias = [
  { id: 'hero', fichier: 'ouverture-rituel.webp', photo: 'hero', alt: 'Flacon de sérum et pot de crème sur une pierre, fleurs prune en arrière-plan', droits: 'Visuel généré — démonstration uniquement', fin: null, statut: 'publie', usages: 2, dims: '830 × 748' },
  { id: 'serum', fichier: 'serum-eclat-packshot.webp', photo: 'serum', alt: 'Flacon compte-gouttes en verre prune posé sur une pierre claire', droits: 'Visuel généré — démonstration uniquement', fin: null, statut: 'publie', usages: 1, dims: '500 × 650' },
  { id: 'parfum', fichier: 'ambre-de-nuit.webp', photo: 'parfum', alt: 'Flacon de parfum ambré au bouchon doré sur un socle en pierre', droits: 'Visuel généré — démonstration uniquement', fin: null, statut: 'publie', usages: 2, dims: '600 × 750' },
  { id: 'creme', fichier: 'creme-velours.webp', photo: 'creme', alt: 'Pot de crème ouvert à la texture épaisse, couvercle doré', droits: 'Visuel généré — démonstration uniquement', fin: null, statut: 'publie', usages: 1, dims: '520 × 650' },
  { id: 'foulard-1', fichier: 'foulard-essai-01.jpg', photo: null, alt: '', droits: 'Shooting à planifier — droits non consignés', fin: null, statut: 'prive', usages: 0, dims: '3000 × 3750' },
];

/* Commandes de recette (horodatage UTC). */
N.commandes = [
  {
    ref: 'NV-24117', date: '2026-11-22T09:42:00Z', client: 'Client test A.', tel: '+237 6•• •• •• 12', zone: 'douala-pilote', quartier: 'Akwa', repere: 'Près de la pharmacie du Centre',
    operateur: 'mtn', lignes: [['ECLAT-30', 1, 14500], ['VELOURS-50', 1, 12500]], frais: 1500, paiement: 'paid', logistique: 'apreparer',
    tentatives: [{ ref: 'NV-24117-A1', fournisseur: 'pay_sim_8f21', statut: 'Succès vérifié', montant: 28500, le: '2026-11-22T09:44:00Z' }],
    evenements: [['2026-11-22T09:42:00Z', 'Commande créée, stock réservé (2 SKU)'], ['2026-11-22T09:44:00Z', 'Webhook reçu — signature valide'], ['2026-11-22T09:44:02Z', 'Statut vérifié auprès du prestataire : succès, 28 500 XAF'], ['2026-11-22T09:44:02Z', 'Réservation convertie, reçu e-mail en file']],
  },
  {
    ref: 'NV-24116', date: '2026-11-22T10:31:00Z', client: 'Client test B.', tel: '+237 6•• •• •• 48', zone: 'douala-pilote', quartier: 'Bonapriso', repere: '',
    operateur: 'orange', lignes: [['AMBRE-30', 1, 22000]], frais: 1500, paiement: 'pending', logistique: 'attente',
    tentatives: [{ ref: 'NV-24116-A1', fournisseur: 'pay_sim_9c07', statut: 'En attente d’autorisation', montant: 23500, le: '2026-11-22T10:31:00Z' }],
    evenements: [['2026-11-22T10:31:00Z', 'Commande créée, stock réservé jusqu’à 10:46 (heure de Douala +15 min)']],
  },
  {
    ref: 'NV-24115', date: '2026-11-22T08:05:00Z', client: 'Client test C.', tel: '+237 6•• •• •• 70', zone: 'yaounde-pilote', quartier: 'Bastos', repere: 'Portail bleu',
    operateur: 'orange', lignes: [['AMBRE-50', 1, 32000]], frais: 2000, paiement: 'review', logistique: 'bloquee',
    ecart: 'Succès tardif reçu à 08:41 après expiration et libération de la réservation à 08:20. AMBRE-50 : disponible 1, réservé 0. Préparation bloquée.',
    tentatives: [{ ref: 'NV-24115-A1', fournisseur: 'pay_sim_4b3e', statut: 'Succès tardif — à rapprocher', montant: 34000, le: '2026-11-22T08:41:00Z' }],
    evenements: [['2026-11-22T08:05:00Z', 'Commande créée, stock réservé'], ['2026-11-22T08:20:00Z', 'Délai dépassé, réservation libérée'], ['2026-11-22T08:41:00Z', 'Webhook succès reçu — vérification serveur : succès 34 000 XAF'], ['2026-11-22T08:41:01Z', 'Écart détecté, alerte envoyée à la Direction']],
  },
  {
    ref: 'NV-24114', date: '2026-11-21T15:12:00Z', client: 'Client test D.', tel: '+237 6•• •• •• 05', zone: 'douala-pilote', quartier: 'Bali', repere: '',
    operateur: 'mtn', lignes: [['BAUME-4', 1, 4500]], frais: 1500, paiement: 'paid', logistique: 'expediee', transport: { transporteur: 'Coursier partenaire (fictif)', numero: 'CP-55812' },
    tentatives: [{ ref: 'NV-24114-A1', fournisseur: 'pay_sim_1aa9', statut: 'Succès vérifié', montant: 6000, le: '2026-11-21T15:14:00Z' }],
    evenements: [['2026-11-21T15:12:00Z', 'Commande créée'], ['2026-11-21T15:14:00Z', 'Paiement vérifié'], ['2026-11-22T07:30:00Z', 'Expédition saisie par Logistique (L. Mbarga)']],
  },
  {
    ref: 'NV-24113', date: '2026-11-21T11:02:00Z', client: 'Client test E.', tel: '+237 6•• •• •• 33', zone: 'yaounde-pilote', quartier: 'Essos', repere: '',
    operateur: 'mtn', lignes: [['ECLAT-30', 1, 14500]], frais: 2000, paiement: 'failed', logistique: 'aucune',
    tentatives: [{ ref: 'NV-24113-A1', fournisseur: 'pay_sim_77d0', statut: 'Refusé par l’opérateur', montant: 16500, le: '2026-11-21T11:05:00Z' }],
    evenements: [['2026-11-21T11:02:00Z', 'Commande créée'], ['2026-11-21T11:05:00Z', 'Refus vérifié, réservation libérée']],
  },
  {
    ref: 'NV-24110', date: '2026-11-18T13:20:00Z', client: 'Client test F.', tel: '+237 6•• •• •• 91', zone: 'douala-pilote', quartier: 'Deïdo', repere: '',
    operateur: 'orange', lignes: [['VELOURS-50', 1, 12500]], frais: 1500, paiement: 'paid', logistique: 'retour',
    retour: 'Demande du 21 nov. : pot reçu abîmé. Article à réceptionner puis inspecter.',
    tentatives: [{ ref: 'NV-24110-A1', fournisseur: 'pay_sim_02fe', statut: 'Succès vérifié', montant: 14000, le: '2026-11-18T13:22:00Z' }],
    evenements: [['2026-11-18T13:20:00Z', 'Commande créée'], ['2026-11-19T16:00:00Z', 'Livrée'], ['2026-11-21T09:10:00Z', 'Demande de retour enregistrée (SAV)']],
  },
];
N.commande = ref => N.commandes.find(c => c.ref === ref);
N.varianteSku = sku => { for (const p of N.produits) for (const v of p.variantes) if (v.sku === sku) return { p, v }; return {}; };
N.totalCommande = c => c.lignes.reduce((t, [, q, m]) => t + q * m, 0) + c.frais;

/* Libellés partagés BEAUTY web / mobile (identiques à mobile/src/App.tsx). */
N.libellesPaiement = {
  pending: 'Paiement en attente', paid: 'Paiement confirmé', failed: 'Paiement refusé',
  expired: 'Paiement expiré', review: 'Paiement en cours de vérification',
};
N.libellesLivraison = { preparing: 'En préparation', shipped: 'Expédiée', delivered: 'Livrée' };
/* Libellés WORKSHOP (vue équipe). */
N.statutPaiementW = {
  pending: ['attente', 'horloge', 'En attente'], paid: ['ok', 'ok', 'Paiement confirmé'],
  failed: ['erreur', 'refus', 'Paiement non abouti'], expired: ['erreur', 'refus', 'Paiement non abouti'],
  review: ['verif', 'alerte', 'À rapprocher'],
};
N.statutLogistiqueW = {
  apreparer: ['attente', 'boite', 'À préparer'], preparation: ['attente', 'boite', 'En préparation'],
  expediee: ['ok', 'camion', 'Expédiée'], livree: ['ok', 'ok', 'Livrée'], attente: ['neutre', 'horloge', 'Attente paiement'],
  bloquee: ['verif', 'cadenas', 'Préparation bloquée'], aucune: ['neutre', 'moins', 'Aucune'], retour: ['verif', 'demitour', 'Retour demandé'],
};
N.statut = ([ton, icone, libelle]) => `<span class="statut statut--${ton}">${N.ico(icone, 'ico-s')}${libelle}</span>`;

N.roles = {
  direction: { libelle: 'Direction', personne: 'A. Ngo (Direction)', initiales: 'AN' },
  catalogue: { libelle: 'Catalogue et Communication', personne: 'C. Eyenga (Catalogue)', initiales: 'CE' },
  logistique: { libelle: 'Logistique', personne: 'L. Mbarga (Logistique)', initiales: 'LM' },
};
/* Matrice des droits — source unique pour la navigation et les actions. */
N.droits = {
  direction: ['tableau', 'produits', 'prix', 'publier', 'stock', 'ajuster', 'commandes', 'adresses', 'expedier', 'rapprocher', 'rembourser', 'medias', 'campagnes', 'reglages'],
  catalogue: ['tableau', 'produits', 'publier', 'medias', 'campagnes'],
  logistique: ['tableau', 'stock', 'ajuster', 'commandes', 'adresses', 'expedier'],
};
