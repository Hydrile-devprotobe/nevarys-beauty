import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import gen_autres
import gen_beauty
import gen_c
import lib

OUT = os.environ.get("MAQUETTES_OUT") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "phase-C", "maquettes"
)
os.makedirs(OUT, exist_ok=True)
beauty_E, beauty_S = gen_beauty.build()


def pick(E, S, ids):
    d = {s[0]: (e, s) for e, s in zip(E, S, strict=True)}
    return [d[i][0] for i in ids], [d[i][1] for i in ids]


acc_E, acc_S = gen_autres.accueil()
c4E, c4S = gen_c.accueil_c4()
form_E, form_S = gen_c.build_formulaires()
res_ids = ["B02", "B03", "B04", "B05", "B06", "B07", "B08"]
sui_ids = ["B09", "B09b", "B10", "B12", "B12b", "B11", "B13", "B14", "B15"]
rE, rS = pick(beauty_E, beauty_S, res_ids)
sE, sS = pick(beauty_E, beauty_S, sui_ids)
wE, wS = gen_autres.workshop()
eE, eS = gen_autres.equipe()
aE, aS = gen_autres.affilies()
yE, yS = gen_c.build_systeme()
pages = [
    (
        "1-accueils.html",
        "BEAUTY — accueils C1, C2, C3 et C4 (haute fidélité, mobile et bureau)",
        "Quatre accueils comparables ; aucun choix définitif (DR-1).",
        (acc_E + c4E, acc_S + c4S),
    ),
    (
        "2-reservation.html",
        "BEAUTY — réservation : trois formes de formulaire (A, B, C) et états",
        "Fiche produit et réservation directe ; comparaison des variantes sans décision (DR-10).",
        (form_E + rE, form_S + rS),
    ),
    (
        "3-suivi.html",
        "BEAUTY — confirmation, suivi, annulation, expiration, récupération, contact",
        "Lien de consultation distinct de l'autorisation d'annuler (DR-9).",
        (sE, sS),
    ),
    (
        "4-workshop.html",
        "WORKSHOP — administration en 7 rubriques",
        "Accueil, Produits et stocks, Commandes et clients, Finance, Affiliés, Équipe, Paramètres.",
        (wE, wS),
    ),
    (
        "5-equipe.html",
        "ÉQUIPE — centre d'appels, commandes assistées, livraison",
        "Dans WORKSHOP selon permissions ; quatre origines, attribution séparée.",
        (eE, eS),
    ),
    (
        "6-affilies.html",
        "AFFILIÉS — espace mobile-first",
        "Aucun accès à WORKSHOP ni aux données d'autres affiliés ; taux, seuils et délais non fixés (exemples).",
        (aE, aS),
    ),
    (
        "7-systeme.html",
        "Design system — couleurs, composants, états, permissions, pied de page",
        "Jetons Imperial Nocturne et états réutilisables (Django : partiels à créer en phase E).",
        (yE, yS),
    ),
]
idx = []
tot = 0
for nom, t, st, (E, S) in pages:
    open(f"{OUT}/{nom}", "w", encoding="utf-8").write(lib.page(nom, t, st, E, S))
    idx.append((nom, t, S))
    tot += len(E)
h = '<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Maquettes LOT 01 phase C</title><link rel="stylesheet" href="../design-system/composants.css"></head><body><a class="evitement" href="#contenu">Aller au contenu</a>'
h += '<header class="page"><h1>NÉVARYS BEAUTY — LOT 01 — Phase C : maquettes haute fidélité</h1><p>Fichiers de travail internes, données FICTIVES, photographies provisoires. Les maquettes ne prouvent ni la performance ni la conformité finales.</p></header><main id="contenu">'
h += "<div class=\"legende\"><b>Lecture</b><ul><li>L'écran B01 de la phase B est remplacé par F-A, F-B et F-C (comparaison). Écrans identifiés (B…, C…, F-…, W…, F…, E…, A…, S…) et cités dans docs/lot01/phase-B/PARCOURS_PP1_PP9.md et dans DESIGN_SYSTEM.md.</li><li>Jetons : design-system/tokens.css ; composants : design-system/composants.css.</li><li>Les notes sous chaque écran expliquent les décisions ; elles ne font pas partie de l'interface.</li></ul></div>"
for nom, t, S in idx:
    h += (
        f'<div class="legende"><b><a href="{nom}">{lib.e(t)}</a></b><ul>'
        + "".join(f'<li><a href="{nom}#{lib.e(i)}">{lib.e(i)}</a> — {lib.e(x)}</li>' for i, x in S)
        + "</ul></div>"
    )
h += "</main></body></html>"
open(OUT + "/index.html", "w", encoding="utf-8").write(h)
print("écrans:", tot)
