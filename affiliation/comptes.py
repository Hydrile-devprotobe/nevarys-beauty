"""Comptes affiliés : candidature, connexion, sessions révocables, ré-authentification (actions sensibles).

Réponses uniformes (aucune énumération d'adresses), limites PERSISTANTES en base (clés hachées, jamais d'adresse en
clair), nouvelle session à chaque connexion (anti-fixation), révocation par numéro de version. Le journal ne contient
ni e-mail, ni nom, ni téléphone, ni secret.
"""

import hashlib
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.translation import gettext as _

from core.journal import empreinte
from operations.models import AuditEvent, journaliser
from orders.services import telephone_e164

from .models import (
    Affilie,
    CanalPartage,
    HistoriqueAffilie,
    LimiteAffilie,
    ParametresAffiliation,
    StatutAffilie,
    normaliser_email,
)

journal = logging.getLogger("nevarys.affiliation")

CLE_SESSION = "affilie_id"
CLE_VERSION = "affilie_version"
CLE_ACTIVITE = "affilie_activite"
CLE_REAUTH = "affilie_reauth"
CLE_DEBUT = "affilie_debut"  # R-59 : début de session, pour une durée ABSOLUE maximale
CLE_2F = "affilie_2f"  # dernière vérification par l'application d'authentification (E02 V02)
CLE_2F_SECOURS = "affilie_2f_secours"  # session ouverte par un code de secours : aucune opération financière
CLE_ENROLEMENT = "affilie_2f_verif"  # enrôlement renforcé (préparé, inactif par défaut)
CLE_ATTENTE = "affilie_2f_attente"  # mot de passe accepté, second facteur attendu : AUCUNE session ouverte
ATTENTE_SECONDES = 300
VERSION_CHARTE = "pilote-2026-12"  # texte de la charte non publié : à valider (P-01, P-03) avant toute ouverture
_FAUX_HACHAGE = make_password("nevarys-affilie-hachage-factice")


class CandidatureRefusee(Exception):
    def __init__(self, erreurs):
        super().__init__("candidature refusée")
        self.erreurs = erreurs


# --- Limites persistantes -----------------------------------------------------------------------------------


def _cle(portee, valeur):
    return hashlib.sha256(f"aff:{portee}:{valeur}".encode()).hexdigest()[:48]


def compter(portee, valeur, fenetre):
    """Incrémente (verrou de ligne) en rouvrant la fenêtre si elle est échue ; retourne la nouvelle valeur."""
    cle = _cle(portee, valeur)
    maintenant = timezone.now()
    with transaction.atomic():
        while True:  # un essai réussi peut supprimer la ligne entre son insertion et son verrouillage
            LimiteAffilie.objects.bulk_create([LimiteAffilie(cle=cle, debut=maintenant)], ignore_conflicts=True)
            ligne = LimiteAffilie.objects.select_for_update().filter(cle=cle).first()
            if ligne is not None:
                break
        if maintenant - ligne.debut > fenetre:
            ligne.compteur, ligne.debut = 0, maintenant
        ligne.compteur += 1
        ligne.save(update_fields=["compteur", "debut"])
        return ligne.compteur


def reserver(portee, valeur, maximum, fenetre):
    """Incrément ATOMIQUE d'abord, contrôle ensuite : des requêtes parallèles ne peuvent pas dépasser le maximum.
    Retourne vrai si la tentative est admise."""
    admis = compter(portee, valeur, fenetre) <= maximum
    if not admis:
        journal.warning("essais épuisés ; portée=%s", portee)
    return admis


def rendre(portee, valeur):
    """Rend une tentative admise puis réussie (réseau partagé par plusieurs personnes)."""
    LimiteAffilie.objects.filter(cle=_cle(portee, valeur), compteur__gt=0).update(compteur=F("compteur") - 1)


def reinitialiser_limite(portee, valeur):
    LimiteAffilie.objects.filter(cle=_cle(portee, valeur)).delete()


def _fenetre():
    return timedelta(minutes=settings.NEVARYS_AFFILIE_FENETRE_MIN)


# --- Candidature --------------------------------------------------------------------------------------------


def valider_mot_de_passe(mot_de_passe, affilie=None):
    try:
        validate_password(mot_de_passe, user=affilie)
    except ValidationError as exc:
        return list(exc.messages)
    return []


def candidater(*, email, mot_de_passe, nom_affiche, telephone, canal, charte, reseau):
    """Crée un compte au statut « candidature ». Aucun candidat n'est activé ici. Retourne (affilie | None).

    Réponse uniforme : une adresse déjà connue ne se distingue pas d'une nouvelle (aucun message différent)."""
    from reservations import securite

    parametres = ParametresAffiliation.courants()
    if not parametres.candidatures_ouvertes:
        raise CandidatureRefusee({"__all__": _("Les candidatures ne sont pas ouvertes pour le moment.")})
    erreurs = {}
    email = normaliser_email(email)
    nom_affiche = " ".join((nom_affiche or "").split())[:40]
    if "@" not in email or len(email) > 120:
        erreurs["email"] = _("Adresse e-mail invalide.")
    if len(nom_affiche) < 2:
        erreurs["nom_affiche"] = _("Indiquez un nom affiché de 2 caractères au moins.")
    tel = telephone_e164(telephone)
    if not tel:
        erreurs["telephone"] = _("Numéro camerounais invalide (ex. 6 99 00 00 00).")
    if canal not in CanalPartage.values:
        erreurs["canal"] = _("Choisissez un canal de partage.")
    if not charte:
        erreurs["charte"] = _("Vous devez lire et accepter la charte pilote pour candidater.")
    erreurs_mdp = valider_mot_de_passe(mot_de_passe)
    if erreurs_mdp:
        erreurs["mot_de_passe"] = " ".join(erreurs_mdp)
    if erreurs:
        raise CandidatureRefusee(erreurs)
    fenetre = _fenetre()
    maximum = settings.NEVARYS_AFFILIE_CANDIDATURES_PAR_RESEAU
    if not reserver("candidature-reseau", reseau, maximum, fenetre * 4):
        raise CandidatureRefusee({"__all__": _("Trop de tentatives. Réessayez plus tard.")})
    empreinte_tel = securite.empreinte("tel", tel) if securite.configuration_complete() else ""
    try:
        with transaction.atomic():
            affilie = Affilie(
                email=email,
                nom_affiche=nom_affiche,
                telephone=tel,
                telephone_hmac=empreinte_tel,
                canal_principal=canal,
                charte_acceptee_le=timezone.now(),
                charte_version=VERSION_CHARTE,
            )
            affilie.definir_mot_de_passe(mot_de_passe)
            affilie.save()
            HistoriqueAffilie.objects.create(
                affilie=affilie, de="", vers=StatutAffilie.CANDIDATURE, motif="candidature"
            )
            journaliser(
                AuditEvent.Action.AFFILIATION, acteur_libelle="candidat", cible=affilie, operation="candidature"
            )
    except IntegrityError:
        return None  # un seul hachage a déjà été calculé dans les deux cas : même durée, même réponse
    return affilie


def soumettre(affilie_id):
    """candidature → en attente de validation (une seule fois, sous verrou)."""
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        if affilie.statut != StatutAffilie.CANDIDATURE:
            return affilie
        if not (affilie.charte_acceptee_le and affilie.telephone and affilie.nom_affiche):
            raise CandidatureRefusee({"__all__": _("Dossier incomplet.")})
        affilie.statut, affilie.soumise_le = StatutAffilie.EN_ATTENTE, timezone.now()
        affilie.save(update_fields=["statut", "soumise_le", "maj_le"])
        HistoriqueAffilie.objects.create(
            affilie=affilie,
            de=StatutAffilie.CANDIDATURE,
            vers=StatutAffilie.EN_ATTENTE,
            motif="soumise par le candidat",
        )
        journaliser(AuditEvent.Action.AFFILIATION, acteur_libelle="candidat", cible=affilie, operation="soumise")
    return affilie


# --- Connexion et sessions ----------------------------------------------------------------------------------


def authentifier(email, mot_de_passe, reseau):
    """Retourne (affilie, motif). motif ∈ {ok, invalide, bride}. Temps de réponse égalisé ; aucune énumération."""
    email = normaliser_email(email)
    fenetre = _fenetre()
    maximum = settings.NEVARYS_AFFILIE_ECHECS_MAX
    # Incrément atomique AVANT la vérification (aucun dépassement par rafale) ; rendu en cas de succès.
    # R-59 : le blocage « par adresse » est compté par (adresse, réseau) pour qu'un tiers ne puisse pas bloquer le
    # titulaire depuis un autre réseau ; un plafond par adresse, dix fois plus haut, borne les attaques distribuées.
    cle_adresse = f"{email}|{reseau}"
    admis_adresse = reserver("connexion", cle_adresse, maximum, fenetre)
    admis_global = reserver("connexion-email", email, maximum * 10, fenetre)
    admis_reseau = reserver("connexion-reseau", reseau, maximum * 6, fenetre)
    if not (admis_adresse and admis_global and admis_reseau):
        if admis_reseau:
            rendre("connexion-reseau", reseau)
        return None, "bride"
    affilie = Affilie.objects.filter(email=email).first()
    if affilie is None:
        check_password(mot_de_passe, _FAUX_HACHAGE)
        valide = False
    else:
        valide = affilie.verifier_mot_de_passe(mot_de_passe)
    if not valide:
        journal.warning("connexion affilié refusée ; compte=%s origine=%s", empreinte(email), empreinte(reseau))
        return None, "invalide"
    reinitialiser_limite("connexion", cle_adresse)
    rendre("connexion-reseau", reseau)
    rendre("connexion-email", email)
    return affilie, "ok"


def ouvrir_session(request, affilie, facteur=None):
    """Nouvelle session (anti-fixation) ; le panier et les commandes de l'appareil sont conservés."""
    conserve = {cle: request.session.get(cle) for cle in ("panier", "commandes") if request.session.get(cle)}
    request.session.cycle_key()
    request.session.update(conserve)
    maintenant = int(timezone.now().timestamp())
    request.session[CLE_SESSION] = affilie.pk
    request.session[CLE_VERSION] = affilie.version_session
    request.session[CLE_ACTIVITE] = maintenant
    request.session[CLE_REAUTH] = maintenant  # le mot de passe vient d'être saisi
    request.session[CLE_DEBUT] = maintenant
    for cle in (CLE_2F, CLE_2F_SECOURS, CLE_ATTENTE, CLE_ENROLEMENT):
        request.session.pop(cle, None)
    if facteur:
        noter_facteur(request, facteur)
    Affilie.objects.filter(pk=affilie.pk).update(derniere_connexion=timezone.now())
    request.affilie = affilie


def fermer_session(request):
    for cle in (
        CLE_SESSION,
        CLE_VERSION,
        CLE_ACTIVITE,
        CLE_REAUTH,
        CLE_DEBUT,
        CLE_2F,
        CLE_2F_SECOURS,
        CLE_ATTENTE,
        CLE_ENROLEMENT,
    ):
        request.session.pop(cle, None)
    request.affilie = None


def noter_facteur(request, genre):
    if genre == "totp":
        request.session[CLE_2F] = int(timezone.now().timestamp())
    elif genre == "secours":
        request.session[CLE_2F_SECOURS] = True


def session_verifiee(request):
    """Le second facteur a été présenté dans cette session."""
    return bool(request.session.get(CLE_2F) or request.session.get(CLE_2F_SECOURS))


def facteur_recent(request):
    """Exigé avant toute opération financière : code de l'application présenté il y a moins de N minutes."""
    dernier = request.session.get(CLE_2F, 0)
    return timezone.now().timestamp() - dernier <= settings.NEVARYS_AFFILIE_REAUTH_MINUTES * 60


def mettre_en_attente(request, affilie):
    """Mot de passe accepté : on retient QUI attend son code, sans ouvrir de session."""
    fermer_session(request)
    request.session.cycle_key()
    request.session[CLE_ATTENTE] = {
        "id": affilie.pk,
        "version": affilie.version_session,
        "t": int(timezone.now().timestamp()),
    }


def en_attente(request):
    attente = request.session.get(CLE_ATTENTE)
    if not attente or timezone.now().timestamp() - attente.get("t", 0) > ATTENTE_SECONDES:
        return None
    affilie = Affilie.objects.filter(pk=attente.get("id"), version_session=attente.get("version")).first()
    if affilie is None or affilie.statut in (StatutAffilie.REFUSE, StatutAffilie.REVOQUE):
        return None
    return affilie


def invalider_defis(affilie_id):
    """Revue sécurité M-3 : tout lien ou code en attente (réinitialisation, vérification) devient inutilisable."""
    from .models import DefiAffilie

    DefiAffilie.objects.filter(affilie_id=affilie_id, utilise_le__isnull=True, invalide_le__isnull=True).update(
        invalide_le=timezone.now()
    )


def invalider_sessions(affilie_id):
    """Révocation de TOUTES les sessions de l'affilié (numéro de version)."""
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        affilie.version_session += 1
        affilie.save(update_fields=["version_session", "maj_le"])
        invalider_defis(affilie.pk)
    return affilie


def reauth_recente(request):
    """Authentification renforcée : le mot de passe a été saisi il y a moins de N minutes dans CETTE session."""
    dernier = request.session.get(CLE_REAUTH, 0)
    return timezone.now().timestamp() - dernier <= settings.NEVARYS_AFFILIE_REAUTH_MINUTES * 60


def reauthentifier(request, affilie, mot_de_passe, reseau):
    fenetre = _fenetre()
    if not reserver("reauth", str(affilie.pk), settings.NEVARYS_AFFILIE_ECHECS_MAX, fenetre):
        return False
    if not affilie.verifier_mot_de_passe(mot_de_passe):
        return False
    reinitialiser_limite("reauth", str(affilie.pk))
    request.session[CLE_REAUTH] = int(timezone.now().timestamp())
    return True


def changer_mot_de_passe(affilie_id, nouveau):
    with transaction.atomic():
        affilie = Affilie.objects.select_for_update().get(pk=affilie_id)
        affilie.definir_mot_de_passe(nouveau)
        affilie.version_session += 1
        affilie.save(update_fields=["mot_de_passe", "version_session", "maj_le"])
        invalider_defis(affilie.pk)
        journaliser(AuditEvent.Action.AFFILIATION, acteur_libelle="affilié", cible=affilie, operation="mot_de_passe")
    return affilie
