// Mise en page adaptative : calculée à partir de la fenêtre réelle (useWindowDimensions),
// donc valable pour smartphone, tablette, pliable, multifenêtre et rotation.
// Fonction pure, testée dans tests/layout.unit.test.ts.

export type MiseEnPage = {
  /** Largeur maximale de la coquille (en-tête, contenu, onglets). */
  coquille: number;
  /** Marge latérale du contenu. */
  gouttiere: number;
  /** Colonnes de la grille produits et largeur d'une carte. */
  colonnes: number;
  carte: number;
  ecart: number;
  /** Hauteur courte (smartphone couché, fenêtre réduite) : chrome allégé. */
  compact: boolean;
  /** Assez large pour la fiche produit en deux colonnes. */
  large: boolean;
  /** Hauteurs bornées par la fenêtre plutôt que fixes. */
  ouverture: number;
  photo: number;
  /** Largeur maximale des formulaires et textes (lisibilité). */
  formulaire: number;
};

export const COQUILLE_MAX = 1100;

export function miseEnPage(largeur: number, hauteur: number, echelleTexte = 1): MiseEnPage {
  const coquille = Math.max(0, Math.min(largeur, COQUILLE_MAX));
  const gouttiere = coquille >= 600 ? 28 : coquille >= 360 ? 20 : 16;
  const interieur = Math.max(0, coquille - 2 * gouttiere);
  const ecart = coquille >= 600 ? 16 : 12;
  let colonnes = interieur >= 840 ? 4 : interieur >= 500 ? 3 : 2;
  // Texte système agrandi : moins de colonnes pour que les noms restent lisibles.
  if (echelleTexte >= 1.6) colonnes -= 1;
  if (echelleTexte >= 2 || interieur < 260) colonnes = 1;
  colonnes = Math.max(1, colonnes);
  const carte = Math.floor((interieur - ecart * (colonnes - 1)) / colonnes);
  const compact = hauteur < 500 && largeur > hauteur;
  const large = coquille >= 700;
  const ouverture = Math.round(Math.min(Math.max(hauteur * 0.45, 220), 440));
  const photo = large
    ? Math.round(Math.min(coquille * 0.42, hauteur * 0.7))
    : Math.round(Math.min(coquille, hauteur * (compact ? 0.6 : 0.45), 440));
  return { coquille, gouttiere, colonnes, carte, ecart, compact, large, ouverture, photo, formulaire: 680 };
}
