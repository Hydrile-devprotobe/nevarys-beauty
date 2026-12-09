#!/usr/bin/env bash
# LOT 05 — répétition des migrations additives du LOT 05 (affiliation/0002-0003, commissions/0001-0002,
# operations/0024) sur une COPIE PostgreSQL FICTIVE : état avant (schéma LOT 04), sauvegarde, migration, contrôles
# (tables, déclencheurs append-only et d'équilibre), saisie de nouvelles données (règle hypothétique, commission
# simulée, écritures du ledger), retour arrière AVEC ces données, réapplication, restauration de la sauvegarde. Aucune base de recette ou de production. psql/pg_dump/pg_restore doivent être dans le PATH
# (ou PSQL_PREFIXE="docker exec -i <conteneur>" pour un PostgreSQL en conteneur).
set -euo pipefail
cd "$(dirname "$0")/../.."
SRC=nevarys_l05_copie
RESTAU=nevarys_l05_restau
TRAVAIL="$(mktemp -d)"
SAUVEGARDE="$TRAVAIL/copie_avant_lot05.dump"
HOTE="${PGHOST_COPIE:-localhost}"
export DJANGO_SETTINGS_MODULE=nevarys.settings.local
export DATABASE_URL="postgres://nevarys:nevarys-local@$HOTE:5432/$SRC"
export PGPASSWORD="${PGPASSWORD:-nevarys-local}"
MANAGE=(uv run --frozen python manage.py)
read -r -a PFX <<<"${PSQL_PREFIXE:-}"
psql_() { "${PFX[@]}" psql -h "$HOTE" -U nevarys -v ON_ERROR_STOP=1 -qAt "$@"; }
avant_lot05() {
  "${MANAGE[@]}" migrate commissions zero --noinput -v0
  "${MANAGE[@]}" migrate affiliation 0001 --noinput -v0
  "${MANAGE[@]}" migrate operations 0023 --noinput -v0
}
COMPTES="
select 'comptes', count(*) from accounts_user union all
select 'groupes', count(*) from auth_group union all
select 'commandes', count(*) from orders_commande union all
select 'demandes', count(*) from demandes_resa_demandereservation union all
select 'affilies', count(*) from affiliation_affilie union all
select 'attributions', count(*) from affiliation_attributionvente union all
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
"${MANAGE[@]}" shell --no-imports -c "
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from accounts.roles import DIRECTION, FINANCE, synchroniser_roles
from affiliation import comptes, cycle
from affiliation.models import ParametresAffiliation
synchroniser_roles()
d, _ = get_user_model().objects.get_or_create(email='repetition-direction@example.com', defaults={'is_staff': True})
d.groups.add(Group.objects.get(name=DIRECTION))
f, _ = get_user_model().objects.get_or_create(email='repetition-finance@example.com', defaults={'is_staff': True})
f.groups.add(Group.objects.get(name=FINANCE))
p = ParametresAffiliation.courants(); p.candidatures_ouvertes = True; p.save()
a = comptes.candidater(email='aff-l05@example.com', mot_de_passe='Prune-et-Or-2026-affilie!', nom_affiche='Awa A.',
    telephone='699 00 00 05', canal='whatsapp', charte=True, reseau='repetition-l05')
comptes.soumettre(a.pk); cycle.decider(a.pk, acteur=d, action='valider')
from catalog.tests.fabriques import marche_cm, zone
from commissions.tests.outils import vente
c, _att = vente(marche_cm(), zone(marche_cm()), a, quand=timezone.now() - timedelta(days=20))
print('affilié et vente attribuée fictifs créés :', c.reference)
"
echo "== 2. État AVANT LOT 05 (schéma du LOT 04)"
avant_lot05
psql_ -d "$SRC" -c "$COMPTES" | tee "$TRAVAIL/avant.txt"
echo "== 3. Sauvegarde pg_dump (format custom) et lisibilité"
"${PFX[@]}" pg_dump -h "$HOTE" -U nevarys -Fc "$SRC" >"$SAUVEGARDE"
"${PFX[@]}" pg_restore --list <"$SAUVEGARDE" >/dev/null
echo "sauvegarde lisible : $(du -h "$SAUVEGARDE" | cut -f1)"
echo "== 4. Migration avant (LOT 05)"
"${MANAGE[@]}" migrate --noinput -v0
psql_ -d "$SRC" -c "$COMPTES" | tee "$TRAVAIL/apres.txt"
diff "$TRAVAIL/avant.txt" "$TRAVAIL/apres.txt" && echo "comptes et sommes identiques avant/après (migrations additives)"
for t in commissions_reglecommission commissions_compte commissions_ecriture commissions_ligneecriture \
         commissions_commission commissions_controlerapprochement affiliation_defiaffilie; do
  psql_ -d "$SRC" -c "select to_regclass('public.$t') is not null" | grep -qx t && echo "table $t présente"
done
psql_ -d "$SRC" -c "select count(*) from pg_trigger where not tgisinternal and tgrelid::regclass::text like 'commissions_%'" \
  | xargs -I{} echo "déclencheurs de protection du ledger : {}"
"${MANAGE[@]}" shell --no-imports -c "
from accounts.roles import synchroniser_roles, NOMS
from django.contrib.auth.models import Group
synchroniser_roles()
assert set(NOMS) <= set(Group.objects.values_list('name', flat=True))
print('rôles synchronisés :', len(NOMS))
"
echo "== 5. Nouvelles données du LOT 05 (fictives) puis retour arrière AVEC ces données"
"${MANAGE[@]}" shell --no-imports -c "
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from commissions import rapprochement, services
from commissions.models import Commission, Ecriture, ParametresCommission, RegleCommission
U = get_user_model()
f = U.objects.get(email='repetition-finance@example.com'); d = U.objects.get(email='repetition-direction@example.com')
RegleCommission.objects.create(version='H-REPET', taux_pour_dix_mille=500, delai_validation_jours=14,
    effet_le=timezone.now() - timedelta(days=60), motif='Hypothèse fictive de répétition, non décision commerciale',
    proposee_par=f, approuvee_par=d, approuvee_le=timezone.now() - timedelta(days=61), statut='approuvee')
p = ParametresCommission.courants(); p.programme_actif = True; p.save()
r = services.traiter_tout(); print('traitement :', r)
assert r['erreurs'] == 0 and r['incoherences'] == 0, r
assert Commission.objects.count() == 1 and Ecriture.objects.count() >= 2
try:
    with transaction.atomic():
        Ecriture.objects.update(motif='falsifié')
    raise SystemExit('ÉCHEC : écriture modifiable')
except IntegrityError:
    print('écritures append-only : modification refusée par PostgreSQL')
rap = rapprochement.rapprocher(); assert not rap.critiques, rap.critiques
print('rapprochement : aucun constat critique ;', rap.controles, 'contrôles')
"
psql_ -d "$SRC" -c "$COMPTES" >"$TRAVAIL/avec_nouvelles.txt"
avant_lot05
for t in commissions_ecriture commissions_commission affiliation_defiaffilie; do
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
echo "== Répétition LOT 05 terminée : OK"
