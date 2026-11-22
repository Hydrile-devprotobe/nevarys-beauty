#!/usr/bin/env bash
# Préparation Google Cloud de la recette NÉVARYS, à lancer UNE fois dans Cloud
# Shell (console GCP › icône « >_ » en haut à droite), avec votre compte.
#
#   bash preparer-gcp.sh <e-mail qui reçoit les alertes>
#
# Idempotent : relançable sans risque. Utilise les crédits du projet courant.
#   1. IP statique (l'IP actuelle de la VM est conservée)
#   2. Bucket de sauvegardes distinct, rétention 14 jours, sans accès public
#   3. Droits du compte de service de la VM (écriture des sauvegardes, journaux)
#   4. Accès de la VM aux API Google (arrêt-redémarrage d'une minute si nécessaire)
#   5. Supervision : vérifications HTTPS, alerte par e-mail, alertes NÉVARYS
#   6. Budget avec alertes à 50, 90 et 100 %
set -Eeuo pipefail
EMAIL="${1:?usage : bash preparer-gcp.sh <e-mail des alertes>}"
VM="${VM:-nevarys}"
BUDGET_USD="${BUDGET_USD:-30}"
etape() { printf '\n\033[1;35m== %s\033[0m\n' "$*"; }
avertir() { printf '\033[1;33m!! %s\033[0m\n' "$*"; }

PROJET="$(gcloud config get-value project 2>/dev/null)"
[[ -n "$PROJET" ]] || { echo "Aucun projet sélectionné : gcloud config set project <id>"; exit 1; }
ZONE="$(gcloud compute instances list --filter="name=$VM" --format='value(zone.basename())' | head -1)"
[[ -n "$ZONE" ]] || { echo "VM « $VM » introuvable dans le projet $PROJET (VM=<nom> bash preparer-gcp.sh …)"; exit 1; }
REGION="${ZONE%-*}"
IP="$(gcloud compute instances describe "$VM" --zone "$ZONE" --format='value(networkInterfaces[0].accessConfigs[0].natIP)')"
COMPTE="$(gcloud compute instances describe "$VM" --zone "$ZONE" --format='value(serviceAccounts[0].email)')"
BUCKET="${BUCKET:-$PROJET-nevarys-sauvegardes}"
TIRETS="${IP//./-}"
BEAUTY="boutique.$TIRETS.sslip.io"
WORKSHOP="nevarys.$TIRETS.sslip.io"
echo "Projet $PROJET · VM $VM ($ZONE) · IP $IP · compte de service ${COMPTE:-aucun}"

etape "0. API nécessaires"
gcloud services enable compute.googleapis.com storage.googleapis.com logging.googleapis.com \
  monitoring.googleapis.com billingbudgets.googleapis.com --quiet

etape "1. IP statique"
if gcloud compute addresses list --filter="address=$IP" --format='value(name)' | grep -q .; then
  echo "IP $IP déjà réservée."
else
  gcloud compute addresses create nevarys-ip --region "$REGION" --addresses "$IP" --quiet
  echo "IP $IP réservée : elle ne changera plus au redémarrage."
fi

etape "2. Compte de service et accès de la VM aux API Google"
if [[ -z "$COMPTE" ]]; then
  NUMERO="$(gcloud projects describe "$PROJET" --format='value(projectNumber)')"
  COMPTE="$NUMERO-compute@developer.gserviceaccount.com"
  avertir "La VM n'a pas de compte de service : $COMPTE sera attaché."
fi
PORTEES="$(gcloud compute instances describe "$VM" --zone "$ZONE" --format='value(serviceAccounts[0].scopes)')"
if [[ "$PORTEES" == *cloud-platform* ]]; then
  echo "Accès aux API déjà suffisant."
else
  avertir "La VM doit être arrêtée environ une minute pour autoriser l'écriture dans Cloud Storage et l'envoi des journaux."
  read -r -p "Arrêter et redémarrer la VM maintenant ? (oui/non) " reponse
  if [[ "$reponse" == "oui" ]]; then
    gcloud compute instances stop "$VM" --zone "$ZONE" --quiet
    gcloud compute instances set-service-account "$VM" --zone "$ZONE" --service-account "$COMPTE" --scopes cloud-platform --quiet
    gcloud compute instances start "$VM" --zone "$ZONE" --quiet
    echo "VM redémarrée ; les conteneurs repartent seuls (restart: unless-stopped)."
  else
    avertir "Accès non modifié : les sauvegardes hors VM échoueront tant que ce n'est pas fait."
  fi
fi
for role in roles/logging.logWriter roles/monitoring.metricWriter; do
  gcloud projects add-iam-policy-binding "$PROJET" --member "serviceAccount:$COMPTE" --role "$role" \
    --condition=None --quiet >/dev/null
done

etape "3. Bucket de sauvegardes gs://$BUCKET (rétention 14 jours)"
if ! gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1; then
  gcloud storage buckets create "gs://$BUCKET" --location "$REGION" --uniform-bucket-level-access \
    --public-access-prevention --default-storage-class STANDARD --quiet
fi
printf '{"rule": [{"action": {"type": "Delete"}, "condition": {"age": 14}}]}\n' > /tmp/nevarys-cycle.json
gcloud storage buckets update "gs://$BUCKET" --lifecycle-file /tmp/nevarys-cycle.json --quiet
# Écriture et lecture seulement : la VM ne peut pas effacer une sauvegarde.
for role in roles/storage.objectCreator roles/storage.objectViewer; do
  gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member "serviceAccount:$COMPTE" --role "$role" --quiet >/dev/null
done
echo "Bucket prêt ; le compte de la VM peut écrire et lire, pas supprimer."

etape "4. Supervision : vérifications HTTPS et alertes par e-mail"
CANAL="$(gcloud beta monitoring channels list --filter="labels.email_address=$EMAIL" --format='value(name)' | head -1)"
if [[ -z "$CANAL" ]]; then
  CANAL="$(gcloud beta monitoring channels create --display-name "NÉVARYS alertes ($EMAIL)" --type email \
    --channel-labels "email_address=$EMAIL" --format='value(name)')"
fi
for hote in "$BEAUTY" "$WORKSHOP"; do
  if ! gcloud monitoring uptime list-configs --format='value(displayName)' | grep -qx "NÉVARYS $hote"; then
    chemin="/"; [[ "$hote" == "$WORKSHOP" ]] && chemin="/comptes/connexion/"
    gcloud monitoring uptime create "NÉVARYS $hote" --resource-type uptime-url \
      --resource-labels "host=$hote,project_id=$PROJET" --protocol https --path "$chemin" \
      --period 5 --timeout 10 --quiet || avertir "vérification $hote non créée"
  fi
done
cat > /tmp/nevarys-alerte-disponibilite.json <<JSON
{"displayName": "NÉVARYS — site injoignable",
 "combiner": "OR",
 "conditions": [{"displayName": "Vérification HTTPS en échec",
   "conditionThreshold": {"filter": "metric.type=\"monitoring.googleapis.com/uptime_check/check_passed\" AND resource.type=\"uptime_url\"",
     "aggregations": [{"alignmentPeriod": "600s", "perSeriesAligner": "ALIGN_NEXT_OLDER", "crossSeriesReducer": "REDUCE_COUNT_FALSE", "groupByFields": ["resource.label.host"]}],
     "comparison": "COMPARISON_GT", "thresholdValue": 1, "duration": "600s"}}],
 "notificationChannels": ["$CANAL"]}
JSON
# Lignes « nevarys-alerte » du journal système (sauvegarde trop ancienne,
# mémoire, disque, conteneur, file de messages) remontées par l'Ops Agent.
gcloud logging metrics describe nevarys_alertes >/dev/null 2>&1 ||
  gcloud logging metrics create nevarys_alertes --description "Alertes d'exploitation NÉVARYS" \
    --log-filter 'textPayload:"nevarys-alerte" OR jsonPayload.message:"nevarys-alerte"' --quiet
cat > /tmp/nevarys-alerte-exploitation.json <<JSON
{"displayName": "NÉVARYS — alerte d'exploitation (sauvegarde, mémoire, disque, conteneurs)",
 "combiner": "OR",
 "conditions": [{"displayName": "Ligne nevarys-alerte dans le journal",
   "conditionThreshold": {"filter": "metric.type=\"logging.googleapis.com/user/nevarys_alertes\" AND resource.type=\"gce_instance\"",
     "aggregations": [{"alignmentPeriod": "300s", "perSeriesAligner": "ALIGN_SUM"}],
     "comparison": "COMPARISON_GT", "thresholdValue": 0, "duration": "0s"}}],
 "notificationChannels": ["$CANAL"]}
JSON
for fichier in /tmp/nevarys-alerte-disponibilite.json /tmp/nevarys-alerte-exploitation.json; do
  nom="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["displayName"])' "$fichier")"
  if gcloud alpha monitoring policies list --format='value(displayName)' | grep -qxF "$nom"; then
    echo "Règle « $nom » déjà présente."
  else
    gcloud alpha monitoring policies create --policy-from-file "$fichier" --quiet >/dev/null && echo "Règle « $nom » créée."
  fi
done

etape "5. Budget ($BUDGET_USD USD par mois, alertes à 50, 90 et 100 %)"
COMPTE_FACTURATION="$(gcloud billing projects describe "$PROJET" --format='value(billingAccountName)' | sed 's#billingAccounts/##')"
if [[ -z "$COMPTE_FACTURATION" ]]; then
  avertir "Aucun compte de facturation lié : budget non créé."
elif gcloud billing budgets list --billing-account "$COMPTE_FACTURATION" --format='value(displayName)' 2>/dev/null | grep -qx "NÉVARYS"; then
  echo "Budget déjà présent."
else
  gcloud billing budgets create --billing-account "$COMPTE_FACTURATION" --display-name "NÉVARYS" \
    --budget-amount "${BUDGET_USD}USD" --filter-projects "projects/$PROJET" \
    --threshold-rule percent=0.5 --threshold-rule percent=0.9 --threshold-rule percent=1.0 --quiet \
    || avertir "budget non créé (droits de facturation insuffisants ?)"
fi

etape "Terminé"
cat <<FIN
Dernière étape, dans GitHub (dépôt nevarys-beauty) › Settings › Secrets and variables › Actions › Variables :
  NEVARYS_SAUVEGARDE_BUCKET = gs://$BUCKET/postgres
Puis relancez le workflow « Déploiement sur la VM (recette) » : il branche les sauvegardes
quotidiennes sur ce bucket, installe l'agent de supervision et vérifie un premier envoi.
Les alertes arriveront sur $EMAIL (confirmez l'adresse si Google vous l'envoie).
FIN
