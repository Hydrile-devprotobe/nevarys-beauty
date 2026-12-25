"""File de messages sortants : écriture idempotente et envoi avec reprises bornées."""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import OutboxMessage, StatutMessage

journal = logging.getLogger("nevarys.outbox")
ESSAIS_MAX = 5

# E02-N (R-115) : la file ne connaît aucune application. Chacune inscrit, dans son AppConfig.ready(), la fabrique de
# contexte de ses messages ; l'ordre ci-dessous départage un message qui porterait plusieurs clés.
CLES_CONTEXTE = ("invitation", "alerte", "abonnement", "client", "demande")
_fabriques = {}
_suites = []


def inscrire_contexte(cle, fabrique):
    """`cle` : clé du contexte qui désigne l'application ; None : fabrique par défaut (commandes)."""
    _fabriques[cle] = fabrique


def apres_mise_en_file(traitement):
    """Traitement facultatif appelé après chaque nouvelle intention (notification dans le compte)."""
    if traitement not in _suites:
        _suites.append(traitement)


def mettre_en_file(type_message, cle_dedup, destinataire, **contexte):
    """Crée l'intention une seule fois (clé unique). Retourne True si créée.

    Destinataire vide (commande issue d'une réservation sans e-mail, DEC-274) : rien n'est mis en file."""
    if not (destinataire or "").strip():
        return False
    try:
        with transaction.atomic():
            OutboxMessage.objects.create(
                type=type_message,
                cle_dedup=cle_dedup,
                destinataire=destinataire,
                contexte=contexte,
                prochain_essai=timezone.now(),
            )
    except IntegrityError:
        return False  # intention déjà enregistrée
    for traitement in _suites:
        try:  # notification dans le compte du client : un échec ne doit jamais bloquer l'événement métier
            traitement(type_message, destinataire, cle_dedup)
        except Exception:  # noqa: BLE001
            journal.exception("notification interne non créée pour %s", cle_dedup)
    return True


def _rendre(message):
    contexte_message = _fabriques[next((c for c in CLES_CONTEXTE if c in message.contexte), None)]

    contexte = contexte_message(message)
    sujet = render_to_string(f"emails/{message.type}_sujet.txt", contexte).strip()
    corps = render_to_string(f"emails/{message.type}.txt", contexte)
    return sujet, corps


def traiter_file(limite=50):
    """Envoie les messages dus. Chaque message est verrouillé (SKIP LOCKED)."""
    envoyes = 0
    for _ in range(limite):
        with transaction.atomic():
            message = (
                OutboxMessage.objects.select_for_update(skip_locked=True)
                .filter(statut=StatutMessage.EN_ATTENTE, prochain_essai__lte=timezone.now())
                .order_by("prochain_essai")
                .first()
            )
            if message is None:
                break
            message.tentatives += 1
            try:
                sujet, corps = _rendre(message)
                send_mail(sujet, corps, settings.DEFAULT_FROM_EMAIL, [message.destinataire], fail_silently=False)
            except Exception as exc:  # noqa: BLE001 — erreur consignée, reprise bornée
                message.derniere_erreur = f"{type(exc).__name__}"[:200]
                if message.tentatives >= ESSAIS_MAX:
                    message.statut = StatutMessage.ECHEC
                    journal.error("message %s en échec définitif", message.pk)
                else:
                    message.prochain_essai = timezone.now() + timedelta(minutes=2**message.tentatives)
            else:
                message.statut = StatutMessage.ENVOYE
                message.envoye_le = timezone.now()
                envoyes += 1
            if message.statut != StatutMessage.EN_ATTENTE and "code" in message.contexte:
                message.contexte = {k: v for k, v in message.contexte.items() if k != "code"}  # pas de code en clair
            message.save()
    return envoyes
