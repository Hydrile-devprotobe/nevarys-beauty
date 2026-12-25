#!/usr/bin/env python3
"""Distributeur d'alertes d'exploitation (P03 V02 C06), sur la VM, bibliothèque standard seulement.

    alertes.py signaler CLE GRAVITE MESSAGE    ouvre ou complète une alerte (un seul envoi par alerte ouverte)
    alertes.py resoudre CLE                    ferme l'alerte et annonce la résolution
    alertes.py relancer                        reprend les envois en échec, rappelle les alertes non acquittées
    alertes.py acquitter CLE NOM               arrête les rappels
    alertes.py etat                            alertes ouvertes (JSON)

NEVARYS_ALERTE_COMMANDE : exécutable qui reçoit le message JSON sur son entrée et sort 0 s'il l'a transmis. Sans lui,
rien ne part : l'alerte reste en attente (journal système toujours écrit par lib.sh). NEVARYS_ALERTE_DESTINATAIRE,
NEVARYS_ALERTE_ESCALADE : libellés (pas d'adresse ici). NEVARYS_ALERTE_RENOTIFIER_MIN : rappel, 30 par défaut.
État dans $NEVARYS_ETAT/alertes (accès réservé) : alertes ouvertes et journal horodaté UTC en ajout seul.
"""

import fcntl
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

DOSSIER = Path(os.environ.get("NEVARYS_ETAT") or "/var/lib/nevarys/etat") / "alertes"
GRAVITES = ("info", "elevee", "critique")
# Défense en profondeur : les messages sont construits sans donnée personnelle ; ce qui y ressemble est masqué.
MASQUES = (
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[courriel]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[adresse]"),
    (re.compile(r"(?<![\w-])\+?\d(?:[ .]?\d){8,}(?![\w-])"), "[numéro]"),
)


def maintenant():
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def masquer(texte):
    for motif, remplacement in MASQUES:
        texte = motif.sub(remplacement, texte)
    return texte[:500]


def ecrire(chemin, contenu, mode=os.O_TRUNC):
    with os.fdopen(os.open(chemin, os.O_WRONLY | os.O_CREAT | mode, 0o600), "w", encoding="utf-8") as f:
        f.write(contenu)


def journaliser(evenement, alerte):
    ligne = {"ts": maintenant(), "evenement": evenement}
    ligne.update({k: alerte[k] for k in ("id", "cle", "gravite", "message", "occurrences")})
    ecrire(DOSSIER / "journal.jsonl", json.dumps(ligne, ensure_ascii=False) + "\n", os.O_APPEND)


def envoyer(alerte, type_, destinataire):
    commande = os.environ.get("NEVARYS_ALERTE_COMMANDE", "")
    if not commande:
        print(f"alerte « {alerte['cle']} » non transmise : NEVARYS_ALERTE_COMMANDE non définie")
        return False
    message = {"type": type_, "destinataire": destinataire}
    message.update({k: alerte[k] for k in ("id", "cle", "gravite", "message", "occurrences", "ouverte_le")})
    try:
        # Chemin choisi par l'exploitant dans compose.env (fichier root), jamais issu d'une entrée externe.
        reussi = (
            subprocess.run(  # noqa: S603
                [commande], input=json.dumps(message, ensure_ascii=False), text=True, timeout=20, check=False
            ).returncode
            == 0
        )
    except (OSError, subprocess.TimeoutExpired):
        reussi = False
    if not reussi:
        print(f"alerte « {alerte['cle']} » non transmise : envoi en échec, reprise au prochain passage")
    return reussi


def premier_envoi(alerte):
    if envoyer(alerte, "alerte", (os.environ.get("NEVARYS_ALERTE_DESTINATAIRE") or "astreinte")):
        alerte["envoyee_le"] = alerte["rappelee_le"] = maintenant()
        journaliser("envoyee", alerte)
    else:
        journaliser("echec_envoi", alerte)


def signaler(ouvertes, cle, gravite, message):
    if gravite not in GRAVITES:
        raise SystemExit(f"gravité attendue : {', '.join(GRAVITES)}")
    alerte = ouvertes.get(cle)
    if alerte:
        alerte["occurrences"] += 1
        alerte["vue_le"] = maintenant()
        if not alerte["envoyee_le"]:
            premier_envoi(alerte)
        return
    alerte = ouvertes[cle] = {
        "id": uuid.uuid4().hex,
        "cle": cle,
        "gravite": gravite,
        "message": masquer(message),
        "ouverte_le": maintenant(),
        "vue_le": maintenant(),
        "occurrences": 1,
        "envoyee_le": None,
        "rappelee_le": None,
        "acquittee_par": None,
    }
    journaliser("signalee", alerte)
    premier_envoi(alerte)


def relancer(ouvertes):
    delai = int(os.environ.get("NEVARYS_ALERTE_RENOTIFIER_MIN") or "30") * 60
    for alerte in ouvertes.values():
        if not alerte["envoyee_le"]:
            premier_envoi(alerte)
        elif not alerte["acquittee_par"]:
            dernier = datetime.strptime(alerte["rappelee_le"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            if (datetime.now(UTC) - dernier).total_seconds() >= delai:
                if envoyer(alerte, "rappel", (os.environ.get("NEVARYS_ALERTE_ESCALADE") or "direction")):
                    alerte["rappelee_le"] = maintenant()
                    journaliser("rappelee", alerte)


def resoudre(ouvertes, cle):
    alerte = ouvertes.pop(cle, None)
    if alerte:
        journaliser("resolue", alerte)
        if alerte["envoyee_le"]:
            envoyer(alerte, "resolution", (os.environ.get("NEVARYS_ALERTE_DESTINATAIRE") or "astreinte"))


def acquitter(ouvertes, cle, nom):
    if cle not in ouvertes:
        raise SystemExit(f"aucune alerte ouverte « {cle} »")
    ouvertes[cle]["acquittee_par"] = masquer(nom)
    ouvertes[cle]["acquittee_le"] = maintenant()
    journaliser("acquittee", ouvertes[cle])


def main(arguments):
    actions = {
        "signaler": (signaler, 3),
        "resoudre": (resoudre, 1),
        "relancer": (relancer, 0),
        "acquitter": (acquitter, 2),
    }
    nom = arguments[0] if arguments else ""
    if nom != "etat" and (nom not in actions or len(arguments) - 1 != actions[nom][1]):
        raise SystemExit(__doc__)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    DOSSIER.chmod(0o700)
    fichier = DOSSIER / "ouvertes.json"
    with os.fdopen(os.open(DOSSIER / "verrou", os.O_WRONLY | os.O_CREAT, 0o600), "w") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        ouvertes = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
        if nom == "etat":
            print(json.dumps(list(ouvertes.values()), ensure_ascii=False))
            return
        actions[nom][0](ouvertes, *arguments[1:])
        temporaire = DOSSIER / "ouvertes.json.partiel"
        ecrire(temporaire, json.dumps(ouvertes, ensure_ascii=False))
        temporaire.replace(fichier)


if __name__ == "__main__":
    main(sys.argv[1:])
