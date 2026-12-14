# LOT 08 — Préparation de la recette en ligne : état, démarches minimales, exploitation

Statuts : **VÉRIFIÉ** · **HYPOTHÈSE** · **NON TESTÉ** · **NON FAIT** · **BLOQUÉ**. Données fictives ; aucun accès à la VM V7 ; aucune ressource créée.

## 1. Déploiement en ligne : BLOQUÉ
Motif : la session cloud n'a aucun compte Google Cloud authentifié (`gcloud auth list` : « No credentialed accounts », vérifié une seule fois ; pas de nouvelle tentative).
Le mandat n'autorise ni compte, ni ressource facturable, ni intervention sur la VM V7. Aucune URL en ligne n'est donc vérifiée.

### Démarches minimales du propriétaire (une fois)
1. Désigner une cible DÉDIÉE (projet et VM Compute Engine distincts de la VM V7 ; ou autoriser expressément la création d'une VM, coût à votre charge) ; capacité minimale :
   celle de `deploy/compose.prod.yml` (web 850 Mo, tâches 350 Mo, base, Caddy) — à confirmer sur la VM réelle (NON MESURÉ ici).
2. Dans GitHub (Settings › Secrets and variables › Actions, environnement `recette`), saisir vous-même — jamais dans le chat :
   secret `VM_SSH_KEY` (clé dédiée, moindre privilège) ; variables `VM_HOTE`, `VM_UTILISATEUR`, `NEVARYS_BEAUTY_HOST`, `NEVARYS_WORKSHOP_HOST`
   (noms d'hôte autorisés, DNS pointant vers la VM dédiée), `NEVARYS_ACME_EMAIL`, et **`NEVARYS_ACCES_IPS`** : les adresses/CIDR autorisés (vos réseaux téléphone et ordinateur).
   Le workflow refuse de démarrer sans `NEVARYS_ACCES_IPS`, refuse `0.0.0.0/0` et refuse la VM V7.
3. Ouvrir sur la VM uniquement les ports 80 et 443 (pare-feu GCP restreint si possible aux mêmes adresses).
4. Déclencher à la main le workflow « Déploiement sur la VM (recette) » depuis la branche `claude/nevarys-cameroun-b2c-fnskkl`, après CI verte.
Sans autorisation explicite de ces points, rien n'est déployé.

## 2. Protections ajoutées (VÉRIFIÉ par relecture, tests et CI ; contrôle Caddy exécuté par la CI)
- Les workflows `deploiement-vm.yml` et `android.yml` n'ont plus de valeur par défaut `34.163.44.179` / utilisateur : fail-closed, et refus explicite de la VM V7.
- Caddy : accès RESTREINT par défaut (`NEVARYS_ACCES=restreint`) : seules les adresses de `NEVARYS_ACCES_IPS` (ou le jeton de contrôle de la VM) passent, 403 avant toute
  route, statique, API ou média ; défaut sans liste = tout refusé. Le workflow vérifie depuis une source non autorisée que BEAUTY, API, `/affilies/`, statiques et WORKSHOP répondent 403.
- MFA exigé par défaut en recette (`NEVARYS_MFA_OBLIGATOIRE=1`) ; simulation des paiements seulement, aucun sandbox distant.
- Rôle SQL : répétition `scripts/lot08/verifier_deploiement_local.sh` (VÉRIFIÉ) : migrations par le propriétaire seul, rôle applicatif non propriétaire (SCRAM),
  `check --deploy --database default` avec l'identité applicative : passe ; avec l'identité propriétaire : `nevarys.E061` refuse ; droits recontrôlés.
- Défaut réel trouvé et corrigé : sous le rôle de moindre privilège, le verrou de ligne des comptes (`FOR NO KEY UPDATE`) échouait (droit UPDATE de colonne requis par PostgreSQL) :
  `UPDATE(code)` seul accordé sur `commissions_compte` (modification toujours refusée par le déclencheur), testé avec l'identité réelle ; `E061` tolère exactement ce droit.
- Tâches planifiées : `deploy/scripts/tache-financiere.sh` + unités systemd `nevarys-retraits` (5 min) et `nevarys-rapprochement` (1 h) : verrou `flock`, délai maximal, alerte en échec ;
  inactives tant que les fonctions financières sont fermées. NON TESTÉ sur une VM (pas de cible).
- Restauration sur copie fictive (`scripts/lot06/copie_roles_restauration.sh`, rejoué au LOT 08) : comptages identiques, 23 déclencheurs restaurés, rapprochement sans constat critique,
  append-only conservé, retour arrière refusé hors copie. RPO cible : 24 h (export quotidien 01:15 UTC) ; RTO : NON MESURÉ ; aucune promesse non testée.

## 3. Recette LOCALE reproductible (équivalent local, jamais joignable à distance)
`scripts/lot08/recette_locale.sh demarrer | profils | arreter | reinitialiser` (Docker requis ; ports liés à 127.0.0.1). Profils fictifs distincts (2 Direction, 2 Finance, Ventes, Logistique),
liens compte ↔ personne amorcés (fixture VÉRIFIÉE hors Docker, idempotente), mots de passe aléatoires affichés une seule fois dans VOTRE terminal. Compose complet : NON TESTÉ ici (pas de démon Docker dans la session).

## 4. Supervision et alertes
Existant : contrôle d'état toutes les 5 min, export et vérification d'âge de la sauvegarde, alerte `nevarys-alerte@` (journal système), `/healthz` `/readyz` privés, battement des tâches.
Aucun canal d'alerte externe n'est actif (R-37). Logs sans secrets (tests existants). Rien n'est déclaré actif en ligne.

## 5. R-72 — rétention des journaux : proposition à décider
Journal d'audit : conservation intégrale tant qu'aucune durée n'est décidée ; aucune purge automatique ; purge éventuelle seulement par la procédure du propriétaire
(`SET nevarys.retention_audit = 'oui'`) après décision écrite. Durée à fixer avec votre avocat (obligations de conservation applicables au Cameroun) : décision propriétaire requise.
