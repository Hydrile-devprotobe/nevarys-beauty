# ÉTAT V7 — reprise entre sessions

## POINT DE REPRISE — V7 FINAL (2026-11-28)

- Autorisation globale « NÉVARYS V7 FINAL » reçue : push sur la branche, CI, déploiement de **recette** (VM), APK de recette.
  Toujours interdits : fusion dans main, production commerciale, Google Play / App Store, paiement réel, migration destructive.
- Registre : **315/344 complet testé** (BEAUTY 109/122, WORKSHOP 178/180, MOBILE 0/12, TRANSVERSAL 28/30).
  Restant nominatif : `python3 scripts/v7/registre.py bilan` puis section 5 de `RAPPORT_FINAL_V7_NEVARYS.txt`.
- Restants = dépendances externes (SMTP : B008–B012, B086, W099, W167 ; IA : B030 ; push : M001, M002 ; point de retrait réel : B053 ;
  facture fiscale : B071), appareils réels (B001–B004, M003–M012, T003) et T025 (formulaire multi-étapes, conversion volontairement non faite).
- Recette : déploiement `deploiement-vm.yml` (donnees_demo=true) ; APK `android.yml` (publier_site=true). Comptes de test :
  `sudo cat /var/lib/nevarys/acces/comptes-recette.txt` sur la VM (jamais dans Git ni dans les journaux).
- Rapport final : `docs/v7/RAPPORT_FINAL_V7_NEVARYS.txt` ; performance : `docs/v7/17-PERFORMANCE-V7.md`.
- Vérifié le 2026-11-28 : déploiement run 46168979221 (succès, 46fd8fd), APK build 6 run 46170124611
  (SHA-256 04c3a55f62e91a281289032ad8bd0c8a4679314cb138e3527b1732a958a03e1f), CI run 46170171147 (succès).
- Prochaine action si reprise : vérifier les derniers runs (CI, déploiement, Android) puis exécuter `docs/v7/15-RECETTE-MOBILE-APPAREILS.md` sur appareils réels.

Dernière mise à jour : voir `git log -1 -- docs/v7/ETAT.md`. Ce fichier doit permettre de reprendre sans relire la conversation.

## Socle

- Branche `claude/nevarys-cameroun-b2c-fnskkl`. Base vérifiée : `5893d91` (poussée, CI verte, run 46072670846). V5 `62ff668`, V6 `c20d903`.
- Les commits V7 sont **locaux** tant que vous n'avez pas autorisé le push (voir `git status -sb` / `git log origin/…..HEAD`).
- Interdits sans autorisation distincte : push, fusion, déploiement, publication d'APK, paiement réel, activation de service externe.

## Registre permanent

- `docs/v7/inventaire-344.csv` : 344 lignes, un ID chacune. Mise à jour par `python3 scripts/v7/registre.py maj <ID> statut_global="complet testé" preuve="…" tests="…"` (refuse « complet testé » sans preuve ni tests).
- Bilan : `python3 scripts/v7/registre.py bilan` ; prochains éléments indépendants : `python3 scripts/v7/registre.py suivant [L1|L6|…]`.
- Éléments V6 sans ID : `inventaire-hors-referentiel.csv`. Correspondance V6→V7 : `03-CORRESPONDANCE-V6.md`.

## Phases

| Phase | État |
|---|---|
| 0 — registre 344, correspondance V6, bilan initial | **FAITE** (commit « V7 phase 0 et 1 ») |
| 1 — fiche de décision groupée (D01–D19) | **FAITE ET ENRICHIE** (recommandations, dépendances, conséquences) — **AUCUN DOMAINE VALIDÉ** : `01-FICHE-DECISIONS.md` et `.txt` |
| 2 — lots indépendants (L1, L6, L7, L8 hors décisions) | **EN COURS** — voir « Journal des lots » |
| Lots dépendants (L2–L5, parties de L3/L4/L7/L8) | **BLOQUÉS** jusqu'à validation des domaines D01–D19 |
| L9 — recette globale | à faire en dernier (ré-audit des 344 avec preuves) |

## Décisions

**D01–D19 VALIDÉES le 2026-11-27** : voir `07-DECISIONS-VALIDEES.md` (mise en forme) et `decisions-D01-D19-validees.txt` (source verbatim, fait foi). Plan des lots : `08-PLAN-LOTS.md`. Colonnes du registre : `domaine`, `validation`, `dependances` (prérequis), `decision`.

## Blocages

- D01–D19 : validation métier (voir la fiche).
- Externes : fournisseur SMS/e-mail de production (D01, D10, D13), service de push (D18), IA (D04), contrat Notch Pay (prélèvement récurrent D05, remboursement API D17), avis juridique (D19).
- Environnement local : la base PostgreSQL locale s'arrête à chaque redémarrage du conteneur : `pg_ctlcluster 16 main start` (rôle `nevarys`, base `nevarys`, `max_connections=300`).

## Commandes de vérification (résultats de référence : 226 tests Django, 9 tests mobile)

```bash
pg_ctlcluster 16 main start
export DATABASE_URL=postgres://nevarys:nevarys-local@localhost:5432/nevarys DJANGO_SETTINGS_MODULE=nevarys.settings.test
uv run ruff check . && uv run ruff format --check . && uv run python manage.py check --fail-level WARNING && uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test --noinput
```

Audit navigateur : `bash scripts/responsive/serveurs.sh` puis `node scripts/responsive/audit.js var/responsive/fixtures.json var/…json` et `node scripts/responsive/parcours.js`. Exploration par rôle : `scripts/interface-audit/explorer.py`.

## Journal des lots

(à compléter à chaque lot : commit, éléments livrés, preuves, résultats de tests)

### Lot L6 — stock (session 1)
- Livrés (complet testé) : **W040** lots (vue globale), **W041** réservations, **W042** stock bas, **W043** ruptures, **W045** historique global des mouvements ; **W037** renforcé. Routes `/stock/mouvements/`, `/stock/reservations/`, `/stock/lots/` (permission `voir_stock`, lecture seule, pagination).
- Tests : `workshop/tests/test_stock_v7.py` (8). Captures : `docs/v7/captures/W040|W041|W045-*`.
- Garde-fous outils : `initialiser_registre.py` et `ecrire_bilan.py` refusent de réécrire sans `--force` (le registre est vivant, le bilan initial est figé).

### Lot L1 — confirmations (session 1)
- Livrés (complet testé) : **T007** modale, **T011** confirmation d'action, **T012** confirmation de retrait. Composant `data-confirmer` dans `static/js/menu.js` (dialog natif) appliqué à 6 actions sensibles de WORKSHOP.
- Tests : `workshop/tests/test_composants_v7.py` (5) ; navigateur : `node scripts/interface-audit/confirmation.js ../../var/responsive/fixtures.json` (8/8, idempotent).

### Lot L1/L6 — nouveautés, export, bandeau réseau (session 1)
- Livrés (complet testé) : **B018** nouveautés (`?tri=nouveautes`), **W026** export CSV du catalogue (`/catalogue/export/`, formules neutralisées), **B122** bandeau de connexion perdue (web).
- Tests : `storefront/tests/test_v7_beauty.py` (5), `workshop/tests/test_composants_v7.py` (+3). Navigateur : `node scripts/interface-audit/reseau.js` (10/10).
- Limite connue : l'export CSV n'écrit pas d'événement d'audit (cela exigerait une migration de choix) ; à décider avec D12.

## Prochains éléments indépendants (`python3 scripts/v7/registre.py suivant`)

Ordre proposé pour la session suivante (aucune validation requise) :
1. **T024 / B025** visionneuse d'images et zoom de la fiche (dialog + clavier, dérivés existants).
2. **W013** activités récentes du tableau de bord (AuditEvent filtré par rôle), **W012** alertes (paiements à vérifier, SAV ouverts, stock bas).
3. **W117** tableau de bord SAV, **W113** détail d'un versement, **W114** liste des remboursements, **W106 / W107** transactions, **W116** historique financier.
4. **W050 / W053 / W054 / W055 / W056** files de commandes dédiées (en préparation, expédiées, livrées, annulées, bloquées).
5. **T013** squelette (attente réelle uniquement), **T019** infobulle, **T008** panneau latéral, **T010** toast, **T006** recherche globale WORKSHOP.
6. **L8 mobile** : M005–M009, M011, M012, T003, T009 (hors push), détection réseau native (M007).
7. Vérifications (non testé → complet testé) : B120/W179 pages 500 (provoquer une erreur contrôlée), W006 session expirée.

Chaque élément livré : `python3 scripts/v7/registre.py maj <ID> statut_global="complet testé" preuve="…" tests="…"`.

### Phase 1 et lot indépendant (session 2)
- Phase 0 validée par le propriétaire (registre 344, correspondance V6/V7, bilan initial 112, errata, 123/344).
- Fiche D01–D19 enrichie et fournie en TXT. **Aucun domaine n'est validé** : attendre des réponses explicites.
- **B117** : exclusion **non validée** ; audit cookies et traceurs réalisé (`05-AUDIT-COOKIES-TRACEURS.md`, 2 cookies techniques, 0 traceur) ; tests de garde `storefront/tests/test_cookies_traceurs.py` ; recommandation R1 (page d'information) en attente.
- Intégrations externes préparées **sans activation** (`06-INTEGRATIONS-EXTERNES.md`) : aucune clé, aucun compte, aucun code d'intégration réel.
- Livrés (complet testé) : **B025** et **T024** visionneuse d'images (`node scripts/interface-audit/visionneuse.js`, 21/21).
- Reste indépendant : voir `python3 scripts/v7/registre.py suivant`.

### Production V7 lancée (session 3)
- Décisions consignées dans le registre ; B117 redevient « absent » (R1 retenue) ; statut métier « à arbitrer » supprimé.
- Ordre : D01 (L2a) en premier, puis indépendants en parallèle. Prochain lot : **L2a comptes clients** (application Django `customers`).
- Rappel des interdits : push, fusion, déploiement, APK, service externe, paiement réel : autorisation distincte.

### Lot L2a — D01 comptes clients (session 3)
- **Livré** : application `customers` (modèles `Client`, `AdresseClient`, `ConsentementClient` append-only, `CodeVerification` haché HMAC, `LimiteClient` ; migrations additives réversibles `customers.0001`, `orders.0002` (`Commande.client` nullable), `operations.0006` (actions d'audit)), services, `ClientMiddleware` (BEAUTY, session séparée de WORKSHOP), 19 routes `/compte/…`, 19 gabarits + 4 e-mails, intégration commande (préremplissage, rattachement), commande `nevarys_purge_clients` (simulation par défaut ; anonymisation des commandes **seulement** si `NEVARYS_CLIENT_CONSERVATION_COMMANDES_JOURS` > 0, durée à valider juridiquement).
- **Sécurité** : OTP 6 chiffres / 10 min / 5 essais / usage unique / empreinte HMAC / code purgé de la file après envoi ; limitation connexion (e-mail + IP), envoi de code, changement de mot de passe, inscription ; aucune énumération de comptes (inscription, connexion, réinitialisation) ; `cycle_key` à la connexion ; invalidation des autres sessions au changement de mot de passe ; inactivité 60 min (message « session expirée ») ; déconnexion en POST avec page de confirmation ; redirection ouverte refusée ; pages `no-store` + `noindex`.
- **Tests** : `customers/tests/test_comptes.py` (62, dont concurrence OTP à 4 fils et aller-retour de migration) ; Chromium `node scripts/interface-audit/comptes.js` (53/53, captures 320/768/1440 dans `docs/v7/captures/d01-*`) ; parcours existants 43/43 ; suite complète 320 tests, couverture 90 %.
- **Statuts** : 14 éléments « complet testé » (B007 B013 B052 B066 B070 B078–B085 B087) ; 6 « partiel » (**B008 B009 B010 B011 B012 B086**) car la remise réelle du code par e-mail n'est pas prouvée (SMTP transactionnel non activé, D13). Passage en « complet testé » dès qu'un SMTP validé est activé et prouvé.
- **Reste D01 / mobile** : API compte pour l'application (L8), favoris/avis rattachés au compte (D03/D04).
- Retouche d'entête : l'icône de suivi est masquée sous 400 px (le lien reste dans le menu) pour loger l'icône de compte sans débordement à 320 px.

### Lot L2b — D16 marques, familles olfactives, filtres, meilleures ventes (session 3)
- **Livré** : modèles `Marque` et `FamilleOlfactive` (administrables, aucune valeur créée par le système) ; `Produit.marque` et `Produit.famille_olfactive` (la famille olfactive uniquement sur les parfums) ; `Marche.meilleures_ventes_jours` (30 par défaut, modifiable dans l'administration) ; migrations additives `catalog.0003` et `operations.0007`.
- BEAUTY : filtres marque, famille olfactive, prix min/max (bornes inversées corrigées, valeurs absurdes ignorées), tri « Meilleures ventes » avec règle affichée ; fiche produit avec lien vers les filtres. WORKSHOP : `/referentiels/` (rôle Catalogue ; Logistique refusé), champs sur la fiche produit, audit `referentiel_modifie`.
- **Tests** : 22 nouveaux ; Chromium `node scripts/interface-audit/filtres.js` (22/22). Suite complète 342 tests.
- **Statuts** : B019, B022 et W020 passent « complet testé ».
- **Défauts corrigés en route** : formulaire d'édition d'un référentiel vide (trouvé par le parcours Chromium) ; panneau de filtres collant plus haut que l'écran (désormais défilable) ; tests à fils qui ne fermaient pas leurs connexions (démontage de la base de test : `payments`, `inventory`).
- Rappel : les marques et familles de la base d'audit sont fictives (« Marque démo A »…) ; la production doit saisir les vraies valeurs.

### Lot L2c — D03 avis clients (session 3)
- **Livré** : application `reviews` (`Avis` : une ligne de commande = un avis, note 1–5 contrainte en base, statuts en attente / publié / refusé / retiré, réponse officielle) ; migrations additives `reviews.0001`, `operations.0008`.
- Règles : preuve d'achat = commande **payée et livrée** (invité par lien de suivi, ou compte rattaché) ; nom affiché « Prénom N. » (jamais nom complet, e-mail ni téléphone) ; contenu échappé ; moyenne affichée seulement à partir de `NEVARYS_AVIS_MINIMUM_MOYENNE` (3) avis **publiés** ; refus et retrait exigent un motif, visible du client sur son suivi ; réponse possible seulement sur un avis publié.
- BEAUTY : `/suivi/<jeton>/avis/<ligne>/`, état de l'avis sur le suivi, section « Avis des clients » sur la fiche produit. WORKSHOP : `/avis/` (file filtrée, détail, publier / refuser / retirer / répondre, confirmations), audit `avis_modere` et `avis_repondu`.
- **Tests** : 27 + Chromium `node scripts/interface-audit/avis.js` (22/22). Suite complète 369 tests, couverture 90 %.
- **Statuts** : B027 et B028 passent « complet testé ». Pas de données structurées `aggregateRating` (à décider avec le juridique).

### Push autorisé et CI (session 3)
- Le propriétaire a validé le bilan intermédiaire (D01, D03, D16 ; 144/344) et autorisé **uniquement** le push des six commits en attente : fait, branche distante = `ca107fb`, **CI verte** (run 28). Aucun nouveau push sans autorisation.
- Ordre de production fixé par le propriétaire : D04, D02, D13 (SMTP), D17, D05, D06, D07, D08, D09, puis autres domaines et indépendants. Adaptation de l'ordre seulement sur dépendance technique réelle, justifiée ici.

### Lot L2d — D04 favoris, recommandations, préparation IA (session 3)
- **Livré** : `Favori` (unique par client et produit), `JetonApi` (empreinte SHA-256, expiration 30 j, révocable, invalidé au changement de mot de passe ou à la suppression du compte) ; migration additive `customers.0002`.
- Web : cœur sur cartes et fiche (`aria-pressed`, clavier), `/compte/favoris/` (état vide, favoris retirés de la vente signalés), visiteur invité à se connecter. API : `POST|DELETE /api/account/token`, `GET /api/favorites`, `PUT|DELETE /api/favorites/{slug}` (idempotents, mêmes limitations d'essais que le web).
- Recommandations : `catalog/recommandations.py`, règle publique et déterministe (co-achats payés +4 par commande plafonné à 5, famille olfactive +3, marque +2, catégorie +1 ; stock et vente exigés), raisons affichées.
- Assistant IA : architecture et page **inactives** (voir `06-INTEGRATIONS-EXTERNES.md`). B030 reste « bloqué ».
- **Défauts trouvés par les tests et corrigés** : favoris non effacés à la suppression du compte ; favoris absents de l'export des données.
- **Tests** : 40 nouveaux ; Chromium `node scripts/interface-audit/favoris.js` (27/27). Suite complète 409 tests, couverture 91 %, parcours 43/43.
- **Statuts** : B029, B031, B032 « complet testé » ; B030 « bloqué » (notes mises à jour).
- Remarque mobile : l'interface des favoris dans l'application relève du lot L8 ; le contrat d'API est prêt.

### Lot L5a — D02 CRM (session 3)
- **Livré** : `Contact` (identité = e-mail ayant payé ou compte vérifié ; `profil_clos`) et `NoteContact` ; migrations additives `customers.0003`, `accounts.0002` (2 permissions), `operations.0009` ; `customers/crm.py` (agrégats recalculés depuis les commandes payées, segments, préférences, chronologie) ; `workshop/crm.py`.
- **Permissions** : `voir_crm` (Direction : liste, fiche, notes, historique, VIP) ; `voir_agregats_crm` (Direction + Catalogue et Communication : segments et préférences **sans donnée nominative**) ; Logistique : aucun accès CRM (ses données de livraison restent dans les commandes).
- **Journalisation** : `crm_acces` (liste avec filtres utilisés, fiche, historique) et `crm_note` (ajout, suppression) — jamais d'e-mail, de nom ni de texte de note recopié.
- **RGPD** : la suppression du compte efface les notes et clôt le profil (plus de liste, segment ni fiche, même après une nouvelle commande) ; les commandes restent pour la comptabilité.
- **Segments** : prospect, VIP (payé 12 mois ≥ 250 000 FCFA, indicateur d'analyse), à réactiver (> 180 j), nouveau (1 commande, < 30 j), fidèle (≥ 3), occasionnel ; seuils configurables.
- **Limite connue** : calcul à la volée (suffisant en recette) ; à matérialiser au-delà de quelques dizaines de milliers de contacts. Aucun export CSV nominatif (non demandé par D02).
- **Tests** : 26 nouveaux ; Chromium `node scripts/interface-audit/crm.js` (28/28). Suite complète 435 tests, couverture 91 %, parcours 43/43.
- **Statuts** : W061 à W068 « complet testé ».

### Lot L5b — D13 administration et SMTP préparé (session 3)
- **Livré** : application `entreprise` (`ProfilEntreprise` unique, `PreferenceAffichage`) ; migrations additives `entreprise.0001`, `operations.0010` ; `entreprise/diagnostic.py` (modes et statuts sans secret) ; pages WORKSHOP `/reglages/entreprise|branding|emails|integrations|paiement|affichage/` ; pied de page BEAUTY enrichi (coordonnées, signature, logo publié, réseaux https) ; commande `nevarys_smtp_diagnostic`.
- **SMTP** : préparé **sans activation** — procédure complète dans `docs/v7/10-SMTP-ACTIVATION.md` (DNS SPF/DKIM/DMARC, secrets hors dépôt, essai contrôlé avec `--oui-envoi-reel`, preuve, retour arrière). Aucun fournisseur choisi ni activé. Garde-fou : sans `EMAIL_HOST`, le mode reste console.
- **Sécurité** : aucun secret, clé ni identifiant affiché (testé avec des valeurs sentinelles) ; liens sociaux https uniquement ; NIU et RCCM saisis mais jamais publiés avant validation du texte légal.
- **Tests** : 30 nouveaux ; Chromium `node scripts/interface-audit/reglages.js` (32/32). Suite complète 465 tests, couverture 91 %, parcours 43/43.
- **Statuts** : W161, W162, W168, W105, W172 « complet testé » ; **W167 « partiel »** (page et diagnostic prêts, envoi réel non prouvé). Les 6 éléments D01 restent « partiels » pour la même raison.
- **Note d'environnement** : la base d'audit jetable s'épuise en stock à force de parcours d'achat (Kaly 03 à 0) ; réapprovisionner avec `ajuster` avant de relancer `parcours.js`. Ce n'est pas une régression.

### Lot L3a — D17 après-vente (session 3)
- **Livré** : `Commande.annulee_le / annulation_par / motif_annulation`, types SAV `echange` et `remboursement`, mouvement de stock `annulation` ; migrations additives `orders.0003`, `inventory.0003`, `operations.0011` ; `orders/apres_vente.py` (éligibilité, annulation, retour guidé, échange, remboursement), `orders/pdf.py` (PDF sans dépendance), `payments.services.annuler_impaye`, `storefront/apres_vente.py`.
- **Règles** : annulation avant préparation seulement, selon l'état réel ; un paiement qui arrive après une annulation devient une anomalie « rembourser » (jamais de réaffectation de stock) ; remboursements **manuels tracés** (API Notch Pay non utilisée) ; échange = retour + nouvelle commande, sans crédit automatique ; aucun délai de retour inventé ; justificatif **provisoire**, sans numéro de facture séquentiel, sans téléphone.
- **WORKSHOP** : file « Annulées », annulation par l'équipe (Direction/Logistique, motif obligatoire, confirmation), files SAV (retours, échanges, remboursements, réclamations) avec compteurs, justificatif PDF.
- **Défauts attrapés avant livraison** : mon nouveau gabarit `retour.html` écrasait celui du retour de paiement (test existant en échec, restauré et renommé `retour_guide.html`) ; texte contradictoire « paiement vérifié, reçu envoyé » sur une commande annulée (corrigé + test).
- **Tests** : 44 nouveaux ; Chromium `node scripts/interface-audit/apres_vente.js` (37/37). Suite complète 509 tests, parcours 43/43.
- **Statuts** : B071–B076, W055, W124, W126, W127 « complet testé ». Réserve : la facture fiscale définitive reste soumise à validation (document actuel = justificatif provisoire).

### Lot L3b — D05 coffrets, Box et abonnements (session 3)
- **Socle (étape 1)** : `Produit.nature` (simple/coffret/box) et `nb_choix`, `ComposantVariante` (composition, article au choix), `Famille.COMPOSE`, `LignePanier/LigneCommande.selection + personnalisation` ; migrations additives `catalog.0004`, `orders.0004`. **Stock calculé** : un coffret ou une Box n'a aucun stock propre (min des composants, avec articles au choix). `creer_commande` verrouille lignes **et** composants dans l'ordre des clés, agrège les besoins, vérifie aussi les zones de transport des composants et réserve **par composant** (réservation transactionnelle existante, expiration et libération inchangées). Annulation payée, réaffectation de stock et retour inspecté travaillent par composant.
- **Abonnements (étape 4)** : application `boxes` (`FormuleAbonnement` mensuelle/bimestrielle/trimestrielle, `Abonnement`, `Echeance` à statut **dérivé** de la commande) ; migration `boxes.0001`. **Renouvellement MANUEL** : aucune tentative de paiement n'est jamais créée par le système (testé) ; rappel par e-mail N jours avant, règlement par le client via le paiement hébergé ; suspension automatique après `NEVARYS_ABONNEMENT_GRACE_JOURS` (7) sans règlement ; suspension, reprise, résiliation et modification par le client ; stock réservé seulement à la génération de l'échéance. Cycle exécuté à chaque passage du service `taches` (idempotent). **Aucun prélèvement automatique sans confirmation contractuelle Notch Pay** (D05).
- **BEAUTY** : `/coffrets/`, `/box/`, configurateur, cadeau, souscription en 4 étapes, `/compte/abonnements/`. **WORKSHOP** : `/box/…` (gestion, formules, abonnés, renouvellements, fins, préparation, expédition, tableau, statistiques) ; permissions `voir_abonnes` (Direction, Logistique) et `gerer_abonnes` (Direction) ; Catalogue gère l'offre et voit les agrégats sans abonnés.
- **Tests** : 113 nouveaux ; Chromium `node scripts/interface-audit/box.js` (66/66). Suite complète 622 tests, couverture 92 %, parcours 43/43.
- **Statuts** : B033–B045 et W092–W103 « complet testé ». Réserves : interface **mobile** des coffrets/Box/abonnements au lot L8 ; données de recette fictives (aucun prix, contenu ou formule réels) ; prélèvement automatique volontairement absent.

### Fiabilisation du registre (session 4, demande du propriétaire du bilan n° 2)
- **Push** : les 7 commits autorisés (b6364cd … cfe9e91) sont sur GitHub (tête distante cfe9e91) ; le commit du rapport (fed4ba9) n'a **pas** été poussé.
- **Comptage corrigé : 193/344 (56 %)** au lieu de 195 :
  - **B071** repasse « partiel » : le justificatif PDF est **provisoire** ; une facture fiscale définitive (numérotation séquentielle, mentions validées) n'existe pas.
  - **W099** repasse « partiel » : le rappel d'échéance par e-mail dépend du SMTP non activé.
  - B040–B045 et B072–B077 conservent leur statut (fonction principale sans e-mail) mais portent la note « notification e-mail : remise réelle non prouvée ».
- **Réconciliation des 96 absents** (chaque élément a un seul domaine, aucun chevauchement) : D06 8 · D07 13 · D08 4 · D09 6 · D10 11 · D11 13 · D12 16 · D14 5 · D15 3 · D18 6 · D19 2 · indépendants 9 (W013, W113, W117, M011, M012, T008, T009, T013, T019). Le rapport n° 2 mélangeait « absents » et « restant à produire » (149 = absents + partiels + bloqués + non testés) : l'indicateur « restant à produire par domaine » de `registre.py bilan` compte tous les éléments non complets.
- **Nouvelle colonne `mobile`** : distingue les API disponibles des interfaces mobiles développées. API prêtes : jeton client (B007), favoris (B031, B032). Interface présente mais non revérifiée sur appareil : 23 éléments du parcours d'achat de l'app V4–V5. Interface absente (lot L8) : 120 éléments. Aucune interface mobile n'est comptée « complet testé » tant qu'elle n'est pas testée sur appareil.
- **Paramètres commerciaux** : tous restent des valeurs de recette configurables (seuil VIP, délai de grâce, fenêtre de rappel…) ; aucune activation commerciale.


## Lot D06 — Promotions, codes, ventes flash, bannières (session 4)

- **Éléments** : B048, B094, B095, W074–W078 → *complet testé* (8). Registre : 201/344 (58 %).
- **Règles livrées** (D06 option C) : types code / automatique / flash ; pourcentage ou montant ; plafond ; panier minimum ; éligibilité catégories/produits ; période ; limites globale et par client (comptées dynamiquement, hors commandes échouées/expirées/annulées, sous verrou à la création de commande) ; **cumul interdit par défaut** (une seule promotion, la plus avantageuse ; cumul seulement si toutes sont cumulables) ; remise jamais supérieure au sous-total (contrainte base) ; taxes recalculées sur le net par ligne ; **validation Direction au-delà de 20 %** (`NEVARYS_PROMO_SEUIL_VALIDATION`, paramètre de recette) ; essais de code limités par IP (`NEVARYS_PROMO_ESSAIS_CODE`).
- **BEAUTY** : champ code au panier, remise au panier et à la commande, `/promotions/`, `/promotions/<slug>/`, prix barré + compte à rebours (échéance serveur) sur la fiche, bannière d'annonce.
- **WORKSHOP** : `/promotions/` (liste, filtres d'état), création/édition en brouillon, activation, validation/renvoi Direction, suspension (dialogue de confirmation), codes, ventes flash, bannières ; tout journalisé (`AuditEvent.PROMOTION`).
- **Migrations** : `promotions.0001`, `orders.0005` (remise, code_promo, contraintes `total_coherent`/`remise_bornee`), `accounts.0004` (permissions), `operations.0013`.
- **Tests** : 44 nouveaux (promotions) ; suite complète 667 verts ; Chromium `node scripts/interface-audit/promotions.js` 19/19 dont 16 largeurs (320→1920) sur 3 pages BEAUTY et 4 pages WORKSHOP. Captures : `docs/v7/captures/d06-*.png`.
- **Mobile** : l'API de commande ne transmet pas encore de code promotionnel ; les remises automatiques/flash modifient le total (avis de prix existant). Interface mobile des promotions : lot D18/L8.
- **Aucun** paiement réel, remboursement ou prélèvement automatique ; aucune activation de service externe.

## Lot D07 — NÉVARYS PRIVILÈGE (session 4)

- **Éléments** : B088–B093, W069, W081–W086 → *complet testé* (13). Registre : 214/344 (62 %), suite complète 699 tests verts.
- **Valeurs de recette** (D07, modifiables par la Direction dans `/fidelite/regles/`, modifications auditées avec ancienne/nouvelle valeur) : 100 FCFA éligibles = 1 point ; 1 point = 5 FCFA ; validité 12 mois ; niveaux Essentiel < 100 000, Silver 100 000–249 999, Gold 250 000–499 999, Platinum ≥ 500 000 FCFA sur 12 mois glissants ; bon minimum 200 points, validité d'un bon 90 jours.
- **Règles de gestion** : crédit **après livraison** d'une commande payée (un seul gain par commande, contrainte base) ; base éligible = produits après remise, hors livraison ; points en **lots** consommés par échéance croissante ; expiration par tâche idempotente avec trace ; **retrait proportionnel** au remboursement cumulé, avec dette absorbée par les gains suivants (solde jamais négatif) ; échange contre **bon personnel** (code D06 réservé à l'e-mail du client, usage unique) ; ajustement Direction motivé.
- **Activation commerciale** : le programme est **fermé par défaut** (aucun gain, aucun échange). L'ouverture est une action explicite de la Direction (confirmation, audit), réversible ; elle doit suivre la validation des marges et des conséquences comptables. Tant qu'il est fermé, BEAUTY l'annonce honnêtement.
- **Offres VIP (W069)** : promotions D06 avec « niveau minimum » ; ne s'appliquent que programme ouvert et pour un client identifié ; non listées publiquement.
- **Limites assumées** : les achats d'invités sans compte vérifié ne cumulent pas de points ; un remboursement par API (non activé) qui échouerait ne restituerait pas automatiquement les points ; les points d'un bon expiré ne sont pas restitués (annoncé au client). Interface mobile : lot D18/L8.
- **Migrations** : `loyalty.0001`, `promotions.0002` (niveau_minimum, reserve_a), `accounts.0005` (permission gerer_fidelite), `operations.0014`.
- **Tests** : 32 nouveaux (loyalty) ; Chromium `node scripts/interface-audit/fidelite.js` 17/17 dont 16 largeurs (5 pages BEAUTY, 7 pages WORKSHOP). Captures `docs/v7/captures/d07-*.png`.

## Lot D08 — Parrainage (session 4)

- **Éléments** : B096, B097, W087, W088 → *complet testé* (4). Registre : 218/344 (63 %), suite complète 722 tests verts.
- **Valeurs de recette** (modifiables dans `/fidelite/regles/`, auditées) : 200 points parrain + 200 points filleul ; maximum 10 récompenses de parrain par an (12 mois glissants).
- **Règles** : lien `/parrainage/<code>/` (session) → inscription ; rattachement à la création du compte ; **un seul parrain par filleul** (contrainte base) ; auto-parrainage refusé (contrainte base + contrôle d'e-mail) ; récompense à la **première commande payée ET livrée** du filleul ; un filleul ayant déjà acheté avant son inscription est refusé ; **signaux de comptes multiples** (téléphone ou e-mail communs avec le parrain) → statut « à examiner », aucun crédit, décision de la Direction ; plafond annuel (le filleul garde sa bienvenue, le parrain non, mention visible) ; **remboursement intégral** de la commande déclencheuse → retrait des deux récompenses (dette absorbée si déjà dépensées) ; récompenses = lots de points D07 expirables ; crédit idempotent (contrainte base).
- **Fermé par défaut** : deux interrupteurs Direction (programme de points, parrainage), confirmations, audit.
- **Limites assumées** : pas de détection par adresse IP ni empreinte d'appareil (données personnelles, non validées) ; un remboursement partiel n'annule pas le parrainage (les points d'achat D07 sont retirés au prorata) ; interface mobile : lot D18/L8.
- **Migration** : `loyalty.0002`. **Tests** : 23 nouveaux (55 loyalty) ; Chromium `node scripts/interface-audit/parrainage.js` 12/12 dont 16 largeurs. Captures `docs/v7/captures/d08-*.png`.

## Lot D09 — Cartes cadeaux (session 4)

- **Éléments** : B098, B099, B100, W089, W090, W091 → *complet testé* (6). Registre : 224/344 (65 %), suite complète 759 tests verts.
- **Valeurs de recette** : montants 5 000, 10 000, 25 000, 50 000, 75 000, 100 000 FCFA (table `Denomination`, modifiable par la Direction) ; validité 12 mois (`NEVARYS_CARTE_VALIDITE_MOIS`), **toujours annoncée « sous réserve de validation juridique »**.
- **Achat numérique** : commande dédiée (`Commande.numerique`), même paiement hébergé vérifié que les commandes ; aucune préparation ni expédition (statut livrée à la confirmation) ; la carte est **activée uniquement après paiement vérifié**. L'achat ne donne ni points PRIVILÈGE ni parrainage (ils viennent à l'utilisation).
- **Sécurité du code** : 16 caractères sans ambiguïté (31^16), empreinte HMAC-SHA256 stockée (le clair n'est conservé que jusqu'à confirmation du propriétaire ou 7 jours), jamais visible dans le WORKSHOP (4 derniers caractères), régénération par la Direction (ancien code invalidé, nouveau montré une fois, `Cache-Control: no-store`), recherche limitée à 10 essais/h/IP.
- **Solde transactionnel** : utilisation partielle, débit sous verrou (`select_for_update`) dans la transaction de création de commande, une seule utilisation par (carte, commande) en base, `solde ≤ montant initial`, `total = sous-total − remise − carte + frais`, `carte ≤ à payer`. Une commande entièrement couverte est payée sans paiement Mobile Money. **Restitution** automatique si le paiement échoue/expire ou si la commande payée est annulée. Remboursement d'un achat : carte annulée si intacte, bloquée si entamée (décision Direction).
- **Limites assumées** : le destinataire n'est pas contacté par e-mail (SMTP non activé : l'acheteur transmet le code) ; les retours/remboursements manuels d'une commande réglée en partie par carte ne recréditent pas la carte automatiquement (ajustement motivé de la Direction) ; l'expiration conserve le solde (statut « expirée », réactivable) tant que le cadre juridique n'est pas validé ; aucune restriction définitive de remboursement.
- **Corrections de responsive** (détectées par l'audit 16 largeurs) : `.ligne` passe à la ligne, formulaires de filtre fluides, grille de cartes `min(240px,100%)`, montant fluide ; audits D06/D07/D08 rejoués verts.
- **Migrations** : `giftcards.0001/0002` (montants de recette), `orders.0006`, `accounts.0006`, `operations.0015`. **Tests** : 37 nouveaux ; Chromium `node scripts/interface-audit/cartes.js` 16/16 dont 16 largeurs. Captures `docs/v7/captures/d09-*.png`.

## Lot D10 — Messagerie, tickets, notifications, satisfaction (session 4)

- **Éléments** : B101, B102, B103, B104, B107, W079, W120, W121, W122, W123, W129, W166 → *complet testé* (12). Registre : 236/344 (69 %), suite complète 786 tests verts.
- **Valeurs de recette** : réponse cible **24 heures ouvrées** = un jour ouvré (lundi–vendredi, heure de Douala ; un message du week-end court à partir du lundi) ; pièces jointes **JPEG, PNG, PDF, 5 Mo, 3 par message**.
- **Pièces jointes** : validées côté serveur avant toute écriture (taille, signature réelle, image décodable par Pillow, PDF sans contenu actif `/JavaScript` `/Launch` `/OpenAction`…) ; nom et type annoncés jamais crus ; stockées hors espace public sous un nom opaque (`var/pieces`), servies uniquement à leur propriétaire ou au WORKSHOP autorisé, en `attachment` + `nosniff` + `no-store`.
- **Conversations** : questions (messagerie) et tickets (commande obligatoire), notes internes invisibles du client, assignation, résolution/fermeture/réouverture, échéance et filtre « en retard », visiteurs par **lien privé** (seule l'empreinte du jeton est stockée), ouvertures limitées par IP (6/h).
- **Satisfaction** : note 1–5 une seule fois, seulement après résolution ; tableau W129 (moyenne, répartition, % de premières réponses sous 24 h ouvrées).
- **Notifications internes** : créées à chaque événement de commande de l'outbox (reçu, expédition, livraison, annulation, accusé SAV), idempotentes, à chaque réponse de l'équipe ; campagnes marketing W079 limitées aux clients ayant consenti aux actualités (consentement le plus récent) ; paramètres W166 (Direction, audités). **Aucun e-mail ni push n'est envoyé** : SMTP non activé, push non configuré — affiché comme tel.
- **Permissions** : `gerer_messagerie` (Logistique, Direction), `gerer_notifications` (Direction) ; marketing sous `gerer_campagnes` (Catalogue).
- **Migrations** : `messaging.0001`, `accounts.0007`, `operations.0016`. **Tests** : 27 nouveaux ; Chromium `node scripts/interface-audit/messagerie.js` 17/17 dont 16 largeurs. Captures `docs/v7/captures/d10-*.png`.

## Lot D11 — Contenus éditoriaux (session 4)

- **Éléments** : B106, B108, B109, B110, B111, W128, W130–W136 → *complet testé* (13). Registre : 249/344 (72 %), suite complète 803 tests verts.
- **Règles** : articles, conseils, tutoriels, vidéos, pages (À propos) et FAQ ; **aucun contenu planifié ou publié sans « droits vérifiés » et leur origine** (contrainte en base + contrôle du service) ; visuel pris dans la médiathèque et publiable ; publication immédiate ou **planifiée** (visible à l'heure prévue sans tâche) ; dépublication, archivage ; une vue comptée par session et par contenu (pas de traceur tiers).
- **Rendu** : texte saisi toujours échappé (paragraphes, « ## » titres, « - » listes), aucun HTML interprété.
- **Vidéo hébergée par NÉVARYS** : MP4 ou WebM, 80 Mo, signature vérifiée, nom opaque hors espace public, flux avec requêtes `Range` (206/416, nécessaire à Safari), jamais d'iframe externe (CSP `'self'` inchangée).
- **Page À propos** : si l'équipe n'a pas publié son texte, BEAUTY affiche un message honnête « en cours de rédaction » (aucun texte inventé).
- **Permissions** : `gerer_contenus` (Catalogue et Communication, Direction), `gerer_faq` (Catalogue, Logistique, Direction).
- **Migrations** : `contents.0001`, `accounts.0008`, `operations.0017`. **Tests** : 17 nouveaux ; Chromium `node scripts/interface-audit/contenus.js` 14/14 dont 16 largeurs. Captures `docs/v7/captures/d11-*.png`.

## Lot D12 — Analytics et rapports (session 4)

- **Éléments** : W080, W137–W150, T023 → *complet testé* (16). Registre : 265/344 (77 %), suite complète 821 tests verts — **le jalon intermédiaire de 258/344 est dépassé**.
- **Indicateurs définis par écrit** (`analytics/services.py`, `DEFINITIONS`, affichés sur la page) : CA brut = sous-total + livraison des commandes payées de marchandises ; remises ; remboursements ; CA net = brut − remises − remboursements ; encaissé Mobile Money ; part réglée par carte cadeau ; panier moyen ; **cartes cadeaux vendues comptées à part** (passif, jamais dans le CA).
- **Réconciliation financière** : somme des totaux de commandes payées (toutes natures) comparée à la somme des paiements vérifiés ; l'écart est affiché (doit être 0) et testé, y compris avec remise, carte cadeau, remboursement et achat de carte.
- **Analyses** : vue d'ensemble, ventes, commandes, produits, clients (nouveaux / récurrents), géographie, stocks (instantané), paiements, fidélité (points, parrainage, cartes), conversions (panier → commande → paiement), performance des campagnes (par code promotionnel ; **limite annoncée** : pas de suivi UTM relié aux commandes, aucun traceur).
- **Graphique accessible et interactif (T023)** : barres SVG/CSS avec rôle `img`, libellé complet, chaque barre atteignable au clavier, valeur lue en zone `aria-live`, tableau équivalent repliable, `prefers-reduced-motion` respecté.
- **Rapports** : CSV (UTF-8, séparateur « ; », neutralisation des formules) et PDF, fichiers privés sous nom opaque, téléchargement tracé ; génération manuelle, **planifiée** hebdomadaire/mensuelle (tâche de fond à 6 h, sans rafale de rattrapage) ; historique. **Aucun envoi par e-mail** (SMTP non activé).
- **Permissions** : `voir_analytics` (Direction) ; performance des campagnes ouverte à `gerer_campagnes` (Catalogue et Communication).
- **Migrations** : `analytics.0001`, `accounts.0009`, `operations.0018`. **Tests** : 18 nouveaux ; Chromium `node scripts/interface-audit/analytics.js` 20/20 dont 16 largeurs. Captures `docs/v7/captures/d12-*.png`.

## Lots D14, D15, D19 (session 5)

- **D14 Supervision** (W173–W177, 5 éléments) : mesures réelles à l'ouverture (base, migrations, tâches de fond, messages sortants, dossiers, disque, intégrations en mode seulement) ; un contrôle impossible est « inconnu », jamais « normal » ; la boucle de tâches enregistre chaque passage ; messages sortants (adresses masquées, jamais de contenu ni de code) avec relance et abandon tracés ; sauvegardes **déclarées** (la plateforme ne sauvegarde pas) avec contrôle de fraîcheur ; incidents saisis à la main ; Direction seule (`voir_supervision`). 12 tests.
- **D15 Logistique avancée** (W025, W044, W046, W051, 4 éléments ; **B053 reste partiel**) : checklist de préparation (obligatoire seulement si la Direction le décide ; défaut inchangé) ; inventaire physique avec écarts **motivés** appliqués par mouvements (jamais d'écrasement), tout ou rien, écart au-delà du seuil réservé à la Direction, calcul sur le théorique d'ouverture ; réapprovisionnement (vitesse de vente 30 j, couverture, seuil d'alerte) avec suivi manuel, **aucune commande fournisseur automatique** ; import CSV contrôlé (aperçu, tout ou rien, jamais de modification d'un produit existant, brouillons). 19 tests. Retrait en point : désactivé, parcours non réalisé.
- **D19 Textes légaux et cookies** (B112–B117, 6 éléments) : hub et six espaces ; textes issus des politiques versionnées du marché, **« provisoire » tant que non validés**, jamais présentés comme définitifs ; texte absent = « en cours de rédaction » (rien d'inventé, CGU incluses) ; page Cookies fondée sur les faits mesurés (cookies strictement nécessaires seulement) et protégée par le test garde-fou existant. 6 tests. **Validation juridique requise** pour tous les textes.
- **Responsive** : l'audit a détecté un vrai débordement (champ fichier à 320 px) et un texte technique long, corrigés dans le CSS global ; audit lot 3 : 20/20 sur 16 largeurs.
- **Bilan** : registre 280/344 (81 %), suite complète 858 tests verts.
- **Migrations** : `supervision.0001`, `logistics.0001`, `orders.0007`, `accounts`, `operations`. Captures `d14-*`, `d15-*`, `d19-*`.

## Audit transversal (session 5)

- **Audit financier** : restitution manuelle sur carte cadeau (transactionnelle, plafonnée au débit réel moins les restitutions déjà faites, verrouillée, tracée, action WORKSHOP réservée au droit « rembourser ») ; restitution automatique rendue robuste (ne rend que le reste) ; 14 tests dont **3 en concurrence réelle** (double dépense d'une carte, limite globale d'une promotion, double restitution simultanée). Aucune incohérence de montant trouvée.
- **Registre** : `scripts/v7/matrice.py` génère `docs/v7/matrice-344.csv` (8 dimensions par élément : interface web, fonction métier, API mobile, interface mobile, tests automatisés, tests sur appareil, dépendance externe, validation commerciale/juridique) et `docs/v7/13-RECONCILIATION-REGISTRE.md` ; contrôle d'unicité des identifiants et des références de tests. Les 17 éléments vérifiés seulement par scripts Chromium manuels ont reçu des tests CI (14) ; **B118, T017, T028 restent « script Chromium seulement »**.
- **API mobile v1** (`core/api_mobile.py`) : fidélité, échange de points, parrainage, cartes cadeaux, notifications, messagerie, promotions, FAQ, articles — 9 tests ; client typé `mobile/src/account.ts` — 6 tests Node ; **aucun écran mobile n'est développé** : API disponible ≠ interface mobile.
- **Audit responsive 21 dimensions** : voir `docs/v7/14-AUDIT-RESPONSIVE-21.md` (8 défauts réels corrigés, garde-fou CSP permanent).


## Finitions des partiels — bloc financier, files de livraison, SAV, collections (2026-11-28)

- **W104, W106, W107, W113, W114, W116** : `/finance/` (tableau 30 j réconcilié), `/finance/transactions/[<pk>/]`,
  `/finance/remboursements/`, `/finance/versements/[<pk>/]`, `/finance/historique/` (+ CSV) — droit `rapprocher_paiements`,
  aucune donnée personnelle, totaux mensuels sur toute la période avec les définitions d'analyse.
- **W050, W053, W054, W056** : files `enpreparation`, `enroute`, `livrees`, `bloquees` dans `/commandes/`.
- **W117** : `/sav/tableau/`. **B016** : `/collections/`.
- Tests : `workshop/tests/test_finance_finitions.py` ; suite complète 903 tests OK avant ajout du dernier test de file.
- Registre : 292/344 (85 %). Interface réalisée uniquement ; aucun appareil réel, aucun service externe activé.

## Application mobile native (2026-11-28)

45 écrans React Native (navigation native, 5 onglets) couvrant découverte, achat Mobile Money (invité et membre), coffrets, Box et
abonnements manuels, PRIVILÈGE, parrainage, cartes cadeaux, messagerie, notifications, profil, adresses, confidentialité, hors connexion,
liens profonds, partage. API v1 complétée (compte, catalogue, devis serveur, commandes, Box, services, appareils push préparés).
Recette Chromium 21/21 + client/serveur 8/8 + 28 tests unitaires ; protocole d'appareils réels préparé, NON exécuté.
Registre : 292/344 « complet testé » (inchangé : les éléments mobiles restent « non testé » faute d'appareil réel).
Voir `15-RECETTE-MOBILE-APPAREILS.md` et `16-RECETTE-MOBILE-CHROMIUM.md`.
