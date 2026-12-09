# LOT 04 — Phase F : assurance qualité

Aucune conformité légale, WCAG ou de sécurité n'est revendiquée. Les revues sont des revues d'agents IA, pas des audits
humains. **Aucun test humain n'a été réalisé : zéro participant.**

## 1. Tests automatisés (PostgreSQL réel)

| Mesure | Résultat |
|---|---|
| Suite complète (`manage.py test`, base PostgreSQL 16 jetable) | **1352 tests, OK** (référence LOT 03 : 1241) |
| Tests ajoutés au LOT 04 | 111 (affiliation : cycle, comptes, attribution, commande directe, concurrence, WORKSHOP, espace, revues ; livraisons : R-48/R-49/R-50 et revues) |
| Couverture (branches comprises) | **91 %** global ; affiliation 91 à 98 % par module ; `workshop/affiliation.py` 83 % ; `livraisons/services.py` 89 % |
| Concurrence (threads réels, `TransactionTestCase`) | deux liens simultanés (un seul gagne), suspension contre attributions, deux attributions manuelles (une seule), candidatures simultanées d'une même adresse, limites en rafale |
| `ruff check` / `ruff format --check` | propres |
| `makemigrations --check` | aucune dérive |

## 2. Navigateur (Chromium, base fictive, `scripts/lot04/parcours.sh`)

160 pages contrôlées (3 publiques + 5 espace affilié + 7 WORKSHOP + état candidat, à 10 largeurs : 320, 360, 390, 430,
768, 820, 1024, 1280, 1440, 1920) : **0 violation axe-core** (WCAG 2.2 A/AA, contrôle automatique seulement), aucun
débordement horizontal, cibles tactiles ≥ 44 px pour les boutons visibles, aucune erreur console, aucun script ni
gestionnaire en ligne (CSP `script-src 'self'`), 7 rubriques WORKSHOP.

Performance (laboratoire, machine de développement — **≠ terrain**) sur `/affilies/` à 390 px : p95 de chargement
669 ms, LCP p95 136 ms, CLS ≤ 0,0003, ≈ 217 Ko transférés. Réseau dégradé émulé (≈ 400 kbit/s, latence 400 ms,
CPU ×4 plus lent) : LCP 4,2 s, chargement 5,9 s — **au-dessus de 2,5 s**, à surveiller (poids des polices et du CSS
communs à BEAUTY ; aucune optimisation propre à l'affiliation n'a été faite).

N+1 : la page des statistiques de l'affilié, la liste des liens et les six pages de liste WORKSHOP ont un nombre de
requêtes constant quand le volume augmente (tests `CaptureQueriesContext`).

## 3. Migrations (répétition sur copie fictive)

`scripts/lot04/migration_copie.sh` : état avant LOT 04 (affiliation zéro, livraisons 0001, operations 0022, orders
0008), sauvegarde `pg_dump` lisible, migration (comptes et sommes identiques), nouvelles données fictives (affilié,
lien), **retour arrière avec ces données** (tables retirées, données commerciales historiques intactes),
réapplication complète, restauration de la sauvegarde dans une base distincte identique à l'état sauvegardé : OK.
Comme au LOT 03, le retour arrière **supprime** les données des tables nouvelles ; en exploitation, on restaure une
sauvegarde.

## 4. Revues indépendantes en lecture seule (4 agents IA)

| Revue | Constats | Traités |
|---|---|---|
| Sécurité / IAM | 0 bloquant, 7 importants, 9 mineurs | I1–I6 corrigés avec tests ; I7 et mineurs voir §5 |
| Architecture / concurrence / migrations | 0 bloquant, 4 importants, 8 mineurs | les 4 importants corrigés ; 6 mineurs corrigés ; voir §5 |
| Commerce / fraude / opérations | 1 bloquant avant ouverture, 6 importants, 6 mineurs | bloquant (charte publiée, candidatures fermées par défaut) corrigé ; importants C2, C3, C6 corrigés, C4, C5 et C12 seulement atténués ; voir §5 |
| UX / accessibilité / QA (7 captures sur 160 regardées) | 3 bloquants, 13 importants, 8 mineurs | bloquant B3 corrigé ; B2 atténué (message unique renvoyant vers le Contact, aucun statut révélé, pas de page de statut) ; B1 non corrigé (contournement textuel) ; 13 importants corrigés en totalité ou en partie (I7 : date sans délai ; I12 : case de confirmation sans page dédiée) ; voir §5 |

Corrigés (avec tests de non-régression, `affiliation/tests/test_revues.py` et suites existantes) :
redirection ouverte par un chemin `//` ; limites de connexion, de candidature et de ré-authentification incrémentées de
façon atomique avant vérification (plus de dépassement par rafale) ; double hachage sur adresse connue supprimé ;
changement de mot de passe soumis à une identité récente et à la limite ; produits non publiés refusés ; motif
interne jamais affiché à l'affilié ; attribution manuelle **jamais écrasante** (une attribution existante reste,
correction relevant du LOT 05), séparation des tâches (le compte qui a l'e-mail de l'affilié ne l'attribue pas),
anomalie d'auto-attribution conservée après refus, fenêtre d'attribution figée à la capture (changer le réglage n'est
pas rétroactif), capture seulement sur navigation de document, attribution directe figée d'emblée, verrou Demande
avant Affilié, échec de liaison à la commande tracé en base ; comparaison d'identité normalisée (alias `+`, points
Google) ; une correction d'encaissement ne peut ni être demandée pendant une résolution ni rouvrir un écart clos ;
diagnostic de séparation sans une requête par compte ; non-cumul parrainage tracé sans effet sur la livraison ;
`maj_le` mis à jour au retour ; commande retournée affichée sans badge « succès » et avec un message neutre ;
`attribue_par` en `PROTECT` ; `sensitive_post_parameters` ; charte publiée ; formulaire absent quand les candidatures
sont fermées ; « Créer mon compte (étape 1 sur 2) » ; message de connexion unique renvoyant vers le Contact ;
champs reliés à leurs erreurs (`aria-describedby`, `aria-invalid`) ; boutons de copie masqués sans JavaScript et
WhatsApp en vrai lien ; « Copier le lien » distinct de « Copier le message » ; confirmation avant révocation d'un lien
et case de confirmation pour refuser, suspendre, révoquer ; filtres conservés à la page 2 ; statistiques : état vide,
détail seulement à partir de 5 ventes, « livrée ≠ payée ».

## 5. Reports documentés (non corrigés au LOT 04)

- **Pas de réinitialisation de mot de passe ni de vérification de l'e-mail et du téléphone** (sécurité I7, UX B1) :
  nécessite un canal vérifié (SMTP ou OTP, non activés). Contournement : texte de renvoi vers le Contact. À traiter
  **avant** tout numéro de retrait (LOT 05/06). Risque de « squat » d'adresse accepté tant que les candidatures sont
  fermées.
- **Fenêtre d'attribution effective ≤ durée de session** (10 h par défaut) : la capture vit dans la session
  technique ; la fenêtre de 7 jours n'est atteinte que si la session dure. Décision sur le stockage (serveur, cookie
  fonctionnel, jeton) après avis juridique (P-01).
- Une attribution erronée ne peut pas être retirée ni corrigée avant le LOT 05 (écriture compensatoire).
- Détection d'auto-attribution limitée (téléphone, e-mail normalisé) ; faux positifs (foyer) non résolubles
  manuellement ; adresse de livraison non comparée.
- Affilié révoqué ou suspendu : les ventes déjà attribuées restent figées à son nom (signalées en anomalie « à
  revoir ») ; aucune retenue automatique.
- Écarts clos « à recouvrer » ou « à restituer » sans écran de suivi dédié ; commande payée « retournée » sans
  procédure d'annulation ou de remboursement dans l'outil (décision manuelle de l'équipe).
- Mineurs de sécurité : verrouillage par adresse (déni de service ciblé), table `LimiteAffilie` non purgée, session
  glissante sans durée absolue, rotation de clé HMAC de la preuve, vélocité des liens non implémentée.
- UX : mot de passe sans champ de confirmation ni « afficher », cases et tailles à mesurer au lecteur d'écran réel,
  hiérarchie visuelle des statistiques à 1440 px, vocabulaire (« code public »), WORKSHOP : onglets tronqués à 320 px.
- Lecteur d'écran réel, test clavier complet, zoom 200 % : **non faits**.
- R-51 (mineurs de revue du LOT 03) : seul M-6 (environnement « demo ») est traité ; les autres mineurs restent
  documentés et n'ont pas été retraités ligne à ligne.

## 6. Protocole de tests humains (NON FAIT — aucun résultat inventé)

Par une personne indépendante de l'équipe de développement, **5 à 8 participants par profil**, comptes fictifs :
affilié (candidater, se connecter, créer, copier, partager, révoquer un lien, lire ses statistiques), Direction
(valider, refuser, suspendre, attribuer manuellement, lire les anomalies), Ventes (attribuer, voir les liens),
Finance (résoudre un écart). Mesures : réussite sans aide, erreurs, temps, compréhension des textes « aucune
commission », confiance. Accessibilité : TalkBack, zoom 200 %, clavier. **Résultat au LOT 04 : 0 participant.**
