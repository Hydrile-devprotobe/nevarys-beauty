# NÉVARYS BEAUTY — Plan de mise en sécurité avant exposition (E02-M)

Rédigé pendant E02-O le 2026-12-25 (UTC) : livrable demandé par la phase M et absent de son rapport. Il ordonne ce qui
reste ouvert ; **rien ici n'est appliqué** et chaque étape marquée « décision » attend le propriétaire. Détail des
avis : `REGISTRE_VULNERABILITES.md`. Conduite en cas d'incident : `RUNBOOKS_INCIDENTS.md`.

Responsables proposés par fonction ; **aucune personne désignée**.

## 1. Avant toute exposition publique (bloquant)

| N° | Action | Décision | Responsable | Preuve de sortie |
|---|---|---|---|---|
| S1 | Caddy corrigé (A-M1) | oui | technique | topologie 44/44, registre d'avis rejoué |
| S2 | Image applicative Debian 13 (A-M2) | oui | technique | topologie 44/44, retour à l'image précédente exercé |
| S3 | `psycopg` 3.3.11 (A-M3), obligatoire si la base devient distante avec TLS | oui | technique | suite complète et topologie |
| S4 | Verdict sur les avis critiques et élevés restant sans correctif : accepter, atténuer ou attendre | oui | Direction | décision écrite au registre |
| S5 | Secrets de production hors dépôt (B-33) et adresse réelle du mandataire | non | technique | démarrage accepté, contrôle des en-têtes |
| S6 | Contrat du prestataire de paiement (signature, statuts, remboursement) | oui | Direction et finance | scénarios rejoués sur son environnement d'essai |
| S7 | Pentest et revue indépendants (E03) | oui (dépense) | Direction | rapport du prestataire, failles traitées |
| S8 | Avis juridique : loi camerounaise 2024/017, RGPD le cas échéant, durées de conservation | oui | Direction et juriste | registre des traitements validé |

## 2. Avant d'ouvrir des données réelles

| N° | Action | Décision | Responsable | Preuve de sortie |
|---|---|---|---|---|
| S9 | Activer l'archivage des journaux PostgreSQL (perte jusqu'à 24 h sans lui) | oui | technique | perte mesurée ≤ 15 min sur l'instance |
| S10 | Copie immuable sur un support et un compte séparés | oui (dépense) | technique | restauration depuis cette copie |
| S11 | Clé de chiffrement des sauvegardes : création, garde, double détention, rotation | oui | Direction | restauration avec la clé gardée hors serveur |
| S12 | Collecte des alertes et destinataire joignable (R-156) | oui | technique | alerte simulée reçue, délai mesuré |
| S13 | Désigner responsable d'incident, opérateur, communication ; contacts hors dépôt | oui | Direction | exercice sur table avec ces personnes |

## 3. Dans le trimestre qui suit

| N° | Action | Décision | Responsable |
|---|---|---|---|
| S14 | Recherche d'avis planifiée (images, roues, interpréteur) | oui si service tiers | technique |
| S15 | Contrôles navigateur ajoutés au workflow (R-145, R-147) | accord requis | technique |
| S16 | Protection de branche (B-35) ou contrôle compensatoire tenu par écrit | oui (offre payante) | Direction |
| S17 | Expiration et révocation des codes cadeaux (R-38), politique MFA affiliés (R-123), hôte passkeys (R-117) | oui | Direction |

## 4. Règle d'arrêt

Aucune mise en production tant que S1 à S8 ne sont pas clos. Une faille critique ou élevée atteignable découverte
entre-temps suspend l'exposition jusqu'à correction ou acceptation écrite.
