// Les cinq onglets de l'application, dans l'ordre arrêté (E02-J) : Accueil, Boutique, Univers, Sac, Mon espace.
// Module pur : l'ordre, les noms et les libellés lus par un lecteur d'écran sont testés sans React Native.
export const ONGLETS = [
  { nom: 'Home', libelle: 'Accueil', icone: 'home' },
  { nom: 'Shop', libelle: 'Boutique', icone: 'catalog' },
  { nom: 'Universe', libelle: 'Univers', icone: 'lotus' },
  { nom: 'Cart', libelle: 'Sac', icone: 'bag' },
  { nom: 'Account', libelle: 'Mon espace', icone: 'user' },
] as const;
export type NomOnglet = (typeof ONGLETS)[number]['nom'];

/** Nom lu par un lecteur d'écran : le sac annonce son contenu, la pastille seule ne suffit pas. */
export function nomLu(onglet: { nom: NomOnglet; libelle: string }, articles = 0) {
  return onglet.nom === 'Cart' && articles > 0 ? `${onglet.libelle}, ${articles} article${articles > 1 ? 's' : ''}` : onglet.libelle;
}
