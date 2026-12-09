#!/usr/bin/env bash
# LOT 06 — répétition sur une COPIE PostgreSQL FICTIVE : migrations complètes, données fictives (commission validée,
# retraits réussi / incertain), rôle SQL de MOINDRE PRIVILÈGE (R-61) posé puis vérifié avec sa vraie identité, traitement
# et rapprochement exécutés AVEC cette identité, sauvegarde pg_dump, restauration complète dans une autre base, contrôles
# d'intégrité sur la restauration (déclencheurs, comptages, rapprochement, append-only toujours actif), refus d'un retour
# arrière hors copie. Aucune base de recette ou de production ; aucun secret écrit ou affiché (mots de passe aléatoires).
set -euo pipefail
cd "$(dirname "$0")/../.."
HOTE="${PGHOST_COPIE:-localhost}"
SRC=nevarys_l06_copie
RESTAU=nevarys_l06_restau_copie
HORSCOPIE=nevarys_l06_garde
APP=nevarys_app_l06
TRAVAIL="$(mktemp -d)"
export PGPASSWORD="${PGPASSWORD:-nevarys-local}"
export DJANGO_SETTINGS_MODULE=nevarys.settings.local
PROPRIO_URL="postgres://nevarys:nevarys-local@$HOTE:5432"
MDP_APP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
export NEVARYS_ROLE_APP_MOT_DE_PASSE="$MDP_APP"
MANAGE=(uv run --frozen python manage.py)
psql_() { psql -h "$HOTE" -U nevarys -v ON_ERROR_STOP=1 -qAt "$@"; }
proprio() { DATABASE_URL="$PROPRIO_URL/$1" "${MANAGE[@]}" "${@:2}"; }
for base in "$SRC" "$RESTAU" "$HORSCOPIE"; do psql_ -d postgres -c "drop database if exists $base"; done
psql_ -d postgres -c "drop role if exists $APP" 2>/dev/null || true
for base in "$SRC" "$RESTAU" "$HORSCOPIE"; do psql_ -d postgres -c "create database $base owner nevarys"; done

echo "== 1. Migrations complètes (identité propriétaire) et données fictives"
proprio "$SRC" migrate --noinput -v0
DATABASE_URL="$PROPRIO_URL/$SRC" "${MANAGE[@]}" shell --no-imports -c "
from datetime import timedelta
from django.utils import timezone
from retraits import services
from retraits.models import ParametresRetrait
from retraits.tests.outils import preparer
class T: pass
t = T(); preparer(t, solde=60000, numero='+237655000000')
f, f2, d = t.e['finance'], t.e['finance2'], t.e['direction']
def lancer(cle, montant):
    r, _c = services.demander_retrait(t.a1.pk, montant, cle)
    services.revoir(r.pk, acteur=f, accepter=True); services.approuver(r.pk, acteur=d, accepter=True)
    return services.soumettre(r.pk, acteur=f2)
assert lancer('rep-1', 10000).statut == 'reussi'
from retraits.models import BeneficiaireRetrait
BeneficiaireRetrait.objects.filter(affilie=t.a1).update(statut='remplace')
from retraits.tests.outils import beneficiaire_verifie
beneficiaire_verifie(t.a1, '+237655000004')
assert lancer('rep-2', 8000).statut == 'incertain'
print('données fictives prêtes :', services.soldes(t.a1))
"
psql_ -d "$SRC" -c "select 'ecritures', count(*) from commissions_ecriture union all select 'lignes', count(*) from commissions_ligneecriture union all select 'retraits', count(*) from retraits_demanderetrait order by 1" | tee "$TRAVAIL/avant.txt"

echo "== 2. Rôle SQL applicatif de moindre privilège : pose (propriétaire) puis vérification (identité applicative réelle)"
proprio "$SRC" roles_sql --role "$APP" --appliquer
APP_URL="postgres://$APP:$MDP_APP@$HOTE:5432/$SRC"
DATABASE_URL_APPLICATIF="$APP_URL" proprio "$SRC" roles_sql --role "$APP" --verifier

echo "== 3. L'application fonctionne AVEC cette identité (traitement, retraits, rapprochement)"
DATABASE_URL="$APP_URL" "${MANAGE[@]}" commissions_traiter
DATABASE_URL="$APP_URL" "${MANAGE[@]}" retraits_traiter
DATABASE_URL="$APP_URL" "${MANAGE[@]}" commissions_rapprocher
DATABASE_URL="$APP_URL" "${MANAGE[@]}" shell --no-imports -c "
from django.db import IntegrityError, ProgrammingError, connection, transaction
from django.db.utils import DatabaseError
from commissions.models import Ecriture
for instruction in ('UPDATE commissions_ecriture SET motif = %s', 'DELETE FROM commissions_ligneecriture', 'TRUNCATE commissions_ecriture CASCADE', 'ALTER TABLE commissions_ecriture DISABLE TRIGGER USER'):
    try:
        with transaction.atomic(), connection.cursor() as c:
            c.execute(instruction, ['x'] if '%s' in instruction else None)
        raise SystemExit('ÉCHEC : instruction autorisée : ' + instruction)
    except DatabaseError:
        pass
print('refus constatés avec l\\'identité applicative : UPDATE, DELETE, TRUNCATE, désactivation de déclencheur')
"

echo "== 4. Sauvegarde pg_dump (propriétaire) et restauration COMPLÈTE dans une autre base"
pg_dump -h "$HOTE" -U nevarys -Fc "$SRC" >"$TRAVAIL/copie.dump"
pg_restore --list <"$TRAVAIL/copie.dump" >/dev/null
pg_restore -h "$HOTE" -U nevarys -d "$RESTAU" --no-owner <"$TRAVAIL/copie.dump"
psql_ -d "$RESTAU" -c "select 'ecritures', count(*) from commissions_ecriture union all select 'lignes', count(*) from commissions_ligneecriture union all select 'retraits', count(*) from retraits_demanderetrait order by 1" >"$TRAVAIL/restau.txt"
diff "$TRAVAIL/avant.txt" "$TRAVAIL/restau.txt" && echo "comptages identiques après restauration"
N1=$(psql_ -d "$SRC" -c "select count(*) from pg_trigger where not tgisinternal")
N2=$(psql_ -d "$RESTAU" -c "select count(*) from pg_trigger where not tgisinternal")
[ "$N1" = "$N2" ] && echo "déclencheurs restaurés : $N2 (identique à la source)"
proprio "$RESTAU" commissions_rapprocher && echo "rapprochement de la restauration : aucun constat critique"
if psql_ -d "$RESTAU" -c "update commissions_ecriture set motif = 'x'" 2>/dev/null; then echo "ÉCHEC : append-only perdu"; exit 1; else echo "append-only toujours actif après restauration"; fi

echo "== 5. Retour arrière : refusé hors copie, admis sur une copie"
proprio "$HORSCOPIE" migrate --noinput -v0
if proprio "$HORSCOPIE" migrate retraits zero --noinput -v0 2>"$TRAVAIL/refus.txt"; then echo "ÉCHEC : retour arrière admis hors copie"; exit 1; else grep -q "Retour arrière refusé" "$TRAVAIL/refus.txt" && echo "retour arrière refusé sur une base hors copie (garde active)"; fi
proprio "$SRC" migrate retraits zero --noinput -v0 && proprio "$SRC" migrate --noinput -v0 && echo "retour arrière puis réapplication admis sur la copie (nom se terminant par _copie)"

for base in "$SRC" "$RESTAU" "$HORSCOPIE"; do psql_ -d postgres -c "drop database if exists $base"; done
psql_ -d postgres -c "drop role if exists $APP" 2>/dev/null || true
rm -rf "$TRAVAIL"
echo "== Répétition LOT 06 terminée : OK"
