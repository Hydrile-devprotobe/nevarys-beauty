#!/usr/bin/env bash
# LOT 03 — répétition des migrations additives du LOT 03 (accounts/0012, operations/0022, demandes_resa/0003,
# livraisons/0001) sur une COPIE PostgreSQL 17 FICTIVE : état avant, sauvegarde, migration, contrôles,
# retour arrière, réapplication, restauration de la sauvegarde vérifiée. Aucune base de recette ou de production.
set -euo pipefail
cd "$(dirname "$0")/../.."
PG_CONTENEUR="${PG_CONTENEUR:-pg17}"
SRC=nevarys_l03_copie
RESTAU=nevarys_l03_restau
TRAVAIL="$(mktemp -d)"
SAUVEGARDE="$TRAVAIL/copie_avant_lot03.dump"
export DJANGO_SETTINGS_MODULE=nevarys.settings.local
export DATABASE_URL="postgres://nevarys:nevarys-local@localhost:5432/$SRC"
MANAGE=(uv run --frozen python manage.py)
psql_() { docker exec -i "$PG_CONTENEUR" psql -U nevarys -v ON_ERROR_STOP=1 -qAt "$@"; }
avant_lot03() {
  "${MANAGE[@]}" migrate livraisons zero --noinput -v0
  "${MANAGE[@]}" migrate demandes_resa 0002 --noinput -v0
  "${MANAGE[@]}" migrate operations 0021 --noinput -v0
  "${MANAGE[@]}" migrate accounts 0011 --noinput -v0
}
COMPTES="
select 'comptes', count(*) from accounts_user union all
select 'groupes', count(*) from auth_group union all
select 'commandes', count(*) from orders_commande union all
select 'demandes', count(*) from demandes_resa_demandereservation union all
select 'audit', count(*) from operations_auditevent union all
select 'outbox', count(*) from operations_outboxmessage union all
select 'stock_physique', coalesce(sum(stock_physique),0) from catalog_variante union all
select 'stock_reserve', coalesce(sum(stock_reserve),0) from catalog_variante union all
select 'somme_totaux_commandes', coalesce(sum(total),0) from orders_commande
order by 1;"

echo "== 1. Copie fictive : schéma complet, données de démonstration, demandes fictives"
for base in "$SRC" "$RESTAU"; do psql_ -d postgres -c "drop database if exists $base" -c "create database $base owner nevarys"; done
"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" nevarys_seed_demo >/dev/null
"${MANAGE[@]}" shell --no-imports -c "
from reservations import services as rs
from catalog.models import Variante
rs.modifier_parametres({'mode_actif': True, 'part_non_verifiee_pct': 100}, acteur=None)
v = next(v for v in Variante.objects.order_by('pk') if rs.reservable(v))
for i in range(3):
    rs.creer_demande(rs.DonneesDemande(sku=v.sku, quantite=1, prenom='Awa', nom='Fictive',
        telephone=f'69901{i:04d}', ville='Douala', quartier='Akwa'), canal='en_ligne')
print('demandes fictives créées')
"
echo "== 2. État AVANT LOT 03 (schéma de eb9c9ec)"
avant_lot03
psql_ -d "$SRC" -c "$COMPTES" | tee "$TRAVAIL/avant.txt"
echo "== 3. Sauvegarde pg_dump (format custom) et lisibilité"
docker exec "$PG_CONTENEUR" pg_dump -U nevarys -Fc "$SRC" >"$SAUVEGARDE"
docker exec -i "$PG_CONTENEUR" pg_restore --list <"$SAUVEGARDE" >/dev/null
echo "sauvegarde lisible : $(du -h "$SAUVEGARDE" | cut -f1)"
echo "== 4. Migration avant (LOT 03)"
"${MANAGE[@]}" migrate --noinput -v0
psql_ -d "$SRC" -c "$COMPTES" | tee "$TRAVAIL/apres.txt"
diff "$TRAVAIL/avant.txt" "$TRAVAIL/apres.txt" && echo "comptes et sommes identiques avant/après (migrations additives)"
for t in livraisons_livraison livraisons_encaissement livraisons_correctionencaissement accounts_invitation demandes_resa_appeldemande; do
  psql_ -d "$SRC" -c "select to_regclass('public.$t') is not null" | grep -qx t && echo "table $t présente"
done
"${MANAGE[@]}" shell --no-imports -c "
from accounts.roles import synchroniser_roles, NOMS
from django.contrib.auth.models import Group
synchroniser_roles()
assert set(NOMS) <= set(Group.objects.values_list('name', flat=True))
print('rôles LOT 03 synchronisés :', len(NOMS))
"
echo "== 5. Retour arrière vers le schéma d'avant puis réapplication"
avant_lot03
for t in livraisons_livraison accounts_invitation demandes_resa_appeldemande; do
  psql_ -d "$SRC" -c "select to_regclass('public.$t') is null" | grep -qx t && echo "table $t retirée"
done
"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" migrate --check --noinput -v0 && echo "réapplication complète"
echo "== 6. Restauration de la sauvegarde dans une base distincte et comparaison"
docker exec -i "$PG_CONTENEUR" pg_restore -U nevarys -d "$RESTAU" --no-owner <"$SAUVEGARDE"
psql_ -d "$RESTAU" -c "$COMPTES" >"$TRAVAIL/restau.txt"
diff "$TRAVAIL/avant.txt" "$TRAVAIL/restau.txt" && echo "restauration identique à l'état sauvegardé"
for base in "$SRC" "$RESTAU"; do psql_ -d postgres -c "drop database if exists $base"; done
rm -rf "$TRAVAIL"
echo "== Répétition LOT 03 terminée : OK"
