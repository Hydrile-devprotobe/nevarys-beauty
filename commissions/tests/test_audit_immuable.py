"""LOT 07 : le journal d'audit (operations_auditevent) est append-only, y compris pour le propriétaire et le rôle applicatif."""

import psycopg
from django.db import IntegrityError, connection, transaction
from django.test import TestCase

from accounts.roles import FINANCE
from accounts.tests.outils import creer_compte
from operations.models import AuditEvent

from .test_roles_sql import MDP, ROLE, RoleApplicatif, _dsn


class Journal(TestCase):
    def setUp(self):
        self.u = creer_compte(email="audit@example.test", role=FINANCE)
        self.e = AuditEvent.objects.create(acteur=self.u, acteur_libelle="audit@example.test", action="connexion")

    def refuse(self, sql, *params):
        with self.assertRaises(IntegrityError), transaction.atomic(), connection.cursor() as cur:
            cur.execute(sql, params)

    def test_modification_et_suppression_refusees_au_proprietaire_meme(self):
        self.refuse("UPDATE operations_auditevent SET acteur_libelle = 'falsifié' WHERE id = %s", self.e.pk)
        self.refuse("UPDATE operations_auditevent SET details = '{\"x\": 1}' WHERE id = %s", self.e.pk)
        self.refuse("DELETE FROM operations_auditevent WHERE id = %s", self.e.pk)

    def test_la_suppression_d_un_compte_detache_seulement_l_acteur(self):
        self.u.delete()
        self.e.refresh_from_db()
        self.assertIsNone(self.e.acteur_id)
        self.assertEqual(self.e.acteur_libelle, "audit@example.test")  # le libellé reste la trace

    def test_retention_seulement_par_la_procedure_du_proprietaire(self):
        with connection.cursor() as cur:
            cur.execute("SET LOCAL nevarys.retention_audit = 'oui'")
            cur.execute("DELETE FROM operations_auditevent WHERE id = %s", (self.e.pk,))
            self.assertEqual(cur.rowcount, 1)
            cur.execute("UPDATE operations_auditevent SET action = 'x'")  # la procédure ne permet pas de réécrire
            self.assertEqual(cur.rowcount, 0)


class RoleReel(RoleApplicatif):
    """Avec la vraie identité SQL de l'application."""

    def test_aucune_modification_ni_purge_mais_ajout_et_detachement_d_acteur(self):
        u = creer_compte(email="audit2@example.test", role=FINANCE)
        with psycopg.connect(_dsn(), autocommit=True) as c, c.cursor() as cur:
            cur.execute(
                "INSERT INTO operations_auditevent (cree_le, acteur_id, acteur_libelle, action, cible_type, cible_id, "
                "details) VALUES (now(), %s, 'x', 'connexion', '', '', '{}')",
                (u.pk,),
            )
        with psycopg.connect(self.dsn_app, autocommit=True) as c, c.cursor() as cur:
            cur.execute(
                "INSERT INTO operations_auditevent (cree_le, acteur_libelle, action, cible_type, cible_id, "
                "details) VALUES (now(), 'app', 'connexion', '', '', '{}')"
            )
            cur.execute("UPDATE operations_auditevent SET acteur_id = NULL WHERE acteur_libelle = 'x'")
            self.assertEqual(cur.rowcount, 1)
        for instruction in (
            "UPDATE operations_auditevent SET acteur_libelle = 'falsifié'",
            "DELETE FROM operations_auditevent",
            "TRUNCATE operations_auditevent",
            "SET nevarys.retention_audit = 'oui'; DELETE FROM operations_auditevent",
        ):
            with psycopg.connect(self.dsn_app, autocommit=True) as c, c.cursor() as cur:
                with self.assertRaises(psycopg.Error, msg=instruction):
                    cur.execute(instruction)
