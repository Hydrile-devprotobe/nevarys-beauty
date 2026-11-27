# Phase 1 — Fiche de décision groupée

Statut : **en attente de votre validation groupée**. Aucune règle commerciale n'est inventée : chaque domaine liste les règles *proposées*, les options et les questions réellement bloquantes. Rien de ce qui est listé ici n'est implémenté tant que le domaine n'est pas validé ; les travaux indépendants continuent (voir `ETAT.md`).

Invariants communs à tous les domaines : prix, frais, remises, soldes et statuts décidés côté serveur ; Notch Pay hébergé (jamais de PIN ni d'identifiant de portefeuille) ; succès affiché seulement après vérification serveur ; permissions serveur, MFA et audit ; migrations réversibles, additives, testées sur données fictives ; API existantes rétrocompatibles ; aucun service externe activé sans accord distinct.

## Synthèse

| Domaine | Éléments concernés | Nb |
|---|---|---:|
| **D01** Comptes clients, OTP, récupération, suppression, consentement | B007, B008, B009, B010, B011, B012, B013, B052, B066, B070, B078, B079, B080, B081, B082, B083, B084, B085, B086, B087 | 20 |
| **D02** CRM, segmentation, notes internes, historique d'interactions | W061, W062, W063, W064, W065, W066, W067, W068 | 8 |
| **D03** Avis et modération | B027, B028 | 2 |
| **D04** Favoris, recommandations, assistant IA | B029, B030, B031, B032 | 4 |
| **D05** Coffrets, Box, abonnements | B033, B034, B035, B036, B037, B038, B039, B040, B041, B042, B043, B044, B045, W092, W093, W094, W095, W096, W097, W098, W099, W100, W101, W102, W103 | 25 |
| **D06** Promotions, codes promo, ventes flash, bannières | B048, B094, B095, W074, W075, W076, W077, W078 | 8 |
| **D07** Fidélité et VIP | B088, B089, B090, B091, B092, B093, W069, W081, W082, W083, W084, W085, W086 | 13 |
| **D08** Parrainage | B096, B097, W087, W088 | 4 |
| **D09** Cartes cadeaux | B098, B099, B100, W089, W090, W091 | 6 |
| **D10** Messagerie, tickets, notifications, satisfaction | B101, B102, B103, B104, B107, W079, W120, W121, W122, W123, W129, W166 | 12 |
| **D11** Contenus : conseils, tutoriels, vidéos, FAQ, à propos | B106, B108, B109, B110, B111, W128, W130, W131, W132, W133, W134, W135, W136 | 13 |
| **D12** Analytics, graphiques, rapports, exports planifiés | W080, W137, W138, W139, W140, W141, W142, W143, W144, W145, W146, W147, W148, W149, W150, T023 | 16 |
| **D13** Administration et paramètres | W105, W161, W162, W167, W168, W172 | 6 |
| **D14** Supervision : état des services, tâches, messages sortants, sauvegardes, incidents | W173, W174, W175, W176, W177 | 5 |
| **D15** Logistique : modes de livraison, checklist, inventaire, réapprovisionnement, import catalogue | B053, W025, W044, W046, W051 | 5 |
| **D16** Catalogue : marques, meilleures ventes, filtres avancés | B019, B022, W020 | 3 |
| **D17** Annulation, retours, échanges, remboursements, facture | B071, B072, B073, B074, B075, B076, W055, W124, W126, W127 | 10 |
| **D18** Application mobile : push, mises à jour, liens profonds, paramètres, hors connexion | B002, B003, B004, M001, M002, M003, M004, M010 | 8 |
| **D19** Textes légaux et cookies | B112, B113, B114, B115, B116, B117 | 6 |

**Décision demandée pour chaque domaine** : `VALIDER` (avec options retenues et réponses aux questions), `MODIFIER`, `REPORTER` ou `EXCLURE`. Une exclusion n'est jamais comptée comme livrée.

**Ordre de dépendance proposé** : D01 → (D02, D03, D04, D07, D08, D09, D10, D12) ; D16 et D15 sont indépendants de D01 ; D05 dépend de D01 pour l'espace client et de D17 pour les retours ; D06 précède D07 ; D18 dépend de D10 pour le push.

## D01 — Comptes clients, OTP, récupération, suppression, consentement

**Éléments (20)** : B007, B008, B009, B010, B011, B012, B013, B052, B066, B070, B078, B079, B080, B081, B082, B083, B084, B085, B086, B087

- **Règles proposées** : Compte facultatif : l'achat invité reste possible et inchangé. Inscription e-mail + mot de passe ; téléphone Cameroun facultatif. Vérification par code à 6 chiffres à usage unique (validité 10 min, 5 essais). Récupération par lien/code. Suppression = anonymisation (commandes conservées sans données personnelles, obligations comptables). Consentements horodatés et révocables.
- **Options** : A) e-mail seul ; B) e-mail + SMS OTP ; C) téléphone seul (usage local). Rattachement des commandes invité par e-mail vérifié.
- **Permissions** : Modèle `Client` distinct de `accounts.User` (pas de rôle WORKSHOP, jamais d'accès staff) ; sessions séparées, cookies propres à l'hôte BEAUTY ; limitation des essais (axes).
- **Données** : Client, AdresseClient, ConsentementClient, CodeVerification (hachés), lien Commande→Client nullable.
- **API** : Web d'abord (Django) ; API mobile : /api/account/* avec jeton court + rafraîchissement ; compatibilité /api/catalog et /api/checkouts inchangée.
- **Migrations** : Additives et réversibles (tables nouvelles, FK nullable) ; testées aller/retour sur données fictives.
- **Risques** : Prise de contrôle de compte (OTP), énumération d'e-mails, RGPD/loi camerounaise sur les données personnelles, coût SMS.
- **Critères d'acceptation** : Parcours invité identique ; inscription → vérification → connexion ; commandes rattachées ; suppression anonymise ; audit ; aucune donnée personnelle dans journaux/URL.
- **Dépendances externes** : Fournisseur SMS ou e-mail transactionnel (production).
- **Questions réellement bloquantes** : Canal OTP (SMS/e-mail) ? Durée de conservation des données ? Authentification par mot de passe ou OTP seul ?

## D02 — CRM, segmentation, notes internes, historique d'interactions

**Éléments (8)** : W061, W062, W063, W064, W065, W066, W067, W068

- **Règles proposées** : Fiche client WORKSHOP en lecture (commandes, SAV, consentements) ; notes internes et étiquettes saisies par la Direction ; segmentation par règles lisibles (montant, récence, zone) sans profilage automatique.
- **Options** : A) sans compte client (clients déduits des commandes invité, par e-mail) ; B) après D01.
- **Permissions** : Nouveau droit `voir_clients` (Direction, Catalogue : agrégats seulement) ; `voir_coordonnees_clients` conservé pour Logistique.
- **Données** : NoteClient, Etiquette, Segment ; vues SQL/agrégats.
- **API** : WORKSHOP uniquement.
- **Migrations** : Additives.
- **Risques** : Données personnelles exposées à plus de rôles ; profilage.
- **Critères d'acceptation** : Accès par rôle testé ; journalisation de chaque consultation de fiche ; export interdit sans droit.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Périmètre des données visibles par rôle ? Segments initiaux ?

## D03 — Avis et modération

**Éléments (2)** : B027, B028

- **Règles proposées** : Avis déposés uniquement après commande livrée (vérifiés), note 1 à 5, texte court ; modération a priori par Catalogue et Communication ; réponse de la marque ; signalement.
- **Options** : A) après D01 seulement ; B) via lien de suivi invité (jeton) avec preuve d'achat.
- **Permissions** : Dépôt : client ; modération : Catalogue et Communication.
- **Données** : Avis, ReponseAvis, SignalementAvis.
- **API** : GET/POST /api/products/<id>/reviews.
- **Migrations** : Additives.
- **Risques** : Faux avis, contenus illicites, notes affichées sans volume suffisant.
- **Critères d'acceptation** : Aucun avis publié sans modération ; moyenne calculée seulement sur avis publiés ; lien commande vérifié.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Modération a priori ou a posteriori ? Seuil d'affichage de la moyenne ?

## D04 — Favoris, recommandations, assistant IA

**Éléments (4)** : B029, B030, B031, B032

- **Règles proposées** : Favoris liés au compte (D01), synchronisés mobile/web. Recommandations : règles déterministes (même catégorie, achetés ensemble) sans IA. Assistant IA : hors périmètre tant qu'aucun fournisseur ni cadre de données n'est validé.
- **Options** : A) favoris locaux (appareil) sans compte ; B) favoris de compte.
- **Permissions** : Client.
- **Données** : Favori(client, produit).
- **API** : /api/favorites.
- **Migrations** : Additives.
- **Risques** : IA : transmission de données à un tiers, réponses inexactes sur des produits cosmétiques.
- **Critères d'acceptation** : Favoris persistants ; recommandations explicables ; aucune IA activée sans validation.
- **Dépendances externes** : Fournisseur d'IA (si retenu).
- **Questions réellement bloquantes** : Assistant IA : oui/non, fournisseur, garde-fous ?

## D05 — Coffrets, Box, abonnements

**Éléments (25)** : B033, B034, B035, B036, B037, B038, B039, B040, B041, B042, B043, B044, B045, W092, W093, W094, W095, W096, W097, W098, W099, W100, W101, W102, W103

- **Règles proposées** : Coffret = produit composé de variantes réelles, prix propre (aucun prix inventé), stock = minimum des composants. Box = formule (périodicité, contenu, prix) saisie dans WORKSHOP. **Renouvellement manuel** : à chaque échéance un paiement Mobile Money est demandé ; aucune hypothèse de prélèvement automatique. Suspension/résiliation par le client avant l'échéance.
- **Options** : A) coffrets seuls (sans abonnement) ; B) coffrets + Box à renouvellement manuel ; C) B + rappels automatiques.
- **Permissions** : Direction (formules, prix) ; Catalogue (contenus) ; Logistique (préparation).
- **Données** : Coffret, CoffretLigne, FormuleBox, Abonnement, EcheanceAbonnement.
- **API** : /api/boxes, /api/subscriptions.
- **Migrations** : Additives ; réservations de stock réutilisent le mécanisme existant.
- **Risques** : Impayés, stock engagé sans paiement, obligations d'information du consommateur.
- **Critères d'acceptation** : Échéance → paiement hébergé → préparation ; stock réservé seulement après paiement ; suspension/résiliation tracées.
- **Dépendances externes** : Capacité de prélèvement récurrent Notch Pay (non confirmée).
- **Questions réellement bloquantes** : Formules et prix ? Délai de réservation d'une Box payée ? Conditions de résiliation ?

## D06 — Promotions, codes promo, ventes flash, bannières

**Éléments (8)** : B048, B094, B095, W074, W075, W076, W077, W078

- **Règles proposées** : Remise = pourcentage ou montant, période, plafond, cumul interdit par défaut, éligibilité par produit/collection ; calcul exclusivement serveur, prix barré = prix de référence saisi ; vente flash = promotion à fin réelle (compte à rebours serveur, jamais fictif).
- **Options** : A) codes seuls ; B) remises automatiques + codes ; C) B + ventes flash.
- **Permissions** : Catalogue et Communication (création), Direction (validation au-dessus d'un seuil).
- **Données** : Promotion, CodePromo, UtilisationCode.
- **API** : /api/checkouts accepte `promo_code` (champ optionnel, rétrocompatible).
- **Migrations** : Additives ; totaux figés à la commande comme aujourd'hui.
- **Risques** : Contrôle de cohérence du total (contrainte existante), fraude par codes, marges.
- **Critères d'acceptation** : Total recalculé serveur ; code invalide = message ; un code limité à N usages ; audit des remises.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Règles de cumul et de plafond ? Seuil de validation Direction ?

## D07 — Fidélité et VIP

**Éléments (13)** : B088, B089, B090, B091, B092, B093, W069, W081, W082, W083, W084, W085, W086

- **Règles proposées** : Points acquis sur commande payée (ratio à définir), crédités à la livraison, expiration à 12 mois (à valider), retirés en cas de remboursement ; niveaux VIP par seuil annuel ; récompenses = remises ou produits.
- **Options** : A) points seuls ; B) points + niveaux.
- **Permissions** : Direction (règles) ; Catalogue (récompenses).
- **Données** : CompteFidelite, MouvementPoints (append-only), Niveau, Recompense.
- **API** : /api/loyalty.
- **Migrations** : Additives ; dépend de D01.
- **Risques** : Passif comptable (provision), fraude, réversibilité des points.
- **Critères d'acceptation** : Solde = somme des mouvements ; expiration testée ; remboursement retire les points.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Ratio, expiration, niveaux, valeur d'un point ?

## D08 — Parrainage

**Éléments (4)** : B096, B097, W087, W088

- **Règles proposées** : Code de parrainage par client ; récompense au parrain et au filleul après première commande payée et livrée, plafonnée ; anti-auto-parrainage.
- **Options** : A) points ; B) remise.
- **Permissions** : Client ; Direction (suivi).
- **Données** : Parrainage, Conversion.
- **API** : /api/referrals.
- **Migrations** : Additives ; dépend de D01 et D07.
- **Risques** : Fraude, comptes multiples.
- **Critères d'acceptation** : Récompense versée une seule fois ; détection d'auto-parrainage.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Montant des récompenses ? Plafond ?

## D09 — Cartes cadeaux

**Éléments (6)** : B098, B099, B100, W089, W090, W091

- **Règles proposées** : Carte à montant fixe en FCFA, code unique non devinable, validité 12 mois (à valider), solde décrémenté dans la même transaction que la commande ; achat par Mobile Money ; non remboursable après usage partiel.
- **Options** : A) cartes virtuelles ; B) + cartes physiques.
- **Permissions** : Direction (création manuelle), client (achat).
- **Données** : CarteCadeau, UtilisationCarte.
- **API** : /api/gift-cards.
- **Migrations** : Additives.
- **Risques** : Fraude, blanchiment, solde incohérent (concurrence).
- **Critères d'acceptation** : Solde jamais négatif (contrainte + verrou) ; audit ; expiration.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Montants, validité, remboursement ?

## D10 — Messagerie, tickets, notifications, satisfaction

**Éléments (12)** : B101, B102, B103, B104, B107, W079, W120, W121, W122, W123, W129, W166

- **Règles proposées** : Messagerie rattachée à une commande (SAV existant étendu en fil de messages) ; notifications e-mail (outbox existante) ; push seulement après D18 ; satisfaction = enquête après clôture SAV.
- **Options** : A) e-mail seul ; B) + push.
- **Permissions** : Logistique/Direction (réponses) ; client (lecture, réponse).
- **Données** : MessageSAV, PreferenceNotification, EnqueteSatisfaction.
- **API** : /api/messages.
- **Migrations** : Additives.
- **Risques** : Données personnelles dans les messages, délais de réponse.
- **Critères d'acceptation** : Fil horodaté ; pièces jointes limitées ; notifications désactivables.
- **Dépendances externes** : Fournisseur e-mail transactionnel (production).
- **Questions réellement bloquantes** : Délais de réponse cibles ? Pièces jointes ?

## D11 — Contenus : conseils, tutoriels, vidéos, FAQ, à propos

**Éléments (13)** : B106, B108, B109, B110, B111, W128, W130, W131, W132, W133, W134, W135, W136

- **Règles proposées** : Articles rédigés dans WORKSHOP (brouillon → publié), images avec droits et alternatives (médiathèque existante) ; vidéos : lien hébergé externe uniquement ; FAQ structurée ; calendrier éditorial.
- **Options** : A) articles + FAQ ; B) + vidéos.
- **Permissions** : Catalogue et Communication.
- **Données** : Article, Tutoriel, QuestionFAQ.
- **API** : /api/content.
- **Migrations** : Additives.
- **Risques** : Droits des contenus, vidéos externes (CSP).
- **Critères d'acceptation** : Aucun contenu publié sans droits ; HTML nettoyé.
- **Dépendances externes** : Hébergement vidéo.
- **Questions réellement bloquantes** : Qui rédige ? Hébergement vidéo ?

## D12 — Analytics, graphiques, rapports, exports planifiés

**Éléments (16)** : W080, W137, W138, W139, W140, W141, W142, W143, W144, W145, W146, W147, W148, W149, W150, T023

- **Règles proposées** : Indicateurs calculés sur commandes payées uniquement (jamais de chiffre inventé), fuseau Africa/Douala ; graphiques accessibles (tableau alternatif) ; rapports CSV/PDF à la demande ; planification par e-mail interne.
- **Options** : A) indicateurs essentiels ; B) + analyse clients/fidélité (dépend de D01, D07).
- **Permissions** : Direction ; Catalogue (ventes produits).
- **Données** : Agrégats (vues), RapportPlanifie, ExportHistorique.
- **API** : WORKSHOP uniquement.
- **Migrations** : Additives.
- **Risques** : Chiffres trompeurs si définitions floues.
- **Critères d'acceptation** : Chaque indicateur documenté et réconcilié avec le rapprochement.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Définitions des indicateurs prioritaires ?

## D13 — Administration et paramètres

**Éléments (6)** : W105, W161, W162, W167, W168, W172

- **Règles proposées** : Informations de l'entreprise, branding (logos), e-mails, intégrations : lecture du mode et du statut, **jamais de secret** affiché ; saisie par la Direction avec audit.
- **Options** : A) lecture seule ; B) édition des textes et logos.
- **Permissions** : Direction.
- **Données** : ParametreEntreprise.
- **API** : —
- **Migrations** : Additives.
- **Risques** : Exposition de secrets, mauvaise configuration.
- **Critères d'acceptation** : Aucune clé en base ni à l'écran ; audit des changements.
- **Dépendances externes** : SMTP de production.
- **Questions réellement bloquantes** : Quels paramètres modifiables en ligne ?

## D14 — Supervision : état des services, tâches, messages sortants, sauvegardes, incidents

**Éléments (5)** : W173, W174, W175, W176, W177

- **Règles proposées** : Écrans Direction en lecture : sondes (readyz), file outbox, âge de la dernière sauvegarde (manifeste), journal d'incidents saisi à la main.
- **Options** : A) lecture seule ; B) + saisie d'incidents.
- **Permissions** : Direction.
- **Données** : Incident ; lecture OutboxMessage.
- **API** : —
- **Migrations** : Additive (Incident).
- **Risques** : Exposition d'informations d'infrastructure.
- **Critères d'acceptation** : Aucune donnée secrète ; accès Direction seulement.
- **Dépendances externes** : Accès aux manifestes de sauvegarde sur la VM.
- **Questions réellement bloquantes** : Que montrer de l'infrastructure dans l'application ?

## D15 — Logistique : modes de livraison, checklist, inventaire, réapprovisionnement, import catalogue

**Éléments (5)** : B053, W025, W044, W046, W051

- **Règles proposées** : Checklist de préparation configurable par la Direction ; inventaire physique par comptage avec écart motivé (mouvements « correction » existants) ; réapprovisionnement = suggestion sur seuil d'alerte (sans commande fournisseur automatique) ; retrait en boutique si la Direction ouvre ce mode.
- **Options** : A) lecture/suggestion ; B) + bons de commande.
- **Permissions** : Logistique ; Direction.
- **Données** : ChecklistModele, SessionInventaire.
- **API** : —
- **Migrations** : Additives.
- **Risques** : Écarts de stock, erreurs de comptage.
- **Critères d'acceptation** : Inventaire tracé mouvement par mouvement ; aucun écrasement du stock.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Modes de livraison supplémentaires ? Règles de comptage ?

## D16 — Catalogue : marques, meilleures ventes, filtres avancés

**Éléments (3)** : B019, B022, W020

- **Règles proposées** : Champ marque et famille olfactive saisis dans WORKSHOP ; filtres prix/marque/famille ; « meilleures ventes » = quantités payées sur N jours (N à valider) ; jamais de promesse d'authenticité non établie.
- **Options** : A) marque seule ; B) marque + familles.
- **Permissions** : Catalogue et Communication.
- **Données** : Marque ; Produit.marque, Produit.famille_olfactive.
- **API** : /api/catalog enrichi (champs optionnels).
- **Migrations** : Additives + reprise de saisie du catalogue existant.
- **Risques** : Saisie à compléter pour 53 fiches ; mentions de marques tierces (avis juridique en attente).
- **Critères d'acceptation** : Filtres cohérents avec données ; API rétrocompatible.
- **Dépendances externes** : —
- **Questions réellement bloquantes** : Liste des marques et familles ? Période des meilleures ventes ?

## D17 — Annulation, retours, échanges, remboursements, facture

**Éléments (10)** : B071, B072, B073, B074, B075, B076, W055, W124, W126, W127

- **Règles proposées** : Annulation par le client tant que la commande n'est pas préparée (libère le stock, remboursement par la procédure existante) ; retour guidé (motif, photos) ; échange = retour + nouvelle commande ; facture/justificatif : mentions fiscales à valider.
- **Options** : A) annulation + retours guidés ; B) + échanges ; C) + facture PDF.
- **Permissions** : Client (demande) ; Logistique (inspection) ; Direction (remboursement).
- **Données** : Extension DemandeSAV (étapes), Facture.
- **API** : /api/orders/<id>/cancel.
- **Migrations** : Additives.
- **Risques** : Remboursement : API non validée contractuellement → procédure manuelle tracée.
- **Critères d'acceptation** : Aucun remboursement automatique tant que non validé ; stock libéré/inspecté selon règles existantes.
- **Dépendances externes** : Contrat Notch Pay (remboursement API).
- **Questions réellement bloquantes** : Délai d'annulation ? Mentions de facture ? Politique d'échange ?

## D18 — Application mobile : push, mises à jour, liens profonds, paramètres, hors connexion

**Éléments (8)** : B002, B003, B004, M001, M002, M003, M004, M010

- **Règles proposées** : Hors connexion : détection réseau native, panier conservé, bannière et reprise sans perte ; mises à jour : version minimale exposée par l'API (obligatoire/disponible) ; liens profonds sur les URL publiques ; push : après consentement, via un service à choisir.
- **Options** : A) tout sauf push ; B) + push.
- **Permissions** : Public.
- **Données** : ConfigurationApplication (version minimale).
- **API** : /api/app-config.
- **Migrations** : Additive.
- **Risques** : Push : consentement, fournisseur.
- **Critères d'acceptation** : Aucun message de succès sans confirmation serveur ; panier jamais perdu.
- **Dépendances externes** : Service de push (FCM) ; domaines de liens vérifiés.
- **Questions réellement bloquantes** : Push oui/non ? Fournisseur ?

## D19 — Textes légaux et cookies

**Éléments (6)** : B112, B113, B114, B115, B116, B117

- **Règles proposées** : Pages dédiées CGV, CGU, confidentialité, livraison, retours, cookies alimentées par `Politique` versionnée ; tout texte non validé reste affiché « provisoire » ; bandeau cookies seulement si des cookies non essentiels apparaissent.
- **Options** : A) pages dédiées ; B) + consentement.
- **Permissions** : Direction (validation juridique).
- **Données** : TypePolitique.CGU, TypePolitique.COOKIES.
- **API** : —
- **Migrations** : Choix d'une énumération (sans changement de table).
- **Risques** : Textes non valides juridiquement.
- **Critères d'acceptation** : Chaque texte versionné et daté ; mention « provisoire » tant que non validé.
- **Dépendances externes** : Avis juridique.
- **Questions réellement bloquantes** : Textes validés ? Cookies non essentiels prévus ?
