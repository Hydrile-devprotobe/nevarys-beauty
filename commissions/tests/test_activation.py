"""LOT 06 : activation sensible à quatre yeux ; désactivation sûre par une seule personne."""

from django.test import TestCase

from commissions import services
from commissions.models import ActivationSensible, ParametresCommission

from .outils import programme, socle


class Activation(TestCase):
    def setUp(self):
        socle(self)
        programme(False)

    def test_activation_demandee_puis_approuvee_par_une_autre_personne(self):
        f, d, d2 = self.e["finance"], self.e["direction"], self.e["direction2"]
        with self.assertRaises(services.CommissionRefusee) as e:
            services.demander_activation("programme", acteur=self.e["ventes"], motif="Relance du pilote simulé")
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.demander_activation("programme", acteur=f, motif="court")
        self.assertEqual(e.exception.code, "motif")
        a = services.demander_activation("programme", acteur=f, motif="Relance du pilote simulé")
        with self.assertRaises(services.CommissionRefusee) as e:  # une seule demande en attente
            services.demander_activation("programme", acteur=d, motif="Seconde demande identique")
        self.assertEqual(e.exception.code, "attente")
        self.assertFalse(ParametresCommission.courants().programme_actif)
        with self.assertRaises(
            services.CommissionRefusee
        ) as e:  # le demandeur ne décide pas ; la Finance ne décide pas
            services.decider_activation(a.pk, acteur=f, approuver=True)
        self.assertEqual(e.exception.code, "permission")
        services.decider_activation(a.pk, acteur=d, approuver=True)
        self.assertTrue(ParametresCommission.courants().programme_actif)
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_activation(a.pk, acteur=d2, approuver=False, motif="Refus tardif sans objet")
        self.assertEqual(e.exception.code, "etat")

    def test_demandeur_direction_ne_se_valide_pas_lui_meme(self):
        a = services.demander_activation("programme", acteur=self.e["direction"], motif="Relance du pilote simulé")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_activation(a.pk, acteur=self.e["direction"], approuver=True)
        self.assertEqual(e.exception.code, "separation")
        services.decider_activation(
            a.pk, acteur=self.e["direction2"], approuver=False, motif="Pas avant le rapprochement"
        )
        self.assertEqual(ActivationSensible.objects.get().statut, "refusee")
        self.assertFalse(ParametresCommission.courants().programme_actif)

    def test_desactivation_sure_par_une_seule_personne_motivee(self):
        programme(True)
        with self.assertRaises(services.CommissionRefusee) as e:
            services.desactiver("programme", acteur=self.e["direction"], motif="court")
        self.assertEqual(e.exception.code, "motif")
        services.desactiver("programme", acteur=self.e["direction"], motif="Arrêt en attendant un contrôle")
        self.assertFalse(ParametresCommission.courants().programme_actif)

    def test_decision_immuable_en_base(self):
        from django.db import IntegrityError, transaction

        a = services.demander_activation("programme", acteur=self.e["finance"], motif="Relance du pilote simulé")
        services.decider_activation(a.pk, acteur=self.e["direction"], approuver=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ActivationSensible.objects.filter(pk=a.pk).update(motif="falsifié")

    def test_demande_sans_decision_expire_et_n_est_jamais_approuvee_tardivement(self):
        from datetime import timedelta

        from django.utils import timezone

        f, d = self.e["finance"], self.e["direction"]
        a = services.demander_activation("programme", acteur=f, motif="Relance du pilote simulé")
        ActivationSensible.objects.filter(pk=a.pk).update(demandee_le=timezone.now() - timedelta(days=8))
        self.assertIsNone(services.activation_en_attente("programme"))
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_activation(a.pk, acteur=d, approuver=True)
        self.assertEqual(e.exception.code, "expiree")
        self.assertFalse(ParametresCommission.courants().programme_actif)
        self.assertEqual(ActivationSensible.objects.get(pk=a.pk).statut, "expiree")
        # la demande périmée ne bloque pas la suivante
        b = services.demander_activation("programme", acteur=f, motif="Nouvelle demande après expiration")
        self.assertEqual(b.statut, "demandee")
        ActivationSensible.objects.filter(pk=b.pk).update(demandee_le=timezone.now() - timedelta(days=9))
        self.assertEqual(services.expirer_activations(), 1)
        self.assertEqual(services.expirer_activations(), 0)  # idempotent

    def test_refus_d_activation_motifs_cible_et_droits(self):
        f, d, v = self.e["finance"], self.e["direction"], self.e["ventes"]
        a = services.demander_activation("programme", acteur=f, motif="Relance du pilote simulé")
        with self.assertRaises(services.CommissionRefusee) as e:  # refus sans motif suffisant
            services.decider_activation(a.pk, acteur=d, approuver=False, motif="court")
        self.assertEqual(e.exception.code, "motif")
        with self.assertRaises(services.CommissionRefusee) as e:  # cible inconnue
            services.demander_activation("inconnue", acteur=f, motif="Relance du pilote simulé")
        self.assertEqual(e.exception.code, "cible")
        with self.assertRaises(services.CommissionRefusee) as e:  # désactivation : droits et motif
            services.desactiver("programme", acteur=v, motif="Arrêt de sécurité motivé")
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.desactiver("programme", acteur=f, motif="court")
        self.assertEqual(e.exception.code, "motif")

    def test_activation_deja_active_refusee(self):
        programme(True)
        with self.assertRaises(services.CommissionRefusee) as e:
            services.demander_activation("programme", acteur=self.e["finance"], motif="Relance du pilote simulé")
        self.assertEqual(e.exception.code, "etat")
