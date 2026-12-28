#!/usr/bin/env bash
# Répétition LOCALE d'une release sur une pile ANCIENNE (réseau « bordure » sans plage fixe, base sans volume « wal »), avec le
# vrai deployer.sh. Reproduit la panne de la recette du 2026-12-28. Données fictives, projet et volumes propres, supprimés à la fin.
#   scripts/e02/exercice_mise_a_niveau.sh <image nouvelle> [image ancienne] [compose ancien]
# Prérequis : image localhost/nevarys-caddy construite, ports 18080 et 18443 libres.
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
NOUVELLE="${1:?image nouvelle}"; ANCIENNE="${2:-$NOUVELLE}"; COMPOSE_ANCIEN="${3:-}"
T="$(mktemp -d)"; chmod 755 "$T"; mkdir -p "$T"/{etc,etat,application,sauvegardes,export}; chmod 755 "$T"/{etat,application}
export NEVARYS_PROJET=nevarys-man NEVARYS_CONFIG="$T/etc" NEVARYS_ETAT="$T/etat" NEVARYS_APPLICATION="$T/application"
export NEVARYS_SAUVEGARDES="$T/sauvegardes" NEVARYS_SAUVEGARDE_DESTINATION="$T/export" NEVARYS_AUTORISER_TAG=1
# Ports propres à la répétition ; les contrôles de deployer.sh visent toujours « https://hôte », redirigés vers ce port.
export NEVARYS_PORT_HTTP=18080 NEVARYS_PORT_HTTPS=18443 NEVARYS_CURL_OPTS="--connect-to ::127.0.0.1:18443"
alea() { python3 -c 'import secrets; print(secrets.token_hex(32))'; }
B=boutique.man.test; W=atelier.man.test; MDP=$(alea); JETON=$(alea); CASSEE=nevarys-man-cassee
printf 'POSTGRES_DB=nevarys\nPOSTGRES_USER=nevarys\nPOSTGRES_PASSWORD=%s\n' "$MDP" > "$T/etc/db.env"
{ echo NEVARYS_ENV=recette; echo "DJANGO_SECRET_KEY=$(alea)"; echo "NEVARYS_CLE_LIMITES=$(alea)x-Y_9qZ"; echo NEVARYS_EPOQUE_LIMITES=1
  echo NEVARYS_BEAUTY_HOST=$B; echo NEVARYS_WORKSHOP_HOST=$W; echo "DATABASE_URL=postgres://nevarys:$MDP@db:5432/nevarys"
  echo NEVARYS_PAIEMENT_ADAPTATEUR=simule; echo NEVARYS_MFA_OBLIGATOIRE=0; } > "$T/etc/web.env"
{ echo "NEVARYS_BEAUTY_HOST=$B"; echo "NEVARYS_WORKSHOP_HOST=$W"; echo NEVARYS_TLS_MODE=internal
  echo "NEVARYS_JETON_CONTROLE=$JETON"; echo NEVARYS_ACCES=ouvert; echo "IMAGE=$ANCIENNE"; } > "$T/etc/compose.env"
fichiers=(-f deploy/compose.prod.yml)
if [ -n "$COMPOSE_ANCIEN" ]; then
  printf 'services:\n  caddy: {ports: !override ["18080:80", "18443:443", "18443:443/udp"]}\n' > "$T/ports.yml"
  fichiers=(-f "$COMPOSE_ANCIEN" -f "$T/ports.yml")
else
  cat > "$T/ancien.yml" <<'Y'
services:
  caddy: {networks: !override {bordure: {}}}
  db: {volumes: !override ["pgdata:/var/lib/postgresql/data"]}
networks:
  bordure: !override {}
Y
  fichiers+=(-f "$T/ancien.yml")
fi
ancien() { docker compose -p "$NEVARYS_PROJET" "${fichiers[@]}" --env-file "$T/etc/compose.env" "$@"; }
actuel() { docker compose -p "$NEVARYS_PROJET" -f deploy/compose.prod.yml --env-file "$T/etc/compose.env" "$@"; }
fin() { actuel down -v --remove-orphans >/dev/null 2>&1 || true; docker image rm "$CASSEE" >/dev/null 2>&1 || true; rm -rf "$T"; }
trap fin EXIT
OK=0; KO=0
verif() { if [ "$2" = "$3" ]; then OK=$((OK+1)); echo "OK    $1 ($2)"; else KO=$((KO+1)); echo "ÉCHEC $1 : obtenu « $2 », attendu « $3 »"; fi; }
http() { curl --noproxy '*' -sk -o /dev/null -w '%{http_code}' --max-time 15 --connect-to "::127.0.0.1:18443" "https://$B/" || true; }
produits() { docker exec "$NEVARYS_PROJET-db-1" psql -U nevarys -d nevarys -Atc 'select count(*) from catalog_produit' 2>/dev/null || echo base-arretee; }
plage() { docker network inspect "${NEVARYS_PROJET}_bordure" -f '{{range .IPAM.Config}}{{.Subnet}}{{end}}' 2>/dev/null || echo absent; }
sains() { docker ps --filter "name=^$NEVARYS_PROJET-" --filter health=healthy -q | wc -l; }
essai() { if deploy/scripts/deployer.sh "$1" --sauvegarde >"$T/$2.log" 2>&1; then echo réussie; else echo refusée; fi; }

ancien up -d --wait db >"$T/ancien.log" 2>&1
ancien run --rm --no-deps -T web python manage.py migrate --noinput -v0
ancien run --rm --no-deps -T web python manage.py nevarys_seed_demo >/dev/null
ancien up -d --no-build --wait >>"$T/ancien.log" 2>&1 || { tail -20 "$T/ancien.log"; exit 1; }
AVANT=$(produits)
verif "pile ancienne en service" "$(http)/$(sains)" 200/4
verif "pile ancienne sans plage fixe" "$([ "$(plage)" = 10.89.17.0/24 ] && echo fixe || echo libre)" libre

echo "— Release défectueuse : la recette reste en service"
docker build -q -t "$CASSEE" - >/dev/null <<D
FROM $NOUVELLE
USER root
RUN rm manage.py
D
verif "release défectueuse" "$(essai "$CASSEE" cassee)" refusée
verif "service rétabli avec l'image précédente" "$(http)/$(sains)" 200/4
verif "image courante inchangée" "$(sed -n 's/^IMAGE=//p' "$T/etc/compose.env")" "$ANCIENNE"
verif "données conservées" "$(produits)" "$AVANT"

echo "— Release normale"
r=$(essai "$NOUVELLE" bonne); [ "$r" = réussie ] || tail -25 "$T/bonne.log"
verif "release" "$r" réussie
verif "service" "$(http)/$(sains)" 200/4
verif "plage fixe appliquée" "$(plage)" 10.89.17.0/24
verif "données conservées" "$(produits)" "$AVANT"
verif "sauvegarde de la base et des médias" "$(find "$T/export" -name '*.dump' | grep -c . | sed 's/^[1-9].*/oui/')/$(find "$T/export" -name '*medias*.gz' | grep -c . | sed 's/^[1-9].*/oui/')" oui/oui

echo "— Seconde release identique : ni base ni réseau recréés"
AVANT_ID="$(docker inspect -f '{{.Id}}' "$NEVARYS_PROJET-db-1") $(docker network inspect -f '{{.Id}}' "${NEVARYS_PROJET}_bordure")"
verif "release" "$(essai "$NOUVELLE" seconde)" réussie
verif "base et réseau inchangés" "$([ "$AVANT_ID" = "$(docker inspect -f '{{.Id}}' "$NEVARYS_PROJET-db-1") $(docker network inspect -f '{{.Id}}' "${NEVARYS_PROJET}_bordure")" ] && echo oui || echo non)" oui
echo "BILAN : $OK OK, $KO échec(s)"
[ $KO = 0 ]
