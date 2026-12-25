# P03 V02 — C05 Sauvegarde et reprise après sinistre

Environnement : conteneur local, Docker 29, PostgreSQL 17, `compose.prod.yml`, scripts d'exploitation réels, données et
clés **fictives**. Aucun déploiement, aucun service cloud, aucune dépense. Rien ici ne prouve le comportement en production.

## 1. Défauts trouvés et corrigés (reproduits avant correction)

| N° | Défaut | Effet possible | Correctif |
|----|--------|----------------|-----------|
| C05-D1 | Restauration à un instant : un journal manquant ou un journal en clair corrompu au milieu de la suite arrêtait le rejeu **sans erreur** (PostgreSQL y voit la fin des archives) | base tronquée présentée comme restaurée | intégrité et continuité contrôlées avant tout démarrage |
| C05-D2 | `archive_command` refusait un journal déjà copié (reprise après plantage) | archivage bloqué indéfiniment, disque qui se remplit | succès si la copie est identique, échec si elle diffère |
| C05-D3 | Archivage désactivé après activation : silence | retour à 24 h de perte sans que personne le sache | `NEVARYS_ARCHIVAGE_REQUIS=1` : échec de l'expédition et alerte |
| C05-D4 | Médias de la recette (adaptateur local) jamais sauvegardés | perte des visuels avec la machine | export chiffré avec manifeste, restauration documentée et testée |
| C05-D5 | Journaux de la destination locale jamais purgés | destination saturée | purge au-delà de 28 jours, historiques de chronologie gardés |
| C05-D6 | Aucun moyen d'interdire un export en clair hors de la VM | données clients lisibles dans la destination | `NEVARYS_CHIFFREMENT_REQUIS=1` : rien ne part en clair |
| C05-D7 | Une restauration en échec laissait son volume (base déchiffrée), son conteneur et son réseau | copie en clair de la base oubliée sur la machine (R-158) | nettoyage à toute sortie en échec, dans les deux scripts de restauration |
| C05-D8 | Instant demandé postérieur au dernier journal : échec sans motif compréhensible | opérateur sans indication pendant un incident | refus explicite : choisir un instant antérieur |

Preuves : `preuves/c05_journaux_avant.txt` (rouge, 23/33), `preuves/c05_journaux_vert.txt` (50/50),
`preuves/c05_nettoyage_rouge.txt` (53/56) puis `c05_nettoyage_vert.txt` (56/56, état final, C05-D7).

## 2. B1 — Archivage des journaux en recette isolée

`scripts/e02/exercice_journaux.sh` (56 contrôles) : continuité ; journal manquant ou corrompu ; clé absente ; rotation de
clé (ancienne base et nouveaux journaux avec les deux clés privées) ; reprise après plantage ; destination inaccessible et
écriture interrompue ; droits retirés ; volume des journaux **réellement saturé** (48 Mio) puis libéré ; rétention ;
chiffrement exigé ; archivage exigé ; médias. La base source n'est jamais modifiée par une restauration.

### Restauration à un instant : mesures répétées

`scripts/e02/exercice_restauration.sh`, deux passages de **65/65** (`preuves/c05_restauration_passage1.txt`, `…2.txt`) ;
image construite depuis b3eaa16, scripts d'exploitation de l'arbre corrigé. Base détruite après 860 s d'activité,
journaux expédiés à 270 s et 570 s.

| Mesure | Passage 1 | Passage 2 | **Pire** | Cible |
|--------|-----------|-----------|----------|-------|
| Perte de données (RPO) : dernière transaction récupérable → destruction | 572 s | 573 s | **573 s** | ≤ 900 s |
| Destruction → service vérifié par parcours HTTP (RTO de laboratoire) | 8 s | 8 s | **8 s** | ≤ 14 400 s |
| Restauration à un instant avec contrôle des invariants | 6,4 s | 5,2 s | **6,4 s** | — |
| Sauvegarde logique / restauration logique | 1,1 / 5,6 s | 1,4 / 7,2 s | **1,4 / 7,2 s** | — |
| Données altérées : détection après lancement du contrôle / remise en état | 8,8 / 2,1 s | 8,0 / 31,6 s | **8,8 / 31,6 s** | — |

Trois instants choisis restaurés à l'identique (marqueurs et commandes de cet instant, aucun marqueur postérieur,
invariants sans écart) ; un quatrième, postérieur au dernier journal expédié, est refusé avec son motif et sans volume
laissé. La base source n'est pas modifiée. Deux passages antérieurs ont été interrompus : l'exercice demandait un instant
postérieur au dernier journal expédié (défaut de l'exercice, refus correct du script) ; conservés
(`preuves/c05_refus_instant_passage*.txt`, cause : `c05_instant_refuse_cause.txt`).

**Limites** : perte bornée à environ 10 min par la configuration (rotation forcée à 300 s, expédition toutes les 5 min) ;
les 8 s de reprise ne comptent ni la détection, ni la décision, ni la préparation d'une nouvelle machine, ni le
rapatriement de gros volumes. Base et médias : la base est exportée avant les médias, donc tout fichier qu'elle référence
est présent, sauf suppression entre les deux, non contrôlée.

### Configuration de production préparée, **non activée**

Ordre à suivre après décision écrite (chaque étape réversible) :

1. créer la paire de clés (§ 4), déposer la clé **publique** en `/etc/nevarys/sauvegarde.pub` ;
2. `compose.env` : `NEVARYS_SAUVEGARDE_CLE_GPG=…` puis `NEVARYS_CHIFFREMENT_REQUIS=1` ;
3. `archivage-wal.sh activer`, `sauvegarder-base.sh`, `systemctl enable --now nevarys-wal.timer nevarys-base.timer` ;
4. `compose.env` : `NEVARYS_ARCHIVAGE_REQUIS=1` ;
5. restauration à un instant à partir de la destination réelle, avec la clé gardée hors serveur ; inscrire la mesure.

Choix assumé : un archivage en échec **alerte** mais n'arrête pas les ventes. Les journaux s'accumulent alors sur la VM
jusqu'à saturation : l'alerte doit avoir un destinataire (R-156, bloc C06).

## 3. B2 — Copie immuable : architecture 3-2-1-1-0 proposée (rien n'est construit)

| Exigence | Aujourd'hui | Proposition |
|----------|-------------|-------------|
| 3 copies | base + export dans un bucket (prévu, jamais exercé sur un vrai bucket) | ajouter une copie verrouillée |
| 2 supports | disque de la VM, stockage objet | inchangé |
| 1 hors site | bucket dans la même région que la VM | copie verrouillée dans une **autre région** |
| 1 immuable ou isolée | **rien** | projet Google Cloud séparé, autres administrateurs ; politique de rétention verrouillée ; le compte de la VM ne fait que créer. Ou disque chiffré hors ligne, en rotation, gardé par une seconde personne |
| 0 erreur vérifiée | exercices locaux | restauration mensuelle **depuis la copie verrouillée**, puis `nevarys_controle_invariants` |

Médias : en production ils vivent dans Cloud Storage, à part de la base. Versions d'objets, suppression réversible et
recopie périodique vers le projet séparé ; la restauration à un instant ne les couvre pas.

Prérequis : second projet et facturation, rôles séparés (deux personnes), verrou de rétention — à vérifier dans la
documentation officielle avant de l'activer, car un verrou est présenté comme irréversible (non confirmé par nos lectures).
Google indique une suppression réversible de 7 jours par défaut
([annonce](https://cloud.google.com/resources/storage/soft-delete-announce)).

Coût : (export × jours) + (base × nombre de bases gardées) + (journaux par jour × jours), multiplié par le prix du
gigaoctet-mois de la classe choisie, plus les opérations et le trafic entre régions. **Volumes réels inconnus ; prix à
établir par devis** ([grille officielle](https://cloud.google.com/storage/pricing)). La classe Nearline impose une durée
minimale de 30 jours.

**Une copie locale protégée ou une simulation n'est pas une copie immuable indépendante : M-08 et P-08 restent sans point.**

## 4. B3 — Garde des clés et rétention (proposition, à valider avant production)

- Création sur un poste hors ligne par un premier gardien devant un second ; phrase de passe obligatoire.
- Seule la clé publique va sur la VM ; son empreinte est inscrite au registre. Jamais de clé privée dans le dépôt, sur la
  VM, dans un courriel ou une messagerie.
- Clé privée sur deux supports chiffrés, deux gardiens, deux lieux ; phrase de passe conservée séparément.
- Rotation annuelle, au départ d'un gardien et en cas de doute. L'ancienne clé est gardée tant qu'un export chiffré avec
  elle existe, puis détruite à deux, avec procès-verbal.
- Compromission : nouvelle clé immédiatement et accès à la destination restreint ; les anciens exports restent lisibles par
  qui détient l'ancienne clé **et** accède au stockage.
- Essai trimestriel de restauration avec la clé sortie de la garde.

| Objet | Aujourd'hui | Proposé |
|-------|-------------|---------|
| Exports quotidiens | 14 jours (cycle de vie du bucket, ou dossier local) | 14 jours |
| Bases et journaux | bucket : 14 jours comme le reste ; dossier local : 28 jours | 35 jours, préfixe avec sa propre règle |
| Copie verrouillée | aucune | 30 jours |
| Conservation comptable et juridique | non traitée | **décision avec un juriste** |

Écart constaté : `deploy/gcp/preparer-gcp.sh` supprime tout objet à 14 jours, le RUNBOOK recommande au moins 28 jours pour
les bases et journaux. Sans risque d'incohérence (la suppression par âge garde les journaux postérieurs à toute base
conservée), mais la fenêtre de restauration à un instant serait de 7 à 14 jours. Règle non modifiée : décision.

## 5. État des risques

R-155 : **atténué, ouvert** — activation préparée et exercée en recette, désactivée par défaut, aucune activation réelle.
R-154 : reste corrigé (aucun export en clair après les exercices). Gardiens, destination réelle, copie verrouillée : à
décider. Aucun test sur la VM ni sur un bucket réel.
