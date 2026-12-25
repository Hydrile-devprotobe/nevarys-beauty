// Niveau de mouvement : essentiel, standard ou immersif, comme sur le web (jetons/motion.json, static/js/nv-mouvement.js).
// Priorité : réglage système « réduire les animations », puis choix de la personne, puis « standard » au toucher.
// « Immersif » ne vaut que dans la boutique : le sac, le paiement et l'espace personnel restent à « standard ».
export type Niveau = 'essentiel' | 'standard' | 'immersif';
export type ChoixMouvement = 'auto' | Niveau;

export const CHOIX_MOUVEMENT: readonly { valeur: ChoixMouvement; nom: string; note: string }[] = [
  { valeur: 'auto', nom: 'Automatique', note: 'Selon les réglages de votre téléphone.' },
  { valeur: 'essentiel', nom: 'Essentiel', note: 'Aucune animation.' },
  { valeur: 'standard', nom: 'Standard', note: 'Ouvertures de fenêtres et retours aux actions.' },
  { valeur: 'immersif', nom: 'Immersif', note: 'Entrées en scène des photos, dans la boutique seulement.' },
];

/** Valeur relue du téléphone : toute valeur inconnue ou altérée revient à « auto ». */
export function choixValide(v: unknown): ChoixMouvement {
  return CHOIX_MOUVEMENT.find(c => c.valeur === v)?.valeur ?? 'auto';
}

export function niveauEffectif(choix: ChoixMouvement, systemeReduit: boolean, boutique = false): Niveau {
  if (systemeReduit) return 'essentiel';
  if (choix === 'auto' || (choix === 'immersif' && !boutique)) return 'standard';
  return choix;
}

let choixActuel: ChoixMouvement = 'auto';
const abonnes = new Set<() => void>();
export const reglageMouvement = {
  lire: () => choixActuel,
  changer(choix: ChoixMouvement) { choixActuel = choix; abonnes.forEach(f => f()); },
  suivre(f: () => void) { abonnes.add(f); return () => { abonnes.delete(f); }; },
};
