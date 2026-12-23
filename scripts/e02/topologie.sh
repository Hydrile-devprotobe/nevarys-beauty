#!/usr/bin/env bash
# E02-A (B-31) — répétition LOCALE de la topologie de production : compose.prod.yml, vrai Caddy, PostgreSQL 17, image runtime.
# Projet Docker, réseau et volumes propres (préfixe nevarys-e02), données fictives, ports liés à 127.0.0.1. Aucun déploiement.
#   scripts/e02/topologie.sh <image à tester> [image précédente pour l'exercice de retour arrière]
# Tout ce que le script crée est supprimé à la fin (sauf GARDER=1).
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
IMAGE_TEST="${1:?image à tester}"; IMAGE_AVANT="${2:-}"
T="$(mktemp -d)"; PROJET=nevarys-e02; export NEVARYS_CONFIG="$T/etc" NEVARYS_ETAT="$T/etat" NEVARYS_APPLICATION="$T/application" NEVARYS_PROJET=$PROJET
mkdir -p "$T"/{etc,etat,application}; chmod 755 "$T" "$T/etat" "$T/application"
alea() { python3 -c 'import secrets; print(secrets.token_hex(32))'; }
B=boutique.e02.test; W=atelier.e02.test; MDP=$(alea)
printf 'POSTGRES_DB=nevarys\nPOSTGRES_USER=nevarys\nPOSTGRES_PASSWORD=%s\n' "$MDP" > "$T/etc/db.env"
{ echo NEVARYS_ENV=recette; echo "DJANGO_SECRET_KEY=$(alea)"; echo "NEVARYS_CLE_LIMITES=$(alea)x-Y_9qZ"; echo NEVARYS_EPOQUE_LIMITES=1
  echo NEVARYS_BEAUTY_HOST=$B; echo NEVARYS_WORKSHOP_HOST=$W; echo "DATABASE_URL=postgres://nevarys:$MDP@db:5432/nevarys"
  echo NEVARYS_PAIEMENT_ADAPTATEUR=simule; echo NEVARYS_MFA_OBLIGATOIRE=1; } > "$T/etc/web.env"
{ echo "NEVARYS_BEAUTY_HOST=$B"; echo "NEVARYS_WORKSHOP_HOST=$W"; echo NEVARYS_TLS_MODE=internal; echo "NEVARYS_JETON_CONTROLE=$(alea)"
  echo NEVARYS_ACCES=ouvert; } > "$T/etc/compose.env"
cat > "$T/ports.yml" <<Y
services:
  caddy:
    ports: !override ["127.0.0.1:18443:443"]
Y
dc() { IMAGE="$IMAGE_COURANTE" docker compose -p $PROJET -f deploy/compose.prod.yml -f "$T/ports.yml" --env-file "$T/etc/compose.env" "$@"; }
IMAGE_COURANTE="$IMAGE_TEST"
fin() { [ -n "${GARDER:-}" ] || { dc down -v --remove-orphans >/dev/null 2>&1 || true; rm -rf "$T"; }; }
trap fin EXIT
OK=0; KO=0
verif() { if [ "$2" = "$3" ]; then OK=$((OK+1)); echo "OK    $1 ($2)"; else KO=$((KO+1)); echo "ÉCHEC $1 : obtenu « $2 », attendu « $3 »"; fi; }
RESEAU=${PROJET}_bordure
sonde() { local ip=$1; shift; docker run --rm --network $RESEAU ${ip:+--ip $ip} -v "$PWD/scripts/e02/sonde_topologie.py:/s.py:ro" --entrypoint python "$IMAGE_TEST" /s.py "$@"; }
champ() { python3 -c "import json,sys; print(json.loads(sys.argv[1])[sys.argv[2]])" "$1" "$2"; }

dc up -d --wait db >/dev/null 2>&1
dc run --rm -T web python manage.py migrate --noinput -v0
dc run --rm -T web python manage.py nevarys_seed_demo >/dev/null
dc up -d --wait >/dev/null 2>&1 || { dc ps; dc logs --tail 30 web taches caddy; exit 1; }
C=$(docker inspect -f "{{(index .NetworkSettings.Networks \"$RESEAU\").IPAddress}}" ${PROJET}-caddy-1)
X=$(docker inspect -f "{{(index .NetworkSettings.Networks \"$RESEAU\").IPAddress}}" ${PROJET}-web-1)
D=$(docker inspect -f "{{(index .NetworkSettings.Networks \"${PROJET}_donnees\").IPAddress}}" ${PROJET}-db-1)
verif "adresse fixe de Caddy" "$C" "${NEVARYS_ADRESSE_CADDY:-10.89.17.10}"
verif "services sains (web, taches, caddy, db)" "$(docker ps --filter name=$PROJET --filter health=healthy -q | wc -l)" 4

echo "— À travers Caddy : X-Forwarded-For falsifié et tournant"
for r in creer devis box; do
  j=$(sonde 10.89.17.50 caddy $B "$C" $r tournant); p=$(champ "$j" plafond)
  verif "$r : premier refus juste après le plafond" "$(champ "$j" premier_refus)" $((p+1))
  verif "$r : Retry-After fourni" "$([ "$(champ "$j" retry_after)" -gt 0 ] 2>/dev/null && echo oui || echo non)" oui
  [ $r = creer ] && { echo "      $(champ "$j" corps_429)"; verif "en-tête Server masqué" "$(champ "$j" serveur_masque)" True; }
done
j=$(sonde 10.89.17.51 caddy $B "$C" creer malforme)
verif "autre client : quota indépendant (en-tête malformé)" "$(champ "$j" premier_refus)" 31
echo "— En contournant Caddy (réseau de bordure, pair non approuvé)"
j=$(sonde 10.89.17.52 origine $B "$X" creer tournant)
verif "accès direct : l'en-tête falsifié est ignoré, le pair est compté" "$(champ "$j" premier_refus)" 31
verif "la base est injoignable depuis la bordure" "$(champ "$(sonde "" tcp "$D" 5432)" joignable)" False
verif "le port 8000 n'est pas publié sur l'hôte" "$(docker port ${PROJET}-web-1 2>/dev/null | wc -l)" 0
verif "la base n'est pas publiée sur l'hôte" "$(docker port ${PROJET}-db-1 2>/dev/null | wc -l)" 0
h() { curl --noproxy '*' -sk -o /dev/null -w '%{http_code}' --max-time 15 --resolve "$1:18443:127.0.0.1" "https://$1:18443$2"; }
verif "boutique en HTTPS" "$(h $B /)" 200
for s in /healthz /readyz /metriques; do verif "sonde $s cachée" "$(h $B $s)" 404; done
verif "WORKSHOP exige une connexion" "$(h $W /)" 302
echo "— Durcissement des conteneurs"
for s in web taches caddy db; do
  verif "$s : racine en lecture seule, no-new-privileges" "$(docker inspect -f '{{.HostConfig.ReadonlyRootfs}} {{.HostConfig.SecurityOpt}}' ${PROJET}-$s-1)" "true [no-new-privileges:true]"
done
verif "web : utilisateur non root" "$(docker exec ${PROJET}-web-1 id -u)" 10001
verif "web : aucune capacité" "$(docker exec ${PROJET}-web-1 python -c "print(open('/proc/self/status').read().split('CapEff:')[1].split()[0])")" 0000000000000000
echo "— Accès restreint : tout est refusé hors liste"
sed -i 's/^NEVARYS_ACCES=.*/NEVARYS_ACCES=restreint/' "$T/etc/compose.env"; dc up -d --wait caddy >/dev/null 2>&1
verif "source non autorisée" "$(h $B /)/$(h $W /)" 403/403
sed -i 's/^NEVARYS_ACCES=.*/NEVARYS_ACCES=ouvert/' "$T/etc/compose.env"
echo "— Démarrage refusé si une garde manque"
for v in NEVARYS_CLE_LIMITES DJANGO_SECRET_KEY; do
  sed "/^$v=/d" "$T/etc/web.env" > "$T/sans.env"
  if docker run --rm --env-file "$T/sans.env" -e NEVARYS_PROXIES_APPROUVES=10.89.17.10 "$IMAGE_TEST" python manage.py check >/dev/null 2>&1; then e=démarre; else e=refuse; fi
  verif "sans $v" "$e" refuse
done
if [ -n "$IMAGE_AVANT" ]; then
  echo "— Retour arrière d'image exercé (base conservée), puis retour en avant"
  compte() { docker exec ${PROJET}-db-1 psql -U nevarys -d nevarys -Atc "select (select count(*) from catalog_produit)||'/'||(select count(*) from customers_limiteclient)"; }
  AVANT=$(compte)
  IMAGE_COURANTE="$IMAGE_AVANT"; dc up -d --wait >/dev/null 2>&1
  verif "image précédente saine sur la base courante" "$(h $B /)" 200
  j=$(sonde 10.89.17.60 caddy $B "$C" creer tournant)
  verif "protection toujours active pendant le retour arrière" "$(champ "$j" premier_refus)" 31
  IMAGE_COURANTE="$IMAGE_TEST"; dc up -d --wait >/dev/null 2>&1
  verif "retour en avant sain" "$(h $B /)" 200
  j=$(sonde 10.89.17.60 caddy $B "$C" creer tournant)
  verif "compteurs conservés : le client reste limité" "$(champ "$j" premier_refus)" 1
  verif "aucun produit perdu" "$(compte | cut -d/ -f1)" "$(echo "$AVANT" | cut -d/ -f1)"
fi
echo "BILAN : $OK OK, $KO échec(s)"
[ $KO = 0 ]
