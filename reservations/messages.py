"""Contexte des e-mails des demandes (rendus à l'envoi par l'outbox, jamais sous verrou métier).

Aucun jeton de suivi dans les e-mails : seul son empreinte est conservée, le lien est remis à l'écran.
L'e-mail à l'équipe ne contient pas le numéro du client (consultable dans WORKSHOP, sous permission).
"""

from .models import DemandeReservation


def contexte_message(message):
    demande = DemandeReservation.objects.prefetch_related("lignes").get(pk=message.contexte["demande"])
    return {"demande": demande, "lignes": list(demande.lignes.all())}
