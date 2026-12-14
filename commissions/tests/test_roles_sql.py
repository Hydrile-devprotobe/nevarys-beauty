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


class DetectionsEtGarde(RoleApplicatif):
    """Chaque dérive possible du rôle applicatif est DÉTECTÉE ; la garde de migration est testée directement."""

    def _owner(self, instruction):
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute(instruction)

    def test_attribut_prive_appartenance_propriete_et_creation_detectes(self):
        proprio = connection.settings_dict["USER"]
        self._owner(f"ALTER ROLE {ROLE} CREATEDB")
        self._owner(f"GRANT CREATE ON SCHEMA public TO {ROLE}")
        self._owner(f"GRANT {proprio} TO {ROLE}")
        self._owner(f"GRANT INSERT ON commissions_compte TO {ROLE}")
        ecarts = " | ".join(roles_sql.verifier(self.dsn_app, ROLE, proprio))
        for attendu in ("attribut privilégié", "membre du rôle propriétaire", "créer des objets"):
            self.assertIn(attendu, ecarts)

    def test_table_possedee_et_insert_manquant_detectes(self):
        proprio = connection.settings_dict["USER"]
        self._owner(f"REVOKE INSERT ON commissions_ecriture FROM {ROLE}")
        self._owner(f"CREATE TABLE zz_possedee (x int); ALTER TABLE zz_possedee OWNER TO {ROLE}")
        self.addCleanup(self._owner, "DROP TABLE IF EXISTS zz_possedee")
        ecarts = " | ".join(roles_sql.verifier(self.dsn_app, ROLE, proprio))
        self.assertIn("possède des tables", ecarts)
        self.assertIn("SELECT/INSERT manquants", ecarts)

    def test_creation_exige_un_mot_de_passe_et_mise_a_jour_d_un_role_existant(self):
        with psycopg.connect(_dsn(), autocommit=False) as c:
            with self.assertRaises(ValueError):
                roles_sql.appliquer(c, "nevarys_sans_mdp_test", None)
            roles_sql.appliquer(c, ROLE, "autre-mot-de-passe-fictif")  # rôle existant : attributs et mot de passe remis
        self.dsn_app = _dsn(ROLE, "autre-mot-de-passe-fictif")
        self.assertEqual(roles_sql.verifier(self.dsn_app, ROLE, connection.settings_dict["USER"]), [])

    def test_garde_des_retours_arriere(self):
        from commissions.garde_migration import refuser_retour_arriere

        class Editeur:
            def __init__(self, nom):
                self.connection = type("C", (), {"settings_dict": {"NAME": nom}})()

        for nom in ("test_nevarys", "nevarys_l06_copie"):
            self.assertIsNone(refuser_retour_arriere(None, Editeur(nom)))
        for nom in ("nevarys", "nevarys_copie_prod", ""):
            with self.assertRaises(RuntimeError):
                refuser_retour_arriere(None, Editeur(nom))

    def test_le_mot_de_passe_est_stocke_en_scram_et_jamais_en_clair(self):
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute("select rolpassword from pg_authid where rolname = %s", (ROLE,))
            verificateur = cur.fetchone()[0]
        self.assertTrue(verificateur.startswith("SCRAM-SHA-256$"))
        self.assertNotIn(MDP, verificateur)

    def test_controle_de_demarrage_de_l_identite_courante(self):
        with psycopg.connect(self.dsn_app) as c, c.cursor() as cur:
            self.assertEqual(roles_sql.ecarts_identite_courante(cur), [])  # identité applicative conforme
        with psycopg.connect(_dsn()) as c, c.cursor() as cur:  # identité propriétaire (superutilisateur en test)
            ecarts = roles_sql.ecarts_identite_courante(cur)
        self.assertTrue(any("possédée" in e or "superutilisateur" in e for e in ecarts))

    def test_la_verification_de_deploiement_refuse_l_identite_proprietaire_en_production(self):
        from django.core.checks import run_checks
        from django.test import override_settings

        with override_settings(NEVARYS_ENV="production"):
            ids = {m.id for m in run_checks(include_deployment_checks=True, databases=["default"])}
        self.assertIn("nevarys.E061", ids)
        ids = {
            m.id for m in run_checks(include_deployment_checks=True, databases=["default"])
        }  # hors production : aucun contrôle
        self.assertNotIn("nevarys.E061", ids)

    def test_privilege_de_colonne_detecte_sauf_detachement_de_l_acteur(self):
        with psycopg.connect(self.dsn_app) as c, c.cursor() as cur:
            self.assertEqual(roles_sql.ecarts_identite_courante(cur), [])  # acteur_id seul : toléré
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute(f"GRANT UPDATE (details) ON operations_auditevent TO {ROLE}")
        with psycopg.connect(self.dsn_app) as c, c.cursor() as cur:
            ecarts = roles_sql.ecarts_identite_courante(cur)
        self.assertTrue(any("operations_auditevent" in e and "details" in e for e in ecarts), ecarts)

    def test_verrou_de_ligne_des_comptes_possible_mais_aucune_modification(self):
        """Défaut LOT 08 : sans UPDATE de colonne, le verrou de ligne échouait sous le rôle de moindre privilège."""
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute(
                "INSERT INTO commissions_compte (code, nature, affilie_id, cree_le) "
                "SELECT 'CH-TEST', 'charge', NULL, now() "
                "WHERE NOT EXISTS (SELECT 1 FROM commissions_compte WHERE nature = 'charge')"
            )
        with psycopg.connect(self.dsn_app) as c, c.cursor() as cur:
            cur.execute("SELECT id FROM commissions_compte ORDER BY id FOR NO KEY UPDATE")
            self.assertGreaterEqual(len(cur.fetchall()), 1)
            with self.assertRaises(psycopg.Error):
                cur.execute("UPDATE commissions_compte SET code = 'falsifié'")
