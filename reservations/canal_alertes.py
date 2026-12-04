"""Canal e-mail professionnel des alertes internes (LOT 03, B-15).

- Configurable : adresse NEVARYS_ALERTES_EMAIL (vide = canal désactivé, alertes seulement dans WORKSHOP).
- Dédupliqué : une intention par alerte et par palier d'occurrences (1, 10, 100…), clé unique en file.
- Supervisé : les intentions sont des OutboxMessage visibles dans Supervision › Messages sortants (état, essais).
- Sans PII inutile : type, niveau, nombre d'occurrences et lien WORKSHOP ; jamais le texte libre de l'alerte.
- Capture locale : l'envoi passe par le backend e-mail configuré (fichier/mémoire hors production) ; aucun SMTP
  réel n'est configuré ni appelé par ce lot.
"""

from django.conf import settings
from django.db import transaction

from operations.outbox import mettre_en_file

from .models import AlerteLocale, NiveauAlerte


def palier(occurrences):
    """1, 10, 100, 1000… : évite un e-mail par occurrence tout en signalant une aggravation."""
    p = 1
    while p * 10 <= occurrences:
        p *= 10
    return p


def signaler(destinataire=None):
    """Met en file les alertes ouvertes non encore signalées à leur palier. Retourne le nombre d'intentions créées."""
    destinataire = (destinataire if destinataire is not None else settings.NEVARYS_ALERTES_EMAIL).strip()
    if not destinataire:
        return 0
    creees = 0
    for alerte in AlerteLocale.objects.filter(acquittee_le__isnull=True).order_by("pk")[:200]:
        p = palier(alerte.occurrences)
        if alerte.notifiee_occurrences >= p:
            continue
        with transaction.atomic():
            if mettre_en_file("alerte_equipe", f"alerte:{alerte.pk}:{p}", destinataire, alerte=alerte.pk, palier=p):
                creees += 1
            AlerteLocale.objects.filter(pk=alerte.pk, notifiee_occurrences__lt=p).update(notifiee_occurrences=p)
    return creees


def contexte_message(message):
    alerte = AlerteLocale.objects.get(pk=message.contexte["alerte"])
    return {
        "type": alerte.type,
        "niveau": dict(NiveauAlerte.choices).get(alerte.niveau, alerte.niveau),
        "occurrences": alerte.occurrences,
        "cree_le": alerte.cree_le,
        "lien": settings.NEVARYS_WORKSHOP_URL + "/reservations/alertes/",
    }
