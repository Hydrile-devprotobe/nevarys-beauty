"""LOT 05, phase F : tests de PROPRIÉTÉ sur des suites d'événements aléatoires (graines fixes, reproductibles).

Après chaque traitement : écritures équilibrées, projection = ledger, au plus une commission active et un seul
bénéficiaire net par vente, aucune commission sur vente inéligible, net ≤ montant initial, montant comptabilisé =
montant attendu, aucun solde dû négatif, rapprochement sans constat critique. Rejouer le traitement n'écrit rien.
"""

import random
from datetime import timedelta

from django.db.models import Q, Sum
from django.test import TestCase
from django.utils import timezone

from affiliation import cycle
from commissions import rapprochement, services
from commissions.models import Commission, Ecriture, LigneEcriture, StatutCommission

from .outils import rembourser, socle, vente

GRAINES = range(24)
ETAPES = 14


class Proprietes(TestCase):
    def setUp(self):
        socle(self)

    def verifier(self, commandes, graine, etape):
        contexte = f"graine {graine}, étape {etape}"
        t = LigneEcriture.objects.aggregate(
            d=Sum("montant", filter=Q(sens="debit")), c=Sum("montant", filter=Q(sens="credit"))
        )
        self.assertEqual(t["d"] or 0, t["c"] or 0, contexte)
        resultat = rapprochement.rapprocher()
        self.assertFalse(resultat.critiques, f"{contexte} : {resultat.critiques}")
        for commande in commandes:
            commande.refresh_from_db()
            actives = Commission.objects.filter(commande=commande).exclude(statut=StatutCommission.ANNULEE)
            self.assertLessEqual(actives.count(), 1, contexte)
            self.assertLessEqual(
                Commission.objects.filter(commande=commande, montant_net__gt=0).values("affilie").distinct().count(),
                1,
                contexte,
            )
            el = services.eligibilite(commande)
            for c in actives:
                self.assertTrue(el.eligible, f"{contexte} : commission active sur vente inéligible ({el.motif})")
                self.assertEqual(c.affilie_id, el.affilie.pk, contexte)
                self.assertEqual(c.montant_net, services.montant_attendu(c), contexte)
                self.assertLessEqual(c.montant_net, c.montant_initial, contexte)
        # Idempotence : rejouer le traitement à l'identique n'ajoute aucune écriture.
        avant = Ecriture.objects.count()
        for commande in commandes:
            services.traiter_commande(commande.pk, maintenant=self.horloge)
        self.assertEqual(Ecriture.objects.count(), avant, f"{contexte} : rejeu non idempotent")

    def test_suites_d_evenements_aleatoires(self):
        for graine in GRAINES:
            with self.subTest(graine=graine):
                rng = random.Random(graine)  # noqa: S311 — suite reproductible de test, aucun usage cryptographique
                self.horloge = timezone.now()
                commandes = [
                    vente(
                        self.marche,
                        self.zone,
                        rng.choice([self.a1, self.a2]),
                        sous_total=rng.randrange(1000, 60000, 500),
                        remise=0,
                        payee=rng.random() < 0.7,
                        livree=rng.random() < 0.7,
                    )[0]
                    for _i in range(3)
                ]
                for etape in range(ETAPES):
                    commande = rng.choice(commandes)
                    commande.refresh_from_db()
                    action = rng.choice(
                        [
                            "payer",
                            "livrer",
                            "rembourser",
                            "echec_remboursement",
                            "annuler",
                            "corriger",
                            "temps",
                            "suspendre",
                            "reactiver",
                            "traiter",
                            "traiter",
                        ]
                    )
                    if action == "payer" and commande.statut_paiement != "paye":
                        commande.statut_paiement, commande.paye_le = "paye", self.horloge
                        commande.save(update_fields=["statut_paiement", "paye_le"])
                    elif action == "livrer" and commande.statut_logistique != "livree":
                        commande.statut_logistique, commande.livree_le = "livree", self.horloge
                        commande.save(update_fields=["statut_logistique", "livree_le"])
                    elif action == "rembourser" and commande.statut_paiement == "paye":
                        rembourser(commande, rng.randrange(500, max(commande.total, 1000), 500))
                    elif action == "echec_remboursement":
                        r = commande.remboursements.exclude(statut="echoue").first()
                        if r:
                            type(r).objects.filter(pk=r.pk).update(statut="echoue")
                    elif action == "annuler" and not commande.annulee_le and rng.random() < 0.4:
                        commande.annulee_le = self.horloge
                        commande.save(update_fields=["annulee_le"])
                    elif action == "corriger":
                        attribution = services.attribution_de(commande)
                        actuel = services.affilie_effectif(attribution)
                        if actuel is not None:
                            cible = rng.choice([None, self.a1 if actuel == self.a2 else self.a2])
                            if cible is not None:
                                cible.refresh_from_db()
                            if cible is None or cible.statut == "actif":
                                correction = services.demander_correction(
                                    attribution.pk,
                                    getattr(cible, "pk", None),
                                    acteur=self.e["ventes"],
                                    motif="Correction aléatoire du test de propriété fictif",
                                    preuve="TEST-PROP",
                                )
                                services.decider_correction(
                                    correction.pk,
                                    acteur=self.e["finance"],
                                    approuver=rng.random() < 0.7,
                                    motif="Refus aléatoire du test de propriété",
                                )
                    elif action == "temps":
                        self.horloge += timedelta(days=rng.choice([1, 7, 15]))
                    elif action in ("suspendre", "reactiver"):
                        a = rng.choice([self.a1, self.a2])
                        a.refresh_from_db()
                        if action == "suspendre" and a.statut == "actif":
                            cycle.decider(
                                a.pk,
                                acteur=self.e["direction"],
                                action="suspendre",
                                motif="Suspension aléatoire de test",
                            )
                        elif action == "reactiver" and a.statut == "suspendu":
                            cycle.decider(
                                a.pk,
                                acteur=self.e["direction"],
                                action="reactiver",
                                motif="Réactivation aléatoire de test",
                            )
                    for c in commandes:
                        services.traiter_commande(c.pk, maintenant=self.horloge)
                    self.verifier(commandes, graine, etape)
