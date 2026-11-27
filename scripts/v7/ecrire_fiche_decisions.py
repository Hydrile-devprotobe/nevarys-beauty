"""Génère docs/v7/01-FICHE-DECISIONS.md : fiche de décision groupée (phase 1), listes d'ID issues du registre."""

import csv
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
L = list(csv.DictReader(open(RACINE / "docs/v7/inventaire-344.csv", encoding="utf-8")))


def ids(d):
    sel = [r["id"] for r in L if r["dependances"] == d]
    return ", ".join(sel), len(sel)


# (code, titre, règles proposées, options, permissions, données, API, migrations, risques, critères, externe, questions bloquantes)
DOM = [
    (
        "D01",
        "Comptes clients, OTP, récupération, suppression, consentement",
        "Compte facultatif : l'achat invité reste possible et inchangé. Inscription e-mail + mot de passe ; téléphone Cameroun facultatif. Vérification par code à 6 chiffres à usage unique (validité 10 min, 5 essais). Récupération par lien/code. Suppression = anonymisation (commandes conservées sans données personnelles, obligations comptables). Consentements horodatés et révocables.",
        "A) e-mail seul ; B) e-mail + SMS OTP ; C) téléphone seul (usage local). Rattachement des commandes invité par e-mail vérifié.",
        "Modèle `Client` distinct de `accounts.User` (pas de rôle WORKSHOP, jamais d'accès staff) ; sessions séparées, cookies propres à l'hôte BEAUTY ; limitation des essais (axes).",
        "Client, AdresseClient, ConsentementClient, CodeVerification (hachés), lien Commande→Client nullable.",
        "Web d'abord (Django) ; API mobile : /api/account/* avec jeton court + rafraîchissement ; compatibilité /api/catalog et /api/checkouts inchangée.",
        "Additives et réversibles (tables nouvelles, FK nullable) ; testées aller/retour sur données fictives.",
        "Prise de contrôle de compte (OTP), énumération d'e-mails, RGPD/loi camerounaise sur les données personnelles, coût SMS.",
        "Parcours invité identique ; inscription → vérification → connexion ; commandes rattachées ; suppression anonymise ; audit ; aucune donnée personnelle dans journaux/URL.",
        "Fournisseur SMS ou e-mail transactionnel (production).",
        "Canal OTP (SMS/e-mail) ? Durée de conservation des données ? Authentification par mot de passe ou OTP seul ?",
    ),
    (
        "D02",
        "CRM, segmentation, notes internes, historique d'interactions",
        "Fiche client WORKSHOP en lecture (commandes, SAV, consentements) ; notes internes et étiquettes saisies par la Direction ; segmentation par règles lisibles (montant, récence, zone) sans profilage automatique.",
        "A) sans compte client (clients déduits des commandes invité, par e-mail) ; B) après D01.",
        "Nouveau droit `voir_clients` (Direction, Catalogue : agrégats seulement) ; `voir_coordonnees_clients` conservé pour Logistique.",
        "NoteClient, Etiquette, Segment ; vues SQL/agrégats.",
        "WORKSHOP uniquement.",
        "Additives.",
        "Données personnelles exposées à plus de rôles ; profilage.",
        "Accès par rôle testé ; journalisation de chaque consultation de fiche ; export interdit sans droit.",
        "—",
        "Périmètre des données visibles par rôle ? Segments initiaux ?",
    ),
    (
        "D03",
        "Avis et modération",
        "Avis déposés uniquement après commande livrée (vérifiés), note 1 à 5, texte court ; modération a priori par Catalogue et Communication ; réponse de la marque ; signalement.",
        "A) après D01 seulement ; B) via lien de suivi invité (jeton) avec preuve d'achat.",
        "Dépôt : client ; modération : Catalogue et Communication.",
        "Avis, ReponseAvis, SignalementAvis.",
        "GET/POST /api/products/<id>/reviews.",
        "Additives.",
        "Faux avis, contenus illicites, notes affichées sans volume suffisant.",
        "Aucun avis publié sans modération ; moyenne calculée seulement sur avis publiés ; lien commande vérifié.",
        "—",
        "Modération a priori ou a posteriori ? Seuil d'affichage de la moyenne ?",
    ),
    (
        "D04",
        "Favoris, recommandations, assistant IA",
        "Favoris liés au compte (D01), synchronisés mobile/web. Recommandations : règles déterministes (même catégorie, achetés ensemble) sans IA. Assistant IA : hors périmètre tant qu'aucun fournisseur ni cadre de données n'est validé.",
        "A) favoris locaux (appareil) sans compte ; B) favoris de compte.",
        "Client.",
        "Favori(client, produit).",
        "/api/favorites.",
        "Additives.",
        "IA : transmission de données à un tiers, réponses inexactes sur des produits cosmétiques.",
        "Favoris persistants ; recommandations explicables ; aucune IA activée sans validation.",
        "Fournisseur d'IA (si retenu).",
        "Assistant IA : oui/non, fournisseur, garde-fous ?",
    ),
    (
        "D05",
        "Coffrets, Box, abonnements",
        "Coffret = produit composé de variantes réelles, prix propre (aucun prix inventé), stock = minimum des composants. Box = formule (périodicité, contenu, prix) saisie dans WORKSHOP. **Renouvellement manuel** : à chaque échéance un paiement Mobile Money est demandé ; aucune hypothèse de prélèvement automatique. Suspension/résiliation par le client avant l'échéance.",
        "A) coffrets seuls (sans abonnement) ; B) coffrets + Box à renouvellement manuel ; C) B + rappels automatiques.",
        "Direction (formules, prix) ; Catalogue (contenus) ; Logistique (préparation).",
        "Coffret, CoffretLigne, FormuleBox, Abonnement, EcheanceAbonnement.",
        "/api/boxes, /api/subscriptions.",
        "Additives ; réservations de stock réutilisent le mécanisme existant.",
        "Impayés, stock engagé sans paiement, obligations d'information du consommateur.",
        "Échéance → paiement hébergé → préparation ; stock réservé seulement après paiement ; suspension/résiliation tracées.",
        "Capacité de prélèvement récurrent Notch Pay (non confirmée).",
        "Formules et prix ? Délai de réservation d'une Box payée ? Conditions de résiliation ?",
    ),
    (
        "D06",
        "Promotions, codes promo, ventes flash, bannières",
        "Remise = pourcentage ou montant, période, plafond, cumul interdit par défaut, éligibilité par produit/collection ; calcul exclusivement serveur, prix barré = prix de référence saisi ; vente flash = promotion à fin réelle (compte à rebours serveur, jamais fictif).",
        "A) codes seuls ; B) remises automatiques + codes ; C) B + ventes flash.",
        "Catalogue et Communication (création), Direction (validation au-dessus d'un seuil).",
        "Promotion, CodePromo, UtilisationCode.",
        "/api/checkouts accepte `promo_code` (champ optionnel, rétrocompatible).",
        "Additives ; totaux figés à la commande comme aujourd'hui.",
        "Contrôle de cohérence du total (contrainte existante), fraude par codes, marges.",
        "Total recalculé serveur ; code invalide = message ; un code limité à N usages ; audit des remises.",
        "—",
        "Règles de cumul et de plafond ? Seuil de validation Direction ?",
    ),
    (
        "D07",
        "Fidélité et VIP",
        "Points acquis sur commande payée (ratio à définir), crédités à la livraison, expiration à 12 mois (à valider), retirés en cas de remboursement ; niveaux VIP par seuil annuel ; récompenses = remises ou produits.",
        "A) points seuls ; B) points + niveaux.",
        "Direction (règles) ; Catalogue (récompenses).",
        "CompteFidelite, MouvementPoints (append-only), Niveau, Recompense.",
        "/api/loyalty.",
        "Additives ; dépend de D01.",
        "Passif comptable (provision), fraude, réversibilité des points.",
        "Solde = somme des mouvements ; expiration testée ; remboursement retire les points.",
        "—",
        "Ratio, expiration, niveaux, valeur d'un point ?",
    ),
    (
        "D08",
        "Parrainage",
        "Code de parrainage par client ; récompense au parrain et au filleul après première commande payée et livrée, plafonnée ; anti-auto-parrainage.",
        "A) points ; B) remise.",
        "Client ; Direction (suivi).",
        "Parrainage, Conversion.",
        "/api/referrals.",
        "Additives ; dépend de D01 et D07.",
        "Fraude, comptes multiples.",
        "Récompense versée une seule fois ; détection d'auto-parrainage.",
        "—",
        "Montant des récompenses ? Plafond ?",
    ),
    (
        "D09",
        "Cartes cadeaux",
        "Carte à montant fixe en FCFA, code unique non devinable, validité 12 mois (à valider), solde décrémenté dans la même transaction que la commande ; achat par Mobile Money ; non remboursable après usage partiel.",
        "A) cartes virtuelles ; B) + cartes physiques.",
        "Direction (création manuelle), client (achat).",
        "CarteCadeau, UtilisationCarte.",
        "/api/gift-cards.",
        "Additives.",
        "Fraude, blanchiment, solde incohérent (concurrence).",
        "Solde jamais négatif (contrainte + verrou) ; audit ; expiration.",
        "—",
        "Montants, validité, remboursement ?",
    ),
    (
        "D10",
        "Messagerie, tickets, notifications, satisfaction",
        "Messagerie rattachée à une commande (SAV existant étendu en fil de messages) ; notifications e-mail (outbox existante) ; push seulement après D18 ; satisfaction = enquête après clôture SAV.",
        "A) e-mail seul ; B) + push.",
        "Logistique/Direction (réponses) ; client (lecture, réponse).",
        "MessageSAV, PreferenceNotification, EnqueteSatisfaction.",
        "/api/messages.",
        "Additives.",
        "Données personnelles dans les messages, délais de réponse.",
        "Fil horodaté ; pièces jointes limitées ; notifications désactivables.",
        "Fournisseur e-mail transactionnel (production).",
        "Délais de réponse cibles ? Pièces jointes ?",
    ),
    (
        "D11",
        "Contenus : conseils, tutoriels, vidéos, FAQ, à propos",
        "Articles rédigés dans WORKSHOP (brouillon → publié), images avec droits et alternatives (médiathèque existante) ; vidéos : lien hébergé externe uniquement ; FAQ structurée ; calendrier éditorial.",
        "A) articles + FAQ ; B) + vidéos.",
        "Catalogue et Communication.",
        "Article, Tutoriel, QuestionFAQ.",
        "/api/content.",
        "Additives.",
        "Droits des contenus, vidéos externes (CSP).",
        "Aucun contenu publié sans droits ; HTML nettoyé.",
        "Hébergement vidéo.",
        "Qui rédige ? Hébergement vidéo ?",
    ),
    (
        "D12",
        "Analytics, graphiques, rapports, exports planifiés",
        "Indicateurs calculés sur commandes payées uniquement (jamais de chiffre inventé), fuseau Africa/Douala ; graphiques accessibles (tableau alternatif) ; rapports CSV/PDF à la demande ; planification par e-mail interne.",
        "A) indicateurs essentiels ; B) + analyse clients/fidélité (dépend de D01, D07).",
        "Direction ; Catalogue (ventes produits).",
        "Agrégats (vues), RapportPlanifie, ExportHistorique.",
        "WORKSHOP uniquement.",
        "Additives.",
        "Chiffres trompeurs si définitions floues.",
        "Chaque indicateur documenté et réconcilié avec le rapprochement.",
        "—",
        "Définitions des indicateurs prioritaires ?",
    ),
    (
        "D13",
        "Administration et paramètres",
        "Informations de l'entreprise, branding (logos), e-mails, intégrations : lecture du mode et du statut, **jamais de secret** affiché ; saisie par la Direction avec audit.",
        "A) lecture seule ; B) édition des textes et logos.",
        "Direction.",
        "ParametreEntreprise.",
        "—",
        "Additives.",
        "Exposition de secrets, mauvaise configuration.",
        "Aucune clé en base ni à l'écran ; audit des changements.",
        "SMTP de production.",
        "Quels paramètres modifiables en ligne ?",
    ),
    (
        "D14",
        "Supervision : état des services, tâches, messages sortants, sauvegardes, incidents",
        "Écrans Direction en lecture : sondes (readyz), file outbox, âge de la dernière sauvegarde (manifeste), journal d'incidents saisi à la main.",
        "A) lecture seule ; B) + saisie d'incidents.",
        "Direction.",
        "Incident ; lecture OutboxMessage.",
        "—",
        "Additive (Incident).",
        "Exposition d'informations d'infrastructure.",
        "Aucune donnée secrète ; accès Direction seulement.",
        "Accès aux manifestes de sauvegarde sur la VM.",
        "Que montrer de l'infrastructure dans l'application ?",
    ),
    (
        "D15",
        "Logistique : modes de livraison, checklist, inventaire, réapprovisionnement, import catalogue",
        "Checklist de préparation configurable par la Direction ; inventaire physique par comptage avec écart motivé (mouvements « correction » existants) ; réapprovisionnement = suggestion sur seuil d'alerte (sans commande fournisseur automatique) ; retrait en boutique si la Direction ouvre ce mode.",
        "A) lecture/suggestion ; B) + bons de commande.",
        "Logistique ; Direction.",
        "ChecklistModele, SessionInventaire.",
        "—",
        "Additives.",
        "Écarts de stock, erreurs de comptage.",
        "Inventaire tracé mouvement par mouvement ; aucun écrasement du stock.",
        "—",
        "Modes de livraison supplémentaires ? Règles de comptage ?",
    ),
    (
        "D16",
        "Catalogue : marques, meilleures ventes, filtres avancés",
        "Champ marque et famille olfactive saisis dans WORKSHOP ; filtres prix/marque/famille ; « meilleures ventes » = quantités payées sur N jours (N à valider) ; jamais de promesse d'authenticité non établie.",
        "A) marque seule ; B) marque + familles.",
        "Catalogue et Communication.",
        "Marque ; Produit.marque, Produit.famille_olfactive.",
        "/api/catalog enrichi (champs optionnels).",
        "Additives + reprise de saisie du catalogue existant.",
        "Saisie à compléter pour 53 fiches ; mentions de marques tierces (avis juridique en attente).",
        "Filtres cohérents avec données ; API rétrocompatible.",
        "—",
        "Liste des marques et familles ? Période des meilleures ventes ?",
    ),
    (
        "D17",
        "Annulation, retours, échanges, remboursements, facture",
        "Annulation par le client tant que la commande n'est pas préparée (libère le stock, remboursement par la procédure existante) ; retour guidé (motif, photos) ; échange = retour + nouvelle commande ; facture/justificatif : mentions fiscales à valider.",
        "A) annulation + retours guidés ; B) + échanges ; C) + facture PDF.",
        "Client (demande) ; Logistique (inspection) ; Direction (remboursement).",
        "Extension DemandeSAV (étapes), Facture.",
        "/api/orders/<id>/cancel.",
        "Additives.",
        "Remboursement : API non validée contractuellement → procédure manuelle tracée.",
        "Aucun remboursement automatique tant que non validé ; stock libéré/inspecté selon règles existantes.",
        "Contrat Notch Pay (remboursement API).",
        "Délai d'annulation ? Mentions de facture ? Politique d'échange ?",
    ),
    (
        "D18",
        "Application mobile : push, mises à jour, liens profonds, paramètres, hors connexion",
        "Hors connexion : détection réseau native, panier conservé, bannière et reprise sans perte ; mises à jour : version minimale exposée par l'API (obligatoire/disponible) ; liens profonds sur les URL publiques ; push : après consentement, via un service à choisir.",
        "A) tout sauf push ; B) + push.",
        "Public.",
        "ConfigurationApplication (version minimale).",
        "/api/app-config.",
        "Additive.",
        "Push : consentement, fournisseur.",
        "Aucun message de succès sans confirmation serveur ; panier jamais perdu.",
        "Service de push (FCM) ; domaines de liens vérifiés.",
        "Push oui/non ? Fournisseur ?",
    ),
    (
        "D19",
        "Textes légaux et cookies",
        "Pages dédiées CGV, CGU, confidentialité, livraison, retours, cookies alimentées par `Politique` versionnée ; tout texte non validé reste affiché « provisoire » ; bandeau cookies seulement si des cookies non essentiels apparaissent.",
        "A) pages dédiées ; B) + consentement.",
        "Direction (validation juridique).",
        "TypePolitique.CGU, TypePolitique.COOKIES.",
        "—",
        "Choix d'une énumération (sans changement de table).",
        "Textes non valides juridiquement.",
        "Chaque texte versionné et daté ; mention « provisoire » tant que non validé.",
        "Avis juridique.",
        "Textes validés ? Cookies non essentiels prévus ?",
    ),
]
SORT = []
SORT.append("# Phase 1 — Fiche de décision groupée\n")
SORT.append(
    "Statut : **en attente de votre validation groupée**. Aucune règle commerciale n'est inventée : chaque domaine liste les règles *proposées*, les options et les questions réellement bloquantes. Rien de ce qui est listé ici n'est implémenté tant que le domaine n'est pas validé ; les travaux indépendants continuent (voir `ETAT.md`).\n"
)
SORT.append(
    "Invariants communs à tous les domaines : prix, frais, remises, soldes et statuts décidés côté serveur ; Notch Pay hébergé (jamais de PIN ni d'identifiant de portefeuille) ; succès affiché seulement après vérification serveur ; permissions serveur, MFA et audit ; migrations réversibles, additives, testées sur données fictives ; API existantes rétrocompatibles ; aucun service externe activé sans accord distinct.\n"
)
SORT.append("## Synthèse\n")
SORT.append("| Domaine | Éléments concernés | Nb |\n|---|---|---:|")
for code, titre, *_ in DOM:
    s, n = ids(code)
    SORT.append(f"| **{code}** {titre} | {s} | {n} |")
SORT.append(
    "\n**Décision demandée pour chaque domaine** : `VALIDER` (avec options retenues et réponses aux questions), `MODIFIER`, `REPORTER` ou `EXCLURE`. Une exclusion n'est jamais comptée comme livrée.\n"
)
SORT.append(
    "**Ordre de dépendance proposé** : D01 → (D02, D03, D04, D07, D08, D09, D10, D12) ; D16 et D15 sont indépendants de D01 ; D05 dépend de D01 pour l'espace client et de D17 pour les retours ; D06 précède D07 ; D18 dépend de D10 pour le push.\n"
)
for code, titre, regles, options, perms, donnees, api, mig, risques, crit, ext, qbloq in DOM:
    s, n = ids(code)
    SORT.append(f"## {code} — {titre}\n")
    SORT.append(f"**Éléments ({n})** : {s}\n")
    for lib, val in (
        ("Règles proposées", regles),
        ("Options", options),
        ("Permissions", perms),
        ("Données", donnees),
        ("API", api),
        ("Migrations", mig),
        ("Risques", risques),
        ("Critères d'acceptation", crit),
        ("Dépendances externes", ext),
        ("Questions réellement bloquantes", qbloq),
    ):
        SORT.append(f"- **{lib}** : {val}")
    SORT.append("")
(RACINE / "docs/v7/01-FICHE-DECISIONS.md").write_text("\n".join(SORT), encoding="utf-8")
print("ok", sum(ids(c)[1] for c, *_ in DOM), "éléments rattachés à un domaine")
