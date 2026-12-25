#!/usr/bin/env bash
# P03 V02 C06 — exercice LOCAL des alertes : compose.prod.yml, etat-vm.sh et les scripts d'exploitation réels, données
# FICTIVES, destinataire FICTIF (les messages sont écrits dans un fichier). Aucun envoi réel, aucun accès extérieur.
#   scripts/e02/exercice_alertes.sh <image applicative>
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
IMAGE_TEST="${1:?image applicative}"
T="$(mktemp -d)"; PROJET=nevarys-e02a
export NEVARYS_CONFIG="$T/etc" NEVARYS_ETAT="$T/etat" NEVARYS_APPLICATION="$T/application" NEVARYS_PROJET=$PROJET
export NEVARYS_SAUVEGARDES="$T/sauvegardes" NEVARYS_SAUVEGARDE_DESTINATION="$T/export" TMPDIR="$T/tmp"
mkdir -p "$T"/{etc,etat,application,tmp}; chmod 755 "$T"
alea() { python3 -c 'import secrets; print(secrets.token_hex(32))'; }
B=boutique.e02.test; W=atelier.e02.test; MDP=$(alea)
printf 'POSTGRES_DB=nevarys\nPOSTGRES_USER=nevarys\nPOSTGRES_PASSWORD=%s\n' "$MDP" > "$T/etc/db.env"
{ echo NEVARYS_ENV=recette; echo "DJANGO_SECRET_KEY=$(alea)"; echo "NEVARYS_CLE_LIMITES=$(alea)x-Y_9qZ"
  echo NEVARYS_BEAUTY_HOST=$B; echo NEVARYS_WORKSHOP_HOST=$W; echo NEVARYS_MFA_OBLIGATOIRE=1
  echo "DATABASE_URL=postgres://nevarys:$MDP@db:5432/nevarys"; echo NEVARYS_PAIEMENT_ADAPTATEUR=simule
  echo NEVARYS_PROXIES_APPROUVES=10.89.27.10; } > "$T/etc/web.env"
BOITE="$T/boite.jsonl"; PANNE="$T/panne"
printf '#!/bin/sh\n[ ! -e "%s" ] || exit 1\ncat >> "%s"\necho >> "%s"\n' "$PANNE" "$BOITE" "$BOITE" > "$T/envoi.sh"
chmod 755 "$T/envoi.sh"
{ echo NEVARYS_BEAUTY_HOST=$B; echo NEVARYS_WORKSHOP_HOST=$W; echo "NEVARYS_JETON_CONTROLE=$(alea)"
  echo "IMAGE=$IMAGE_TEST"; echo NEVARYS_RESEAU_BORDURE=10.89.27.0/24; echo NEVARYS_ADRESSE_CADDY=10.89.27.10
  echo "NEVARYS_ALERTE_COMMANDE=$T/envoi.sh"; echo NEVARYS_ALERTE_DESTINATAIRE=astreinte-fictive
  echo NEVARYS_ALERTE_ESCALADE=direction-fictive; echo NEVARYS_SEUIL_VERROUILLAGES=1
  echo NEVARYS_SEUIL_ERREURS=1; } > "$T/etc/compose.env"

dc() { docker compose -p $PROJET -f deploy/compose.prod.yml --env-file "$T/etc/compose.env" "$@"; }
psql_src() { dc exec -T db psql -U nevarys -d nevarys -v ON_ERROR_STOP=1 -At "$@"; }
OK=0; KO=0
verif() { if [ "$2" = "$3" ]; then OK=$((OK+1)); echo "OK    $1 ($2)"; else KO=$((KO+1)); echo "ÉCHEC $1 : obtenu « $2 », attendu « $3 »"; fi; }
fin() { dc down -v --remove-orphans >/dev/null 2>&1 || true; rm -rf "$T"; }
trap fin EXIT
# recus CLE [TYPE] : nombre de messages reçus par le destinataire fictif
recus() {
  [ -e "$BOITE" ] || { echo 0; return; }
  python3 -I -c 'import json,sys; t=sys.argv[3] if len(sys.argv)>3 else None
print(sum(1 for l in open(sys.argv[1]) if l.strip() and (m:=json.loads(l))["cle"]==sys.argv[2] and (not t or m["type"]==t)))' \
    "$BOITE" "$@"
}
ouverte() { python3 -I deploy/scripts/alertes.py etat | python3 -I -c 'import json,sys
a=[x for x in json.load(sys.stdin) if x["cle"]==sys.argv[1]]
print("non" if not a else "en attente" if not a[0]["envoyee_le"] else "oui")' "$1"; }
etat() { deploy/scripts/etat-vm.sh > "$T/etat.log" 2>&1 || { tail -5 "$T/etat.log" >&2; return 1; }; }
pret() { for _ in $(seq 60); do dc exec -T web python -c "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/readyz', headers={'Host':'localhost'}), timeout=3)" >/dev/null 2>&1 && return 0; sleep 1; done; return 1; }
client() { docker run --rm -i --network "${PROJET}_bordure" -v "$PWD/scripts/e02:/s:ro" --entrypoint python "$IMAGE_TEST" -I - "$@"; }

echo "— Pile de recette, données fictives"
dc up -d --wait db >/dev/null 2>&1
dc run --rm -T web python manage.py migrate --noinput -v0 >/dev/null 2>&1
dc run --rm -T -e NEVARYS_ENV=demo -e NEVARYS_AFFILIE_CANAL=simule web python manage.py shell < scripts/e02/donnees_fictives.py >/dev/null
dc up -d --wait web taches >/dev/null 2>&1
pret
etat
verif "état sain : aucune alerte applicative" "$(recus metriques)$(recus erreurs)$(recus authentification)" 000

echo "— Paiement à vérifier, puis base arrêtée"
psql_src -c "update orders_commande set statut_paiement='a_verifier' where id in (select id from orders_commande limit 1)" >/dev/null
etat
verif "paiement à vérifier : alerte reçue" "$(recus paiements-a-verifier alerte)" 1
dc stop db >/dev/null 2>&1
t0=$(date +%s%N)
client "http://web:8000" "$B" <<'PY' >/dev/null || true
import sys
sys.path.insert(0, "/s")
from sonde_application import requete
requete(sys.argv[1], sys.argv[2], "/boutique/")
PY
etat
echo "      de l'incident à la réception : $(( ($(date +%s%N) - t0) / 1000000 )) ms (hors attente du minuteur, 5 min au plus)"
verif "base arrêtée : alerte critique reçue" "$(recus metriques alerte)" 1
verif "erreur applicative : alerte reçue" "$(recus erreurs alerte)" 1
verif "métriques absentes : l'alerte de paiement reste ouverte" "$(ouverte paiements-a-verifier)" oui
etat
verif "deuxième passage : aucun doublon" "$(recus metriques)$(recus erreurs)" 11

echo "— Reprise de la base"
dc start db >/dev/null 2>&1; pret
etat
verif "base revenue : résolution annoncée" "$(recus metriques resolution)" 1
verif "base revenue : alerte fermée" "$(ouverte metriques)" non

echo "— Blocage de connexion, canal d'envoi en panne puis rétabli"
touch "$PANNE"
client "http://web:8000" "$W" <<'PY' >/dev/null
import re, sys, urllib.parse
sys.path.insert(0, "/s")
from sonde_application import COOKIE_CSRF, requete
url, hote = sys.argv[1:]
_, page, cookies = requete(url, hote, "/comptes/connexion/")
jeton = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
for _ in range(6):
    corps = urllib.parse.urlencode({"csrfmiddlewaretoken": jeton, "username": "intrus@exemple.test", "password": "faux"})
    statut, _, _ = requete(url, hote, "/comptes/connexion/", "POST", corps, {COOKIE_CSRF: cookies[COOKIE_CSRF]})
print(statut)
PY
etat
verif "envoi en échec : alerte conservée en attente" "$(ouverte authentification)" "en attente"
rm -f "$PANNE"
etat
verif "canal rétabli : alerte transmise" "$(recus authentification alerte)" 1

echo "— Acquittement et rappel"
python3 -I deploy/scripts/alertes.py acquitter authentification gardien-fictif
echo NEVARYS_ALERTE_RENOTIFIER_MIN=0 >> "$T/etc/compose.env"
sleep 1; etat
verif "alerte acquittée : aucun rappel" "$(recus authentification rappel)" 0
verif "alerte non acquittée : rappel à l'escalade" "$([ "$(recus paiements-a-verifier rappel)" -ge 1 ] && echo oui || echo non)" oui
sed -i '/^NEVARYS_ALERTE_RENOTIFIER_MIN=/d' "$T/etc/compose.env"

echo "— Écart financier et échec de sauvegarde"
psql_src -c "update payments_tentativepaiement set montant = montant + 500 where id in (select id from payments_tentativepaiement where statut = 'reussie' limit 1)" >/dev/null
t0=$(date +%s%N)
if deploy/scripts/tache-financiere.sh invariants > "$T/tache.log" 2>&1; then r=succès; else r=échec; fi
verif "contrôle financier : sort en échec" "$r" échec
echo "      détection et réception : $(( ($(date +%s%N) - t0) / 1000000 )) ms"
verif "alerte financière critique reçue" "$(recus tache-invariants alerte)" 1
verif "événement structuré écrit" "$(grep -c '"evenement": "finance.invariants"' "$T/tache.log")" 1
deploy/scripts/alerte-service.sh nevarys-invariants.service >/dev/null 2>&1
verif "échec du service systemd : pas de second envoi" "$(recus tache-invariants)" 1
deploy/scripts/alerte-service.sh nevarys-verif-sauvegarde.service >/dev/null 2>&1
verif "échec de sauvegarde : alerte reçue" "$(recus service-nevarys-verif-sauvegarde alerte)" 1
deploy/scripts/sauvegarder.sh >/dev/null 2>&1
deploy/scripts/verifier-sauvegarde.sh >/dev/null 2>&1
verif "sauvegarde rétablie : alerte fermée" "$(ouverte service-nevarys-verif-sauvegarde)" non

echo "— Confidentialité et accès"
# Champs de texte seulement (l'identifiant d'alerte, aléatoire, peut contenir de longues suites de chiffres).
verif "aucun courriel, numéro ni adresse dans les messages" "$(python3 -I -c 'import json,re,sys
m=re.compile(r"@|\d{9}|(\d{1,3}\.){3}\d{1,3}")
print(sum(bool(m.search(x["message"]+" "+x["cle"])) for x in (json.loads(l) for l in open(sys.argv[1]) if l.strip())))' "$BOITE")" 0
verif "fichiers d'alerte réservés au propriétaire" "$(find "$NEVARYS_ETAT/alertes" -perm /077 | wc -l)" 0
verif "destinataires utilisés" "$(python3 -I -c 'import json,sys; print(" ".join(sorted({json.loads(l)["destinataire"] for l in open(sys.argv[1]) if l.strip()})))' "$BOITE")" "astreinte-fictive direction-fictive"
echo "BILAN : $OK OK, $KO échec(s)"
[ $KO = 0 ]
