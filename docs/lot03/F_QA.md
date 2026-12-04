# LOT 03 — Phase F : qualité, revues, démonstration

Rédigé le 2026-12-04. Statuts : VÉRIFIÉ, HYPOTHÈSE, NON TESTÉ, NON FAIT. Les chiffres viennent des journaux
d'exécution locaux (PostgreSQL 17, Chromium Playwright préinstallé) ; la CI fait foi sur le commit final.

## 1. Tests automatisés (VÉRIFIÉ)

- Suite complète au commit `d2338cc` : **1 227 tests OK**, couverture **91 %** (seuil CI : 85 %).
- Après corrections de revue : modules touchés rejoués (accounts, livraisons, reservations, workshop, core : 525 tests
  OK, puis tests ajoutés). Suite complète finale : voir le rapport final et la CI du commit final.
- Couverture des nouveaux modules au commit `d2338cc` (avant les tests d'écran ajoutés ensuite) :
  livraisons/services 75 %, workshop/livraisons 58 %, reservations/centre_appels 69 %, accounts/equipe 74 % ;
  la couverture globale reste au-dessus du seuil.
- Concurrence PostgreSQL réelle (une connexion par fil) : prise de la demande suivante par 4 agents (jamais la même),
  même demande par 2 agents, double tentative de remise, quadruple déclaration avec clés rejouées, double
  vérification, approbation contre refus d'une correction, triple réception d'un retour, suspension croisée de deux
  membres de la Direction (un seul aboutit). Aucun interblocage.
- Requêtes : nombre de requêtes de la file d'appels indépendant de sa taille (test dédié, N+1 corrigé).
- Lint `ruff check` et `ruff format --check` propres ; `makemigrations --check` : aucune migration manquante.

## 2. Parcours navigateur (VÉRIFIÉ, `scripts/lot03/parcours.sh`)

Base jetable, comptes de recette fictifs (mot de passe aléatoire par exécution, jamais écrit), MFA désactivée pour
ce seul serveur local, encaissement simulé activé localement.

- 10 largeurs (320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920) × 5 écrans (accueil, centre d'appels,
  livraisons, encaissements, équipe), plus zoom 200 % (640 × 450 CSS) et accueils Ventes / Finance / Logistique :
  **59 écrans, 0 violation axe-core (WCAG 2.0/2.1/2.2 A et AA), 0 débordement horizontal, 0 bouton < 44 px,
  0 erreur de console**.
- Corrigé pendant la phase : débordement à 320–360 px (onglets à libellé long, en-tête utilisateur), boutons
  compacts de 40 px, bouton de fermeture des notifications de 36 px (porté à 44 px).
- Clavier : premier Tab sur un élément focalisable avec contour visible ; « Prendre la suivante » activable au clavier.
- Accès direct par URL : 403 vérifié pour Ventes (finance, équipe, livraisons, réglages), Finance (centre d'appels,
  livraisons, équipe) et Logistique (encaissements, équipe, finance).
- Limites : axe-core ne couvre qu'une partie des critères WCAG ; **aucune conformité WCAG 2.2 AA n'est revendiquée**.
  Lecteurs d'écran, appareils réels et réseau mobile camerounais : NON TESTÉS.

## 3. Performance (VÉRIFIÉ en local, HYPOTHÈSE pour le terrain)

40 requêtes séquentielles par écran, serveur de développement local, un seul client :

| Écran | p50 | p95 | max | LCP à 390 px |
|---|---|---|---|---|
| Accueil | 139 ms | 150 ms | 159 ms | 180 ms |
| Centre d'appels | 102 ms | 108 ms | 117 ms | 144 ms |
| Livraisons | 93 ms | 102 ms | 105 ms | 132 ms |
| Encaissements | 91 ms | 101 ms | 114 ms | 132 ms |
| Équipe | 111 ms | 126 ms | 138 ms | 168 ms |

Objectifs p95 < 500 ms et LCP < 2,5 s atteints **dans ces conditions seulement** : aucune limitation réseau ni
processeur, petit jeu de données, pas de charge concurrente. Mesure terrain (3G/4G, appareils d'entrée de gamme) :
NON FAITE.

## 4. Migrations, sauvegarde, restauration, retour arrière (VÉRIFIÉ, `scripts/lot03/migration_copie.sh`)

Copie PostgreSQL 17 fictive : état avant LOT 03 (accounts/0011, operations/0021, demandes_resa/0002, sans
livraisons), sauvegarde `pg_dump` lisible, migration avant (comptes et sommes identiques : migrations additives),
tables nouvelles présentes, rôles synchronisés (8), retour arrière (tables retirées), réapplication complète,
restauration de la sauvegarde dans une base distincte identique à l'état sauvegardé.

Attention : le retour arrière des migrations LOT 03 **supprime les données** des tables nouvelles (invitations,
appels, livraisons, encaissements simulés). En exploitation, un retour arrière passe par la restauration d'une
sauvegarde, pas par `migrate … zero`.

## 5. Revues d'agents (revues d'agents IA, PAS des audits humains)

- **Sécurité, concurrence et IAM** : aucun constat bloquant ; 7 importants, 14 mineurs. Corrigés avec tests : I-1
  (course sur le dernier membre Direction : verrou consultatif), I-2 (administration Django : rôles et activation
  en lecture seule hors superutilisateur, combinaisons contrôlées à la création), I-3 (invitations révoquées avec
  leur auteur, auteur revérifié à l'acceptation), I-4 (jeton d'invitation masqué dans les journaux), I-5 (appel sur
  demande échue : expiration conservée), I-6 A (refus puis remise), I-7 (séparation sur les corrections), M-1
  (affichage d'une invitation sans déconnexion), M-9 (ordre de la file), M-11 (journal de consultation avec les
  références des fiches). Restent documentés : I-6 B (drapeau coupé avec encaissements en cours : consultation seule,
  aucune action), M-2, M-3, M-4, M-5, M-6, M-7, M-8, M-10, M-12, M-13, M-14.
- **Commerce, logistique, finance, UX** : 2 bloquants corrigés avec tests (B1 refus puis remise ; B2 « Marquer
  livrée » qui contournait la livraison) ; importants corrigés : I1 (bouton de préparation visible pour une commande
  « resa » préparable), I2 (expédition avec encaissement simulé : vérification, emballage et livreur exigés), I3
  partiel (correction approuvée : reçu = dû suffit ; l'écart réel sans correction reste sans état de clôture →
  décision Finance), I5 (liste triée par date de mise à jour, avis de troncature), I6 (ordre de la file), I7 (rappel
  non programmé signalé). Restent documentés : I4 (après un retour, la commande reste « Expédiée » ; pas de nouvelle
  livraison possible), mineurs M1–M18 du rapport.

## 6. Protocole de tests humains (NON FAIT — aucun résultat inventé)

À conduire avant toute production, par une personne indépendante de l'équipe de développement :

- Participants : 5 à 8 membres réels ou représentatifs (2 centre d'appels, 2 logistique / livreurs, 1–2 finance,
  1 direction), sur leurs propres téléphones Android d'entrée de gamme et un poste.
- Tâches chronométrées : prendre la suivante et noter un appel ; saisie assistée WhatsApp ; trouver une fiche par
  numéro complet ; préparer, emballer, affecter, expédier ; enregistrer un échec puis un retour ; déclarer un
  encaissement simulé ; vérifier, corriger (double validation) et rapprocher ; inviter, suspendre, révoquer.
- Mesures : réussite sans aide, erreurs, temps, SUS ou équivalent, incompréhensions de libellés, confiance dans les
  montants ; incidents de séparation des tâches ressentis comme bloquants pour une petite équipe.
- Accessibilité : un test avec TalkBack, un test zoom 200 %, un test clavier sur poste.
- Données : comptes et commandes fictifs uniquement ; aucune donnée client réelle, aucun appel réel.
- Sortie : rapport signé par l'animateur, constats classés, décisions de correction.

## 7. Démonstration isolée (§9) : BLOQUÉE

Aucune URL de démonstration n'est fournie. Raisons : aucune infrastructure dédiée autorisée (la VM de recette est
partagée avec V7, qui ne doit pas être modifiée) ; aucun achat, DNS, ouverture publique ni accès SSH autorisé dans ce
mandat. Le serveur utilisé pour les parcours navigateur est **local au conteneur de travail** et n'est pas
accessible à distance.

Procédure minimale à autoriser pour une démonstration :
1. Autoriser une machine ou un service isolé (non partagé avec V7), sans donnée réelle, avec coût accepté.
2. Fournir un nom d'hôte de démonstration et l'accès de déploiement (clé dédiée, révocable).
3. Paramètres : `NEVARYS_ENV=demo` (à ajouter aux valeurs admises par `production.py`, aujourd'hui refusée — revue
   M-6), `NEVARYS_COD_SIMULATION=1`, MFA obligatoire, accès protégé (authentification HTTP ou liste d'adresses).
4. Base vierge + `nevarys_seed_demo`, comptes fictifs créés par la personne autorisée (mots de passe transmis hors
   dépôt et hors rapport).
5. Destruction de l'environnement à la fin de la démonstration.
