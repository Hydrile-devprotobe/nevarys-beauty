"""E02 partie 02 — données FICTIVES pour la recette visuelle LOCALE des 24 maquettes (base jetable uniquement).

    PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings \\
      .venv/bin/python manage.py shell -c "exec(open('scripts/e02/visuel/donnees.py').read())"

À lancer après donnees_audit.py, donnees_v7.py et donnees_r2.py. Idempotent : ne fait rien si le jeu existe déjà.
Complète var/responsive/fixtures.json (ignoré par git). Prestataires simulés, aucun argent, aucun envoi réel.
"""

import json
import secrets
from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.roles import DIRECTION, FINANCE
from accounts.tests.outils import creer_compte
from affiliation.models import Affilie, LienAffilie, SecondFacteurAffilie
from catalog.models import Marche, Variante, ZoneLivraison
from commissions import services as ledger
from commissions.models import RegleCommission
from commissions.tests.outils import programme, regle, vente
from customers.models import Client
from orders import services as commandes
from payments import services as paiements
from payments.tests.outils import prestataire_repond
from promotions.models import Banniere, Promotion
from retraits import services as retraits
from retraits.models import DemandeRetrait, ParametresRetrait
from retraits.tests.outils import beneficiaire_verifie

F = Path("var/responsive/fixtures.json")
d = json.loads(F.read_text())
User = get_user_model()
maintenant = timezone.now()


def compte(email, role):
    return User.objects.filter(email=email).first() or creer_compte(email=email, role=role)


finance, finance2 = compte("finance.visuel@nevarys.test", FINANCE), compte("finance2.visuel@nevarys.test", FINANCE)
direction = compte("direction2.visuel@nevarys.test", DIRECTION)
affilie = Affilie.objects.get(email=d["affilie_email"])

# Second facteur connu du seul fichier local (jamais affiché) : l'outil de capture calcule le code.
cle = d.get("affilie_totp_hex") or secrets.token_hex(20)
SecondFacteurAffilie.objects.update_or_create(
    affilie=affilie, defaults={"cle": cle, "cle_en_attente": "", "confirme_le": maintenant, "dernier_pas": 0}
)
Affilie.objects.filter(pk=affilie.pk).update(email_verifie_le=maintenant, telephone_verifie_le=maintenant)
d["affilie_totp_hex"] = cle

programme(True)
if not RegleCommission.objects.filter(statut="approuvee").exists():
    regle(finance, direction)
marche = Marche.objects.get(code="CM")
zone = ZoneLivraison.objects.filter(marche=marche).first()
if not affilie.attributions.exists():
    for rang, montant in enumerate([240000, 125000, 310000, 98000, 185000, 420000, 156000, 275000, 88000, 360000]):
        quand = maintenant - timedelta(days=28 - 3 * rang)
        commande, attribution = vente(marche, zone, affilie, sous_total=montant, quand=quand)
        attribution.lien = affilie.liens.first()
        type(attribution).objects.filter(pk=attribution.pk).update(cree_le=quand, lien=attribution.lien)
        ledger.traiter_commande(commande.pk, maintenant=quand + timedelta(hours=1))
        ledger.traiter_commande(commande.pk, maintenant=maintenant)
p = ParametresRetrait.courants()
p.actif = True
p.save()
if not DemandeRetrait.objects.filter(affilie=affilie).exists():
    beneficiaire_verifie(affilie)
    r, _c = retraits.demander_retrait(affilie.pk, 10000, "visuel-1")
    retraits.revoir(r.pk, acteur=finance, accepter=True)
    retraits.approuver(r.pk, acteur=direction, accepter=True)
    retraits.soumettre(r.pk, acteur=finance2)
    retraits.demander_retrait(affilie.pk, 5000, "visuel-2")

# Commandes d'exemple de WORKSHOP : payées, en attente, échouées, sur des articles réels du catalogue.
if not d.get("commandes_visuel"):
    noms = ["Awa D.", "Mariame S.", "Fatou B.", "Aminata C.", "Clarisse N.", "Kader O.", "Sophie K.", "Moussa K."]
    vendables = Variante.objects.select_related("produit").filter(actif=True, produit__statut="publie")[:60]
    variantes = [v for v in vendables if v.disponible > 3 and not v.est_composee]
    refs = []
    for rang, nom in enumerate(noms):
        coord = commandes.Coordonnees(nom, f"+2376990000{rang:02d}", "client@example.com", zone.slug, "Akwa", "")
        lignes = [commandes.LigneDemandee(variantes[(rang * 3) % len(variantes)].sku, 1 + rang % 2)]
        c = commandes.creer_commande(marche, lignes, coord, "mtn", "web", fournisseur="simule", cgv=True)
        t = paiements.initier(c.tentatives.get())
        if rang % 4 != 3:
            prestataire_repond(t, "complete")
        refs.append(c.reference)
    d["commandes_visuel"] = refs

# La vente flash d'audit décale toutes les pages et change les prix : absente des maquettes, elle est mise en pause ici.
Promotion.objects.filter(slug="flash-audit").update(statut="brouillon")
Banniere.objects.filter(texte__startswith="Vente flash d'audit").update(actif=False)

client = Client.objects.get(email="audit-client@example.com")
d["client_email"] = client.email
d["lien_affilie"] = LienAffilie.objects.filter(affilie=affilie).values_list("code", flat=True).first()
F.write_text(json.dumps(d))
print("jeu visuel prêt :", affilie.attributions.count(), "ventes affiliées,", len(d["commandes_visuel"]), "commandes")
