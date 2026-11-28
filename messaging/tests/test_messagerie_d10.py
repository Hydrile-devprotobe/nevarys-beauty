"""D10 — messagerie, tickets, pièces jointes, délai 24 h ouvrées, satisfaction, notifications internes."""

import io
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from customers.models import ConsentementClient, TypeConsentement
from customers.tests.test_comptes import inscrit
from messaging import services
from messaging.models import (
    Categorie,
    Conversation,
    Notification,
    ParametresNotifications,
    PieceJointe,
    Satisfaction,
    StatutConversation,
)
from operations.outbox import mettre_en_file
from payments.tests.outils import catalogue, passer_commande

DOUALA = ZoneInfo("Africa/Douala")


def png(taille=(8, 8)):
    flux = io.BytesIO()
    Image.new("RGB", taille, "purple").save(flux, "PNG")
    return flux.getvalue()


def fichier(nom="photo.png", contenu=None, type_="image/png"):
    return SimpleUploadedFile(nom, contenu if contenu is not None else png(), content_type=type_)


class Base(TestCase):
    def setUp(self):
        import tempfile

        self.dossier = tempfile.mkdtemp()
        self.reglage = override_settings(NEVARYS_PIECES_ROOT=__import__("pathlib").Path(self.dossier))
        self.reglage.enable()
        self.addCleanup(self.reglage.disable)
        self.marche, self.zone, self.variante = catalogue(stock=20)
        self.navigateur, self.client_compte = inscrit(email="aicha@example.com")

    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav


class DelaiTests(TestCase):
    def test_vingt_quatre_heures_ouvrees_sautent_le_week_end(self):
        lundi = datetime(2026, 11, 23, 10, 0, tzinfo=DOUALA)  # un lundi
        self.assertEqual(services.echeance(lundi), datetime(2026, 11, 24, 10, 0, tzinfo=DOUALA).astimezone(UTC))
        vendredi = datetime(2026, 11, 27, 15, 0, tzinfo=DOUALA)
        self.assertEqual(services.echeance(vendredi), datetime(2026, 11, 30, 15, 0, tzinfo=DOUALA).astimezone(UTC))
        samedi = datetime(2026, 11, 28, 9, 0, tzinfo=DOUALA)
        self.assertEqual(services.echeance(samedi), datetime(2026, 12, 1, 9, 0, tzinfo=DOUALA).astimezone(UTC))


class PiecesJointesTests(Base):
    def test_images_et_pdf_valides_acceptes(self):
        for contenu in (png(), b"\xff\xd8\xff\xe0" + b"0" * 10, b"%PDF-1.4\n1 0 obj<<>>endobj"):
            nom = "x"
            if contenu.startswith(b"\xff\xd8"):
                continue  # un JPEG sans données d'image n'est pas décodable : refusé plus bas
            type_, _c = services.valider_fichier(fichier(nom, contenu))
            self.assertIn(type_, ("png", "pdf"))

    def test_jpeg_reel_accepte(self):
        flux = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(flux, "JPEG")
        self.assertEqual(services.valider_fichier(fichier("p.jpg", flux.getvalue(), "image/jpeg"))[0], "jpeg")

    def test_refus_format_taille_corruption_et_contenu_actif(self):
        cas = {
            "exécutable déguisé en image": fichier("virus.png", b"MZ\x90\x00" + b"0" * 50),
            "html": fichier("page.pdf", b"<html><script>alert(1)</script>", "application/pdf"),
            "trop gros": fichier("gros.pdf", b"%PDF-1.4" + b"0" * (5 * 1024 * 1024), "application/pdf"),
            "image corrompue": fichier("c.png", b"\x89PNG\r\n\x1a\n" + b"garbage"),
            "pdf actif": fichier("a.pdf", b"%PDF-1.4 /OpenAction /JavaScript (app.alert)", "application/pdf"),
        }
        for nom, f in cas.items():
            with self.subTest(nom), self.assertRaises(services.MessagerieRefusee):
                services.valider_fichier(f)

    def test_le_nom_et_le_type_annonces_ne_sont_jamais_crus(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte,
            email="aicha@example.com",
            nom="Aïcha",
            sujet="Photo",
            texte="Voici",
            fichiers=[fichier("../../etc/passwd.png", png(), "text/html")],
        )
        piece = PieceJointe.objects.get()
        self.assertEqual(piece.type_mime, "image/png")
        self.assertNotIn("/", piece.nom_original)
        self.assertTrue((__import__("pathlib").Path(self.dossier) / piece.cle).exists())
        self.assertIsNotNone(conversation)

    def test_au_plus_trois_pieces_et_validation_avant_ecriture(self):
        with self.assertRaises(services.MessagerieRefusee):
            services.ouvrir(
                client=None,
                email="a@example.com",
                nom="Aïcha",
                sujet="Test",
                texte="Bonjour",
                fichiers=[fichier() for _i in range(4)],
            )
        with self.assertRaises(services.MessagerieRefusee):
            services.ouvrir(
                client=None,
                email="a@example.com",
                nom="Aïcha",
                sujet="Test",
                texte="Bonjour",
                fichiers=[fichier(), fichier("v.png", b"MZ00")],
            )
        self.assertFalse(PieceJointe.objects.exists())
        self.assertFalse(list(__import__("pathlib").Path(self.dossier).iterdir()))


class ConversationTests(Base):
    def test_ouverture_et_echeance(self):
        conversation, jeton = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        self.assertIsNone(jeton)
        self.assertEqual((conversation.statut, conversation.categorie), ("ouverte", "message"))
        self.assertIsNotNone(conversation.echeance_reponse)
        self.assertEqual(conversation.messages.count(), 1)

    def test_visiteur_recoit_un_jeton_prive_dont_seule_l_empreinte_est_stockee(self):
        conversation, jeton = services.ouvrir(
            client=None, email="v@example.com", nom="Visiteur", sujet="Contact", texte="Bonjour"
        )
        self.assertNotIn(jeton, conversation.jeton_empreinte)
        self.assertEqual(services.par_jeton(jeton), conversation)
        self.assertIsNone(services.par_jeton("faux"))
        self.assertIsNone(services.par_jeton("x" * 100))

    def test_reponse_equipe_repousse_l_echeance_notifie_et_trace(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        agent = creer_compte(email="log@example.com", role=LOGISTIQUE)
        services.repondre_equipe(conversation, agent, "Bonjour, voici la réponse.")
        conversation.refresh_from_db()
        self.assertEqual(
            (conversation.statut, conversation.echeance_reponse, conversation.assignee), ("attente_client", None, agent)
        )
        self.assertIsNotNone(conversation.premiere_reponse_le)
        self.assertEqual(Notification.objects.get().type, "messagerie")
        services.repondre_client(conversation, "Merci !")
        conversation.refresh_from_db()
        self.assertEqual(conversation.statut, StatutConversation.OUVERTE)
        self.assertIsNotNone(conversation.echeance_reponse)

    def test_note_interne_invisible_du_client_et_sans_notification(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        agent = creer_compte(email="log@example.com", role=LOGISTIQUE)
        services.repondre_equipe(conversation, agent, "Client difficile, prudence.", interne=True)
        page = self.navigateur.get(f"/compte/messagerie/{conversation.pk}/").content.decode()
        self.assertNotIn("Client difficile", page)
        self.assertFalse(Notification.objects.exists())
        conversation.refresh_from_db()
        self.assertEqual(conversation.statut, StatutConversation.OUVERTE)

    def test_satisfaction_seulement_apres_resolution_et_une_fois(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        with self.assertRaises(services.MessagerieRefusee):
            services.noter(conversation, 5)
        services.changer_statut(
            conversation, StatutConversation.RESOLUE, creer_compte(email="d@example.com", role=DIRECTION)
        )
        conversation.refresh_from_db()
        with self.assertRaises(services.MessagerieRefusee):
            services.noter(conversation, 9)
        services.noter(conversation, 4, "Rapide")
        with self.assertRaises(services.MessagerieRefusee):
            services.noter(conversation, 5)
        autre, _j = services.ouvrir(client=None, email="v@example.com", nom="Visiteur", sujet="Autre", texte="Bonjour")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Satisfaction.objects.create(conversation=autre, note=7)

    def test_conversation_fermee_refuse_les_messages(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        services.changer_statut(
            conversation, StatutConversation.FERMEE, creer_compte(email="d@example.com", role=DIRECTION)
        )
        with self.assertRaises(services.MessagerieRefusee):
            services.repondre_client(conversation, "Encore ?")

    def test_validations_du_sujet_et_du_texte(self):
        for kw in ({"sujet": "x"}, {"texte": " "}, {"nom": "A"}, {"email": "pas-un-mail"}):
            args = {"client": None, "email": "a@example.com", "nom": "Aïcha", "sujet": "Sujet", "texte": "Texte"} | kw
            with self.subTest(kw), self.assertRaises(services.MessagerieRefusee):
                services.ouvrir(**args)


class NotificationsTests(Base):
    def test_evenement_de_commande_cree_une_notification_idempotente(self):
        mettre_en_file("expedition", "expedition:1", "aicha@example.com", commande="1")
        mettre_en_file("expedition", "expedition:1", "aicha@example.com", commande="1")  # rejeu
        mettre_en_file("recu", "recu:2", "inconnu@example.com", commande="2")  # pas de compte
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(Notification.objects.get().titre, "Commande expédiée")

    def test_parametres_desactivent_un_type(self):
        ParametresNotifications.objects.update_or_create(pk=1, defaults={"commandes_actives": False})
        mettre_en_file("recu", "recu:3", "aicha@example.com", commande="3")
        self.assertFalse(Notification.objects.exists())

    def test_campagne_marketing_cible_uniquement_les_clients_consentants(self):
        autre, c2 = inscrit(email="bintou@example.com")
        ConsentementClient.objects.create(client=self.client_compte, type=TypeConsentement.ACTUALITES, accorde=True)
        ConsentementClient.objects.create(client=c2, type=TypeConsentement.ACTUALITES, accorde=True)
        ConsentementClient.objects.create(
            client=c2, type=TypeConsentement.ACTUALITES, accorde=False
        )  # retrait ultérieur
        campagne = services.envoyer_campagne(
            "Nouveautés", "Découvrez la collection", "/boutique/", creer_compte(email="c@example.com", role=CATALOGUE)
        )
        self.assertEqual(campagne.destinataires, 1)
        self.assertEqual(Notification.objects.get().client, self.client_compte)
        self.assertEqual(autre.get("/compte/notifications/").status_code, 200)


class PagesBeautyTests(Base):
    def test_contact_visiteur_lien_prive_et_reponse(self):
        nav = client_beauty()
        self.assertContains(nav.get("/contact/"), "24 heures ouvrées")
        reponse = nav.post(
            "/contact/",
            {
                "nom": "Visiteur Test",
                "email": "v@example.com",
                "sujet": "Question livraison",
                "texte": "Livrez-vous à Kribi ?",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        lien = reponse["Location"]
        agent = creer_compte(email="log@example.com", role=LOGISTIQUE)
        conversation = Conversation.objects.get()
        services.repondre_equipe(conversation, agent, "Pas encore, mais bientôt.")
        page = nav.get(lien).content.decode()
        self.assertIn("Pas encore, mais bientôt.", page)
        self.assertEqual(client_beauty().get("/contact/jeton-invente/").status_code, 404)
        nav.post(lien, {"texte": "Merci"})
        self.assertEqual(conversation.messages.count(), 3)

    def test_contact_validations_et_limite_par_ip(self):
        nav = client_beauty()
        self.assertEqual(nav.post("/contact/", {"nom": "V", "email": "x", "sujet": "a", "texte": ""}).status_code, 422)
        with override_settings(NEVARYS_MESSAGES_PAR_HEURE=2):
            for _i in range(2):
                nav.post(
                    "/contact/", {"nom": "Visiteur", "email": "v@example.com", "sujet": "Sujet", "texte": "Bonjour"}
                )
            self.assertContains(
                nav.post(
                    "/contact/", {"nom": "Visiteur", "email": "v@example.com", "sujet": "Sujet", "texte": "Bonjour"}
                ),
                "Trop de messages",
                status_code=422,
            )

    def test_messagerie_du_compte_ticket_exige_une_commande_et_cloisonne_les_clients(self):
        commande, _t = passer_commande(self.marche)
        from orders.models import Commande

        Commande.objects.filter(pk=commande.pk).update(client=self.client_compte)
        self.assertEqual(
            self.navigateur.post(
                "/compte/messagerie/nouvelle/",
                {"categorie": "ticket", "sujet": "Colis abîmé", "texte": "Photo jointe", "commande": ""},
            ).status_code,
            422,
        )
        reponse = self.navigateur.post(
            "/compte/messagerie/nouvelle/",
            {
                "categorie": "ticket",
                "sujet": "Colis abîmé",
                "texte": "Photo jointe",
                "commande": commande.reference,
                "pieces": fichier(),
            },
        )
        self.assertEqual(reponse.status_code, 302)
        conversation = Conversation.objects.get()
        self.assertEqual((conversation.categorie, conversation.commande_id), (Categorie.TICKET, commande.pk))
        self.assertContains(self.navigateur.get(reponse["Location"]), "photo.png")
        piece = PieceJointe.objects.get()
        telecharge = self.navigateur.get(f"/compte/messagerie/piece/{piece.pk}/")
        self.assertEqual(
            (telecharge.status_code, telecharge["Content-Type"], telecharge["X-Content-Type-Options"]),
            (200, "image/png", "nosniff"),
        )
        self.assertIn("attachment", telecharge["Content-Disposition"])
        autre, _c = inscrit(email="bintou@example.com")
        self.assertEqual(autre.get(f"/compte/messagerie/{conversation.pk}/").status_code, 404)
        self.assertEqual(autre.get(f"/compte/messagerie/piece/{piece.pk}/").status_code, 404)
        self.assertEqual(client_beauty().get("/compte/messagerie/").status_code, 302)

    def test_marquage_lu_notification_detail_et_tout_lire(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        services.repondre_equipe(conversation, creer_compte(email="log@example.com", role=LOGISTIQUE), "Réponse")
        self.assertContains(self.navigateur.get("/compte/messagerie/"), "1 réponse non lue")
        self.navigateur.get(f"/compte/messagerie/{conversation.pk}/")
        self.assertEqual(services.non_lus(self.client_compte), 0)
        n = Notification.objects.get()
        self.assertContains(self.navigateur.get("/compte/notifications/"), "Réponse à votre demande")
        self.navigateur.get(f"/compte/notifications/{n.pk}/")
        n.refresh_from_db()
        self.assertIsNotNone(n.lue_le)
        autre, _c = inscrit(email="bintou@example.com")
        self.assertEqual(autre.get(f"/compte/notifications/{n.pk}/").status_code, 404)

    def test_notation_par_le_client(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte, email="aicha@example.com", nom="Aïcha", sujet="Question", texte="Bonjour"
        )
        services.changer_statut(
            conversation, StatutConversation.RESOLUE, creer_compte(email="d@example.com", role=DIRECTION)
        )
        self.assertContains(
            self.navigateur.get(f"/compte/messagerie/{conversation.pk}/"), "Cette réponse vous a-t-elle aidé"
        )
        self.navigateur.post(
            f"/compte/messagerie/{conversation.pk}/", {"action": "noter", "note": "5", "commentaire": "Parfait"}
        )
        self.assertEqual(conversation.satisfaction.note, 5)


class WorkshopTests(Base):
    def conversation(self, categorie=Categorie.TICKET):
        return services.ouvrir(
            client=self.client_compte,
            email="aicha@example.com",
            nom="Aïcha",
            sujet="Colis",
            texte="Bonjour",
            categorie=categorie,
        )[0]

    def test_droits_par_role(self):
        chemins = ["/tickets/", "/messagerie/", "/satisfaction/"]
        for n, role in enumerate((LOGISTIQUE, DIRECTION)):
            nav = self.connecte(role, f"ok{n}@example.com")
            for chemin in chemins:
                self.assertEqual(nav.get(chemin).status_code, 200, chemin)
        cat = self.connecte(CATALOGUE, "cat@example.com")
        for chemin in chemins:
            self.assertEqual(cat.get(chemin).status_code, 403, chemin)
        self.assertEqual(cat.get("/notifications/marketing/").status_code, 200)
        self.assertEqual(cat.get("/notifications/parametres/").status_code, 403)
        log = self.connecte(LOGISTIQUE, "log@example.com")
        self.assertEqual(log.get("/notifications/marketing/").status_code, 403)
        self.assertEqual(log.get("/notifications/parametres/").status_code, 403)

    def test_traitement_d_un_ticket(self):
        conversation = self.conversation()
        log = self.connecte(LOGISTIQUE, "log@example.com")
        self.assertContains(log.get("/tickets/"), "Colis")
        self.assertNotContains(log.get("/messagerie/"), "Colis")
        url = f"/messagerie/{conversation.pk}/"
        log.post(url, {"action": "repondre", "texte": "Nous enquêtons.", "pieces": fichier("preuve.png")})
        conversation.refresh_from_db()
        self.assertEqual(conversation.statut, "attente_client")
        self.assertContains(log.get(url), "preuve.png")
        log.post(url, {"action": "note_interne", "texte": "Voir transporteur"})
        log.post(url, {"action": "resoudre"})
        conversation.refresh_from_db()
        self.assertEqual(conversation.statut, "resolue")
        log.post(url, {"action": "rouvrir"})
        log.post(url, {"action": "prendre"})
        conversation.refresh_from_db()
        self.assertEqual((conversation.statut, conversation.assignee.email), ("ouverte", "log@example.com"))
        self.assertEqual(log.post(url, {"action": "repondre", "texte": ""}).status_code, 422)

    def test_en_retard_filtre_et_affichage(self):
        conversation = self.conversation()
        Conversation.objects.filter(pk=conversation.pk).update(echeance_reponse=timezone.now() - timedelta(hours=1))
        log = self.connecte(LOGISTIQUE, "log@example.com")
        self.assertContains(log.get("/tickets/?statut=retard"), "en retard")

    def test_telechargement_de_piece_reserve_au_workshop_autorise(self):
        conversation, _j = services.ouvrir(
            client=self.client_compte,
            email="aicha@example.com",
            nom="Aïcha",
            sujet="Colis",
            texte="Photo",
            fichiers=[fichier()],
        )
        piece = PieceJointe.objects.get()
        self.assertEqual(
            self.connecte(LOGISTIQUE, "log@example.com").get(f"/messagerie/piece/{piece.pk}/")["Content-Type"],
            "image/png",
        )
        self.assertEqual(
            self.connecte(CATALOGUE, "cat@example.com").get(f"/messagerie/piece/{piece.pk}/").status_code, 403
        )
        self.assertEqual(
            client_beauty().get(f"/messagerie/piece/{piece.pk}/").status_code, 404
        )  # route absente côté BEAUTY
        self.assertIsNotNone(conversation)

    def test_satisfaction_indicateurs(self):
        conversation = self.conversation()
        agent = creer_compte(email="log@example.com", role=LOGISTIQUE)
        services.repondre_equipe(conversation, agent, "Réponse")
        services.changer_statut(conversation, StatutConversation.RESOLUE, agent)
        conversation.refresh_from_db()
        services.noter(conversation, 4, "Bien")
        direction = self.connecte(DIRECTION, "d@example.com")
        page = direction.get("/satisfaction/").content.decode()
        self.assertIn("4,0/5", page)
        self.assertIn("100 %", page)

    def test_campagne_et_parametres_audites(self):
        from operations.models import AuditEvent

        cat = self.connecte(CATALOGUE, "cat@example.com")
        self.assertContains(
            cat.post("/notifications/marketing/", {"titre": "T", "texte": "Texte", "lien": "https://evil.example"}),
            "Lien interne",
        )
        cat.post("/notifications/marketing/", {"titre": "Nouveautés", "texte": "Texte", "lien": "/boutique/"})
        self.assertEqual(Notification.objects.count(), 0)  # personne n'a consenti
        direction = self.connecte(DIRECTION, "d@example.com")
        self.assertContains(direction.get("/notifications/parametres/"), "non activée")
        direction.post("/notifications/parametres/", {"commandes_actives": "on", "messagerie_active": "on"})
        parametres = ParametresNotifications.charger()
        self.assertFalse(parametres.marketing_actif)
        self.assertTrue(AuditEvent.objects.filter(details__evenement="parametres").exists())
