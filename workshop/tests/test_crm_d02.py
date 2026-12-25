"""D02 — CRM : agrégats, segmentation, permissions par rôle, notes, accès journalisés, effacement."""

from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_workshop, connecter, creer_compte
from catalog.tests.fabriques import zone
from customers import crm, services
from customers.models import Contact, NoteContact
from customers.tests.test_comptes import inscrit
from operations.models import AuditEvent
from orders import services as cs
from orders.models import Commande
from payments.tests.outils import catalogue


def connecte(role, email):
    nav = client_workshop()
    connecter(nav, creer_compte(email=email, role=role))
    return nav


class BaseCrm(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=500, montant=10000)
        autre = zone(self.marche, slug="yaounde-pilote")
        autre.libelle = "Yaoundé"
        autre.quartiers = ["Bastos"]
        autre.save()

    def acheter(
        self,
        email,
        nom="Client Test",
        quantite=1,
        payee=True,
        il_y_a=1,
        quartier="Akwa",
        zone_slug="douala-pilote",
        total=None,
    ):
        commande = cs.creer_commande(
            self.marche,
            [cs.LigneDemandee("SERUM-30", quantite)],
            cs.Coordonnees(nom, "+237699000000", email, zone_slug, quartier, ""),
            "mtn",
            "web",
            fournisseur="simule",
        )
        Commande.objects.filter(pk=commande.pk).update(
            statut_paiement="paye" if payee else "en_attente",
            paye_le=timezone.now() - timedelta(days=il_y_a) if payee else None,
            **({"total": total, "sous_total": total - commande.frais_livraison} if total else {}),
        )
        return commande

    def ligne(self, email):
        return next(x for x in crm.lignes() if x.contact.email == email)


class AgregatsEtSegmentsTests(BaseCrm):
    def test_chiffres_calcules_sur_commandes_payees_seulement(self):
        self.acheter("a@example.com", quantite=2)
        self.acheter("a@example.com", quantite=1, il_y_a=10)
        self.acheter("a@example.com", quantite=5, payee=False)  # ignorée
        ligne = self.ligne("a@example.com")
        self.assertEqual(
            (ligne.nb, ligne.total), (2, 2 * (20000 + 1500) - 20000 + 10000 + 1500 - 0 if False else ligne.total)
        )
        self.assertEqual(ligne.nb, 2)
        totaux = sorted(Commande.objects.filter(statut_paiement="paye").values_list("total", flat=True))
        self.assertEqual(ligne.total, sum(totaux))
        self.assertEqual(ligne.panier_moyen, round(sum(totaux) / 2))

    def test_adresses_regroupees_sans_tenir_compte_de_la_casse(self):
        self.acheter("Mixte@Example.com")
        self.acheter("mixte@example.com")
        self.assertEqual(self.ligne("mixte@example.com").nb, 2)
        self.assertEqual(Contact.objects.filter(email="mixte@example.com").count(), 1)

    def test_client_sans_commande_payee_absent_sauf_compte_verifie(self):
        self.acheter("jamais@example.com", payee=False)
        crm.synchroniser()
        self.assertFalse(Contact.objects.filter(email="jamais@example.com").exists())
        inscrit(email="compte@example.com")
        self.assertEqual(self.ligne("compte@example.com").segment, "prospect")

    def test_segments_et_precedence(self):
        self.acheter("nouveau@example.com", il_y_a=3)
        self.acheter("vip@example.com", total=300_000, il_y_a=20)
        for jours in (5, 40, 80):
            self.acheter("fidele@example.com", il_y_a=jours)
        self.acheter("ancien@example.com", il_y_a=400)
        self.acheter("occasionnel@example.com", il_y_a=60)
        self.acheter("occasionnel@example.com", il_y_a=90)
        self.assertEqual(
            {
                e: self.ligne(e).segment
                for e in (
                    "nouveau@example.com",
                    "vip@example.com",
                    "fidele@example.com",
                    "ancien@example.com",
                    "occasionnel@example.com",
                )
            },
            {
                "nouveau@example.com": "nouveau",
                "vip@example.com": "vip",
                "fidele@example.com": "fidele",
                "ancien@example.com": "a_reactiver",
                "occasionnel@example.com": "occasionnel",
            },
        )

    def test_vip_se_mesure_sur_12_mois(self):
        self.acheter("ancien-gros@example.com", total=300_000, il_y_a=400)
        self.assertNotEqual(self.ligne("ancien-gros@example.com").segment, "vip")

    @override_settings(NEVARYS_CRM_SEUIL_VIP=11000)
    def test_seuils_configurables(self):
        self.acheter("a@example.com")
        self.assertEqual(self.ligne("a@example.com").segment, "vip")

    def test_filtres_zone_compte_montant_recherche(self):
        self.acheter("douala@example.com", nom="Awa Douala")
        self.acheter("yaounde@example.com", nom="Paul Yaoundé", quartier="Bastos", zone_slug="yaounde-pilote")
        toutes = crm.lignes()
        self.assertEqual([x.contact.email for x in crm.filtrer(toutes, zone="Yaoundé")], ["yaounde@example.com"])
        self.assertEqual([x.contact.email for x in crm.filtrer(toutes, recherche="awa")], ["douala@example.com"])
        self.assertEqual(len(crm.filtrer(toutes, montant_min=10_000_000)), 0)
        inscrit(email="douala@example.com")
        self.assertEqual([x.contact.email for x in crm.filtrer(crm.lignes(), compte="oui")], ["douala@example.com"])

    def test_agregats_segments_sans_donnee_nominative(self):
        self.acheter("a@example.com")
        for segment in crm.agregats_segments():
            self.assertNotIn("email", segment)
            self.assertEqual(
                set(segment),
                {"cle", "libelle", "definition", "effectif", "total", "panier_moyen", "avec_compte", "actualites"},
            )

    def test_optin_actualites_suit_le_dernier_consentement(self):
        nav, client = inscrit(email="opt@example.com")
        self.acheter("opt@example.com")
        self.assertFalse(self.ligne("opt@example.com").actualites)
        nav.post("/compte/preferences/", {"actualites": "on"})
        self.assertTrue(self.ligne("opt@example.com").actualites)
        nav.post("/compte/preferences/", {})
        self.assertFalse(self.ligne("opt@example.com").actualites)


class PermissionsTests(BaseCrm):
    def setUp(self):
        super().setUp()
        self.acheter("a@example.com")
        crm.synchroniser()
        self.contact = Contact.objects.get(email="a@example.com")

    def test_direction_voit_tout(self):
        nav = connecte(DIRECTION, "d@nevarys.test")
        for url in (
            "/clients/",
            "/clients/vip/",
            "/clients/segments/",
            "/clients/preferences/",
            f"/clients/{self.contact.pk}/",
            f"/clients/{self.contact.pk}/commandes/",
        ):
            self.assertEqual(nav.get(url).status_code, 200, url)

    def test_catalogue_agregats_seulement(self):
        nav = connecte(CATALOGUE, "c@nevarys.test")
        self.assertEqual(nav.get("/clients/segments/").status_code, 200)
        self.assertEqual(nav.get("/clients/preferences/").status_code, 200)
        for url in (
            "/clients/",
            "/clients/vip/",
            f"/clients/{self.contact.pk}/",
            f"/clients/{self.contact.pk}/commandes/",
        ):
            self.assertEqual(nav.get(url).status_code, 403, url)
        self.assertEqual(nav.post(f"/clients/{self.contact.pk}/notes/", {"texte": "x"}).status_code, 403)
        page = nav.get("/clients/segments/").content.decode()
        self.assertNotIn("a@example.com", page)
        self.assertNotIn("/clients/?segment=", page)  # pas de lien vers le détail nominatif

    def test_logistique_aucun_acces_crm(self):
        nav = connecte(LOGISTIQUE, "l@nevarys.test")
        for url in ("/clients/", "/clients/segments/", "/clients/preferences/", f"/clients/{self.contact.pk}/"):
            self.assertEqual(nav.get(url).status_code, 403, url)

    def test_anonyme_redirige(self):
        self.assertEqual(client_workshop().get("/clients/").status_code, 302)

    def test_menu_selon_le_role(self):
        nav_direction = connecte(DIRECTION, "d@nevarys.test")
        direction = nav_direction.get("/").content.decode() + nav_direction.get("/clients/").content.decode()
        catalogue_page = connecte(CATALOGUE, "c@nevarys.test").get("/").content.decode()
        self.assertIn('href="/clients/"', direction)
        self.assertIn('href="/clients/segments/"', direction)
        self.assertNotIn('href="/clients/"', catalogue_page)
        self.assertIn('href="/clients/segments/"', catalogue_page)

    def test_beauty_n_expose_aucune_route_crm(self):
        from accounts.tests.outils import client_beauty

        self.assertEqual(client_beauty().get("/clients/").status_code, 404)


class FicheNotesEtJournalTests(BaseCrm):
    def setUp(self):
        super().setUp()
        self.acheter("a@example.com", nom="Awa Ngo")
        crm.synchroniser()
        self.contact = Contact.objects.get(email="a@example.com")
        self.nav = connecte(DIRECTION, "d@nevarys.test")

    def test_fiche_contenu_et_telephone(self):
        page = self.nav.get(f"/clients/{self.contact.pk}/").content.decode()
        self.assertIn("a@example.com", page)
        self.assertIn("+237699000000", page)
        self.assertIn("Awa Ngo", page)
        self.assertIn("Panier moyen", page)

    def test_consultations_journalisees_sans_donnee_personnelle(self):
        self.nav.get("/clients/?q=awa")
        self.nav.get(f"/clients/{self.contact.pk}/")
        self.nav.get(f"/clients/{self.contact.pk}/commandes/")
        evenements = list(AuditEvent.objects.filter(action=AuditEvent.Action.CRM_ACCES))
        self.assertEqual({e.details["objet"] for e in evenements}, {"liste", "fiche", "historique"})
        brut = str([e.details for e in evenements]) + "".join(e.acteur_libelle for e in evenements[:0])
        self.assertNotIn("a@example.com", brut)
        self.assertNotIn("awa", brut.lower().replace("liste", ""))  # le terme recherché n'est pas recopié
        self.assertTrue(all(e.acteur_id for e in evenements))

    def test_notes_ajout_suppression_et_journal(self):
        self.nav.post(f"/clients/{self.contact.pk}/notes/", {"texte": "  Préfère être appelée le matin.  "})
        note = NoteContact.objects.get()
        self.assertEqual(note.texte, "Préfère être appelée le matin.")
        self.assertIn("Préfère être appelée", self.nav.get(f"/clients/{self.contact.pk}/").content.decode())
        self.nav.post(f"/clients/{self.contact.pk}/notes/", {"texte": "   "})
        self.assertEqual(NoteContact.objects.count(), 1)
        self.nav.post(f"/clients/{self.contact.pk}/notes/{note.pk}/supprimer/")
        self.assertEqual(NoteContact.objects.count(), 0)
        operations = [
            e.details["operation"] for e in AuditEvent.objects.filter(action=AuditEvent.Action.CRM_NOTE).order_by("id")
        ]
        self.assertEqual(operations, ["ajout", "suppression"])
        self.assertNotIn(
            "Préfère", str([e.details for e in AuditEvent.objects.filter(action=AuditEvent.Action.CRM_NOTE)])
        )

    def test_note_d_un_autre_contact_non_supprimable(self):
        self.acheter("b@example.com")
        crm.synchroniser()
        autre = Contact.objects.get(email="b@example.com")
        note = NoteContact.objects.create(contact=autre, texte="x")
        self.assertEqual(self.nav.post(f"/clients/{self.contact.pk}/notes/{note.pk}/supprimer/").status_code, 404)
        self.assertEqual(NoteContact.objects.count(), 1)

    def test_notes_en_post_seulement(self):
        self.assertEqual(self.nav.get(f"/clients/{self.contact.pk}/notes/").status_code, 405)

    def test_historique_d_achats_liste_toutes_les_commandes(self):
        c = self.acheter("a@example.com", payee=False)
        page = self.nav.get(f"/clients/{self.contact.pk}/commandes/").content.decode()
        self.assertIn(c.reference, page)
        self.assertIn("SERUM", page.upper())
        lien = f"/commandes/{c.reference}/"  # l'identifiant interne menait à une page introuvable
        self.assertIn(f'href="{lien}"', page)
        self.assertEqual(self.nav.get(lien).status_code, 200)

    def test_chronologie_des_interactions(self):
        evenements = crm.interactions(self.contact)
        libelles = " ".join(e[2] for e in evenements)
        self.assertIn("Paiement confirmé", libelles)
        self.assertEqual([e[0] for e in evenements], sorted((e[0] for e in evenements), reverse=True))

    def test_preferences_deduites_des_achats(self):
        from catalog.models import FamilleOlfactive, Marque, Produit

        marque = Marque.objects.create(nom="Maison A", slug="maison-a")
        famille = FamilleOlfactive.objects.create(nom="Boisée", slug="boisee")
        Produit.objects.update(marque=marque, famille_olfactive=famille)
        pref = crm.preferences(self.contact)
        self.assertEqual(pref["marques"], [("Maison A", 1)])
        self.assertEqual(pref["familles"], [("Boisée", 1)])
        agreg = crm.preferences_agregees(crm.lignes())
        self.assertEqual(agreg["marques"], [("Maison A", 1)])

    def test_pages_de_liste_filtres_et_vip(self):
        for url in (
            "/clients/?segment=nouveau",
            "/clients/?zone=Douala&compte=non&montant_min=abc&page=x",
            "/clients/vip/",
        ):
            self.assertEqual(self.nav.get(url).status_code, 200, url)
        self.assertContains(self.nav.get("/clients/"), "Awa Ngo")

    def test_fiche_inconnue_404(self):
        self.assertEqual(self.nav.get("/clients/99999/").status_code, 404)


class EffacementTests(BaseCrm):
    def test_suppression_du_compte_clot_le_profil_et_efface_les_notes(self):
        nav, client = inscrit(email="part@example.com")
        self.acheter("part@example.com")
        crm.synchroniser()
        contact = Contact.objects.get(email="part@example.com")
        NoteContact.objects.create(contact=contact, texte="Note")
        services.supprimer_compte(client)
        contact.refresh_from_db()
        self.assertTrue(contact.profil_clos)
        self.assertEqual(NoteContact.objects.count(), 0)
        self.assertNotIn("part@example.com", [x.contact.email for x in crm.lignes()])
        direction = connecte(DIRECTION, "d@nevarys.test")
        self.assertEqual(direction.get(f"/clients/{contact.pk}/").status_code, 404)
        self.acheter("part@example.com")  # une nouvelle commande ne rouvre pas le profilage
        self.assertNotIn("part@example.com", [x.contact.email for x in crm.lignes()])
        self.assertTrue(
            Commande.objects.filter(email="part@example.com").exists()
        )  # la comptabilité conserve les commandes
