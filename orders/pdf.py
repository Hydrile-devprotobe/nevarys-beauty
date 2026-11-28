"""Justificatif de commande en PDF, sans dépendance : texte, polices standard (WinAnsi), pagination simple.

D17 : les factures et mentions fiscales définitives sont soumises à validation fiscale et juridique. Tant que
NEVARYS_FACTURE_DEFINITIVE est faux, le document porte la mention « provisoire, ne vaut pas facture fiscale » et
n'a pas de numéro séquentiel de facture (la référence de commande tient lieu d'identifiant).
"""

from django.conf import settings
from django.utils import timezone

LARGEUR, HAUTEUR, MARGE = 595, 842, 50


def _esc(texte):
    brut = str(texte).encode("cp1252", "replace")
    return brut.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _montant(n):
    return f"{int(n):,}".replace(",", " ") + " FCFA"


class _Page:
    def __init__(self):
        self.ops = []
        self.y = HAUTEUR - MARGE

    def texte(self, x, y, contenu, taille=10, gras=False, couleur=(0, 0, 0), droite=False):
        police = "F2" if gras else "F1"
        if droite:  # largeur approchée Helvetica : 0,5 em par caractère
            x = x - 0.5 * taille * len(str(contenu))
        r, g, b = couleur
        self.ops.append(
            b"BT /%s %d Tf %.2f %.2f %.2f rg %.1f %.1f Td (%s) Tj ET"
            % (police.encode(), taille, r, g, b, x, y, _esc(contenu))
        )

    def trait(self, x1, y, x2):
        self.ops.append(b"0.6 w 0.6 0.6 0.6 RG %.1f %.1f m %.1f %.1f l S" % (x1, y, x2, y))


def _decouper(texte, maxi=70):
    mots, lignes, courant = str(texte).split(), [], ""
    for mot in mots:
        if len(courant) + len(mot) + 1 > maxi:
            lignes.append(courant)
            courant = mot
        else:
            courant = f"{courant} {mot}".strip()
    return lignes + ([courant] if courant else [])


def justificatif(commande, profil=None):
    """Retourne les octets du PDF. Réservé aux commandes payées (le contrôle d'accès est fait par l'appelant)."""
    provisoire = not settings.NEVARYS_FACTURE_DEFINITIVE
    pages = [_Page()]

    def page():
        return pages[-1]

    def sauter(hauteur=14):
        page().y -= hauteur
        if page().y < 90:
            pages.append(_Page())

    nom = profil.nom_commercial if profil and profil.nom_commercial else "NÉVARYS BEAUTY"
    page().texte(MARGE, page().y, nom, 16, gras=True)
    sauter(16)
    if profil:
        for ligne in (
            profil.raison_sociale,
            ", ".join(x for x in (profil.adresse, profil.ville) if x),
            " · ".join(x for x in (profil.email_contact, profil.telephone_contact) if x),
        ):
            if ligne:
                page().texte(MARGE, page().y, ligne, 9, couleur=(0.3, 0.3, 0.3))
                sauter(12)
    sauter(10)
    page().texte(MARGE, page().y, "JUSTIFICATIF DE COMMANDE", 14, gras=True)
    sauter(16)
    if provisoire:
        page().texte(
            MARGE,
            page().y,
            "DOCUMENT PROVISOIRE - NE VAUT PAS FACTURE FISCALE",
            10,
            gras=True,
            couleur=(0.75, 0.1, 0.1),
        )
        sauter(12)
        for ligne in _decouper("Les mentions fiscales et juridiques définitives sont en cours de validation.", 90):
            page().texte(MARGE, page().y, ligne, 8, couleur=(0.75, 0.1, 0.1))
            sauter(10)
    sauter(8)
    paye_le = commande.paye_le or commande.cree_le
    for etiquette, valeur in (
        ("Référence", commande.reference),
        ("Date de commande", timezone.localtime(commande.cree_le).strftime("%d/%m/%Y %H:%M")),
        ("Paiement confirmé le", timezone.localtime(paye_le).strftime("%d/%m/%Y %H:%M")),
        ("Moyen de paiement", f"Mobile Money ({commande.get_operateur_display()})"),
        ("Client", commande.nom),
        ("Livraison", f"{commande.quartier}, {commande.zone_libelle}"),
    ):
        page().texte(MARGE, page().y, etiquette, 9, gras=True)
        page().texte(MARGE + 130, page().y, valeur, 9)
        sauter(13)
    if commande.annulee_le:
        page().texte(
            MARGE,
            page().y,
            "COMMANDE ANNULEE le " + timezone.localtime(commande.annulee_le).strftime("%d/%m/%Y"),
            10,
            gras=True,
            couleur=(0.75, 0.1, 0.1),
        )
        sauter(14)
    sauter(8)
    page().texte(MARGE, page().y, "Désignation", 9, gras=True)
    page().texte(360, page().y, "Qté", 9, gras=True)
    page().texte(430, page().y, "Prix unitaire", 9, gras=True, droite=True)
    page().texte(LARGEUR - MARGE, page().y, "Total", 9, gras=True, droite=True)
    page().trait(MARGE, page().y - 4, LARGEUR - MARGE)
    sauter(16)
    for ligne in commande.lignes.all():
        designation = f"{ligne.produit_nom} ({ligne.variante_libelle})" if ligne.variante_libelle else ligne.produit_nom
        for i, partie in enumerate(_decouper(designation, 52) or [""]):
            page().texte(MARGE, page().y, partie, 9)
            if i == 0:
                page().texte(360, page().y, str(ligne.quantite), 9)
                page().texte(430, page().y, _montant(ligne.prix_unitaire), 9, droite=True)
                page().texte(LARGEUR - MARGE, page().y, _montant(ligne.total), 9, droite=True)
            sauter(12)
    page().trait(MARGE, page().y + 4, LARGEUR - MARGE)
    sauter(8)
    for etiquette, valeur, gras in (
        ("Sous-total", commande.sous_total, False),
        (f"Livraison ({commande.zone_libelle})", commande.frais_livraison, False),
        ("Total TTC", commande.total, True),
        ("dont taxes incluses", commande.taxes_incluses, False),
    ):
        page().texte(360, page().y, etiquette, 9, gras=gras)
        page().texte(LARGEUR - MARGE, page().y, _montant(valeur), 9, gras=gras, droite=True)
        sauter(13)
    sauter(14)
    pied = ["Montants en francs CFA (XAF), taxes incluses."]
    if profil and profil.numero_contribuable and not provisoire:
        pied.append(f"NIU : {profil.numero_contribuable}")
    for ligne in pied:
        page().texte(MARGE, page().y, ligne, 8, couleur=(0.3, 0.3, 0.3))
        sauter(11)
    return _assembler(pages)


def _assembler(pages):
    objets = []  # (numéro, octets)

    def ajouter(contenu):
        objets.append(contenu)
        return len(objets)

    ajouter(b"<< /Type /Catalog /Pages 2 0 R >>")  # 1
    ajouter(b"")  # 2 : Pages, rempli ensuite
    police1 = ajouter(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    police2 = ajouter(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    ids_pages = []
    for p in pages:
        flux = b"\n".join(p.ops)
        contenu = ajouter(b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream")
        ids_pages.append(
            ajouter(
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
                b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> /Contents %d 0 R >>"
                % (LARGEUR, HAUTEUR, police1, police2, contenu)
            )
        )
    objets[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % i for i in ids_pages),
        len(ids_pages),
    )
    sortie = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    positions = []
    for numero, contenu in enumerate(objets, start=1):
        positions.append(len(sortie))
        sortie += b"%d 0 obj\n" % numero + contenu + b"\nendobj\n"
    debut_xref = len(sortie)
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    for position in positions:
        sortie += b"%010d 00000 n \n" % position
    sortie += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objets) + 1, debut_xref)
    return bytes(sortie)
