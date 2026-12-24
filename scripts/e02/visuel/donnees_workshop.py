"""E02 partie 02 — données FICTIVES des écrans W02 à W08 et A06 (base d'audit locale et jetable uniquement).

    . env ; manage.py shell -c "exec(open('scripts/e02/visuel/donnees_workshop.py').read())"

À lancer après donnees.py. Idempotent. Prestataires simulés,
aucun argent, aucun envoi réel. Aucune campagne « en cours » n'est créée : elle remplacerait l'accueil de BEAUTY (B01).
"""

import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts import equipe as gestion
from accounts import mfa
from accounts.models import Invitation
from accounts.tests.outils import creer_compte
from affiliation import comptes as comptes_affilies
from affiliation import cycle
from affiliation.models import Affilie, ParametresAffiliation, SecondFacteurAffilie
from affiliation.tests.outils import candidat, lien_de
from campaigns.models import Campagne
from catalog.models import Collection, Marche, Variante, ZoneLivraison
from commissions import services as ledger
from commissions.tests.outils import vente
from contents.models import Contenu
from inventory import services as inventaire
from media.models import Media
from orders import apres_vente
from orders import services as commandes
from orders.models import Commande
from payments import services as paiements
from payments.models import ModeRemboursement
from payments.tests.outils import prestataire_repond
from promotions.models import UtilisationPromotion

User = get_user_model()
maintenant = timezone.now()
direction = User.objects.get(email="direction@nevarys.test")
marche = Marche.objects.get(code="CM")
zone = ZoneLivraison.objects.filter(marche=marche).first()

TELEPHONES = "+2376980001"
if not Commande.objects.filter(telephone__startswith=TELEPHONES).exists():
    # (nom fictif, références, jours écoulés, issue) : quatre catégories, sept jours et la semaine précédente.
    ventes = [
        ("Awa K.", ["BETRES-01", "RIGGS-01"], 0, "a_preparer"),
        ("Mariame T.", ["LAT-ASAD-01"], 0, "en_preparation"),
        ("Fatou B.", ["MONOGOTAS-01"], 0, "expediee"),
        ("Aminata D.", ["AFN-9PM-100"], 1, "livree"),
        ("Clarisse N.", ["RIGGS-02", "MONOGOTAS-02"], 2, "livree"),
        ("Kader O.", ["LAT-MAYAR-100"], 3, "expediee"),
        ("Sophie L.", ["BETRES-02"], 4, "livree"),
        ("Moussa S.", ["LAT-ECLAIRE-100", "RIGGS-03"], 5, "livree"),
        ("Nadia E.", ["RAVE-NOW-01"], 6, "livree"),
        ("Paul M.", ["MONOGOTAS-03"], 8, "livree"),
        ("Ines F.", ["LAT-BADEE-01", "BETRES-03"], 9, "livree"),
        ("Serge A.", ["24K-02"], 11, "livree"),
        ("Lydie P.", ["WUROOD-100"], 12, "livree"),
    ]
    refs = []
    for rang, (nom, skus, jours, issue) in enumerate(ventes):
        coord = commandes.Coordonnees(nom, f"{TELEPHONES}{rang:02d}", "client@example.com", zone.slug, "Akwa", "")
        lignes = [commandes.LigneDemandee(s, 1) for s in skus]
        operateur = "mtn" if rang % 3 else "orange"
        c = commandes.creer_commande(marche, lignes, coord, operateur, "web", fournisseur="simule", cgv=True)
        prestataire_repond(paiements.initier(c.tentatives.get()), "complete")
        quand = maintenant - timedelta(days=jours, hours=rang % 5 if jours else 0, minutes=7 * rang)
        dates = {"cree_le": quand, "paye_le": quand + timedelta(minutes=2), "statut_logistique": issue}
        if issue in ("expediee", "livree"):
            dates |= {"expediee_le": quand + timedelta(hours=5), "transporteur": "Livreur NÉVARYS (fictif)"}
        if issue == "livree":
            dates["livree_le"] = min(quand + timedelta(hours=20), maintenant)
        Commande.objects.filter(pk=c.pk).update(**dates)
        c.tentatives.update(cree_le=quand)
        refs.append(c.reference)
    livree = Commande.objects.get(reference=refs[4])
    apres_vente.deposer_demande_generale(livree, "produit", "Flacon arrivé avec un bouchon desserré (fictif).")
    apres_vente.deposer_remboursement(Commande.objects.get(reference=refs[7]), "Article reçu en double (fictif).")
    for ref, part in ((refs[7], 5000), (refs[9], 4000)):
        paiements.rembourser(
            Commande.objects.get(reference=ref), direction, part, "Geste commercial fictif",
            mode=ModeRemboursement.MANUEL, moyen="Transfert fictif", preuve="REC-FICTIF",
        )  # fmt: skip
    # Une rupture et deux stocks bas, par le journal des mouvements (jamais par une écriture directe).
    for sku, reste in (("EXTUNIQUE-100", 0), ("ICON-HOMME-100", 1), ("SUSPENSO-100", 2)):
        v = Variante.objects.get(sku=sku)
        if v.stock_physique > reste:
            inventaire.ajuster(v.pk, reste - v.stock_physique, "correction", "Comptage fictif", auteur=direction)
# Les écrans parlent d'« aujourd'hui » : à chaque lancement, les ventes fictives glissent jusqu'à la date du jour.
fictives = Commande.objects.filter(telephone__startswith=TELEPHONES)
decalage = timezone.localdate() - timezone.localdate(fictives.latest("cree_le").cree_le)
if decalage:
    for c in fictives.prefetch_related("tentatives"):
        dates = {
            n: getattr(c, n) + decalage for n in ("cree_le", "paye_le", "expediee_le", "livree_le") if getattr(c, n)
        }
        Commande.objects.filter(pk=c.pk).update(**{n: min(d, maintenant) for n, d in dates.items()})
        for t in c.tentatives.all():
            c.tentatives.filter(pk=t.pk).update(cree_le=min(t.cree_le + decalage, maintenant))
if not Campagne.objects.filter(nom="Parfums d’Orient (fictif)").exists():
    collection = Collection.objects.filter(statut="publie").first()
    visuels = list(Media.objects.filter(statut="publie").order_by("cree_le")[:6])
    semaine = timedelta(days=7)
    for rang, (nom, canal, debut, duree, statut) in enumerate(
        [
            ("Parfums d’Orient (fictif)", "instagram", 3 * semaine, 10, "programmee"),
            ("Éclat d’Afrique (fictif)", "facebook", 5 * semaine, 14, "programmee"),
            ("Fêtes et coffrets (fictif)", "whatsapp", 8 * semaine, 7, "brouillon"),
            ("Rituels du soir (fictif)", "tiktok", -5 * semaine, 12, "programmee"),
            ("Brumes de saison (fictif)", "instagram", -9 * semaine, 14, "programmee"),
        ]
    ):
        Campagne.objects.create(
            nom=nom, titre=nom.split(" (")[0], accroche="Campagne d’exemple.", visuel=visuels[rang % len(visuels)],
            canal=canal, collection=collection, debut=maintenant + debut, statut=statut,
            fin=maintenant + debut + timedelta(days=duree), est_demo=True, cree_par=direction,
        )  # fmt: skip
for rang, (titre, type_contenu, jours) in enumerate(
    [
        ("Focus : le layering", "article", 2),
        ("Tutoriel : teint lumineux", "tutoriel", 5),
        ("Offre de fin d’année", "article", 9),
    ]
):
    Contenu.objects.update_or_create(
        slug=f"planning-fictif-{rang}",
        defaults={
            "titre": titre, "type": type_contenu, "statut": "planifie", "droits_verifies": True,
            "publie_le": maintenant + timedelta(days=jours), "droits_note": "Contenu fictif", "auteur": direction,
            "visuel": Media.objects.filter(statut="publie").order_by("cree_le")[rang + 6],
        },
    )  # fmt: skip
# Les promotions déjà utilisées dans la base d'audit sont étalées sur quatre semaines, en progression.
for rang, pk in enumerate(UtilisationPromotion.objects.order_by("pk").values_list("pk", flat=True)):
    UtilisationPromotion.objects.filter(pk=pk).update(cree_le=maintenant - timedelta(days=int(26 * 0.8**rang)))
if not Affilie.objects.filter(nom_affiche="Marie N.").exists():
    reglages = ParametresAffiliation.courants()
    ouvertes, reglages.candidatures_ouvertes = reglages.candidatures_ouvertes, True
    reglages.save()
    # (nom fictif, canal, jours depuis l'inscription, validé, ventes : (jours, montant))
    for rang, (nom, canal, depuis, valide, ventes_) in enumerate(
        [
            ("Jean K.", "facebook", 24, True, ((20, 64000), (13, 88000), (6, 52000))),
            ("Marie N.", "instagram", 19, True, ((16, 96000), (9, 74000), (4, 118000), (2, 67000))),
            ("Samuel Y.", "tiktok", 11, True, ((8, 41000), (3, 59000))),
            ("Estelle D.", "whatsapp", 2, False, ()),
        ]
    ):
        a = candidat(f"visuel{rang}@example.com", f"699 20 00 1{rang}", nom, canal)
        comptes_affilies.soumettre(a.pk)
        inscrit = maintenant - timedelta(days=depuis)
        if valide:
            cycle.decider(a.pk, acteur=direction, action="valider")
            lien = lien_de(a, canal=canal)
            SecondFacteurAffilie.objects.create(affilie=a, cle=secrets.token_hex(20), confirme_le=inscrit)
        Affilie.objects.filter(pk=a.pk).update(cree_le=inscrit, email_verifie_le=inscrit, telephone_verifie_le=inscrit)
        a.refresh_from_db()
        for jours, montant in ventes_:
            quand = maintenant - timedelta(days=jours)
            commande, attribution = vente(marche, zone, a, sous_total=montant, quand=quand)
            Commande.objects.filter(pk=commande.pk).update(cree_le=quand)
            type(attribution).objects.filter(pk=attribution.pk).update(cree_le=quand, lien=lien)
            ledger.traiter_commande(commande.pk, maintenant=quand + timedelta(hours=1))
            ledger.traiter_commande(commande.pk, maintenant=maintenant)
    ParametresAffiliation.objects.filter(pk=reglages.pk).update(candidatures_ouvertes=ouvertes)
# --- W08 : une équipe fictive aux rôles variés, une invitation en attente, des connexions récentes ------------------
EQUIPE = [  # courriel fictif, prénom, nom, rôle, jours depuis la dernière connexion (None : jamais)
    ("direction2.visuel@nevarys.test", "Paul", "Essomba", "Direction", 1),
    ("enrole@nevarys.test", "Ruth", "Mbarga", "Direction", None),
    ("finance.visuel@nevarys.test", "Serge", "Kamga", "Finance", 0),
    ("finance2.visuel@nevarys.test", "Carine", "Fotso", "Finance", 3),
    ("catalogue.visuel@nevarys.test", "Linda", "Atangana", "Catalogue et Communication", 1),
    ("logistique.visuel@nevarys.test", "Moussa", "Hamadou", "Logistique", 0),
    ("ventes.visuel@nevarys.test", "Diane", "Ebollo", "Ventes et centre d'appels", 2),
    ("lecture.visuel@nevarys.test", "Yves", "Njoya", "Lecture seule", 9),
]
for courriel, prenom, nom, role, depuis in EQUIPE:
    membre = User.objects.filter(email=courriel).first() or creer_compte(email=courriel, role=role)
    membre.first_name, membre.last_name = prenom, nom
    membre.last_login = None if depuis is None else maintenant - timedelta(days=depuis, minutes=len(courriel) * 7)
    membre.save(update_fields=["first_name", "last_name", "last_login"])
if not Invitation.objects.filter(acceptee_le=None, revoquee_le=None, expire_le__gt=maintenant).exists():
    gestion.inviter(acteur=direction, email=f"invitation.{maintenant:%j}@nevarys.test", roles=["Logistique"])
if mfa.codes_restants(direction) < 3:
    mfa.creer_codes_secours(direction)  # valeurs ni affichées ni conservées : état d'un compte ordinaire
n = Commande.objects.filter(telephone__startswith=TELEPHONES).count()
print("jeu WORKSHOP prêt :", n, "commandes,", Campagne.objects.count(), "campagnes")
