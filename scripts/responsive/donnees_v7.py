"""Données d'audit responsive des lots V7 — base locale JETABLE uniquement.

    PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings \\
      uv run python manage.py shell -c "exec(open('scripts/responsive/donnees_v7.py').read())"

Écrit var/responsive/fixtures_v7.json. Idempotent. Aucun service externe, aucun paiement réel."""

import json
from datetime import timedelta
from pathlib import Path

from django.contrib.auth.hashers import make_password
from django.utils import timezone

from accounts.roles import DIRECTION
from accounts.tests.outils import creer_compte
from contents.models import Contenu, QuestionFAQ
from customers.models import Client
from giftcards import services as cartes
from loyalty import parrainage
from loyalty import services as fidelite
from loyalty.models import ParametresFidelite, Recompense
from messaging import services as messagerie
from messaging.models import Notification
from orders.models import Politique, TypePolitique
from promotions.models import Banniere, Promotion

MDP = "Prune-et-Or-2026!"
CORPS_ARTICLE = "## Étapes\n\nNettoyez puis hydratez avec douceur, matin et soir, pour une peau confortable.\n\n- Nettoyer\n- Hydrater"
direction = creer_compte(email="direction@nevarys.test", role=DIRECTION) if False else None
from django.contrib.auth import get_user_model  # noqa: E402

direction = get_user_model().objects.get(email="direction@nevarys.test")
client, _c = Client.objects.get_or_create(
    email="audit-client@example.com", defaults={"mot_de_passe": make_password(MDP), "prenom": "Aïcha", "nom": "Audit"}
)
Client.objects.filter(pk=client.pk).update(
    mot_de_passe=make_password(MDP), email_verifie_le=timezone.now(), supprime_le=None
)
client.refresh_from_db()
ParametresFidelite.objects.update_or_create(pk=1, defaults={"actif": True, "parrainage_actif": True})
if not fidelite.solde(client):
    fidelite.ajuster(client, 1200, "Dotation d'audit", direction)
Recompense.objects.get_or_create(
    nom="Bon 2 500 FCFA",
    defaults={"cout_points": 500, "valeur_fcfa": 2500, "description": "Un bon pour votre prochaine commande."},
)
recompense = Recompense.objects.first()
code_parrainage = parrainage.code_de(client)
carte = client.cartes_cadeaux.first()
if carte is None:
    carte, code = cartes.offrir(25000, direction, "Audit")
    cartes.rattacher(client, code)
flash, _f = Promotion.objects.get_or_create(
    slug="flash-audit",
    defaults={
        "nom": "Vente flash d'audit",
        "type": "flash",
        "type_remise": "pourcentage",
        "valeur": 15,
        "statut": "active",
        "debut": timezone.now() - timedelta(hours=1),
        "fin": timezone.now() + timedelta(days=1),
    },
)
Banniere.objects.get_or_create(texte="Vente flash d'audit : -15 %", defaults={"actif": True, "lien": "/promotions/"})
if not client.conversations.exists():
    conv, _j = messagerie.ouvrir(
        client=client,
        email=client.email,
        nom="Aïcha Audit",
        sujet="Question d'audit",
        texte="Ce produit convient-il aux peaux sensibles ?",
    )
    messagerie.repondre_equipe(conv, direction, "Oui, sa formule est sans parfum ajouté.")
conv = client.conversations.first()
Notification.objects.get_or_create(
    client=client,
    cle="audit-1",
    defaults={
        "type": "commande",
        "titre": "Commande expédiée",
        "texte": "Elle est en route.",
        "lien": "/compte/commandes/",
    },
)
notification = Notification.objects.filter(client=client).first()
article, _a = Contenu.objects.get_or_create(
    slug="soin-du-soir-audit",
    defaults={
        "type": "article",
        "titre": "Le soin du soir",
        "chapo": "Un geste simple.",
        "corps": CORPS_ARTICLE  # noqa: E501,
        "statut": "publie",
        "publie_le": timezone.now() - timedelta(days=1),
        "droits_verifies": True,
        "droits_note": "Équipe NÉVARYS",
    },
)
video, _v = Contenu.objects.get_or_create(
    slug="tuto-video-audit",
    defaults={
        "type": "video",
        "titre": "Appliquer son sérum",
        "chapo": "En deux minutes.",
        "corps": "",
        "statut": "publie",
        "publie_le": timezone.now() - timedelta(days=1),
        "droits_verifies": True,
        "droits_note": "Équipe NÉVARYS",
    },
)
for cat, q in (("livraison", "Livrez-vous à Douala ?"), ("retours", "Comment retourner un article ?")):
    QuestionFAQ.objects.get_or_create(
        question=q, defaults={"categorie": cat, "reponse": "Oui, sous 48 heures ouvrées.", "publiee": True}
    )
from catalog.models import marche_actif  # noqa: E402

for type_ in (TypePolitique.CGV, TypePolitique.LIVRAISON, TypePolitique.RETOURS, TypePolitique.CONFIDENTIALITE):
    Politique.objects.get_or_create(
        marche=marche_actif(),
        type=type_,
        defaults={"version": "v1", "titre": type_.label, "contenu": "Texte provisoire d'audit.\n\nSecond paragraphe."},
    )
res = {
    "recompense": recompense.pk,
    "carte": carte.reference,
    "conversation": conv.pk,
    "notification": notification.pk,
    "promotion": flash.slug,
    "article": article.slug,
    "video": video.slug,
    "code_parrainage": code_parrainage,
}
Path("var/responsive/fixtures_v7.json").write_text(json.dumps(res))
print("fixtures V7 :", res)
