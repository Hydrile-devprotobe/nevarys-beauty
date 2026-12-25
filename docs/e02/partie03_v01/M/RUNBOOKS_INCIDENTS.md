# NÉVARYS BEAUTY — Conduite à tenir en cas d'incident (E02-M)

À lire avec `RUNBOOK.md` (§ 8 à 11). **Responsables à désigner** (arbitrage) : responsable d'incident (Direction),
opérateur technique, communication. Contacts externes à renseigner hors dépôt : hébergeur, Notch Pay, fournisseur SMTP,
registraire. Aucune de ces procédures n'a été exercée sur une infrastructure réelle.

## 0. Toujours, dans les 15 premières minutes

1. Noter l'heure UTC, le signal reçu et qui décide. Tenir un journal horodaté.
2. Contenir sans détruire : `maintenance.sh on` si des données ou de l'argent sont en jeu ; ne supprimer ni volume, ni
   journal, ni conteneur avant copie.
3. Préserver les preuves : `docker compose … logs --timestamps > incident-<date>.log`, copie de la dernière sauvegarde,
   export du journal d'audit (lecture seule).
4. Classer : **critique** (argent, données personnelles, accès non autorisé confirmé), **élevé** (service arrêté),
   **modéré** (dégradation).

## 1. Compte compromis

| Compte | Action |
|---|---|
| Équipe | WORKSHOP › Équipe : **Suspendre** (temporaire) ou **Révoquer** (départ) : sessions fermées, second facteur remis à zéro, invitations révoquées. Retirer les passkeys du compte. |
| Client ou affilié | Le titulaire : « déconnecter partout » puis nouveau mot de passe. À sa place, depuis le conteneur : `manage.py shell -c "from customers.models import Client; from customers.services import invalider_sessions; invalider_sessions(Client.objects.get(email='…'))"` |
| Retraits en cours d'un affilié visé | WORKSHOP › Retraits : refuser les demandes non soumises ; vérifier le bénéficiaire et ses changements récents. |

Puis : journal d'audit du compte, commandes et remboursements de la période, `manage.py nevarys_controle_invariants`.

## 2. Secret divulgué ou suspecté (rotation)

| Secret | Où le changer | Effets à prévoir |
|---|---|---|
| `DJANGO_SECRET_KEY` | `web.env`, puis redémarrer web et tâches | Toutes les sessions sont fermées (**exercé**). Codes à usage unique en cours invalides. **Liens de suivi des commandes sans compte rompus** (R-38) : lancer `manage.py nevarys_reemettre_jetons`, puis renvoyer les liens aux clients qui le demandent. Les anciens liens restent refusés. **Codes de cartes cadeaux** : déclarer l'ancienne clé dans `NEVARYS_ANCIENNES_CLES_CARTES` pour qu'ils restent reconnus (elle ne signe rien d'autre) ; à défaut, la Direction régénère le code carte par carte (WORKSHOP), le solde est conservé. |
| `NEVARYS_CLE_LIMITES` | nouvelle valeur, ancienne dans `NEVARYS_CLE_LIMITES_PRECEDENTE`, `NEVARYS_EPOQUE_LIMITES` + 1 | Compteurs de limitation conservés pendant la transition. |
| `NEVARYS_RESA_CLE_HMAC` | nouvelle valeur, ancienne ajoutée à `NEVARYS_RESA_CLES_ANCIENNES` (lecture seule) | Liens de suivi, recherche par téléphone et plafond de demandes actives par numéro conservés ; les compteurs de débit courts repartent de zéro. |
| Mot de passe PostgreSQL | `ALTER USER`, puis `db.env` et `DATABASE_URL` de `web.env` | Courte interruption au redémarrage. |
| Clés Notch Pay, mot de passe SMTP | tableau de bord du prestataire, puis `web.env` | Vérifier le webhook (`recette-webhook.sh` en recette) et l'envoi d'un e-mail. |
| Clé de chiffrement des sauvegardes | nouvelle paire ; publique sur la VM | **Conserver l'ancienne clé privée** tant que d'anciens exports existent. Si la privée a fui : considérer les anciens exports comme lisibles, restreindre le bucket, évaluer la violation de données. |

## 3. Indisponibilité (base arrêtée, disque plein, VM perdue)

- `/readyz` répond 503 quand la base est absente (**exercé**) ; `etat-vm.sh` écrit une alerte (**exercé**).
- Base arrêtée : `docker compose … up -d --wait db` ; lire les journaux avant de relancer une seconde fois.
- Disque plein : `etat-vm.sh`, `docker image prune` (garder courante et précédente) ; si l'archivage est actif, vérifier
  que `expedier-wal.sh` vide bien le volume des journaux.
- VM perdue : `RUNBOOK.md` § 9, Sinistre.

## 4. Rançongiciel ou données altérées

1. `maintenance.sh on` ; arrêter `web` et `taches`. Isoler la VM (pare-feu) ; **ne pas** la redémarrer ni la nettoyer.
2. Situer le dernier état sain : journal d'audit (en ajout seul), `nevarys_controle_invariants`, journaux applicatifs.
3. Restaurer à un instant antérieur (`restaurer-instant.sh`) si l'archivage est actif, sinon le dernier export sain
   (`restaurer.sh`), d'abord en environnement isolé.
4. Reconstruire sur une VM neuve à partir d'images par empreinte ; **rotation de tous les secrets** (§ 2).
5. Reprise et rapprochement (`RUNBOOK.md` § 10) avant réouverture.
6. Ne payer aucune rançon sans décision de la Direction et avis juridique ; signaler aux autorités.

## 5. Anomalie financière

`manage.py nevarys_controle_invariants` (code de sortie 1 s'il y a un écart, lecture seule). Puis : désactiver le
programme de commissions et les retraits (WORKSHOP), rapprocher avec le relevé du prestataire, corriger par écriture
compensatoire (jamais en modifiant le grand livre), à deux personnes.

## 6. Communication et obligations

- Interne : Direction immédiatement pour tout incident critique ; point toutes les heures jusqu'à la maîtrise.
- Clients : message factuel (ce qui s'est passé, quelles données, quoi faire), validé par la Direction.
- **Obligations légales à valider par un professionnel habilité** (notification à l'autorité camerounaise de protection
  des données, délais, information des personnes) : non vérifiées ici, aucun délai n'est affirmé.

## Exercices

| Scénario | Forme | Où | Résultat |
|---|---|---|---|
| Restauration complète et à un instant, clé applicative compromise, base indisponible, données altérées, sauvegarde ancienne ou chiffrement impossible | simulation locale, données fictives | `scripts/e02/exercice_restauration.sh` | `RAPPORT_M.md` |
| Compte équipe compromis | tests automatiques (suspension, révocation, fermeture des sessions) | suite de tests | suite complète |
| Communication, obligations légales, astreinte | **non exercé** (personnes à désigner) | — | — |
