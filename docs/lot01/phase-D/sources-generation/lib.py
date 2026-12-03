"""Bibliothèque de composants de wireframes basse fidélité (niveaux de gris, données FICTIVES)."""

import html


def e(s):
    return html.escape(str(s), quote=True)


def champ(label, valeur="", aide=None, erreur=None, type="text", ident=None, autocomplete=None, extra=""):
    ident = ident or "c" + str(abs(hash(label + valeur)) % 10**6)
    cls = "champ erreur" if erreur else "champ"
    desc = []
    h = f'<div class="{cls}"><label for="{ident}">{e(label)}</label>'
    if aide:
        h += f'<span class="aide" id="{ident}-a">{e(aide)}</span>'
        desc.append(f"{ident}-a")
    if erreur:
        h += f'<span class="msg-erreur" id="{ident}-e">Erreur : {e(erreur)}</span>'
        desc.append(f"{ident}-e")
    d = f' aria-describedby="{" ".join(desc)}"' if desc else ""
    inv = ' aria-invalid="true"' if erreur else ""
    ac = f' autocomplete="{autocomplete}"' if autocomplete else ""
    h += f'<input id="{ident}" type="{type}" value="{e(valeur)}"{d}{inv}{ac} {extra}></div>'
    return h


LIENS = {
    "Appeler": "#numero-a-configurer",
    "Nous appeler": "#numero-a-configurer",
    "WhatsApp": "#numero-a-configurer",
    "Écrire sur WhatsApp": "#numero-a-configurer",
    "Partager sur WhatsApp": "#lien-simule",
    "Ouvrir": "#",
    "Voir toute la boutique": "#",
    "Voir tous les parfums": "#",
    "Nous contacter": "#",
    "Réserver à nouveau": "#",
}


def btn(texte, genre="", href=None, label=None):
    """Action = <button> natif ; navigation ou contact (tel:, wa.me) = lien <a>."""
    cls = "btn" + (" " + genre if genre else "")
    lab = f' aria-label="{e(label)}"' if label else ""
    h = href or LIENS.get(texte)
    if h:
        return f'<a class="{cls}" href="{e(h)}"{lab}>{e(texte)}</a>'
    dis = ' aria-disabled="true"' if "off" in genre.split() else ""
    return f'<button type="button" class="{cls}"{lab}{dis}>{e(texte)}</button>'


def filtre(texte, actif=False):
    cur = ' aria-current="true"' if actif else ""
    return f'<a class="badge{" plein" if actif else ""}" href="#"{cur}>{e(texte)}</a>'


def badge(t, plein=False, alerte=False):
    c = "badge" + (" plein" if plein else "") + (" critique" if alerte else "")
    return f'<span class="{c}">{e(t)}</span>'


def img(legende="visuel", genre=""):
    return f'<div class="img {genre}" role="img" aria-label="Visuel provisoire : {e(legende)}"><span>Visuel provisoire — {e(legende)}</span></div>'


def alerte(titre, texte, role="alert"):
    return f'<div class="alerte" role="{role}"><b>{e(titre)}</b>{e(texte)}</div>'


def info(texte):
    return f'<div class="info">{e(texte)}</div>'


def option(texte, choisi=False, inactif=False, nom="o", valeur=""):
    c = "option" + (" choisi" if choisi else "") + (" inactif" if inactif else "")
    typ = "radio"
    chk = " checked" if choisi else ""
    dis = " disabled" if inactif else ""
    return f'<label class="{c}"><input type="{typ}" name="{e(nom)}" value="{e(valeur or texte)}"{chk}{dis}> <span>{e(texte)}</span></label>'


def stepper(q=1):
    return f'<div class="stepper" role="group" aria-label="Quantité"><button type="button" aria-label="Diminuer la quantité">−</button><output aria-live="polite">{q}</output><button type="button" aria-label="Augmenter la quantité">+</button></div>'


LOGOS = {
    "NÉVARYS": ("nevarys-beauty-ivoire.svg", "NÉVARYS BEAUTY"),
    "WORKSHOP": ("nevarys-workshop-ivoire.svg", "NÉVARYS WORKSHOP"),
    "AFFILIÉ": ("nevarys-beauty-ivoire.svg", "NÉVARYS BEAUTY — espace affilié"),
}


def entete(titre="NÉVARYS", droite=""):
    f, alt = LOGOS.get(titre, LOGOS["NÉVARYS"])
    return f'<div class="entete"><a class="logo" href="#"><img src="../../../../static/img/{f}" alt="{e(alt)}" width="109" height="30"></a><span class="petit">{droite}</span></div>'


def _uniq(corps, ident):
    import re

    ids = set(re.findall(r'\bid="([^"]+)"', corps))
    suf = "-" + ident.lower()
    for i in sorted(ids, key=len, reverse=True):
        corps = (
            corps.replace(f'id="{i}"', f'id="{i}{suf}"')
            .replace(f'for="{i}"', f'for="{i}{suf}"')
            .replace(f'list="{i}"', f'list="{i}{suf}"')
        )
        for attr in ("aria-describedby", "aria-labelledby", "aria-controls"):
            corps = re.sub(
                attr + r'="([^"]*)"',
                lambda m, attr=attr, i=i: (
                    attr + '="' + " ".join((x + suf if x == i else x) for x in m.group(1).split()) + '"'
                ),
                corps,
            )
    return corps.replace("#REF-FORM", "#formulaire" + suf)


def _accessibilite(corps, ident):
    """Revue C2 : flèches décoratives masquées, noms de repères uniques, liens classés (navigation / simulation / contact)."""
    import re as _r

    corps = _r.sub(r"([←↓→↑])", r'<span aria-hidden="true">\1</span>', corps)
    corps = _r.sub(r'(<nav [^>]*aria-label=")([^"]+)"', lambda m: f'{m.group(1)}{m.group(2)} ({ident})"', corps)
    corps = _r.sub(r'(role="region" aria-label=")([^"]+)"', lambda m: f'{m.group(1)}{m.group(2)} ({ident})"', corps)
    corps = corps.replace('href="#numero-a-configurer"', 'href="#numero-a-configurer" data-lien="contact-indisponible"')
    corps = corps.replace('href="#"', 'href="#lien-simule" data-lien="simulation"')
    return corps


def ecran(ident, titre, corps, notes=None, tags=None, classe="", bandeau=None):
    import re as _re

    if not _re.search(r"<h[123]", corps):
        titre_court = titre.split(" (")[0].split(" :")[0]
        pos = corps.find("</div>") + len("</div>") if corps.startswith('<div class="entete"') else 0
        corps = corps[:pos] + f'<h2 class="t">{e(titre_court)}</h2>' + corps[pos:]
    corps = _uniq(corps, ident)
    corps = _accessibilite(corps, ident)
    h = f'<figure class="ecran {classe}" id="{e(ident)}"><figcaption><b>{e(ident)}</b> — {e(titre)}</figcaption>'
    if bandeau:
        h += f'<div class="bandeau">{e(bandeau)}</div>'
    h += f'<div class="cadre">{corps}</div>'
    if notes or tags:
        h += '<div class="notes"><b>Notes de conception</b>'
        if notes:
            h += "<ol>" + "".join(f"<li>{e(n)}</li>" for n in notes) + "</ol>"
        if tags:
            h += f'<div class="tags">Parcours / décisions : {e(tags)}</div>'
        h += "</div>"
    h += "</figure>"
    return h


def menu_bas(items):
    return (
        '<nav class="menu-bas" aria-label="Navigation principale">'
        + "".join(f'<a href="#">{e(i)}</a>' for i in items)
        + "</nav>"
    )


def page(nom_fichier, titre, sous_titre, ecrans, sommaire):
    s = f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(titre)}</title><link rel="stylesheet" href="../design-system/composants.css"></head><body><a class="evitement" href="#contenu">Aller au contenu</a>'
    s += f'<header class="page"><h1>{e(titre)}</h1><p>{e(sous_titre)}</p>'
    s += (
        '<p id="lien-simule" tabindex="-1" class="petit">Lien simulé : cette maquette est statique et ne navigue pas ; le prototype interactif (docs/lot01/phase-D/prototype) fait fonctionner les parcours.</p>'
        '<p id="numero-a-configurer" tabindex="-1" class="petit">Contact indisponible : aucun numéro n\'est encore configuré ; les boutons d\'appel et de WhatsApp sont masqués dans le produit.</p></header>'
    )
    s += ""
    s += (
        '<nav class="sommaire" aria-label="Écrans de cette page"><a href="index.html">Index</a>'
        + "".join(f'<a href="#{e(i)}">{e(i)}</a>' for i, _ in sommaire)
        + "</nav>"
    )
    s += '<main id="contenu">' + "".join(ecrans) + "</main></body></html>"
    import re

    s = re.sub(r"(\d) (\d{3})(?!\d)", "\\1\u00a0\\2", s).replace(" FCFA", "\u00a0FCFA")
    return s
