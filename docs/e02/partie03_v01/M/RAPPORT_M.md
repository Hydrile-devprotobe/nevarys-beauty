# E02-M — Cyber-résilience et exploitation

Environnement : conteneur local, Docker 29, PostgreSQL 17.12, `compose.prod.yml` avec vrai Caddy, données **fictives**.
Aucune connexion à la VM, aucun déploiement, aucun service cloud. Rien ici ne prouve le comportement en production.

## 1. Défauts trouvés et corrigés (reproduits avant correction)

| N° | Défaut | Effet possible | Correctif et preuve |
|----|--------|----------------|---------------------|
| M-D1 | `restaurer.sh` et `restaurer-instant.sh` laissaient l'export déchiffré dans le dossier temporaire | données clients en clair sur la VM | suppression à la sortie ; exercice 26 OK / 2 KO puis vert |
| M-D2 | Échec de chiffrement : l'export en clair restait | idem | supprimé aussi en cas d'échec ; même exercice |
| M-D3 | Tout format d'image était décodé avant d'être refusé | bibliothèques TIFF, JPEG 2000, AVIF exposées aux envois | `formats=` limité ; `media/tests/test_traitement.py` |
| M-D4 | Après rotation de la clé applicative, les liens de suivi sans compte étaient rompus, même les nouveaux | clients sans accès à leur commande | `nevarys_reemettre_jetons` ; `orders/tests/test_e02_m_rotation.py` |
| M-D5 | Même rotation : tous les codes cadeaux distribués devenaient inconnus | soldes inutilisables sans réémission manuelle | `NEVARYS_ANCIENNES_CLES_CARTES` (vide par défaut) ; `giftcards/tests/test_e02_m_rotation.py` |
| M-D6 | Aucune alerte si l'expédition des journaux s'arrête | perte de données silencieuse | `etat-vm.sh` alerte après 30 min ; exercice 33 OK / 1 KO puis 34/34 |

## 2. M01 — Vulnérabilités

Voir `REGISTRE_VULNERABILITES.md`. Aucune faille critique ou élevée **exploitable confirmée** ; des failles critiques et
élevées **publiées et sans correctif appliqué** subsistent dans les images : l'atteignabilité n'est pas exclue pour toutes.
La pile candidate (Debian 13 + Caddy 2.11) et la pile actuelle passent chacune la répétition de topologie 44/44.

## 3. M02 — Configuration de démarrage

Vérifié localement : refus de démarrage sans secrets ou avec clés confondues (`nevarys/settings/production.py`,
`core/tests/test_configuration.py`), TLS interne, en-têtes, cookies, adresse fixe du proxy, base non publiée, conteneur
Caddy en lecture seule (`scripts/e02/topologie.sh`, 44/44). **Non vérifié** : VM (R-111), certificats publics, pare-feu,
variables réelles (B-33), proxy réel (B-31). Aucun secret de production généré.

## 4. M03 — Supervision

Existant : `etat-vm.sh` toutes les 5 min (mémoire, disque, métriques, messages bloqués, paiements à vérifier, conteneurs
malades, journaux non expédiés), `verifier-sauvegarde.sh` toutes les heures, journal d'audit en ajout seul, journaux
applicatifs pseudonymisés (E02-K). Les alertes vont dans le journal système. **Non configuré** : collecte externe et
notification à une personne ; la cible « détection en 15 min » n'est donc **pas démontrée**. Rétention des journaux : à
arbitrer. Aucune télémétrie ajoutée.

## 5. M04 — Sauvegarde et restauration

| Cible 3-2-1-1-0 | État |
|---|---|
| Copie hors VM | prévue (`gs://` ou dossier) ; non exercée sur un vrai bucket |
| Chiffrement | **ajouté** (clé publique sur la VM, privée hors VM) ; optionnel tant que la clé n'est pas déclarée |
| Copie immuable ou isolée, identités séparées | **non fait** (configuration cloud, à arbitrer) |
| Restauration testée | oui, en local : empreinte des tables identique, audit et grand livre immuables |
| Rétention et inventaire | à arbitrer |

Mesures (`preuves/exercice_complet.txt`, 42/42, base fictive minuscule — **non extrapolables**) : sauvegarde 627 ms,
restauration 6,4 s ; base détruite 860 s après le début : **perte mesurée 569 s** avec archivage des journaux (cadence
la moins favorable : expéditions à 270 s et 570 s) ; retour à un instant choisi exact.

**L'archivage est désactivé par défaut : sans activation, la perte possible reste de 24 h et la cible RPO 15 min n'est
pas tenue.** Activer est une décision du propriétaire (stockage, coût, rétention). La base complète est hebdomadaire :
le rejeu de sept jours de journaux pourrait peser sur le RTO ; **non mesuré**.

## 6. M05 — Incidents

`RUNBOOKS_INCIDENTS.md`. Simulés en local : secret compromis (rotation appliquée en 8 s), base arrêtée (503, alerte,
reprise 1 s), données altérées (détection 11 s **après lancement** du contrôle, remise en état 3 s), sauvegarde ancienne,
chiffrement impossible. **Non exercés** : communication, astreinte, obligations légales, perte réelle de VM, temps de
détection humain. Responsables à désigner.

## 7. Risques, blocages, arbitrages

- R-113 : inchangé. R-120, R-121 : réévalués, **ouverts** (A-M1, A-M2). R-125 : inventaire fait, suivi automatique absent,
  **ouvert** (A-M3). R-38 : impact de la rotation traité (M-D4, M-D5), expiration et révocation toujours absentes.
- R-111, B-31, B-33 : inchangés (aucun accès autorisé).
- Arbitrages : A-M1 à A-M4 ; activation de l'archivage ; stockage immuable ; clé de chiffrement et sa garde ; rétention ;
  responsables d'incident ; collecte d'alertes.

Plan ordonné des actions restantes : `PLAN_MISE_EN_SECURITE.md` (livrable de la phase M ajouté pendant E02-O).

## 8. Limites

Une seule machine locale ; pas de charge pendant la restauration ; contre-vérification humaine ou indépendante : aucune.
Un accès en lecture à un dépôt public de fiches CVE a été refusé par le mode automatique et n'a pas été contourné ; un
essai de joignabilité antérieur avait téléchargé une fiche publique, non exploitée.
