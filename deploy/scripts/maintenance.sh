#!/usr/bin/env bash
# Page de maintenance (503, en français) servie par Caddy pendant une release à
# risque ou une restauration.   maintenance.sh on | off | etat
source "$(dirname "$0")/lib.sh"
mkdir -p "$NEVARYS_ETAT"
case "${1:-etat}" in
  on) date -u +%Y-%m-%dT%H:%M:%SZ > "$NEVARYS_ETAT/maintenance"; journal "maintenance activée" ;;
  off) [[ -f "$NEVARYS_ETAT/maintenance" ]] && mv "$NEVARYS_ETAT/maintenance" "$NEVARYS_ETAT/maintenance.precedente"; journal "maintenance levée" ;;
  etat) [[ -f "$NEVARYS_ETAT/maintenance" ]] && echo "maintenance active depuis $(cat "$NEVARYS_ETAT/maintenance")" || echo "site ouvert" ;;
  *) echo "usage : $0 on|off|etat" >&2; exit 2 ;;
esac
