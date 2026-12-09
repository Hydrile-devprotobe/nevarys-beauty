"""LOT 04, phase F : concurrence réelle sur PostgreSQL (une connexion par fil, départ synchronisé).

Invariants : une seule attribution par demande, aucune attribution créée après une suspension validée,
conversion et attribution manuelle sérialisées par le verrou de la demande, aucun interblocage."""

from django.test import TransactionTestCase
from django.utils import timezone

from accounts.roles import DIRECTION, VENTES
from accounts.tests.outils import creer_compte
from affiliation import attribution, cycle
from affiliation.models import AttributionVente, StatutAffilie
from reservations import services as rs
from reservations.models import Etat
from reservations.tests.outils import activer, catalogue, creer
from reservations.tests.test_concurrence import simultanement

from .outils import actif, lien_de, ouvrir


class _Requete:
    def __init__(self, capture):
        self.session = {attribution.CLE_CAPTURE: capture}
        self.affilie = None


def capture_de(lien):
    return {"lien": lien.code, "jeton": "j" * 64, "recu": int(timezone.now().timestamp())}


class Concurrence(TransactionTestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=40)
        activer()
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        self.ventes = creer_compte(email="ventes@nevarys.test", role=VENTES)
        ouvrir()
        self.a1 = actif(self.direction)
        self.a2 = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        self.l1, self.l2 = lien_de(self.a1), lien_de(self.a2)
        self.n = 0

    def demande(self):
        self.n += 1
        return creer(telephone=f"655{self.n:06d}", cle=f"cle-conc-aff-{self.n:04d}-xxxxxxxxxx").demande

    def test_rejeux_simultanes_une_seule_attribution(self):
        for _tour in range(3):
            d = self.demande()
            sorties = simultanement(
                *[
                    lambda d=d: attribution.attribuer_depuis_session(_Requete(capture_de(self.l1)), demande=d)
                    for _ in range(5)
                ]
            )
            self.assertTrue(all(exc is None for _r, exc in sorties), sorties)
            self.assertEqual(AttributionVente.objects.filter(demande=d).count(), 1)
            self.assertTrue(all(r is not None and r.affilie_id == self.a1.pk for r, _e in sorties))

    def test_deux_liens_differents_en_meme_temps_un_seul_gagne(self):
        for _tour in range(3):
            d = self.demande()
            sorties = simultanement(
                lambda d=d: attribution.attribuer_depuis_session(_Requete(capture_de(self.l1)), demande=d),
                lambda d=d: attribution.attribuer_depuis_session(_Requete(capture_de(self.l2)), demande=d),
            )
            self.assertTrue(all(exc is None for _r, exc in sorties), sorties)
            self.assertEqual(AttributionVente.objects.filter(demande=d).count(), 1)
            gagnant = AttributionVente.objects.get(demande=d).affilie_id
            self.assertTrue(all(r.affilie_id == gagnant for r, _e in sorties))  # tous voient la même attribution

    def test_suspension_et_attribution_simultanees_aucune_attribution_apres_suspension(self):
        for _tour in range(4):
            a = actif(
                self.direction, email=f"s{_tour}@example.com", telephone=f"677 11 22 3{_tour}", nom=f"Sam S{_tour}."
            )
            lien = lien_de(a)
            demandes = [self.demande() for _ in range(3)]
            fonctions = [
                lambda a=a: cycle.decider(
                    a.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen"
                )
            ]
            fonctions += [
                lambda d=d, lien=lien: attribution.attribuer_depuis_session(_Requete(capture_de(lien)), demande=d)
                for d in demandes
            ]
            sorties = simultanement(*fonctions)
            self.assertTrue(all(exc is None for _r, exc in sorties), sorties)
            a.refresh_from_db()
            self.assertEqual(a.statut, StatutAffilie.SUSPENDU)
            tardives = AttributionVente.objects.filter(affilie=a, cree_le__gt=a.decidee_le)
            self.assertEqual(tardives.count(), 0)

    def test_attribution_manuelle_et_conversion_serialisees(self):
        for _tour in range(3):
            d = self.demande()
            rs.confirmer(d.pk, acteur=self.direction)

            def manuelle(d=d):
                return attribution.attribuer_manuellement(
                    d.pk, self.a1.pk, acteur=self.ventes, justification="Le client cite l'affiliée lors de l'appel"
                )

            def conversion(d=d):
                return rs.convertir_en_commande(d.pk, acteur=self.direction, zone_id=self.zone.pk, accord_client=True)

            sorties = simultanement(manuelle, conversion)
            erreurs = [exc for _r, exc in sorties if exc is not None]
            self.assertTrue(all(isinstance(e, attribution.AttributionRefusee) for e in erreurs), erreurs)
            d.refresh_from_db()
            self.assertEqual(d.etat, Etat.CONVERTIE)
            for a in AttributionVente.objects.filter(demande=d):
                self.assertEqual(
                    a.commande_id, d.commande_id
                )  # jamais d'attribution non figée sur une demande convertie
                self.assertIsNotNone(a.fige_le)

    def test_deux_attributions_manuelles_simultanees_une_seule_ligne(self):
        d = self.demande()
        sorties = simultanement(
            lambda: attribution.attribuer_manuellement(
                d.pk, self.a1.pk, acteur=self.ventes, justification="Premier appel : l'affiliée est citée"
            ),
            lambda: attribution.attribuer_manuellement(
                d.pk, self.a2.pk, acteur=self.ventes, justification="Second appel : l'autre affiliée citée"
            ),
        )
        gagnants = [r for r, exc in sorties if exc is None]
        refus = [exc for _r, exc in sorties if exc is not None]
        self.assertEqual(len(gagnants), 1, sorties)  # une seule attribution ; l'autre appel est refusé proprement
        self.assertTrue(all(isinstance(e, attribution.AttributionRefusee) and e.code == "existe" for e in refus))
        self.assertEqual(AttributionVente.objects.filter(demande=d).count(), 1)

    def test_candidatures_simultanees_meme_adresse_un_seul_compte(self):
        from affiliation.models import Affilie
        from affiliation.tests.outils import candidat

        sorties = simultanement(
            *[
                lambda i=i: candidat(
                    email="double@example.com", telephone="677 22 33 44", nom=f"Dup {i}", reseau=f"198.51.100.{i}"
                )
                for i in range(4)
            ]
        )
        self.assertTrue(all(exc is None for _r, exc in sorties), sorties)
        self.assertEqual(Affilie.objects.filter(email="double@example.com").count(), 1)
