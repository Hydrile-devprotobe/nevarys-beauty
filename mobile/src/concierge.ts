// Concierge contextuel (module pur, testé) : l'écran d'où l'on vient décide de l'aide proposée en premier.
// Aucun assistant conversationnel n'est actif : on n'affiche que des services réels, sans réponse simulée.
import type { SortKey } from './types.ts';

export type Contexte = { sujet: 'decouverte' | 'produit' | 'sac' | 'commande' | 'compte'; slug?: string; nom?: string; reference?: string };
export type Service = { cle: string; titre: string; detail: string; icone: 'search' | 'lotus' | 'receipt' | 'help' | 'bulle' | 'truck' | 'crown'; ecran: string; params?: object };

const SAC = ['Cart', 'Checkout', 'Payment'];
const COMMANDE = ['Orders', 'Order', 'Return', 'Support', 'Review'];
const COMPTE = ['Account', 'Profile', 'Addresses', 'AddressEdit', 'Settings', 'Privacy', 'ChangePassword', 'NotificationPrefs', 'Club', 'Rewards', 'Levels', 'LoyaltyHistory', 'Referral', 'GiftCards', 'GiftCard', 'Subscriptions', 'Subscription', 'Messages', 'Notifications'];

/** Écran d'origine → contexte transmis au Concierge. */
export function contexteDe(ecran: string, params?: object): Contexte {
  const p = (params ?? {}) as { slug?: string; reference?: string };
  if (ecran === 'Product') return { sujet: 'produit', slug: p.slug };
  if (SAC.includes(ecran)) return { sujet: 'sac' };
  if (COMMANDE.includes(ecran)) return p.reference ? { sujet: 'commande', reference: p.reference } : { sujet: 'commande' };
  return { sujet: COMPTE.includes(ecran) ? 'compte' : 'decouverte' };
}

const RECHERCHER: Service = { cle: 'rechercher', titre: 'Rechercher', detail: 'Un parfum, une brume, une marque', icone: 'search', ecran: 'Catalog', params: { autofocus: true, title: 'Recherche' } };
const CONSEILS: Service = { cle: 'conseils', titre: 'Conseils', detail: 'Articles et tutoriels', icone: 'lotus', ecran: 'Articles' };
const SUIVRE: Service = { cle: 'suivre', titre: 'Suivre une commande', detail: 'Paiement, préparation, livraison', icone: 'receipt', ecran: 'Orders' };
const QUESTIONS: Service = { cle: 'questions', titre: 'Questions fréquentes', detail: 'Livraison, retours, paiement', icone: 'help', ecran: 'Help' };
const PRIVILEGE: Service = { cle: 'privilege', titre: 'NÉVARYS PRIVILÈGE', detail: 'Points, niveaux et récompenses', icone: 'crown', ecran: 'Club' };
const ecrire = (sujet?: string): Service => ({ cle: 'ecrire', titre: 'Nous écrire', detail: sujet ?? 'Réponse de notre équipe sous 24 h ouvrées', icone: 'bulle', ecran: 'NewMessage', params: sujet ? { subject: sujet } : undefined });

/** Services proposés, le plus utile au contexte d'abord. */
export function servicesPour(c: Contexte): Service[] {
  switch (c.sujet) {
    case 'produit': return [ecrire(c.nom ? `Question sur ${c.nom}`.slice(0, 120) : undefined), CONSEILS, QUESTIONS, RECHERCHER, SUIVRE];
    case 'sac': return [{ ...QUESTIONS, titre: 'Livraison et paiement', icone: 'truck' }, ecrire('Question sur mon sac'), SUIVRE, RECHERCHER, CONSEILS];
    case 'commande': return [
      ...(c.reference ? [{ cle: 'signaler', titre: 'Signaler un problème', detail: `Commande ${c.reference}`, icone: 'truck' as const, ecran: 'Support', params: { reference: c.reference } }] : []),
      ecrire(c.reference ? `Question sur la commande ${c.reference}` : undefined), SUIVRE, QUESTIONS, RECHERCHER];
    case 'compte': return [SUIVRE, PRIVILEGE, ecrire(), QUESTIONS, RECHERCHER];
    default: return [RECHERCHER, CONSEILS, SUIVRE, QUESTIONS, ecrire()];
  }
}

/** Paliers de prix (FCFA entiers) communs au Concierge et aux filtres de la boutique. */
export const BUDGETS: { libelle: string; minPrice?: number; maxPrice?: number }[] = [
  { libelle: 'Moins de 10 000', maxPrice: 10000 }, { libelle: '10 000 – 25 000', minPrice: 10000, maxPrice: 25000 }, { libelle: 'Plus de 25 000', minPrice: 25000 },
];
export const SUGGESTIONS: { titre: string; detail: string; icone: 'etincelle' | 'lotus' | 'bag'; ecran: 'Catalog' | 'Collections'; params?: { sort?: SortKey; inStock?: boolean; title: string } }[] = [
  { titre: 'Les nouveautés', detail: 'Dernières mises en vente', icone: 'etincelle', ecran: 'Catalog', params: { sort: 'nouveautes', title: 'Nouveautés' } },
  { titre: 'Les collections', detail: 'Des sélections par univers', icone: 'lotus', ecran: 'Collections' },
  { titre: 'Disponible maintenant', detail: 'Articles en stock', icone: 'bag', ecran: 'Catalog', params: { inStock: true, title: 'Disponible maintenant' } },
];
