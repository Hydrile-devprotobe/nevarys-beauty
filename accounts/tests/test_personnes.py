"""LOT 07 (R-63) : identité de PERSONNE distincte du compte WORKSHOP ; aucune auto-validation via deux comptes."""

from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from accounts import personnes
from accounts.models import LienComptePersonne, StatutLien
from accounts.roles import DIRECTION, LECTURE
from accounts.tests.outils import creer_compte
from commissions import services as ledger
from commissions.services import CommissionRefusee


class Base(TestCase):
    def setUp(self):
        self.a1 = creer_compte(email="dir1@example.test", role=DIRECTION)
        self.a2 = creer_compte(email="dir2@example.test", role=DIRECTION)  # second compte de la MÊME personne que a1
        self.b = creer_compte(email="dir3@example.test", role=DIRECTION)
        self.c = creer_compte(email="dir4@example.test", role=DIRECTION)
        self.p = personnes.creer_personne("Personne A", acteur=self.a1)
        personnes.amorcer_lien(self.a1, self.p, motif="amorçage opérateur de test")
        personnes.amorcer_lien(self.a2, self.p, motif="amorçage opérateur de test")
        self.pb = personnes.creer_personne("Personne B", acteur=self.b)
        personnes.amorcer_lien(self.b, self.pb, motif="amorçage opérateur de test")


class Cles(Base):
    def test_deux_comptes_d_une_meme_personne_ne_comptent_que_pour_une(self):
        self.assertTrue(personnes.memes_personnes(self.a1.pk, self.a2.pk))
        self.assertFalse(personnes.memes_personnes(self.a1.pk, self.b.pk))
        self.assertFalse(personnes.memes_personnes(self.a1.pk, None))
        self.assertFalse(personnes.memes_personnes(self.c.pk, self.b.pk))  # non rattaché = sa propre personne

    def test_quatre_yeux_refuse_avec_un_second_compte_de_la_meme_personne(self):
        act = ledger.demander_activation("retraits", acteur=self.a1, motif="activation de recette fictive")
        with self.assertRaises(CommissionRefusee) as e:
            ledger.decider_activation(act.pk, acteur=self.a2, approuver=False, motif="refus par un autre compte")
        self.assertEqual(e.exception.code, "separation")
        decidee = ledger.decider_activation(
            act.pk, acteur=self.b, approuver=False, motif="refus par une autre personne"
        )
        self.assertEqual(decidee.statut, "refusee")

    @override_settings(NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE=True)
    def test_mode_strict_compte_non_rattache_arret_sur(self):
        with self.assertRaises(CommissionRefusee) as e:
            ledger.demander_activation("retraits", acteur=self.c, motif="activation de recette fictive")
        self.assertEqual(e.exception.code, "identite")
        ledger.demander_activation("retraits", acteur=self.b, motif="activation de recette fictive")


class Liens(Base):
    def test_proposition_et_decision(self):
        lien = personnes.proposer_lien(self.c, self.pb, acteur=self.a1, motif="rattachement de recette fictif")
        with self.assertRaises(personnes.IdentiteRefusee) as e:  # le demandeur ne décide pas
            personnes.decider_lien(lien.pk, acteur=self.a1, approuver=True)
        self.assertEqual(e.exception.code, "separation")
        with self.assertRaises(personnes.IdentiteRefusee):  # un autre compte de la même personne non plus
            personnes.decider_lien(lien.pk, acteur=self.a2, approuver=True)
        with self.assertRaises(personnes.IdentiteRefusee):  # ni la personne cible elle-même (compte b → personne B)
            personnes.decider_lien(lien.pk, acteur=self.b, approuver=True)
        with self.assertRaises(personnes.IdentiteRefusee):  # ni le compte concerné
            personnes.decider_lien(lien.pk, acteur=self.c, approuver=True)

    def test_approbation_par_une_autre_personne_puis_revocation(self):
        pc = personnes.creer_personne("Personne C", acteur=self.a1)
        lien = personnes.proposer_lien(self.c, pc, acteur=self.a1, motif="rattachement de recette fictif")
        lien = personnes.decider_lien(lien.pk, acteur=self.b, approuver=True)
        self.assertEqual(lien.statut, StatutLien.APPROUVE)
        self.assertEqual(personnes.cle_personne(self.c.pk), ("p", pc.pk))
        with self.assertRaises(personnes.IdentiteRefusee):
            personnes.decider_lien(lien.pk, acteur=self.b, approuver=True)  # déjà décidée
        with self.assertRaises(personnes.IdentiteRefusee):
            personnes.revoquer_lien(lien.pk, acteur=self.b, motif="court")
        personnes.revoquer_lien(lien.pk, acteur=self.b, motif="départ de la personne (recette)")
        self.assertEqual(personnes.cle_personne(self.c.pk), ("c", self.c.pk))

    def test_un_seul_lien_actif_par_compte_et_contraintes_de_base(self):
        with self.assertRaises(personnes.IdentiteRefusee) as e:
            personnes.proposer_lien(self.a1, self.pb, acteur=self.b, motif="doublon de rattachement")
        self.assertEqual(e.exception.code, "actif")
        with self.assertRaises(IntegrityError), transaction.atomic():  # décideur = demandeur interdit en base aussi
            LienComptePersonne.objects.create(
                compte=self.c,
                personne=self.pb,
                motif="x" * 12,
                propose_par=self.a1,
                decide_par=self.a1,
                statut=StatutLien.APPROUVE,
            )
        with self.assertRaises(personnes.IdentiteRefusee):
            personnes.amorcer_lien(self.a1, self.p, motif="déjà rattaché (test)")
        with self.assertRaises(personnes.IdentiteRefusee):
            personnes.amorcer_lien(self.c, self.p, motif="court")

    def test_refus_motifs_permissions_et_commande(self):
        simple = creer_compte(email="lecture@example.test", role=LECTURE)
        with self.assertRaises(personnes.IdentiteRefusee) as e:
            personnes.creer_personne("Intrus", acteur=simple)
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(personnes.IdentiteRefusee):
            personnes.creer_personne("x", acteur=self.a1)
        with self.assertRaises(personnes.IdentiteRefusee):
            personnes.proposer_lien(self.c, self.pb, acteur=self.a1, motif="court")
        sortie = StringIO()
        call_command(
            "equipe_identites",
            compte="dir4@example.test",
            personne="Personne D",
            nouvelle_personne=True,
            motif="amorçage opérateur de test",
            stdout=sortie,
        )
        self.assertIn("Lien approuvé", sortie.getvalue())
        with self.assertRaises(CommandError):
            call_command(
                "equipe_identites", compte="inconnu@example.test", personne="X", motif="amorçage opérateur de test"
            )
        with self.assertRaises(CommandError):  # déjà rattaché
            call_command(
                "equipe_identites",
                compte="dir4@example.test",
                personne="Personne D",
                motif="amorçage opérateur de test",
            )
        with self.assertRaises(CommandError):  # faute de frappe : pas de création implicite d'un doublon
            call_command(
                "equipe_identites",
                compte="dir4@example.test",
                personne="Personne Z",
                motif="amorçage opérateur de test",
            )

    def test_plafond_d_attributions_vaut_par_personne_et_comptes_de_la_personne(self):
        self.assertEqual(sorted(personnes.comptes_de_la_personne(self.a1.pk)), sorted([self.a1.pk, self.a2.pk]))
        self.assertEqual(personnes.comptes_de_la_personne(self.c.pk), [self.c.pk])

    @override_settings(NEVARYS_IDENTITE_PERSONNE_OBLIGATOIRE=True)
    def test_mode_strict_le_decideur_doit_etre_rattache_et_seul_un_lien_approuve_se_revoque(self):
        lien = personnes.proposer_lien(self.c, self.pb, acteur=self.b, motif="rattachement de recette fictif")
        non_rattache = creer_compte(email="libre@example.test", role=DIRECTION)
        with self.assertRaises(personnes.IdentiteRefusee) as e:  # non rattaché : la décision lui est interdite
            personnes.decider_lien(lien.pk, acteur=non_rattache, approuver=True)
        self.assertIn(e.exception.code, ("identite", "permission"))
        with self.assertRaises(personnes.IdentiteRefusee) as e:  # un lien seulement proposé ne se révoque pas
            personnes.revoquer_lien(lien.pk, acteur=self.a1, motif="Révocation sans objet ici")
        self.assertEqual(e.exception.code, "etat")
