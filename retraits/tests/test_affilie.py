"""LOT 06 : espace affilié — désactivé par défaut, confidentialité, parcours bénéficiaire → aperçu → confirmation."""

import re

from django.test import TestCase, override_settings

from accounts.tests.outils import client_beauty
from affiliation import canaux
from affiliation.tests.outils import MDP
from retraits import services
from retraits.models import DemandeRetrait

from .outils import beneficiaire_verifie, preparer

URL = "/affilies/retraits/"


class Espace(TestCase):
    def setUp(self):
        preparer(self, verifier=False)
        self.nav = client_beauty()
        self.nav.post("/affilies/connexion/", {"email": self.a1.email, "mot_de_passe": MDP})

    def test_desactive_par_defaut_aucune_action(self):
        page = self.nav.get(URL)  # drapeau d'affichage coupé
        self.assertContains(page, "ne sont pas activés")
        self.assertContains(page, "disabled")
        self.assertNotContains(page, "SIMULATION")
        r = self.nav.post(URL, {"action": "apercu", "montant": "5000"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(DemandeRetrait.objects.count(), 0)

    @override_settings(NEVARYS_RETRAITS_SIMULATION=True)
    def test_parcours_complet_apercu_confirmation_et_idempotence(self):
        page = self.nav.get(URL)
        self.assertContains(page, "SIMULATION")
        self.assertEqual(page.context["soldes"]["disponible"], 50000)
        # ajout d'un bénéficiaire : authentification RÉCENTE d'abord (session ancienne → refusé)
        from affiliation import comptes

        session = self.nav.session
        session[comptes.CLE_REAUTH] = 0
        session.save()
        self.nav.post(URL, {"action": "beneficiaire", "operateur": "mtn", "numero": "655000000"}, follow=True)
        self.assertFalse(self.a1.beneficiaires_retrait.exists())
        self.nav.post("/affilies/securite/", {"action": "reauth", "mot_de_passe": MDP})
        self.nav.post(URL, {"action": "beneficiaire", "operateur": "mtn", "numero": "655000000"})
        code = re.search(r"(\d{8})", [m for m in canaux.BOITE_SIMULEE if m["canal"] == "sms"][-1]["corps"]).group(1)
        self.nav.post(URL, {"action": "code", "code": "00000000"})
        self.nav.post(URL, {"action": "code", "code": code})
        page = self.nav.get(URL)
        self.assertContains(page, "+237 6** *** 000")
        self.assertNotContains(page, "+237655000000")  # jamais le numéro complet
        # aperçu : frais et net affichés, aucune réservation
        r = self.nav.post(URL, {"action": "apercu", "montant": "10000"})
        self.assertContains(r, "Vous recevrez")
        self.assertEqual(r.context["apercu"]["net"], 9900)
        self.assertEqual(DemandeRetrait.objects.count(), 0)
        cle = r.context["apercu"]["cle"]
        # sans case de confirmation : rien
        self.nav.post(URL, {"action": "demander", "montant": "10000", "cle": cle})
        self.assertEqual(DemandeRetrait.objects.count(), 0)
        # double envoi du même formulaire : une seule réservation
        for _i in range(2):
            self.nav.post(URL, {"action": "demander", "montant": "10000", "cle": cle, "confirme": "oui"})
        self.assertEqual(DemandeRetrait.objects.count(), 1)
        page = self.nav.get(URL)
        self.assertEqual(page.context["soldes"]["disponible"], 40000)
        self.assertEqual(page.context["soldes"]["reserve"], 10000)
        self.assertContains(page, "Demande reçue, en cours d")
        # annulation tant que non approuvée
        d = DemandeRetrait.objects.get()
        self.nav.post(URL, {"action": "annuler", "demande": d.pk})
        d.refresh_from_db()
        self.assertEqual(d.statut, "annule")

    @override_settings(NEVARYS_RETRAITS_SIMULATION=True)
    def test_aucune_donnee_d_un_autre_affilie_et_etat_incertain_sans_incitation_au_rejeu(self):
        beneficiaire_verifie(self.a1, "+237655000004")
        from django.utils import timezone

        from affiliation.models import Affilie

        from .outils import crediter

        Affilie.objects.filter(pk=self.a2.pk).update(email_verifie_le=timezone.now())
        crediter(self.a2, 10000)
        beneficiaire_verifie(self.a2, "+237677000000", "orange")  # un autre affilié, avec son propre retrait
        autre, _c = services.demander_retrait(self.a2.pk, 2000, "autre")
        d, _c = services.demander_retrait(self.a1.pk, 10000, "mien")
        services.revoir(d.pk, acteur=self.e["finance"], accepter=True)
        services.approuver(d.pk, acteur=self.e["direction"], accepter=True)
        services.soumettre(d.pk, acteur=self.e["finance2"])  # scénario 04 : incertain
        page = self.nav.get(URL)
        contenu = page.content.decode()
        self.assertContains(page, "ne refaites pas la demande")
        self.assertNotIn(autre.reference, contenu)
        self.assertNotIn("677 00 00 00", contenu)
        self.assertNotIn(self.a2.email, contenu)
        self.assertNotContains(page, "Annuler")  # plus annulable une fois approuvée

    @override_settings(NEVARYS_RETRAITS_SIMULATION=True)
    def test_erreurs_lisibles(self):
        beneficiaire_verifie(self.a1, "+237655000000")
        for montant, attendu in (("0", "supérieur à zéro"), ("abc", "supérieur à zéro")):
            self.assertContains(self.nav.post(URL, {"action": "apercu", "montant": montant}, follow=True), attendu)
        r = self.nav.post(URL, {"action": "demander", "montant": "999999", "cle": "k", "confirme": "oui"}, follow=True)
        self.assertContains(r, "Montant hors limites")

    def test_page_reservee_aux_comptes_actifs(self):
        anonyme = client_beauty()
        self.assertEqual(anonyme.get(URL).status_code, 302)
