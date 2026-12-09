"""R-61 : le rôle SQL applicatif de moindre privilège, testé avec sa VÉRITABLE identité (connexion distincte)."""

import psycopg
from django.db import connection
from django.test import TransactionTestCase

from commissions import roles_sql

ROLE = "nevarys_app_test"
MDP = "fictif-test-uniquement"  # secret fictif, propre aux tests


def _dsn(user=None, password=None):
    s = connection.settings_dict
    return (
        f"host={s['HOST']} port={s['PORT']} dbname={s['NAME']} user={user or s['USER']} "
        f"password={password or s['PASSWORD']}"
    )


class RoleApplicatif(TransactionTestCase):
    def setUp(self):
        with psycopg.connect(_dsn(), autocommit=False) as c:
            roles_sql.appliquer(c, ROLE, MDP)
        self.addCleanup(self._nettoyer)
        self.dsn_app = _dsn(ROLE, MDP)

    def _nettoyer(self):
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute(f"DROP OWNED BY {ROLE}")
            cur.execute(f"DROP ROLE IF EXISTS {ROLE}")

    def test_aucune_operation_privilegiee_pour_l_identite_applicative(self):
        ecarts = roles_sql.verifier(self.dsn_app, ROLE, connection.settings_dict["USER"])
        self.assertEqual(ecarts, [])

    def test_le_journal_reste_utilisable_en_ajout_et_lecture(self):
        with psycopg.connect(self.dsn_app) as c, c.cursor() as cur:
            cur.execute("select count(*) from commissions_ecriture")
            cur.execute("select count(*) from commissions_commission")
            cur.execute(
                "update commissions_parametrescommission set bloque_par_rapprochement = bloque_par_rapprochement"
            )
            cur.execute("select has_table_privilege('commissions_ecriture','INSERT')")
            self.assertTrue(cur.fetchone()[0])

    def test_un_privilege_ajoute_a_tort_est_detecte(self):
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute(f"GRANT UPDATE ON commissions_ecriture TO {ROLE}")
        ecarts = roles_sql.verifier(self.dsn_app, ROLE, connection.settings_dict["USER"])
        self.assertTrue(any("UPDATE" in e for e in ecarts))
