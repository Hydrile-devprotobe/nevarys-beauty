#!/usr/bin/env bash
# P03 V02 C05 — exercice LOCAL des pannes de l'archivage des journaux PostgreSQL et de la sauvegarde des médias :
# compose.prod.yml, scripts d'exploitation réels, données FICTIVES, clés de chiffrement éphémères. Aucun accès extérieur.
#   scripts/e02/exercice_journaux.sh <image applicative>
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
IMAGE_TEST="${1:?image applicative}"
T="$(mktemp -d)"; PROJET=nevarys-e02j
export NEVARYS_CONFIG="$T/etc" NEVARYS_ETAT="$T/etat" NEVARYS_APPLICATION="$T/application" NEVARYS_PROJET=$PROJET
export NEVARYS_SAUVEGARDES="$T/sauvegardes" NEVARYS_SAUVEGARDE_DESTINATION="$T/export"
export NEVARYS_SAUVEGARDE_GNUPGHOME="$T/gpg" TMPDIR="$T/tmp"
mkdir -p "$T"/{etc,etat,application,gpg,gpg-b,gpg-vide,tmp}; chmod 755 "$T"; chmod 700 "$T"/gpg*
alea() { python3 -c 'import secrets; print(secrets.token_hex(32))'; }
MDP=$(alea)
printf 'POSTGRES_DB=nevarys\nPOSTGRES_USER=nevarys\nPOSTGRES_PASSWORD=%s\n' "$MDP" > "$T/etc/db.env"
{ echo NEVARYS_ENV=recette; echo "DJANGO_SECRET_KEY=$(alea)"; echo "NEVARYS_CLE_LIMITES=$(alea)x-Y_9qZ"
  echo NEVARYS_BEAUTY_HOST=a.e02.test; echo NEVARYS_WORKSHOP_HOST=b.e02.test
  echo "DATABASE_URL=postgres://nevarys:$MDP@db:5432/nevarys"; echo NEVARYS_PAIEMENT_ADAPTATEUR=simule; } > "$T/etc/web.env"
{ echo NEVARYS_BEAUTY_HOST=a.e02.test; echo NEVARYS_WORKSHOP_HOST=b.e02.test; echo "NEVARYS_JETON_CONTROLE=$(alea)"
  echo "IMAGE=$IMAGE_TEST"; echo "NEVARYS_SAUVEGARDE_CLE_GPG=$T/a.pub"; } > "$T/etc/compose.env"
cle() { gpg --homedir "$1" --batch --quiet --passphrase '' --quick-generate-key "$2@e02.test" default default never 2>/dev/null
        gpg --homedir "$1" --armor --export "$2@e02.test" > "$T/$2.pub"; }
cle "$T/gpg" a; cle "$T/gpg-b" b

dc() { docker compose -p $PROJET -f deploy/compose.prod.yml --env-file "$T/etc/compose.env" "$@"; }
psql_src() { dc exec -T db psql -U nevarys -d nevarys -v ON_ERROR_STOP=1 -At -F '|' "$@"; }
OK=0; KO=0; CREES=()
verif() { if [ "$2" = "$3" ]; then OK=$((OK+1)); echo "OK    $1 ($2)"; else KO=$((KO+1)); echo "ÉCHEC $1 : obtenu « $2 », attendu « $3 »"; fi; }
reussit() { if "$@" >"$T/dernier.log" 2>&1; then echo oui; else echo non; fi; }
fin() {
  for p in "${CREES[@]}"; do
    docker rm -f "$p-db" >/dev/null 2>&1 || true
    docker volume rm "${p}_pgdata" >/dev/null 2>&1 || true
    docker network rm "${p}_isole" >/dev/null 2>&1 || true
  done
  dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker volume rm "${PROJET}_wal" >/dev/null 2>&1 || true
  rm -rf "$T"
}
trap fin EXIT

# Un marqueur dans un journal clos puis archivé : chaque appel produit un journal de plus.
marquer() {
  local nom
  nom="$(psql_src -c "insert into marqueur default values" -c 'select pg_walfile_name(pg_current_wal_lsn())' | tail -1)"
  psql_src -c 'select pg_switch_wal()' >/dev/null
  attendre_archive "$nom"
}
attendre_archive() {
  for _ in $(seq 1 90); do
    [ "$(psql_src -c "select coalesce(last_archived_wal, '') >= '$1' from pg_stat_archiver")" = t ] && return 0
    sleep 1
  done
  return 1
}
# Ce qu'une restauration laisse derrière elle (conteneurs, volumes, réseaux) : après un refus, une copie de la base
# ne doit pas rester sur la machine.
ressources() { { docker ps -a --format '{{.Names}}'; docker volume ls -q; docker network ls --format '{{.Name}}'; } | grep "^$1-[0-9]" | sort; }
# restaurer <base> <dossier des journaux> [instant] : « marqueurs retrouvés » ou « refusé » (RESTES : ressources laissées)
restaurer() {
  sleep 1
  local avant; avant="$(ressources nevarys-instant || true)"
  if ! deploy/scripts/restaurer-instant.sh "$1" "$2" ${3:+"$3"} >"$T/instant.log" 2>&1; then
    local restes r; restes="$(comm -13 <(printf '%s\n' "$avant") <(ressources nevarys-instant || true) | grep . || true)"
    RESTES="$(grep -c . <<<"$restes" || true)"
    # Si le script sous test a mal nettoyé, « fin » efface ce que CET essai a créé, et rien d'autre.
    while read -r r; do [[ "$r" == *-db ]] && CREES+=("${r%-db}"); done <<<"$restes"
    R=refusé; return 0
  fi
  local i; i="$(sed -n 's/.*docker rm -f \(nevarys-instant-[0-9]*\)-db .*/\1/p' "$T/instant.log" | head -1)"
  CREES+=("$i")
  R="$(docker exec "$i-db" psql -U nevarys -d nevarys -Atc 'select count(*) from marqueur')"
  docker rm -f "$i-db" >/dev/null
}
motif() { grep -o "$1" "$T/instant.log" | head -1; }

# Volume des journaux borné à 48 Mio (mémoire), pour le saturer réellement sans remplir le disque de la machine.
docker volume create --driver local --opt type=tmpfs --opt device=tmpfs --opt o=size=48m,uid=70,gid=70,mode=0700 \
  "${PROJET}_wal" >/dev/null
echo "— Archivage activé, sauvegarde de base chiffrée, quatre journaux"
dc up -d --wait db >/dev/null 2>&1
dc run --rm -T web python manage.py migrate --noinput -v0 >/dev/null 2>&1
psql_src -c 'create table marqueur (a timestamptz not null default clock_timestamp())' >/dev/null
verif "archivage-wal.sh activer" "$(reussit deploy/scripts/archivage-wal.sh activer)" oui
verif "sauvegarder-base.sh" "$(reussit deploy/scripts/sauvegarder-base.sh)" oui
BASE="$(find "$T/export" -maxdepth 1 -name 'nevarys-base-*.gpg' | head -1)"
for _ in 1 2 3 4; do marquer; done
verif "expedier-wal.sh" "$(reussit deploy/scripts/expedier-wal.sh)" oui
restaurer "$BASE" "$T/export/wal"; verif "restauration complète : marqueurs" "$R" 4
restaurer "$BASE" "$T/export/wal" "2100-01-01 00:00:00+00"
verif "instant postérieur au dernier journal : restauration refusée" "$R" refusé
verif "… avec un motif explicite" "$(motif 'postérieur au dernier journal')" "postérieur au dernier journal"
verif "… sans laisser de copie de la base (conteneur, volume, réseau)" "${RESTES:-?}" 0

echo "— Journal manquant, journal corrompu"
segments() { find "$1" -name '????????????????????????.gz.gpg' | sort; }
cp -r "$T/export/wal" "$T/trou"; rm "$(segments "$T/trou" | tail -2 | head -1)"
restaurer "$BASE" "$T/trou"; verif "journal manquant au milieu : restauration refusée" "$R" refusé
verif "… avec un motif explicite" "$(motif manquant)" manquant
cp -r "$T/export/wal" "$T/corrompu"; f="$(segments "$T/corrompu" | tail -2 | head -1)"
printf 'x%.0s' $(seq 64) | dd of="$f" bs=1 seek=200 conv=notrunc 2>/dev/null
restaurer "$BASE" "$T/corrompu"; verif "journal corrompu : restauration refusée" "$R" refusé

# Sans chiffrement (facultatif en recette), seul le contrôle du fichier compressé protège.
mkdir -p "$T/clair"
for f in $(segments "$T/export/wal"); do gpg --homedir "$T/gpg" --batch --quiet --output "$T/clair/$(basename "${f%.gpg}")" --decrypt "$f" 2>/dev/null; done
f="$(find "$T/clair" -name '????????????????????????.gz' | sort | tail -2 | head -1)"
printf 'x%.0s' $(seq 64) | dd of="$f" bs=1 seek=200 conv=notrunc 2>/dev/null
restaurer "$BASE" "$T/clair"; verif "journal en clair corrompu : restauration refusée" "$R" refusé

echo "— Mauvaise clé, rotation de clé"
R="$(NEVARYS_SAUVEGARDE_GNUPGHOME="$T/gpg-vide" reussit deploy/scripts/restaurer-instant.sh "$BASE" "$T/export/wal")"
verif "sans la clé privée : restauration refusée" "$R" non
sed -i "s|^NEVARYS_SAUVEGARDE_CLE_GPG=.*|NEVARYS_SAUVEGARDE_CLE_GPG=$T/b.pub|" "$T/etc/compose.env"
verif "nouvelle clé publique : sauvegarde de base" "$(reussit deploy/scripts/sauvegarder-base.sh)" oui
BASE_B="$(find "$T/export" -maxdepth 1 -name 'nevarys-base-*.gpg' -newer "$BASE" | head -1)"
verif "l'ancienne clé seule ne lit pas la nouvelle sauvegarde" "$(reussit deploy/scripts/restaurer-instant.sh "$BASE_B" "$T/export/wal")" non
gpg --homedir "$T/gpg-b" --armor --export-secret-keys b@e02.test 2>/dev/null | gpg --homedir "$T/gpg" --batch --quiet --import 2>/dev/null
marquer
verif "expedier-wal.sh (nouvelle clé)" "$(reussit deploy/scripts/expedier-wal.sh)" oui
restaurer "$BASE" "$T/export/wal"; verif "trousseau avec les deux clés : ancienne base et tous les journaux" "$R" 5

echo "— Reprise après plantage : un journal déjà copié est présenté de nouveau à l'archivage"
marquer
dernier="$(dc exec -T db sh -c 'ls /var/lib/postgresql/wal' | sed -n 's/^\([0-9A-F]\{24\}\)\.gz$/\1/p' | sort | tail -1)"
dc exec -T -u postgres db mv "/var/lib/postgresql/data/pg_wal/archive_status/$dernier.done" "/var/lib/postgresql/data/pg_wal/archive_status/$dernier.ready"
psql_src -c 'select pg_stat_reset_shared($$archiver$$)' >/dev/null
if marquer; then r=oui; else r=non; fi
verif "l'archivage continue" "$r" oui
verif "aucun échec d'archivage" "$(psql_src -c 'select failed_count from pg_stat_archiver')" 0

echo "— Panne de la destination puis reprise"
verif "expedier-wal.sh" "$(reussit deploy/scripts/expedier-wal.sh)" oui
marquer; marquer
: > "$T/panne"
verif "destination inaccessible : l'expédition échoue" "$(NEVARYS_SAUVEGARDE_DESTINATION="$T/panne" reussit deploy/scripts/expedier-wal.sh)" non
verif "… et les journaux restent sur la machine" "$([ "$(dc exec -T db sh -c 'ls /var/lib/postgresql/wal/*.gz | wc -l')" -ge 2 ] && echo oui || echo non)" oui
verif "écriture interrompue (simulée) : l'expédition échoue" "$( (ulimit -f 1; reussit deploy/scripts/expedier-wal.sh) )" non
verif "reprise : expédition" "$(reussit deploy/scripts/expedier-wal.sh)" oui
restaurer "$BASE" "$T/export/wal"; verif "après reprise : aucun marqueur perdu" "$R" 9

echo "— Droits du volume des journaux retirés puis rétablis"
dc exec -T -u root db sh -c 'chown root:root /var/lib/postgresql/wal && chmod 500 /var/lib/postgresql/wal'
psql_src -c 'insert into marqueur default values' -c 'select pg_switch_wal()' >/dev/null
for _ in $(seq 1 60); do [ "$(psql_src -c 'select failed_count > 0 from pg_stat_archiver')" = t ] && break; sleep 1; done
verif "l'archivage signale l'échec" "$(psql_src -c 'select failed_count > 0 from pg_stat_archiver')" t
reussit deploy/scripts/expedier-wal.sh >/dev/null
verif "expedier-wal.sh alerte" "$(grep -c 'ALERTE : archivage' "$T/dernier.log")" 1
dc exec -T -u root db sh -c 'chown postgres:postgres /var/lib/postgresql/wal && chmod 700 /var/lib/postgresql/wal'
if marquer; then r=oui; else r=non; fi
verif "droits rétablis : l'archivage rattrape" "$r" oui
verif "expedier-wal.sh" "$(reussit deploy/scripts/expedier-wal.sh)" oui
restaurer "$BASE" "$T/export/wal"; verif "après reprise : aucun marqueur perdu" "$R" 11

echo "— Volume des journaux saturé puis libéré"
dc exec -T -u root db sh -c 'dd if=/dev/zero of=/var/lib/postgresql/wal/remplissage bs=1M 2>/dev/null; true'
verif "volume réellement plein (Mio libres)" "$(dc exec -T db df -m /var/lib/postgresql/wal | awk 'NR==2 {print $4}')" 0
psql_src -c 'select pg_stat_reset_shared($$archiver$$)' >/dev/null
psql_src -c 'insert into marqueur default values' -c 'select pg_switch_wal()' >/dev/null
for _ in $(seq 1 60); do [ "$(psql_src -c 'select failed_count > 0 from pg_stat_archiver')" = t ] && break; sleep 1; done
verif "l'archivage signale l'échec" "$(psql_src -c 'select failed_count > 0 from pg_stat_archiver')" t
reussit deploy/scripts/expedier-wal.sh >/dev/null
verif "expedier-wal.sh alerte" "$(grep -c 'ALERTE : archivage' "$T/dernier.log")" 1
verif "la base continue de servir" "$(psql_src -c 'select 1')" 1
dc exec -T -u root db rm -f /var/lib/postgresql/wal/remplissage
if marquer; then r=oui; else r=non; fi
verif "place rendue : l'archivage rattrape" "$r" oui
verif "expedier-wal.sh" "$(reussit deploy/scripts/expedier-wal.sh)" oui
restaurer "$BASE" "$T/export/wal"; verif "après saturation : aucun marqueur perdu" "$R" 13

echo "— Rétention : les journaux antérieurs à la plus ancienne base conservée sont purgés"
vieux="$T/export/wal/000000010000000000000000.gz.gpg"; historique="$T/export/wal/00000002.history.gz.gpg"
touch -d '40 days ago' "$vieux" "$historique"
recents=$(find "$T/export/wal" -type f -mtime -1 | wc -l)
verif "sauvegarder-base.sh" "$(reussit deploy/scripts/sauvegarder-base.sh)" oui
verif "journal de 40 jours purgé" "$([ -e "$vieux" ] && echo présent || echo purgé)" purgé
verif "historique de chronologie conservé" "$([ -e "$historique" ] && echo présent || echo purgé)" présent
verif "journaux récents conservés" "$(find "$T/export/wal" -type f -mtime -1 | wc -l)" "$recents"

echo "— Chiffrement exigé (NEVARYS_CHIFFREMENT_REQUIS=1) sans clé publique"
cp "$T/etc/compose.env" "$T/compose.sauf"
sed -i "s|^NEVARYS_SAUVEGARDE_CLE_GPG=.*|NEVARYS_SAUVEGARDE_CLE_GPG=|" "$T/etc/compose.env"
echo NEVARYS_CHIFFREMENT_REQUIS=1 >> "$T/etc/compose.env"
avant=$(find "$T/export" -type f | wc -l)
verif "sauvegarder.sh refuse" "$(reussit deploy/scripts/sauvegarder.sh)" non
verif "… pour le bon motif" "$(grep -c 'chiffrement exigé' "$T/dernier.log")" 1
verif "sauvegarder-base.sh refuse" "$(reussit deploy/scripts/sauvegarder-base.sh)" non
verif "rien n'est transmis" "$(find "$T/export" -type f | wc -l)" "$avant"
verif "aucun export en clair sur la machine" "$(find "$NEVARYS_SAUVEGARDES" "$TMPDIR" -type f \( -name '*.tar.gz' -o -name '*.dump' -o -name '*.partiel' \) | wc -l)" 0
cp "$T/compose.sauf" "$T/etc/compose.env"

echo "— Archivage exigé (NEVARYS_ARCHIVAGE_REQUIS=1) mais désactivé"
echo NEVARYS_ARCHIVAGE_REQUIS=1 >> "$T/etc/compose.env"
verif "archivage-wal.sh desactiver" "$(reussit deploy/scripts/archivage-wal.sh desactiver)" oui
verif "expedier-wal.sh échoue au lieu de se taire" "$(reussit deploy/scripts/expedier-wal.sh)" non
reussit deploy/scripts/etat-vm.sh >/dev/null
verif "etat-vm.sh alerte" "$(grep -c 'ALERTE : archivage des journaux requis' "$T/dernier.log")" 1

echo "— Médias (adaptateur local)"
dc run --rm -T --no-deps web sh -c 'mkdir -p /data/medias/essai && head -c 4096 /dev/urandom > /data/medias/essai/prive.bin && head -c 2048 /dev/urandom > /data/medias-public/public.bin' >/dev/null 2>&1
somme() { dc run --rm -T --no-deps web sh -c 'cd /data && find medias medias-public -type f -exec sha256sum {} + | sort -k2' 2>/dev/null; }
somme > "$T/medias.source"
verif "sauvegarder.sh" "$(reussit deploy/scripts/sauvegarder.sh)" oui
M="$(find "$T/export" -maxdepth 1 -name 'nevarys-medias-*.tar.gz.gpg' | head -1)"
verif "médias exportés chiffrés" "$([ -n "$M" ] && echo oui || echo non)" oui
: > "$T/medias.restaure"
if [ -n "$M" ]; then
  verif "empreinte conforme au manifeste" "$(sha256sum "$M" | cut -d' ' -f1)" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$M.json")"
  # Restauration telle que documentée dans RUNBOOK.md § 9, après perte des fichiers.
  dc run --rm -T --no-deps web sh -c 'rm -rf /data/medias/essai /data/medias-public/public.bin' >/dev/null 2>&1
  gpg --homedir "$T/gpg" --batch --quiet --decrypt "$M" 2>/dev/null | dc run --rm -T --no-deps web tar -C /data -xzf - >/dev/null 2>&1
  somme > "$T/medias.restaure"
fi
verif "médias restaurés identiques (fichiers)" "$(diff "$T/medias.source" "$T/medias.restaure" | grep -c '^[<>]' || true)" 0
verif "aucun export en clair" "$(find "$T/export" "$NEVARYS_SAUVEGARDES" "$TMPDIR" -name '*.tar.gz' -o -name '*.dump' | wc -l)" 0

echo "— Restauration d'export en échec (image de vérification introuvable, après chargement de la base)"
D="$(find "$T/export" -maxdepth 1 -name 'nevarys-*.dump.gpg' | head -1)"
avant="$(ressources nevarys-restauration || true)"
verif "restaurer.sh échoue" "$(reussit deploy/scripts/restaurer.sh "$D" --image localhost/nevarys:image-absente)" non
verif "… après avoir chargé la base" "$(grep -c 'pg_restore terminé' "$T/dernier.log")" 1
restes="$(comm -13 <(printf '%s\n' "$avant") <(ressources nevarys-restauration || true) | grep . || true)"
while read -r r; do [[ "$r" == *-db ]] && CREES+=("${r%-db}"); done <<<"$restes"
verif "… sans laisser de copie de la base (conteneur, volume, réseau)" "$(grep -c . <<<"$restes" || true)" 0
echo "BILAN : $OK OK, $KO échec(s)"
[ $KO = 0 ]
