"""Phase D : parcours client BEAUTY (formulaire, confirmation PRG, suivi par jeton, annulation)."""

from django.test import TestCase, override_settings

from accounts.tests.outils import client_beauty
from catalog.models import Variante
from core.journal_gunicorn import masquer
from reservations import securite
from reservations import services as rs
from reservations.models import DemandeReservation, Etat, PlageHoraire

from .outils import activer, catalogue

FORMULAIRE = {
    "quantite": "2",
    "prenom": "Awa",
    "nom": "Fictive",
    "telephone": "6 99 00 01 11",
    "ville": "Douala",
    "quartier": "Akwa",
    "email": "",
    "cle": "cle-formulaire-000000001",
    "prix": "14500",
}


class Formulaire(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        self.client = client_beauty()

    def test_route_absente_si_parcours_desactive(self):
        self.assertEqual(self.client.get("/reserver/SERUM-30/").status_code, 404)
        self.assertNotContains(self.client.get("/produit/serum-test/"), "Réserver sans payer")

    @override_settings(NEVARYS_RESA_CLE_HMAC="")
    def test_route_absente_sans_cle(self):
        activer()
        self.assertEqual(self.client.get("/reserver/SERUM-30/").status_code, 404)

    def test_bouton_sur_la_fiche_seulement_si_reservable(self):
        activer()
        self.assertContains(self.client.get("/produit/serum-test/"), "/reserver/SERUM-30/")
        Variante.objects.filter(pk=self.variante.pk).update(stock_reserve=5)  # épuisé
        self.assertNotContains(self.client.get("/produit/serum-test/"), "/reserver/SERUM-30/")
        self.assertEqual(self.client.get("/reserver/SERUM-30/").status_code, 404)

    def test_formulaire_affiche_infos_honnetes(self):
        activer()
        page = self.client.get("/reserver/serum-30/")
        self.assertContains(page, "Réserver sans payer maintenant")
        self.assertContains(page, "4 heures au plus")  # durée lue en base, hypothèse configurable
        self.assertContains(page, 'autocomplete="tel-national"')
        self.assertContains(page, 'name="cle"')
        self.assertNotContains(page, "WhatsApp")  # non configuré : masqué
        self.assertNotContains(page, "garanti")
        self.assertIn("no-cache", page["Cache-Control"])

    def test_contacts_et_horaires_affiches_seulement_si_configures(self):
        activer(telephone_contact="+237600000000", whatsapp_contact="+237 600 000 000")
        PlageHoraire.objects.create(jour=0, ouverture="09:00", fermeture="17:00")
        self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        page = self.client.get("/reservation/confirmee/")
        self.assertContains(page, "https://wa.me/237600000000?text=Demande%20R")
        self.assertContains(page, "tel:+237600000000")
        self.assertContains(page, "09:00")

    def test_envoi_puis_confirmation_prg(self):
        activer()
        reponse = self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        self.assertEqual(reponse.status_code, 303)
        self.assertEqual(reponse["Location"], "/reservation/confirmee/")
        cookie = reponse.cookies[securite.COOKIE_APPAREIL]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        demande = DemandeReservation.objects.get()
        self.assertEqual((demande.telephone, demande.total, demande.origine), ("+237699000111", 29000, "fiche_produit"))
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 2)
        page = self.client.get("/reservation/confirmee/")
        self.assertContains(page, demande.reference)
        self.assertContains(page, "+237 6•• •• •1 11")  # numéro masqué
        self.assertNotContains(page, "699000111")
        self.assertContains(page, "/reservation/suivi/")
        self.assertIn("no-store", page["Cache-Control"])
        # Double clic / retour arrière puis renvoi : même demande, aucun stock retenu deux fois.
        self.assertEqual(self.client.post("/reserver/SERUM-30/", FORMULAIRE).status_code, 303)
        self.assertEqual(DemandeReservation.objects.count(), 1)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 2)

    def test_erreurs_accessibles(self):
        activer()
        page = self.client.post("/reserver/SERUM-30/", {**FORMULAIRE, "prenom": "", "telephone": "12"})
        self.assertEqual(page.status_code, 400)
        self.assertContains(page, 'role="alert"', status_code=400)
        self.assertContains(page, 'href="#id_prenom"', status_code=400)
        self.assertContains(page, 'aria-invalid="true"', status_code=400)
        self.assertFalse(DemandeReservation.objects.exists())

    def test_prix_change_affiche_le_nouveau_prix(self):
        activer()
        page = self.client.post("/reserver/SERUM-30/", {**FORMULAIRE, "prix": "9900"})
        self.assertEqual(page.status_code, 409)
        self.assertContains(page, "Le prix a changé", status_code=409)
        self.assertContains(page, 'value="14500"', status_code=409)  # renvoi possible au nouveau prix

    def test_stock_insuffisant_et_limite(self):
        activer(demandes_par_heure_reseau=1)
        self.assertEqual(self.client.post("/reserver/SERUM-30/", {**FORMULAIRE, "quantite": "9"}).status_code, 409)
        self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        autre = {**FORMULAIRE, "cle": "cle-formulaire-000000002", "telephone": "699000222"}
        self.assertEqual(self.client.post("/reserver/SERUM-30/", autre).status_code, 429)

    def test_origine_lien_produit(self):
        activer()
        self.assertContains(self.client.get("/reserver/SERUM-30/?o=lien"), 'value="lien_produit"')
        self.client.post("/reserver/SERUM-30/?o=lien", {**FORMULAIRE, "origine": "lien_produit"})
        self.assertEqual(DemandeReservation.objects.get().origine, "lien_produit")


class Suivi(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.client = client_beauty()
        self.client.post("/reserver/SERUM-30/", FORMULAIRE)
        self.demande = DemandeReservation.objects.get()
        self.jeton = self.client.session["resa_confirmation"]  # jeton brut, en session jusqu'à la confirmation

    def test_entree_par_jeton_puis_page_sans_secret(self):
        autre = client_beauty()  # autre appareil, sans session
        entree = autre.get(f"/reservation/suivi/{self.jeton}/")
        self.assertEqual(entree.status_code, 303)
        self.assertEqual(entree["Location"], "/reservation/suivi/")
        self.assertEqual(entree["Referrer-Policy"], "no-referrer")
        self.assertIn("no-store", entree["Cache-Control"])
        page = autre.get("/reservation/suivi/")
        self.assertContains(page, self.demande.reference)
        self.assertContains(page, "Demande reçue")
        self.assertNotContains(page, self.jeton)
        self.assertNotContains(page, "699000111")
        self.assertIn("no-store", page["Cache-Control"])
        self.assertNotEqual(page.get("Referrer-Policy"), "no-referrer")  # formulaire : CSRF intact
        # Autre appareil : pas d'annulation en ligne, orientation vers l'équipe.
        self.assertContains(page, "depuis le téléphone qui a envoyé la demande")
        self.assertEqual(autre.post("/reservation/suivi/annuler/").status_code, 302)
        self.demande.refresh_from_db()
        self.assertEqual(self.demande.etat, Etat.RECUE)

    def test_annulation_depuis_l_appareil_d_origine(self):
        page = self.client.get("/reservation/suivi/")
        self.assertContains(page, "Annuler ma demande")
        reponse = self.client.post("/reservation/suivi/annuler/")
        self.assertEqual(reponse.status_code, 303)
        self.demande.refresh_from_db()
        self.assertEqual(self.demande.etat, Etat.ANNULEE)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 0)
        self.assertContains(self.client.get("/reservation/suivi/"), "Demande annulée")

    def test_jeton_invalide_ou_revoque(self):
        page = client_beauty().get("/reservation/suivi/" + "x" * 43 + "/")
        self.assertEqual(page.status_code, 404)
        self.assertEqual(page["Referrer-Policy"], "no-referrer")
        nouveau = rs.renouveler_jeton(self.demande.pk, acteur=None)
        self.assertEqual(client_beauty().get(f"/reservation/suivi/{self.jeton}/").status_code, 404)
        self.assertEqual(client_beauty().get(f"/reservation/suivi/{nouveau}/").status_code, 303)
        # Une session ouverte avec l'ancien jeton perd l'accès à la révocation.
        self.assertEqual(self.client.get("/reservation/suivi/").status_code, 404)

    def test_page_sans_session(self):
        self.assertEqual(client_beauty().get("/reservation/suivi/").status_code, 404)
        self.assertEqual(client_beauty().post("/reservation/suivi/annuler/").status_code, 404)

    def test_notes_internes_jamais_montrees(self):
        from django.contrib.auth import get_user_model

        equipe = get_user_model().objects.create_user("logistique@example.com", "x" * 16)
        rs.noter_rappel(self.demande.pk, acteur=equipe, joint=False, note="NOTE-INTERNE-CONFIDENTIELLE")
        page = self.client.get("/reservation/suivi/")
        self.assertContains(page, "Appel de notre équipe")
        self.assertNotContains(page, "NOTE-INTERNE")
        self.assertNotContains(page, "logistique@example.com")

    def test_jeton_masque_dans_les_journaux(self):
        self.assertEqual(masquer(f"/reservation/suivi/{self.jeton}/"), "/reservation/suivi/***/")
        self.assertEqual(masquer("/reservation/suivi/annuler/"), "/reservation/suivi/annuler/")
        self.assertEqual(masquer("/reservation/suivi/"), "/reservation/suivi/")
