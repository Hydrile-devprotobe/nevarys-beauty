"""LOT 04, phase C : capture des liens, attribution automatique et manuelle, conversion, non-cumul, confidentialité."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.roles import DIRECTION, LECTURE, VENTES
from accounts.tests.outils import client_beauty, client_workshop, creer_compte
from affiliation import attribution, cycle, liens
from affiliation.models import (
    AnomalieAffiliation,
    AttributionVente,
    LienAffilie,
    ModeAttribution,
    TypeAnomalie,
)
from loyalty import parrainage
from loyalty.models import Parrainage, StatutParrainage
from loyalty.tests.test_parrainage_d08 import BaseParrainage
from reservations import services as rs
from reservations.models import DemandeReservation, Etat
from reservations.tests.outils import activer, catalogue
from reservations.tests.test_revues import formulaire

from .outils import MDP, actif, lien_de, ouvrir


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=10)
        activer()
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        self.ventes = creer_compte(email="ventes@nevarys.test", role=VENTES)
        self.lecture = creer_compte(email="lecture@nevarys.test", role=LECTURE)
        ouvrir()
        self.affilie = actif(self.direction)
        self.lien = lien_de(self.affilie, produit_slug="serum-test")
        self.compteur = 0

    def reserver(self, nav, **extra):
        self.compteur += 1
        donnees = formulaire(cle=f"cle-attribution-{self.compteur:04d}-xxxxxxxx", **extra)
        return nav.post("/reserver/SERUM-30/", donnees)

    def visite(self, nav, code=None):
        return nav.get(f"/produit/serum-test/?aff={code or self.lien.code}")


class Capture(Base):
    def test_lien_redirige_vers_l_adresse_nette_et_capte_en_session(self):
        nav = client_beauty()
        r = self.visite(nav)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], "/produit/serum-test/")  # le code ne reste pas dans l'adresse
        self.assertEqual(r["Referrer-Policy"], "no-referrer")
        capture = nav.session[attribution.CLE_CAPTURE]
        self.assertEqual(capture["lien"], self.lien.code)
        self.assertGreaterEqual(len(capture["jeton"]), 48)  # jeton privé distinct du code public
        self.assertNotIn(self.lien.code, capture["jeton"])

    def test_capture_desactivee_par_defaut_aucun_suivi(self):
        ouvrir(capture=False)
        nav = client_beauty()
        self.visite(nav)
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)
        self.assertFalse(AnomalieAffiliation.objects.exists())

    def test_premier_lien_valide_conserve_jamais_ecrase(self):
        autre = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        lien2 = lien_de(autre)
        nav = client_beauty()
        self.visite(nav)
        self.visite(nav, lien2.code)
        self.assertEqual(nav.session[attribution.CLE_CAPTURE]["lien"], self.lien.code)

    def test_codes_malformes_ou_inconnus_sans_effet_ni_trace(self):
        nav = client_beauty()
        for code in ("", "x", "AAAAAAAAAA", "<script>", "0" * 10, "A" * 40):
            self.assertEqual(nav.get(f"/?aff={code}").status_code, 302)
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)
        self.assertFalse(AnomalieAffiliation.objects.exists())

    def test_lien_revoque_expire_ou_affilie_suspendu_non_capte_avec_anomalie_unique_par_jour(self):
        liens.revoquer_lien(self.lien.pk, affilie_id=self.affilie.pk)
        for _i in range(3):
            nav = client_beauty()
            self.visite(nav)
            self.assertNotIn(attribution.CLE_CAPTURE, nav.session)
        self.assertEqual(
            AnomalieAffiliation.objects.filter(type=TypeAnomalie.LIEN_INACTIF).count(), 1
        )  # anti-inondation
        nouveau = lien_de(self.affilie)
        LienAffilie.objects.filter(pk=nouveau.pk).update(expire_le=timezone.now() - timedelta(minutes=1))
        nav = client_beauty()
        self.visite(nav, nouveau.code)
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)
        cycle.decider(self.affilie.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        autre = lien_de(actif(self.direction, email="c@example.com", telephone="677 33 44 55", nom="Cara C."))
        cycle.decider(
            autre.affilie.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen"
        )
        nav = client_beauty()
        self.visite(nav, autre.code)
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)

    def test_double_clic_idempotent(self):
        nav = client_beauty()
        self.visite(nav)
        premier = dict(nav.session[attribution.CLE_CAPTURE])
        self.visite(nav)
        self.assertEqual(nav.session[attribution.CLE_CAPTURE], premier)

    def test_hote_workshop_ne_capte_rien(self):
        nav = client_workshop()
        nav.get(f"/comptes/connexion/?aff={self.lien.code}")
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)

    def test_fenetre_expiree_pas_d_attribution(self):
        nav = client_beauty()
        self.visite(nav)
        s = nav.session
        s[attribution.CLE_CAPTURE]["recu"] = int((timezone.now() - timedelta(days=8)).timestamp())
        s[attribution.CLE_CAPTURE]["jusqua"] = int((timezone.now() - timedelta(days=1)).timestamp())
        s.save()
        self.reserver(nav)
        self.assertFalse(AttributionVente.objects.exists())

    def test_changer_la_fenetre_ne_rend_pas_valide_une_capture_ancienne(self):
        nav = client_beauty()
        self.visite(nav)
        s = nav.session
        s[attribution.CLE_CAPTURE]["recu"] = int((timezone.now() - timedelta(days=8)).timestamp())
        s[attribution.CLE_CAPTURE]["jusqua"] = int((timezone.now() - timedelta(days=1)).timestamp())
        s.save()
        ouvrir(fenetre=90)  # élargir le réglage après coup n'est pas rétroactif
        self.reserver(nav)
        self.assertFalse(AttributionVente.objects.exists())

    def test_courriel_canonique_alias_et_points_google(self):
        self.assertTrue(attribution._meme_personne(self.affilie, email="AWA.AFFILIEE+promo@example.com"))
        g = actif(self.direction, email="a.b@gmail.com", telephone="677 00 11 55", nom="Gina G.")
        self.assertTrue(attribution._meme_personne(g, email="ab+x@googlemail.com"))
        self.assertFalse(attribution._meme_personne(g, email="ab@example.com"))


class AttributionAutomatique(Base):
    def test_reservation_apres_lien_attribuee_avec_preuve_minimale(self):
        nav = client_beauty()
        self.visite(nav)
        r = self.reserver(nav)
        self.assertEqual(r.status_code, 303)
        a = AttributionVente.objects.get()
        d = DemandeReservation.objects.get()
        self.assertEqual(
            (a.demande_id, a.affilie_id, a.mode, a.code_lien),
            (d.pk, self.affilie.pk, ModeAttribution.AUTOMATIQUE, self.lien.code),
        )
        self.assertEqual(len(a.preuve_hmac), 64)
        self.assertTrue(attribution.preuve_valide(a, nav.session[attribution.CLE_CAPTURE]["jeton"]))
        self.assertEqual(a.fenetre_jours, 7)
        self.assertIsNone(a.fige_le)
        self.assertEqual(d.origine, "fiche_produit")  # l'origine d'entrée reste distincte de l'attribution

    def test_sans_lien_aucune_attribution_et_vente_inchangee(self):
        nav = client_beauty()
        self.assertEqual(self.reserver(nav).status_code, 303)
        self.assertFalse(AttributionVente.objects.exists())

    def test_prix_et_stock_inchanges_par_l_attribution(self):
        nav = client_beauty()
        self.visite(nav)
        self.reserver(nav)
        d = DemandeReservation.objects.get()
        self.assertEqual((d.total, d.sous_total, d.remise), (14500, 14500, 0))
        self.variante.refresh_from_db()
        self.assertEqual((self.variante.stock_physique, self.variante.stock_reserve), (10, 1))

    def test_auto_attribution_refusee_meme_telephone_ou_email(self):
        nav = client_beauty()
        self.visite(nav)
        self.reserver(nav, telephone="6 99 11 22 33")  # numéro de l'affilié
        self.assertFalse(AttributionVente.objects.exists())
        nav2 = client_beauty()
        self.visite(nav2)
        self.reserver(nav2, telephone="6 55 00 00 00", email="AWA.affiliee@example.com")
        self.assertFalse(AttributionVente.objects.exists())
        self.assertEqual(AnomalieAffiliation.objects.filter(type=TypeAnomalie.AUTO_ATTRIBUTION).count(), 2)

    def test_vente_depuis_la_session_de_l_affilie_connecte_refusee(self):
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": self.affilie.email, "mot_de_passe": MDP})
        self.visite(nav)
        self.reserver(nav, telephone="6 55 00 00 01")
        self.assertFalse(AttributionVente.objects.exists())
        self.assertTrue(AnomalieAffiliation.objects.filter(type=TypeAnomalie.SESSION_AFFILIE).exists())

    def test_suspension_entre_le_clic_et_la_reservation_bloque_la_nouvelle_attribution(self):
        nav = client_beauty()
        self.visite(nav)
        cycle.decider(self.affilie.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        self.reserver(nav)
        self.assertFalse(AttributionVente.objects.exists())
        self.assertEqual(DemandeReservation.objects.count(), 1)  # la vente, elle, n'est jamais bloquée

    def test_attribution_deja_enregistree_conservee_malgre_un_lien_ulterieur(self):
        nav = client_beauty()
        self.visite(nav)
        self.reserver(nav)
        autre = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        lien2 = lien_de(autre)
        s = nav.session
        s[attribution.CLE_CAPTURE] = {"lien": lien2.code, "jeton": "x" * 64, "recu": int(timezone.now().timestamp())}
        s.save()
        d = DemandeReservation.objects.get()
        resultat = attribution.attribuer_depuis_session(_FausseRequete(nav.session), demande=d)
        self.assertEqual(resultat.affilie_id, self.affilie.pk)
        self.assertEqual(AttributionVente.objects.count(), 1)


class _FausseRequete:
    def __init__(self, session):
        self.session = session
        self.affilie = None


class AttributionManuelle(Base):
    def demande(self, telephone="6 55 00 00 02"):
        nav = client_beauty()
        self.reserver(nav, telephone=telephone)
        return DemandeReservation.objects.latest("cree_le")

    def test_habilite_motivee_auditee_et_permissions(self):
        d = self.demande()
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(
                d.pk, self.affilie.pk, acteur=self.lecture, justification="Appel entrant lors de la prise de commande"
            )
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(d.pk, self.affilie.pk, acteur=self.ventes, justification="court")
        self.assertEqual(e.exception.code, "justification")
        a = attribution.attribuer_manuellement(
            d.pk, self.affilie.pk, acteur=self.ventes, justification="Le client cite l'affiliée lors de l'appel"
        )
        self.assertEqual((a.mode, a.attribue_par_id, a.demande_id), (ModeAttribution.MANUELLE, self.ventes.pk, d.pk))
        from operations.models import AuditEvent

        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.AFFILIATION, details__operation="attribution_manuelle"
            ).exists()
        )

    def test_plafond_d_attributions_manuelles_par_personne(self):
        from django.test import override_settings

        with override_settings(NEVARYS_ATTRIBUTIONS_MANUELLES_PAR_JOUR=1):
            attribution.attribuer_manuellement(
                self.demande().pk, self.affilie.pk, acteur=self.ventes, justification="Le client cite l'affiliée (1)"
            )
            with self.assertRaises(attribution.AttributionRefusee) as e:
                attribution.attribuer_manuellement(
                    self.demande("6 55 00 00 03").pk,
                    self.affilie.pk,
                    acteur=self.ventes,
                    justification="Le client cite l'affiliée (2)",
                )
            self.assertEqual(e.exception.code, "plafond")

    def test_contrainte_base_manuelle_sans_justification_impossible(self):
        from django.db import IntegrityError, transaction

        d = self.demande()
        with self.assertRaises(IntegrityError), transaction.atomic():
            AttributionVente.objects.create(demande=d, affilie=self.affilie, mode=ModeAttribution.MANUELLE)

    def test_affilie_suspendu_auto_attribution_et_etat_interdits(self):
        d = self.demande(telephone="6 99 11 22 33")
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(
                d.pk, self.affilie.pk, acteur=self.ventes, justification="Tentative sur la demande de l'affiliée"
            )
        self.assertEqual(e.exception.code, "auto")
        d2 = self.demande()
        cycle.decider(self.affilie.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(
                d2.pk, self.affilie.pk, acteur=self.ventes, justification="Attribution sur un compte suspendu"
            )
        self.assertEqual(e.exception.code, "affilie")
        cycle.decider(self.affilie.pk, acteur=self.direction, action="reactiver", motif="Examen terminé sans suite")
        DemandeReservation.objects.filter(pk=d2.pk).update(etat=Etat.ANNULEE)
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(
                d2.pk, self.affilie.pk, acteur=self.ventes, justification="Demande déjà annulée, impossible"
            )
        self.assertEqual(e.exception.code, "etat")

    def test_correction_avant_conversion_puis_figee_a_la_conversion(self):
        autre = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        nav = client_beauty()
        self.reserver(nav, telephone="6 55 00 00 03")  # aucun lien suivi : pas d'attribution automatique
        d = DemandeReservation.objects.get()
        a = attribution.attribuer_manuellement(
            d.pk, autre.pk, acteur=self.ventes, justification="Lien perdu : c'est la seconde affiliée"
        )
        self.assertEqual((a.affilie_id, a.mode), (autre.pk, ModeAttribution.MANUELLE))
        with self.assertRaises(attribution.AttributionRefusee) as e:  # jamais écrasée, pas de « correction »
            attribution.attribuer_manuellement(
                d.pk, self.affilie.pk, acteur=self.direction, justification="Tentative de remplacement refusée"
            )
        self.assertEqual(e.exception.code, "existe")
        rs.confirmer(d.pk, acteur=self.direction)
        commande, _c = rs.convertir_en_commande(d.pk, acteur=self.direction, zone_id=self.zone.pk, accord_client=True)
        a.refresh_from_db()
        self.assertEqual(a.commande_id, commande.pk)
        self.assertIsNotNone(a.fige_le)
        d.refresh_from_db()
        with self.assertRaises(attribution.AttributionRefusee) as e:  # après conversion : plus de correction manuelle
            attribution.attribuer_manuellement(
                d.pk, self.affilie.pk, acteur=self.direction, justification="Correction tardive impossible ici"
            )
        self.assertEqual(e.exception.code, "etat")


class Conversion(Base):
    def test_attribution_suit_la_commande_et_reste_apres_suspension_droit_acquis(self):
        nav = client_beauty()
        self.visite(nav)
        self.reserver(nav, telephone="6 55 00 00 04")
        d = DemandeReservation.objects.get()
        rs.confirmer(d.pk, acteur=self.direction)
        cycle.decider(self.affilie.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        commande, cree = rs.convertir_en_commande(d.pk, acteur=self.direction, zone_id=self.zone.pk, accord_client=True)
        self.assertTrue(cree)
        a = AttributionVente.objects.get()
        self.assertEqual((a.commande_id, a.affilie_id), (commande.pk, self.affilie.pk))  # aucune ré-attribution
        self.assertIsNotNone(a.fige_le)
        again, cree2 = rs.convertir_en_commande(
            d.pk, acteur=self.direction, zone_id=self.zone.pk, accord_client=True
        )  # rejeu
        self.assertEqual((again.pk, cree2), (commande.pk, False))
        self.assertEqual(AttributionVente.objects.count(), 1)
        commande.refresh_from_db()
        self.assertEqual(commande.statut_paiement, "en_attente")  # l'attribution ne touche pas le paiement

    def test_conversion_sans_attribution_inchangee(self):
        nav = client_beauty()
        self.reserver(nav, telephone="6 55 00 00 05")
        d = DemandeReservation.objects.get()
        rs.confirmer(d.pk, acteur=self.direction)
        commande, cree = rs.convertir_en_commande(d.pk, acteur=self.direction, zone_id=self.zone.pk, accord_client=True)
        self.assertTrue(cree)
        self.assertFalse(AttributionVente.objects.exists())

    def test_echec_de_liaison_n_annule_jamais_la_vente(self):
        nav = client_beauty()
        self.visite(nav)
        self.reserver(nav, telephone="6 55 00 00 06")
        d = DemandeReservation.objects.get()
        rs.confirmer(d.pk, acteur=self.direction)
        from unittest import mock

        with mock.patch("affiliation.attribution.lier_commande", side_effect=RuntimeError("panne")):
            commande, cree = rs.convertir_en_commande(
                d.pk, acteur=self.direction, zone_id=self.zone.pk, accord_client=True
            )
        self.assertTrue(cree)
        d.refresh_from_db()
        self.assertEqual(d.etat, Etat.CONVERTIE)


class NonCumulParrainage(BaseParrainage):
    def test_commande_attribuee_ne_credite_pas_le_parrainage_historique_et_le_conserve(self):
        direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        ouvrir()
        affilie = actif(direction, email="x@example.com", telephone="677 10 20 30", nom="Xena X.")
        _nav, filleul = self.inviter()
        commande = self.achat_livre("filleul@example.com")
        AttributionVente.objects.create(commande=commande, affilie=affilie, mode=ModeAttribution.AUTOMATIQUE)
        self.assertFalse(attribution.parrainage_cumulable(commande))
        self.assertIsNone(parrainage.convertir(commande))
        p = Parrainage.objects.get()
        self.assertEqual(p.statut, StatutParrainage.EN_ATTENTE)  # rattachement et historique conservés
        self.assertEqual((p.points_parrain, p.points_filleul), (0, 0))
        self.assertTrue(AnomalieAffiliation.objects.filter(type=TypeAnomalie.PARRAINAGE_NON_CUMULE).exists())

    def test_commande_sans_attribution_parrainage_normal(self):
        _nav, _f = self.inviter()
        commande = self.achat_livre("filleul@example.com")
        self.assertTrue(attribution.parrainage_cumulable(commande))
        parrainage.convertir(commande)
        self.assertEqual(Parrainage.objects.get().statut, StatutParrainage.CONVERTI)
