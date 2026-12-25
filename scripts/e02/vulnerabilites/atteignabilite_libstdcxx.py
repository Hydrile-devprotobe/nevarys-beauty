"""Deux avis élevés de libstdc++ sans correctif dans Debian 13 : le code fautif est-il dans l'image ?

  CVE-2026-95619  dépassement d'entier dans « operator new » aligné : il faut un binaire qui l'importe ;
  CVE-2026-102010 « erase_if » d'une file de priorité __gnu_pbds (gabarit) : il faut un binaire qui l'ait compilé.

Usage : python3 -I atteignabilite_libstdcxx.py <racine du système de fichiers extrait de l'image>
Code de retour : 0 aucun binaire concerné ; 1 au moins un ; 2 contrôle impossible (aucun binaire ELF).
Limite : un gabarit entièrement recopié dans le code, sans type ni nom __gnu_pbds, ne serait pas vu.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

NEW_ALIGNE = re.compile(r"\s(_Zn[wa]mSt11align_val_t(?:RKSt9nothrow_t)?)(?:@|$)", re.M)


def news_alignes(sortie_nm):
    """Symboles « operator new » aligné importés, d'après la sortie de « nm -D --undefined-only »."""
    return NEW_ALIGNE.findall(sortie_nm)


def binaires(racine):
    for p in sorted(Path(racine).rglob("*")):
        if p.is_file() and not p.is_symlink():
            with p.open("rb") as h:
                if h.read(4) == b"\x7fELF":
                    yield p


def controler(racine):
    examines, pbds, alignes = 0, [], []
    for p in binaires(racine):
        examines += 1
        nom = str(p.relative_to(racine))
        if b"__gnu_pbds" in p.read_bytes():
            pbds.append(nom)
        commande = [shutil.which("nm") or "/usr/bin/nm", "-D", "--undefined-only", str(p)]
        nm = subprocess.run(commande, capture_output=True, text=True, check=False)  # noqa: S603 (sans interpréteur)
        if news_alignes(nm.stdout):
            alignes.append(nom)
    rapport = (
        f"binaires ELF examinés : {examines}\n"
        f"CVE-2026-95619, important « operator new » aligné : {', '.join(alignes) or 'aucun'}\n"
        f"CVE-2026-102010, mentionnant __gnu_pbds : {', '.join(pbds) or 'aucun'}"
    )
    if not examines:
        return 2, rapport
    return (1 if pbds or alignes else 0), rapport


if __name__ == "__main__":
    code, rapport = controler(sys.argv[1])
    print(rapport)
    sys.exit(code)
