"""D11 — contenus éditoriaux : publication contrôlée (droits), planification, vidéo avec Range, FAQ, statistiques."""

import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from contents import services
from contents.models import Contenu, QuestionFAQ, StatutContenu, TypeContenu
from contents.templatetags.contenus import corps_html

CORPS = (
    "## Routine du soir\n\nNettoyez la peau, puis appliquez le sérum avec douceur sur tout le visage."
    "\n\n- Nettoyer\n- Hydrater"
)
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2000


def contenu(**kw):
    defauts = {
        "type": TypeContenu.ARTICLE,
        "slug": f"c-{Contenu.objects.count() + 1}",
        "titre": "Bien démarrer",
        "chapo": "Un guide simple.",
        "corps": CORPS,
        "droits_verifies": True,
        "droits_note": "Rédigé par l'équipe NÉVARYS",
    }
    defauts.update(kw)
    return Contenu.objects.create(**defauts)


class Base(TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        reglage = override_settings(NEVARYS_VIDEOS_ROOT=Path(self.dossier))
        reglage.enable()
        self.addCleanup(reglage.disable)
        self.agent = creer_compte(email="cat@example.com", role=CATALOGUE)

    def connecte(self, role, email):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav


class RenduTests(TestCase):
    def test_html_saisi_est_echappe(self):
        sortie = str(corps_html("<script>alert(1)</script>\n\n## <b>Titre</b>\n\n- <i>a</i>"))
        self.assertNotIn("<script>", sortie)
        self.assertNotIn("<b>", sortie)
        self.assertIn("&lt;script&gt;", sortie)
        self.assertIn("<h2>", sortie)
        self.assertIn("<ul><li>", sortie)

    def test_paragraphes_titres_et_listes(self):
        sortie = str(corps_html(CORPS))
        self.assertIn("<h2>Routine du soir</h2>", sortie)
        self.assertIn("<p>Nettoyez", sortie)
        self.assertIn("<li>Hydrater</li>", sortie)


class PublicationTests(Base):
    def test_droits_obligatoires_contrainte_service_et_base(self):
        c = contenu(droits_verifies=False, droits_note="")
        with self.assertRaises(services.ContenuRefuse) as ctx:
            services.publier(c, self.agent)
        self.assertIn("droits", str(ctx.exception))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Contenu.objects.filter(pk=c.pk).update(statut=StatutContenu.PUBLIE)

    def test_controles_texte_chapeau_et_video(self):
        self.assertTrue(services.controles(contenu(corps="court")))
        self.assertTrue(services.controles(contenu(chapo="")))
        self.assertIn("fichier vidéo", [str(m) for m in services.controles(contenu(type=TypeContenu.VIDEO, corps=""))])

    def test_publication_immediate_et_planifiee(self):
        c = contenu()
        services.publier(c, self.agent)
        c.refresh_from_db()
        self.assertEqual(c.statut, StatutContenu.PUBLIE)
        self.assertTrue(c.visible)
        futur = contenu(titre="Plus tard")
        services.publier(futur, self.agent, timezone.now() + timedelta(days=2))
        futur.refresh_from_db()
        self.assertEqual(futur.statut, StatutContenu.PLANIFIE)
        self.assertFalse(futur.visible)
        self.assertEqual(client_beauty().get(f"/conseils/{futur.slug}/").status_code, 404)
        Contenu.objects.filter(pk=futur.pk).update(publie_le=timezone.now() - timedelta(minutes=1))
        self.assertEqual(
            client_beauty().get(f"/conseils/{futur.slug}/").status_code, 200
        )  # l'heure est venue : sans action

    def test_depublier_et_archiver_retirent_de_beauty(self):
        c = services.publier(contenu(), self.agent)
        self.assertEqual(client_beauty().get(f"/conseils/{c.slug}/").status_code, 200)
        services.depublier(c, self.agent)
        self.assertEqual(client_beauty().get(f"/conseils/{c.slug}/").status_code, 404)
        services.publier(c, self.agent)
        services.depublier(c, self.agent, archiver=True)
        c.refresh_from_db()
        self.assertEqual(c.statut, StatutContenu.ARCHIVE)


class VideoTests(Base):
    def video(self, **kw):
        c = contenu(type=TypeContenu.VIDEO, corps="", slug="tuto-video", titre="Tutoriel", **kw)
        services.enregistrer_video(c, SimpleUploadedFile("t.mp4", MP4, "video/mp4"))
        c.refresh_from_db()
        return c

    def test_formats_et_taille_valides(self):
        c = contenu(type=TypeContenu.VIDEO, corps="")
        for nom, contenu_ in (("a.mp4", b"MZ\x90\x00" * 10), ("b.mp4", b"<html>" * 10)):
            with self.subTest(nom), self.assertRaises(services.ContenuRefuse):
                services.enregistrer_video(c, SimpleUploadedFile(nom, contenu_, "video/mp4"))
        with override_settings(NEVARYS_VIDEO_MAX_OCTETS=100), self.assertRaises(services.ContenuRefuse):
            services.enregistrer_video(c, SimpleUploadedFile("g.mp4", MP4, "video/mp4"))
        webm = SimpleUploadedFile("w.webm", b"\x1aE\xdf\xa3" + b"0" * 100, "video/webm")
        services.enregistrer_video(c, webm)
        self.assertEqual(c.video_type, "video/webm")

    def test_remplacement_supprime_l_ancien_fichier(self):
        c = self.video()
        ancien = c.video_cle
        services.enregistrer_video(c, SimpleUploadedFile("n.mp4", MP4, "video/mp4"))
        self.assertFalse((Path(self.dossier) / ancien).exists())

    def test_flux_complet_range_et_invisibles(self):
        c = self.video()
        self.assertEqual(client_beauty().get(f"/conseils/{c.slug}/video/").status_code, 404)  # brouillon
        services.publier(c, self.agent)
        nav = client_beauty()
        complet = nav.get(f"/conseils/{c.slug}/video/")
        self.assertEqual((complet.status_code, complet["Accept-Ranges"]), (200, "bytes"))
        partiel = nav.get(f"/conseils/{c.slug}/video/", headers={"Range": "bytes=0-99"})
        self.assertEqual((partiel.status_code, partiel["Content-Range"]), (206, f"bytes 0-99/{len(MP4)}"))
        self.assertEqual(len(b"".join(partiel.streaming_content)), 100)
        fin = nav.get(f"/conseils/{c.slug}/video/", headers={"Range": "bytes=-10"})
        self.assertEqual(len(b"".join(fin.streaming_content)), 10)
        self.assertEqual(nav.get(f"/conseils/{c.slug}/video/", headers={"Range": "bytes=99999-"}).status_code, 416)
        self.assertEqual(partiel["X-Content-Type-Options"], "nosniff")
        self.assertContains(nav.get(f"/conseils/{c.slug}/"), "<video")


class PagesBeautyTests(Base):
    def test_liste_filtres_et_detail_compte_une_vue_par_session(self):
        a = services.publier(contenu(titre="Article un"), self.agent)
        services.publier(contenu(titre="Tuto deux", type=TypeContenu.TUTORIEL), self.agent)
        contenu(titre="Brouillon caché")
        nav = client_beauty()
        page = nav.get("/conseils/").content.decode()
        self.assertIn("Article un", page)
        self.assertNotIn("Brouillon caché", page)
        self.assertNotIn("Article un", nav.get("/conseils/?type=tutoriel").content.decode())
        nav.get(f"/conseils/{a.slug}/")
        nav.get(f"/conseils/{a.slug}/")
        a.refresh_from_db()
        self.assertEqual(a.vues, 1)
        client_beauty().get(f"/conseils/{a.slug}/")
        a.refresh_from_db()
        self.assertEqual(a.vues, 2)

    def test_a_propos_texte_provisoire_puis_publie(self):
        page = client_beauty().get("/a-propos/").content.decode()
        self.assertIn("en cours de rédaction", page)
        services.publier(contenu(type=TypeContenu.PAGE, slug="a-propos", titre="Notre histoire"), self.agent)
        self.assertContains(client_beauty().get("/a-propos/"), "Notre histoire")

    def test_faq_groupee_et_seules_les_publiees(self):
        QuestionFAQ.objects.create(
            categorie="livraison", question="Livrez-vous à Douala ?", reponse="Oui.", publiee=True
        )
        QuestionFAQ.objects.create(
            categorie="retours", question="Question cachée ?", reponse="Brouillon.", publiee=False
        )
        page = client_beauty().get("/faq/").content.decode()
        self.assertIn("Livrez-vous à Douala", page)
        self.assertNotIn("Question cachée", page)
        self.assertIn("<details", page)


class WorkshopTests(Base):
    def test_droits(self):
        cat = self.connecte(CATALOGUE, "c1@example.com")
        for chemin in (
            "/contenus/",
            "/contenus/videos/",
            "/contenus/publies/",
            "/contenus/planification/",
            "/contenus/statistiques/",
            "/faq-interne/",
        ):
            self.assertEqual(cat.get(chemin).status_code, 200, chemin)
        log = self.connecte(LOGISTIQUE, "l1@example.com")
        self.assertEqual(log.get("/contenus/").status_code, 403)
        self.assertEqual(log.get("/faq-interne/").status_code, 200)  # la FAQ est tenue par l'équipe
        self.assertEqual(self.connecte(DIRECTION, "d1@example.com").get("/contenus/statistiques/").status_code, 200)

    def test_creation_controle_publication_et_planification(self):
        cat = self.connecte(CATALOGUE, "c1@example.com")
        corps = {
            "action": "enregistrer",
            "type": "article",
            "titre": "Soin du soir",
            "chapo": "Le geste simple.",
            "corps": CORPS,
            "droits_note": "",
        }
        cat.post("/contenus/nouveau/", corps)
        c = Contenu.objects.get()
        self.assertEqual((c.statut, c.slug), ("brouillon", "soin-du-soir"))
        refus = cat.post(f"/contenus/{c.pk}/", {"action": "publier"})
        self.assertContains(refus, "droits", status_code=422)
        cat.post(f"/contenus/{c.pk}/", {**corps, "droits_verifies": "on", "droits_note": "Texte original"})
        cat.post(
            f"/contenus/{c.pk}/",
            {"action": "publier", "publie_le": (timezone.localtime() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")},
        )
        c.refresh_from_db()
        self.assertEqual(c.statut, StatutContenu.PLANIFIE)
        self.assertContains(cat.get("/contenus/planification/"), "Soin du soir")
        cat.post(f"/contenus/{c.pk}/", {"action": "depublier"})
        cat.post(f"/contenus/{c.pk}/", {"action": "publier"})
        c.refresh_from_db()
        self.assertEqual(c.statut, StatutContenu.PUBLIE)
        self.assertContains(cat.get("/contenus/publies/"), "Soin du soir")

    def test_televersement_video_refuse_un_faux_fichier(self):
        cat = self.connecte(CATALOGUE, "c1@example.com")
        base = {
            "action": "enregistrer",
            "type": "video",
            "titre": "Tuto",
            "chapo": "Court.",
            "corps": "",
            "droits_note": "x",
        }
        cat.post("/contenus/nouveau/", {**base, "video": SimpleUploadedFile("v.mp4", b"MZ" * 100, "video/mp4")})
        c = Contenu.objects.get()
        self.assertEqual(c.video_cle, "")
        cat.post(f"/contenus/{c.pk}/", {**base, "video": SimpleUploadedFile("v.mp4", MP4, "video/mp4")})
        c.refresh_from_db()
        self.assertTrue(c.video_cle)

    def test_faq_creation_publication_suppression(self):
        log = self.connecte(LOGISTIQUE, "l1@example.com")
        log.post(
            "/faq-interne/",
            {
                "categorie": "livraison",
                "question": "Quel délai ?",
                "reponse": "48 h à Douala.",
                "ordre": "1",
                "publiee": "on",
            },
        )
        q = QuestionFAQ.objects.get()
        self.assertContains(client_beauty().get("/faq/"), "Quel délai")
        log.post(f"/faq-interne/{q.pk}/", {"action": "supprimer"})
        self.assertFalse(QuestionFAQ.objects.exists())

    def test_statistiques(self):
        c = services.publier(contenu(), self.agent)
        client_beauty().get(f"/conseils/{c.slug}/")
        self.assertContains(self.connecte(CATALOGUE, "c2@example.com").get("/contenus/statistiques/"), c.titre)
