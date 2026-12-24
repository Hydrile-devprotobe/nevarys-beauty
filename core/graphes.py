"""Tracés SVG calculés côté serveur (E02-H) : une courbe et un anneau, sans script ni style en ligne (CSP).

Chaque graphique est livré avec ses valeurs exactes ; les gabarits les reprennent dans un tableau équivalent."""

LARGEUR, HAUTEUR = 600, 120
PAS = (1, 2, 2.5, 5)
TONS = ("violet", "or", "magenta", "bleu", "vert")


def echelle(maximum, graduations=4):
    """Graduations rondes de zéro au premier multiple qui contient le maximum ; valeurs entières seulement."""
    if maximum <= 0:
        return [0]
    ordre = 1
    while True:
        for p in PAS:
            pas = p * ordre
            if pas == int(pas) and pas * graduations >= maximum:
                pas = int(pas)
                return [pas * i for i in range(-(-maximum // pas) + 1)]
        ordre *= 10


def courbe(points):
    """points : [(libellé, valeur entière ≥ 0)]. Courbe lissée monotone (jamais au-dessus ni au-dessous des valeurs)."""
    valeurs = [v for _, v in points]
    graduations = echelle(max(valeurs, default=0))
    haut = graduations[-1] or 1
    n = len(points)
    xy = [(LARGEUR * i / max(n - 1, 1), HAUTEUR * (1 - v / haut)) for i, v in enumerate(valeurs)]
    ligne = f"M{xy[0][0]:.1f} {xy[0][1]:.1f}" if xy else ""
    for (x0, y0), (x1, y1) in zip(xy, xy[1:], strict=False):  # tangentes horizontales : aucun dépassement possible
        milieu = (x0 + x1) / 2
        ligne += f"C{milieu:.1f} {y0:.1f} {milieu:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    sommet = max(valeurs, default=0)
    rang = valeurs.index(sommet) if sommet else None
    return {
        "ligne": ligne,
        "aire": f"{ligne}L{xy[-1][0]:.1f} {HAUTEUR}L{xy[0][0]:.1f} {HAUTEUR}Z" if xy else "",
        "largeur": LARGEUR,
        "hauteur": HAUTEUR,
        "traits": [round(HAUTEUR * (1 - g / haut), 1) for g in graduations],
        "graduations": graduations[::-1],
        "points": [
            {"x": round(x, 1), "y": round(y, 1), "libelle": libelle, "valeur": v, "sommet": i == rang}
            for i, ((x, y), (libelle, v)) in enumerate(zip(xy, points, strict=True))
        ],
        "total": sum(valeurs),
    }


def anneau(parts):
    """parts : [(libellé, valeur)], dans un ordre fixe : la couleur suit l'entité, jamais son rang. Longueur = 100."""
    total = sum(v for _, v in parts)
    sortie, debut = [], 0.0
    for i, (libelle, valeur) in enumerate(parts):
        part = 100 * valeur / total if total else 0
        sortie.append(
            {
                "libelle": libelle,
                "valeur": valeur,
                "ton": TONS[i % len(TONS)],
                "pourcent": round(part),
                "trait": f"{max(part - 0.8, 0.2):.2f} 100" if valeur else "",  # 0,8 : filet de séparation
                "decalage": f"{-debut:.2f}",
            }
        )
        debut += part
    return {"parts": sortie, "total": total}
