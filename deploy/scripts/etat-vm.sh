#!/usr/bin/env bash
# État de la VM et du service (contrôle quotidien, avant et après release).
source "$(dirname "$0")/lib.sh"
echo "== Mémoire (cible : disponible ≥ 512 Mio)"; free -m | awk 'NR==1 || /Mem|Swap/'
dispo=$(free -m | awk '/Mem/ {print $7}')
if (( dispo >= 512 )); then resoudre memoire; else alerte memoire "mémoire disponible ${dispo} Mio < 512 Mio"; fi
echo "== Disque (alerte 75 %, escalade 85 %)"; df -h / /var/lib/docker 2>/dev/null | sort -u
utilise=$(df --output=pcent / | tail -1 | tr -dc 0-9)
if (( utilise < 85 )); then resoudre disque-critique; else alerte disque-critique "disque à ${utilise} % (escalade)" critique; fi
if (( utilise < 75 )); then resoudre disque; else alerte disque "disque à ${utilise} %"; fi
echo "== Conteneurs"; compose ps --format 'table {{.Service}}\t{{.Status}}'
echo "== Ressources"
# shellcheck disable=SC2046 # un argument par conteneur
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}' $(compose ps -q)
echo "== Image"; image_courante
echo "== Dernière sauvegarde"; cat "$NEVARYS_ETAT/derniere-sauvegarde" 2>/dev/null || echo "aucune"
echo "== Archivage des journaux (restauration à un instant)"
if [[ "$(reglage NEVARYS_ARCHIVAGE_REQUIS)" == 1 ]]; then
  mode="$(compose exec -T db sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW archive_mode"' || true)"
  if [[ "$mode" == on ]]; then resoudre archivage-requis
  else alerte archivage-requis "archivage des journaux requis mais désactivé ou base injoignable" critique; fi
fi
if [[ -f "$NEVARYS_ETAT/dernier-wal" ]]; then
  age_wal=$(( $(date +%s) - $(stat -c %Y "$NEVARYS_ETAT/dernier-wal") ))
  echo "dernière expédition : $(cat "$NEVARYS_ETAT/dernier-wal")"
  if (( age_wal <= 1800 )); then resoudre wal-retard
  else alerte wal-retard "journaux PostgreSQL non expédiés depuis $((age_wal / 60)) min (timer nevarys-wal ?)" critique; fi
else
  echo "désactivé"
  resoudre wal-retard
fi
echo "== Événements et erreurs des 6 dernières minutes"
journaux_lus=oui
journaux="$(compose logs --no-log-prefix --since 6m web taches 2>/dev/null)" || journaux_lus=non
compter() { grep -c -- "$1" <<<"$journaux" || true; }
seuil() { local v; v="$(reglage "$1")"; echo "${v:-$2}"; }
# surveiller CLE NOMBRE SEUIL MESSAGE : alerte au seuil, résolution quand la fenêtre redevient calme.
surveiller() {
  [[ "$journaux_lus" == oui ]] || return 0
  echo "$1=$2"
  if (( $2 >= $3 )); then alerte "$1" "$2 $4 en 6 min"; else resoudre "$1"; fi
}
surveiller authentification "$(compter '"evenement": "auth\.')" "$(seuil NEVARYS_SEUIL_VERROUILLAGES 5)" \
  "verrouillages ou blocages de connexion"
surveiller erreurs "$(compter ' ERROR ')" "$(seuil NEVARYS_SEUIL_ERREURS 5)" "erreurs applicatives"
echo "== Métriques applicatives"
metriques="$(compose exec -T web python -c "import urllib.request as u; print(u.urlopen(u.Request('http://127.0.0.1:8000/metriques', headers={'Host': 'localhost'}), timeout=5).read().decode())" | grep -v '^#' || true)"
if [[ -n "$metriques" ]]; then resoudre metriques
else alerte metriques "métriques applicatives indisponibles (web injoignable ?)" critique; fi
echo "$metriques"
mesure() { awk -v cle="$1" '$1 == cle {print $2}' <<<"$metriques" | head -1; }
# Sans métriques, on ne sait rien : les alertes qui en dépendent restent dans leur état.
if [[ -n "$metriques" ]]; then
  age_message="$(mesure nevarys_messages_attente_age_secondes)"
  if (( ${age_message:-0} <= 900 )); then resoudre messages-attente
  else alerte messages-attente "message en attente depuis ${age_message} s (SMTP ?)"; fi
  if [[ "$(mesure 'nevarys_messages{statut="echec"}')" =~ ^(0|)$ ]]; then resoudre messages-echec
  else alerte messages-echec "messages en échec définitif : $(mesure 'nevarys_messages{statut="echec"}')"; fi
  if [[ "$(mesure 'nevarys_commandes{paiement="a_verifier"}')" =~ ^(0|)$ ]]; then resoudre paiements-a-verifier
  else alerte paiements-a-verifier "paiements à vérifier : $(mesure 'nevarys_commandes{paiement="a_verifier"}')"; fi
fi
compose ps --format '{{.Service}} {{.Health}}' | while read -r service sante; do
  if [[ "$sante" == unhealthy ]]; then alerte "conteneur-$service" "conteneur $service en échec de healthcheck" critique
  else resoudre "conteneur-$service"; fi
done
resoudre service-nevarys-etat
distribuer relancer
