#!/usr/bin/env bash
# LOT 04 — répétition des migrations additives du LOT 04 (affiliation/0001, operations/0023, livraisons/0002,
# orders/0009) sur une COPIE PostgreSQL FICTIVE : état avant, sauvegarde, migration, contrôles, saisie de nouvelles
# données (affiliés, résolution d'écart), retour arrière AVEC nouvelles données, réapplication, restauration de la
# sauvegarde vérifiée. Aucune base de recette ou de production. psql/pg_dump/pg_restore doivent être dans le PATH
# (ou PSQL_PREFIXE="docker exec -i <conteneur>" pour un PostgreSQL en conteneur).
set -euo pipefail
cd "$(dirname "$0")/../.."
SRC=nevarys_l04_copie
RESTAU=nevarys_l04_restau
TRAVAIL="$(mktemp -d)"
SAUVEGARDE="$TRAVAIL/copie_avant_lot04.dump"
HOTE="${PGHOST_COPIE:-localhost}"
export DJANGO_SETTINGS_MODULE=nevarys.settings.local
export DATABASE_URL="postgres://nevarys:nevarys-local@$HOTE:5432/$SRC"
export PGPASSWORD="${PGPASSWORD:-nevarys-local}"
MANAGE=(uv run --frozen python manage.py)
read -r -a PFX <<<"${PSQL_PREFIXE:-}"
psql_() { "${PFX[@]}" psql -h "$HOTE" -U nevarys -v ON_ERROR_STOP=1 -qAt "$@"; }
avant_lot04() {
  "${MANAGE[@]}" migrate affiliation zero --noinput -v0
  "${MANAGE[@]}" migrate livraisons 0001 --noinput -v0
  "${MANAGE[@]}" migrate operations 0022 --noinput -v0
  "${MANAGE[@]}" migrate orders 0008 --noinput -v0
}
COMPTES="
select 'comptes', count(*) from accounts_user union all
select 'groupes', count(*) from auth_group union all
select 'commandes', count(*) from orders_commande union all
select 'demandes', count(*) from demandes_resa_demandereservation union all
select 'livraisons', count(*) from livraisons_livraison union all
select 'encaissements', count(*) from livraisons_encaissement union all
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
echo "== 2. État AVANT LOT 04 (schéma de cae0709)"
avant_lot04
psql_ -d "$SRC" -c "$COMPTES" | tee "$TRAVAIL/avant.txt"
echo "== 3. Sauvegarde pg_dump (format custom) et lisibilité"
"${PFX[@]}" pg_dump -h "$HOTE" -U nevarys -Fc "$SRC" >"$SAUVEGARDE"
"${PFX[@]}" pg_restore --list <"$SAUVEGARDE" >/dev/null
echo "sauvegarde lisible : $(du -h "$SAUVEGARDE" | cut -f1)"
echo "== 4. Migration avant (LOT 04)"
"${MANAGE[@]}" migrate --noinput -v0
psql_ -d "$SRC" -c "$COMPTES" | tee "$TRAVAIL/apres.txt"
diff "$TRAVAIL/avant.txt" "$TRAVAIL/apres.txt" && echo "comptes et sommes identiques avant/après (migrations additives)"
for t in affiliation_affilie affiliation_lienaffilie affiliation_attributionvente affiliation_journalaffiliation \
         livraisons_resolutionecart; do
  psql_ -d "$SRC" -c "select to_regclass('public.$t') is not null" | grep -qx t && echo "table $t présente"
done
"${MANAGE[@]}" shell --no-imports -c "
from accounts.roles import synchroniser_roles, NOMS
from django.contrib.auth.models import Group
synchroniser_roles()
assert set(NOMS) <= set(Group.objects.values_list('name', flat=True))
print('rôles synchronisés :', len(NOMS))
"
echo "== 5. Nouvelles données du LOT 04 (fictives) puis retour arrière AVEC ces données"
"${MANAGE[@]}" shell --no-imports -c "
from affiliation import comptes, cycle, liens
from affiliation.models import Affilie, LienAffilie, ParametresAffiliation
from accounts.roles import DIRECTION
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
u, _ = get_user_model().objects.get_or_create(email='repetition@example.com', defaults={'is_staff': True})
u.groups.add(Group.objects.get(name=DIRECTION))
param = ParametresAffiliation.courants(); param.candidatures_ouvertes = True; param.save()
a = comptes.candidater(email='aff@example.com', mot_de_passe='Prune-et-Or-2026-affilie!', nom_affiche='Awa A.',
    telephone='699 00 00 01', canal='whatsapp', charte=True, reseau='repetition')
comptes.soumettre(a.pk); cycle.decider(a.pk, acteur=u, action='valider'); liens.creer_lien(a.pk, produit_slug='', canal='whatsapp')
print('affiliés:', Affilie.objects.count(), 'liens:', LienAffilie.objects.count())
"
psql_ -d "$SRC" -c "$COMPTES" >"$TRAVAIL/avec_nouvelles.txt"
avant_lot04
for t in affiliation_affilie livraisons_resolutionecart; do
  psql_ -d "$SRC" -c "select to_regclass('public.$t') is null" | grep -qx t && echo "table $t retirée"
done
psql_ -d "$SRC" -c "$COMPTES" >"$TRAVAIL/apres_retour.txt"
# Les données historiques (hors nouvelles lignes d'audit/groupes créés par la répétition) doivent rester intactes.
grep -E "^(commandes|demandes|livraisons|encaissements|stock_|somme_)" "$TRAVAIL/avant.txt" >"$TRAVAIL/a1"
grep -E "^(commandes|demandes|livraisons|encaissements|stock_|somme_)" "$TRAVAIL/apres_retour.txt" >"$TRAVAIL/a2"
diff "$TRAVAIL/a1" "$TRAVAIL/a2" && echo "données commerciales historiques intactes après retour arrière"
"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" migrate --check --noinput -v0 && echo "réapplication complète"
echo "== 6. Restauration de la sauvegarde dans une base distincte et comparaison"
"${PFX[@]}" pg_restore -h "$HOTE" -U nevarys -d "$RESTAU" --no-owner <"$SAUVEGARDE"
psql_ -d "$RESTAU" -c "$COMPTES" >"$TRAVAIL/restau.txt"
diff "$TRAVAIL/avant.txt" "$TRAVAIL/restau.txt" && echo "restauration identique à l'état sauvegardé"
for base in "$SRC" "$RESTAU"; do psql_ -d postgres -c "drop database if exists $base"; done
rm -rf "$TRAVAIL"
echo "== Répétition LOT 04 terminée : OK"
