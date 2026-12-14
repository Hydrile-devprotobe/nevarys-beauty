#!/usr/bin/env bash
# Recette des webhooks de paiement À TRAVERS Caddy (prestataire simulé) :
# notification signée acceptée, rejouée sans double effet, falsifiée refusée.
# Refusé hors recette (NEVARYS_ENV=recette et adaptateur simulé requis).
#   recette-webhook.sh
source "$(dirname "$0")/lib.sh"

[[ "$(valeur NEVARYS_ENV "$NEVARYS_CONFIG/web.env")" == "recette" ]] || echec "réservé à l'environnement de recette."
BEAUTY="$(valeur NEVARYS_BEAUTY_HOST "$COMPOSE_ENV")"
JETON="$(valeur NEVARYS_JETON_CONTROLE "$COMPOSE_ENV")"  # jeton de contrôle : passe le contrôle d'accès de la recette privée
https() { curl --noproxy '*' -s ${NEVARYS_CURL_OPTS:-} --max-time 20 -H "X-Nevarys-Controle: $JETON" --resolve "$BEAUTY:443:127.0.0.1" "$@"; }
django() { compose exec -T web python manage.py shell -c "$1" | tail -1; }

# 1. Commande par l'API publique (comme l'application mobile).
catalogue="$(https "https://$BEAUTY/api/catalog")"
read -r sku montant zone frais quartier < <(python3 -c '
import json, sys
c = json.loads(sys.argv[1])
v = next(v for p in c["products"] for v in p["variants"] if v["available"])
z = next(z for z in c["zones"] if z["areas"])
print(v["sku"], v["amount"], z["id"], z["fee"], z["areas"][0])' "$catalogue")
corps="{\"country\":\"CM\",\"currency\":\"XAF\",\"zoneId\":\"$zone\",\"operator\":\"orange\",\"acceptedTerms\":true,\"expectedAmount\":$((montant + frais)),\"customer\":{\"name\":\"Recette Webhook\",\"phone\":\"699000000\",\"area\":\"$quartier\",\"landmark\":\"\",\"email\":\"recette@example.com\"},\"lines\":[{\"sku\":\"$sku\",\"quantity\":1,\"expectedUnitAmount\":$montant}]}"
commande="$(https -X POST "https://$BEAUTY/api/checkouts" -H 'Content-Type: application/json' -H "Idempotency-Key: webhook-$(date +%s%N)" -d "$corps")"
reference="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["reference"])' "$commande")"
journal "commande $reference créée (en attente)"

# 2. Le prestataire simulé passe le paiement à « complete » sans notifier.
compose exec -T web python manage.py nevarys_simuler_paiement "$reference-P1" complete --sans-notification >/dev/null

# 3. Notification signée envoyée par HTTPS, comme le ferait le prestataire.
fichier="$(mktemp)"
django "
from payments.fournisseurs import simule
from payments.models import PaiementSimule
p = PaiementSimule.objects.get(reference_marchande='$reference-P1')
corps, signature = simule.notification(p, 'payment.complete', identifiant='evt_recette_$reference')
print(signature + ' ' + corps.decode())" > "$fichier"
signature="$(cut -d' ' -f1 "$fichier")"
cut -d' ' -f2- "$fichier" | tr -d '\n' > "$fichier.json"
envoyer() { https -o /dev/null -w '%{http_code}' -X POST "https://$BEAUTY/paiements/notifications/simule/" \
  -H 'Content-Type: application/json' -H "X-Notch-Signature: $1" --data-binary "@$fichier.json"; }
premier="$(envoyer "$signature")"
rejeu="$(envoyer "$signature")"
falsifie="$(envoyer "0000$signature")"
etat="$(django "
from orders.models import Commande
from payments.models import EvenementPaiement
from inventory.models import MouvementStock
c = Commande.objects.get(reference='$reference')
print(c.statut_paiement, c.statut_logistique, EvenementPaiement.objects.filter(cle_dedup='simule:evt_recette_$reference').count(),
      MouvementStock.objects.filter(type='vente', motif__contains='$reference').count())")"
journal "notification signée : HTTP $premier ; rejouée : HTTP $rejeu ; falsifiée : HTTP $falsifie"
journal "commande : $etat (paiement, logistique, événements retenus, mouvements de vente)"
read -r paiement logistique evenements ventes <<<"$etat"
[[ "$logistique" == a_preparer ]] || journal "logistique inattendue : $logistique"
[[ "$premier" == 200 && "$rejeu" == 200 && "$falsifie" == 403 && "$paiement" == paye && "$evenements" == 1 && "$ventes" -le 1 ]] ||
  echec "recette des webhooks non conforme"
journal "RECETTE WEBHOOKS CONFORME"
