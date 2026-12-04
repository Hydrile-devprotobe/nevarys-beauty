#!/usr/bin/env bash
# LOT 02 (finalisation) — répétition des migrations orders/0008 (DEC-274) et demandes_resa/0002 sur une COPIE
# PostgreSQL 17 FICTIVE : sauvegarde, migration, contrôles, retour arrière, réapplication, restauration vérifiée.
# Aucune base de recette ou de production n'est touchée. Données : nevarys_seed_demo + demandes fictives.
# Prérequis : conteneur PostgreSQL 17 local (PG_CONTENEUR, défaut pg17), rôle « nevarys », uv.
set -euo pipefail
cd "$(dirname "$0")/../.."
PG_CONTENEUR="${PG_CONTENEUR:-pg17}"
SRC=nevarys_fin_copie
RESTAU=nevarys_fin_restau
SAUVEGARDE="${SAUVEGARDE:-$(mktemp -d)/copie_avant_migration.dump}"
export DJANGO_SETTINGS_MODULE=nevarys.settings.local
export DATABASE_URL="postgres://nevarys:nevarys-local@localhost:5432/$SRC"
MANAGE=(uv run --frozen python manage.py)
psql_() { docker exec -i "$PG_CONTENEUR" psql -U nevarys -v ON_ERROR_STOP=1 -qAt "$@"; }

COMPTES="
select 'commandes', count(*) from orders_commande union all
select 'lignes', count(*) from orders_lignecommande union all
select 'reservations_commande', count(*) from orders_reservation union all
select 'demandes', count(*) from demandes_resa_demandereservation union all
select 'detentions', count(*) from demandes_resa_detentiondemande union all
select 'stock_physique', coalesce(sum(stock_physique),0) from catalog_variante union all
select 'stock_reserve', coalesce(sum(stock_reserve),0) from catalog_variante union all
select 'somme_totaux_commandes', coalesce(sum(total),0) from orders_commande union all
select 'somme_totaux_demandes', coalesce(sum(total),0) from demandes_resa_demandereservation
order by 1;"

echo "== 1. Copie fictive : création, schéma complet, données de démonstration et demandes fictives"
for base in "$SRC" "$RESTAU"; do psql_ -d postgres -c "drop database if exists $base" -c "create database $base owner nevarys"; done
"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" nevarys_seed_demo >/dev/null
"${MANAGE[@]}" shell --no-imports -c "
from django.conf import settings
from reservations import services as rs
from catalog.models import Variante
assert settings.NEVARYS_RESA_CLE_HMAC, 'clé HMAC de développement requise'
rs.modifier_parametres({'mode_actif': True, 'part_non_verifiee_pct': 100}, acteur=None)
v = next(v for v in Variante.objects.select_related('produit').order_by('pk') if rs.reservable(v))
for i in range(3):
    d = rs.creer_demande(rs.DonneesDemande(sku=v.sku, quantite=1, prenom='Awa', nom='Fictive',
        telephone=f'69900{i:04d}', ville='Douala', quartier='Akwa'), canal='en_ligne').demande
rs.annuler(d.pk, motif='fictif', acteur=None)
from orders import services as cs
from catalog.models import ZoneLivraison
z = ZoneLivraison.objects.livrables(v.produit.marche if hasattr(v.produit, 'marche') else rs.marche_principal()).first()
coord = cs.Coordonnees('Client Fictif', '+237699009999', 'client-fictif@example.com', z.slug, 'Akwa', '')
c = cs.creer_commande(rs.marche_principal(), [cs.LigneDemandee(v.sku, 1)], coord, 'mtn', 'web', fournisseur='simule')
print('demandes fictives créées sur', v.sku, '; commande historique', c.reference)
"
echo "== 2. État AVANT : retour à orders/0007 et demandes_resa/0001 (schéma du commit 78d269d)"
"${MANAGE[@]}" migrate demandes_resa 0001 --noinput -v0
"${MANAGE[@]}" migrate orders 0007 --noinput -v0
psql_ -d "$SRC" -c "$COMPTES" | tee /tmp/fin_avant.txt
echo "== 3. Sauvegarde (pg_dump, format custom) puis vérification de lisibilité"
docker exec "$PG_CONTENEUR" pg_dump -U nevarys -Fc "$SRC" >"$SAUVEGARDE"
docker exec -i "$PG_CONTENEUR" pg_restore --list <"$SAUVEGARDE" >/dev/null
echo "sauvegarde : $(du -h "$SAUVEGARDE" | cut -f1)"
echo "== 4. SQL attendu de orders/0008 (doit être vide : aucun changement de colonne)"
"${MANAGE[@]}" sqlmigrate orders 0008 | grep -v -E '^(BEGIN|COMMIT);$|^--' | grep -q . && { echo "SQL inattendu"; exit 1; } || echo "orders/0008 : aucune instruction SQL"
echo "== 5. Migration avant"
"${MANAGE[@]}" migrate --noinput -v0
psql_ -d "$SRC" -c "$COMPTES" | tee /tmp/fin_apres.txt
diff /tmp/fin_avant.txt /tmp/fin_apres.txt && echo "comptes et sommes identiques avant/après"
psql_ -d "$SRC" -c "select count(*) from demandes_resa_demandereservation where sous_total <> total or remise <> 0" | grep -qx 0 \
  && echo "sous-totaux historiques = totaux, remise 0 (aucune donnée inventée)"
for c in resa_total_coherent resa_remise_bornee resa_affectation_sous_plafond resa_part_non_verifiee; do
  psql_ -d "$SRC" -c "select count(*) from pg_constraint where conname='$c'" | grep -qx 1 && echo "contrainte $c présente"
done
echo "== 6. Conversion réelle sur la copie (commande canal resa sans e-mail ni opérateur)"
"${MANAGE[@]}" shell --no-imports -c "
from django.contrib.auth.models import Permission
from django.contrib.auth import get_user_model
from catalog.models import ZoneLivraison
from reservations import services as rs
from reservations.models import DemandeReservation
u = get_user_model().objects.create_user(email='agent-copie@example.com', password=None, is_staff=True)
u.user_permissions.add(*Permission.objects.filter(codename__in=['traiter_demandes', 'convertir_demandes']))
u = get_user_model().objects.get(pk=u.pk)
d = DemandeReservation.objects.filter(etat='recue').first()
rs.confirmer(d.pk, acteur=u)
z = ZoneLivraison.objects.livrables(d.marche).first()
c, _ = rs.convertir_en_commande(d.pk, acteur=u, zone_id=z.pk, accord_client=True)
assert (c.canal, c.email, c.operateur) == ('resa', '', ''), c
assert not rs.verifier_invariants()
print('commande', c.reference, 'créée, invariants OK')
"
echo "== 7. Retour arrière (demandes_resa/0001 puis orders/0007) avec une commande « resa » présente"
"${MANAGE[@]}" migrate demandes_resa 0001 --noinput -v0
"${MANAGE[@]}" migrate orders 0007 --noinput -v0
psql_ -d "$SRC" -c "select canal, count(*) from orders_commande group by canal order by 1"
echo "retour arrière effectué : les commandes restent en base, seule la validation change"
echo "== 8. Réapplication"
"${MANAGE[@]}" migrate --noinput -v0
"${MANAGE[@]}" showmigrations orders demandes_resa | tail -4
echo "== 9. Restauration de la sauvegarde dans une base distincte et comparaison avec l'état AVANT"
docker exec -i "$PG_CONTENEUR" pg_restore -U nevarys -d "$RESTAU" --no-owner <"$SAUVEGARDE"
psql_ -d "$RESTAU" -c "$COMPTES" >/tmp/fin_restau.txt
diff /tmp/fin_avant.txt /tmp/fin_restau.txt && echo "restauration vérifiée : comptes et sommes identiques à l'état AVANT"
echo "== Terminé (bases jetables $SRC et $RESTAU conservées pour inspection)"
