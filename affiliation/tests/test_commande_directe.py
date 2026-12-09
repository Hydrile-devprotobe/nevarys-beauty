"""LOT 04 : commande directe (panier) et confidentialité du suivi."""

from django.conf import settings
from django.test import TestCase

from accounts.roles import DIRECTION
from accounts.tests.outils import client_beauty, creer_compte
from affiliation import attribution
from affiliation.models import AttributionVente
from orders.models import Commande
from payments.tests.outils import catalogue
from storefront.tests.test_achat import DONNEES

from .outils import actif, lien_de, ouvrir


class CommandeDirecte(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=5)
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()
        self.affilie = actif(self.direction)
        self.lien = lien_de(self.affilie)

    def acheter(self, nav, **extra):
        nav.post("/panier/ajouter/", {"sku": "SERUM-30"})
        return nav.post("/commande/", {**DONNEES, "total_attendu": "16000", **extra})

    def test_commande_directe_apres_lien_attribuee_une_fois_sans_toucher_prix_ni_paiement(self):
        nav = client_beauty()
        nav.get(f"/?aff={self.lien.code}")
        self.acheter(nav)
        c = Commande.objects.get()
        a = AttributionVente.objects.get()
        self.assertEqual((a.commande_id, a.demande_id, a.affilie_id), (c.pk, None, self.affilie.pk))
        self.assertEqual((c.total, c.statut_paiement), (16000, "en_attente"))
        self.assertIsNotNone(a.fige_le)  # revue : une attribution directe est figée dès sa création

    def test_auto_achat_avec_telephone_ou_email_de_l_affilie_refuse(self):
        nav = client_beauty()
        nav.get(f"/?aff={self.lien.code}")
        self.acheter(nav, telephone="699 11 22 33")
        self.assertFalse(AttributionVente.objects.exists())

    def test_sans_lien_aucune_attribution(self):
        self.acheter(client_beauty())
        self.assertFalse(AttributionVente.objects.exists())


class CookiesParDefaut(TestCase):
    """Capture désactivée (réglage par défaut) : un visiteur ne reçoit AUCUN cookie de session du fait d'un lien."""

    def test_capture_desactivee_aucun_cookie_de_session(self):
        direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir(capture=False)
        lien = lien_de(actif(direction))
        nav = client_beauty()
        r = nav.get(f"/?aff={lien.code}")
        self.assertEqual(r.status_code, 302)
        self.assertNotIn(settings.SESSION_COOKIE_NAME, nav.cookies)
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)

    def test_parametres_par_defaut_ferment_candidatures_et_capture(self):
        from affiliation.models import ParametresAffiliation

        p = ParametresAffiliation.courants()
        self.assertFalse(p.candidatures_ouvertes)
        self.assertFalse(p.capture_publique)
