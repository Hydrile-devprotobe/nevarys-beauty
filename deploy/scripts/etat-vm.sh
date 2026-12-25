#!/usr/bin/env bash
# État de la VM et du service (contrôle quotidien, avant et après release).
source "$(dirname "$0")/lib.sh"
echo "== Mémoire (cible : disponible ≥ 512 Mio)"; free -m | awk 'NR==1 || /Mem|Swap/'
dispo=$(free -m | awk '/Mem/ {print $7}')
(( dispo >= 512 )) || alerte "mémoire disponible ${dispo} Mio < 512 Mio"
echo "== Disque (alerte 75 %, escalade 85 %)"; df -h / /var/lib/docker 2>/dev/null | sort -u
utilise=$(df --output=pcent / | tail -1 | tr -dc 0-9)
(( utilise < 85 )) || alerte "disque à ${utilise} % (escalade)"
(( utilise < 75 )) || alerte "disque à ${utilise} %"
echo "== Conteneurs"; compose ps --format 'table {{.Service}}\t{{.Status}}'
echo "== Ressources"
# shellcheck disable=SC2046 # un argument par conteneur
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}' $(compose ps -q)
echo "== Image"; image_courante
echo "== Dernière sauvegarde"; cat "$NEVARYS_ETAT/derniere-sauvegarde" 2>/dev/null || echo "aucune"
echo "== Archivage des journaux (restauration à un instant)"
if [[ "$(reglage NEVARYS_ARCHIVAGE_REQUIS)" == 1 ]]; then
  mode="$(compose exec -T db sh -c 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW archive_mode"' || true)"
  [[ "$mode" == on ]] || alerte "archivage des journaux requis mais désactivé ou base injoignable"
fi
if [[ -f "$NEVARYS_ETAT/dernier-wal" ]]; then
  age_wal=$(( $(date +%s) - $(stat -c %Y "$NEVARYS_ETAT/dernier-wal") ))
  echo "dernière expédition : $(cat "$NEVARYS_ETAT/dernier-wal")"
  (( age_wal <= 1800 )) || alerte "journaux PostgreSQL non expédiés depuis $((age_wal / 60)) min (timer nevarys-wal ?)"
else
  echo "désactivé"
fi
echo "== Métriques applicatives"
metriques="$(compose exec -T web python -c "import urllib.request as u; print(u.urlopen(u.Request('http://127.0.0.1:8000/metriques', headers={'Host': 'localhost'}), timeout=5).read().decode())" | grep -v '^#' || true)"
[[ -n "$metriques" ]] || alerte "métriques applicatives indisponibles (web injoignable ?)"
echo "$metriques"
mesure() { awk -v cle="$1" '$1 == cle {print $2}' <<<"$metriques" | head -1; }
age_message="$(mesure nevarys_messages_attente_age_secondes)"
(( ${age_message:-0} <= 900 )) || alerte "message en attente depuis ${age_message} s (SMTP ?)"
[[ "$(mesure 'nevarys_messages{statut="echec"}')" =~ ^(0|)$ ]] || alerte "messages en échec définitif : $(mesure 'nevarys_messages{statut="echec"}')"
[[ "$(mesure 'nevarys_commandes{paiement="a_verifier"}')" =~ ^(0|)$ ]] || alerte "paiements à vérifier : $(mesure 'nevarys_commandes{paiement="a_verifier"}')"
compose ps --format '{{.Service}} {{.Health}}' | awk '$2 == "unhealthy" {print $1}' | while read -r service; do alerte "conteneur $service en échec de healthcheck"; done
