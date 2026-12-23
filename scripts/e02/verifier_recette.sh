#!/usr/bin/env bash
# E02-A A08 — initialiser-recette.sh, exécuté dans un conteneur jetable : installation neuve, installation ANTÉRIEURE (sans clé
# de limitation), relance ; puis démarrage réel de Django avec la configuration produite. Aucune valeur secrète affichée.
#   scripts/e02/verifier_recette.sh <image runtime>
set -euo pipefail
cd "$(dirname "$0")/../.."
docker run --rm -i --user 0 -v "$PWD/deploy/scripts/initialiser-recette.sh:/i.sh:ro" --entrypoint bash "${1:?image}" -s <<'DANS'
set -euo pipefail
E=0; ok() { if eval "$2"; then echo "OK    $1"; else echo "ÉCHEC $1"; E=1; fi; }
val() { sed -n "s/^$1=//p" /etc/nevarys/web.env; }
lancer() { bash /i.sh b.exemple.test w.exemple.test acme "${1:-1}" > /tmp/sortie; }
demarre() { ( set -a; . /etc/nevarys/web.env; set +a; export NEVARYS_PROXIES_APPROUVES=10.89.17.10 NEVARYS_PROXY_COUNT=1
  DJANGO_SETTINGS_MODULE=nevarys.settings.production python manage.py check >/tmp/check 2>&1 ); }
lancer
ok "neuve : clé de limitation de 64 caractères" '[[ $(val NEVARYS_CLE_LIMITES | tr -d "\n" | wc -c) == 64 ]]'
ok "neuve : clé distincte de DJANGO_SECRET_KEY" '[[ "$(val NEVARYS_CLE_LIMITES)" != "$(val DJANGO_SECRET_KEY)" ]]'
ok "neuve : la valeur n'est pas affichée" '! grep -qF "$(val NEVARYS_CLE_LIMITES)" /tmp/sortie'
ok "neuve : Django démarre avec cette configuration" demarre
ok "neuve : fichiers lisibles par root seul" '[[ "$(stat -c %a /etc/nevarys/web.env /etc/nevarys/db.env /etc/nevarys/compose.env | sort -u)" == 600 ]]'
ok "neuve : accès restreint par défaut" 'grep -qx NEVARYS_ACCES=restreint /etc/nevarys/compose.env'
CLE=$(val NEVARYS_CLE_LIMITES); SECRET=$(val DJANGO_SECRET_KEY); lancer
ok "relance : clés inchangées" '[[ "$(val NEVARYS_CLE_LIMITES)" == "$CLE" && "$(val DJANGO_SECRET_KEY)" == "$SECRET" ]]'
sed -i '/^NEVARYS_CLE_LIMITES=/d;/^NEVARYS_EPOQUE_LIMITES=/d' /etc/nevarys/web.env; DB=$(val DATABASE_URL)
ok "antérieure : Django refusait bien de démarrer" '! demarre'
lancer
ok "antérieure : clé ajoutée, Django démarre" '[[ -n "$(val NEVARYS_CLE_LIMITES)" ]] && demarre'
ok "antérieure : secrets existants intacts" '[[ "$(val DJANGO_SECRET_KEY)" == "$SECRET" && "$(val DATABASE_URL)" == "$DB" ]]'
exit $E
DANS
echo "Initialisation de recette : conforme"
