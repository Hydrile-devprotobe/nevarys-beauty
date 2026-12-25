#!/usr/bin/env bash
# Restauration d'un export PostgreSQL dans un environnement ISOLÉ, chronométrée.
#
#   restaurer.sh <fichier .dump[.gpg] | gs://…/nevarys-AAAAMMJJTHHMMSSZ.dump[.gpg]> [--image IMAGE]
#
# L'environnement isolé (projet Compose « nevarys-restauration ») comprend une
# base neuve sur un réseau interne sans accès extérieur, puis une vérification
# par l'image applicative : migrations cohérentes, comptages, dernières
# commandes. Aucun processus de tâches n'est lancé : ni e-mail, ni appel au
# prestataire de paiement ne peut partir de cet environnement.
#
# Restauration de PRODUCTION (sinistre) : RUNBOOK.md § Restauration ; elle
# réutilise ce script pour valider l'export avant de l'appliquer.
# shellcheck disable=SC1112 # apostrophes typographiques dans les messages
source "$(dirname "$0")/lib.sh"

SOURCE="${1:-}"; shift || true
IMAGE_VERIF="$(image_courante 2>/dev/null || true)"
while (( $# )); do
  case "$1" in
    --image) IMAGE_VERIF="$2"; shift 2 ;;
    *) echec "option inconnue : $1" ;;
  esac
done
[[ -n "$SOURCE" ]] || echec "usage : $0 <export .dump | gs://…> [--image IMAGE]"
[[ -n "$IMAGE_VERIF" ]] || echec "image de vérification inconnue (--image)."
# Environnement neuf à chaque essai (nom unique) : jamais de restauration dans une base existante.
PROJET="nevarys-restauration-$(date -u +%Y%m%d%H%M%S)"
TRAVAIL="$(mktemp -d)"
# L'export est déchiffré dans TRAVAIL : jamais de copie en clair après le script. L'environnement isolé (qui contient
# la base) n'est gardé qu'en cas de réussite ; « cree » évite d'effacer des ressources d'un autre essai.
cree=non; reussite=non
nettoyer() {
  rm -rf "$TRAVAIL"
  [[ "$cree" == oui && "$reussite" != oui ]] || return 0
  docker rm -f "${PROJET}-db" >/dev/null 2>&1 || true
  docker volume rm "${PROJET}_pgdata" >/dev/null 2>&1 || true
  docker network rm "${PROJET}_isole" >/dev/null 2>&1 || true
  journal "environnement isolé « ${PROJET} » effacé (restauration non aboutie)."
}
trap nettoyer EXIT
debut=$(date +%s)
etape() { journal "[$(( $(date +%s) - debut )) s] $*"; }

# 1. Récupération et contrôle d'intégrité.
case "$SOURCE" in
  gs://*) gcloud storage cp --quiet "$SOURCE" "$SOURCE.json" "$TRAVAIL/" ;;
  *) cp "$SOURCE" "$TRAVAIL/"; [[ -f "$SOURCE.json" ]] && cp "$SOURCE.json" "$TRAVAIL/" ;;
esac
DUMP="$TRAVAIL/$(basename "$SOURCE")"
if [[ -f "$DUMP.json" ]]; then
  attendu="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$DUMP.json")"
  [[ "$(sha256sum "$DUMP" | cut -d' ' -f1)" == "$attendu" ]] || echec "empreinte SHA-256 différente du manifeste"
  etape "export récupéré, empreinte conforme"
else
  etape "export récupéré (sans manifeste : empreinte non vérifiée)"
fi
if [[ "$DUMP" == *.gpg ]]; then
  DUMP="$(dechiffrer "$DUMP")"
  etape "export déchiffré"
fi

# 2. Base isolée.
docker volume inspect "${PROJET}_pgdata" >/dev/null 2>&1 && echec "volume ${PROJET}_pgdata déjà présent"
cree=oui
docker network create --internal "${PROJET}_isole" >/dev/null 2>&1 || true
docker volume create "${PROJET}_pgdata" >/dev/null
MDP="$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24)"
docker run -d --name "${PROJET}-db" --network "${PROJET}_isole" -v "${PROJET}_pgdata:/var/lib/postgresql/data" \
  -e POSTGRES_DB=nevarys -e POSTGRES_USER=nevarys -e POSTGRES_PASSWORD="$MDP" \
  "${POSTGRES_IMAGE:-postgres:17-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325}" >/dev/null
until docker exec "${PROJET}-db" pg_isready -U nevarys -d nevarys >/dev/null 2>&1; do sleep 1; done
etape "base isolée prête"

# 3. Restauration.
docker exec -i "${PROJET}-db" pg_restore -U nevarys -d nevarys --no-owner --no-privileges --exit-on-error < "$DUMP"
etape "pg_restore terminé"

# 4. Vérification applicative, sans réseau extérieur ni tâches.
cat > "$TRAVAIL/verif.env" <<ENV
NEVARYS_ENV=recette
DJANGO_SECRET_KEY=$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 60)
NEVARYS_CLE_LIMITES=$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 60)
NEVARYS_PROXIES_APPROUVES=127.0.0.1
NEVARYS_BEAUTY_HOST=boutique.restauration.nevarys.cm
NEVARYS_WORKSHOP_HOST=atelier.restauration.nevarys.cm
DATABASE_URL=postgres://nevarys:${MDP}@${PROJET}-db:5432/nevarys
NEVARYS_PAIEMENT_ADAPTATEUR=simule
ENV
docker run --rm --network "${PROJET}_isole" --env-file "$TRAVAIL/verif.env" "$IMAGE_VERIF" sh -ec '
python manage.py migrate --check >/dev/null && echo "migrations : cohérentes avec l’image"
python manage.py shell -c "
from django.db.models import Max
from orders.models import Commande
from payments.models import TentativePaiement
from catalog.models import Produit, Variante
from operations.models import AuditEvent
print(\"commandes :\", Commande.objects.count(), \"· dernière :\", Commande.objects.aggregate(m=Max(\"cree_le\"))[\"m\"])
print(\"tentatives non terminées :\", TentativePaiement.objects.filter(active=True).count())
print(\"produits :\", Produit.objects.count(), \"· variantes :\", Variante.objects.count())
print(\"stock réservé total :\", sum(Variante.objects.values_list(\"stock_reserve\", flat=True)))
print(\"journal d’audit :\", AuditEvent.objects.count(), \"événements\")
"'
etape "vérification applicative terminée"
reussite=oui
duree=$(( $(date +%s) - debut ))
journal "RESTAURATION ISOLÉE RÉUSSIE en ${duree} s (environnement « ${PROJET} » conservé pour inspection)."
journal "Arrêt et effacement de l'environnement isolé, après inspection :"
journal "  docker stop ${PROJET}-db && docker rm ${PROJET}-db && docker volume rm ${PROJET}_pgdata && docker network rm ${PROJET}_isole"
