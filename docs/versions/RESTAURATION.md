# Revenir à une version antérieure — procédure

1. GitHub › Actions › **Retour à une version antérieure (VM de recette)** › Run workflow, branche `claude/nevarys-cameroun-b2c-fnskkl` (ou la branche de livraison).
2. `version` : étiquette d'image (ex. `v1.1.0-abc1234`, voir `VERSIONS.md`). Toujours commencer par `mode = essai_isole` : la version ACTIVE et ses données sont d'abord
   archivées (copie hors VM obligatoire), puis l'archive est restaurée dans une base NEUVE, isolée et sans réseau, et vérifiée avec l'image visée. Rien n'est modifié sur la plateforme active.
3. `mode = retour_code` + confirmation `RESTAURER` : bascule le CODE vers l'image visée seulement si elle connaît toutes les migrations déjà appliquées ; sinon REFUS explicite
   (aucune base restaurée ni écrasée). La version active est archivée avant.
4. Retour vers des DONNÉES plus anciennes (migration incompatible, perte des écritures récentes, interruption) : jamais automatique. Après votre décision explicite : archiver la version
   active, restaurer le `base.dump` voulu dans une base NEUVE (`restaurer.sh`), vérifier, puis seulement basculer ; l'archive de la version active permet de revenir.
Les archives (`/var/lib/nevarys/archives/<étiquette>-<date>/`) contiennent : `images.txt` (condensés immuables et commit), `base.dump`, `migrations.txt`, `dependances.txt`, médias,
`configuration-secrets.tar.gz` (secrets, root 600, jamais dans GitHub), `RESTAURATION.txt`, `SHA256SUMS`.
