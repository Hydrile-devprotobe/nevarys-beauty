"""LOT 04, phase B : candidature, cycle de vie, sessions, limites, permissions, historique."""

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from accounts.roles import DIRECTION, LECTURE, VENTES
from accounts.tests.outils import client_beauty, client_workshop, creer_compte
from affiliation import comptes, cycle
from affiliation.models import Affilie, HistoriqueAffilie, LienAffilie, StatutAffilie
from operations.models import AuditEvent

from .outils import BEAUTY, MDP, actif, candidat, lien_de, ouvrir


class Base(TestCase):
    def setUp(self):
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        self.ventes = creer_compte(email="ventes@nevarys.test", role=VENTES)
        self.lecture = creer_compte(email="lecture@nevarys.test", role=LECTURE)
        ouvrir()


class Candidature(Base):
    def test_fermee_par_defaut_et_refusee(self):
        ouvrir(candidatures=False)
        with self.assertRaises(comptes.CandidatureRefusee):
            candidat()
        self.assertFalse(Affilie.objects.exists())

    def test_creation_statut_candidature_code_public_opaque_et_historique(self):
        a = candidat()
        self.assertEqual(a.statut, StatutAffilie.CANDIDATURE)
        self.assertRegex(a.code_public, r"^[2-9A-HJKMNP-Z]{10}$")
        for fragment in ("awa", "affilie", "699", "112233"):
            self.assertNotIn(fragment, a.code_public.lower())
        self.assertEqual(HistoriqueAffilie.objects.get().vers, StatutAffilie.CANDIDATURE)
        self.assertTrue(a.telephone.startswith("+237"))
        self.assertNotEqual(a.mot_de_passe, MDP)  # haché

    def test_validations_et_charte_obligatoire(self):
        with self.assertRaises(comptes.CandidatureRefusee) as e:
            comptes.candidater(
                email="x", mot_de_passe="court", nom_affiche="A", telephone="12", canal="x", charte=False, reseau="r"
            )
        self.assertEqual(
            set(e.exception.erreurs), {"email", "nom_affiche", "telephone", "canal", "charte", "mot_de_passe"}
        )

    def test_adresse_deja_connue_meme_reponse_et_aucun_doublon(self):
        a = candidat()
        self.assertIsNotNone(a)
        self.assertIsNone(
            candidat(telephone="699 44 55 66", nom="Autre")
        )  # réponse uniforme côté vue, pas de compte créé
        self.assertEqual(Affilie.objects.count(), 1)

    def test_limite_de_candidatures_par_reseau_persistante(self):
        with override_settings(NEVARYS_AFFILIE_CANDIDATURES_PAR_RESEAU=2):
            candidat(email="a1@example.com", reseau="198.51.100.9")
            candidat(email="a2@example.com", reseau="198.51.100.9")
            with self.assertRaises(comptes.CandidatureRefusee):
                candidat(email="a3@example.com", reseau="198.51.100.9")

    def test_soumission_une_seule_fois(self):
        a = candidat()
        comptes.soumettre(a.pk)
        a.refresh_from_db()
        self.assertEqual(a.statut, StatutAffilie.EN_ATTENTE)
        comptes.soumettre(a.pk)  # idempotent
        self.assertEqual(HistoriqueAffilie.objects.filter(vers=StatutAffilie.EN_ATTENTE).count(), 1)


class CycleDeVie(Base):
    def test_validation_refus_suspension_reactivation_revocation_avec_historique(self):
        a = candidat()
        comptes.soumettre(a.pk)
        with self.assertRaises(cycle.DecisionRefusee) as e:
            cycle.decider(a.pk, acteur=self.ventes, action="valider")  # Ventes ne valide pas
        self.assertEqual(e.exception.code, "permission")
        with self.assertRaises(cycle.DecisionRefusee):
            cycle.decider(a.pk, acteur=self.lecture, action="valider")
        with self.assertRaises(cycle.DecisionRefusee) as e:
            cycle.decider(a.pk, acteur=self.direction, action="refuser", motif="court")
        self.assertEqual(e.exception.code, "motif")
        cycle.decider(a.pk, acteur=self.direction, action="valider")
        a.refresh_from_db()
        self.assertEqual((a.statut, a.decidee_par_id), (StatutAffilie.ACTIF, self.direction.pk))
        with self.assertRaises(cycle.DecisionRefusee) as e:  # saut d'état interdit
            cycle.decider(a.pk, acteur=self.direction, action="reactiver", motif="Réactivation sans suspension")
        self.assertEqual(e.exception.code, "etat")
        cycle.decider(a.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        cycle.decider(a.pk, acteur=self.direction, action="reactiver", motif="Examen terminé sans suite")
        cycle.decider(a.pk, acteur=self.direction, action="revoquer", motif="Non-respect de la charte pilote")
        a.refresh_from_db()
        self.assertEqual(a.statut, StatutAffilie.REVOQUE)
        with self.assertRaises(cycle.DecisionRefusee):  # terminal
            cycle.decider(a.pk, acteur=self.direction, action="reactiver", motif="Tentative après révocation ici")
        vers = list(HistoriqueAffilie.objects.filter(affilie=a).order_by("id").values_list("vers", flat=True))
        self.assertEqual(vers, ["candidature", "en_attente", "actif", "suspendu", "actif", "revoque"])
        ops = [e.details["operation"] for e in AuditEvent.objects.filter(action=AuditEvent.Action.AFFILIATION)]
        self.assertIn("suspendre", ops)

    def test_refus_motive_et_terminal(self):
        a = candidat()
        cycle.decider(a.pk, acteur=self.direction, action="refuser", motif="Dossier non conforme à la charte")
        a.refresh_from_db()
        self.assertEqual(a.statut, StatutAffilie.REFUSE)
        with self.assertRaises(cycle.DecisionRefusee):
            cycle.decider(a.pk, acteur=self.direction, action="valider")

    def test_conflit_d_interets_on_ne_valide_pas_son_propre_compte(self):
        a = candidat(email="direction@nevarys.test")
        comptes.soumettre(a.pk)
        with self.assertRaises(cycle.DecisionRefusee) as e:
            cycle.decider(a.pk, acteur=self.direction, action="valider")
        self.assertEqual(e.exception.code, "separation")

    def test_revocation_desactive_les_liens_sans_les_supprimer(self):
        a = actif(self.direction)
        lien = lien_de(a)
        cycle.decider(a.pk, acteur=self.direction, action="revoquer", motif="Non-respect de la charte pilote")
        lien.refresh_from_db()
        self.assertFalse(lien.valide())
        self.assertEqual(LienAffilie.objects.count(), 1)  # historique conservé

    def test_suspension_revoque_les_sessions(self):
        a = actif(self.direction)
        c = client_beauty()
        r = c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(c.get("/affilies/espace/").status_code, 200)
        cycle.decider(a.pk, acteur=self.direction, action="suspendre", motif="Signalement en cours d'examen")
        r = c.get("/affilies/espace/")
        self.assertEqual(r.status_code, 302)  # session révoquée (version incrémentée)

    def test_affilie_hors_workshop_et_sans_permission(self):
        a = actif(self.direction)
        self.assertFalse(hasattr(a, "has_perm"))
        c = client_workshop()
        self.assertEqual(c.post("/comptes/connexion/", {"username": a.email, "password": MDP}).status_code, 200)
        self.assertEqual(c.get("/affilies/").status_code, 302)  # redirigé vers la connexion WORKSHOP
        self.assertFalse(get_user_model().objects.filter(email=a.email).exists())


class Connexion(Base):
    def test_message_unique_et_limite_persistante(self):
        a = actif(self.direction)
        c = client_beauty()
        r1 = c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": "mauvais-mot-de-passe-1"})
        r2 = c.post("/affilies/connexion/", {"email": "inconnu@example.com", "mot_de_passe": "mauvais-mot-de-passe-1"})
        self.assertEqual((r1.status_code, r2.status_code), (400, 400))
        self.assertEqual(
            r1.content.count(b"Adresse ou mot de passe incorrect"),
            r2.content.count(b"Adresse ou mot de passe incorrect"),
        )
        with override_settings(NEVARYS_AFFILIE_ECHECS_MAX=2):
            c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": "mauvais-mot-de-passe-2"})
            c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": "mauvais-mot-de-passe-3"})
            r = c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
            self.assertEqual(r.status_code, 429)  # le bon mot de passe est lui aussi bridé pendant la fenêtre

    def test_nouvelle_session_a_la_connexion_anti_fixation(self):
        a = actif(self.direction)
        c = client_beauty()
        c.get("/affilies/connexion/")
        avant = c.cookies["sessionid"].value if "sessionid" in c.cookies else ""
        c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        self.assertNotEqual(avant, c.cookies["sessionid"].value)

    def test_refuse_et_revoque_ne_se_connectent_pas(self):
        a = candidat()
        cycle.decider(a.pk, acteur=self.direction, action="refuser", motif="Dossier non conforme à la charte")
        r = client_beauty().post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        self.assertEqual(r.status_code, 400)

    def test_reauth_mot_de_passe_session_et_deconnexion_partout(self):
        a = actif(self.direction)
        c = client_beauty()
        c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        r = c.post("/affilies/securite/", {"action": "reauth", "mot_de_passe": "faux-faux-faux-faux"})
        self.assertEqual(r.status_code, 200)
        c.post("/affilies/securite/", {"action": "deconnecter_partout"})
        self.assertEqual(c.get("/affilies/espace/").status_code, 302)

    def test_changement_de_mot_de_passe_invalide_les_sessions(self):
        a = actif(self.direction)
        c1, c2 = client_beauty(), client_beauty()
        for c in (c1, c2):
            c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        r = c1.post(
            "/affilies/securite/", {"action": "mot_de_passe", "actuel": MDP, "nouveau": "Nouveau-Violet-2026-xyz!"}
        )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(c2.get("/affilies/espace/").status_code, 302)  # l'autre appareil est déconnecté
        r = c1.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": "Nouveau-Violet-2026-xyz!"})
        self.assertEqual(r.status_code, 302)

    def test_inactivite_ferme_la_session(self):
        a = actif(self.direction)
        c = client_beauty()
        c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        s = c.session
        s[comptes.CLE_ACTIVITE] = 1
        s.save()
        self.assertEqual(c.get("/affilies/espace/").status_code, 302)

    def test_csrf_sur_les_posts(self):
        a = actif(self.direction)
        from django.test import Client

        c = Client(HTTP_HOST=BEAUTY, enforce_csrf_checks=True)
        self.assertEqual(c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP}).status_code, 403)

    def test_numero_de_retrait_prepare_mais_jamais_executable(self):
        a = actif(self.direction)
        c = client_beauty()
        c.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        page = c.get("/affilies/securite/")
        self.assertContains(page, "non disponible")
        self.assertContains(page, "disabled")
        self.assertNotContains(page, 'name="numero_retrait"')
