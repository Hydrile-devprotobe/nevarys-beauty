#!/usr/bin/env bash
# Échec d'un service systemd NÉVARYS (unité nevarys-alerte@) : alerte critique par le distributeur.
source "$(dirname "$0")/lib.sh"

service="${1:?service}"
nom="${service%.service}"
# Les tâches financières alertent déjà sous « tache-… » : même clé, un seul envoi.
case "$nom" in
  nevarys-retraits | nevarys-rapprochement | nevarys-invariants) cle="tache-${nom#nevarys-}" ;;
  *) cle="service-$nom" ;;
esac
alerte "$cle" "Échec du service $service sur $(uname -n)" critique
