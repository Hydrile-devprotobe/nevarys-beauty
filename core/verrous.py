"""Verrous applicatifs PostgreSQL : une seule demande à la fois pour une même clé (aucune ligne n'est verrouillée)."""

import hashlib
import time
from contextlib import contextmanager

from django.db import connection

ATTENTE_MAX_S = 15  # au-delà, la demande répétée est refusée sans rien faire : le client réessaie
PAS_S = 0.05


class DemandeEnCours(Exception):
    """Une demande portant la même clé est encore en cours de traitement."""


def _numero(portee, cle):
    empreinte = hashlib.sha256(f"nevarys|{portee}|{cle}".encode()).digest()
    return int.from_bytes(empreinte[:8], "big", signed=True)


def _executer(sql, portee, cle):
    with connection.cursor() as curseur:
        curseur.execute(sql, [_numero(portee, cle)])
        return curseur.fetchone()[0]


def verrouiller(portee, cle):
    """Verrou tenu jusqu'à la fin de la transaction en cours."""
    _executer("SELECT pg_advisory_xact_lock(%s)", portee, cle)


@contextmanager
def une_demande_a_la_fois(portee, cle):
    """Verrou tenu le temps du bloc, appels au prestataire compris, sans transaction ouverte. Attente bornée."""
    limite = time.monotonic() + ATTENTE_MAX_S
    while not _executer("SELECT pg_try_advisory_lock(%s)", portee, cle):
        if time.monotonic() > limite:
            raise DemandeEnCours
        time.sleep(PAS_S)
    try:
        yield
    finally:
        _executer("SELECT pg_advisory_unlock(%s)", portee, cle)
