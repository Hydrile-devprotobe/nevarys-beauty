# LOT R2 V03 — retour arrière

- Point de restauration : tag Git **local** `r2-avant-v03` (non poussé, le harnais refuse les tags distants) sur le commit
  `b598f20ad8f65ecd49e22fa927c5f89d5a667818`, état documentaire final de R2 avant V03.
- Retour arrière par `git revert` des commits V03 (aucune migration, aucune modification de données, aucun changement de
  modèle, de route, de permission ni de dépendance) : `git revert --no-edit b598f20..<SHA_FINAL>` sur une branche dédiée.
- Retour partiel : les couches sont isolées (`static/css/nv3.css`, `static/css/nv3-w.css`, `static/js/nv3.js`,
  `static/v3/`, polices `cormorant-garamond-*`) ; les anciens fichiers supprimés sont récupérables par
  `git checkout b598f20 -- static/css/nevarys-r2.css static/js/r2.js`.
- Aucun déploiement, aucune fusion, aucun tag distant, aucune pull request.
