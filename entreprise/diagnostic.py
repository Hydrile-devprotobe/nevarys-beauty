"""État de configuration lu sans réseau et sans secret : e-mail, paiement, intégrations (D13, D14).

Règle : on n'expose que des modes et des statuts. Jamais un mot de passe, une clé, un jeton ni l'identifiant SMTP.
"""

import re
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

DOMAINES_FICTIFS = {"example.com", "example.org", "example.net", "localhost", "invalid"}
EXPEDITEUR = re.compile(r"<?([^<>\s@]+@([^<>\s@]+))>?\s*$")


def mode_email():
    backend = settings.EMAIL_BACKEND
    if backend.endswith("smtp.EmailBackend"):
        return "smtp"
    if backend.endswith("console.EmailBackend"):
        return "console"
    if backend.endswith("locmem.EmailBackend"):
        return "test"
    return "autre"


def controles_email():
    """Liste de (clé, ok, libellé) : prêt pour l'activation ou non. Ne contacte aucun serveur."""
    mode = mode_email()
    expediteur = EXPEDITEUR.search(getattr(settings, "DEFAULT_FROM_EMAIL", "") or "")
    domaine = expediteur.group(2).lower() if expediteur else ""
    hote = getattr(settings, "EMAIL_HOST", "")
    port = getattr(settings, "EMAIL_PORT", 0)
    controles = [
        ("hote", bool(hote) and mode == "smtp", "Serveur SMTP renseigné"),
        ("port", mode == "smtp" and 1 <= int(port or 0) <= 65535, "Port valide"),
        (
            "tls",
            mode == "smtp"
            and bool(getattr(settings, "EMAIL_USE_TLS", False) or getattr(settings, "EMAIL_USE_SSL", False)),
            "Chiffrement TLS actif",
        ),
        (
            "identifiants",
            mode == "smtp"
            and bool(getattr(settings, "EMAIL_HOST_USER", ""))
            and bool(getattr(settings, "EMAIL_HOST_PASSWORD", "")),
            "Identifiants fournis (valeurs jamais affichées)",
        ),
        (
            "expediteur",
            bool(expediteur) and domaine not in DOMAINES_FICTIFS,
            "Adresse d'expédition sur un vrai domaine",
        ),
    ]
    return [{"cle": c, "ok": ok, "libelle": libelle} for c, ok, libelle in controles]


def statut_email():
    mode = mode_email()
    controles = controles_email()
    return {
        "mode": mode,
        "libelle": {
            "smtp": "SMTP configuré",
            "console": "Console : aucun envoi réel",
            "test": "Mode test (aucun envoi)",
        }.get(mode, "Autre"),
        "reel": mode == "smtp",
        "pret": all(c["ok"] for c in controles),
        "controles": controles,
        "hote": getattr(settings, "EMAIL_HOST", "") if mode == "smtp" else "",
        "port": getattr(settings, "EMAIL_PORT", "") if mode == "smtp" else "",
        "expediteur": getattr(settings, "DEFAULT_FROM_EMAIL", ""),
    }


def file_messages():
    from operations.models import OutboxMessage, StatutMessage

    depuis = timezone.now() - timedelta(hours=24)
    return {
        "en_attente": OutboxMessage.objects.filter(statut=StatutMessage.EN_ATTENTE).count(),
        "envoyes_24h": OutboxMessage.objects.filter(statut=StatutMessage.ENVOYE, envoye_le__gte=depuis).count(),
        "echecs": OutboxMessage.objects.filter(statut=StatutMessage.ECHEC).count(),
    }


def statut_paiement():
    adaptateur = settings.NEVARYS_PAIEMENT_ADAPTATEUR
    cle = getattr(settings, "NOTCHPAY_PUBLIC_KEY", "") or ""
    if adaptateur == "simule":
        mode, libelle = "simulation", "Simulation : aucun débit"
    elif not cle:
        mode, libelle = "absent", "Clés non configurées"
    elif cle.startswith(("pk_test", "pk.test", "pk_test.")):
        mode, libelle = "test", "Clés de test : aucun débit réel"
    else:
        mode, libelle = "production", "Clés de production"
    return {
        "adaptateur": adaptateur,
        "fournisseur": "Notch Pay" if adaptateur == "notchpay" else "Prestataire simulé",
        "mode": mode,
        "libelle": libelle,
        "cles_configurees": bool(cle),
        "webhook_secret": bool(
            getattr(settings, "NOTCHPAY_WEBHOOK_SECRET", "") or getattr(settings, "NOTCHPAY_HASH", "")
        ),
    }


def integrations():
    """Statut de chaque intégration externe : mode et état uniquement."""
    paiement = statut_paiement()
    email = statut_email()
    return [
        {
            "cle": "paiement",
            "nom": "Paiement Mobile Money",
            "mode": paiement["libelle"],
            "actif": paiement["mode"] in ("test", "production"),
            "note": "Notch Pay hébergé, aucun code PIN collecté.",
        },
        {
            "cle": "email",
            "nom": "E-mail transactionnel",
            "mode": email["libelle"],
            "actif": email["reel"],
            "note": "SMTP préparé ; activation sur autorisation du propriétaire.",
        },
        {
            "cle": "assistant",
            "nom": "Assistant IA",
            "mode": "Aucun fournisseur actif",
            "actif": bool(getattr(settings, "NEVARYS_ASSISTANT_FOURNISSEUR", "")),
            "note": "Interface préparée, aucune réponse simulée.",
        },
        {
            "cle": "sms",
            "nom": "SMS",
            "mode": "Non prévu",
            "actif": False,
            "note": "Le code de vérification part par e-mail (D01).",
        },
        {
            "cle": "push",
            "nom": "Notifications push",
            "mode": "Aucun fournisseur actif",
            "actif": False,
            "note": "Préparation seulement (D18).",
        },
        {
            "cle": "liens",
            "nom": "Liens profonds Android et iOS",
            "mode": "Préparés, non publiés",
            "actif": False,
            "note": "Aucun domaine associé déclaré.",
        },
    ]
