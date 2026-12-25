#!/usr/bin/env bash
# E02-M — exercice LOCAL de restauration et d'incidents : compose.prod.yml, PostgreSQL 17, image runtime, scripts
# d'exploitation réels, données FICTIVES, clé de chiffrement éphémère. Aucun déploiement, aucun accès extérieur.
#   scripts/e02/exercice_restauration.sh <image> [durée de la phase « à un instant » en secondes, 0 pour l'omettre]
# La phase « à un instant » dure au moins 850 s et passe quatre commandes. Journaux archivés au plus toutes les 300 s et
# expédiés à 270 et 570 s : la copie externe couvre environ les 300 premières secondes. Instants 100, 180 et 240 s
# restaurés ; instant 700 s, postérieur au dernier journal expédié, refusé. La perte mesurée reste ≤ 900 s.
# Tout ce que le script crée est supprimé à la fin (sauf GARDER=1).
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
IMAGE_TEST="${1:?image à tester}"; DUREE="${2:-860}"
# Cadence réelle (timer de 300 s), calée sur le PIRE cas : une expédition juste avant la clôture d'un journal (270 s),
# destruction juste avant la troisième (860 s). Perte théorique maximale : 10 min.
T="$(mktemp -d)"; PROJET=nevarys-e02m
export NEVARYS_CONFIG="$T/etc" NEVARYS_ETAT="$T/etat" NEVARYS_APPLICATION="$T/application" NEVARYS_PROJET=$PROJET
export NEVARYS_SAUVEGARDES="$T/sauvegardes" NEVARYS_SAUVEGARDE_DESTINATION="$T/export"
export NEVARYS_SAUVEGARDE_GNUPGHOME="$T/gpg"
export TMPDIR="$T/tmp"   # les scripts d'exploitation y créent leurs dossiers : on y cherche les fichiers en clair oubliés
mkdir -p "$T"/{etc,etat,application,gpg,tmp}; chmod 755 "$T" "$T/etat" "$T/application"; chmod 700 "$T/gpg"
alea() { python3 -c 'import secrets; print(secrets.token_hex(32))'; }
B=boutique.e02.test; W=atelier.e02.test; MDP=$(alea)
printf 'POSTGRES_DB=nevarys\nPOSTGRES_USER=nevarys\nPOSTGRES_PASSWORD=%s\n' "$MDP" > "$T/etc/db.env"
{ echo NEVARYS_ENV=recette; echo "DJANGO_SECRET_KEY=$(alea)"; echo "NEVARYS_CLE_LIMITES=$(alea)x-Y_9qZ"
  echo NEVARYS_EPOQUE_LIMITES=1; echo NEVARYS_BEAUTY_HOST=$B; echo NEVARYS_WORKSHOP_HOST=$W
  echo "DATABASE_URL=postgres://nevarys:$MDP@db:5432/nevarys"; echo NEVARYS_PAIEMENT_ADAPTATEUR=simule
  echo NEVARYS_MFA_OBLIGATOIRE=1; echo NEVARYS_PROXIES_APPROUVES=10.89.17.10; } > "$T/etc/web.env"
{ echo "NEVARYS_BEAUTY_HOST=$B"; echo "NEVARYS_WORKSHOP_HOST=$W"; echo "NEVARYS_JETON_CONTROLE=$(alea)"
  echo "IMAGE=$IMAGE_TEST"; echo "NEVARYS_SAUVEGARDE_CLE_GPG=$T/cle.pub"; } > "$T/etc/compose.env"
gpg --homedir "$T/gpg" --batch --quiet --passphrase '' --quick-generate-key 'exercice@nevarys.test' default default never
gpg --homedir "$T/gpg" --armor --export > "$T/cle.pub"

dc() { docker compose -p $PROJET -f deploy/compose.prod.yml --env-file "$T/etc/compose.env" "$@"; }
psql_src() { dc exec -T db psql -U nevarys -d nevarys -v ON_ERROR_STOP=1 -At -F '|' "$@"; }
psql_de() { local c=$1; shift; docker exec -i "$c" psql -U nevarys -d nevarys -v ON_ERROR_STOP=1 -At -F '|' "$@"; }
empreinte_src() { psql_src -f - < deploy/scripts/empreinte.sql; }
sonde() { local reseau=$1; shift; docker run --rm --network "$reseau" -v "$PWD/scripts/e02/sonde_application.py:/s.py:ro" --entrypoint python "$IMAGE_TEST" /s.py "$@"; }
pret() { dc exec -T web python -c "import urllib.request as u, urllib.error as e
try: print(u.urlopen(u.Request('http://127.0.0.1:8000/readyz', headers={'Host': 'localhost'}), timeout=5).status)
except e.HTTPError as x: print(x.code)" 2>/dev/null || echo injoignable; }

OK=0; KO=0; CREES=()
verif() { if [ "$2" = "$3" ]; then OK=$((OK+1)); echo "OK    $1 ($2)"; else KO=$((KO+1)); echo "ÉCHEC $1 : obtenu « $2 », attendu « $3 »"; fi; }
reussit() { if "$@" >"$T/dernier.log" 2>&1; then echo oui; else echo non; fi; }
fin() {
  [ -z "${GARDER:-}" ] || { echo "conservé : $T"; return; }
  docker rm -f "$PROJET-restaure-web" "$PROJET-instant-web" >/dev/null 2>&1 || true
  for p in "${CREES[@]}"; do
    docker rm -f "$p-db" >/dev/null 2>&1 || true
    docker volume rm "${p}_pgdata" >/dev/null 2>&1 || true
    docker network rm "${p}_isole" >/dev/null 2>&1 || true
  done
  dc down -v --remove-orphans >/dev/null 2>&1 || true
  rm -rf "$T"
}
trap fin EXIT

echo "— Base neuve, données fictives"
dc up -d --wait db >/dev/null 2>&1
dc run --rm -T web python manage.py migrate --noinput -v0
dc run --rm -T -e NEVARYS_ENV=demo -e NEVARYS_AFFILIE_CANAL=simule web python manage.py shell < scripts/e02/donnees_fictives.py | tail -1
verif "archivage des journaux désactivé par défaut" "$(psql_src -c 'show archive_mode')" off

echo "— Sauvegarde chiffrée puis restauration isolée"
empreinte_src > "$T/source.txt"
debut=$(date +%s%N); verif "sauvegarder.sh (chiffrée)" "$(reussit deploy/scripts/sauvegarder.sh)" oui
echo "      durée de sauvegarde : $(( ($(date +%s%N) - debut) / 1000000 )) ms"
DUMP="$(find "$T/export" -maxdepth 1 -name 'nevarys-*.dump.gpg' | head -1)"
verif "aucun export en clair hors de la VM" "$(find "$T/export" -name '*.dump' | wc -l)" 0
verif "aucune donnée lisible dans l'export" "$(grep -ac 'cliente.exercice' "$DUMP" || true)" 0
verif "contrôle d'âge accepte l'export chiffré" "$(reussit deploy/scripts/verifier-sauvegarde.sh)" oui
debut=$(date +%s%N); verif "restaurer.sh (déchiffre, vérifie, restaure)" "$(reussit deploy/scripts/restaurer.sh "$DUMP" --image "$IMAGE_TEST")" oui
echo "      durée de restauration : $(( ($(date +%s%N) - debut) / 1000000 )) ms"
verif "restaurer.sh ne laisse aucun export déchiffré" "$(find "$TMPDIR" -name '*.dump' | wc -l)" 0
R="$(sed -n 's/.*docker stop \(nevarys-restauration-[0-9]*\)-db .*/\1/p' "$T/dernier.log" | head -1)"
CREES+=("$R")
psql_de "$R-db" -f - < deploy/scripts/empreinte.sql > "$T/restaure.txt"
verif "empreinte : nombre de tables et séquences comparées" "$([ "$(wc -l < "$T/source.txt")" -gt 100 ] && echo plus de 100 || wc -l < "$T/source.txt")" "plus de 100"
verif "base restaurée identique à la source (lignes et séquences)" "$(diff "$T/source.txt" "$T/restaure.txt" | grep -c '^[<>]' || true)" 0
grep -E '^(orders_commande|commissions_ligneecriture|operations_auditevent|retraits_demanderetrait)\|' "$T/restaure.txt" | cut -d'|' -f1,2 | sed 's/^/      lignes /'
refuse() { if psql_de "$R-db" -c "$1" >/dev/null 2>&1; then echo accepté; else echo refusé; fi; }
verif "base restaurée : modifier un événement d'audit" "$(refuse "update operations_auditevent set action = action")" refusé
verif "base restaurée : supprimer un événement d'audit" "$(refuse "delete from operations_auditevent")" refusé
verif "base restaurée : modifier une écriture du grand livre" "$(refuse "update commissions_ligneecriture set montant = montant")" refusé

echo "— Application sur la base restaurée (réseau isolé)"
MDP2=$(alea); psql_de "$R-db" -c "alter user nevarys password '$MDP2'" >/dev/null
sed "s|^DATABASE_URL=.*|DATABASE_URL=postgres://nevarys:$MDP2@$R-db:5432/nevarys|" "$T/etc/web.env" > "$T/restaure.env"
docker run -d --name "$PROJET-restaure-web" --network "${R}_isole" --env-file "$T/restaure.env" --read-only --tmpfs /tmp \
  "$IMAGE_TEST" gunicorn --config deploy/gunicorn.conf.py nevarys.wsgi >/dev/null
for _ in $(seq 1 60); do docker exec "$PROJET-restaure-web" python -c "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/readyz', headers={'Host': 'localhost'}), timeout=3)" >/dev/null 2>&1 && break; sleep 1; done
if sonde "${R}_isole" parcours "http://$PROJET-restaure-web:8000" "$B" "$W" > "$T/parcours.log" 2>&1; then p=oui; else p=non; fi
sed 's/^/      /' "$T/parcours.log"
verif "parcours HTTP essentiels" "$p" oui
achat="$(docker exec -i "$PROJET-restaure-web" python manage.py shell <<'PY' 2>/dev/null | tail -1
from catalog.models import Marche
from orders.models import Commande
from payments.tests.outils import passer_commande, prestataire_repond
commande, tentative = passer_commande(Marche.objects.get(code="CM"), telephone="+237699999999")
prestataire_repond(tentative, "complete")
print(Commande.objects.get(pk=commande.pk).statut_paiement)
PY
)"
verif "nouvelle commande payée (simulé) sur la base restaurée" "$achat" paye
verif "invariants financiers sur la base restaurée" "$(docker exec "$PROJET-restaure-web" python manage.py nevarys_controle_invariants 2>/dev/null | tail -1)" "écarts : 0"

echo "— Incident : secret applicatif compromis (rotation)"
dc up -d --wait web taches >/dev/null 2>&1
COOKIE="$(sonde "${PROJET}_bordure" connexion "http://web:8000" "$B")"
verif "session cliente ouverte" "$(sonde "${PROJET}_bordure" session "http://web:8000" "$B" "$COOKIE")" 200
debut=$(date +%s)
sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$(alea)|" "$T/etc/web.env"; dc up -d --wait web taches >/dev/null 2>&1
verif "après rotation : l'ancienne session est refusée" "$(sonde "${PROJET}_bordure" session "http://web:8000" "$B" "$COOKIE")" 302
verif "après rotation : application prête" "$(pret)" 200
echo "      rotation appliquée en $(( $(date +%s) - debut )) s"

echo "— Incident : base indisponible"
dc stop db >/dev/null 2>&1
verif "/readyz signale la base absente" "$(pret)" 503
deploy/scripts/etat-vm.sh > "$T/etat.log" 2>&1 || true
verif "etat-vm.sh écrit une alerte" "$([ "$(grep -c 'ALERTE' "$T/etat.log")" -gt 0 ] && echo oui || echo non)" oui
debut=$(date +%s); dc start db >/dev/null 2>&1
for _ in $(seq 1 60); do [ "$(pret)" = 200 ] && break; sleep 1; done
verif "reprise après redémarrage de la base" "$(pret)" 200
echo "      reprise en $(( $(date +%s) - debut )) s"

echo "— Incident : données altérées (compte compromis ou rançongiciel)"
dc stop web taches >/dev/null 2>&1
empreinte_src > "$T/sain.txt"
rm -f "$T"/export/nevarys-*.dump*
verif "sauvegarde avant incident" "$(reussit deploy/scripts/sauvegarder.sh)" oui
SAIN="$(find "$T/export" -maxdepth 1 -name 'nevarys-*.dump.gpg' | head -1)"
# Les contraintes de la base refusent déjà de modifier un total de commande : on altère des montants encaissés.
psql_src -c "update payments_tentativepaiement set montant = montant + 500 where id in (select id from payments_tentativepaiement where statut = 'reussie' order by cree_le limit 3)" >/dev/null
debut=$(date +%s%N)
detecte="$(dc run --rm -T web python manage.py nevarys_controle_invariants 2>/dev/null | tail -1 || true)"
verif "altération détectée par le contrôle des invariants" "$detecte" "écarts : 3"
echo "      détection en $(( ($(date +%s%N) - debut) / 1000000 )) ms après lancement du contrôle"
debut=$(date +%s%N)
gpg --homedir "$T/gpg" --batch --quiet --output "$T/sain.dump" --decrypt "$SAIN"
dc exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges --exit-on-error' < "$T/sain.dump"
echo "      remise en état (procédure RUNBOOK) en $(( ($(date +%s%N) - debut) / 1000000 )) ms"
empreinte_src > "$T/repare.txt"
verif "base remise à l'identique" "$(diff "$T/sain.txt" "$T/repare.txt" | grep -c '^[<>]' || true)" 0
rm -f "$T/sain.dump"

echo "— Alerte d'expédition des journaux"
verif "archivage-wal.sh activer" "$(reussit deploy/scripts/archivage-wal.sh activer)" oui
verif "expedier-wal.sh" "$(reussit deploy/scripts/expedier-wal.sh)" oui
alerte_wal() { deploy/scripts/etat-vm.sh > "$T/etat.log" 2>&1 || true; [ "$(grep -c 'ALERTE : journaux PostgreSQL non expédiés' "$T/etat.log")" -gt 0 ] && echo oui || echo non; }
verif "expédition récente : pas d'alerte" "$(alerte_wal)" non
touch -d '40 minutes ago' "$NEVARYS_ETAT/dernier-wal"
verif "aucune expédition depuis 40 min : alerte" "$(alerte_wal)" oui
verif "archivage-wal.sh desactiver" "$(reussit deploy/scripts/archivage-wal.sh desactiver)" oui
verif "archivage désactivé : plus d'alerte" "$(alerte_wal)" non

echo "— Alertes de sauvegarde"
touch -d '30 hours ago' "$T"/export/nevarys-*.dump.gpg
verif "sauvegarde de plus de 26 h : contrôle en échec" "$(reussit deploy/scripts/verifier-sauvegarde.sh)" non
verif "message d'échec explicite" "$([ "$(grep -c 'seuil 26' "$T/dernier.log")" -gt 0 ] && echo oui || echo non)" oui
verif "clé de chiffrement illisible : la sauvegarde échoue" "$(NEVARYS_SAUVEGARDE_CLE_GPG=/absente reussit deploy/scripts/sauvegarder.sh)" non
verif "aucun export en clair après cet échec (VM comprise)" "$(find "$T/export" "$NEVARYS_SAUVEGARDES" -name '*.dump' | wc -l)" 0

if [ "$DUREE" -gt 0 ]; then
  echo "— Restauration à un instant : archivage activé, destruction de la base après ${DUREE} s"
  dc up -d --wait web taches >/dev/null 2>&1
  verif "archivage-wal.sh activer" "$(reussit deploy/scripts/archivage-wal.sh activer)" oui
  verif "archivage actif" "$(psql_src -c 'show archive_mode')" on
  verif "application prête avec l'archivage" "$(pret)" 200
  verif "sauvegarder-base.sh (chiffrée)" "$(reussit deploy/scripts/sauvegarder-base.sh)" oui
  BASE="$(find "$T/export" -maxdepth 1 -name 'nevarys-base-*.tar.gz.gpg' | head -1)"
  psql_src -c 'create table exercice_marqueur (a timestamptz not null default clock_timestamp())' >/dev/null
  # Une commande payée (simulée) par l'application : des transactions métier avant et après chaque instant.
  commander() {
    dc exec -T web python manage.py shell <<PY 2>/dev/null | tail -1
from catalog.models import Marche
from payments.tests.outils import passer_commande, prestataire_repond
commande, tentative = passer_commande(Marche.objects.get(code="CM"), telephone="+2376990000$1")
prestataire_repond(tentative, "complete")
print("commande payée")
PY
  }
  depart=$(date +%s); prochaine=270; INSERES=0; COMMANDES=0; INSTANTS=(); ATTENDUS=()
  for_instant=(100 180 240 700); for_commande=(40 200 550 800)
  while [ $(( $(date +%s) - depart )) -lt "$DUREE" ]; do
    ecoule=$(( $(date +%s) - depart ))
    psql_src -c 'insert into exercice_marqueur default values' >/dev/null; INSERES=$((INSERES+1))
    if [ "${#for_commande[@]}" -gt 0 ] && [ "$ecoule" -ge "${for_commande[0]}" ]; then
      COMMANDES=$((COMMANDES+1)); verif "commande payée à ${ecoule} s" "$(commander "0$COMMANDES")" "commande payée"
      for_commande=("${for_commande[@]:1}")
    fi
    if [ "${#for_instant[@]}" -gt 0 ] && [ "$ecoule" -ge "${for_instant[0]}" ]; then
      ATTENDUS+=("$(psql_src -c 'select (select count(*) from exercice_marqueur), (select count(*) from orders_commande)')")
      INSTANTS+=("$(psql_src -c "select to_char(clock_timestamp() at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS.US') || '+00'")")
      for_instant=("${for_instant[@]:1}")
    fi
    if [ "$ecoule" -ge "$prochaine" ]; then
      verif "expedier-wal.sh à ${prochaine} s" "$(reussit deploy/scripts/expedier-wal.sh)" oui
      echo "      $(tail -1 "$T/dernier.log" | sed 's/.*journaux expédiés/journaux expédiés/')"
      prochaine=$(( prochaine + 300 ))
    fi
    sleep 10
  done
  sinistre="$(date -u +%s.%N)"; docker kill "$PROJET-db-1" >/dev/null
  echo "      base détruite après $INSERES marqueurs et $COMMANDES commandes"
  verif "journaux expédiés chiffrés" "$([ "$(find "$T/export/wal" -name '*.gz.gpg' | wc -l)" -gt 0 ] && echo oui || echo non)" oui
  verif "aucun journal en clair hors de la VM" "$(find "$T/export/wal" -type f ! -name '*.gpg' | wc -l)" 0

  RTO_PIRE=0
  restaurer_instant() { # restaurer_instant [instant] : base isolée « $I », invariants contrôlés, temps total en RTO
    local t0; t0=$(date +%s%N)
    deploy/scripts/restaurer-instant.sh "$BASE" "$T/export/wal" ${1:+"$1"} > "$T/instant.log" 2>&1 || { tail -5 "$T/instant.log" >&2; return 1; }
    I="$(sed -n 's/.*docker rm -f \(nevarys-instant-[0-9]*\)-db .*/\1/p' "$T/instant.log" | head -1)"
    CREES+=("$I")
    sed "s|@db:|@$I-db:|" "$T/etc/web.env" > "$T/instant.env"
    ECARTS="$(docker run --rm --network "${I}_isole" --env-file "$T/instant.env" "$IMAGE_TEST" \
      python manage.py nevarys_controle_invariants 2>/dev/null | tail -1 || true)"
    RTO=$(( ($(date +%s%N) - t0) / 1000000 ))
    [ "$RTO" -le "$RTO_PIRE" ] || RTO_PIRE=$RTO
    echo "      restauration et contrôle des invariants en $RTO ms"
  }
  restaurer_instant
  verif "restaurer-instant.sh ne laisse aucun fichier déchiffré" "$(find "$TMPDIR" -name '*.tar.gz' -o -name '*.gz' | wc -l)" 0
  IFS='|' read -r n dernier < <(psql_de "$I-db" -c 'select count(*), extract(epoch from max(a)) from exercice_marqueur')
  perte=$(python3 -c "print(round($sinistre - $dernier))")
  echo "      marqueurs retrouvés : $n / $INSERES ; perte mesurée : ${perte} s"
  verif "perte de données ≤ 15 min" "$([ "$perte" -le 900 ] && echo oui || echo non)" oui
  verif "invariants financiers après sinistre" "$ECARTS" "écarts : 0"
  # Temps de reprise : depuis la destruction jusqu'au service vérifié sur la base restaurée (pas seulement la base).
  docker run -d --name "$PROJET-instant-web" --network "${I}_isole" --env-file "$T/instant.env" --read-only --tmpfs /tmp \
    "$IMAGE_TEST" gunicorn --config deploy/gunicorn.conf.py nevarys.wsgi >/dev/null
  for _ in $(seq 1 60); do docker exec "$PROJET-instant-web" python -c "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/readyz', headers={'Host': 'localhost'}), timeout=3)" >/dev/null 2>&1 && break; sleep 1; done
  if sonde "${I}_isole" parcours "http://$PROJET-instant-web:8000" "$B" "$W" > "$T/parcours_instant.log" 2>&1; then p=oui; else p=non; fi
  RTO_SERVICE=$(python3 -c "import time; print(round(time.time() - $sinistre))")
  verif "parcours HTTP essentiels sur la base reprise" "$p" oui
  echo "      temps de reprise depuis la destruction jusqu'au service vérifié : ${RTO_SERVICE} s"
  verif "temps de reprise jusqu'au service ≤ 4 h" "$([ "$RTO_SERVICE" -le 14400 ] && echo oui || echo non)" oui
  docker rm -f "$PROJET-instant-web" "$I-db" >/dev/null
  for k in 0 1 2; do
    sleep 2
    restaurer_instant "${INSTANTS[$k]}"
    verif "instant $((k+1)) : marqueurs et commandes d'alors" "$(psql_de "$I-db" -c 'select (select count(*) from exercice_marqueur), (select count(*) from orders_commande)')" "${ATTENDUS[$k]}"
    verif "instant $((k+1)) : aucun marqueur postérieur" "$(psql_de "$I-db" -c "select count(*) from exercice_marqueur where a > '${INSTANTS[$k]}'")" 0
    verif "instant $((k+1)) : invariants financiers" "$ECARTS" "écarts : 0"
    docker rm -f "$I-db" >/dev/null
  done
  echo "      pire restauration de base avec contrôle des invariants : ${RTO_PIRE} ms"
  volumes() { docker volume ls -q | grep -c '^nevarys-instant-' || true; }
  avant=$(volumes)
  if deploy/scripts/restaurer-instant.sh "$BASE" "$T/export/wal" "${INSTANTS[3]}" > "$T/refus.log" 2>&1; then r=acceptée; else r=refusée; fi
  verif "instant 4, postérieur au dernier journal expédié : restauration" "$r" refusée
  verif "instant 4 : motif affiché" "$(grep -c 'postérieur au dernier journal disponible' "$T/refus.log" || true)" 1
  verif "instant 4 : aucun volume laissé" "$(( $(volumes) - avant ))" 0

  dc up -d --wait db >/dev/null 2>&1
  verif "archivage-wal.sh desactiver" "$(reussit deploy/scripts/archivage-wal.sh desactiver)" oui
  verif "archivage de nouveau désactivé" "$(psql_src -c 'show archive_mode')" off
fi
echo "BILAN : $OK OK, $KO échec(s)"
[ $KO = 0 ]
