"""Maximum d'essais de mot de passe de l'équipe, tenu aussi sous concurrence (E02-K K04).

django-axes contrôle le verrou puis compte l'échec : des requêtes simultanées passaient toutes le contrôle. Les essais
d'un même couple compte et adresse sont désormais traités l'un après l'autre, dans une transaction qui ne se termine
qu'après l'enregistrement de l'échec. Les seuils, le verrou et sa levée restent ceux de django-axes.
"""

from django.db import OperationalError, connection, transaction

from core import verrous

DELAI_ATTENTE = "5s"  # une file d'essais abusifs ne retient jamais un processus plus longtemps
VERROU_NON_OBTENU = "55P03"


class EssaiEnCours(Exception):
    """Le verrou d'essai n'a pas été obtenu à temps : aucune vérification du mot de passe n'a eu lieu."""


def un_essai_a_la_fois(identifiant, adresse, verifier):
    try:
        with transaction.atomic():
            with connection.cursor() as curseur:
                curseur.execute(f"SET LOCAL lock_timeout = '{DELAI_ATTENTE}'")
            verrous.verrouiller("essai-equipe", f"{identifiant.lower()}|{adresse}")
            return verifier()
    except OperationalError as exc:
        if getattr(exc.__cause__, "sqlstate", None) != VERROU_NON_OBTENU:
            raise
        raise EssaiEnCours from exc
